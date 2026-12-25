#include "EndWorld.hpp"

#include "EndCity.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <random>
#include <vector>

namespace end_dim {
namespace {

constexpr float Pi = 3.14159265358979323846f;

std::uint32_t mix(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

// Random lattice value in [0, 1].
float lattice(std::uint64_t seed, int x, int z, std::uint32_t salt) {
    std::uint32_t value = static_cast<std::uint32_t>(seed)
        ^ static_cast<std::uint32_t>(seed >> 32U);
    value = mix(value ^ (salt * 0x27d4eb2fU));
    value = mix(value ^ (static_cast<std::uint32_t>(x) * 0x9e3779b9U));
    value = mix(value ^ (static_cast<std::uint32_t>(z) * 0x85ebca6bU));
    return static_cast<float>(value & 0x00ffffffU) / 16777215.0f;
}

float smooth(float t) { return t * t * (3.0f - 2.0f * t); }

float smoothstep01(float t) { return smooth(std::clamp(t, 0.0f, 1.0f)); }

// Smooth 2D value noise in [0, 1]; coordinates are in lattice units.
float noise2(std::uint64_t seed, float x, float z, std::uint32_t salt) {
    const int x0 = static_cast<int>(std::floor(x));
    const int z0 = static_cast<int>(std::floor(z));
    const float tx = smooth(x - static_cast<float>(x0));
    const float tz = smooth(z - static_cast<float>(z0));
    const float a = lattice(seed, x0, z0, salt);
    const float b = lattice(seed, x0 + 1, z0, salt);
    const float c = lattice(seed, x0, z0 + 1, salt);
    const float d = lattice(seed, x0 + 1, z0 + 1, salt);
    const float top = a + (b - a) * tx;
    const float bottom = c + (d - c) * tx;
    return top + (bottom - top) * tz;
}

struct Column {
    bool solid{false};
    int bottom{0};
    int top{0};
};

// Centre of the island that gateway `index` leads to: out in the direction of
// the gateway, past the start of the outer islands.
void outerIslandCenter(int index, int& x, int& z) {
    const float angle = 2.0f * Pi * static_cast<float>(index) / static_cast<float>(World::GatewayCount)
        + Pi / static_cast<float>(World::GatewayCount);
    const float radius = static_cast<float>(World::OuterIslandStart + 40 + 17 * index);
    x = static_cast<int>(std::lround(std::cos(angle) * radius));
    z = static_cast<int>(std::lround(std::sin(angle) * radius));
}

Column columnAt(int x, int z, std::uint64_t seed) {
    Column column;
    const float fx = static_cast<float>(x);
    const float fz = static_cast<float>(z);
    const float distance = std::sqrt(fx * fx + fz * fz);

    // Main island: a rounded bowl with a slightly irregular rim.
    const float angle = std::atan2(fz, fx);
    const float rim = noise2(seed, std::cos(angle) * 2.0f + 40.0f,
                             std::sin(angle) * 2.0f + 40.0f, 1U) - 0.5f;
    const float radius = static_cast<float>(World::MainIslandRadius) + rim * 6.0f;
    if (distance < radius) {
        const float t = distance / radius;
        int depth = static_cast<int>(16.0f * std::sqrt(1.0f - t * t));
        depth += static_cast<int>(noise2(seed, fx * 0.12f, fz * 0.12f, 2U) * 3.0f);
        // Rolling hills and pits (broad + fine noise). The ground stays flat
        // around the podium and flattens again towards the rim.
        float hills = (noise2(seed, fx * 0.035f + 10.0f, fz * 0.035f + 10.0f, 6U) - 0.5f) * 18.0f
            + (noise2(seed, fx * 0.09f, fz * 0.09f, 7U) - 0.5f) * 7.0f;
        hills = std::clamp(hills, -7.0f, 10.0f);   // stays below the lowest tower (76)
        const float flatten = smoothstep01((distance - 6.0f) / 10.0f);
        const float rimFade = smoothstep01((radius - distance) / 8.0f);
        const int top = World::IslandTop
            + static_cast<int>(std::lround(hills * flatten * rimFade));
        column.solid = true;
        column.top = top;
        column.bottom = top - depth;
        return column;
    }

    // The islands the gateways lead to: a bowl of end stone with gentle hills.
    if (distance > static_cast<float>(World::OuterIslandStart) - 60.0f) {
        for (int i = 0; i < World::GatewayCount; ++i) {
            int centreX = 0;
            int centreZ = 0;
            outerIslandCenter(i, centreX, centreZ);
            const float dx = fx - static_cast<float>(centreX);
            const float dz = fz - static_cast<float>(centreZ);
            const float d = std::sqrt(dx * dx + dz * dz);
            if (d > static_cast<float>(World::GatewayIslandRadius) + 6.0f) continue;
            const float edge = (noise2(seed, fx * 0.07f + static_cast<float>(i) * 11.0f, fz * 0.07f, 8U)
                                - 0.5f) * 8.0f;
            const float islandRadius = static_cast<float>(World::GatewayIslandRadius) + edge;
            if (d >= islandRadius) continue;
            const float t = d / islandRadius;
            int depth = static_cast<int>(12.0f * std::sqrt(1.0f - t * t));
            depth += static_cast<int>(noise2(seed, fx * 0.12f, fz * 0.12f, 9U) * 2.0f);
            // Flat in the middle (where the gateway stands), hilly further out.
            float hills = (noise2(seed, fx * 0.06f + static_cast<float>(i) * 5.0f, fz * 0.06f, 10U)
                           - 0.5f) * 10.0f;
            hills *= smoothstep01((d - 7.0f) / 8.0f) * smoothstep01((islandRadius - d) / 6.0f);
            const int top = 62 + static_cast<int>(std::lround(hills));
            column.solid = true;
            column.top = top;
            column.bottom = top - depth;
            return column;
        }
    }

    // Outer islands: floating land masses far from the centre.
    if (distance > static_cast<float>(World::OuterIslandStart)) {
        constexpr float LandThreshold = 0.63f;    // lower = more land (was 0.66)
        constexpr float MassScale = 0.011f;       // lower = bigger masses (was 0.012)
        constexpr float ReliefHeight = 8.0f;      // how tall the broad hills and valleys are
        constexpr float IsletThreshold = 0.82f;   // lower = more small floating islets
        const float n = noise2(seed, fx * MassScale, fz * MassScale, 3U);
        if (n > LandThreshold) {
            const float k = (n - LandThreshold) / (1.0f - LandThreshold);
            int top = 52 + static_cast<int>(noise2(seed, fx * 0.004f, fz * 0.004f, 4U) * 28.0f);
            // Terrain: broad hills and valleys, finer bumps and ridges. They fade in from the coast.
            float relief = (noise2(seed, fx * 0.035f + 30.0f, fz * 0.035f + 30.0f, 11U) - 0.5f) * ReliefHeight
                + (noise2(seed, fx * 0.09f + 70.0f, fz * 0.09f + 70.0f, 12U) - 0.5f) * 3.5f;
            const float ridge = 1.0f - std::fabs(noise2(seed, fx * 0.025f, fz * 0.025f, 15U) * 2.0f - 1.0f);
            relief += ridge * ridge * 3.0f;
            relief *= smoothstep01(k * 5.0f);
            top += static_cast<int>(std::lround(relief));
            const int depth = 1 + static_cast<int>(
                k * 14.0f + noise2(seed, fx * 0.12f, fz * 0.12f, 5U) * 3.0f);
            column.solid = true;
            column.top = top;
            column.bottom = top - depth;
        } else {
            // Small floating islets in the void around the big masses.
            const float m = noise2(seed, fx * 0.045f, fz * 0.045f, 13U);
            if (m > IsletThreshold) {
                const float k = (m - IsletThreshold) / (1.0f - IsletThreshold);
                const int top = 48 + static_cast<int>(noise2(seed, fx * 0.011f, fz * 0.011f, 14U) * 32.0f);
                const int depth = 1 + static_cast<int>(k * 6.0f + noise2(seed, fx * 0.15f, fz * 0.15f, 16U) * 2.0f);
                column.solid = true;
                column.top = top;
                column.bottom = top - depth;
            }
        }
    }
    return column;
}

// ---- chorus plants ------------------------------------------------------------

struct PlantBlock {
    int x;
    int y;
    int z;
    Block block;
};

// Grows one chorus plant the way the original game does: a stem one to four
// blocks tall (one more for the first), up to four generations of side branches
// that grow upwards in turn, and a grown flower at every tip. It never reaches
// further than 8 blocks from where it started. The plant only looks at the
// terrain and at itself, so every chunk that needs it grows exactly the same one.
class ChorusGrower {
public:
    ChorusGrower(std::uint64_t worldSeed, std::uint32_t randomSeed)
        : seed(worldSeed), random(randomSeed) {}

    std::vector<PlantBlock> grow(int baseX, int baseY, int baseZ) {
        originX = baseX;
        originZ = baseZ;
        place(baseX, baseY, baseZ, Block::ChorusPlant);
        growBranch(baseX, baseY, baseZ, 0);
        return blocks;
    }

private:
    static constexpr int MaxHorizontalDistance = 8;
    static constexpr int Dx[4] = {1, -1, 0, 0};
    static constexpr int Dz[4] = {0, 0, 1, -1};   // direction ^ 1 is the opposite one

    std::uint64_t seed;
    std::mt19937 random;
    int originX{0};
    int originZ{0};
    std::vector<PlantBlock> blocks;

    int next(int count) { return static_cast<int>(random() % static_cast<unsigned>(count)); }

    bool isEmpty(int x, int y, int z) const {
        if (y < 0 || y >= Chunk::Height) return false;
        const Column column = columnAt(x, z, seed);
        if (column.solid && y >= column.bottom && y <= column.top) return false;
        for (const PlantBlock& entry : blocks) {
            if (entry.x == x && entry.y == y && entry.z == z) return false;
        }
        return true;
    }

    void place(int x, int y, int z, Block block) {
        for (PlantBlock& entry : blocks) {
            if (entry.x == x && entry.y == y && entry.z == z) {
                entry.block = block;
                return;
            }
        }
        blocks.push_back({x, y, z, block});
    }

    bool allNeighborsEmpty(int x, int y, int z, int exceptDirection) const {
        for (int d = 0; d < 4; ++d) {
            if (d == exceptDirection) continue;
            if (!isEmpty(x + Dx[d], y, z + Dz[d])) return false;
        }
        return true;
    }

    void growBranch(int branchX, int branchY, int branchZ, int generation) {
        int height = next(4) + 1;
        if (generation == 0) ++height;
        for (int j = 0; j < height; ++j) {
            const int y = branchY + j + 1;
            if (!allNeighborsEmpty(branchX, y, branchZ, -1)) return;
            place(branchX, y, branchZ, Block::ChorusPlant);
            place(branchX, y - 1, branchZ, Block::ChorusPlant);
        }
        bool branched = false;
        if (generation < 4) {
            int branches = next(4);
            if (generation == 0) ++branches;
            for (int k = 0; k < branches; ++k) {
                const int d = next(4);
                const int sideX = branchX + Dx[d];
                const int sideY = branchY + height;
                const int sideZ = branchZ + Dz[d];
                if (std::abs(sideX - originX) < MaxHorizontalDistance
                    && std::abs(sideZ - originZ) < MaxHorizontalDistance
                    && isEmpty(sideX, sideY, sideZ) && isEmpty(sideX, sideY - 1, sideZ)
                    && allNeighborsEmpty(sideX, sideY, sideZ, d ^ 1)) {
                    branched = true;
                    place(sideX, sideY, sideZ, Block::ChorusPlant);
                    place(branchX, sideY, branchZ, Block::ChorusPlant);   // the elbow
                    growBranch(sideX, sideY, sideZ, generation + 1);
                }
            }
        }
        if (!branched) place(branchX, branchY + height, branchZ, Block::ChorusFlowerDead);
    }
};

// Chorus plants grow on the outer islands (never on the main one, and not on
// the middle of a gateway island). Each chunk also grows the plants that start
// in the chunks around it, because a plant can reach into the next chunk.
void placeChorusPlants(Chunk& chunk, std::uint64_t seed) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const float middleX = static_cast<float>(originX + 8);
    const float middleZ = static_cast<float>(originZ + 8);
    if (std::sqrt(middleX * middleX + middleZ * middleZ) < 940.0f) return;

    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const int startChunkX = chunk.chunkX() + dx;
            const int startChunkZ = chunk.chunkZ() + dz;
            for (int attempt = 0; attempt < 3; ++attempt) {
                std::uint32_t h = mix(static_cast<std::uint32_t>(seed) ^ 0x5bd1e995U);
                h = mix(h ^ (static_cast<std::uint32_t>(startChunkX) * 0x9e3779b9U));
                h = mix(h ^ (static_cast<std::uint32_t>(startChunkZ) * 0x85ebca6bU));
                h = mix(h ^ (static_cast<std::uint32_t>(attempt) * 0xc2b2ae35U + 17U));
                const int x = startChunkX * Chunk::Size + static_cast<int>(h & 15U);
                const int z = startChunkZ * Chunk::Size + static_cast<int>((h >> 8U) & 15U);
                const Column ground = columnAt(x, z, seed);
                if (!ground.solid) continue;

                bool nearGateway = false;
                for (int i = 0; i < World::GatewayCount && !nearGateway; ++i) {
                    int centreX = 0;
                    int centreZ = 0;
                    outerIslandCenter(i, centreX, centreZ);
                    nearGateway = (x - centreX) * (x - centreX) + (z - centreZ) * (z - centreZ) < 18 * 18;
                }
                if (nearGateway) continue;
                if (EndCity::isNear(x, z, seed, 16)) continue;   // keep cities free of chorus

                ChorusGrower grower(seed, h);
                for (const PlantBlock& entry : grower.grow(x, ground.top + 1, z)) {
                    const int localX = entry.x - originX;
                    const int localZ = entry.z - originZ;
                    if (localX < 0 || localX >= Chunk::Size || localZ < 0 || localZ >= Chunk::Size) continue;
                    if (entry.y < 0 || entry.y >= Chunk::Height) continue;
                    if (chunk.get(localX, entry.y, localZ) == Block::Air) {
                        chunk.set(localX, entry.y, localZ, entry.block);
                    }
                }
            }
        }
    }
}

}

