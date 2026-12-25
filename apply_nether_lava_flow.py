#!/usr/bin/env python3
"""NETHER_LAVA_FLOW: Nether lava flows like overworld lava.
 - nether::Block gets LavaFlow1, LavaFlow2, LavaFlow3, LavaFall (appended at the END of the enum); isLiquid() covers them
 - new nether/NetherLavaFlow.hpp: same rules as the overworld LavaFlow (tick every 1.5 s, falls first, spreads 3 blocks,
   flows dry up when their source is gone, no infinite sources)
 - mining / explosions / placing a block next to lava wakes the lava up; changed chunks are re-meshed
 - flowing lava uses the same lava texture as the sea
Edits: NetherChunk.hpp, NetherTextureAtlas.hpp, NetherGame.cpp (+ new NetherLavaFlow.hpp).
Run from the project root. Options: --dry-run. Idempotent (marker NETHER_LAVA_FLOW). Backups: *.before_nether_lava_flow"""
import re
import sys
from pathlib import Path

MARK = "NETHER_LAVA_FLOW"
BACKUP = ".before_nether_lava_flow"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def find_root():
    for c in (Path.cwd(), Path(__file__).resolve().parent):
        if (c / "src" / "main.cpp").exists():
            return c
    die("src/main.cpp not found - run from the project root.")


def locate(root, name):
    hits = [h for h in root.rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1).")
    return hits[0]


def once(t, anchor, label):
    n = t.count(anchor)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {anchor[:80]!r}")


def after(t, anchor, add, label):
    once(t, anchor, label)
    return t.replace(anchor, anchor + add, 1)


def before(t, anchor, add, label):
    once(t, anchor, label)
    return t.replace(anchor, add + anchor, 1)


def rep(t, old, new, label):
    once(t, old, label)
    return t.replace(old, new, 1)


def t_chunk(t):
    m = re.search(r"\n    BlazeSpawner([^\n]*)\n\};", t)
    if m is None or t.count("    BlazeSpawner") != 1:
        raise ValueError("NetherChunk.hpp: last enum entry 'BlazeSpawner' not found")
    comment = m.group(1)
    new_enum = ("\n    BlazeSpawner," + comment + "\n    LavaFlow1,   // " + MARK +
                ": flowing lava, 1 = strongest\n    LavaFlow2,\n    LavaFlow3,\n"
                "    LavaFall     // falling lava\n};")
    t = t[:m.start()] + new_enum + t[m.end():]
    t = rep(t, "inline bool isLiquid(Block block) { return block == Block::Lava; }\n",
            "inline bool isFlowingLava(Block block) {   // " + MARK + "\n"
            "    return block == Block::LavaFlow1 || block == Block::LavaFlow2\n"
            "        || block == Block::LavaFlow3 || block == Block::LavaFall;\n}\n"
            "inline bool isLiquid(Block block) { return block == Block::Lava || isFlowingLava(block); }\n"
            "inline int lavaFlowLevel(Block block) {   // 1..3, 0 for anything else\n"
            "    return block == Block::LavaFlow1 ? 1 : block == Block::LavaFlow2 ? 2\n"
            "        : block == Block::LavaFlow3 ? 3 : 0;\n}\n"
            "inline Block makeLavaFlow(int level) {\n"
            "    return level <= 1 ? Block::LavaFlow1 : level == 2 ? Block::LavaFlow2 : Block::LavaFlow3;\n}\n",
            "NetherChunk.hpp isLiquid")
    t = rep(t, "    return block == Block::Glowstone || block == Block::Lava\n",
            "    return block == Block::Glowstone || isLiquid(block)\n", "NetherChunk.hpp emitsLight")
    return t


def t_atlas(t):
    return after(t, "    case Block::Lava: return TextureTile::Lava;\n",
                 "    case Block::LavaFlow1:   // " + MARK + "\n    case Block::LavaFlow2:\n"
                 "    case Block::LavaFlow3:\n    case Block::LavaFall: return TextureTile::Lava;\n",
                 "NetherTextureAtlas.hpp Lava case")


