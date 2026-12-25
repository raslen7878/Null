#pragma once

// LAVA: lava that spreads. Lava is the source, LavaFlow1..3 are flowing cells (1 = strongest) and
// LavaFall is falling lava. Like water but slower (one tick every 1.5 s) and shorter (3 blocks): it
// falls first, then spreads sideways one level weaker per block, flows dry up when their source is
// gone, and there are no infinite sources. Lava touching water turns to Stone (a source) or
// Cobblestone (a flow). Nothing moves until a block next to lava changes (World::onBlockChanged
// calls notify()).

#include "Chunk.hpp"
#include "World.hpp"

#include <algorithm>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <unordered_set>

class LavaFlow {
  public:
    static constexpr float TickSeconds = 1.5f;
    static constexpr int MaximumTicksPerFrame = 100;
    static constexpr std::size_t MaximumQueued = 8000;

    // A block changed at (x, y, z): the lava cells around it look at it again.
    void notify(int x, int y, int z) {
        constexpr int offsets[7][3] = {{0, 0, 0},  {-1, 0, 0}, {1, 0, 0}, {0, 1, 0},
                                       {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets)
            schedule(x + offset[0], y + offset[1], z + offset[2]);
    }

    void update(World& world, float deltaTime) {
        if (!(deltaTime > 0.0f))
            return;
        clock += std::min(deltaTime, 0.1f);
        for (int count = 0;
             count < MaximumTicksPerFrame && !queue.empty() && queue.front().due <= clock;
             ++count) {
            const Entry entry = queue.front();
            queue.pop_front();
            scheduled.erase(keyOf(entry.x, entry.y, entry.z));
            tick(world, entry.x, entry.y, entry.z);
        }
    }

    std::size_t pending() const {
        return queue.size();
    }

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
        return ((static_cast<std::uint64_t>(x + bias) & mask) << 42) |
               ((static_cast<std::uint64_t>(z + bias) & mask) << 21) |
               (static_cast<std::uint64_t>(y) & mask);
    }

    void schedule(int x, int y, int z) {
        if (y < 0 || y >= Chunk::Height || queue.size() >= MaximumQueued)
            return;
        if (scheduled.insert(keyOf(x, y, z)).second)
            queue.push_back({x, y, z, clock + TickSeconds});
    }

    // 4 = a source or falling lava, 4 - level for flowing lava, 0 = no lava.
    static int amount(Block block) {
        if (block == Block::Lava || block == Block::LavaFall)
            return 4;
        if (isFlowingLava(block))
            return 4 - lavaFlowLevel(block);
        return 0;
    }

    static bool canFlowInto(Block target, int wanted) {
        if (target == Block::Air || target == Block::Fire || target == Block::SnowLayer)
            return true;
        if (isPlantBlock(target))
            return !isSeagrassBlock(target);
        if (isFlowingLava(target) && target != Block::LavaFall)
            return amount(target) < wanted;
        return false;
    }

    static bool touchesWater(const World& world, int x, int y, int z) {
        constexpr int offsets[5][3] = {{-1, 0, 0}, {1, 0, 0}, {0, 1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets) {
            Block neighbour = Block::Air;
            if (world.tryGetBlockAtWorld(x + offset[0], y + offset[1], z + offset[2], neighbour) &&
                isAnyWater(neighbour)) {
                return true;
            }
        }
        return false;
    }

    void tick(World& world, int x, int y, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here) || !isAnyLava(here))
            return;
        // Water next to lava: the lava hardens.
        if (touchesWater(world, x, y, z)) {
            world.setBlockAtWorld(x, y, z,
                                  here == Block::Lava ? Block::Obsidian
                                                      : Block::Cobblestone /* LAVA_BUCKET */);
            return;
        }
        if (here != Block::Lava) {
            const Block updated = newState(world, x, y, z);
            if (updated != here) {
                world.setBlockAtWorld(x, y, z, updated); // wakes up the neighbours
                if (updated == Block::Air)
                    return;
                here = updated;
            }
        }
        spread(world, x, y, z, here);
    }

    // What this (non-source) lava cell should be, given its neighbours.
    static Block newState(const World& world, int x, int y, int z) {
        Block above = Block::Air;
        if (world.tryGetBlockAtWorld(x, y + 1, z, above) && amount(above) > 0)
            return Block::LavaFall;
        int highest = 0;
        for (const auto& direction : Horizontal) {
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(x + direction[0], y, z + direction[1], neighbour))
                continue;
            if (neighbour ==
                Block::LavaFall) { // LAVA_FALL_FIX: it feeds the sides only where it lands
                Block under = Block::Air;
                if (!world.tryGetBlockAtWorld(x + direction[0], y - 1, z + direction[1], under) ||
                    canFlowInto(under, 4) || isAnyLava(under)) {
                    continue;
                }
            }
            highest = std::max(highest, amount(neighbour));
        }
        const int strength = highest - 1;
        return strength <= 0 ? Block::Air : makeLavaFlow(4 - strength);
    }

    void spread(World& world, int x, int y, int z, Block here) {
        Block below = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y - 1, z, below))
            return;
        if (isAnyWater(below)) { // lava falling into water: stone
            world.setBlockAtWorld(x, y - 1, z, Block::Stone);
            return;
        }
        if (canFlowInto(below, 4)) {
            world.setBlockAtWorld(x, y - 1, z, Block::LavaFall);
            return;
        }
        if (isAnyLava(below) && below != Block::LavaFall && below != Block::Lava) {
            // a weaker flow under us: it becomes falling lava, like in Minecraft
            world.setBlockAtWorld(x, y - 1, z, Block::LavaFall);
            return;
        }
        if (below == Block::LavaFall)
            return; // LAVA_FALL_FIX: already pouring down
        const int outgoing = here == Block::LavaFall ? 3 : amount(here) - 1;
        if (outgoing <= 0)
            return;
        for (const auto& direction : Horizontal) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            Block target = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, target) || !canFlowInto(target, outgoing))
                continue;
            world.setBlockAtWorld(nx, y, nz, makeLavaFlow(4 - outgoing));
        }
    }

    float clock{0.0f};
    std::deque<Entry> queue;
    std::unordered_set<std::uint64_t> scheduled;
};