std::array<Pillar, World::PillarCount> World::pillars() {
    std::array<Pillar, PillarCount> result{};
    for (int i = 0; i < PillarCount; ++i) {
        const float angle = static_cast<float>(i) * 2.0f * Pi
            / static_cast<float>(PillarCount);
        result[static_cast<std::size_t>(i)] = {
            static_cast<int>(std::lround(std::cos(angle) * PillarRingRadius)),
            static_cast<int>(std::lround(std::sin(angle) * PillarRingRadius)),
            2 + (i % 3),                   // radius 2..4
            76 + ((i * 7) % 10) * 3        // 76..103, every height used once
        };
    }
    return result;
}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed, int gatewaysOpen) {
    const auto towers = pillars();
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int x = originX + localX;
            const int z = originZ + localZ;
            const Column column = columnAt(x, z, seed);
            if (!column.solid) continue;
            const int lowest = std::max(column.bottom, 0);
            const int highest = std::min(column.top, Chunk::Height - 1);
            for (int y = lowest; y <= highest; ++y) {
                chunk.set(localX, y, localZ, Block::EndStone);
            }

            // Obsidian towers stand on the main island.
            for (const Pillar& tower : towers) {
                const int dx = x - tower.x;
                const int dz = z - tower.z;
                if (dx * dx + dz * dz > tower.radius * tower.radius + tower.radius) {
                    continue;
                }
                for (int y = column.top + 1;
                     y <= std::min(tower.height, Chunk::Height - 1); ++y) {
                    chunk.set(localX, y, localZ, Block::Obsidian);
                }
                // Bedrock cap in the middle of the tower: the crystal's seat.
                if (x == tower.x && z == tower.z) {
                    chunk.set(localX, tower.height + 1, localZ, Block::Bedrock);
                }
            }

            // Bedrock exit podium: a sunken basin (where the portal opens) with
            // a one-block rim and a four-block column in the middle.
            const int distanceSquared = x * x + z * z;
            if (distanceSquared <= PodiumRadiusSquared) {
                for (int y = IslandTop - 3; y <= IslandTop - 1; ++y) {
                    chunk.set(localX, y, localZ, Block::Bedrock);
                }
                if (distanceSquared > PodiumBasinRadiusSquared) {
                    chunk.set(localX, IslandTop, localZ, Block::Bedrock);
                } else {
                    chunk.set(localX, IslandTop, localZ, Block::Air);
                }
                if (x == 0 && z == 0) {
                    for (int y = IslandTop; y <= IslandTop + 3; ++y) {
                        chunk.set(localX, y, localZ, Block::Bedrock);
                    }
                }
            }
        }
    }

    placeChorusPlants(chunk, seed);
    EndCity::place(chunk, seed);

    // Gateways that are open: both the ring end and the island end.
    const int open = std::min(gatewaysOpen, GatewayCount);
    for (int i = 0; i < open; ++i) {
        for (const GatewayInfo& gateway : {gatewayMain(i), gatewayExit(i, seed)}) {
            for (const GatewayBlock& entry : gatewayBlocks(gateway)) {
                const int localX = entry.x - originX;
                const int localZ = entry.z - originZ;
                if (localX < 0 || localX >= Chunk::Size || localZ < 0 || localZ >= Chunk::Size) continue;
                chunk.set(localX, entry.y, localZ, entry.block);
            }
        }
    }
}

