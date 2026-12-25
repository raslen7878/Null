#!/usr/bin/env python3
"""apply_water_mc.py - water flow like Minecraft (src/WaterFlow.hpp only).

Fixes three things:

1. BUG: the key that identifies a cell in the tick queue overlapped its own bit fields, so
   neighbouring cells (x = 4 and x = 5, ...) were treated as the SAME cell: their updates were
   dropped. That is why puddles came out lopsided and the flow stopped early on one side.
2. Timing: a cell that was empty when a neighbour scheduled its tick could start spreading the
   very frame it filled up, so water ran faster than 1 block per 0.25 s in some directions and
   the shape was irregular. Now every new water cell ticks one full delay after it is placed.
3. Slope: like Minecraft, flowing water looks up to 4 blocks ahead for a drop (a cell with air,
   water or a plant below it) and flows ONLY towards the closest one(s); water runs down ledges,
   into pits and trenches. With no drop in range it spreads in all directions (diamond).

The levels, falling water, infinite sources and drying up already followed Minecraft's rules
and are not touched.

Run from the project root:
    python3 apply_water_mc.py
    python3 apply_water_mc.py --undo
Backup: src/WaterFlow.hpp.before_water_mc
"""
import argparse
import shutil
import sys
from pathlib import Path

MARKER = "WATER_MC"

EDITS = []

EDITS.append(("include",
"#include <unordered_set>\n",
"#include <unordered_map>\n#include <unordered_set>\n"))

EDITS.append(("notify",
"    void notify(int x, int y, int z) {\n",
"""    void notify(int x, int y, int z) {
        // WATER_MC: remember when this cell changed (see update()).
        if (queue.size() < MaximumQueued) changedAt[keyOf(x, y, z)] = clock;
        if (changedAt.size() > 2 * MaximumQueued) changedAt.clear();
"""))

EDITS.append(("update loop",
"""            const Entry entry = queue.front();
            queue.pop_front();
            scheduled.erase(keyOf(entry.x, entry.y, entry.z));
            tick(world, entry.x, entry.y, entry.z);
""",
"""            const Entry entry = queue.front();
            queue.pop_front();
            const std::uint64_t key = keyOf(entry.x, entry.y, entry.z);
            const auto changed = changedAt.find(key);
            if (changed != changedAt.end()) {
                const float when = changed->second;
                changedAt.erase(changed);
                if (when > entry.created) {
                    // WATER_MC: the cell changed after this tick was queued (it was empty,
                    // a neighbour had only asked it to look again). Tick it one full delay
                    // after the change, like Minecraft's fluid ticks.
                    insertSorted({entry.x, entry.y, entry.z, when + TickSeconds, when});
                    continue;
                }
            }
            scheduled.erase(key);
            tick(world, entry.x, entry.y, entry.z);
"""))

EDITS.append(("update condition",
"                            && queue.front().due <= clock; ++count) {\n",
"                            && queue.front().due <= clock + 0.0005f; ++count) {   // WATER_MC: no float drift\n"))

EDITS.append(("Entry",
"""    struct Entry {
        int x;
        int y;
        int z;
        float due;
    };
""",
"""    struct Entry {
        int x;
        int y;
        int z;
        float due;
        float created;   // WATER_MC: clock when it was queued
    };
"""))

EDITS.append(("keyOf",
"""    static std::uint64_t keyOf(int x, int y, int z) {
        constexpr std::int64_t bias = 1 << 21;
        return (static_cast<std::uint64_t>(x + bias) << 42)
            | (static_cast<std::uint64_t>(z + bias) << 21)
            | static_cast<std::uint64_t>(y);
    }
""",
"""    // WATER_MC: three separate 21-bit fields (the old key let x and z overlap).
    static std::uint64_t keyOf(int x, int y, int z) {
        constexpr std::int64_t bias = 1 << 20;
        constexpr std::uint64_t mask = (1ULL << 21) - 1;
        return ((static_cast<std::uint64_t>(x + bias) & mask) << 42)
            | ((static_cast<std::uint64_t>(z + bias) & mask) << 21)
            | (static_cast<std::uint64_t>(y) & mask);
    }

    // Keeps the queue sorted by due time (new entries almost always belong at the back).
    void insertSorted(const Entry& entry) {
        auto position = queue.end();
        while (position != queue.begin() && (position - 1)->due > entry.due) --position;
        queue.insert(position, entry);
    }
"""))

EDITS.append(("schedule",
"            queue.push_back({x, y, z, clock + TickSeconds});\n",
"            queue.push_back({x, y, z, clock + TickSeconds, clock});\n"))

EDITS.append(("members",
"    std::unordered_set<std::uint64_t> scheduled;\n",
"    std::unordered_set<std::uint64_t> scheduled;\n"
"    std::unordered_map<std::uint64_t, float> changedAt;   // WATER_MC\n"))