def t_game(t):
    t = before(t, '#include "NetherPlayer.hpp"\n', '#include "NetherLavaFlow.hpp"   // ' + MARK + '\n',
               "NetherGame.cpp include")
    t = after(t, "        if (meshQueued.insert(position).second) meshQueue.push_back(position);\n    };\n",
              f"    nether::LavaFlow lavaFlow;   // {MARK}\n", "NetherGame.cpp queueMesh")
    # simulation tick right after the player moved
    anchor = "        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);\n"
    tick = f"""        {{   // {MARK}: lava flows, changed chunks are re-meshed
            lavaFlow.update(
                deltaTime,
                [&](int x, int y, int z) {{ return blockAt(chunks, x, y, z); }},
                [&](int x, int y, int z, nether::Block block) {{
                    if (y < 0 || y >= nether::Chunk::Height) return false;
                    const int cx = floorDivide(x, nether::Chunk::Size);
                    const int cz = floorDivide(z, nether::Chunk::Size);
                    const auto it = chunks.find({{cx, cz}});
                    if (it == chunks.end()) return false;
                    const int lx = x - cx * nether::Chunk::Size;
                    const int lz = z - cz * nether::Chunk::Size;
                    if (!it->second.data->set(lx, y, lz, block)) return false;
                    it->second.edited = true;
                    queueMesh({{cx, cz}});
                    if (lx == 0) queueMesh({{cx - 1, cz}});
                    if (lx == nether::Chunk::Size - 1) queueMesh({{cx + 1, cz}});
                    if (lz == 0) queueMesh({{cx, cz - 1}});
                    if (lz == nether::Chunk::Size - 1) queueMesh({{cx, cz + 1}});
                    return true;
                }});
        }}
"""
    t = after(t, anchor, tick, "NetherGame.cpp player.update")
    # wake-up hooks
    t = after(t, "                        blockSounds.playBreak(brokenBlock);\n",
              f"                        lavaFlow.notify(aimedBlock.x, aimedBlock.y, aimedBlock.z);   // {MARK}\n",
              "NetherGame.cpp mining")
    t = before(t, "                    chunkIt->second.edited = true;\n                    touched.insert({chunkX, chunkZ});\n",
               f"                    lavaFlow.notify(blockX, blockY, blockZ);   // {MARK}\n",
               "NetherGame.cpp explosion removeBlock")
    placed = "                            placeIt->second.edited = true;\n"
    if t.count(placed) == 1:   # only when apply_nether_place.py was applied
        t = t.replace(placed, placed + f"                            lavaFlow.notify(placeCell.x, placeCell.y, placeCell.z);   // {MARK}\n", 1)
    # the player's lava test must count flowing lava too (apply_nether_lava.py, older text)
    old = ("                return blockAt(chunks, static_cast<int>(std::floor(x)),\n"
           "                               static_cast<int>(std::floor(y)),\n"
           "                               static_cast<int>(std::floor(z))) == nether::Block::Lava;")
    if t.count(old) == 1:
        t = t.replace(old, "                return nether::isLiquid(blockAt(chunks, static_cast<int>(std::floor(x)),\n"
                           "                                                static_cast<int>(std::floor(y)),\n"
                           "                                                static_cast<int>(std::floor(z))));", 1)
    return t


