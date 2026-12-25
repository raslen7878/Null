#!/usr/bin/env python3
"""apply_water_flow.py - water that spreads, Minecraft style.

New block ids (appended after the last one in your Block enum):
  WaterFlow1 ... WaterFlow7  flowing water, level 1 (strongest) to 7 (weakest, thinnest)
  WaterFall                   falling water (a full-height column)
  Water                       stays the SOURCE block (lakes, oceans, rivers are unchanged)

Rules (the same as Minecraft's, simplified):
  * water flows DOWN first; when something solid is under it, it spreads sideways and gets
    one level weaker with every block (7 blocks at most);
  * when its source is removed the flow dries up again, one level at a time;
  * two source blocks side by side (with ground under the gap) make a NEW source;
  * water flowing into plants / fire replaces them (fire goes out); solid blocks stop it;
  * a tick every 0.25 s; at most 400 water updates per frame.
  * Lakes do not move by themselves: they react when a block next to them changes
    (you dig a wall, break the ground under a source, place or remove a block).
Rendering: a flow cell is drawn lower the weaker it is; steps between cells show a side face.
Swimming works in flowing water too. Fire burn time is cleared when you are in water.

Edits: Chunk.hpp, Chunk.cpp, World.hpp, World.cpp, WorldSave.cpp, BlockRaycast.cpp,
BlockInteraction.cpp, main.cpp, and a new header src/WaterFlow.hpp (no CMake change).
Run from the project root:
    python3 apply_water_flow.py --dry-run
    python3 apply_water_flow.py
Backups: <name>.before_water_flow. Nothing is written unless ALL required anchors are found.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

TAG = "before_water_flow"


class Edit:
    def __init__(self, label, kind, find, replace, marker, required=True):
        self.label, self.kind, self.find, self.replace = label, kind, find, replace
        self.marker, self.required = marker, required


def lit(label, find, replace, marker, required=True):
    return Edit(label, "lit", find, replace, marker, required)


def rx(label, pattern, replace, marker, required=True):
    return Edit(label, "rx", pattern, replace, marker, required)


def fn(label, function, marker):
    return Edit(label, "fn", None, function, marker)


def add_water_ids(text):
    match = re.search(r"(enum class Block\s*:\s*unsigned char\s*\{)(.*?)(\n\};)", text, re.S)
    if not match:
        return None
    lines = match.group(2).rstrip().split("\n")
    for index in range(len(lines) - 1, -1, -1):
        code, separator, comment = lines[index].partition("//")
        if code.strip():
            code = code.rstrip()
            if not code.endswith(","):
                code += ","
            lines[index] = code + ((" " + separator + comment) if separator else "")
            break
    else:
        return None
    body = "\n".join(lines) + (
        "\n    // WATER_FLOW: flowing water (level 1 = strongest ... 7), then falling water.\n"
        "    WaterFlow1, WaterFlow2, WaterFlow3, WaterFlow4, WaterFlow5, WaterFlow6, WaterFlow7,\n"
        "    WaterFall")
    return text[:match.start(2)] + body + text[match.end(2):]


def set_max_block_id(text):
    pattern = r"(MaximumBlockId\s*=\s*static_cast<std::uint8_t>\()Block::\w+(\))"
    if len(re.findall(pattern, text)) != 1:
        return None
    return re.sub(pattern, lambda m: m.group(1) + "Block::WaterFall" + m.group(2), text)


WATER_HELPERS = '''\
// WATER_FLOW: Water is the source block; flowing water has 7 levels (1 = strongest) and
// WaterFall is falling water. Seagrass cells count as water for swimming (isWaterBlock).
inline bool isFlowingWater(Block block) {
    return block >= Block::WaterFlow1 && block <= Block::WaterFall;
}
inline bool isAnyWater(Block block) {   // source or flowing, not seagrass
    return block == Block::Water || isFlowingWater(block);
}
inline int waterFlowLevel(Block block) {   // 1..7, 0 for the source / falling water
    return block >= Block::WaterFlow1 && block <= Block::WaterFlow7
        ? static_cast<int>(block) - static_cast<int>(Block::WaterFlow1) + 1 : 0;
}
inline Block makeWaterFlow(int level) {
    const int clamped = level < 1 ? 1 : (level > 7 ? 7 : level);
    return static_cast<Block>(static_cast<int>(Block::WaterFlow1) + clamped - 1);
}
inline float waterSurfaceHeight(Block block) {
    if (block == Block::Water) return 14.0f / 16.0f;
    if (block == Block::WaterFall) return 1.0f;
    return (14.0f / 16.0f) * static_cast<float>(8 - waterFlowLevel(block)) / 8.0f;
}
inline bool isWaterBlock(Block block) {
    return isAnyWater(block) || isSeagrassBlock(block);
}'''

WATER_MESH = '''\
if (isAnyWater(block)) {
                        // WATER_GEN / WATER_FLOW: translucent faces go to their own vertex
                        // list. The surface follows the flow level; water under water is full.
                        const auto surface = [&](int cellX, int cellZ, Block cell) {
                            return isAnyWater(blockAt(cellX, y + 1, cellZ))
                                ? 1.0f : waterSurfaceHeight(cell);
                        };
                        const float waterHeight = surface(worldX, worldZ, block);
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor = blockAt(
                                worldX + directions[face][0], y + directions[face][1],
                                worldZ + directions[face][2]);
                            bool visible = neighbor == Block::Air
                                || (isPlantBlock(neighbor) && !isSeagrassBlock(neighbor))
                                || neighbor == Block::SnowLayer;   // SEAGRASS
                            if (!visible && face != static_cast<int>(BlockFace::Top)
                                && face != static_cast<int>(BlockFace::Bottom)
                                && isAnyWater(neighbor)) {
                                // A lower neighbouring water cell exposes this cell's side.
                                visible = surface(worldX + directions[face][0],
                                                  worldZ + directions[face][2], neighbor)
                                    < waterHeight - 0.001f;
                            }
                            if (!visible) continue;
                            addLayerFace(waterVertices, static_cast<float>(worldX),
                                         static_cast<float>(y), static_cast<float>(worldZ),
                                         face, TextureTile::Water,
                                         blockFaceLight(static_cast<BlockFace>(face),
                                             columnSkyLight[static_cast<std::size_t>(y)]),
                                         waterHeight);
                        }
                        continue;
                    }'''

WATER_FLOW_HPP = '''\
#pragma once

// WATER_FLOW: water that spreads. Water is the source block, WaterFlow1..7 are flowing
// cells (level 1 = strongest) and WaterFall is falling water. The rules are Minecraft's:
// water falls first; when something solid is below it spreads sideways, one level weaker
// per block; flows dry up when their source is gone; two side-by-side sources over solid
// ground make a new source. Nothing moves until a block next to water changes
// (World::onBlockChanged calls notify()).

#include "Chunk.hpp"
#include "World.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <unordered_set>

class WaterFlow {
public:
    static constexpr float TickSeconds = 0.25f;
    static constexpr int MaximumTicksPerFrame = 400;
    static constexpr std::size_t MaximumQueued = 20000;

    // A block changed at (x, y, z): the water cells around it look at it again.
    void notify(int x, int y, int z) {
        constexpr int offsets[7][3] = {{0, 0, 0}, {-1, 0, 0}, {1, 0, 0}, {0, 1, 0},
                                       {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets) {
            schedule(x + offset[0], y + offset[1], z + offset[2]);
        }
    }

    void update(World& world, float deltaTime) {
        if (!(deltaTime > 0.0f)) return;
        clock += std::min(deltaTime, 0.1f);
        for (int count = 0; count < MaximumTicksPerFrame && !queue.empty()
                            && queue.front().due <= clock; ++count) {
            const Entry entry = queue.front();
            queue.pop_front();
            scheduled.erase(keyOf(entry.x, entry.y, entry.z));
            tick(world, entry.x, entry.y, entry.z);
        }
    }

    std::size_t pending() const { return queue.size(); }

private:
    struct Entry {
        int x;
        int y;
        int z;
        float due;
    };

    static constexpr int Horizontal[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};

    static std::uint64_t keyOf(int x, int y, int z) {
        constexpr std::int64_t bias = 1 << 21;
        return (static_cast<std::uint64_t>(x + bias) << 42)
            | (static_cast<std::uint64_t>(z + bias) << 21)
            | static_cast<std::uint64_t>(y);
    }

    void schedule(int x, int y, int z) {
        if (y < 0 || y >= Chunk::Height || queue.size() >= MaximumQueued) return;
        if (scheduled.insert(keyOf(x, y, z)).second) {
            queue.push_back({x, y, z, clock + TickSeconds});
        }
    }

    // 8 = a source or falling water, 8 - level for flowing water, 0 = no water.
    static int amount(Block block) {
        if (block == Block::Water || block == Block::WaterFall || isSeagrassBlock(block)) {
            return 8;
        }
        if (isFlowingWater(block)) return 8 - waterFlowLevel(block);
        return 0;
    }

    static bool isSourceBlock(Block block) {
        return block == Block::Water || isSeagrassBlock(block);
    }

    static bool isTallPlant(Block block) {
        return block == Block::TallGrass || block == Block::TallGrassTop
            || block == Block::LargeFern || block == Block::LargeFernTop
            || block == Block::Lilac || block == Block::LilacTop
            || block == Block::Peony || block == Block::PeonyTop
            || block == Block::RoseBush || block == Block::RoseBushTop
            || block == Block::Sunflower || block == Block::SunflowerTop
            || block == Block::TallSeagrass || block == Block::TallSeagrassTop;
    }

    // Can water of strength `wanted` move into a cell holding `target`?
    static bool canFlowInto(Block target, int wanted, bool falling) {
        if (target == Block::Air || target == Block::Fire || target == Block::SnowLayer) {
            return true;
        }
        if (isPlantBlock(target)) return !isSeagrassBlock(target) && !isTallPlant(target);
        if (isFlowingWater(target)) {
            if (target == Block::WaterFall) return false;
            return falling || amount(target) < wanted;
        }
        return false;
    }

    // What this (non-source) water cell should be, given its neighbours.
    static Block newState(const World& world, int x, int y, int z) {
        int highest = 0;
        int sources = 0;
        for (const auto& direction : Horizontal) {
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(x + direction[0], y, z + direction[1], neighbour)) {
                continue;
            }
            const int strength = amount(neighbour);
            if (strength == 0) continue;
            if (isSourceBlock(neighbour)) ++sources;
            highest = std::max(highest, strength);
        }
        Block below = Block::Air;
        world.tryGetBlockAtWorld(x, y - 1, z, below);
        if (sources >= 2 && (world.isSolidAtBlock(x, y - 1, z) || below == Block::Water)) {
            return Block::Water;
        }
        Block above = Block::Air;
        if (world.tryGetBlockAtWorld(x, y + 1, z, above) && amount(above) > 0) {
            return Block::WaterFall;
        }
        const int strength = highest - 1;
        return strength <= 0 ? Block::Air : makeWaterFlow(8 - strength);
    }

    void tick(World& world, int x, int y, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here)) return;
        if (here != Block::Water && !isFlowingWater(here)) return;
        if (here != Block::Water) {
            const Block updated = newState(world, x, y, z);
            if (updated != here) {
                world.setBlockAtWorld(x, y, z, updated);   // wakes up the neighbours
                if (updated == Block::Air) return;
                here = updated;
            }
        }
        spread(world, x, y, z, here);
    }

    void spread(World& world, int x, int y, int z, Block here) {
        Block below = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y - 1, z, below)) return;
        if (canFlowInto(below, 8, true)) {
            world.setBlockAtWorld(x, y - 1, z, Block::WaterFall);
            int sources = 0;
            for (const auto& direction : Horizontal) {
                Block neighbour = Block::Air;
                if (world.tryGetBlockAtWorld(x + direction[0], y, z + direction[1], neighbour)
                    && isSourceBlock(neighbour)) {
                    ++sources;
                }
            }
            if (sources >= 3) spreadSides(world, x, y, z, here);
            return;
        }
        const bool overWater = isAnyWater(below) || isSeagrassBlock(below);
        if (here == Block::Water || !overWater) spreadSides(world, x, y, z, here);
    }

    void spreadSides(World& world, int x, int y, int z, Block here) {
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

    float clock{0.0f};
    std::deque<Entry> queue;
    std::unordered_set<std::uint64_t> scheduled;
};
'''

EDITS = {
    "src/Chunk.hpp": [
        fn("block ids", add_water_ids, "WaterFlow1, WaterFlow2"),
        rx("water helpers", r"inline bool isWaterBlock\(Block block\) \{\s*return block == Block::Water \|\| isSeagrassBlock\(block\);\s*\}",
           WATER_HELPERS, "inline bool isAnyWater("),
        rx("sky light", r"if \(block == Block::Water\) return incomingLight \* 0\.8f;",
           "if (isAnyWater(block)) return incomingLight * 0.8f;", "if (isAnyWater(block)) return incomingLight"),
        rx("ambient occlusion", r"&& block != Block::Water;", "&& !isAnyWater(block);",
           "&& !isAnyWater(block);"),
        rx("other water checks", r"other == Block::Water", "isAnyWater(other)", "isAnyWater(other)"),
        rx("water mesh",
           r"if \(block == Block::Water\) \{\s*// WATER_GEN: translucent faces go to their own vertex list\..*?continue;\s*\}",
           WATER_MESH, "WATER_FLOW: translucent faces"),
        rx("faces next to water", r"\|\| neighbor == Block::Water   // WATER_GEN",
           "|| isAnyWater(neighbor)   // WATER_GEN", "|| isAnyWater(neighbor)"),
    ],
    "src/Chunk.cpp": [
        rx("water tile", r"if \(block == Block::Water\) return TextureTile::Water;",
           "if (isAnyWater(block)) return TextureTile::Water;", "if (isAnyWater(block)) return TextureTile::Water;"),
    ],
    "src/World.hpp": [
        lit("include functional", "#include <exception>", "#include <exception>\n#include <functional>",
            "#include <functional>"),
        lit("block change hook", "static constexpr int RenderRadius = 6;",
            "static constexpr int RenderRadius = 6;\n"
            "    // WATER_FLOW: called (on the main thread) after every successful setBlockAtWorld.\n"
            "    std::function<void(int, int, int)> onBlockChanged;",
            "onBlockChanged;"),
    ],
    "src/World.cpp": [
        rx("call the hook",
           r"if \(localZ == Chunk::Size - 1\) queueMesh\(\{chunkX, chunkZ \+ 1\}\);\s*\n    return true;\n\}",
           "if (localZ == Chunk::Size - 1) queueMesh({chunkX, chunkZ + 1});\n"
           "    if (onBlockChanged) onBlockChanged(worldX, blockY, worldZ);   // WATER_FLOW\n"
           "    return true;\n}", "onBlockChanged(worldX, blockY, worldZ)"),
        rx("flowing water is not solid", r"&& block != Block::Water;   // WATER_GEN",
           "&& !isAnyWater(block);   // WATER_GEN", "&& !isAnyWater(block);   // WATER_GEN"),
    ],
    "src/WorldSave.cpp": [
        fn("max block id", set_max_block_id, "Block::WaterFall)"),
    ],
    "src/BlockRaycast.cpp": [
        rx("rays pass through all water", r"block != Block::Air && block != Block::Water\)",
           "block != Block::Air && !isAnyWater(block))", "!isAnyWater(block))"),
    ],
    "src/BlockInteraction.cpp": [
        rx("build into flowing water", r"destination != Block::Water\)\)",
           "!isAnyWater(destination)))", "!isAnyWater(destination)))"),
    ],
    "src/main.cpp": [
        rx("include", r'#include "WaterAnimation\.hpp"[^\n]*',
           '@@\n#include "WaterFlow.hpp"   // WATER_FLOW', '#include "WaterFlow.hpp"'),
        lit("create and hook", "World world(worldDirectory, requestedSeed);",
            "WaterFlow waterFlow;   // WATER_FLOW\n"
            "    World world(worldDirectory, requestedSeed);\n"
            "    world.onBlockChanged = [&waterFlow](int x, int y, int z) {\n"
            "        waterFlow.notify(x, y, z);\n"
            "    };", "WaterFlow waterFlow;"),
        rx("update every frame", r"waterAnimation\.update\(deltaTime\);[^\n]*",
           "@@\n        waterFlow.update(world, deltaTime);   // WATER_FLOW",
           "waterFlow.update(world, deltaTime);"),
        lit("water puts out the burning", "if (fireBurnTimer > 0.0f) {",
            "if (player.inWater()) fireBurnTimer = 0.0f;   // WATER_FLOW\n        if (fireBurnTimer > 0.0f) {",
            "player.inWater()) fireBurnTimer", required=False),
    ],
}


def apply_edit(text, edit):
    if edit.marker in text:
        return text, "skipped"
    if edit.kind == "fn":
        result = edit.replace(text)
        return (text, "missing") if result is None else (result, "applied")
    if edit.kind == "rx":
        flags = re.S if "water mesh" == edit.label else 0
        count = len(re.findall(edit.find, text, flags))
        if edit.label == "other water checks":
            if count == 0:
                return text, "missing"
        elif count != 1:
            return text, "missing"
        return re.sub(edit.find, lambda m: edit.replace.replace("@@", m.group(0)), text,
                      flags=flags), "applied"
    if text.count(edit.find) != 1:
        return text, "missing"
    return text.replace(edit.find, edit.replace), "applied"


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    new_contents, problems = {}, []
    print("Checking anchors...")
    for relative, edits in EDITS.items():
        path = root / relative
        if not path.exists():
            problems.append(f"{relative}: file not found")
            continue
        text = original = path.read_text(encoding="utf-8")
        for edit in edits:
            text, status = apply_edit(text, edit)
            if status == "missing" and not edit.required:
                status = "n/a"
            print(f"  {status:8} {relative}: {edit.label}")
            if status == "missing":
                problems.append(f"{relative}: anchor '{edit.label}' not found as expected")
        if text != original:
            new_contents[path] = text
    if problems:
        print("\nNOTHING WAS CHANGED. Problems:")
        for p in problems:
            print("  - " + p)
        print("\nSend me the files named above (current version) and I will fix the anchors.")
        return 1
    if args.dry_run:
        print(f"\nDry run OK: {len(new_contents)} file(s) would change, WaterFlow.hpp would be created.")
        return 0
    for path, text in new_contents.items():
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"  wrote {path.relative_to(root)}")
    (root / "src" / "WaterFlow.hpp").write_text(WATER_FLOW_HPP, encoding="utf-8")
    print("  wrote src/WaterFlow.hpp")
    print("\nDone. Rebuild:  cmake --build build")
    print("Test: dig the shore next to a lake (water pours in), or break the ground under a")
    print("source. Remove the source and the flow dries up.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