OLD_SPREAD = """    void spreadSides(World& world, int x, int y, int z, Block here) {
        const int outgoing = here == Block::WaterFall ? 7 : amount(here) - 1;
        if (outgoing <= 0) return;
        for (const auto& direction : Horizontal) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            Block target = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, target)) continue;
            if (!canFlowInto(target, outgoing, false)) continue;
            world.setBlockAtWorld(nx, y, nz, makeWaterFlow(8 - outgoing));
        }
    }
"""

NEW_SPREAD = """    // WATER_MC: Minecraft looks up to 4 blocks ahead for a drop and flows towards it.
    static constexpr int SlopeFindDistance = 4;
    static constexpr int SlopeRange = SlopeFindDistance + 2;

    // Minecraft's canHoldFluid: can this cell take water at all?
    static bool canHoldWater(Block block) {
        if (block == Block::Air || block == Block::Fire || block == Block::SnowLayer) return true;
        if (isPlantBlock(block)) return !isSeagrassBlock(block) && !isTallPlant(block);
        return isFlowingWater(block);
    }

    struct SlopeSearch {
        const World& world;
        int originX;
        int originZ;
        int y;
        signed char holes[2 * SlopeRange + 1][2 * SlopeRange + 1];

        SlopeSearch(const World& worldToSearch, int x, int level, int z)
            : world(worldToSearch), originX(x), originZ(z), y(level) {
            for (auto& row : holes) {
                for (auto& cell : row) cell = -1;
            }
        }

        // Minecraft's isWaterHole: the block under (x, y, z) is water or can take water.
        bool isHole(int x, int z) {
            signed char& cached = holes[x - originX + SlopeRange][z - originZ + SlopeRange];
            if (cached < 0) {
                Block below = Block::Air;
                bool hole = false;
                if (world.tryGetBlockAtWorld(x, y - 1, z, below)) {
                    hole = isAnyWater(below) || isSeagrassBlock(below)
                        || canFlowInto(below, 8, true);
                }
                cached = hole ? 1 : 0;
            }
            return cached == 1;
        }

        // Minecraft's getSlopeDistance: steps to the closest hole, 1000 when there is none.
        int distance(int x, int z, int steps, int from) {
            int best = 1000;
            for (int direction = 0; direction < 4; ++direction) {
                if (direction == from) continue;
                const int nx = x + Horizontal[direction][0];
                const int nz = z + Horizontal[direction][1];
                Block neighbour = Block::Air;
                if (!world.tryGetBlockAtWorld(nx, y, nz, neighbour)) continue;
                if (isSourceBlock(neighbour) || !canHoldWater(neighbour)) continue;
                if (isHole(nx, nz)) return steps;
                if (steps < SlopeFindDistance) {
                    best = std::min(best, distance(nx, nz, steps + 1, direction ^ 1));
                }
            }
            return best;
        }
    };

    void spreadSides(World& world, int x, int y, int z, Block here) {
        const int outgoing = here == Block::WaterFall ? 7 : amount(here) - 1;
        if (outgoing <= 0) return;
        // Only the directions with the closest drop (all four when there is none).
        SlopeSearch search(world, x, y, z);
        bool allowed[4] = {false, false, false, false};
        int closest = 1000;
        for (int direction = 0; direction < 4; ++direction) {
            const int nx = x + Horizontal[direction][0];
            const int nz = z + Horizontal[direction][1];
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, neighbour)) continue;
            if (isSourceBlock(neighbour) || !canHoldWater(neighbour)) continue;
            const int distance = search.isHole(nx, nz)
                ? 0 : search.distance(nx, nz, 1, direction ^ 1);
            if (distance < closest) {
                for (bool& flag : allowed) flag = false;
                closest = distance;
            }
            if (distance <= closest) allowed[direction] = true;
        }
        for (int direction = 0; direction < 4; ++direction) {
            if (!allowed[direction]) continue;
            const int nx = x + Horizontal[direction][0];
            const int nz = z + Horizontal[direction][1];
            Block target = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, target)) continue;
            if (!canFlowInto(target, outgoing, false)) continue;
            world.setBlockAtWorld(nx, y, nz, makeWaterFlow(8 - outgoing));
        }
    }
"""
EDITS.append(("spreadSides", OLD_SPREAD, NEW_SPREAD))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    path = args.root.resolve() / "src" / "WaterFlow.hpp"
    backup = path.with_name("WaterFlow.hpp.before_water_mc")

    if args.undo:
        if not backup.exists():
            print("Nothing to undo: no backup found.")
            return 1
        shutil.copy2(backup, path)
        print("WaterFlow.hpp restored from", backup.name)
        return 0

    if not path.exists():
        print("src/WaterFlow.hpp not found (run from the project root)")
        return 1
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied (use --undo first).")
        return 0
    for name, anchor, _ in EDITS:
        if text.count(anchor) != 1:
            print(f"NOTHING CHANGED: the anchor '{name}' was not found exactly once. "
                  "Send me src/WaterFlow.hpp.")
            return 1
    for _, anchor, new in EDITS:
        text = text.replace(anchor, new)
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print("Done. Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