FLOW = r'''#pragma once

// NETHER_LAVA_FLOW: lava that spreads in the Nether, same rules as the overworld LavaFlow.
// Lava is the source, LavaFlow1..3 are flowing cells (1 = strongest), LavaFall is falling lava.
// A tick every 1.5 s; it falls first, then spreads sideways one level weaker per block (3 blocks),
// flows dry up when their source is gone, and there are no infinite sources.
// Nothing moves until a block next to lava changes (notify()).

#include "NetherChunk.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <unordered_set>

namespace nether {

class LavaFlow {
public:
    static constexpr float TickSeconds = 1.5f;
    static constexpr int MaximumTicksPerFrame = 100;
    static constexpr std::size_t MaximumQueued = 8000;

    // A block changed at (x, y, z): the lava cells around it look at it again.
    void notify(int x, int y, int z) {
        constexpr int offsets[7][3] = {{0, 0, 0}, {-1, 0, 0}, {1, 0, 0}, {0, 1, 0},
                                       {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets) schedule(x + offset[0], y + offset[1], z + offset[2]);
    }

    // get(x, y, z) -> Block, set(x, y, z, Block) -> bool (false when the chunk is not loaded).
    template <class Get, class Set>
    void update(float deltaTime, Get get, Set set) {
        if (!(deltaTime > 0.0f)) return;
        clock += std::min(deltaTime, 0.1f);
        for (int count = 0; count < MaximumTicksPerFrame && !queue.empty()
                            && queue.front().due <= clock; ++count) {
            const Entry entry = queue.front();
            queue.pop_front();
            scheduled.erase(keyOf(entry.x, entry.y, entry.z));
            tick(get, set, entry.x, entry.y, entry.z);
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
        constexpr std::int64_t bias = 1 << 20;
        constexpr std::uint64_t mask = (1ULL << 21) - 1;
        return ((static_cast<std::uint64_t>(x + bias) & mask) << 42)
            | ((static_cast<std::uint64_t>(z + bias) & mask) << 21)
            | (static_cast<std::uint64_t>(y) & mask);
    }

    void schedule(int x, int y, int z) {
        if (y < 0 || y >= Chunk::Height || queue.size() >= MaximumQueued) return;
        if (scheduled.insert(keyOf(x, y, z)).second) queue.push_back({x, y, z, clock + TickSeconds});
    }

    // 4 = a source or falling lava, 4 - level for flowing lava, 0 = no lava.
    static int amount(Block block) {
        if (block == Block::Lava || block == Block::LavaFall) return 4;
        if (isFlowingLava(block)) return 4 - lavaFlowLevel(block);
        return 0;
    }

    static bool canFlowInto(Block target, int wanted) {
        if (target == Block::Air || isPlant(target)) return true;
        if (isFlowingLava(target) && target != Block::LavaFall) return amount(target) < wanted;
        return false;
    }

    template <class Set>
    void put(Set& set, int x, int y, int z, Block block) {
        if (set(x, y, z, block)) notify(x, y, z);   // wakes up the neighbours
    }

    template <class Get, class Set>
    void tick(Get& get, Set& set, int x, int y, int z) {
        Block here = get(x, y, z);
        if (!isLiquid(here)) return;
        if (here != Block::Lava) {
            const Block updated = newState(get, x, y, z);
            if (updated != here) {
                put(set, x, y, z, updated);
                if (updated == Block::Air) return;
                here = updated;
            }
        }
        spread(get, set, x, y, z, here);
    }

    // What this (non-source) lava cell should be, given its neighbours.
    template <class Get>
    static Block newState(Get& get, int x, int y, int z) {
        if (amount(get(x, y + 1, z)) > 0) return Block::LavaFall;
        int highest = 0;
        for (const auto& direction : Horizontal) {
            const Block neighbour = get(x + direction[0], y, z + direction[1]);
            if (neighbour == Block::LavaFall) {
                // falling lava feeds the sides only where it lands (nothing flowable below it)
                const Block under = get(x + direction[0], y - 1, z + direction[1]);
                if (canFlowInto(under, 4) || isLiquid(under)) continue;
            }
            highest = std::max(highest, amount(neighbour));
        }
        const int strength = highest - 1;
        return strength <= 0 ? Block::Air : makeLavaFlow(4 - strength);
    }

    template <class Get, class Set>
    void spread(Get& get, Set& set, int x, int y, int z, Block here) {
        if (y <= 0) return;
        const Block below = get(x, y - 1, z);
        if (canFlowInto(below, 4)) {
            put(set, x, y - 1, z, Block::LavaFall);
            return;
        }
        if (isFlowingLava(below) && below != Block::LavaFall) {
            put(set, x, y - 1, z, Block::LavaFall);   // a weaker flow under us becomes falling lava
            return;
        }
        if (below == Block::LavaFall) return;   // already pouring down: do not spread sideways
        const int outgoing = here == Block::LavaFall ? 3 : amount(here) - 1;
        if (outgoing <= 0) return;
        for (const auto& direction : Horizontal) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            if (!canFlowInto(get(nx, y, nz), outgoing)) continue;
            put(set, nx, y, nz, makeLavaFlow(4 - outgoing));
        }
    }

    float clock{0.0f};
    std::deque<Entry> queue;
    std::unordered_set<std::uint64_t> scheduled;
};

}
'''


def main():
    root = find_root()
    chunk_path = locate(root, "NetherChunk.hpp")
    flow_path = chunk_path.parent / "NetherLavaFlow.hpp"
    plan = [(chunk_path, t_chunk), (locate(root, "NetherTextureAtlas.hpp"), t_atlas),
            (locate(root, "NetherGame.cpp"), t_game)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die(f"Partly applied already - restore the *{BACKUP} files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path.relative_to(root)}")
        if not DRY:
            bk = path.with_name(path.name + BACKUP)
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{'would write' if DRY else 'wrote'}: {flow_path.relative_to(root)}")
    if not DRY:
        flow_path.write_text(FLOW, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
