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
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <deque>
#include <unordered_map>
#include <unordered_set>

class WaterFlow {
  public:
    static constexpr float TickSeconds = 0.25f;
    static constexpr int MaximumTicksPerFrame = 400;
    static constexpr std::size_t MaximumQueued = 20000;

    // A block changed at (x, y, z): the water cells around it look at it again.
    void notify(int x, int y, int z) {
        // WATER_MC: remember when this cell changed (see update()).
        if (queue.size() < MaximumQueued)
            changedAt[keyOf(x, y, z)] = clock;
        if (changedAt.size() > 2 * MaximumQueued)
            changedAt.clear();
        constexpr int offsets[7][3] = {{0, 0, 0},  {-1, 0, 0}, {1, 0, 0}, {0, 1, 0},
                                       {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        for (const auto& offset : offsets) {
            schedule(x + offset[0], y + offset[1], z + offset[2]);
        }
    }

    void update(World& world, float deltaTime) {
        if (!(deltaTime > 0.0f))
            return;
        clock += std::min(deltaTime, 0.1f);
        for (int count = 0;
             count < MaximumTicksPerFrame && !queue.empty() && queue.front().due <= clock + 0.0005f;
             ++count) { // WATER_MC: no float drift
            const Entry entry = queue.front();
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
        }
    }

    // WATER_CURRENT: the horizontal direction (unit length, or zero) in which the water in
    // cell (x, y, z) pushes things. Minecraft's rule: towards the lower neighbouring water
    // levels, and towards a drop where the water pours over an edge.
    static Vec3 currentAt(const World& world, int x, int y, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here) || !isAnyWater(here)) {
            return {0.0f, 0.0f, 0.0f};
        }
        const auto height = [&](int cellX, int cellY, int cellZ, Block cell) {
            Block above = Block::Air;
            return world.tryGetBlockAtWorld(cellX, cellY + 1, cellZ, above) && isAnyWater(above)
                       ? 1.0f
                       : waterSurfaceHeight(cell);
        };
        const float own = height(x, y, z, here);
        float sumX = 0.0f;
        float sumZ = 0.0f;
        for (const auto& direction : Horizontal) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, neighbour))
                continue;
            float difference = 0.0f;
            if (isAnyWater(neighbour)) {
                difference = own - height(nx, y, nz, neighbour);
            } else if (!world.isSolidAtBlock(nx, y, nz)) {
                Block below = Block::Air;
                if (world.tryGetBlockAtWorld(nx, y - 1, nz, below) && isAnyWater(below)) {
                    difference = own - (height(nx, y - 1, nz, below) - 0.8889f);
                }
            }
            sumX += static_cast<float>(direction[0]) * difference;
            sumZ += static_cast<float>(direction[1]) * difference;
        }
        const float length = std::sqrt(sumX * sumX + sumZ * sumZ);
        if (length < 0.0001f)
            return {0.0f, 0.0f, 0.0f};
        return {sumX / length, 0.0f, sumZ / length};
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
        float created; // WATER_MC: clock when it was queued
    };

    static constexpr int Horizontal[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};

    // WATER_MC: three separate 21-bit fields (the old key let x and z overlap).
    static std::uint64_t keyOf(int x, int y, int z) {
        constexpr std::int64_t bias = 1 << 20;
        constexpr std::uint64_t mask = (1ULL << 21) - 1;
        return ((static_cast<std::uint64_t>(x + bias) & mask) << 42) |
               ((static_cast<std::uint64_t>(z + bias) & mask) << 21) |
               (static_cast<std::uint64_t>(y) & mask);
    }

    // Keeps the queue sorted by due time (new entries almost always belong at the back).
    void insertSorted(const Entry& entry) {
        auto position = queue.end();
        while (position != queue.begin() && (position - 1)->due > entry.due)
            --position;
        queue.insert(position, entry);
    }

    void schedule(int x, int y, int z) {
        if (y < 0 || y >= Chunk::Height || queue.size() >= MaximumQueued)
            return;
        if (scheduled.insert(keyOf(x, y, z)).second) {
            queue.push_back({x, y, z, clock + TickSeconds, clock});
        }
    }

    // 8 = a source or falling water, 8 - level for flowing water, 0 = no water.
    static int amount(Block block) {
        if (block == Block::Water || block == Block::WaterFall || isSeagrassBlock(block)) {
            return 8;
        }
        if (isFlowingWater(block))
            return 8 - waterFlowLevel(block);
        return 0;
    }

    static bool isSourceBlock(Block block) {
        return block == Block::Water || isSeagrassBlock(block);
    }

    static bool isTallPlant(Block block) {
        return block == Block::TallGrass || block == Block::TallGrassTop ||
               block == Block::LargeFern || block == Block::LargeFernTop || block == Block::Lilac ||
               block == Block::LilacTop || block == Block::Peony || block == Block::PeonyTop ||
               block == Block::RoseBush || block == Block::RoseBushTop ||
               block == Block::Sunflower || block == Block::SunflowerTop ||
               block == Block::TallSeagrass || block == Block::TallSeagrassTop;
    }

    // Can water of strength `wanted` move into a cell holding `target`?
    static bool canFlowInto(Block target, int wanted, bool falling) {
        if (target == Block::Air || target == Block::Fire || target == Block::SnowLayer) {
            return true;
        }
        if (isPlantBlock(target))
            return !isSeagrassBlock(target) && !isTallPlant(target);
        if (isFlowingWater(target)) {
            if (target == Block::WaterFall)
                return false;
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
            if (strength == 0)
                continue;
            if (isSourceBlock(neighbour))
                ++sources;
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
        if (!world.tryGetBlockAtWorld(x, y, z, here))
            return;
        if (here != Block::Water && !isFlowingWater(here))
            return;
        if (here != Block::Water) {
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

    void spread(World& world, int x, int y, int z, Block here) {
        Block below = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y - 1, z, below))
            return;
        if (canFlowInto(below, 8, true)) {
            world.setBlockAtWorld(x, y - 1, z, Block::WaterFall);
            int sources = 0;
            for (const auto& direction : Horizontal) {
                Block neighbour = Block::Air;
                if (world.tryGetBlockAtWorld(x + direction[0], y, z + direction[1], neighbour) &&
                    isSourceBlock(neighbour)) {
                    ++sources;
                }
            }
            if (sources >= 3)
                spreadSides(world, x, y, z, here);
            return;
        }
        const bool overWater = isAnyWater(below) || isSeagrassBlock(below);
        if (here == Block::Water || !overWater)
            spreadSides(world, x, y, z, here);
    }

    // WATER_MC: Minecraft looks up to 4 blocks ahead for a drop and flows towards it.
    static constexpr int SlopeFindDistance = 4;
    static constexpr int SlopeRange = SlopeFindDistance + 2;

    // Minecraft's canHoldFluid: can this cell take water at all?
    static bool canHoldWater(Block block) {
        if (block == Block::Air || block == Block::Fire || block == Block::SnowLayer)
            return true;
        if (isPlantBlock(block))
            return !isSeagrassBlock(block) && !isTallPlant(block);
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
                for (auto& cell : row)
                    cell = -1;
            }
        }

        // Minecraft's isWaterHole: the block under (x, y, z) is water or can take water.
        bool isHole(int x, int z) {
            signed char& cached = holes[x - originX + SlopeRange][z - originZ + SlopeRange];
            if (cached < 0) {
                Block below = Block::Air;
                bool hole = false;
                if (world.tryGetBlockAtWorld(x, y - 1, z, below)) {
                    hole =
                        isAnyWater(below) || isSeagrassBlock(below) || canFlowInto(below, 8, true);
                }
                cached = hole ? 1 : 0;
            }
            return cached == 1;
        }

        // Minecraft's getSlopeDistance: steps to the closest hole, 1000 when there is none.
        int distance(int x, int z, int steps, int from) {
            int best = 1000;
            for (int direction = 0; direction < 4; ++direction) {
                if (direction == from)
                    continue;
                const int nx = x + Horizontal[direction][0];
                const int nz = z + Horizontal[direction][1];
                Block neighbour = Block::Air;
                if (!world.tryGetBlockAtWorld(nx, y, nz, neighbour))
                    continue;
                if (isSourceBlock(neighbour) || !canHoldWater(neighbour))
                    continue;
                if (isHole(nx, nz))
                    return steps;
                if (steps < SlopeFindDistance) {
                    best = std::min(best, distance(nx, nz, steps + 1, direction ^ 1));
                }
            }
            return best;
        }
    };

    void spreadSides(World& world, int x, int y, int z, Block here) {
        const int outgoing = here == Block::WaterFall ? 7 : amount(here) - 1;
        if (outgoing <= 0)
            return;
        // Only the directions with the closest drop (all four when there is none).
        SlopeSearch search(world, x, y, z);
        bool allowed[4] = {false, false, false, false};
        int closest = 1000;
        for (int direction = 0; direction < 4; ++direction) {
            const int nx = x + Horizontal[direction][0];
            const int nz = z + Horizontal[direction][1];
            Block neighbour = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, neighbour))
                continue;
            if (isSourceBlock(neighbour) || !canHoldWater(neighbour))
                continue;
            const int distance =
                search.isHole(nx, nz) ? 0 : search.distance(nx, nz, 1, direction ^ 1);
            if (distance < closest) {
                for (bool& flag : allowed)
                    flag = false;
                closest = distance;
            }
            if (distance <= closest)
                allowed[direction] = true;
        }
        for (int direction = 0; direction < 4; ++direction) {
            if (!allowed[direction])
                continue;
            const int nx = x + Horizontal[direction][0];
            const int nz = z + Horizontal[direction][1];
            Block target = Block::Air;
            if (!world.tryGetBlockAtWorld(nx, y, nz, target))
                continue;
            if (!canFlowInto(target, outgoing, false))
                continue;
            world.setBlockAtWorld(nx, y, nz, makeWaterFlow(8 - outgoing));
        }
    }

    float clock{0.0f};
    std::deque<Entry> queue;
    std::unordered_set<std::uint64_t> scheduled;
    std::unordered_map<std::uint64_t, float> changedAt; // WATER_MC
};
