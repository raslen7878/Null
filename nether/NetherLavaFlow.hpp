#pragma once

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