GatewayInfo World::gatewayMain(int index) {
    const float angle = 2.0f * Pi * static_cast<float>(index) / static_cast<float>(GatewayCount)
        + Pi / static_cast<float>(GatewayCount);
    return {static_cast<int>(std::lround(std::cos(angle) * static_cast<float>(GatewayRingRadius))),
            GatewayHeight,
            static_cast<int>(std::lround(std::sin(angle) * static_cast<float>(GatewayRingRadius)))};
}

GatewayInfo World::gatewayExit(int index, std::uint64_t seed) {
    int centreX = 0;
    int centreZ = 0;
    outerIslandCenter(index, centreX, centreZ);
    const Column ground = columnAt(centreX, centreZ, seed);
    // The bedrock plus lies on the ground, the portal block is one above it.
    return {centreX, ground.top + 2, centreZ};
}

std::array<GatewayBlock, 8> World::gatewayBlocks(GatewayInfo g) {
    return {{{g.x, g.y - 1, g.z, Block::Bedrock},
             {g.x + 1, g.y - 1, g.z, Block::Bedrock},
             {g.x - 1, g.y - 1, g.z, Block::Bedrock},
             {g.x, g.y - 1, g.z + 1, Block::Bedrock},
             {g.x, g.y - 1, g.z - 1, Block::Bedrock},
             {g.x, g.y, g.z, Block::EndGateway},
             {g.x, g.y + 1, g.z, Block::EndGateway},
             {g.x, g.y + 2, g.z, Block::Bedrock}}};
}

SpawnPoint World::gatewayLanding(int index, std::uint64_t seed) {
    const GatewayInfo exit = gatewayExit(index, seed);
    const int x = exit.x + 4;
    return {x, surfaceHeightAt(x, exit.z, seed) + 1, exit.z};
}

SpawnPoint World::gatewayReturn(int index) {
    const GatewayInfo gate = gatewayMain(index);
    return {gate.x, gate.y + 3, gate.z};   // on top of the bedrock cap
}

int World::surfaceHeightAt(int worldX, int worldZ, std::uint64_t seed) {
    const Column column = columnAt(worldX, worldZ, seed);
    return column.solid ? column.top : -1;
}

SpawnPoint World::findSpawnPoint(std::uint64_t seed) {
    // A few blocks off the centre: clear of the fountain and of every tower.
    constexpr int SpawnX = 14;
    constexpr int SpawnZ = 0;
    const int surface = surfaceHeightAt(SpawnX, SpawnZ, seed);
    return {SpawnX, (surface < 0 ? IslandTop : surface) + 1, SpawnZ};
}

FogColor World::skyColor() { return {0.075f, 0.045f, 0.13f}; }

}
