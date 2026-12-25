#!/usr/bin/env python3
"""Creates the standalone End dimension (end/ folder) for the Mini Voxel project.

Run it from the project root (the folder that contains src/ and nether/):

    python3 setup_end.py            # skips files that already exist
    python3 setup_end.py --force    # overwrites generated files

What it does
  1. Writes new files: EndChunk, EndWorld, EndTextureAtlas, EndGame,
     generate_atlas.py, CMakeLists.txt and tests/EndWorldTests.cpp.
  2. Copies NetherPlayer.* and NetherPlayerModel.* into EndPlayer.* /
     EndPlayerModel.* (namespace nether -> end_dim) and adds Player::teleport.
  3. Copies bedrock.png and destroy_stage_*.png from nether/ and looks for
     end_stone.png and obsidian.png.
It never touches src/ or nether/.
"""

import argparse
import shutil
import sys
from pathlib import Path

ROOT = Path.cwd()
END = ROOT / "end"
NETHER = ROOT / "nether"
BLOCK_TEX = END / "assets" / "textures" / "block"

FILES = {}

# --------------------------------------------------------------------------
FILES["end/EndChunk.hpp"] = r'''#pragma once

#include <cstddef>
#include <vector>

namespace end_dim {

enum class Block : unsigned char {
    Air = 0,
    EndStone,
    Obsidian,
    Bedrock,
    EndGateway,    // the portal block of a gateway: you walk into it
    ChorusPlant,   // a stem of a chorus plant (a thin core with arms to its neighbours)
    ChorusFlower,  // a living flower (not generated yet; kept for growth later)
    ChorusFlowerDead  // the grown flower at the tip of a stem
};

inline bool isChorus(Block block) {
    return block == Block::ChorusPlant || block == Block::ChorusFlower
        || block == Block::ChorusFlowerDead;
}

inline bool isLiquid(Block) { return false; }
inline bool isPlant(Block) { return false; }
// Full blocks that collide with the player and hide the faces next to them.
inline bool isSolidBlock(Block block) { return block != Block::Air && block != Block::EndGateway; }
// Anything the player can aim at and mine.
inline bool isTargetable(Block block) { return block != Block::Air && block != Block::EndGateway; }
inline bool emitsLight(Block) { return false; }
// Blocks that fill their whole cell, so the faces touching them cannot be seen.
// (Chorus blocks are thinner than a cell: the ground next to them stays visible.)
inline bool hidesFaces(Block block) { return isSolidBlock(block) && !isChorus(block); }

class Chunk {
public:
    static constexpr int Size = 16;
    static constexpr int Height = 128;

    Chunk(int chunkX, int chunkZ);

    int chunkX() const { return x; }
    int chunkZ() const { return z; }

    Block get(int localX, int y, int localZ) const;
    bool set(int localX, int y, int localZ, Block block);

private:
    int x;
    int z;
    std::vector<Block> blocks;

    static bool inBounds(int localX, int y, int localZ);
    static std::size_t index(int localX, int y, int localZ);
};

}
'''

# --------------------------------------------------------------------------
FILES["end/EndChunk.cpp"] = r'''#include "EndChunk.hpp"

namespace end_dim {

Chunk::Chunk(int chunkX, int chunkZ)
    : x(chunkX), z(chunkZ),
      blocks(static_cast<std::size_t>(Size) * Height * Size, Block::Air) {}

bool Chunk::inBounds(int localX, int y, int localZ) {
    return localX >= 0 && localX < Size && y >= 0 && y < Height
        && localZ >= 0 && localZ < Size;
}

std::size_t Chunk::index(int localX, int y, int localZ) {
    return (static_cast<std::size_t>(y) * Size + localZ) * Size + localX;
}

Block Chunk::get(int localX, int y, int localZ) const {
    if (!inBounds(localX, y, localZ)) return Block::Air;
    return blocks[index(localX, y, localZ)];
}

bool Chunk::set(int localX, int y, int localZ, Block block) {
    if (!inBounds(localX, y, localZ)) return false;
    blocks[index(localX, y, localZ)] = block;
    return true;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/EndWorld.hpp"] = r'''#pragma once

#include "EndChunk.hpp"

#include <array>
#include <cstdint>

namespace end_dim {

struct FogColor {
    float r;
    float g;
    float b;
};

struct SpawnPoint {
    int x;
    int y;
    int z;
};

// One obsidian tower on the ring around the main island. The dragon fight
// will place an end crystal on top of each one (x, height + 1, z).
struct Pillar {
    int x;
    int z;
    int radius;
    int height;   // y of the topmost obsidian block; a bedrock cap sits on it
    // Block y where the end crystal stands (on the bedrock cap).
    int crystalY() const { return height + 2; }
};

// An end gateway: bedrock frame around a portal block. `x, y, z` is the portal block.
struct GatewayInfo {
    int x;
    int y;
    int z;
};

struct GatewayBlock {
    int x;
    int y;
    int z;
    Block block;
};

class World {
public:
    static constexpr int IslandTop = 64;           // y of the flat centre; hills rise/fall around it
    static constexpr int MainIslandRadius = 52;    // average radius in blocks
    static constexpr int PillarCount = 10;
    static constexpr int PillarRingRadius = 42;
    // Bedrock exit podium at 0,0 (where the dragon lands): every column with
    // x*x + z*z <= PodiumRadiusSquared belongs to it.
    static constexpr int PodiumRadiusSquared = 12;
    static constexpr int PodiumBasinRadiusSquared = 6;   // the sunken inner part
    static constexpr int OuterIslandStart = 1000;  // outer islands begin this far out
    // Twenty gateways float on a ring of this radius around the main island; each
    // leads to its own island out past OuterIslandStart, with a gateway back.
    static constexpr int GatewayCount = 20;
    static constexpr int GatewayRingRadius = 96;
    static constexpr int GatewayHeight = 75;
    static constexpr int GatewayIslandRadius = 26;

    explicit World(std::uint64_t seed = 1337) : worldSeed(seed) {}
    std::uint64_t seed() const { return worldSeed; }

    static std::array<Pillar, PillarCount> pillars();
    // gatewaysOpen: how many of the twenty gateways exist yet (the first opens
    // when the dragon dies); both ends of each one are built into the chunk.
    static void generateChunkData(Chunk& chunk, std::uint64_t seed, int gatewaysOpen = 0);
    static GatewayInfo gatewayMain(int index);                       // on the ring
    static GatewayInfo gatewayExit(int index, std::uint64_t seed);   // on its island
    // The eight blocks of one gateway: five bedrock (a plus) under the portal, two
    // portal blocks one above the other (so a player fits inside), and a bedrock cap.
    // `gateway` is the lower portal block; the upper one is at y + 1.
    static std::array<GatewayBlock, 8> gatewayBlocks(GatewayInfo gateway);
    // Where you arrive on the island when you step into gateway `index`...
    static SpawnPoint gatewayLanding(int index, std::uint64_t seed);
    // ...and where you come back to (on top of the ring gateway).
    static SpawnPoint gatewayReturn(int index);
    // y of the island surface in this column, or -1 when the column is void.
    static int surfaceHeightAt(int worldX, int worldZ, std::uint64_t seed);
    // A safe place to stand: y is the first air block above the island.
    static SpawnPoint findSpawnPoint(std::uint64_t seed);
    // The End has no day and night: one fixed dark purple sky.
    static FogColor skyColor();

private:
    std::uint64_t worldSeed;
};

}
'''

# --------------------------------------------------------------------------
FILES["end/EndWorld.cpp"] = r'''#include "EndWorld.hpp"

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
        const float n = noise2(seed, fx * 0.012f, fz * 0.012f, 3U);
        if (n > 0.66f) {
            const float k = (n - 0.66f) / 0.34f;
            const int top = 52 + static_cast<int>(
                noise2(seed, fx * 0.004f, fz * 0.004f, 4U) * 28.0f);
            const int depth = 1 + static_cast<int>(
                k * 14.0f + noise2(seed, fx * 0.12f, fz * 0.12f, 5U) * 3.0f);
            column.solid = true;
            column.top = top;
            column.bottom = top - depth;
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
'''

# --------------------------------------------------------------------------
FILES["end/EndTextureAtlas.hpp"] = r'''#pragma once

#include "EndChunk.hpp"

namespace end_dim {

// Must stay in the same order as TEXTURES in generate_atlas.py.
enum class TextureTile : int {
    None = -1,
    EndStone,
    Obsidian,
    Bedrock,
    ChorusPlant,
    ChorusFlower,
    ChorusFlowerDead,
    DestroyStage0,
    DestroyStage1,
    DestroyStage2,
    DestroyStage3,
    DestroyStage4,
    DestroyStage5,
    DestroyStage6,
    DestroyStage7,
    DestroyStage8,
    DestroyStage9,
    Count
};

inline constexpr int TextureAtlasColumns = 5;
inline constexpr int TextureAtlasRows =
    (static_cast<int>(TextureTile::Count) + TextureAtlasColumns - 1)
    / TextureAtlasColumns;

inline TextureTile textureForBlock(Block block) {
    switch (block) {
    case Block::EndStone: return TextureTile::EndStone;
    case Block::Obsidian: return TextureTile::Obsidian;
    case Block::Bedrock: return TextureTile::Bedrock;
    case Block::ChorusPlant: return TextureTile::ChorusPlant;
    case Block::ChorusFlower: return TextureTile::ChorusFlower;
    case Block::ChorusFlowerDead: return TextureTile::ChorusFlowerDead;
    case Block::Air:
    case Block::EndGateway: return TextureTile::None;   // the game draws the portal itself
    }
    return TextureTile::None;
}

// Face order matches the mesher: 0 = -x, 1 = +x, 2 = top, 3 = bottom, 4 = -z, 5 = +z.
inline TextureTile textureForBlockFace(Block block, int /*face*/) {
    return textureForBlock(block);
}

inline TextureTile destroyStageTexture(int stage) {
    if (stage < 0 || stage > 9) return TextureTile::None;
    return static_cast<TextureTile>(
        static_cast<int>(TextureTile::DestroyStage0) + stage);
}

}
'''

# --------------------------------------------------------------------------
FILES["end/generate_atlas.py"] = r'''#!/usr/bin/env python3
"""Build the standalone End block texture atlas."""

import argparse
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEXTURE_DIR = Path(__file__).resolve().parent / "assets" / "textures"
TEXTURES = (
    ("block/end_stone.png", "End stone"),
    ("block/obsidian.png", "Obsidian"),
    ("block/bedrock.png", "Bedrock"),
    ("block/chorus_plant.png", "Chorus plant"),
    ("block/chorus_flower.png", "Chorus flower"),
    ("block/chorus_flower_dead.png", "Chorus flower (grown)"),
    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
)
TILE_SIZE = 16
PADDING = 2
CELL_SIZE = TILE_SIZE + PADDING * 2
ATLAS_COLUMNS = 5
ATLAS_ROWS = (len(TEXTURES) + ATLAS_COLUMNS - 1) // ATLAS_COLUMNS


def atlas_tools():
    generator_path = ROOT / "assets" / "textures" / "generate_atlas.py"
    spec = importlib.util.spec_from_file_location("project_atlas_generator", generator_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load shared PNG utilities from {generator_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_atlas(output_path):
    png = atlas_tools()
    width = ATLAS_COLUMNS * CELL_SIZE
    rows = [bytearray(width * 4) for _ in range(ATLAS_ROWS * CELL_SIZE)]

    for tile_index, (relative_path, label) in enumerate(TEXTURES):
        source_path = TEXTURE_DIR / relative_path
        if not source_path.is_file():
            raise FileNotFoundError(f"Missing End texture: {source_path}")
        source = png.read_rgba_png(source_path)
        source_width = len(source[0]) // 4
        if len(source) > source_width:
            # Animated textures are a vertical strip of frames: keep the first.
            source = source[:source_width]
        tile = png._resize_nearest(source, source_width, len(source), TILE_SIZE)
        origin_x = (tile_index % ATLAS_COLUMNS) * CELL_SIZE + PADDING
        origin_y = (tile_index // ATLAS_COLUMNS) * CELL_SIZE + PADDING
        for y in range(-PADDING, TILE_SIZE + PADDING):
            source_y = min(max(y, 0), TILE_SIZE - 1)
            for x in range(-PADDING, TILE_SIZE + PADDING):
                source_x = min(max(x, 0), TILE_SIZE - 1)
                target = (origin_x + x) * 4
                rows[origin_y + y][target:target + 4] = (
                    tile[source_y][source_x * 4:source_x * 4 + 4]
                )
        print(f"{label}: {source_path}")

    png.write_png(output_path, rows, width)
    print(f"Wrote {output_path} ({width}x{len(rows)}, RGBA)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("end_atlas.png"),
        help="output path for the End block atlas",
    )
    arguments = parser.parse_args()
    build_atlas(arguments.output)


if __name__ == "__main__":
    main()
'''

# --------------------------------------------------------------------------
FILES["end/CMakeLists.txt"] = r'''cmake_minimum_required(VERSION 3.16)
project(MiniVoxelEnd LANGUAGES CXX)

find_package(OpenGL REQUIRED)
find_package(PkgConfig REQUIRED)
find_package(Python3 REQUIRED COMPONENTS Interpreter)
# The guards let this folder be built on its own or through add_subdirectory(end).
if(NOT TARGET PkgConfig::GLFW)
    pkg_check_modules(GLFW REQUIRED IMPORTED_TARGET glfw3)
endif()
if(NOT TARGET PkgConfig::GLEW)
    pkg_check_modules(GLEW REQUIRED IMPORTED_TARGET glew)
endif()
if(NOT TARGET PkgConfig::PNG)
    pkg_check_modules(PNG REQUIRED IMPORTED_TARGET libpng)
endif()
if(NOT TARGET PkgConfig::SDL2)
    pkg_check_modules(SDL2 REQUIRED IMPORTED_TARGET sdl2)
endif()

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

add_library(end_world
    EndChunk.cpp
    EndPlayer.cpp
    EndPlayerModel.cpp
    EndWorld.cpp
)
target_include_directories(end_world PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_compile_options(end_world PRIVATE -Wall -Wextra -Wpedantic)

# Sounds: SDL audio + libsndfile loaded at runtime, same approach as the Nether.
add_library(end_sound EndSound.cpp)
target_include_directories(end_sound PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(end_sound PUBLIC PkgConfig::SDL2 ${CMAKE_DL_LIBS})
target_compile_options(end_sound PRIVATE -Wall -Wextra -Wpedantic)

# Creatures: the shared entity code (core, ai, render) and the Ender Dragon.
add_library(end_entities
    entities/core/EntityManager.cpp
    entities/ai/DragonFlight.cpp
    entities/render/SkinModel.cpp
    entities/render/TextureLoader.cpp
    entities/render/PngReader.cpp
    entities/render/BitmapFont.cpp
    entities/mobs/boss/ender_dragon/EnderDragon.cpp
    entities/mobs/boss/ender_dragon/EnderDragonModel.cpp
    entities/mobs/boss/ender_dragon/DragonDeathRays.cpp
    entities/mobs/boss/ender_dragon/DragonBreath.cpp
    entities/core/EntityPhysics.cpp
    entities/ai/EndermanBrain.cpp
    entities/mobs/hostile/enderman/Enderman.cpp
    entities/mobs/hostile/enderman/EndermanModel.cpp
)
target_include_directories(end_entities PUBLIC
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/core"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/ai"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/render"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/boss/ender_dragon"
    "${CMAKE_CURRENT_SOURCE_DIR}/entities/mobs/hostile/enderman"
)
target_link_libraries(end_entities PUBLIC end_world OpenGL::GL PkgConfig::GLEW PkgConfig::PNG)
target_compile_options(end_entities PRIVATE -Wall -Wextra -Wpedantic)

set(END_RUNTIME_DIR "${CMAKE_CURRENT_BINARY_DIR}")
set(END_ATLAS "${END_RUNTIME_DIR}/end_atlas.png")
set(END_TEXTURE_FILES
    end_stone obsidian bedrock chorus_plant chorus_flower chorus_flower_dead
    destroy_stage_0 destroy_stage_1 destroy_stage_2 destroy_stage_3 destroy_stage_4
    destroy_stage_5 destroy_stage_6 destroy_stage_7 destroy_stage_8 destroy_stage_9)
set(END_ATLAS_DEPENDENCIES
    "${CMAKE_CURRENT_SOURCE_DIR}/generate_atlas.py"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/textures/generate_atlas.py")
foreach(texture IN LISTS END_TEXTURE_FILES)
    list(APPEND END_ATLAS_DEPENDENCIES
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/${texture}.png")
endforeach()
add_custom_command(
    OUTPUT "${END_ATLAS}"
    COMMAND "${CMAKE_COMMAND}" -E make_directory "${END_RUNTIME_DIR}"
    COMMAND "${Python3_EXECUTABLE}" "${CMAKE_CURRENT_SOURCE_DIR}/generate_atlas.py"
            --output "${END_ATLAS}"
    DEPENDS ${END_ATLAS_DEPENDENCIES}
    VERBATIM
)
add_custom_target(end_texture_atlas ALL DEPENDS "${END_ATLAS}")

add_executable(mini_end
    EndGame.cpp
    "${CMAKE_CURRENT_SOURCE_DIR}/../src/TextureAtlas.cpp"
)
target_include_directories(mini_end PRIVATE
    "${CMAKE_CURRENT_SOURCE_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/../src"
)
target_link_libraries(mini_end PRIVATE
    end_world
    end_sound
    end_entities
    OpenGL::GL
    PkgConfig::GLFW
    PkgConfig::GLEW
    PkgConfig::PNG
)
target_compile_definitions(mini_end PRIVATE
    END_ATLAS_PATH="${END_ATLAS}"
    END_CRYSTAL_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/end_crystal.png"
    END_AUDIO_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    END_CRYSTAL_BEAM_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/gui/end_crystal_beam.png"
    END_GATEWAY_BEAM_TEXTURE_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/gui/end_gateway_beam.png"
    END_BOSS_BAR_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/gui/boss_bar"
    END_FONT_PATH="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/font/ascii.png"
    END_DRAGON_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/enderdragon"
    END_ENDERMAN_TEXTURE_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/entity/enderman"
)
target_compile_options(mini_end PRIVATE -Wall -Wextra -Wpedantic)
set_target_properties(mini_end PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${END_RUNTIME_DIR}")
add_dependencies(mini_end end_texture_atlas)

enable_testing()
add_executable(end_world_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndWorldTests.cpp")
target_link_libraries(end_world_tests PRIVATE end_world)
target_compile_options(end_world_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_world_tests COMMAND end_world_tests)

add_executable(end_dragon_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndDragonTests.cpp")
target_link_libraries(end_dragon_tests PRIVATE end_entities)
target_compile_options(end_dragon_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_dragon_tests COMMAND end_dragon_tests)

add_executable(end_enderman_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndEndermanTests.cpp")
target_link_libraries(end_enderman_tests PRIVATE end_entities)
target_compile_options(end_enderman_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_enderman_tests COMMAND end_enderman_tests)

add_executable(end_font_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndFontTests.cpp")
target_link_libraries(end_font_tests PRIVATE end_entities)
target_compile_options(end_font_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_font_tests COMMAND end_font_tests)

add_executable(end_sound_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndSoundTests.cpp")
target_link_libraries(end_sound_tests PRIVATE end_sound)
target_compile_options(end_sound_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME end_sound_tests COMMAND end_sound_tests)
add_test(NAME end_sound_assets COMMAND end_sound_tests
         "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio")
set_tests_properties(end_sound_assets PROPERTIES
    ENVIRONMENT "SDL_AUDIODRIVER=dummy")
'''

# --------------------------------------------------------------------------
FILES["tests/EndWorldTests.cpp"] = r'''#include "EndChunk.hpp"
#include "EndWorld.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <map>
#include <set>
#include <tuple>
#include <utility>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

end_dim::Block blockAt(std::uint64_t seed, int x, int y, int z, int gatewaysOpen = 0) {
    const int chunkX = floorDivide(x, end_dim::Chunk::Size);
    const int chunkZ = floorDivide(z, end_dim::Chunk::Size);
    end_dim::Chunk chunk(chunkX, chunkZ);
    end_dim::World::generateChunkData(chunk, seed, gatewaysOpen);
    return chunk.get(x - chunkX * end_dim::Chunk::Size, y,
                     z - chunkZ * end_dim::Chunk::Size);
}

}

int main() {
    constexpr std::uint64_t Seed = 937;
    using end_dim::Block;
    using end_dim::World;

    const int surface = World::surfaceHeightAt(14, 0, Seed);
    check(surface > 0 && blockAt(Seed, 14, surface, 0) == Block::EndStone,
          "the main island surface is end stone");
    check(blockAt(Seed, 14, surface + 1, 0) == Block::Air,
          "air above the main island");

    // Exit podium: column in the middle, raised rim, sunken basin.
    check(blockAt(Seed, 0, World::IslandTop + 3, 0) == Block::Bedrock,
          "podium column is four blocks tall");
    check(blockAt(Seed, 0, World::IslandTop + 4, 0) == Block::Air,
          "nothing above the podium column");
    check(blockAt(Seed, 3, World::IslandTop, 0) == Block::Bedrock,
          "podium rim is bedrock");
    check(blockAt(Seed, 3, World::IslandTop + 1, 0) == Block::Air,
          "podium rim is a single layer");
    check(blockAt(Seed, 1, World::IslandTop, 1) == Block::Air,
          "podium basin is open");
    check(blockAt(Seed, 1, World::IslandTop - 1, 1) == Block::Bedrock,
          "podium basin floor is bedrock");
    check(blockAt(Seed, 5, World::IslandTop, 0) == Block::EndStone,
          "ground next to the podium is flat end stone");

    // The island is not flat: some column is higher and some lower than the centre.
    int highest = World::IslandTop;
    int lowest = World::IslandTop;
    for (int x = -45; x <= 45; ++x) {
        for (int z = -45; z <= 45; ++z) {
            const int height = World::surfaceHeightAt(x, z, Seed);
            if (height < 0) continue;
            highest = std::max(highest, height);
            lowest = std::min(lowest, height);
        }
    }
    check(highest >= World::IslandTop + 4, "the island has hills");
    check(lowest <= World::IslandTop - 3, "the island has pits");
    check(highest < 76, "hills stay below the lowest tower");
    check(blockAt(Seed, 300, World::IslandTop, 300) == Block::Air,
          "the void between the islands is empty");
    check(blockAt(Seed, 14, 0, 0) == Block::Air, "nothing at the bottom of the world");

    const auto towers = World::pillars();
    std::set<int> heights;
    for (const auto& tower : towers) {
        heights.insert(tower.height);
        check(tower.height >= 76 && tower.height <= 103, "pillar height in range");
        check(blockAt(Seed, tower.x, tower.height, tower.z) == Block::Obsidian,
              "pillar top is obsidian");
        check(blockAt(Seed, tower.x, tower.height + 1, tower.z) == Block::Bedrock,
              "bedrock cap on top of a pillar");
        check(blockAt(Seed, tower.x, tower.crystalY(), tower.z) == Block::Air,
              "room for the crystal above the cap");
        const int base = World::surfaceHeightAt(tower.x, tower.z, Seed);
        check(base >= 0 && blockAt(Seed, tower.x, base + 1, tower.z) == Block::Obsidian,
              "pillar stands on the island");
    }
    check(heights.size() == towers.size(), "every pillar has its own height");

    const auto spawn = World::findSpawnPoint(Seed);
    check(blockAt(Seed, spawn.x, spawn.y - 1, spawn.z) == Block::EndStone,
          "spawn stands on end stone");
    check(blockAt(Seed, spawn.x, spawn.y, spawn.z) == Block::Air, "spawn feet are free");
    check(blockAt(Seed, spawn.x, spawn.y + 1, spawn.z) == Block::Air, "spawn head is free");

    check(blockAt(Seed, 20, World::IslandTop, 7) == blockAt(Seed, 20, World::IslandTop, 7),
          "generation is deterministic");

    // Gateways: twenty on a ring, opened one at a time, each leading to its own island.
    {
        const auto g = World::gatewayMain(0);
        const float ring = std::sqrt(static_cast<float>(g.x * g.x + g.z * g.z));
        check(ring > 95.0f && ring < 97.0f && g.y == World::GatewayHeight,
              "gateways float on a ring of radius 96");
        check(blockAt(Seed, g.x, g.y, g.z, 0) == Block::Air, "no gateway before one is opened");
        check(blockAt(Seed, g.x, g.y, g.z, 1) == Block::EndGateway, "the portal block");
        check(blockAt(Seed, g.x, g.y - 1, g.z, 1) == Block::Bedrock, "bedrock under it");
        check(blockAt(Seed, g.x + 1, g.y - 1, g.z, 1) == Block::Bedrock
                  && blockAt(Seed, g.x - 1, g.y - 1, g.z, 1) == Block::Bedrock
                  && blockAt(Seed, g.x, g.y - 1, g.z + 1, 1) == Block::Bedrock
                  && blockAt(Seed, g.x, g.y - 1, g.z - 1, 1) == Block::Bedrock,
              "the bedrock under it is a plus");
        check(blockAt(Seed, g.x, g.y + 1, g.z, 1) == Block::EndGateway,
              "the portal is two blocks tall, so a player fits inside");
        check(blockAt(Seed, g.x, g.y + 2, g.z, 1) == Block::Bedrock, "a bedrock cap above it");
        check(blockAt(Seed, g.x + 1, g.y, g.z, 1) == Block::Air
                  && blockAt(Seed, g.x + 1, g.y + 1, g.z, 1) == Block::Air
                  && blockAt(Seed, g.x + 1, g.y + 2, g.z, 1) == Block::Air,
              "the sides are open, so you can walk in");
        // A player is 1.8 blocks tall: standing in the portal, nothing solid is in the way.
        const auto inside = [&](int dy) { return end_dim::isSolidBlock(blockAt(Seed, g.x, g.y + dy, g.z, 1)); };
        check(!inside(0) && !inside(1), "the portal's cells are free to stand in");
        check(!end_dim::isSolidBlock(Block::EndGateway), "the portal block is walk-through");
        const auto g5 = World::gatewayMain(5);
        check(blockAt(Seed, g5.x, g5.y, g5.z, 1) == Block::Air, "the other gateways stay closed");
        check(blockAt(Seed, g5.x, g5.y, g5.z, 6) == Block::EndGateway, "until they are opened");

        // The islands: far out, solid, with a gateway on top once it is open.
        bool allIslands = true;
        bool allLandings = true;
        for (int i = 0; i < World::GatewayCount; ++i) {
            const auto e = World::gatewayExit(i, Seed);
            const float far = std::sqrt(static_cast<float>(e.x * e.x + e.z * e.z));
            allIslands = allIslands && far > 1000.0f && World::surfaceHeightAt(e.x, e.z, Seed) == e.y - 2;
            const auto land = World::gatewayLanding(i, Seed);
            allLandings = allLandings
                && blockAt(Seed, land.x, land.y - 1, land.z, i + 1) == Block::EndStone
                && blockAt(Seed, land.x, land.y, land.z, i + 1) == Block::Air
                && blockAt(Seed, land.x, land.y + 1, land.z, i + 1) == Block::Air;
        }
        check(allIslands, "all twenty islands are far out, with the gateway just above the ground");
        check(allLandings, "you arrive on end stone with room to stand on every island");
        const auto e0 = World::gatewayExit(0, Seed);
        check(blockAt(Seed, e0.x, e0.y, e0.z, 1) == Block::EndGateway, "the way back is open too");
        check(blockAt(Seed, e0.x, e0.y, e0.z, 0) == Block::Air, "and closed with the rest");
        const auto back = World::gatewayReturn(0);
        check(blockAt(Seed, back.x, back.y - 1, back.z, 1) == Block::Bedrock
                  && blockAt(Seed, back.x, back.y, back.z, 1) == Block::Air
                  && blockAt(Seed, back.x, back.y + 1, back.z, 1) == Block::Air,
              "you come back standing on top of the ring gateway");
    }

    // Chorus plants: on the outer islands only, whole, rooted in end stone.
    {
        const auto e = World::gatewayExit(0, Seed);
        std::map<std::pair<int, int>, end_dim::Chunk> area;
        const int firstX = floorDivide(e.x - 60, end_dim::Chunk::Size);
        const int lastX = floorDivide(e.x + 60, end_dim::Chunk::Size);
        const int firstZ = floorDivide(e.z - 60, end_dim::Chunk::Size);
        const int lastZ = floorDivide(e.z + 60, end_dim::Chunk::Size);
        for (int cz = firstZ; cz <= lastZ; ++cz) {
            for (int cx = firstX; cx <= lastX; ++cx) {
                auto placed = area.emplace(std::make_pair(cx, cz), end_dim::Chunk(cx, cz));
                World::generateChunkData(placed.first->second, Seed, World::GatewayCount);
            }
        }
        const auto at = [&area](int x, int y, int z) {
            const int cx = floorDivide(x, end_dim::Chunk::Size);
            const int cz = floorDivide(z, end_dim::Chunk::Size);
            const auto found = area.find(std::make_pair(cx, cz));
            if (found == area.end()) return Block::Air;
            return found->second.get(x - cx * end_dim::Chunk::Size, y, z - cz * end_dim::Chunk::Size);
        };
        std::vector<std::tuple<int, int, int>> chorus;
        int flowers = 0;
        bool flowersOnStems = true;
        bool clearOfGateway = true;
        for (int x = e.x - 60; x <= e.x + 60; ++x) {
            for (int z = e.z - 60; z <= e.z + 60; ++z) {
                for (int y = 40; y < 100; ++y) {
                    const Block b = at(x, y, z);
                    if (!end_dim::isChorus(b)) continue;
                    chorus.emplace_back(x, y, z);
                    if (b == Block::ChorusFlowerDead) {
                        ++flowers;
                        flowersOnStems = flowersOnStems && at(x, y - 1, z) == Block::ChorusPlant;
                    }
                    if ((x - e.x) * (x - e.x) + (z - e.z) * (z - e.z) < 10 * 10) clearOfGateway = false;
                }
            }
        }
        check(chorus.size() > 20, "chorus plants grow on a gateway island");
        check(flowers > 3, "with grown flowers at their tips");
        check(flowersOnStems, "every flower sits on a stem");
        check(clearOfGateway, "none grows over the gateway");

        // Every plant is one piece with end stone under some part of it: nothing floats,
        // nothing is cut off at a chunk border.
        std::set<std::tuple<int, int, int>> done;
        bool allRooted = true;
        for (const auto& start : chorus) {
            if (done.count(start) != 0) continue;
            std::vector<std::tuple<int, int, int>> pending{start};
            done.insert(start);
            bool rooted = false;
            bool touchesWindowEdge = false;
            while (!pending.empty()) {
                const auto cell = pending.back();
                pending.pop_back();
                const int x = std::get<0>(cell);
                const int y = std::get<1>(cell);
                const int z = std::get<2>(cell);
                if (at(x, y - 1, z) == Block::EndStone) rooted = true;
                if (std::abs(x - e.x) > 50 || std::abs(z - e.z) > 50) touchesWindowEdge = true;
                const int steps[6][3] = {{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}};
                for (const auto& step : steps) {
                    const auto neighbour = std::make_tuple(x + step[0], y + step[1], z + step[2]);
                    if (done.count(neighbour) != 0) continue;
                    if (!end_dim::isChorus(at(x + step[0], y + step[1], z + step[2]))) continue;
                    done.insert(neighbour);
                    pending.push_back(neighbour);
                }
            }
            // A plant at the very edge of the scanned window may be rooted outside it.
            allRooted = allRooted && (rooted || touchesWindowEdge);
        }
        check(allRooted, "every chorus plant is rooted in end stone and in one piece");

        // The main island has none.
        bool mainIslandBare = true;
        for (int cz = -4; cz <= 4; ++cz) {
            for (int cx = -4; cx <= 4; ++cx) {
                end_dim::Chunk chunk(cx, cz);
                World::generateChunkData(chunk, Seed, World::GatewayCount);
                for (int y = 0; y < end_dim::Chunk::Height; ++y) {
                    for (int z = 0; z < end_dim::Chunk::Size; ++z) {
                        for (int x = 0; x < end_dim::Chunk::Size; ++x) {
                            mainIslandBare = mainIslandBare && !end_dim::isChorus(chunk.get(x, y, z));
                        }
                    }
                }
            }
        }
        check(mainIslandBare, "the main island has no chorus plants");
        check(!end_dim::hidesFaces(Block::ChorusPlant) && end_dim::hidesFaces(Block::EndStone),
              "a plant does not hide the faces next to it, a stone block does");
    }

    if (failures == 0) std::cout << "End world tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

# --------------------------------------------------------------------------
FILES["end/EndSound.hpp"] = r'''#pragma once

#include <SDL.h>

#include <array>
#include <cstddef>
#include <cstdint>
#include <filesystem>
#include <random>
#include <string>
#include <vector>

namespace end_dim {

enum class Sound : std::uint8_t {
    CrystalExplosion,   // assets/audio/end_crystal/explode*.ogg
    DragonWings,        // assets/audio/ender_dragon/wings*.ogg
    DragonGrowl,        // growl*.ogg
    DragonHit,          // hit*.ogg
    DragonDeath,        // end.ogg
    EndermanIdle,       // assets/audio/enderman/idle*.ogg
    EndermanScream,     // scream*.ogg
    EndermanHit,        // hit*.ogg
    EndermanDeath,      // death.ogg
    EndermanStare,      // stare.ogg
    EndermanPortal,     // portal*.ogg (teleporting)
    Count
};

// A random variant in [0, count) that differs from the previous one when it can.
int chooseSoundVariant(std::mt19937& random, int count, int previous);

class SoundPlayer {
public:
    SoundPlayer() = default;
    ~SoundPlayer();

    SoundPlayer(const SoundPlayer&) = delete;
    SoundPlayer& operator=(const SoundPlayer&) = delete;

    // audioDirectory holds one folder per sound group (end_crystal/, ...).
    // Without libsndfile or an audio device the game simply runs silently.
    bool initialize(const std::filesystem::path& audioDirectory,
                    float masterVolume = 0.35f);
    void shutdown();
    void setMasterVolume(float volume);
    float masterVolume() const { return volume; }
    bool isAvailable() const { return audioDevice != 0; }

    // gain 0..1 scales this one sound (use it for distance).
    void play(Sound sound, float gain = 1.0f);

    std::size_t variantCount(Sound sound) const;

private:
    struct Sample {
        std::vector<std::int16_t> stereoPcm;
    };

    struct SampleSet {
        std::vector<Sample> variants;
        int previousVariant{-1};
    };

    struct Voice {
        const Sample* sample{nullptr};
        std::size_t frame{0};
        float gain{0.0f};
    };

    static constexpr int OutputRate = 44100;
    static constexpr int MaximumChannels = 8;
    static constexpr std::size_t VoiceCount = 16;

    SDL_AudioDeviceID audioDevice{0};
    bool initializedAudioSubsystem{false};
    void* decoderLibrary{nullptr};
    float volume{0.35f};
    std::array<SampleSet, static_cast<std::size_t>(Sound::Count)> samples;
    std::array<Voice, VoiceCount> voices{};
    std::mt19937 random{std::random_device{}()};

    bool loadAll(const std::filesystem::path& audioDirectory);
    std::size_t loadDirectory(SampleSet& target, const std::filesystem::path& directory,
                              const std::string& prefix);
    bool loadOgg(const std::filesystem::path& path, Sample& sample);
    static void audioCallback(void* userData, Uint8* stream, int length);
    void mixAudio(Uint8* stream, int length);
};

}
'''

# --------------------------------------------------------------------------
FILES["end/EndSound.cpp"] = r'''#include "EndSound.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <limits>
#include <utility>

namespace end_dim {
namespace {

using FrameCount = long long;
struct DecoderFile;

struct DecoderInfo {
    FrameCount frames;
    int sampleRate;
    int channels;
    int format;
    int sections;
    int seekable;
};

using DecoderOpen = DecoderFile* (*)(const char*, int, DecoderInfo*);
using DecoderReadFrames = FrameCount (*)(DecoderFile*, short*, FrameCount);
using DecoderClose = int (*)(DecoderFile*);

constexpr int DecoderReadMode = 0x10;

int clampSample(int value) {
    return std::clamp(value,
        static_cast<int>(std::numeric_limits<std::int16_t>::min()),
        static_cast<int>(std::numeric_limits<std::int16_t>::max()));
}

std::size_t soundIndex(Sound sound) { return static_cast<std::size_t>(sound); }

}

int chooseSoundVariant(std::mt19937& random, int count, int previous) {
    if (count <= 0) return -1;
    if (count == 1) return 0;
    std::uniform_int_distribution<int> distribution(0, count - 1);
    int selected = distribution(random);
    if (selected == previous) {
        const int offset = 1 + distribution(random) % (count - 1);
        selected = (selected + offset) % count;
    }
    return selected;
}

SoundPlayer::~SoundPlayer() {
    shutdown();
}

bool SoundPlayer::initialize(const std::filesystem::path& audioDirectory,
                             float masterVolume) {
    shutdown();
    setMasterVolume(masterVolume);

    decoderLibrary = dlopen("libsndfile.so.1", RTLD_NOW | RTLD_LOCAL);
    if (decoderLibrary == nullptr) {
        std::cerr << "Warning: libsndfile is unavailable; End sound is disabled\n";
        return false;
    }
    if (!loadAll(audioDirectory)) {
        shutdown();
        std::cerr << "Warning: no End sound assets could be loaded; continuing silently\n";
        return false;
    }

    if ((SDL_WasInit(SDL_INIT_AUDIO) & SDL_INIT_AUDIO) == 0) {
        if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) {
            std::cerr << "Warning: could not initialize SDL audio: "
                      << SDL_GetError() << "; continuing silently\n";
            shutdown();
            return false;
        }
        initializedAudioSubsystem = true;
    }

    SDL_AudioSpec requested{};
    requested.freq = OutputRate;
    requested.format = AUDIO_S16SYS;
    requested.channels = 2;
    requested.samples = 1024;
    requested.callback = &SoundPlayer::audioCallback;
    requested.userdata = this;
    SDL_AudioSpec obtained{};
    audioDevice = SDL_OpenAudioDevice(nullptr, 0, &requested, &obtained, 0);
    if (audioDevice == 0) {
        std::cerr << "Warning: could not open an audio device: "
                  << SDL_GetError() << "; continuing silently\n";
        shutdown();
        return false;
    }
    SDL_PauseAudioDevice(audioDevice, 0);
    return true;
}

void SoundPlayer::shutdown() {
    if (audioDevice != 0) {
        SDL_CloseAudioDevice(audioDevice);
        audioDevice = 0;
    }
    if (initializedAudioSubsystem) {
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        initializedAudioSubsystem = false;
    }
    for (SampleSet& sampleSet : samples) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
    }
    voices.fill({});
    if (decoderLibrary != nullptr) {
        dlclose(decoderLibrary);
        decoderLibrary = nullptr;
    }
}

void SoundPlayer::setMasterVolume(float value) {
    volume = std::isfinite(value) ? std::clamp(value, 0.0f, 1.0f) : 0.35f;
}

std::size_t SoundPlayer::variantCount(Sound sound) const {
    return samples[soundIndex(sound)].variants.size();
}

bool SoundPlayer::loadAll(const std::filesystem::path& audioDirectory) {
    struct Source {
        Sound sound;
        const char* folder;
        const char* prefix;
    };
    // The folder was spelled "end_cristal" on disk, so both spellings work.
    const Source sources[] = {
        {Sound::CrystalExplosion, "end_crystal", "explode"},
        {Sound::CrystalExplosion, "end_cristal", "explode"},
        {Sound::DragonWings, "ender_dragon", "wings"},
        {Sound::DragonGrowl, "ender_dragon", "growl"},
        {Sound::DragonHit, "ender_dragon", "hit"},
        {Sound::DragonDeath, "ender_dragon", "end"},
        {Sound::EndermanIdle, "enderman", "idle"},
        {Sound::EndermanScream, "enderman", "scream"},
        {Sound::EndermanHit, "enderman", "hit"},
        {Sound::EndermanDeath, "enderman", "death"},
        {Sound::EndermanStare, "enderman", "stare"},
        {Sound::EndermanPortal, "enderman", "portal"},
    };
    bool anyLoaded = false;
    for (const Source& source : sources) {
        SampleSet& target = samples[soundIndex(source.sound)];
        if (!target.variants.empty()) continue;   // an earlier spelling already worked
        target.previousVariant = -1;
        anyLoaded = loadDirectory(target, audioDirectory / source.folder, source.prefix) > 0
            || anyLoaded;
    }
    return anyLoaded;
}

std::size_t SoundPlayer::loadDirectory(SampleSet& target,
                                       const std::filesystem::path& directory,
                                       const std::string& prefix) {
    std::error_code error;
    if (!std::filesystem::is_directory(directory, error)) return 0;
    std::vector<std::filesystem::path> files;
    for (const auto& entry : std::filesystem::directory_iterator(directory, error)) {
        if (!entry.is_regular_file(error)) continue;
        const std::string name = entry.path().filename().string();
        if (name.size() >= prefix.size() + 4 && name.compare(0, prefix.size(), prefix) == 0
            && entry.path().extension() == ".ogg") {
            files.push_back(entry.path());
        }
    }
    std::sort(files.begin(), files.end());
    for (const auto& file : files) {
        Sample sample;
        if (loadOgg(file, sample)) {
            target.variants.push_back(std::move(sample));
        } else {
            std::cerr << "Warning: could not load sound '" << file.string() << "'\n";
        }
    }
    return target.variants.size();
}

bool SoundPlayer::loadOgg(const std::filesystem::path& path, Sample& sample) {
    void* openSymbol = dlsym(decoderLibrary, "sf_open");
    void* readSymbol = dlsym(decoderLibrary, "sf_readf_short");
    void* closeSymbol = dlsym(decoderLibrary, "sf_close");
    DecoderOpen open = nullptr;
    DecoderReadFrames readFrames = nullptr;
    DecoderClose close = nullptr;
    static_assert(sizeof(open) == sizeof(openSymbol));
    std::memcpy(&open, &openSymbol, sizeof(open));
    std::memcpy(&readFrames, &readSymbol, sizeof(readFrames));
    std::memcpy(&close, &closeSymbol, sizeof(close));
    if (open == nullptr || readFrames == nullptr || close == nullptr) {
        std::cerr << "Warning: libsndfile is missing required decoder functions\n";
        return false;
    }

    DecoderInfo info{};
    DecoderFile* file = open(path.c_str(), DecoderReadMode, &info);
    if (file == nullptr) return false;
    if (info.frames <= 0 || info.sampleRate <= 0 || info.channels <= 0
        || info.channels > MaximumChannels
        || static_cast<unsigned long long>(info.frames)
            > std::numeric_limits<std::size_t>::max()
                / static_cast<std::size_t>(info.channels)) {
        close(file);
        return false;
    }

    const std::size_t frameCount = static_cast<std::size_t>(info.frames);
    std::vector<std::int16_t> decoded(frameCount * static_cast<std::size_t>(info.channels));
    const FrameCount framesRead = readFrames(file, decoded.data(), info.frames);
    close(file);
    if (framesRead <= 0) return false;
    decoded.resize(static_cast<std::size_t>(framesRead)
                   * static_cast<std::size_t>(info.channels));

    const double resampleRatio = static_cast<double>(OutputRate) / info.sampleRate;
    const std::size_t outputFrames = std::max<std::size_t>(
        1, static_cast<std::size_t>(std::ceil(static_cast<double>(framesRead) * resampleRatio)));
    if (outputFrames > std::numeric_limits<std::size_t>::max() / 2) return false;
    sample.stereoPcm.resize(outputFrames * 2);
    for (std::size_t frame = 0; frame < outputFrames; ++frame) {
        const std::size_t sourceFrame = std::min(
            static_cast<std::size_t>(framesRead - 1),
            static_cast<std::size_t>(static_cast<double>(frame) / resampleRatio));
        const std::size_t sourceOffset =
            sourceFrame * static_cast<std::size_t>(info.channels);
        int left = decoded[sourceOffset];
        int right = info.channels > 1 ? decoded[sourceOffset + 1] : left;
        if (info.channels > 2) {
            int sum = 0;
            for (int channel = 0; channel < info.channels; ++channel) {
                sum += decoded[sourceOffset + static_cast<std::size_t>(channel)];
            }
            left = right = sum / info.channels;
        }
        sample.stereoPcm[frame * 2] = static_cast<std::int16_t>(left);
        sample.stereoPcm[frame * 2 + 1] = static_cast<std::int16_t>(right);
    }
    return true;
}

void SoundPlayer::play(Sound sound, float gain) {
    if (audioDevice == 0 || volume <= 0.0f || !std::isfinite(gain) || gain <= 0.0f) return;
    SampleSet& sampleSet = samples[soundIndex(sound)];
    if (sampleSet.variants.empty()) return;

    const int selected = chooseSoundVariant(
        random, static_cast<int>(sampleSet.variants.size()), sampleSet.previousVariant);
    if (selected < 0) return;
    sampleSet.previousVariant = selected;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) {
                return first.frame > second.frame;
            });
    }
    *voice = {&sampleSet.variants[static_cast<std::size_t>(selected)], 0,
              volume * std::min(gain, 1.0f)};
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundPlayer::audioCallback(void* userData, Uint8* stream, int length) {
    static_cast<SoundPlayer*>(userData)->mixAudio(stream, length);
}

void SoundPlayer::mixAudio(Uint8* stream, int length) {
    std::memset(stream, 0, static_cast<std::size_t>(length));
    auto* output = reinterpret_cast<std::int16_t*>(stream);
    const std::size_t outputSamples = static_cast<std::size_t>(length) / sizeof(*output);
    for (Voice& voice : voices) {
        if (voice.sample == nullptr) continue;
        const std::size_t sampleCount = voice.sample->stereoPcm.size();
        std::size_t outputIndex = 0;
        while (outputIndex + 1 < outputSamples && voice.frame * 2 + 1 < sampleCount) {
            for (std::size_t channel = 0; channel < 2; ++channel) {
                const int mixed = static_cast<int>(output[outputIndex])
                    + static_cast<int>(
                        static_cast<float>(voice.sample->stereoPcm[voice.frame * 2 + channel])
                        * voice.gain);
                output[outputIndex++] = static_cast<std::int16_t>(clampSample(mixed));
            }
            ++voice.frame;
        }
        if (voice.frame * 2 + 1 >= sampleCount) voice = {};
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["tests/EndSoundTests.cpp"] = r'''#include "EndSound.hpp"

#include <iostream>
#include <set>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

}

int main(int argc, char** argv) {
    // Variant choice: always in range, never the same twice in a row.
    std::mt19937 random(7);
    int previous = -1;
    std::set<int> seen;
    bool repeated = false;
    bool outOfRange = false;
    for (int i = 0; i < 400; ++i) {
        const int variant = end_dim::chooseSoundVariant(random, 4, previous);
        if (variant < 0 || variant > 3) outOfRange = true;
        if (variant == previous) repeated = true;
        seen.insert(variant);
        previous = variant;
    }
    check(!outOfRange, "variant stays in range");
    check(!repeated, "the same variant is never played twice in a row");
    check(seen.size() == 4, "every variant gets picked");
    check(end_dim::chooseSoundVariant(random, 1, 0) == 0, "a single variant is always used");
    check(end_dim::chooseSoundVariant(random, 0, -1) == -1, "no variants gives -1");

    // Optional: pass the audio folder to check that the real files load.
    if (argc > 1) {
        end_dim::SoundPlayer player;
        check(player.initialize(argv[1], 0.0f), "End sounds load");
        check(player.variantCount(end_dim::Sound::CrystalExplosion) == 4,
              "four crystal explosion sounds");
        check(player.variantCount(end_dim::Sound::DragonWings) == 6, "six wing sounds");
        check(player.variantCount(end_dim::Sound::DragonGrowl) == 4, "four growl sounds");
        check(player.variantCount(end_dim::Sound::DragonHit) == 4, "four hit sounds");
        check(player.variantCount(end_dim::Sound::DragonDeath) == 1, "one death sound");
        check(player.variantCount(end_dim::Sound::EndermanIdle) == 5, "five enderman idle sounds");
        check(player.variantCount(end_dim::Sound::EndermanScream) == 4, "four enderman screams");
        check(player.variantCount(end_dim::Sound::EndermanHit) == 4, "four enderman hit sounds");
        check(player.variantCount(end_dim::Sound::EndermanDeath) == 1, "one enderman death sound");
        check(player.variantCount(end_dim::Sound::EndermanStare) == 1, "one enderman stare sound");
        check(player.variantCount(end_dim::Sound::EndermanPortal) == 2, "two teleport sounds");
    }

    if (failures == 0) std::cout << "End sound tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/Pose.hpp"] = r'''#pragma once

#include "EndPlayer.hpp"

#include <cmath>

namespace end_dim {

constexpr float Pi = 3.14159265358979323846f;

inline float wrapAngle(float angle) {
    while (angle > Pi) angle -= 2.0f * Pi;
    while (angle < -Pi) angle += 2.0f * Pi;
    return angle;
}

// Direction of travel: yaw 0 = +x, yaw 90 degrees = +z; pitch > 0 = nose up.
inline Vec3 forwardVector(float yaw, float pitch) {
    const float horizontal = std::cos(pitch);
    return Vec3{std::cos(yaw) * horizontal, std::sin(pitch), std::sin(yaw) * horizontal};
}

// A rigid transform (rotation + translation). `a * b` applies b first, then a,
// so child poses are written parent * local.
struct Pose {
    float m[3][3]{{1.0f, 0.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, {0.0f, 0.0f, 1.0f}};
    Vec3 t{};

    Vec3 apply(Vec3 v) const {
        return Vec3{m[0][0] * v.x + m[0][1] * v.y + m[0][2] * v.z + t.x,
                    m[1][0] * v.x + m[1][1] * v.y + m[1][2] * v.z + t.y,
                    m[2][0] * v.x + m[2][1] * v.y + m[2][2] * v.z + t.z};
    }

    Pose operator*(const Pose& local) const {
        Pose result;
        for (int row = 0; row < 3; ++row) {
            for (int column = 0; column < 3; ++column) {
                float sum = 0.0f;
                for (int k = 0; k < 3; ++k) sum += m[row][k] * local.m[k][column];
                result.m[row][column] = sum;
            }
        }
        result.t = apply(local.t);
        return result;
    }

    static Pose translation(Vec3 offset) {
        Pose pose;
        pose.t = offset;
        return pose;
    }
    static Pose rotationX(float angle) {
        Pose pose;
        const float c = std::cos(angle);
        const float s = std::sin(angle);
        pose.m[1][1] = c; pose.m[1][2] = -s;
        pose.m[2][1] = s; pose.m[2][2] = c;
        return pose;
    }
    static Pose rotationY(float angle) {
        Pose pose;
        const float c = std::cos(angle);
        const float s = std::sin(angle);
        pose.m[0][0] = c; pose.m[0][2] = s;
        pose.m[2][0] = -s; pose.m[2][2] = c;
        return pose;
    }
    static Pose rotationZ(float angle) {
        Pose pose;
        const float c = std::cos(angle);
        const float s = std::sin(angle);
        pose.m[0][0] = c; pose.m[0][1] = -s;
        pose.m[1][0] = s; pose.m[1][1] = c;
        return pose;
    }

    // A model part: offset in texture pixels (1 block = 16 px), then the
    // rotations in the order Z, Y, X (X is applied to the points first).
    static Pose part(Vec3 offsetPixels, float rx, float ry, float rz) {
        return translation(Vec3{offsetPixels.x / 16.0f, offsetPixels.y / 16.0f,
                                offsetPixels.z / 16.0f})
            * rotationZ(rz) * rotationY(ry) * rotationX(rx);
    }
};

// Where a creature stands in the world: its model faces local -z, which this
// turns to the travel direction (yaw/pitch), with an optional roll.
inline Pose entityPose(Vec3 position, float yaw, float pitch, float roll) {
    return Pose::translation(position) * Pose::rotationY(-(yaw + Pi * 0.5f))
        * Pose::rotationX(pitch) * Pose::rotationZ(roll);
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/SkinModel.hpp"] = r'''#pragma once

#include "Pose.hpp"

#include <vector>

namespace end_dim {

// Same layout as the game's vertex: position, uv, colour tint.
struct SkinVertex {
    float x;
    float y;
    float z;
    float u;
    float v;
    float r;
    float g;
    float b;
};

struct SkinSheet {
    int width;
    int height;
};

// One textured box of a model, in texture pixels: x/y/z is the minimum
// corner, w/h/d the size, u/v the texture origin (the classic "texOffs").
// The model is built with y pointing down, like the original entity models.
struct SkinBox {
    float x;
    float y;
    float z;
    float w;
    float h;
    float d;
    int u;
    int v;
    bool mirror;
    float inflate{0.0f};   // grows (or, if negative, shrinks) the box without changing its texture
};

// Adds the 6 faces of `box` (12 triangles). `pose` carries the part's
// transform all the way to the world.
void appendSkinBox(std::vector<SkinVertex>& out, const SkinBox& box, const Pose& pose,
                   SkinSheet sheet, float r, float g, float b);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/SkinModel.cpp"] = r'''#include "SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace end_dim {

void appendSkinBox(std::vector<SkinVertex>& out, const SkinBox& box, const Pose& pose,
                   SkinSheet sheet, float r, float g, float b) {
    float x0 = box.x - box.inflate;
    float x1 = box.x + box.w + box.inflate;
    if (box.mirror) std::swap(x0, x1);
    const float y0 = box.y - box.inflate;
    const float y1 = box.y + box.h + box.inflate;
    const float z0 = box.z - box.inflate;
    const float z1 = box.z + box.d + box.inflate;
    const Vec3 corners[8] = {
        {x0, y0, z0}, {x1, y0, z0}, {x1, y1, z0}, {x0, y1, z0},
        {x0, y0, z1}, {x1, y0, z1}, {x1, y1, z1}, {x0, y1, z1}};

    const float u = static_cast<float>(box.u);
    const float v = static_cast<float>(box.v);
    const float j = u;
    const float k = u + box.d;
    const float l = u + box.d + box.w;
    const float m = u + box.d + box.w + box.w;
    const float n = u + box.d + box.w + box.d;
    const float o = u + box.d + box.w + box.d + box.w;
    const float p = v;
    const float q = v + box.d;
    const float rr = v + box.d + box.h;

    struct Face {
        int corner[4];
        float u1;
        float v1;
        float u2;
        float v2;
    };
    // The classic cube unwrap: east, west, down, up, north, south.
    const Face faces[6] = {
        {{5, 1, 2, 6}, l, q, n, rr},
        {{0, 4, 7, 3}, j, q, k, rr},
        {{5, 4, 0, 1}, k, p, l, q},
        {{2, 3, 7, 6}, l, q, m, p},
        {{1, 0, 3, 2}, k, q, l, rr},
        {{4, 5, 6, 7}, n, q, o, rr}};

    const float sheetWidth = static_cast<float>(sheet.width);
    const float sheetHeight = static_cast<float>(sheet.height);
    for (const Face& face : faces) {
        const float us[4] = {face.u2, face.u1, face.u1, face.u2};
        const float vs[4] = {face.v1, face.v1, face.v2, face.v2};
        Vec3 world[4];
        for (int i = 0; i < 4; ++i) {
            const Vec3& c = corners[face.corner[i]];
            world[i] = pose.apply(Vec3{c.x / 16.0f, c.y / 16.0f, c.z / 16.0f});
        }
        // Cheap shading from the face direction (flat faces stay mid-bright).
        const Vec3 e1{world[1].x - world[0].x, world[1].y - world[0].y, world[1].z - world[0].z};
        const Vec3 e2{world[2].x - world[0].x, world[2].y - world[0].y, world[2].z - world[0].z};
        const float nx = e1.y * e2.z - e1.z * e2.y;
        const float ny = e1.z * e2.x - e1.x * e2.z;
        const float nz = e1.x * e2.y - e1.y * e2.x;
        const float length = std::sqrt(nx * nx + ny * ny + nz * nz);
        const float light = length > 1.0e-6f ? 0.78f + 0.22f * std::fabs(ny / length) : 0.9f;
        for (int index : {0, 1, 2, 0, 2, 3}) {
            out.push_back({world[index].x, world[index].y, world[index].z,
                           us[index] / sheetWidth, vs[index] / sheetHeight,
                           r * light, g * light, b * light});
        }
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/TextureLoader.hpp"] = r'''#pragma once

#include <GL/glew.h>

#include <string>
#include <vector>

namespace end_dim {

// Any PNG (palette, RGB, RGBA...) as an RGBA texture with nearest filtering.
// Returns 0 (and prints why) when the file cannot be read.
// outWidth / outHeight (optional) receive the size of the picture in pixels.
GLuint loadPngTexture(const char* path, bool repeat = false, int* outWidth = nullptr,
                      int* outHeight = nullptr);

// An RGBA picture already in memory, as a texture (nearest filtering).
GLuint createTextureRgba(const unsigned char* pixels, int width, int height, bool repeat = false);

// Several same-sized PNGs stacked into one texture, the first one on top
// (frame i occupies v in [i / n, (i + 1) / n]). Returns 0 if any is missing
// or the sizes differ.
GLuint loadPngStrip(const std::vector<std::string>& paths);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/TextureLoader.cpp"] = r'''#include "TextureLoader.hpp"

#include <png.h>

#include <iostream>
#include <vector>

namespace end_dim {

GLuint loadPngTexture(const char* path, bool repeat, int* outWidth, int* outHeight) {
    png_image image{};
    image.version = PNG_IMAGE_VERSION;
    if (png_image_begin_read_from_file(&image, path) == 0) {
        std::cerr << "Could not read " << path << ": " << image.message << '\n';
        png_image_free(&image);
        return 0;
    }
    image.format = PNG_FORMAT_RGBA;
    if (outWidth != nullptr) *outWidth = static_cast<int>(image.width);
    if (outHeight != nullptr) *outHeight = static_cast<int>(image.height);
    std::vector<unsigned char> pixels(PNG_IMAGE_SIZE(image));
    if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
        std::cerr << "Could not decode " << path << ": " << image.message << '\n';
        return 0;
    }
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    const GLint wrap = repeat ? GL_REPEAT : GL_CLAMP_TO_EDGE;
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, static_cast<GLsizei>(image.width),
                 static_cast<GLsizei>(image.height), 0, GL_RGBA, GL_UNSIGNED_BYTE,
                 pixels.data());
    return texture;
}

GLuint loadPngStrip(const std::vector<std::string>& paths) {
    if (paths.empty()) return 0;
    std::vector<unsigned char> all;
    png_uint_32 frameWidth = 0;
    png_uint_32 frameHeight = 0;
    for (const std::string& path : paths) {
        png_image image{};
        image.version = PNG_IMAGE_VERSION;
        if (png_image_begin_read_from_file(&image, path.c_str()) == 0) {
            std::cerr << "Could not read " << path << ": " << image.message << '\n';
            png_image_free(&image);
            return 0;
        }
        image.format = PNG_FORMAT_RGBA;
        if (frameWidth == 0) {
            frameWidth = image.width;
            frameHeight = image.height;
        } else if (image.width != frameWidth || image.height != frameHeight) {
            std::cerr << path << " has a different size from the other frames\n";
            png_image_free(&image);
            return 0;
        }
        std::vector<unsigned char> pixels(PNG_IMAGE_SIZE(image));
        if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
            std::cerr << "Could not decode " << path << ": " << image.message << '\n';
            return 0;
        }
        all.insert(all.end(), pixels.begin(), pixels.end());
    }
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, static_cast<GLsizei>(frameWidth),
                 static_cast<GLsizei>(frameHeight * paths.size()), 0, GL_RGBA,
                 GL_UNSIGNED_BYTE, all.data());
    return texture;
}

GLuint createTextureRgba(const unsigned char* pixels, int width, int height, bool repeat) {
    if (pixels == nullptr || width <= 0 || height <= 0) return 0;
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    const GLint wrap = repeat ? GL_REPEAT : GL_CLAMP_TO_EDGE;
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, width, height, 0, GL_RGBA, GL_UNSIGNED_BYTE, pixels);
    return texture;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/core/Entity.hpp"] = r'''#pragma once

#include "EndPlayer.hpp"

#include <functional>
#include <memory>
#include <utility>
#include <vector>

namespace end_dim {

// What a creature may look at when it thinks. Filled by the game each frame.
struct EntityContext {
    Vec3 playerPosition;                 // the player's chest
    Vec3 playerEye;                      // where the player's eyes are
    Vec3 playerLook;                     // unit vector the player is looking along
    std::vector<Vec3> crystalPositions;  // living end crystals (their glowing core)
    Vec3 perchPoint;                     // where a big flyer can land
    Vec3 islandCentre;                   // the middle of the circling ring
    std::function<bool(int, int, int)> isSolid;   // blocks, for things that fly into walls
};

class Entity {
public:
    virtual ~Entity() = default;
    virtual void update(float deltaTime, const EntityContext& context) = 0;
    // True once the creature is completely finished and can be deleted.
    virtual bool removable() const { return false; }

    Vec3 position() const { return pos; }

    // Creatures born during the last update (a fireball, a cloud...). The
    // manager takes them over right after the update.
    std::vector<std::unique_ptr<Entity>> takeSpawned() { return std::move(spawned); }

protected:
    Vec3 pos;
    void emit(std::unique_ptr<Entity> entity) { spawned.push_back(std::move(entity)); }

private:
    std::vector<std::unique_ptr<Entity>> spawned;
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/core/EntityManager.hpp"] = r'''#pragma once

#include "Entity.hpp"

#include <cstddef>
#include <memory>
#include <utility>
#include <vector>

namespace end_dim {

class EntityManager {
public:
    template <class T, class... Args>
    T& spawn(Args&&... args) {
        auto entity = std::make_unique<T>(std::forward<Args>(args)...);
        T& reference = *entity;
        entities.push_back(std::move(entity));
        return reference;
    }

    void update(float deltaTime, const EntityContext& context);
    // Calls fn(T&) for every creature of type T (or derived from it).
    template <class T, class Fn>
    void forEach(Fn&& fn) const {
        for (const auto& entity : entities) {
            if (T* typed = dynamic_cast<T*>(entity.get())) fn(*typed);
        }
    }
    // Deletes the creatures that report removable(). Call it after handling
    // their last moments, so no pointer is left dangling.
    void removeFinished();
    std::size_t size() const { return entities.size(); }

private:
    std::vector<std::unique_ptr<Entity>> entities;
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/core/EntityManager.cpp"] = r'''#include "EntityManager.hpp"

#include <algorithm>

namespace end_dim {

void EntityManager::update(float deltaTime, const EntityContext& context) {
    std::vector<std::unique_ptr<Entity>> born;
    for (auto& entity : entities) {
        entity->update(deltaTime, context);
        for (auto& child : entity->takeSpawned()) born.push_back(std::move(child));
    }
    for (auto& child : born) entities.push_back(std::move(child));
}

void EntityManager::removeFinished() {
    entities.erase(std::remove_if(entities.begin(), entities.end(),
                                  [](const std::unique_ptr<Entity>& entity) {
                                      return entity->removable();
                                  }),
                   entities.end());
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/ai/DragonFlight.hpp"] = r'''#pragma once

#include "Entity.hpp"

#include <cstdint>
#include <random>

namespace end_dim {

enum class DragonPhase {
    Circling,   // flying laps around the island
    Charging,   // diving at the player
    Strafing,   // flying at the player and shooting a fireball
    Landing,    // gliding down to the exit podium
    Perched,    // sitting on the podium (easy to hit)
    TakingOff,  // climbing back into the sky
    Dying
};

// Where the dragon is and how it moves.
struct DragonBody {
    Vec3 position;
    float yaw{0.0f};            // direction of travel, radians
    float pitch{0.0f};          // nose up > 0
    float roll{0.0f};           // banking in turns
    float speed{0.0f};          // horizontal blocks per second
    float verticalSpeed{0.0f};
};

// The dragon's brain: decides where to fly and moves the body there.
class DragonFlight {
public:
    explicit DragonFlight(std::uint64_t seed);

    void update(DragonBody& body, float deltaTime, const EntityContext& context);
    void beginDying();
    // Debug / scripted use: land now, whatever the crystals say.
    void requestLanding();

    // True once each time the dragon wants to shoot a fireball.
    bool takeFireRequest() {
        const bool requested = fireRequested;
        fireRequested = false;
        return requested;
    }

    DragonPhase phase() const { return currentPhase; }
    float timeInPhase() const { return phaseTime; }
    float dyingTime() const { return dyingElapsed; }
    bool finished() const { return currentPhase == DragonPhase::Dying && dyingElapsed >= DyingDuration; }

    // The death animation itself (after the dragon reached the podium).
    static constexpr float DyingDuration = 10.0f;
    // True from the moment the dragon starts to rise and break apart.
    bool deathAnimating() const { return currentPhase == DragonPhase::Dying && animating; }

private:
    DragonPhase currentPhase{DragonPhase::Circling};
    float phaseTime{0.0f};
    float totalTime{0.0f};
    float chargeTimer{0.0f};
    float landingCooldown{0.0f};
    float dyingElapsed{0.0f};
    bool passedTarget{false};
    bool animating{false};
    bool fireRequested{false};
    bool fired{false};
    std::mt19937 random;

    float uniform(float low, float high);
    void enter(DragonPhase phase);
    void steer(DragonBody& body, Vec3 target, float deltaTime, float targetSpeed,
               float turnRate, float climbRate) const;
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/ai/DragonFlight.cpp"] = r'''#include "DragonFlight.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

float approachValue(float value, float target, float maxStep) {
    if (value < target) return std::min(value + maxStep, target);
    return std::max(value - maxStep, target);
}

float distance2D(Vec3 a, Vec3 b) {
    return std::sqrt((a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z));
}

float distance3D(Vec3 a, Vec3 b) {
    return std::sqrt((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y)
                     + (a.z - b.z) * (a.z - b.z));
}

constexpr float RingRadiusMean = 50.0f;
constexpr float RingAltitudeMean = 92.0f;

}

DragonFlight::DragonFlight(std::uint64_t seed)
    : random(static_cast<std::uint32_t>(seed ^ (seed >> 32U))) {
    chargeTimer = uniform(14.0f, 24.0f);
}

float DragonFlight::uniform(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(random);
}

void DragonFlight::enter(DragonPhase phase) {
    currentPhase = phase;
    phaseTime = 0.0f;
    passedTarget = false;
    fired = false;
}

void DragonFlight::requestLanding() {
    if (currentPhase == DragonPhase::Dying) return;
    landingCooldown = 0.0f;
    enter(DragonPhase::Landing);
}

void DragonFlight::beginDying() {
    if (currentPhase == DragonPhase::Dying) return;
    enter(DragonPhase::Dying);
    dyingElapsed = 0.0f;
    animating = false;
}

// Turn towards the target at a limited rate, hold a speed, climb or dive.
void DragonFlight::steer(DragonBody& body, Vec3 target, float deltaTime, float targetSpeed,
                         float turnRate, float climbRate) const {
    const float dx = target.x - body.position.x;
    const float dz = target.z - body.position.z;
    float turn = 0.0f;
    if (dx * dx + dz * dz > 0.01f) {
        const float difference = wrapAngle(std::atan2(dz, dx) - body.yaw);
        turn = std::clamp(difference, -turnRate * deltaTime, turnRate * deltaTime);
        body.yaw = wrapAngle(body.yaw + turn);
    }
    const float rollTarget = std::clamp(-turn / std::max(deltaTime, 0.0001f) * 0.35f, -0.6f, 0.6f);
    body.roll += (rollTarget - body.roll) * std::min(1.0f, 3.0f * deltaTime);

    body.speed = approachValue(body.speed, targetSpeed, 8.0f * deltaTime);
    body.position.x += std::cos(body.yaw) * body.speed * deltaTime;
    body.position.z += std::sin(body.yaw) * body.speed * deltaTime;

    const float wantedClimb = std::clamp((target.y - body.position.y) * 0.9f, -climbRate, climbRate);
    body.verticalSpeed += (wantedClimb - body.verticalSpeed) * std::min(1.0f, 2.5f * deltaTime);
    body.position.y += body.verticalSpeed * deltaTime;
    const float wantedPitch = std::atan2(body.verticalSpeed, std::max(body.speed, 1.0f));
    body.pitch += (wantedPitch - body.pitch) * std::min(1.0f, 4.0f * deltaTime);
}

void DragonFlight::update(DragonBody& body, float deltaTime, const EntityContext& context) {
    totalTime += deltaTime;
    phaseTime += deltaTime;
    landingCooldown = std::max(0.0f, landingCooldown - deltaTime);

    switch (currentPhase) {
    case DragonPhase::Circling: {
        const Vec3 centre = context.islandCentre;
        const float angle = std::atan2(body.position.z - centre.z, body.position.x - centre.x);
        const float radius = RingRadiusMean + 10.0f * std::sin(totalTime * 0.15f);
        const float altitude = RingAltitudeMean + 10.0f * std::sin(totalTime * 0.23f);
        const Vec3 target{centre.x + radius * std::cos(angle + 0.6f), altitude,
                          centre.z + radius * std::sin(angle + 0.6f)};
        steer(body, target, deltaTime, 16.0f, 1.1f, 6.0f);
        chargeTimer -= deltaTime;
        if (context.crystalPositions.empty() && landingCooldown <= 0.0f && phaseTime > 8.0f) {
            enter(DragonPhase::Landing);
        } else if (chargeTimer <= 0.0f && distance2D(context.playerPosition, centre) < 140.0f) {
            // Half the attacks are dives, half are fireball runs.
            enter(uniform(0.0f, 1.0f) < 0.5f ? DragonPhase::Charging : DragonPhase::Strafing);
        }
        break;
    }
    case DragonPhase::Charging: {
        const Vec3 target{context.playerPosition.x, context.playerPosition.y + 0.5f,
                          context.playerPosition.z};
        steer(body, target, deltaTime, 26.0f, 2.6f, 16.0f);
        const float distance = distance3D(body.position, target);
        if (distance < 8.0f) passedTarget = true;
        if ((passedTarget && distance > 20.0f) || phaseTime > 9.0f) {
            chargeTimer = uniform(14.0f, 24.0f);
            enter(DragonPhase::Circling);
        }
        break;
    }
    case DragonPhase::Strafing: {
        // Fly at the player high up and shoot once while facing them.
        const Vec3 target{context.playerPosition.x, 88.0f, context.playerPosition.z};
        steer(body, target, deltaTime, 20.0f, 1.8f, 8.0f);
        const float distance = distance2D(body.position, target);
        const float bearing = wrapAngle(std::atan2(context.playerPosition.z - body.position.z,
                                                   context.playerPosition.x - body.position.x)
                                        - body.yaw);
        if (!fired && phaseTime > 1.0f && distance < 75.0f && distance > 25.0f
            && std::fabs(bearing) < 0.5f) {
            fired = true;
            fireRequested = true;
        }
        if (distance < 12.0f) passedTarget = true;
        if ((fired && passedTarget) || phaseTime > 12.0f) {
            chargeTimer = uniform(14.0f, 24.0f);
            enter(DragonPhase::Circling);
        }
        break;
    }
    case DragonPhase::Landing: {
        const Vec3 perch = context.perchPoint;
        const float horizontal = distance2D(body.position, perch);
        const Vec3 target{perch.x, perch.y + 0.3f * horizontal, perch.z};
        steer(body, target, deltaTime, std::clamp(horizontal * 0.8f, 3.0f, 14.0f), 1.8f, 8.0f);
        if (horizontal < 3.0f && std::fabs(body.position.y - perch.y) < 2.0f) {
            enter(DragonPhase::Perched);
        } else if (phaseTime > 45.0f) {
            landingCooldown = 20.0f;
            enter(DragonPhase::TakingOff);
        }
        break;
    }
    case DragonPhase::Perched: {
        const Vec3 perch = context.perchPoint;
        body.speed = approachValue(body.speed, 0.0f, 6.0f * deltaTime);
        body.verticalSpeed = 0.0f;
        body.position.y = approachValue(body.position.y, perch.y, 2.0f * deltaTime);
        const float difference = wrapAngle(
            std::atan2(context.playerPosition.z - body.position.z,
                       context.playerPosition.x - body.position.x) - body.yaw);
        body.yaw = wrapAngle(body.yaw + std::clamp(difference, -0.8f * deltaTime, 0.8f * deltaTime));
        body.pitch += (0.0f - body.pitch) * std::min(1.0f, 4.0f * deltaTime);
        body.roll += (0.0f - body.roll) * std::min(1.0f, 4.0f * deltaTime);
        if (phaseTime > 14.0f) {
            landingCooldown = 35.0f;
            enter(DragonPhase::TakingOff);
        }
        break;
    }
    case DragonPhase::TakingOff: {
        const Vec3 target{body.position.x + std::cos(body.yaw) * 40.0f, 96.0f,
                          body.position.z + std::sin(body.yaw) * 40.0f};
        steer(body, target, deltaTime, 14.0f, 1.0f, 10.0f);
        if (body.position.y > 85.0f) {
            chargeTimer = uniform(14.0f, 24.0f);
            enter(DragonPhase::Circling);
        }
        break;
    }
    case DragonPhase::Dying: {
        // It stays exactly where it died while it breaks apart: no flying, no
        // rising, no spinning (only the dissolve and the light rays play).
        animating = true;
        dyingElapsed += deltaTime;
        body.speed = 0.0f;
        body.verticalSpeed = 0.0f;
        break;
    }
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/EnderDragon.hpp"] = r'''#pragma once

#include "DragonFlight.hpp"
#include "Entity.hpp"
#include "Pose.hpp"

#include <algorithm>
#include <array>
#include <cstdint>

namespace end_dim {

struct DragonSegment {
    Vec3 position;
    float yaw{0.0f};
    float pitch{0.0f};
};

// Where every moving piece currently is. The model draws from it and the
// hit tests read it, so the two always agree.
struct DragonSkeleton {
    static constexpr int NeckSegments = 5;
    static constexpr int TailSegments = 12;

    Pose model;                                       // body frame (y down, like the model)
    std::array<DragonSegment, NeckSegments> neck;
    DragonSegment head;
    std::array<DragonSegment, TailSegments> tail;
};

class EnderDragon : public Entity {
public:
    static constexpr float MaxHealth = 200.0f;

    EnderDragon(Vec3 start, std::uint64_t seed = 1);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return flight.finished(); }

    // --- combat --------------------------------------------------------
    // False while it is still invulnerable from the last hit, or dying.
    bool damage(float amount, bool headshot);
    // It lost the crystal that was healing it.
    void crystalBlast();
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance,
                 bool& headHit) const;

    float health() const { return currentHealth; }
    // For demos and tests: set the health directly / make the dragon land now.
    void debugSetHealth(float value) { currentHealth = std::clamp(value, 0.0f, MaxHealth); }
    void debugLandNow() { flight.requestLanding(); }
    bool dying() const { return flight.phase() == DragonPhase::Dying; }
    // True once each time it shot a fireball (to play a sound).
    bool takeFireEvent() {
        const bool fired = fireEvent;
        fireEvent = false;
        return fired;
    }
    bool deathAnimating() const { return flight.deathAnimating(); }
    DragonPhase phase() const { return flight.phase(); }
    // Index into EntityContext::crystalPositions of the crystal healing it, or -1.
    int healingCrystal() const { return healingIndex; }

    // --- for drawing ---------------------------------------------------
    const DragonBody& body() const { return flightBody; }
    DragonSkeleton skeleton() const;
    float flapPhase() const { return flap; }
    float jawOpen() const { return jaw; }
    float legsDown() const { return legs; }
    float hurtFlash() const { return hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f; }
    // Animation state (all 0..1 unless noted).
    float animationTime() const { return animClock; }                       // seconds
    float roar() const;       // head thrown back, jaw wide: peaks mid-roar
    float recoil() const;     // the head kicks back after shooting a fireball
    float wingFold() const { return wingFoldAmount; }   // 1 = wings folded down (perched)
    float dyingProgress() const { return flight.dyingTime() / DragonFlight::DyingDuration; }
    Vec3 beamTarget() const;   // where the healing beam ends: the middle of the body

private:
    struct HistorySample {
        float yaw;
        float pitch;
    };

    static constexpr float HurtDuration = 0.5f;
    static constexpr float RoarDuration = 1.2f;
    static constexpr float RecoilDuration = 0.35f;
    static constexpr float HistoryInterval = 0.05f;
    static constexpr int HistorySize = 96;

    DragonFlight flight;
    DragonBody flightBody;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float healTimer{0.0f};
    int healingIndex{-1};
    bool fireEvent{false};
    float animClock{0.0f};
    float roarTimer{0.0f};
    float recoilTimer{0.0f};
    float wingFoldAmount{0.0f};
    DragonPhase previousPhase{DragonPhase::Circling};
    float flap{0.0f};
    float jaw{0.05f};
    float legs{0.0f};
    float headYaw{0.0f};     // relative to the body
    float headPitch{0.0f};
    std::array<HistorySample, HistorySize> history{};
    int historyHead{0};
    float historyTimer{0.0f};

    HistorySample sampleHistory(float secondsAgo) const;
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/EnderDragon.cpp"] = r'''#include "EnderDragon.hpp"

#include "DragonBreath.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

Vec3 add(Vec3 a, Vec3 b) { return Vec3{a.x + b.x, a.y + b.y, a.z + b.z}; }
Vec3 scaled(Vec3 v, float f) { return Vec3{v.x * f, v.y * f, v.z * f}; }

bool raySphere(Vec3 origin, Vec3 direction, Vec3 centre, float radius, float& hit) {
    const float ox = origin.x - centre.x;
    const float oy = origin.y - centre.y;
    const float oz = origin.z - centre.z;
    const float b = ox * direction.x + oy * direction.y + oz * direction.z;
    const float c = ox * ox + oy * oy + oz * oz - radius * radius;
    const float discriminant = b * b - c;
    if (discriminant < 0.0f) return false;
    const float root = std::sqrt(discriminant);
    float t = -b - root;
    if (t < 0.0f) t = -b + root;
    if (t < 0.0f) return false;
    hit = t;
    return true;
}

}

EnderDragon::EnderDragon(Vec3 start, std::uint64_t seed) : flight(seed) {
    flightBody.position = start;
    flightBody.yaw = Pi * 0.5f;   // starts flying along the ring
    flightBody.speed = 16.0f;
    pos = start;
    history.fill({flightBody.yaw, 0.0f});
}

void EnderDragon::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);

    if (currentHealth <= 0.0f) flight.beginDying();
    flight.update(flightBody, dt, context);
    pos = flightBody.position;
    hurtTimer = std::max(0.0f, hurtTimer - dt);

    // Shooting: the fireball leaves the mouth, aimed at the player.
    if (flight.takeFireRequest() && currentHealth > 0.0f) {
        const DragonSkeleton shape = skeleton();
        const Vec3 forward = forwardVector(shape.head.yaw, shape.head.pitch);
        emit(std::make_unique<DragonFireball>(add(shape.head.position, scaled(forward, 1.3f)),
                                              context.playerPosition));
        fireEvent = true;
    }

    const DragonPhase phase = flight.phase();
    const bool resting = phase == DragonPhase::Perched;

    // Animation state: a roar when it starts an attack or comes in to land,
    // a kick of the head after shooting, wings folding as it settles.
    animClock += dt;
    if (phase != previousPhase) {
        if (phase == DragonPhase::Charging || phase == DragonPhase::Strafing
            || phase == DragonPhase::Landing) {
            roarTimer = RoarDuration;
        }
        previousPhase = phase;
    }
    if (fireEvent) recoilTimer = RecoilDuration;
    roarTimer = std::max(0.0f, roarTimer - dt);
    recoilTimer = std::max(0.0f, recoilTimer - dt);
    const float perchDx = context.perchPoint.x - flightBody.position.x;
    const float perchDz = context.perchPoint.z - flightBody.position.z;
    const bool nearPerch = phase == DragonPhase::Landing
        && std::sqrt(perchDx * perchDx + perchDz * perchDz) < 12.0f;
    const float foldTarget = resting ? 1.0f : (nearPerch ? 0.3f : 0.0f);
    wingFoldAmount += std::clamp(foldTarget - wingFoldAmount, -1.5f * dt, 1.5f * dt);

    flap += dt * (resting ? 2.0f : 5.0f + flightBody.speed * 0.12f);
    const float legsTarget = (phase == DragonPhase::Landing || resting) ? 1.0f : 0.0f;
    legs += std::clamp(legsTarget - legs, -1.5f * dt, 1.5f * dt);

    // The head follows the player when it is close or attacking.
    float wantedYaw = 0.0f;
    float wantedPitch = 0.0f;
    const float dx = context.playerPosition.x - flightBody.position.x;
    const float dy = context.playerPosition.y - flightBody.position.y;
    const float dz = context.playerPosition.z - flightBody.position.z;
    const float horizontal = std::sqrt(dx * dx + dz * dz);
    if (phase != DragonPhase::Dying && (phase == DragonPhase::Charging || phase == DragonPhase::Strafing
                                        || resting || horizontal < 60.0f)) {
        wantedYaw = std::clamp(wrapAngle(std::atan2(dz, dx) - flightBody.yaw), -0.9f, 0.9f);
        wantedPitch = std::clamp(std::atan2(dy, std::max(horizontal, 1.0f)) - flightBody.pitch,
                                 -0.5f, 0.5f);
    }
    headYaw += (wantedYaw - headYaw) * std::min(1.0f, 3.0f * dt);
    headPitch += (wantedPitch - headPitch) * std::min(1.0f, 3.0f * dt);
    const float jawTarget = (phase == DragonPhase::Charging || phase == DragonPhase::Strafing || resting)
        ? 0.6f : 0.05f;
    jaw += (jawTarget - jaw) * std::min(1.0f, 4.0f * dt);

    // Remember the heading so the tail can follow the path the body took.
    historyTimer += dt;
    while (historyTimer >= HistoryInterval) {
        historyTimer -= HistoryInterval;
        historyHead = (historyHead + 1) % HistorySize;
        history[static_cast<std::size_t>(historyHead)] = {flightBody.yaw, flightBody.pitch};
    }

    // Healing: the nearest crystal within reach restores 1 health every half second.
    healingIndex = -1;
    if (currentHealth > 0.0f && phase != DragonPhase::Dying) {
        float nearest = 90.0f;
        for (std::size_t i = 0; i < context.crystalPositions.size(); ++i) {
            const Vec3 c = context.crystalPositions[i];
            const float cx = c.x - flightBody.position.x;
            const float cy = c.y - flightBody.position.y;
            const float cz = c.z - flightBody.position.z;
            const float distance = std::sqrt(cx * cx + cy * cy + cz * cz);
            if (distance < nearest) {
                nearest = distance;
                healingIndex = static_cast<int>(i);
            }
        }
        if (healingIndex >= 0 && currentHealth < MaxHealth) {
            healTimer += dt;
            while (healTimer >= 0.5f) {
                healTimer -= 0.5f;
                currentHealth = std::min(MaxHealth, currentHealth + 1.0f);
            }
        }
    }
}

bool EnderDragon::damage(float amount, bool headshot) {
    if (currentHealth <= 0.0f || hurtTimer > 0.0f || !(amount > 0.0f)) return false;
    if (flight.phase() == DragonPhase::Perched) amount *= 2.0f;
    if (headshot) amount *= 1.5f;
    currentHealth = std::max(0.0f, currentHealth - amount);
    hurtTimer = HurtDuration;
    return true;
}

void EnderDragon::crystalBlast() {
    if (currentHealth <= 0.0f) return;
    currentHealth = std::max(0.0f, currentHealth - 10.0f);
    hurtTimer = HurtDuration;
    healingIndex = -1;
}

float EnderDragon::roar() const {
    if (roarTimer <= 0.0f) return 0.0f;
    return std::sin(Pi * (1.0f - roarTimer / RoarDuration));
}

float EnderDragon::recoil() const {
    if (recoilTimer <= 0.0f) return 0.0f;
    return std::sin(Pi * 0.5f * (recoilTimer / RecoilDuration));
}

EnderDragon::HistorySample EnderDragon::sampleHistory(float secondsAgo) const {
    const float position = std::max(0.0f, secondsAgo) / HistoryInterval;
    const int older = static_cast<int>(std::floor(position));
    const float fraction = position - static_cast<float>(older);
    const auto at = [this](int stepsBack) {
        const int clamped = std::min(stepsBack, HistorySize - 1);
        return history[static_cast<std::size_t>(((historyHead - clamped) % HistorySize + HistorySize)
                                                 % HistorySize)];
    };
    const HistorySample a = at(older);
    const HistorySample b = at(older + 1);
    return {a.yaw + wrapAngle(b.yaw - a.yaw) * fraction, a.pitch + (b.pitch - a.pitch) * fraction};
}

DragonSkeleton EnderDragon::skeleton() const {
    DragonSkeleton skeleton;
    skeleton.model = entityPose(flightBody.position, flightBody.yaw, flightBody.pitch,
                                flightBody.roll) * Pose::rotationZ(Pi);

    // Neck: five links curving up from the front of the body towards the head.
    Vec3 cursor = skeleton.model.apply(Vec3{0.0f, 1.0f, -0.5f});
    for (int i = 0; i < DragonSkeleton::NeckSegments; ++i) {
        const float share = static_cast<float>(i + 1) / (DragonSkeleton::NeckSegments + 1);
        DragonSegment& segment = skeleton.neck[static_cast<std::size_t>(i)];
        const float sway = 0.05f * std::sin(animClock * 1.7f + static_cast<float>(i) * 0.9f);
        const float bob = 0.05f * std::sin(animClock * 2.2f + static_cast<float>(i) * 0.7f);
        segment.yaw = flightBody.yaw + headYaw * share + sway;
        segment.pitch = flightBody.pitch + 0.45f - 0.14f * static_cast<float>(i) + headPitch * share
            + bob + roar() * 0.1f * share;
        cursor = add(cursor, scaled(forwardVector(segment.yaw, segment.pitch), 0.5f));
        segment.position = cursor;
    }
    skeleton.head.yaw = flightBody.yaw + headYaw;
    skeleton.head.pitch = flightBody.pitch + headPitch + roar() * 0.5f + recoil() * 0.3f
        + hurtFlash() * 0.3f;
    skeleton.head.position = add(cursor, scaled(forwardVector(skeleton.head.yaw, skeleton.head.pitch), 0.7f));

    // Tail: twelve links, each one following the heading the body had a moment ago.
    cursor = skeleton.model.apply(Vec3{0.0f, 1.0f, 3.5f});
    for (int i = 0; i < DragonSkeleton::TailSegments; ++i) {
        const HistorySample past = sampleHistory(static_cast<float>(i + 1) * 0.09f);
        DragonSegment& segment = skeleton.tail[static_cast<std::size_t>(i)];
        // The tail whips from side to side, harder the faster it flies.
        const float lash = 0.12f * (0.4f + 0.6f * std::min(1.0f, flightBody.speed / 16.0f));
        segment.yaw = past.yaw + lash * std::sin(animClock * 2.6f - static_cast<float>(i) * 0.45f);
        segment.pitch = past.pitch;
        cursor = add(cursor, scaled(forwardVector(segment.yaw, segment.pitch), -0.625f));
        segment.position = cursor;
    }
    return skeleton;
}

Vec3 EnderDragon::beamTarget() const {
    return skeleton().model.apply(Vec3{0.0f, 1.0f, 1.5f});
}

bool EnderDragon::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance,
                          bool& headHit) const {
    const DragonSkeleton s = skeleton();
    struct Ball {
        Vec3 centre;
        float radius;
        bool head;
    };
    const Vec3 headForward = forwardVector(s.head.yaw, s.head.pitch);
    const Ball balls[] = {
        {s.model.apply(Vec3{0.0f, 1.0f, 1.5f}), 2.4f, false},
        {s.model.apply(Vec3{3.5f, 1.0f, 0.6f}), 2.2f, false},
        {s.model.apply(Vec3{-3.5f, 1.0f, 0.6f}), 2.2f, false},
        {add(s.head.position, scaled(headForward, 0.5f)), 1.7f, true},
        {s.neck[2].position, 1.0f, false},
        {s.tail[0].position, 1.1f, false},
        {s.tail[2].position, 1.0f, false},
    };
    bool found = false;
    float best = maxDistance;
    for (const Ball& ball : balls) {
        float t = 0.0f;
        if (raySphere(origin, direction, ball.centre, ball.radius, t) && t <= best) {
            best = t;
            headHit = ball.head;
            found = true;
        }
    }
    if (found) hitDistance = best;
    return found;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/EnderDragonModel.hpp"] = r'''#pragma once

#include "EnderDragon.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 256x256 dragon.png layout the model's texture coordinates follow.
constexpr SkinSheet EnderDragonSheet{256, 256};

// Appends every box of the dragon (head, neck, body, wings, legs, tail) in
// world space, posed from the dragon's current state. With `textured` false
// the parts get a dark purple colour instead of a skin.
void buildEnderDragonVertices(const EnderDragon& dragon, bool textured,
                              std::vector<SkinVertex>& out);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/EnderDragonModel.cpp"] = r'''#include "EnderDragonModel.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

struct Tint {
    float r;
    float g;
    float b;
};

float blend(float from, float to, float amount) { return from + (to - from) * amount; }

// ---- texture layout (one place to fix if a part looks wrong) -------------
constexpr SkinBox NeckBox{-5, -5, -5, 10, 10, 10, 192, 104, false};
constexpr SkinBox NeckScale{-1, -9, -3, 2, 4, 6, 48, 0, false};

constexpr SkinBox UpperLip{-6, -1, -24, 12, 5, 16, 176, 44, false};
constexpr SkinBox UpperHead{-8, -8, -10, 16, 16, 16, 112, 30, false};
constexpr SkinBox ScaleLeft{3, -12, -4, 2, 4, 6, 0, 0, true};
constexpr SkinBox ScaleRight{-5, -12, -4, 2, 4, 6, 0, 0, true};
constexpr SkinBox NostrilLeft{3, -3, -22, 2, 2, 4, 112, 0, false};
constexpr SkinBox NostrilRight{-5, -3, -22, 2, 2, 4, 112, 0, false};
constexpr SkinBox Jaw{-6, 0, -16, 12, 4, 16, 176, 65, false};

constexpr SkinBox Body{-12, 0, -16, 24, 24, 64, 0, 0, false};
constexpr SkinBox Fin0{-1, -6, -10, 2, 6, 12, 220, 53, false};
constexpr SkinBox Fin1{-1, -6, 10, 2, 6, 12, 220, 53, false};
constexpr SkinBox Fin2{-1, -6, 30, 2, 6, 12, 220, 53, false};

constexpr SkinBox FrontLeg{-4, -8, -4, 8, 24, 8, 112, 104, false};
constexpr SkinBox FrontLegTip{-3, -1, -3, 6, 24, 6, 226, 138, false};
constexpr SkinBox FrontFoot{-4, 0, -12, 8, 4, 16, 144, 104, false};
constexpr SkinBox RearLeg{-8, -4, -8, 16, 32, 16, 0, 0, false};
constexpr SkinBox RearLegTip{-6, -4, 0, 12, 32, 12, 196, 0, false};
constexpr SkinBox RearFoot{-9, 0, -20, 18, 6, 24, 112, 0, false};

SkinBox mirrored(SkinBox box, bool mirror) {
    box.mirror = mirror;
    return box;
}

class Builder {
public:
    Builder(std::vector<SkinVertex>& output, Tint colour) : out(output), tint(colour) {}

    void box(const Pose& pose, const SkinBox& skinBox) {
        appendSkinBox(out, skinBox, pose, EnderDragonSheet, tint.r, tint.g, tint.b);
    }

private:
    std::vector<SkinVertex>& out;
    Tint tint;
};

Pose segmentPose(const DragonSegment& segment) {
    return entityPose(segment.position, segment.yaw, segment.pitch, 0.0f) * Pose::rotationZ(Pi);
}

}

void buildEnderDragonVertices(const EnderDragon& dragon, bool textured,
                              std::vector<SkinVertex>& out) {
    const DragonSkeleton skeleton = dragon.skeleton();

    // Colour: plain white shows the skin as is; hits flash red, death glows white.
    Tint tint = textured ? Tint{1.0f, 1.0f, 1.0f} : Tint{0.32f, 0.12f, 0.42f};
    const float flash = dragon.hurtFlash();
    tint.g = blend(tint.g, tint.g * 0.35f, flash);
    tint.b = blend(tint.b, tint.b * 0.35f, flash);
    if (dragon.deathAnimating()) {
        const float glow = std::min(1.0f, dragon.dyingProgress() * 1.4f) * 0.5f;
        tint = {blend(tint.r, 2.0f, glow), blend(tint.g, 2.0f, glow), blend(tint.b, 2.0f, glow)};
    }
    Builder builder(out, tint);

    // ---- neck and tail: the same ten-block link, twelve and five of them
    for (const DragonSegment& segment : skeleton.neck) {
        const Pose pose = segmentPose(segment);
        builder.box(pose, NeckBox);
        builder.box(pose, NeckScale);
    }
    for (const DragonSegment& segment : skeleton.tail) {
        const Pose pose = segmentPose(segment);
        builder.box(pose, NeckBox);
        builder.box(pose, NeckScale);
    }

    // ---- head and jaw
    const Pose head = segmentPose(skeleton.head);
    builder.box(head, UpperLip);
    builder.box(head, UpperHead);
    builder.box(head, ScaleLeft);
    builder.box(head, ScaleRight);
    builder.box(head, NostrilLeft);
    builder.box(head, NostrilRight);
    builder.box(head * Pose::part(Vec3{0.0f, 4.0f, -8.0f}, dragon.jawOpen() + dragon.roar() * 0.55f, 0.0f, 0.0f), Jaw);

    // ---- body with its three fins
    const Pose body = skeleton.model * Pose::part(Vec3{0.0f, 4.0f, 8.0f}, 0.0f, 0.0f, 0.0f);
    builder.box(body, Body);
    builder.box(body, Fin0);
    builder.box(body, Fin1);
    builder.box(body, Fin2);

    // ---- wings: flap with the phase, the tip lags a little behind
    const float flap = dragon.flapPhase();
    // Perched, the wings fold down and back instead of flapping.
    const float fold = dragon.wingFold();
    const float wingX = blend(0.125f - std::cos(flap) * 0.2f, 0.3f, fold);
    const float wingUp = blend((std::sin(flap) + 0.125f) * 0.8f, -0.8f, fold);
    const float tipUp = blend((std::sin(flap + 2.0f) + 0.5f) * 0.75f, 1.0f, fold);
    const float sweep = blend(0.25f, 0.8f, fold);
    const float legs = dragon.legsDown();

    for (const float side : {1.0f, -1.0f}) {
        const bool left = side > 0.0f;   // +x in model space
        const float reach = left ? 0.0f : -56.0f;

        const Pose wing = body * Pose::part(Vec3{12.0f * side, 5.0f, 2.0f}, wingX,
                                            -sweep * side, -side * wingUp);
        builder.box(wing, mirrored(SkinBox{reach, -4, -4, 56, 8, 8, 112, 88, false}, left));
        builder.box(wing, mirrored(SkinBox{reach, 0, 2, 56, 0, 56, -56, 88, false}, left));
        const Pose tip = wing * Pose::part(Vec3{56.0f * side, 0.0f, 0.0f}, 0.0f, 0.0f, side * tipUp);
        builder.box(tip, mirrored(SkinBox{reach, -2, -2, 56, 4, 4, 112, 136, false}, left));
        builder.box(tip, mirrored(SkinBox{reach, 0, 0, 56, 0, 56, -56, 144, false}, left));

        // Legs trail behind in flight and straighten when it lands.
        const Pose frontLeg = body * Pose::part(Vec3{12.0f * side, 20.0f, 2.0f},
                                                blend(0.9f, 0.2f, legs), 0.0f, 0.0f);
        builder.box(frontLeg, mirrored(FrontLeg, left));
        const Pose frontTip = frontLeg * Pose::part(Vec3{0.0f, 20.0f, -1.0f},
                                                    blend(-1.6f, -0.3f, legs), 0.0f, 0.0f);
        builder.box(frontTip, mirrored(FrontLegTip, left));
        const Pose frontFoot = frontTip * Pose::part(Vec3{0.0f, 23.0f, 0.0f},
                                                     blend(0.8f, 0.1f, legs), 0.0f, 0.0f);
        builder.box(frontFoot, mirrored(FrontFoot, left));

        const Pose rearLeg = body * Pose::part(Vec3{16.0f * side, 16.0f, 42.0f},
                                               blend(1.0f, 0.3f, legs), 0.0f, 0.0f);
        builder.box(rearLeg, mirrored(RearLeg, left));
        const Pose rearTip = rearLeg * Pose::part(Vec3{0.0f, 32.0f, -4.0f},
                                                  blend(-1.2f, -0.5f, legs), 0.0f, 0.0f);
        builder.box(rearTip, mirrored(RearLegTip, left));
        const Pose rearFoot = rearTip * Pose::part(Vec3{0.0f, 31.0f, 4.0f},
                                                   blend(0.8f, 0.2f, legs), 0.0f, 0.0f);
        builder.box(rearFoot, mirrored(RearFoot, left));
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["tests/EndDragonTests.cpp"] = r'''#include "EnderDragon.hpp"
#include "DragonBreath.hpp"
#include "DragonDeathRays.hpp"
#include "EnderDragonModel.hpp"
#include "EntityManager.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <set>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

bool finite(end_dim::Vec3 v) {
    return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
}

end_dim::EntityContext context(bool crystals) {
    end_dim::EntityContext c;
    c.playerPosition = {14.0f, 66.0f, 0.0f};
    c.perchPoint = {0.0f, 68.6f, 0.0f};
    c.islandCentre = {0.0f, 0.0f, 0.0f};
    if (crystals) {
        for (int i = 0; i < 10; ++i) {
            const float a = static_cast<float>(i) * 0.6283f;
            c.crystalPositions.push_back({42.0f * std::cos(a), 90.0f, 42.0f * std::sin(a)});
        }
    }
    return c;
}

}

int main() {
    using end_dim::DragonPhase;

    // 1. With crystals alive the dragon keeps circling and sometimes charges.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 5);
        const auto ctx = context(true);
        std::set<DragonPhase> seen;
        bool sane = true;
        float lowest = 1000.0f;
        for (int i = 0; i < 4500; ++i) {   // 90 seconds
            dragon.update(0.02f, ctx);
            seen.insert(dragon.phase());
            sane = sane && finite(dragon.position());
            lowest = std::min(lowest, dragon.position().y);
        }
        check(sane, "dragon position stays finite");
        check(seen.count(DragonPhase::Circling) == 1, "dragon circles");
        check(seen.count(DragonPhase::Charging) + seen.count(DragonPhase::Strafing) >= 1,
              "dragon attacks the player");
        check(seen.count(DragonPhase::Landing) == 0, "dragon does not land while crystals live");
        check(lowest > 40.0f, "dragon never dives into the island");
    }

    // 2. With no crystals it lands on the podium, sits, and takes off again.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 9);
        const auto ctx = context(false);
        std::set<DragonPhase> seen;
        float perchedClosest = 1000.0f;
        for (int i = 0; i < 9000; ++i) {   // 180 seconds
            dragon.update(0.02f, ctx);
            seen.insert(dragon.phase());
            if (dragon.phase() == DragonPhase::Perched) {
                const auto p = dragon.position();
                perchedClosest = std::min(perchedClosest, std::sqrt(p.x * p.x + p.z * p.z));
            }
        }
        check(seen.count(DragonPhase::Landing) == 1, "dragon lands without crystals");
        check(seen.count(DragonPhase::Perched) == 1, "dragon perches on the podium");
        check(perchedClosest < 4.0f, "perched dragon is over the podium");
        check(seen.count(DragonPhase::TakingOff) == 1, "dragon takes off again");
    }

    // 3. Damage: invulnerability frames, perched and head bonuses.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 1);
        check(dragon.damage(3.0f, false), "first hit lands");
        check(dragon.health() == 197.0f, "hit takes health");
        check(!dragon.damage(3.0f, false), "invulnerable right after a hit");
        for (int i = 0; i < 13; ++i) dragon.update(0.05f, context(false));
        const float before = dragon.health();
        check(dragon.damage(10.0f, true), "can be hit again after the pause");
        check(dragon.health() == before - 15.0f, "a headshot does 1.5x damage");
    }

    // 4. Healing from a crystal, and the penalty when that crystal blows up.
    {
        end_dim::EnderDragon dragon({30.0f, 95.0f, 0.0f}, 2);
        dragon.damage(30.0f, false);
        const float hurt = dragon.health();
        for (int i = 0; i < 150; ++i) dragon.update(0.02f, context(true));   // 3 seconds
        check(dragon.health() >= hurt + 5.0f, "a crystal heals the dragon");
        check(dragon.healingCrystal() >= 0, "it knows which crystal heals it");
        const float before = dragon.health();
        dragon.crystalBlast();
        check(dragon.health() == before - 10.0f, "losing the healing crystal costs 10 health");
    }

    // 5. Death: dying phase, then removable after the animation.
    {
        end_dim::EntityManager manager;
        auto& dragon = manager.spawn<end_dim::EnderDragon>(end_dim::Vec3{50.0f, 95.0f, 0.0f}, 3);
        const auto ctx = context(false);
        for (int i = 0; i < 60 && !dragon.dying(); ++i) {
            dragon.damage(500.0f, false);
            manager.update(0.6f, ctx);
        }
        check(dragon.health() == 0.0f, "health reaches zero");
        manager.update(0.05f, ctx);
        check(dragon.dying(), "dragon is dying at zero health");
        check(!dragon.removable(), "death animation takes time");
        for (int i = 0; i < 2000 && !dragon.deathAnimating(); ++i) manager.update(0.02f, ctx);
        check(dragon.deathAnimating(), "it reaches the podium and the animation starts");
        check(!dragon.removable(), "the animation takes time");
        const end_dim::Vec3 diedAt = dragon.position();
        for (int i = 0; i < 400; ++i) manager.update(0.02f, ctx);   // 8 of the 10 seconds
        const end_dim::Vec3 now = dragon.position();
        check(now.x == diedAt.x && now.y == diedAt.y && now.z == diedAt.z,
              "the dying dragon does not move");
        check(!dragon.removable(), "still dying after 8 seconds of animation");
        for (int i = 0; i < 200; ++i) manager.update(0.02f, ctx);
        check(dragon.removable(), "dragon is removable after dying");
        manager.removeFinished();
        check(manager.size() == 0, "manager deletes the finished dragon");
    }

    // 6. Model and hit test.
    {
        end_dim::EnderDragon dragon({0.0f, 90.0f, 0.0f}, 4);
        dragon.update(0.02f, context(true));
        std::vector<end_dim::SkinVertex> vertices;
        end_dim::buildEnderDragonVertices(dragon, true, vertices);
        check(!vertices.empty() && vertices.size() % 3 == 0, "model produces triangles");
        bool inRange = true;
        for (const auto& v : vertices) {
            inRange = inRange && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= -0.25f && v.u <= 1.01f && v.v >= -0.01f && v.v <= 1.01f;
        }
        check(inRange, "model vertices and texture coordinates are valid");

        const end_dim::Vec3 target = dragon.beamTarget();
        const end_dim::Vec3 origin{target.x, target.y + 12.0f, target.z};
        float distance = 0.0f;
        bool head = false;
        check(dragon.raycast(origin, {0.0f, -1.0f, 0.0f}, 30.0f, distance, head),
              "a ray down onto the body hits");
        check(distance > 8.0f && distance < 13.0f, "the hit distance is about right");
        check(!dragon.raycast({0.0f, 200.0f, 0.0f}, {0.0f, 1.0f, 0.0f}, 30.0f, distance, head),
              "a ray away from the dragon misses");
    }

    // 7. Scripted landing (used by the END_DEMO mode): lands even with crystals.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 6);
        const auto ctx = context(true);
        for (int i = 0; i < 100; ++i) dragon.update(0.02f, ctx);
        dragon.debugSetHealth(100.0f);
        dragon.debugLandNow();
        bool perched = false;
        for (int i = 0; i < 3000 && !perched; ++i) {   // up to 60 seconds
            dragon.update(0.02f, ctx);
            perched = dragon.phase() == DragonPhase::Perched;
        }
        check(perched, "a requested landing ends with the dragon perched");
        dragon.debugSetHealth(0.0f);
        dragon.update(0.02f, ctx);
        check(dragon.dying(), "setting the health to zero starts the death");
    }

    // 8. Death rays: none at the start, 60 at the end, fading out in the last fifth.
    {
        check(end_dim::dragonDeathRayCount(0.0f) == 0, "no rays at the start");
        check(end_dim::dragonDeathRayCount(1.0f) == 60, "sixty rays at the end");
        check(end_dim::dragonDeathRayCount(0.5f) == 23, "rays grow with the animation");
        std::vector<end_dim::RayVertex> rays;
        end_dim::buildDragonDeathRays({0.0f, 80.0f, 0.0f}, 0.5f, rays);
        check(rays.size() == 23u * 9u, "nine vertices per ray");
        bool valid = true;
        for (const auto& v : rays) {
            valid = valid && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.alpha >= 0.0f && v.alpha <= 1.0f;
        }
        check(valid, "ray vertices are finite and alpha is in range");
        check(rays[0].alpha == 1.0f && rays[1].alpha == 0.0f,
              "opaque at the centre, transparent at the tip");
        rays.clear();
        end_dim::buildDragonDeathRays({0.0f, 80.0f, 0.0f}, 1.0f, rays);
        check(!rays.empty() && rays[0].alpha < 0.001f, "rays have faded out at the very end");
    }

    // 9. Fireball: flies to the ground, bursts into a cloud, the cloud lives and fades.
    {
        end_dim::EntityContext ctx = context(true);
        ctx.isSolid = [](int, int y, int) { return y < 64; };
        ctx.playerPosition = {500.0f, 100.0f, 500.0f};
        end_dim::DragonFireball ball({50.0f, 95.0f, 0.0f}, {14.0f, 64.0f, 0.0f});
        for (int i = 0; i < 250 && ball.flying(); ++i) ball.update(0.02f, ctx);
        check(!ball.flying(), "the fireball lands");
        end_dim::Vec3 where;
        check(ball.takeImpact(where), "the impact is reported");
        check(!ball.takeImpact(where), "the impact is reported only once");
        check(where.y >= 64.0f && where.y < 66.0f, "it stops just above the ground");
        auto born = ball.takeSpawned();
        check(born.size() == 1 && dynamic_cast<end_dim::DragonBreathCloud*>(born[0].get()) != nullptr,
              "a breath cloud appears where it landed");
        for (int i = 0; i < 200; ++i) ball.update(0.02f, ctx);
        check(ball.removable(), "the fireball is gone once its trail faded");

        auto* cloud = dynamic_cast<end_dim::DragonBreathCloud*>(born[0].get());
        if (cloud != nullptr) {
            check(!cloud->cloud().empty() && end_dim::breathFrame(cloud->cloud().front()) == 7,
                  "fresh puffs start at the biggest frame (7)");
            for (int i = 0; i < 50; ++i) cloud->update(0.02f, ctx);
            bool framesOk = true;
            for (const auto& puff : cloud->cloud()) {
                const int frame = end_dim::breathFrame(puff);
                framesOk = framesOk && frame >= 0 && frame <= 7;
            }
            check(framesOk && !cloud->cloud().empty(), "puffs stay in the 0..7 frame range");
            check(!cloud->removable(), "the cloud lingers");
            for (int i = 0; i < 1100; ++i) cloud->update(0.02f, ctx);   // 22 more seconds
            check(cloud->removable(), "the cloud disappears after twenty seconds");
        }

        // Flying off into the void: it fizzles out and leaves no cloud.
        end_dim::EntityContext open = context(true);
        open.isSolid = [](int, int, int) { return false; };
        open.playerPosition = {500.0f, 100.0f, 500.0f};
        end_dim::DragonFireball stray({0.0f, 95.0f, 0.0f}, {1.0f, 95.0f, 0.0f});
        for (int i = 0; i < 500; ++i) stray.update(0.02f, open);
        check(!stray.flying() && stray.takeSpawned().empty(), "a fireball lost in the void fizzles");
    }

    // 10. The dragon shoots fireballs at the player during its attack runs.
    {
        end_dim::EntityManager manager;
        auto& dragon = manager.spawn<end_dim::EnderDragon>(end_dim::Vec3{50.0f, 95.0f, 0.0f}, 5);
        end_dim::EntityContext ctx = context(true);
        ctx.isSolid = [](int, int y, int) { return y < 64; };
        int shots = 0;
        bool sawStrafe = false;
        std::size_t mostFireballs = 0;
        for (int i = 0; i < 15000; ++i) {   // five minutes
            manager.update(0.02f, ctx);
            manager.removeFinished();
            if (dragon.takeFireEvent()) {
                ++shots;
                check(dragon.recoil() > 0.0f, "the head kicks back right after it shoots");
            }
            sawStrafe = sawStrafe || dragon.phase() == DragonPhase::Strafing;
            std::size_t balls = 0;
            manager.forEach<end_dim::DragonFireball>([&](end_dim::DragonFireball&) { ++balls; });
            mostFireballs = std::max(mostFireballs, balls);
        }
        check(sawStrafe, "the dragon makes fireball runs");
        check(shots >= 2, "the dragon shot several fireballs");
        check(mostFireballs >= 1, "fireballs exist as creatures in the world");
        check(manager.size() < 200, "old fireballs and clouds are cleaned up");
    }

    // 11. Animations: a roar when it comes in to land, wings folded once perched.
    {
        end_dim::EnderDragon dragon({50.0f, 95.0f, 0.0f}, 12);
        const auto ctx = context(true);
        for (int i = 0; i < 50; ++i) dragon.update(0.02f, ctx);
        check(dragon.roar() == 0.0f && dragon.wingFold() == 0.0f, "calm in normal flight");
        dragon.debugLandNow();
        float peak = 0.0f;
        for (int i = 0; i < 60; ++i) {   // 1.2 seconds
            dragon.update(0.02f, ctx);
            peak = std::max(peak, dragon.roar());
        }
        check(peak > 0.9f, "it roars as it comes in to land");
        bool folded = false;
        for (int i = 0; i < 4000 && !folded; ++i) {
            dragon.update(0.02f, ctx);
            folded = dragon.phase() == DragonPhase::Perched && dragon.wingFold() > 0.99f;
        }
        check(folded, "the wings fold once it is perched");
        std::vector<end_dim::SkinVertex> vertices;
        end_dim::buildEnderDragonVertices(dragon, true, vertices);
        bool valid = !vertices.empty();
        for (const auto& v : vertices) valid = valid && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z);
        check(valid, "the folded pose is a valid model");
        // The neck and tail wave, so the head position moves even when it hovers still.
        end_dim::EnderDragon hover({0.0f, 90.0f, 0.0f}, 13);
        hover.update(0.02f, ctx);
        const auto a = hover.skeleton().tail[11].position;
        for (int i = 0; i < 25; ++i) hover.update(0.02f, ctx);
        const auto b = hover.skeleton().tail[11].position;
        check(std::fabs(a.x - b.x) + std::fabs(a.z - b.z) > 0.01f, "the tail is alive");
    }

    if (failures == 0) std::cout << "End dragon tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/DragonDeathRays.hpp"] = r'''#pragma once

#include "Pose.hpp"

#include <vector>

namespace end_dim {

// A corner of a death ray: position, colour and how opaque it is (additive).
struct RayVertex {
    float x;
    float y;
    float z;
    float r;
    float g;
    float b;
    float alpha;
};

// The beams of light that burst out of the dying dragon, as in the original
// game: progress 0..1 over the death animation. More and longer rays appear
// as it goes on, and in the last fifth they fade out while growing.
// Each ray is a thin three-sided spike, white and opaque at the centre and
// purple and transparent at the tip. The result is the same every frame for
// the same progress, so the rays stay put and slowly spin as it advances.
void buildDragonDeathRays(Vec3 centre, float progress, std::vector<RayVertex>& out);

// How many rays are visible at this point of the animation.
int dragonDeathRayCount(float progress);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/DragonDeathRays.cpp"] = r'''#include "DragonDeathRays.hpp"

#include <algorithm>
#include <cmath>
#include <random>

namespace end_dim {

int dragonDeathRayCount(float progress) {
    const float p = std::clamp(progress, 0.0f, 1.0f);
    // Rays number (p + p^2) / 2 * 60, rounded up: 0 at the start, 60 at the end.
    return static_cast<int>(std::ceil((p + p * p) / 2.0f * 60.0f));
}

void buildDragonDeathRays(Vec3 centre, float progress, std::vector<RayVertex>& out) {
    const float p = std::clamp(progress, 0.0f, 1.0f);
    const int count = dragonDeathRayCount(p);
    if (count <= 0) return;
    const float fade = std::min(p > 0.8f ? (p - 0.8f) / 0.2f : 0.0f, 1.0f);
    constexpr float HalfSqrt3 = 0.8660254f;
    constexpr float TwoPi = 2.0f * Pi;

    std::mt19937 random(432U);
    const auto next = [&random]() {
        return static_cast<float>(random() & 0x00ffffffU) / 16777216.0f;
    };

    // The rotations pile up from ray to ray, which scatters the rays all over.
    Pose pose = Pose::translation(centre);
    for (int i = 0; i < count; ++i) {
        pose = pose * Pose::rotationX(next() * TwoPi);
        pose = pose * Pose::rotationY(next() * TwoPi);
        pose = pose * Pose::rotationZ(next() * TwoPi);
        pose = pose * Pose::rotationX(next() * TwoPi);
        pose = pose * Pose::rotationY(next() * TwoPi);
        pose = pose * Pose::rotationZ(next() * TwoPi + p * (Pi * 0.5f));
        const float length = next() * 20.0f + 5.0f + fade * 10.0f;
        const float width = next() * 2.0f + 1.0f + fade * 2.0f;
        const float alpha = 1.0f - fade;

        const Vec3 middle = pose.apply(Vec3{0.0f, 0.0f, 0.0f});
        const Vec3 tips[3] = {
            pose.apply(Vec3{-HalfSqrt3 * width, length, -0.5f * width}),
            pose.apply(Vec3{HalfSqrt3 * width, length, -0.5f * width}),
            pose.apply(Vec3{0.0f, length, width})};
        for (int side = 0; side < 3; ++side) {
            const Vec3& a = tips[side];
            const Vec3& b = tips[(side + 1) % 3];
            out.push_back({middle.x, middle.y, middle.z, 1.0f, 1.0f, 1.0f, alpha});
            out.push_back({a.x, a.y, a.z, 1.0f, 0.0f, 1.0f, 0.0f});
            out.push_back({b.x, b.y, b.z, 1.0f, 0.0f, 1.0f, 0.0f});
        }
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/DragonBreath.hpp"] = r'''#pragma once

#include "Entity.hpp"
#include "Puff.hpp"

#include <cstdint>
#include <random>
#include <vector>

namespace end_dim {

// The dragon's fireball: flies straight to where the player was when it was
// shot, trailing puffs, and bursts into a breath cloud on the first block.
class DragonFireball : public Entity {
public:
    static constexpr float Speed = 18.0f;        // blocks per second
    static constexpr float MaxFlightTime = 8.0f;

    DragonFireball(Vec3 start, Vec3 target);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return exploded && puffs.empty(); }

    bool flying() const { return !exploded; }
    // True once, right after the fireball hit something; `where` is the spot.
    bool takeImpact(Vec3& where);
    const std::vector<Puff>& trail() const { return puffs; }

private:
    Vec3 direction{};
    bool exploded{false};
    bool impactPending{false};
    Vec3 impactAt{};
    float age{0.0f};
    float trailTimer{0.0f};
    std::vector<Puff> puffs;
};

// The lingering cloud a fireball leaves where it lands: it bursts out, then
// keeps puffing for twenty seconds. (It does no damage yet: the player has no
// health in this game so far.)
class DragonBreathCloud : public Entity {
public:
    static constexpr float Lifetime = 20.0f;
    static constexpr float Radius = 3.0f;

    DragonBreathCloud(Vec3 centre, std::uint32_t seed);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return age >= Lifetime && puffs.empty(); }

    const std::vector<Puff>& cloud() const { return puffs; }

private:
    float age{0.0f};
    float spawnTimer{0.0f};
    std::mt19937 random;
    std::vector<Puff> puffs;

    float uniform(float low, float high);
    void addPuff(float spread, float up, float life, float size, float outward);
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/boss/ender_dragon/DragonBreath.cpp"] = r'''#include "DragonBreath.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

void advance(std::vector<Puff>& puffs, float dt) {
    for (Puff& puff : puffs) {
        puff.age += dt;
        puff.position.x += puff.velocity.x * dt;
        puff.position.y += puff.velocity.y * dt;
        puff.position.z += puff.velocity.z * dt;
    }
    puffs.erase(std::remove_if(puffs.begin(), puffs.end(),
                               [](const Puff& puff) { return puff.age >= puff.life; }),
                puffs.end());
}

}

// ---- fireball ---------------------------------------------------------------

DragonFireball::DragonFireball(Vec3 start, Vec3 target) {
    pos = start;
    const float dx = target.x - start.x;
    const float dy = target.y - start.y;
    const float dz = target.z - start.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    direction = length > 0.001f ? Vec3{dx / length, dy / length, dz / length} : Vec3{0.0f, -1.0f, 0.0f};
}

bool DragonFireball::takeImpact(Vec3& where) {
    if (!impactPending) return false;
    impactPending = false;
    where = impactAt;
    return true;
}

void DragonFireball::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    age += dt;
    advance(puffs, dt);
    if (exploded) return;

    // A puff behind the fireball every 0.04 s.
    trailTimer += dt;
    while (trailTimer >= 0.04f) {
        trailTimer -= 0.04f;
        puffs.push_back({pos, Vec3{0.0f, 0.3f, 0.0f}, 0.0f, 0.7f, 0.9f});
    }

    // Move in short steps so it cannot slip through a block.
    const float distance = Speed * dt;
    const int steps = std::max(1, static_cast<int>(std::ceil(distance / 0.4f)));
    const float step = distance / static_cast<float>(steps);
    for (int i = 0; i < steps && !exploded; ++i) {
        const Vec3 next{pos.x + direction.x * step, pos.y + direction.y * step,
                        pos.z + direction.z * step};
        const bool hitsBlock = context.isSolid
            && context.isSolid(static_cast<int>(std::floor(next.x)),
                               static_cast<int>(std::floor(next.y)),
                               static_cast<int>(std::floor(next.z)));
        const float px = next.x - context.playerPosition.x;
        const float py = next.y - context.playerPosition.y;
        const float pz = next.z - context.playerPosition.z;
        const bool hitsPlayer = px * px + py * py + pz * pz < 1.2f * 1.2f;
        if (hitsBlock || hitsPlayer) {
            exploded = true;
            impactPending = true;
            impactAt = pos;   // the last free spot, just above the block
            if (hitsBlock) {
                emit(std::make_unique<DragonBreathCloud>(
                    Vec3{pos.x, pos.y + 0.2f, pos.z}, static_cast<std::uint32_t>(age * 1000.0f) + 7U));
            }
        } else {
            pos = next;
        }
    }
    if (!exploded && age > MaxFlightTime) {
        exploded = true;   // it flew off into the void: it just fizzles out
    }
}

// ---- cloud ------------------------------------------------------------------

DragonBreathCloud::DragonBreathCloud(Vec3 centre, std::uint32_t seed) : random(seed) {
    pos = centre;
    // The burst on impact: a ring of big puffs thrown outwards.
    for (int i = 0; i < 50; ++i) {
        addPuff(Radius * 0.8f, 0.6f, uniform(1.0f, 1.8f), 1.4f, 1.6f);
    }
}

float DragonBreathCloud::uniform(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(random);
}

void DragonBreathCloud::addPuff(float spread, float up, float life, float size, float outward) {
    const float angle = uniform(0.0f, 2.0f * Pi);
    const float radius = std::sqrt(uniform(0.0f, 1.0f)) * spread;
    const float cx = std::cos(angle);
    const float cz = std::sin(angle);
    puffs.push_back({Vec3{pos.x + cx * radius, pos.y + uniform(0.0f, 0.4f), pos.z + cz * radius},
                     Vec3{cx * outward, up, cz * outward}, 0.0f, life, size});
}

void DragonBreathCloud::update(float deltaTime, const EntityContext&) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    age += dt;
    advance(puffs, dt);
    if (age < Lifetime) {
        // Thirty puffs a second keep the cloud alive, rising slowly.
        spawnTimer += dt;
        while (spawnTimer >= 1.0f / 30.0f) {
            spawnTimer -= 1.0f / 30.0f;
            if (puffs.size() < 400) addPuff(Radius, 0.5f, uniform(1.2f, 2.0f), 1.2f, 0.0f);
        }
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/core/Puff.hpp"] = r'''#pragma once

#include "Entity.hpp"

#include <algorithm>

namespace end_dim {

// One puff of purple breath. Its sprite follows its age: generic_7 (biggest)
// first, down to generic_0 (almost gone) as it fades.
struct Puff {
    Vec3 position;
    Vec3 velocity;
    float age;
    float life;
    float size;     // blocks
};

constexpr int BreathFrames = 8;

// Which of the 8 frames to draw: 7, 6, ... 0 as the puff gets older.
inline int breathFrame(const Puff& puff) {
    const float fraction = puff.life > 0.0f ? puff.age / puff.life : 1.0f;
    const int step = std::clamp(static_cast<int>(fraction * BreathFrames), 0, BreathFrames - 1);
    return BreathFrames - 1 - step;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/core/EntityPhysics.hpp"] = r'''#pragma once

#include "EndPlayer.hpp"

#include <functional>

namespace end_dim {

using SolidQuery = std::function<bool(int, int, int)>;

// A creature that walks and falls (feet position, box of width x height).
struct WalkBody {
    Vec3 position;
    float yaw{0.0f};              // facing: forward is (cos yaw, sin yaw)
    float verticalVelocity{0.0f};
    bool onGround{false};
    float width{0.6f};
    float height{2.9f};
};

// True when a box standing at `feet` overlaps no solid block.
bool boxFree(Vec3 feet, float width, float height, const SolidQuery& isSolid);

// Moves the body by (dx, dz) blocks, climbing single steps, then lets gravity
// act for dt seconds. Returns the distance it really walked.
float walkAndFall(WalkBody& body, float dx, float dz, float deltaTime, const SolidQuery& isSolid);

// Scans a column from fromY down to toY for a place to stand (free box above a
// solid block). Returns the feet height, or -1 when there is none.
float findStandingY(int x, int z, int fromY, int toY, float width, float height,
                    const SolidQuery& isSolid);

// Ray against an axis-aligned box; hitDistance is where the ray enters it.
bool rayIntersectsBox(Vec3 origin, Vec3 direction, Vec3 low, Vec3 high, float& hitDistance);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/core/EntityPhysics.cpp"] = r'''#include "EntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace end_dim {
namespace {

constexpr float Epsilon = 0.001f;
constexpr float Gravity = 24.0f;
constexpr float TerminalVelocity = 40.0f;

}

bool boxFree(Vec3 feet, float width, float height, const SolidQuery& isSolid) {
    const float half = width * 0.5f;
    const int minX = static_cast<int>(std::floor(feet.x - half + Epsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + half - Epsilon));
    const int minY = static_cast<int>(std::floor(feet.y + Epsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - Epsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - half + Epsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + half - Epsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                if (isSolid(x, y, z)) return false;
            }
        }
    }
    return true;
}

float walkAndFall(WalkBody& body, float dx, float dz, float deltaTime, const SolidQuery& isSolid) {
    if (!isSolid || !std::isfinite(deltaTime) || deltaTime <= 0.0f) return 0.0f;
    const float dt = std::min(deltaTime, 0.05f);
    float walked = 0.0f;

    // One axis at a time, so the body slides along walls; a one-block step is climbed.
    const auto tryMove = [&](float moveX, float moveZ) {
        if (moveX == 0.0f && moveZ == 0.0f) return;
        Vec3 next = body.position;
        next.x += moveX;
        next.z += moveZ;
        const float length = std::sqrt(moveX * moveX + moveZ * moveZ);
        if (boxFree(next, body.width, body.height, isSolid)) {
            body.position = next;
            walked += length;
        } else if (body.onGround) {
            next.y += 1.0f;
            if (boxFree(next, body.width, body.height, isSolid)) {
                body.position = next;
                walked += length;
            }
        }
    };
    tryMove(dx, 0.0f);
    tryMove(0.0f, dz);

    body.verticalVelocity = std::max(body.verticalVelocity - Gravity * dt, -TerminalVelocity);
    const float travel = body.verticalVelocity * dt;
    const int steps = std::max(1, static_cast<int>(std::ceil(std::fabs(travel) / 0.2f)));
    body.onGround = false;
    for (int i = 0; i < steps; ++i) {
        Vec3 next = body.position;
        next.y += travel / static_cast<float>(steps);
        if (boxFree(next, body.width, body.height, isSolid)) {
            body.position = next;
        } else {
            if (body.verticalVelocity < 0.0f) {
                body.onGround = true;
                // Rest exactly on top of the block, not a little above it.
                body.position.y = std::floor(body.position.y + Epsilon);
            }
            body.verticalVelocity = 0.0f;
            break;
        }
    }
    return walked;
}

float findStandingY(int x, int z, int fromY, int toY, float width, float height,
                    const SolidQuery& isSolid) {
    if (!isSolid) return -1.0f;
    const Vec3 column{static_cast<float>(x) + 0.5f, 0.0f, static_cast<float>(z) + 0.5f};
    for (int y = fromY; y >= toY; --y) {
        Vec3 feet = column;
        feet.y = static_cast<float>(y);
        if (isSolid(x, y - 1, z) && boxFree(feet, width, height, isSolid)) {
            return static_cast<float>(y);
        }
    }
    return -1.0f;
}

bool rayIntersectsBox(Vec3 origin, Vec3 direction, Vec3 low, Vec3 high, float& hitDistance) {
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    const float lo[3] = {low.x, low.y, low.z};
    const float hi[3] = {high.x, high.y, high.z};
    float nearest = 0.0f;
    float farthest = 1.0e9f;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::fabs(d[axis]) < 1.0e-8f) {
            if (o[axis] < lo[axis] || o[axis] > hi[axis]) return false;
            continue;
        }
        float t1 = (lo[axis] - o[axis]) / d[axis];
        float t2 = (hi[axis] - o[axis]) / d[axis];
        if (t1 > t2) std::swap(t1, t2);
        nearest = std::max(nearest, t1);
        farthest = std::min(farthest, t2);
        if (nearest > farthest) return false;
    }
    hitDistance = nearest;
    return true;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/ai/EndermanBrain.hpp"] = r'''#pragma once

#include "Entity.hpp"
#include "EntityPhysics.hpp"

#include <cstdint>
#include <random>

namespace end_dim {

enum class EndermanState {
    Wandering,   // strolling about, minding its own business
    Staring,     // the player looked at it: stares back for a moment
    Angry,       // chases the player and teleports around them
    Dying
};

// The Enderman's brain: strolls around, turns on whoever looks it in the eye,
// then hunts them, teleporting when hurt, stuck or far away.
class EndermanBrain {
public:
    explicit EndermanBrain(std::uint64_t seed);

    // Decides what to do and walks/falls the body for deltaTime seconds.
    void update(WalkBody& body, float deltaTime, const EntityContext& context);
    // It was hit: it gets angry and may teleport away from the blow.
    void hurt() { hurtPending = true; }
    void die() { currentState = EndermanState::Dying; }

    EndermanState state() const { return currentState; }
    bool mouthOpen() const {
        return currentState == EndermanState::Staring || currentState == EndermanState::Angry;
    }

    // One-shot events, for sounds and particles.
    bool takeStare() { return take(stareEvent); }
    bool takeScream() { return take(screamEvent); }
    bool takeIdle() { return take(idleEvent); }
    bool takeTeleport(Vec3& from, Vec3& to);

    // True when the player's eyes look straight at the creature's head with a
    // clear line of sight (the original game's rule: within a hair of dead centre).
    static bool isStaredAt(Vec3 playerEye, Vec3 playerLook, Vec3 head, const SolidQuery& isSolid);

private:
    EndermanState currentState{EndermanState::Wandering};
    float stateTime{0.0f};
    float wanderTimer{0.0f};
    bool walking{false};
    float heading{0.0f};
    float idleTimer{0.0f};
    float teleportTimer{0.0f};
    float screamTimer{0.0f};
    float stuckTime{0.0f};
    float farTime{0.0f};
    bool hurtPending{false};
    bool stareEvent{false};
    bool screamEvent{false};
    bool idleEvent{false};
    bool teleportEvent{false};
    Vec3 teleportFrom{};
    Vec3 teleportTo{};
    std::mt19937 random;

    static bool take(bool& flag) {
        const bool value = flag;
        flag = false;
        return value;
    }
    float uniform(float low, float high);
    void enter(EndermanState state);
    bool teleportNear(WalkBody& body, Vec3 around, float minRadius, float maxRadius,
                      const EntityContext& context);
    bool groundAhead(const WalkBody& body, float dirX, float dirZ, const SolidQuery& isSolid) const;
    void face(WalkBody& body, float targetYaw, float rate, float deltaTime) const;
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/ai/EndermanBrain.cpp"] = r'''#include "EndermanBrain.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

constexpr float WalkSpeed = 1.6f;
constexpr float ChaseSpeed = 6.0f;
constexpr float StareTime = 0.6f;
constexpr float HeadHeight = 2.55f;

}

EndermanBrain::EndermanBrain(std::uint64_t seed)
    : random(static_cast<std::uint32_t>(seed ^ (seed >> 32U))) {
    heading = uniform(0.0f, 2.0f * Pi);
    wanderTimer = uniform(0.5f, 3.0f);
    idleTimer = uniform(4.0f, 12.0f);
}

float EndermanBrain::uniform(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(random);
}

void EndermanBrain::enter(EndermanState state) {
    currentState = state;
    stateTime = 0.0f;
}

bool EndermanBrain::takeTeleport(Vec3& from, Vec3& to) {
    if (!teleportEvent) return false;
    teleportEvent = false;
    from = teleportFrom;
    to = teleportTo;
    return true;
}

bool EndermanBrain::isStaredAt(Vec3 eye, Vec3 look, Vec3 head, const SolidQuery& isSolid) {
    const float dx = head.x - eye.x;
    const float dy = head.y - eye.y;
    const float dz = head.z - eye.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (distance < 0.5f || distance > 64.0f) return false;
    const float lookLength = std::sqrt(look.x * look.x + look.y * look.y + look.z * look.z);
    if (lookLength < 0.0001f) return false;
    const float alignment = (look.x * dx + look.y * dy + look.z * dz) / (lookLength * distance);
    if (alignment <= 1.0f - 0.025f / distance) return false;
    // Line of sight: no solid block between the eyes and the head.
    if (!isSolid) return true;
    const int steps = std::max(1, static_cast<int>(distance / 0.5f));
    for (int i = 1; i < steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        if (isSolid(static_cast<int>(std::floor(eye.x + dx * t)),
                    static_cast<int>(std::floor(eye.y + dy * t)),
                    static_cast<int>(std::floor(eye.z + dz * t)))) {
            return false;
        }
    }
    return true;
}

bool EndermanBrain::groundAhead(const WalkBody& body, float dirX, float dirZ,
                                const SolidQuery& isSolid) const {
    const int x = static_cast<int>(std::floor(body.position.x + dirX * 0.9f));
    const int z = static_cast<int>(std::floor(body.position.z + dirZ * 0.9f));
    const int y = static_cast<int>(std::floor(body.position.y + 0.01f));
    // Something to stand on one or two blocks down, or a one-block step up.
    return isSolid(x, y - 1, z) || isSolid(x, y - 2, z) || isSolid(x, y, z);
}

void EndermanBrain::face(WalkBody& body, float targetYaw, float rate, float deltaTime) const {
    const float difference = wrapAngle(targetYaw - body.yaw);
    body.yaw = wrapAngle(body.yaw + std::clamp(difference, -rate * deltaTime, rate * deltaTime));
}

bool EndermanBrain::teleportNear(WalkBody& body, Vec3 around, float minRadius, float maxRadius,
                                 const EntityContext& context) {
    if (!context.isSolid) return false;
    for (int attempt = 0; attempt < 16; ++attempt) {
        const float angle = uniform(0.0f, 2.0f * Pi);
        const float radius = uniform(minRadius, maxRadius);
        const int x = static_cast<int>(std::floor(around.x + std::cos(angle) * radius));
        const int z = static_cast<int>(std::floor(around.z + std::sin(angle) * radius));
        const int top = std::min(115, static_cast<int>(around.y) + 12);
        const int bottom = std::max(2, static_cast<int>(around.y) - 14);
        const float y = findStandingY(x, z, top, bottom, body.width, body.height, context.isSolid);
        if (y < 0.0f) continue;
        teleportFrom = body.position;
        body.position = Vec3{static_cast<float>(x) + 0.5f, y, static_cast<float>(z) + 0.5f};
        body.verticalVelocity = 0.0f;
        teleportTo = body.position;
        teleportEvent = true;
        return true;
    }
    return false;
}

void EndermanBrain::update(WalkBody& body, float deltaTime, const EntityContext& context) {
    if (currentState == EndermanState::Dying || !std::isfinite(deltaTime) || deltaTime <= 0.0f) {
        return;
    }
    const float dt = std::min(deltaTime, 0.05f);
    stateTime += dt;
    const SolidQuery& solid = context.isSolid;

    const float toPlayerX = context.playerPosition.x - body.position.x;
    const float toPlayerZ = context.playerPosition.z - body.position.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);
    const float playerYaw = std::atan2(toPlayerZ, toPlayerX);

    // Fell off the island: back onto it.
    if (body.position.y < -10.0f) {
        teleportNear(body, context.islandCentre, 4.0f, 30.0f, context);
        if (body.position.y < -10.0f) return;
    }

    if (hurtPending) {
        hurtPending = false;
        if (currentState != EndermanState::Angry) {
            enter(EndermanState::Angry);
            screamTimer = 0.0f;
            teleportTimer = uniform(3.0f, 6.0f);
        }
        if (uniform(0.0f, 1.0f) < 0.5f) {
            teleportNear(body, body.position, 6.0f, 16.0f, context);
        }
    }

    switch (currentState) {
    case EndermanState::Wandering: {
        idleTimer -= dt;
        if (idleTimer <= 0.0f) {
            idleTimer = uniform(8.0f, 18.0f);
            idleEvent = true;
        }
        wanderTimer -= dt;
        if (wanderTimer <= 0.0f) {
            wanderTimer = uniform(3.0f, 7.0f);
            walking = uniform(0.0f, 1.0f) < 0.65f;
            heading = uniform(0.0f, 2.0f * Pi);
        }
        float dx = 0.0f;
        float dz = 0.0f;
        if (walking) {
            face(body, heading, 3.0f, dt);
            const float stepX = std::cos(body.yaw);
            const float stepZ = std::sin(body.yaw);
            if (solid && !groundAhead(body, stepX, stepZ, solid)) {
                heading = wrapAngle(body.yaw + Pi);   // the island ends there: turn round
            } else {
                dx = stepX * WalkSpeed * dt;
                dz = stepZ * WalkSpeed * dt;
            }
        }
        walkAndFall(body, dx, dz, dt, solid);
        const Vec3 head{body.position.x, body.position.y + HeadHeight, body.position.z};
        if (solid && isStaredAt(context.playerEye, context.playerLook, head, solid)) {
            stareEvent = true;
            enter(EndermanState::Staring);
        }
        break;
    }
    case EndermanState::Staring: {
        face(body, playerYaw, 8.0f, dt);
        walkAndFall(body, 0.0f, 0.0f, dt, solid);
        if (stateTime >= StareTime) {
            enter(EndermanState::Angry);
            screamTimer = 0.0f;
            teleportTimer = uniform(3.0f, 6.0f);
            stuckTime = 0.0f;
            farTime = 0.0f;
        }
        break;
    }
    case EndermanState::Angry: {
        face(body, playerYaw, 6.0f, dt);
        screamTimer -= dt;
        if (screamTimer <= 0.0f) {
            screamTimer = uniform(3.0f, 5.0f);
            screamEvent = true;
        }
        float dx = 0.0f;
        float dz = 0.0f;
        if (playerDistance > 2.0f) {
            dx = std::cos(body.yaw) * ChaseSpeed * dt;
            dz = std::sin(body.yaw) * ChaseSpeed * dt;
            if (solid && !groundAhead(body, std::cos(body.yaw), std::sin(body.yaw), solid)) {
                dx = 0.0f;
                dz = 0.0f;
            }
        }
        const float wanted = std::sqrt(dx * dx + dz * dz);
        const float walked = walkAndFall(body, dx, dz, dt, solid);
        // Blocked for a while: jump to the player's side instead.
        if (wanted > 0.0f || playerDistance > 3.0f) {
            stuckTime = walked < wanted * 0.3f ? stuckTime + dt : 0.0f;
        }
        teleportTimer -= dt;
        if (teleportTimer <= 0.0f || stuckTime > 1.2f) {
            teleportTimer = uniform(3.0f, 6.0f);
            if (playerDistance > 4.0f && teleportNear(body, context.playerPosition, 4.0f, 8.0f, context)) {
                stuckTime = 0.0f;
            }
        }
        farTime = playerDistance > 80.0f ? farTime + dt : 0.0f;
        if (farTime > 8.0f) enter(EndermanState::Wandering);
        break;
    }
    case EndermanState::Dying:
        break;
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/hostile/enderman/Enderman.hpp"] = r'''#pragma once

#include "EndermanBrain.hpp"
#include "Entity.hpp"
#include "EntityPhysics.hpp"
#include "Puff.hpp"

#include <cstdint>
#include <vector>

namespace end_dim {

// What happened to an Enderman since the last look (for sounds).
struct EndermanEvents {
    bool stare{false};
    bool scream{false};
    bool idle{false};
    bool hurt{false};
    bool death{false};
    bool teleport{false};
    Vec3 from{};
    Vec3 to{};
};

class Enderman : public Entity {
public:
    static constexpr float MaxHealth = 40.0f;
    static constexpr float Width = 0.6f;
    static constexpr float Height = 2.9f;
    static constexpr float DeathDuration = 1.2f;

    Enderman(Vec3 feet, std::uint64_t seed);

    void update(float deltaTime, const EntityContext& context) override;
    bool removable() const override { return dyingTime >= DeathDuration && portalPuffs.empty(); }

    // False while it is still invulnerable from the last hit, or dying.
    bool damage(float amount);
    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const;

    float health() const { return currentHealth; }
    bool dying() const { return brain.state() == EndermanState::Dying; }
    EndermanState state() const { return brain.state(); }
    EndermanEvents takeEvents();

    // --- for drawing ---------------------------------------------------
    float bodyYaw() const { return body.yaw; }
    float headPitch() const { return lookPitch; }
    float walkPhase() const { return walkAngle; }
    float walkAmount() const { return walkStrength; }
    bool mouthOpen() const { return brain.mouthOpen(); }
    float hurtFlash() const { return hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f; }
    // 0 standing .. 1 lying on its side.
    float fallen() const { return std::min(1.0f, dyingTime / 0.8f); }
    const std::vector<Puff>& portalParticles() const { return portalPuffs; }
    // Animation state.
    float animationTime() const { return animClock; }                // seconds
    float lookAround() const { return glance; }                      // head turn while strolling, radians
    float headTilt() const { return tilt; }                          // head cocked while staring, radians
    float armRaise() const { return attackAmount; }                  // 0..1 arms flung forward to attack
    float shakeX() const { return jitterX; }                         // angry trembling, blocks
    float shakeZ() const { return jitterZ; }
    float appearScale() const { return appear; }                     // < 1 right after a teleport

private:
    static constexpr float HurtDuration = 0.5f;

    WalkBody body;
    EndermanBrain brain;
    float currentHealth{MaxHealth};
    float hurtTimer{0.0f};
    float dyingTime{0.0f};
    float walkAngle{0.0f};
    float walkStrength{0.0f};
    float lookPitch{0.0f};
    bool hurtPending{false};
    float animClock{0.0f};
    float glance{0.0f};
    float tilt{0.0f};
    float attackAmount{0.0f};
    float jitterX{0.0f};
    float jitterZ{0.0f};
    float appear{1.0f};
    std::uint32_t jitterSeed{5};
    EndermanEvents events;
    std::vector<Puff> portalPuffs;
    std::uint32_t puffSeed{1};

    void burstPortalParticles(Vec3 at);
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/hostile/enderman/Enderman.cpp"] = r'''#include "Enderman.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

float hash01(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return static_cast<float>(value & 0x00ffffffU) / 16777216.0f;
}

}

Enderman::Enderman(Vec3 feet, std::uint64_t seed) : brain(seed) {
    body.position = feet;
    body.width = Width;
    body.height = Height;
    body.yaw = static_cast<float>(seed % 628U) / 100.0f - Pi;
    pos = feet;
    puffSeed = static_cast<std::uint32_t>(seed) * 2654435761U + 17U;
}

void Enderman::burstPortalParticles(Vec3 at) {
    for (int i = 0; i < 28; ++i) {
        const std::uint32_t h = puffSeed += 0x9e3779b9U;
        const float angle = hash01(h) * 2.0f * Pi;
        const float reach = 0.2f + hash01(h + 1U) * 0.5f;
        portalPuffs.push_back({Vec3{at.x + std::cos(angle) * reach,
                                    at.y + hash01(h + 2U) * 2.8f,
                                    at.z + std::sin(angle) * reach},
                               Vec3{std::cos(angle) * 0.4f, 0.3f + hash01(h + 3U) * 0.6f,
                                    std::sin(angle) * 0.4f},
                               0.0f, 0.6f + hash01(h + 4U) * 0.5f, 0.6f});
    }
}

bool Enderman::damage(float amount) {
    if (currentHealth <= 0.0f || hurtTimer > 0.0f || !(amount > 0.0f)) return false;
    currentHealth = std::max(0.0f, currentHealth - amount);
    hurtTimer = HurtDuration;
    events.hurt = true;
    if (currentHealth <= 0.0f) {
        brain.die();
        events.death = true;
        burstPortalParticles(body.position);
    } else {
        brain.hurt();
    }
    return true;
}

EndermanEvents Enderman::takeEvents() {
    const EndermanEvents result = events;
    events = EndermanEvents{};
    return result;
}

void Enderman::update(float deltaTime, const EntityContext& context) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    hurtTimer = std::max(0.0f, hurtTimer - dt);

    for (Puff& puff : portalPuffs) {
        puff.age += dt;
        puff.position.x += puff.velocity.x * dt;
        puff.position.y += puff.velocity.y * dt;
        puff.position.z += puff.velocity.z * dt;
    }
    portalPuffs.erase(std::remove_if(portalPuffs.begin(), portalPuffs.end(),
                                     [](const Puff& puff) { return puff.age >= puff.life; }),
                      portalPuffs.end());

    if (dying()) {
        dyingTime += dt;
        walkStrength = 0.0f;
        pos = body.position;
        return;
    }

    animClock += dt;
    const Vec3 before = body.position;
    brain.update(body, dt, context);

    Vec3 from;
    Vec3 to;
    if (brain.takeTeleport(from, to)) {
        events.teleport = true;
        events.from = from;
        events.to = to;
        burstPortalParticles(from);
        burstPortalParticles(to);
        appear = 0.35f;   // it materialises squashed and stretches up
    }
    if (brain.takeStare()) events.stare = true;
    if (brain.takeScream()) events.scream = true;
    if (brain.takeIdle()) events.idle = true;

    // Walking animation follows the distance really walked (not a teleport).
    const float moved = std::sqrt((body.position.x - before.x) * (body.position.x - before.x)
                                  + (body.position.z - before.z) * (body.position.z - before.z));
    const bool teleported = events.teleport && events.to.x == body.position.x
        && events.to.z == body.position.z;
    const float walked = teleported ? 0.0f : moved;
    walkAngle += walked * 2.4f;
    walkStrength += (std::min(1.0f, walked / dt / 3.0f) - walkStrength) * std::min(1.0f, 8.0f * dt);

    // The head tips up or down towards the player once it has noticed them.
    float wantedPitch = 0.0f;
    if (brain.mouthOpen()) {
        const float dx = context.playerPosition.x - body.position.x;
        const float dz = context.playerPosition.z - body.position.z;
        const float dy = context.playerEye.y - (body.position.y + 2.55f);
        wantedPitch = std::clamp(std::atan2(dy, std::max(0.5f, std::sqrt(dx * dx + dz * dz))),
                                 -0.6f, 0.6f);
    }
    lookPitch += (wantedPitch - lookPitch) * std::min(1.0f, 8.0f * dt);

    // Body language: glances about while strolling, cocks its head when it
    // stares, shakes with rage, and flings its arms up when it is on you.
    const EndermanState state = brain.state();
    const float wantedGlance = (state == EndermanState::Wandering && walkStrength < 0.2f)
        ? 0.5f * std::sin(animClock * 0.8f) : 0.0f;
    glance += (wantedGlance - glance) * std::min(1.0f, 4.0f * dt);
    const float wantedTilt = state == EndermanState::Staring ? 0.35f : 0.0f;
    tilt += (wantedTilt - tilt) * std::min(1.0f, 6.0f * dt);
    const float toX = context.playerPosition.x - body.position.x;
    const float toZ = context.playerPosition.z - body.position.z;
    const bool closeToPlayer = std::sqrt(toX * toX + toZ * toZ) < 2.6f;
    const float wantedAttack = (state == EndermanState::Angry && closeToPlayer) ? 1.0f : 0.0f;
    attackAmount += (wantedAttack - attackAmount) * std::min(1.0f, 10.0f * dt);
    if (brain.mouthOpen()) {
        jitterSeed = jitterSeed * 1664525U + 1013904223U;
        jitterX = (hash01(jitterSeed) - 0.5f) * 0.05f;
        jitterZ = (hash01(jitterSeed + 77U) - 0.5f) * 0.05f;
    } else {
        jitterX = 0.0f;
        jitterZ = 0.0f;
    }
    appear += (1.0f - appear) * std::min(1.0f, 9.0f * dt);
    pos = body.position;
}

bool Enderman::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const {
    if (dying()) return false;
    const float half = Width * 0.5f;
    float t = 0.0f;
    if (!rayIntersectsBox(origin, direction,
                          Vec3{body.position.x - half, body.position.y, body.position.z - half},
                          Vec3{body.position.x + half, body.position.y + Height,
                               body.position.z + half}, t)
        || t > maxDistance) {
        return false;
    }
    hitDistance = t;
    return true;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/hostile/enderman/EndermanModel.hpp"] = r'''#pragma once

#include "Enderman.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 64x32 enderman.png layout the model's texture coordinates follow.
constexpr SkinSheet EndermanSheet{64, 32};

// Appends the Enderman's boxes (head, jaw, body, arms, legs) in world space.
// With `textured` false the parts get a near-black colour instead of a skin.
void buildEndermanVertices(const Enderman& enderman, bool textured, std::vector<SkinVertex>& out);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/mobs/hostile/enderman/EndermanModel.cpp"] = r'''#include "EndermanModel.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

// ---- texture layout (the same as the original enderman.png) ---------------
constexpr SkinBox Head{-4, -8, -4, 8, 8, 8, 0, 0, false};
constexpr SkinBox Jaw{-4, -8, -4, 8, 8, 8, 0, 16, false, -0.5f};   // the lower half of the face
constexpr SkinBox Body{-4, 0, -2, 8, 12, 4, 32, 16, false};
constexpr SkinBox Arm{-1, -2, -1, 2, 30, 2, 56, 0, false};
constexpr SkinBox Leg{-1, 0, -1, 2, 30, 2, 56, 0, false};

SkinBox mirrored(SkinBox box) {
    box.mirror = true;
    return box;
}

}

void buildEndermanVertices(const Enderman& enderman, bool textured, std::vector<SkinVertex>& out) {
    float r = textured ? 1.0f : 0.07f;
    float g = textured ? 1.0f : 0.05f;
    float b = textured ? 1.0f : 0.1f;
    const float flash = enderman.hurtFlash();
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    if (enderman.dying()) {
        g *= 0.55f;
        b *= 0.55f;
    }

    // Feet stand on `position`; the model is built with y down and its feet
    // at y = 25 (the original's proportions), so lift it and flip it upright.
    const std::size_t firstVertex = out.size();
    const Vec3 feet = enderman.position();
    const Vec3 shaken{feet.x + enderman.shakeX(), feet.y, feet.z + enderman.shakeZ()};
    const Pose root = entityPose(shaken, enderman.bodyYaw(), 0.0f,
                                 enderman.fallen() * Pi * 0.5f)
        * Pose::translation(Vec3{0.0f, 25.0f / 16.0f, 0.0f}) * Pose::rotationZ(Pi);

    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, EndermanSheet, r, g, b);
    };

    // The head tips with the player; when it screams the top of the head lifts
    // 5 pixels and the jaw stays behind, which opens the mouth.
    const float tip = -enderman.headPitch();
    const float lift = enderman.mouthOpen() ? 5.0f : 0.0f;
    const float turn = enderman.lookAround();
    const float cock = enderman.headTilt();
    put(root * Pose::part(Vec3{0.0f, -13.0f - lift, 0.0f}, tip, turn, cock), Head);
    put(root * Pose::part(Vec3{0.0f, -13.0f, 0.0f}, tip, turn, cock), Jaw);

    put(root * Pose::part(Vec3{0.0f, -14.0f, 0.0f}, 0.0f, 0.0f, 0.0f), Body);

    // Arms and legs swing against each other, never more than 0.4 rad.
    const float swing = std::sin(enderman.walkPhase()) * 0.4f * enderman.walkAmount();
    const float breathe = 0.04f * std::sin(enderman.animationTime() * 1.3f);
    // On the attack the arms fly forward and flail.
    const float raise = enderman.armRaise()
        * (1.2f + 0.4f * std::sin(enderman.animationTime() * 9.0f));
    put(root * Pose::part(Vec3{-5.0f, -12.0f, 0.0f}, -swing + breathe - raise, 0.0f, 0.0f), Arm);
    put(root * Pose::part(Vec3{5.0f, -12.0f, 0.0f}, swing - breathe - raise, 0.0f, 0.0f),
        mirrored(Arm));
    put(root * Pose::part(Vec3{-2.0f, -5.0f, 0.0f}, swing, 0.0f, 0.0f), Leg);
    put(root * Pose::part(Vec3{2.0f, -5.0f, 0.0f}, -swing, 0.0f, 0.0f), mirrored(Leg));

    // Right after a teleport it is squashed flat and wide, then springs up.
    const float scale = enderman.appearScale();
    if (scale < 0.999f) {
        const float wide = 1.0f + (1.0f - scale) * 0.6f;
        for (std::size_t i = firstVertex; i < out.size(); ++i) {
            out[i].y = feet.y + (out[i].y - feet.y) * scale;
            out[i].x = feet.x + (out[i].x - feet.x) * wide;
            out[i].z = feet.z + (out[i].z - feet.z) * wide;
        }
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["tests/EndEndermanTests.cpp"] = r'''#include "EndWorld.hpp"
#include "Enderman.hpp"
#include "EndermanBrain.hpp"
#include "EndermanModel.hpp"
#include "EntityManager.hpp"
#include "EntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <utility>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

using end_dim::Vec3;

// A flat island: solid below y = 64, for |x| and |z| under 20.
bool island(int x, int y, int z) { return y < 64 && x > -20 && x < 20 && z > -20 && z < 20; }

end_dim::EntityContext world() {
    end_dim::EntityContext c;
    c.isSolid = island;
    c.islandCentre = {0.0f, 0.0f, 0.0f};
    c.playerPosition = {500.0f, 100.0f, 500.0f};   // far away, looking at nothing
    c.playerEye = {500.0f, 101.0f, 500.0f};
    c.playerLook = {0.0f, 1.0f, 0.0f};
    return c;
}

}

int main() {
    // 1. Falling, landing exactly on the ground, walking, climbing one step.
    {
        end_dim::WalkBody body;
        body.position = {0.5f, 70.0f, 0.5f};
        for (int i = 0; i < 100; ++i) end_dim::walkAndFall(body, 0.0f, 0.0f, 0.02f, island);
        check(body.onGround && std::fabs(body.position.y - 64.0f) < 0.001f,
              "a body falls and rests exactly on the ground");
        float walked = 0.0f;
        for (int i = 0; i < 50; ++i) walked += end_dim::walkAndFall(body, 0.05f, 0.0f, 0.02f, island);
        check(walked > 2.0f && body.position.x > 2.5f, "it walks");

        const auto step = [](int x, int y, int z) { return island(x, y, z) || (y < 65 && x >= 3 && x < 20 && z > -20 && z < 20); };
        end_dim::WalkBody climber;
        climber.position = {0.5f, 64.0f, 0.5f};
        for (int i = 0; i < 200; ++i) end_dim::walkAndFall(climber, 0.05f, 0.0f, 0.02f, step);
        check(climber.position.x > 6.0f && std::fabs(climber.position.y - 65.0f) < 0.001f,
              "it climbs a one-block step");

        const auto wall = [](int x, int y, int z) { return island(x, y, z) || (y < 66 && x >= 3 && x < 20 && z > -20 && z < 20); };
        end_dim::WalkBody blocked;
        blocked.position = {0.5f, 64.0f, 0.5f};
        for (int i = 0; i < 200; ++i) end_dim::walkAndFall(blocked, 0.05f, 0.0f, 0.02f, wall);
        check(blocked.position.x < 3.0f, "a two-block wall stops it");

        check(end_dim::findStandingY(0, 0, 100, 40, 0.6f, 2.9f, island) == 64.0f,
              "the standing spot is found on the ground");
        check(end_dim::findStandingY(100, 0, 100, 40, 0.6f, 2.9f, island) < 0.0f,
              "no standing spot over the void");
    }

    // 2. The stare rule: looking straight at the head, with nothing in between.
    {
        const Vec3 head{10.0f, 66.5f, 0.0f};
        const Vec3 eye{0.0f, 66.5f, 0.0f};
        check(end_dim::EndermanBrain::isStaredAt(eye, {1.0f, 0.0f, 0.0f}, head, island),
              "looking straight at it counts");
        check(!end_dim::EndermanBrain::isStaredAt(eye, {0.0f, 0.0f, 1.0f}, head, island),
              "looking away does not");
        check(!end_dim::EndermanBrain::isStaredAt(eye, {0.98f, 0.0f, 0.2f}, head, island),
              "looking a little to the side does not");
        const auto wall = [](int x, int, int) { return x == 5; };
        check(!end_dim::EndermanBrain::isStaredAt(eye, {1.0f, 0.0f, 0.0f}, head, wall),
              "a wall in between hides it");
        check(!end_dim::EndermanBrain::isStaredAt(eye, {1.0f, 0.0f, 0.0f}, {80.0f, 66.5f, 0.0f}, island),
              "too far away");
    }

    // 3. Left alone, it wanders but never leaves the island.
    {
        end_dim::Enderman man({5.5f, 64.0f, 5.5f}, 11);
        const auto ctx = world();
        bool onIsland = true;
        float travelled = 0.0f;
        Vec3 previous = man.position();
        for (int i = 0; i < 6000; ++i) {   // two minutes
            man.update(0.02f, ctx);
            const Vec3 p = man.position();
            onIsland = onIsland && std::fabs(p.x) < 21.0f && std::fabs(p.z) < 21.0f && p.y > 63.9f
                && std::isfinite(p.x) && std::isfinite(p.y) && std::isfinite(p.z);
            travelled += std::fabs(p.x - previous.x) + std::fabs(p.z - previous.z);
            previous = p;
        }
        check(onIsland, "a wandering enderman stays on the island");
        check(travelled > 10.0f, "it does walk around");
        check(man.state() == end_dim::EndermanState::Wandering, "and stays calm");
    }

    // 4. Looked at, it stares, gets angry, screams and goes for the player.
    {
        end_dim::Enderman man({10.5f, 64.0f, 0.5f}, 3);
        end_dim::EntityContext ctx = world();
        for (int i = 0; i < 20; ++i) man.update(0.02f, ctx);   // settle
        ctx.playerPosition = {0.5f, 65.0f, 0.5f};
        ctx.playerEye = {0.5f, 65.6f, 0.5f};
        const float dx = man.position().x - ctx.playerEye.x;
        const float dy = (man.position().y + 2.55f) - ctx.playerEye.y;
        const float dz = man.position().z - ctx.playerEye.z;
        const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
        ctx.playerLook = {dx / length, dy / length, dz / length};
        bool stared = false;
        bool screamed = false;
        for (int i = 0; i < 100; ++i) {
            man.update(0.02f, ctx);
            const auto ev = man.takeEvents();
            stared = stared || ev.stare;
            screamed = screamed || ev.scream;
        }
        check(stared, "it stares back when looked at");
        check(man.state() == end_dim::EndermanState::Angry, "it gets angry");
        check(screamed, "it screams");
        check(man.mouthOpen(), "its mouth is open");
        ctx.playerLook = {0.0f, 0.0f, 1.0f};   // the player looks away: it stays angry
        float distance = 99.0f;
        for (int i = 0; i < 400; ++i) {
            man.update(0.02f, ctx);
            const float ex = man.position().x - ctx.playerPosition.x;
            const float ez = man.position().z - ctx.playerPosition.z;
            distance = std::min(distance, std::sqrt(ex * ex + ez * ez));
        }
        check(distance < 3.0f, "it comes for the player");
        check(man.armRaise() > 0.5f, "it flings its arms up when it is on the player");
        float shaken = 0.0f;
        for (int i = 0; i < 20; ++i) {
            man.update(0.02f, ctx);
            shaken += std::fabs(man.shakeX()) + std::fabs(man.shakeZ());
        }
        check(shaken > 0.0f, "an angry enderman trembles");
    }

    // 5. A far-off angry enderman teleports next to the player.
    {
        end_dim::Enderman man({-15.5f, 64.0f, -15.5f}, 5);
        end_dim::EntityContext ctx = world();
        ctx.playerPosition = {15.5f, 65.0f, 15.5f};
        ctx.playerEye = {15.5f, 65.6f, 15.5f};
        for (int i = 0; i < 10; ++i) man.update(0.02f, ctx);
        man.damage(1.0f);   // provoke it
        bool teleported = false;
        Vec3 landed{};
        for (int i = 0; i < 1000 && !teleported; ++i) {
            man.update(0.02f, ctx);
            const auto ev = man.takeEvents();
            if (ev.teleport) {
                teleported = true;
                landed = ev.to;
            }
        }
        check(teleported, "an angry enderman teleports");
        check(std::fabs(landed.y - 64.0f) < 0.001f, "it lands on the ground");
        check(!man.portalParticles().empty(), "portal particles appear");
        check(man.appearScale() < 0.9f, "it materialises squashed");
        std::vector<end_dim::SkinVertex> squashed;
        end_dim::buildEndermanVertices(man, true, squashed);
        float top = 0.0f;
        for (const auto& v : squashed) top = std::max(top, v.y);
        check(top < man.position().y + 2.9f * 0.9f, "the squashed model is shorter");
        for (int i = 0; i < 100; ++i) man.update(0.02f, ctx);
        check(man.appearScale() > 0.99f, "and stretches back to full height");
    }

    // 6. Damage: invulnerability frames, death, and clean removal.
    {
        end_dim::EntityManager manager;
        auto& man = manager.spawn<end_dim::Enderman>(Vec3{5.5f, 64.0f, 5.5f}, 8);
        const auto ctx = world();
        manager.update(0.02f, ctx);
        check(man.damage(3.0f), "a hit lands");
        check(man.health() == 37.0f, "it takes damage");
        check(!man.damage(3.0f), "invulnerable right after a hit");
        check(man.state() == end_dim::EndermanState::Wandering || man.state() == end_dim::EndermanState::Angry,
              "still alive");
        for (int i = 0; i < 60 && !man.dying(); ++i) {
            for (int k = 0; k < 30; ++k) manager.update(0.02f, ctx);
            man.damage(10.0f);
        }
        check(man.dying() && man.health() == 0.0f, "it dies at zero health");
        bool death = false;
        for (int i = 0; i < 10; ++i) death = death || man.takeEvents().death;
        check(death || man.dying(), "the death is reported");
        check(!man.removable(), "the fall takes time");
        for (int i = 0; i < 200; ++i) manager.update(0.02f, ctx);
        check(man.removable(), "it is removable once fallen and the particles faded");
        manager.removeFinished();
        check(manager.size() == 0, "the manager deletes it");
    }

    // 7. Hit test and model.
    {
        end_dim::Enderman man({0.5f, 64.0f, 0.5f}, 2);
        const auto ctx = world();
        for (int i = 0; i < 10; ++i) man.update(0.02f, ctx);
        float distance = 0.0f;
        check(man.raycast({0.5f, 66.0f, 8.0f}, {0.0f, 0.0f, -1.0f}, 10.0f, distance),
              "a ray at its body hits");
        check(distance > 7.0f && distance < 8.0f, "at the right distance");
        check(!man.raycast({0.5f, 66.0f, 8.0f}, {0.0f, 0.0f, 1.0f}, 10.0f, distance),
              "a ray away from it misses");
        check(!man.raycast({0.5f, 70.0f, 8.0f}, {0.0f, 0.0f, -1.0f}, 10.0f, distance),
              "a ray over its head misses");
        std::vector<end_dim::SkinVertex> vertices;
        end_dim::buildEndermanVertices(man, true, vertices);
        check(vertices.size() == 7u * 36u, "seven boxes of 36 vertices");
        bool valid = true;
        for (const auto& v : vertices) {
            valid = valid && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= 0.0f && v.u <= 1.0f && v.v >= 0.0f && v.v <= 1.0f;
            valid = valid && v.y >= 63.9f && v.y <= 67.0f;
        }
        check(valid, "model vertices are finite, inside the skin and around its body");
    }

    // 8. A player (0.6 x 1.8) can walk into a gateway's portal: the cell where the
    // teleport triggers is really reachable (this failed when the portal was one block tall).
    {
        using end_dim::World;
        const auto floorDiv = [](int value, int divisor) {
            const int quotient = value / divisor;
            return value % divisor < 0 ? quotient - 1 : quotient;
        };
        const auto g = World::gatewayMain(0);
        std::map<std::pair<int, int>, end_dim::Chunk> area;
        for (int cz = floorDiv(g.z, 16) - 1; cz <= floorDiv(g.z, 16) + 1; ++cz) {
            for (int cx = floorDiv(g.x, 16) - 1; cx <= floorDiv(g.x, 16) + 1; ++cx) {
                auto placed = area.emplace(std::make_pair(cx, cz), end_dim::Chunk(cx, cz));
                World::generateChunkData(placed.first->second, 937, World::GatewayCount);
            }
        }
        const auto solid = [&](int x, int y, int z) {
            const int cx = floorDiv(x, 16);
            const int cz = floorDiv(z, 16);
            const auto found = area.find(std::make_pair(cx, cz));
            if (found == area.end()) return true;
            return end_dim::isSolidBlock(found->second.get(x - cx * 16, y, z - cz * 16));
        };
        check(end_dim::boxFree({static_cast<float>(g.x) + 0.5f, static_cast<float>(g.y),
                                static_cast<float>(g.z) + 0.5f}, 0.6f, 1.8f, solid),
              "a player fits inside the portal");
        // Standing on an arm of the bedrock plus, then walking into the portal.
        end_dim::WalkBody player;
        player.width = 0.6f;
        player.height = 1.8f;
        player.position = {static_cast<float>(g.x) + 1.5f, static_cast<float>(g.y) + 0.5f,
                           static_cast<float>(g.z) + 0.5f};
        for (int i = 0; i < 30; ++i) end_dim::walkAndFall(player, 0.0f, 0.0f, 0.02f, solid);
        check(player.onGround && std::fabs(player.position.y - static_cast<float>(g.y)) < 0.001f,
              "the player stands on an arm of the plus");
        // The game teleports the moment the body's middle is in a portal cell.
        bool reachedPortal = false;
        for (int i = 0; i < 60 && !reachedPortal; ++i) {
            end_dim::walkAndFall(player, -0.03f, 0.0f, 0.02f, solid);
            const int cellX = static_cast<int>(std::floor(player.position.x));
            const int cellY = static_cast<int>(std::floor(player.position.y + 0.9f));
            const int cellZ = static_cast<int>(std::floor(player.position.z));
            reachedPortal = cellX == g.x && cellZ == g.z && (cellY == g.y || cellY == g.y + 1);
        }
        check(reachedPortal, "walking in reaches the cell that teleports");
    }

    if (failures == 0) std::cout << "End enderman tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/PngReader.hpp"] = r'''#pragma once

#include <vector>

namespace end_dim {

// Reads any PNG (palette, gray, RGB...) as 8-bit RGBA, rows from the top.
// Returns false (and prints why) when the file cannot be read.
bool readPngRgba(const char* path, std::vector<unsigned char>& pixels, int& width, int& height);

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/PngReader.cpp"] = r'''#include "PngReader.hpp"

#include <png.h>

#include <iostream>

namespace end_dim {

bool readPngRgba(const char* path, std::vector<unsigned char>& pixels, int& width, int& height) {
    png_image image{};
    image.version = PNG_IMAGE_VERSION;
    if (png_image_begin_read_from_file(&image, path) == 0) {
        std::cerr << "Could not read " << path << ": " << image.message << '\n';
        png_image_free(&image);
        return false;
    }
    image.format = PNG_FORMAT_RGBA;
    pixels.assign(PNG_IMAGE_SIZE(image), 0);
    if (png_image_finish_read(&image, nullptr, pixels.data(), 0, nullptr) == 0) {
        std::cerr << "Could not decode " << path << ": " << image.message << '\n';
        return false;
    }
    width = static_cast<int>(image.width);
    height = static_cast<int>(image.height);
    return true;
}

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/BitmapFont.hpp"] = r'''#pragma once

#include "SkinModel.hpp"

#include <array>
#include <string>
#include <vector>

namespace end_dim {

// The classic bitmap font: ascii.png is a 16x16 grid of glyph cells (8x8 px in
// the original), the character with code c sitting at column c % 16, row c / 16.
// Each glyph is as wide as its rightmost lit pixel, plus one pixel of gap.
class BitmapFont {
public:
    // `rgba` is the picture (alpha > 0 where the letters are). False when it is
    // not made of 16x16 equal cells.
    bool build(const std::vector<unsigned char>& rgba, int width, int height);
    bool ready() const { return cell > 0; }

    // Widths in font units (1 unit = one pixel of an 8x8 glyph).
    float advance(unsigned char character) const;
    float textWidth(const std::string& text) const;

    // Adds one textured quad per visible character (6 vertices each), in clip
    // space. (x, y) is the top-left corner in pixels from the top-left of a
    // screenWidth x screenHeight screen; pixelScale is the number of screen pixels
    // per font unit (the GUI scale).
    void appendText(std::vector<SkinVertex>& out, const std::string& text, float x, float y,
                    float pixelScale, int screenWidth, int screenHeight, float r, float g,
                    float b) const;

private:
    int cell{0};          // size of one glyph cell in the picture, in pixels
    int sheetWidth{0};
    int sheetHeight{0};
    std::array<float, 256> advances{};   // font units
    std::array<float, 256> inkWidths{};  // font units, without the gap
};

}
'''

# --------------------------------------------------------------------------
FILES["end/entities/render/BitmapFont.cpp"] = r'''#include "BitmapFont.hpp"

#include <algorithm>

namespace end_dim {
namespace {

constexpr float SpaceWidth = 4.0f;   // a blank glyph (the space) is this wide

}

bool BitmapFont::build(const std::vector<unsigned char>& rgba, int width, int height) {
    cell = 0;
    if (width <= 0 || height <= 0 || width % 16 != 0 || height % 16 != 0 || width != height
        || rgba.size() < static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4U) {
        return false;
    }
    cell = width / 16;
    sheetWidth = width;
    sheetHeight = height;
    const float unit = static_cast<float>(cell) / 8.0f;   // picture pixels per font unit
    for (int code = 0; code < 256; ++code) {
        const int originX = (code % 16) * cell;
        const int originY = (code / 16) * cell;
        int rightmost = -1;
        for (int y = 0; y < cell; ++y) {
            for (int x = cell - 1; x > rightmost; --x) {
                const std::size_t index = (static_cast<std::size_t>(originY + y)
                                           * static_cast<std::size_t>(width)
                                           + static_cast<std::size_t>(originX + x)) * 4U;
                if (rgba[index + 3] > 0) {
                    rightmost = x;
                    break;
                }
            }
        }
        const std::size_t slot = static_cast<std::size_t>(code);
        if (rightmost < 0) {
            advances[slot] = SpaceWidth;
            inkWidths[slot] = 0.0f;
        } else {
            inkWidths[slot] = static_cast<float>(rightmost + 1) / unit;
            advances[slot] = inkWidths[slot] + 1.0f;
        }
    }
    return true;
}

float BitmapFont::advance(unsigned char character) const {
    return advances[character];
}

float BitmapFont::textWidth(const std::string& text) const {
    float total = 0.0f;
    for (unsigned char character : text) total += advances[character];
    // The last character has no gap after it.
    return text.empty() ? 0.0f : total - 1.0f;
}

void BitmapFont::appendText(std::vector<SkinVertex>& out, const std::string& text, float x,
                            float y, float pixelScale, int screenWidth, int screenHeight,
                            float r, float g, float b) const {
    if (cell <= 0 || screenWidth <= 0 || screenHeight <= 0) return;
    const float unit = static_cast<float>(cell) / 8.0f;
    const auto clipX = [screenWidth](float pixels) {
        return pixels * 2.0f / static_cast<float>(screenWidth) - 1.0f;
    };
    const auto clipY = [screenHeight](float pixels) {
        return 1.0f - pixels * 2.0f / static_cast<float>(screenHeight);
    };
    float cursor = x;
    for (unsigned char character : text) {
        const std::size_t slot = character;
        if (inkWidths[slot] > 0.0f) {
            const float left = clipX(cursor);
            const float right = clipX(cursor + inkWidths[slot] * pixelScale);
            const float top = clipY(y);
            const float bottom = clipY(y + 8.0f * pixelScale);
            const float u0 = static_cast<float>((character % 16) * cell) / static_cast<float>(sheetWidth);
            const float v0 = static_cast<float>((character / 16) * cell) / static_cast<float>(sheetHeight);
            const float u1 = u0 + inkWidths[slot] * unit / static_cast<float>(sheetWidth);
            const float v1 = v0 + static_cast<float>(cell) / static_cast<float>(sheetHeight);
            const float xs[4] = {left, right, right, left};
            const float ys[4] = {bottom, bottom, top, top};
            const float us[4] = {u0, u1, u1, u0};
            const float vs[4] = {v1, v1, v0, v0};
            for (int index : {0, 1, 2, 0, 2, 3}) {
                out.push_back({xs[index], ys[index], 0.0f, us[index], vs[index], r, g, b});
            }
        }
        cursor += advances[slot] * pixelScale;
    }
}

}
'''

# --------------------------------------------------------------------------
FILES["tests/EndFontTests.cpp"] = r'''#include "BitmapFont.hpp"

#include <cmath>
#include <iostream>
#include <string>
#include <vector>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

// A 128x128 font sheet with just three glyphs: 'E' five pixels wide, 'i' one
// pixel wide (at x = 2 of its cell), and a blank space.
std::vector<unsigned char> sheet() {
    std::vector<unsigned char> pixels(128u * 128u * 4u, 0);
    const auto light = [&pixels](int code, int x, int y) {
        const int px = (code % 16) * 8 + x;
        const int py = (code / 16) * 8 + y;
        const std::size_t index = (static_cast<std::size_t>(py) * 128u + static_cast<std::size_t>(px)) * 4u;
        pixels[index] = pixels[index + 1] = pixels[index + 2] = pixels[index + 3] = 255;
    };
    for (int y = 0; y < 7; ++y) light('E', 0, y);
    for (int x = 0; x < 5; ++x) {
        light('E', x, 0);
        light('E', x, 3);
        light('E', x, 6);
    }
    for (int y = 0; y < 7; ++y) light('i', 2, y);
    return pixels;
}

}

int main() {
    end_dim::BitmapFont font;
    check(!font.ready(), "a font is not ready before it is built");
    check(!font.build(std::vector<unsigned char>(100, 0), 10, 10), "a sheet that is not 16x16 cells is refused");
    check(font.build(sheet(), 128, 128) && font.ready(), "the sheet is accepted");

    check(font.advance('E') == 6.0f, "a five-pixel glyph advances six");
    check(font.advance('i') == 4.0f, "a glyph's width counts from the cell's left edge");
    check(font.advance(' ') == 4.0f, "a blank glyph is four wide");
    check(font.textWidth("Ei") == 6.0f + 4.0f - 1.0f, "no gap after the last character");
    check(font.textWidth("") == 0.0f, "no text, no width");

    // "E i": the space makes no quad but still moves the cursor.
    std::vector<end_dim::SkinVertex> quads;
    font.appendText(quads, "E i", 100.0f, 20.0f, 2.0f, 400, 200, 1.0f, 1.0f, 1.0f);
    check(quads.size() == 12u, "two visible characters make two quads");
    // First quad: starts at pixel x = 100 -> clip x = 100*2/400 - 1 = -0.5.
    float leftmost = 1.0f;
    float rightmost = -1.0f;
    for (std::size_t i = 0; i < 6; ++i) {
        leftmost = std::min(leftmost, quads[i].x);
        rightmost = std::max(rightmost, quads[i].x);
    }
    check(std::fabs(leftmost - (-0.5f)) < 1.0e-4f, "the text starts where it was asked to");
    // 'E' ink is 5 units * 2 px = 10 px wide = 0.05 in clip space.
    check(std::fabs((rightmost - leftmost) - 0.05f) < 1.0e-4f, "the glyph is cropped to its ink");
    // 'E' = code 69: column 5, row 4 -> u starts at 5/16.
    float smallestU = 1.0f;
    for (std::size_t i = 0; i < 6; ++i) smallestU = std::min(smallestU, quads[i].u);
    check(std::fabs(smallestU - 5.0f / 16.0f) < 1.0e-4f, "the glyph comes from the right cell of the sheet");
    // Top of the quad: pixel y = 20 -> clip y = 1 - 20*2/200 = 0.8.
    float highest = -2.0f;
    for (std::size_t i = 0; i < 6; ++i) highest = std::max(highest, quads[i].y);
    check(std::fabs(highest - 0.8f) < 1.0e-4f, "the text hangs from the requested height");
    // The 'i' quad starts after 'E' (6) and the space (4): 10 units * 2 px = 20 px further.
    float iLeft = 1.0f;
    for (std::size_t i = 6; i < 12; ++i) iLeft = std::min(iLeft, quads[i].x);
    check(std::fabs(iLeft - (-0.5f + 20.0f * 2.0f / 400.0f)) < 1.0e-4f, "the space moves the cursor");

    if (failures == 0) std::cout << "End font tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

# --------------------------------------------------------------------------
FILES["end/EndGame.cpp"] = r'''#include "EndChunk.hpp"
#include "EndPlayer.hpp"
#include "EndPlayerModel.hpp"
#include "EndSound.hpp"
#include "EndTextureAtlas.hpp"
#include "EndWorld.hpp"

#include "DragonBreath.hpp"
#include "DragonDeathRays.hpp"
#include "EnderDragon.hpp"
#include "EnderDragonModel.hpp"
#include "Enderman.hpp"
#include "EndermanModel.hpp"
#include "BitmapFont.hpp"
#include "EntityManager.hpp"
#include "PngReader.hpp"
#include "TextureLoader.hpp"

#include "Math.hpp"
#include "TextureAtlas.hpp"

#include <GL/glew.h>
#include <GLFW/glfw3.h>

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <memory>
#include <string>
#include <unordered_map>
#include <vector>

#ifndef END_ATLAS_PATH
#define END_ATLAS_PATH "end_atlas.png"
#endif
#ifndef END_CRYSTAL_TEXTURE_PATH
#define END_CRYSTAL_TEXTURE_PATH "end_crystal.png"
#endif
#ifndef END_CRYSTAL_BEAM_TEXTURE_PATH
#define END_CRYSTAL_BEAM_TEXTURE_PATH "end_crystal_beam.png"
#endif
#ifndef END_DRAGON_TEXTURE_DIR
#define END_DRAGON_TEXTURE_DIR "assets/textures/entity/enderdragon"
#endif
#ifndef END_ENDERMAN_TEXTURE_DIR
#define END_ENDERMAN_TEXTURE_DIR "assets/textures/entity/enderman"
#endif
#ifndef END_GATEWAY_BEAM_TEXTURE_PATH
#define END_GATEWAY_BEAM_TEXTURE_PATH "end_gateway_beam.png"
#endif
#ifndef END_FONT_PATH
#define END_FONT_PATH "assets/textures/font/ascii.png"
#endif
#ifndef END_BOSS_BAR_DIR
#define END_BOSS_BAR_DIR "assets/textures/gui/boss_bar"
#endif
#ifndef END_AUDIO_DIR
#define END_AUDIO_DIR "assets/audio"
#endif

namespace ed = end_dim;

namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int ViewDistanceChunks = 5;
// Falling this far below the world sends the player back to the spawn.
constexpr float VoidRespawnY = -20.0f;

using Vertex = ed::SkinVertex;

// How far the player can hit the Ender Dragon.
constexpr float DragonReach = 6.0f;

struct ChunkPosition {
    int x;
    int z;

    bool operator==(const ChunkPosition& other) const {
        return x == other.x && z == other.z;
    }
};

struct ChunkPositionHash {
    std::size_t operator()(ChunkPosition position) const {
        const auto x = static_cast<std::uint32_t>(position.x);
        const auto z = static_cast<std::uint32_t>(position.z);
        return static_cast<std::size_t>((x * 0x9e3779b9U) ^ (z * 0x85ebca6bU));
    }
};

struct RenderChunk {
    std::unique_ptr<ed::Chunk> data;
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
};

using ChunkMap = std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>;

struct BlockTarget {
    int x{0};
    int y{0};
    int z{0};

    bool operator==(const BlockTarget& other) const {
        return x == other.x && y == other.y && z == other.z;
    }
};

struct Application {
    float yaw{0.0f};
    float pitch{-5.0f};
    double previousMouseX{0.0};
    double previousMouseY{0.0};
    bool firstMouse{true};
    bool firstPerson{true};
    bool thirdPersonToggleDown{false};
    BlockTarget breakTarget{};
    bool hasBreakTarget{false};
    float breakProgress{0.0f};
};

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

// Seconds of holding the mouse button; negative = cannot be broken.
float breakDuration(ed::Block block) {
    switch (block) {
    case ed::Block::EndStone: return 1.2f;
    case ed::Block::Obsidian: return 6.0f;
    case ed::Block::ChorusPlant:
    case ed::Block::ChorusFlower:
    case ed::Block::ChorusFlowerDead: return 0.4f;
    default: return -1.0f;
    }
}

ed::Block blockAt(const ChunkMap& chunks, int worldX, int y, int worldZ) {
    if (y < 0 || y >= ed::Chunk::Height) return ed::Block::Air;
    const int chunkX = floorDivide(worldX, ed::Chunk::Size);
    const int chunkZ = floorDivide(worldZ, ed::Chunk::Size);
    const auto found = chunks.find({chunkX, chunkZ});
    if (found == chunks.end()) return ed::Block::Air;
    return found->second.data->get(worldX - chunkX * ed::Chunk::Size, y,
                                   worldZ - chunkZ * ed::Chunk::Size);
}

bool raycastBlock(const ChunkMap& chunks, ed::Vec3 origin, ed::Vec3 direction,
                  float maximumDistance, BlockTarget& target, float& hitDistance) {
    constexpr float Step = 0.025f;
    const int steps = static_cast<int>(maximumDistance / Step);
    for (int stepIndex = 0; stepIndex <= steps; ++stepIndex) {
        const float distance = static_cast<float>(stepIndex) * Step;
        const int x = static_cast<int>(std::floor(origin.x + direction.x * distance));
        const int y = static_cast<int>(std::floor(origin.y + direction.y * distance));
        const int z = static_cast<int>(std::floor(origin.z + direction.z * distance));
        if (!ed::isSolidBlock(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};
        hitDistance = distance;
        return true;
    }
    return false;
}

GLuint compileShader(GLenum type, const char* source) {
    const GLuint shader = glCreateShader(type);
    glShaderSource(shader, 1, &source, nullptr);
    glCompileShader(shader);
    GLint success = GL_FALSE;
    glGetShaderiv(shader, GL_COMPILE_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetShaderInfoLog(shader, sizeof(message), nullptr, message);
        std::cerr << "End shader compilation failed: " << message << '\n';
        glDeleteShader(shader);
        return 0;
    }
    return shader;
}

GLuint createProgram(const char* vertexSource, const char* fragmentSource) {
    const GLuint vertex = compileShader(GL_VERTEX_SHADER, vertexSource);
    if (vertex == 0) return 0;
    const GLuint fragment = compileShader(GL_FRAGMENT_SHADER, fragmentSource);
    if (fragment == 0) {
        glDeleteShader(vertex);
        return 0;
    }
    const GLuint program = glCreateProgram();
    glAttachShader(program, vertex);
    glAttachShader(program, fragment);
    glLinkProgram(program);
    glDeleteShader(vertex);
    glDeleteShader(fragment);
    GLint success = GL_FALSE;
    glGetProgramiv(program, GL_LINK_STATUS, &success);
    if (success == GL_FALSE) {
        char message[1024]{};
        glGetProgramInfoLog(program, sizeof(message), nullptr, message);
        std::cerr << "End shader link failed: " << message << '\n';
        glDeleteProgram(program);
        return 0;
    }
    return program;
}

Mat4 lookAt(ed::Vec3 eye, ed::Vec3 target, ed::Vec3 up) {
    const auto subtract = [](ed::Vec3 a, ed::Vec3 b) {
        return ed::Vec3{a.x - b.x, a.y - b.y, a.z - b.z};
    };
    const auto dot = [](ed::Vec3 a, ed::Vec3 b) {
        return a.x * b.x + a.y * b.y + a.z * b.z;
    };
    const auto cross = [](ed::Vec3 a, ed::Vec3 b) {
        return ed::Vec3{a.y * b.z - a.z * b.y,
                        a.z * b.x - a.x * b.z,
                        a.x * b.y - a.y * b.x};
    };
    const auto normalize = [&](ed::Vec3 value) {
        const float length = std::sqrt(dot(value, value));
        return length > 0.0f
            ? ed::Vec3{value.x / length, value.y / length, value.z / length}
            : ed::Vec3{};
    };
    const ed::Vec3 forward = normalize(subtract(target, eye));
    const ed::Vec3 right = normalize(cross(forward, up));
    const ed::Vec3 cameraUp = cross(right, forward);
    Mat4 result{};
    result.value = {right.x, cameraUp.x, -forward.x, 0.0f,
                    right.y, cameraUp.y, -forward.y, 0.0f,
                    right.z, cameraUp.z, -forward.z, 0.0f,
                    -dot(right, eye), -dot(cameraUp, eye), dot(forward, eye), 1.0f};
    return result;
}

void mouseCallback(GLFWwindow* window, double x, double y) {
    auto* app = static_cast<Application*>(glfwGetWindowUserPointer(window));
    if (app == nullptr) return;
    if (app->firstMouse) {
        app->previousMouseX = x;
        app->previousMouseY = y;
        app->firstMouse = false;
        return;
    }
    app->yaw += static_cast<float>(x - app->previousMouseX) * 0.12f;
    app->pitch -= static_cast<float>(y - app->previousMouseY) * 0.12f;
    app->pitch = std::clamp(app->pitch, -89.0f, 89.0f);
    app->previousMouseX = x;
    app->previousMouseY = y;
}

constexpr float FaceCorners[6][4][3] = {
    {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
    {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
    {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
    {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
    {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
    {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
};
constexpr int FaceDirections[6][3] = {
    {-1,0,0}, {1,0,0}, {0,1,0}, {0,-1,0}, {0,0,-1}, {0,0,1}
};
constexpr float FaceBrightness[6] = {0.72f,0.72f,1.0f,0.48f,0.84f,0.84f};
constexpr int VertexOrder[6] = {0,1,2,2,3,0};
constexpr float CellSize = 20.0f;   // 16 px tile + 2 px padding on each side
constexpr float UOffsets[4] = {0.0f, 15.0f, 15.0f, 0.0f};
constexpr float VOffsets[4] = {17.0f, 17.0f, 2.0f, 2.0f};

void tileUv(int tileIndex, int vertexIndex, float& u, float& v) {
    const int tileColumn = tileIndex % ed::TextureAtlasColumns;
    const int tileRow = tileIndex / ed::TextureAtlasColumns;
    const float uvX = static_cast<float>(tileColumn * static_cast<int>(CellSize) + 2);
    u = (uvX + UOffsets[vertexIndex]) / (ed::TextureAtlasColumns * CellSize);
    v = (tileRow * CellSize + VOffsets[vertexIndex])
        / (ed::TextureAtlasRows * CellSize);
}

// A box inside a cell, textured from a part of a tile (uA..uB, vA..vB in pixels 0..15).
// faceMask: bit n is face n (-x, +x, +y, -y, -z, +z).
void appendCuboid(std::vector<Vertex>& out, float x0, float y0, float z0, float x1, float y1,
                  float z1, int tileIndex, unsigned faceMask, float uA, float uB, float vA,
                  float vB) {
    const int column = tileIndex % ed::TextureAtlasColumns;
    const int row = tileIndex / ed::TextureAtlasColumns;
    for (int face = 0; face < 6; ++face) {
        if ((faceMask & (1U << static_cast<unsigned>(face))) == 0U) continue;
        const float light = FaceBrightness[face];
        for (int vertexIndex : VertexOrder) {
            const float across = UOffsets[vertexIndex] / 15.0f;
            const float down = (VOffsets[vertexIndex] - 2.0f) / 15.0f;
            const float u = (static_cast<float>(column) * CellSize + 2.0f + uA + (uB - uA) * across)
                / (ed::TextureAtlasColumns * CellSize);
            const float v = (static_cast<float>(row) * CellSize + 2.0f + vA + (vB - vA) * down)
                / (ed::TextureAtlasRows * CellSize);
            out.push_back({x0 + FaceCorners[face][vertexIndex][0] * (x1 - x0),
                           y0 + FaceCorners[face][vertexIndex][1] * (y1 - y0),
                           z0 + FaceCorners[face][vertexIndex][2] * (z1 - z0),
                           u, v, light, light, light});
        }
    }
}

// Chorus blocks are thinner than a cell: a flower is a cube a pixel smaller on every
// side; a stem is a small core with an arm towards every chorus block next to it
// (and down to the end stone it grows from).
void appendChorus(std::vector<Vertex>& out, const ChunkMap& chunks, ed::Block block, int x, int y,
                  int z) {
    const int tileIndex = static_cast<int>(ed::textureForBlock(block));
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    if (block != ed::Block::ChorusPlant) {
        const unsigned mask = blockAt(chunks, x, y - 1, z) == ed::Block::Air ? 0x3FU : 0x37U;
        appendCuboid(out, fx + 0.0625f, fy, fz + 0.0625f, fx + 0.9375f, fy + 0.9375f, fz + 0.9375f,
                     tileIndex, mask, 0.0f, 15.0f, 0.0f, 15.0f);
        return;
    }
    const auto connects = [&](int dx, int dy, int dz) {
        const ed::Block other = blockAt(chunks, x + dx, y + dy, z + dz);
        return ed::isChorus(other) || (dy < 0 && other == ed::Block::EndStone);
    };
    const bool arms[6] = {connects(-1, 0, 0), connects(1, 0, 0), connects(0, 1, 0),
                          connects(0, -1, 0), connects(0, 0, -1), connects(0, 0, 1)};
    unsigned coreMask = 0x3FU;
    for (int face = 0; face < 6; ++face) {
        if (arms[face]) coreMask &= ~(1U << static_cast<unsigned>(face));
    }
    appendCuboid(out, fx + 0.25f, fy + 0.25f, fz + 0.25f, fx + 0.75f, fy + 0.75f, fz + 0.75f,
                 tileIndex, coreMask, 4.0f, 11.0f, 4.0f, 11.0f);
    for (int face = 0; face < 6; ++face) {
        if (!arms[face]) continue;
        float low[3] = {0.25f, 0.25f, 0.25f};
        float high[3] = {0.75f, 0.75f, 0.75f};
        const int axis = face / 2;
        if (face == 1 || face == 2 || face == 5) {
            low[axis] = 0.75f;
            high[axis] = 1.0f;
        } else {
            low[axis] = 0.0f;
            high[axis] = 0.25f;
        }
        const unsigned mask = 0x3FU & ~(3U << static_cast<unsigned>(axis * 2));   // open at both ends
        appendCuboid(out, fx + low[0], fy + low[1], fz + low[2], fx + high[0], fy + high[1],
                     fz + high[2], tileIndex, mask, 4.0f, 11.0f, 4.0f, 11.0f);
    }
}

std::vector<Vertex> buildChunkVertices(const ChunkMap& chunks, int chunkX, int chunkZ) {
    std::vector<Vertex> vertices;
    const int originX = chunkX * ed::Chunk::Size;
    const int originZ = chunkZ * ed::Chunk::Size;
    const auto& chunk = *chunks.at({chunkX, chunkZ}).data;

    for (int z = 0; z < ed::Chunk::Size; ++z) {
        for (int x = 0; x < ed::Chunk::Size; ++x) {
            for (int y = 0; y < ed::Chunk::Height; ++y) {
                const ed::Block block = chunk.get(x, y, z);
                if (ed::textureForBlock(block) == ed::TextureTile::None) continue;
                if (ed::isChorus(block)) {
                    appendChorus(vertices, chunks, block, originX + x, y, originZ + z);
                    continue;
                }
                for (int face = 0; face < 6; ++face) {
                    const ed::Block neighbour = blockAt(
                        chunks, originX + x + FaceDirections[face][0],
                        y + FaceDirections[face][1],
                        originZ + z + FaceDirections[face][2]);
                    if (ed::hidesFaces(neighbour)) continue;
                    const int tileIndex =
                        static_cast<int>(ed::textureForBlockFace(block, face));
                    const float light = FaceBrightness[face];
                    for (int vertexIndex : VertexOrder) {
                        float u = 0.0f;
                        float v = 0.0f;
                        tileUv(tileIndex, vertexIndex, u, v);
                        vertices.push_back({
                            static_cast<float>(originX + x) + FaceCorners[face][vertexIndex][0],
                            static_cast<float>(y) + FaceCorners[face][vertexIndex][1],
                            static_cast<float>(originZ + z) + FaceCorners[face][vertexIndex][2],
                            u, v, light, light, light});
                    }
                }
            }
        }
    }
    return vertices;
}

std::vector<Vertex> buildCrackVertices(const ChunkMap& chunks, BlockTarget target,
                                       int stage) {
    const int tileIndex = static_cast<int>(ed::destroyStageTexture(stage));
    constexpr float Offset = 0.003f;
    std::vector<Vertex> vertices;
    for (int face = 0; face < 6; ++face) {
        if (ed::isSolidBlock(blockAt(chunks, target.x + FaceDirections[face][0],
                                     target.y + FaceDirections[face][1],
                                     target.z + FaceDirections[face][2]))) {
            continue;
        }
        const float light = FaceBrightness[face];
        for (int vertexIndex : VertexOrder) {
            float u = 0.0f;
            float v = 0.0f;
            tileUv(tileIndex, vertexIndex, u, v);
            vertices.push_back({
                target.x + FaceCorners[face][vertexIndex][0] + FaceDirections[face][0] * Offset,
                target.y + FaceCorners[face][vertexIndex][1] + FaceDirections[face][1] * Offset,
                target.z + FaceCorners[face][vertexIndex][2] + FaceDirections[face][2] * Offset,
                u, v, light, light, light});
        }
    }
    return vertices;
}

bool uploadChunk(RenderChunk& chunk, const std::vector<Vertex>& vertices) {
    if (chunk.vao == 0) glGenVertexArrays(1, &chunk.vao);
    if (chunk.vbo == 0) glGenBuffers(1, &chunk.vbo);
    glBindVertexArray(chunk.vao);
    glBindBuffer(GL_ARRAY_BUFFER, chunk.vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(Vertex)),
                 vertices.empty() ? nullptr : vertices.data(), GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    chunk.vertexCount = static_cast<GLsizei>(vertices.size());
    glBindVertexArray(0);
    return glGetError() == GL_NO_ERROR;
}

void destroyMesh(RenderChunk& chunk) {
    if (chunk.vbo != 0) glDeleteBuffers(1, &chunk.vbo);
    if (chunk.vao != 0) glDeleteVertexArrays(1, &chunk.vao);
    chunk.vbo = 0;
    chunk.vao = 0;
}

bool rebuildChunk(ChunkMap& chunks, int chunkX, int chunkZ) {
    const auto found = chunks.find({chunkX, chunkZ});
    if (found == chunks.end()) return true;
    return uploadChunk(found->second, buildChunkVertices(chunks, chunkX, chunkZ));
}

bool uploadModel(GLuint& vao, GLuint& vbo, std::vector<Vertex>& vertices,
                 const std::vector<ed::PlayerModelVertex>& model) {
    vertices.clear();
    vertices.reserve(model.size());
    for (const auto& vertex : model) {
        vertices.push_back({vertex.position.x, vertex.position.y, vertex.position.z,
                            0.0f, 0.0f,
                            vertex.color.x, vertex.color.y, vertex.color.z});
    }
    if (vao == 0) glGenVertexArrays(1, &vao);
    if (vbo == 0) glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>(vertices.size() * sizeof(Vertex)),
                 vertices.data(), GL_DYNAMIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(2, 3, GL_FLOAT, GL_FALSE, sizeof(Vertex),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(2);
    glBindVertexArray(0);
    return glGetError() == GL_NO_ERROR;
}


// ---- End crystals ---------------------------------------------------------

struct Crystal {
    float x;       // centre of the block it stands on
    float y;       // feet: the top of the bedrock cap
    float z;
    bool alive;
};

struct Burst {     // one bit of debris from an explosion
    ed::Vec3 position;
    ed::Vec3 velocity;
    float age;
};

constexpr float CrystalReach = 6.0f;
constexpr float ExplosionRadius = 5.0f;
constexpr float BurstLife = 0.9f;

std::uint32_t mixHash(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

float hash01(std::uint32_t value) {
    return static_cast<float>(mixHash(value) & 0x00ffffffU) / 16777216.0f;
}

ed::Vec3 rotateY(ed::Vec3 v, float angle) {
    const float c = std::cos(angle);
    const float s = std::sin(angle);
    return ed::Vec3{v.x * c + v.z * s, v.y, -v.x * s + v.z * c};
}

// The crystal's fixed 60 degree tilt about the diagonal axis (1, 0, 1).
ed::Vec3 tiltRotate(ed::Vec3 v) {
    constexpr float K = 0.70710678f;
    constexpr float C = 0.5f;
    constexpr float S = 0.8660254f;
    const float dot = K * (v.x + v.z);
    const float crossX = -K * v.y;
    const float crossY = K * (v.x - v.z);
    const float crossZ = K * v.y;
    return ed::Vec3{v.x * C + crossX * S + K * dot * (1.0f - C),
                    v.y * C + crossY * S,
                    v.z * C + crossZ * S + K * dot * (1.0f - C)};
}

ed::Vec3 scaled(ed::Vec3 v, float factor) {
    return ed::Vec3{v.x * factor, v.y * factor, v.z * factor};
}

// A box texture in the 64x32 entity layout: sizes in texels, origin u0/v0.
// (end_crystal.png is a 2x version of that layout; UVs are normalised.)
struct BoxUv {
    float u0;
    float v0;
    float w;
    float h;
    float d;
};

// Corner signs per face (-x, +x, +y, -y, -z, +z), seen from outside:
// bottom-left, bottom-right, top-right, top-left.
constexpr int BoxCorners[6][4][3] = {
    {{-1,-1,-1},{-1,-1, 1},{-1, 1, 1},{-1, 1,-1}},
    {{ 1,-1, 1},{ 1,-1,-1},{ 1, 1,-1},{ 1, 1, 1}},
    {{-1, 1, 1},{ 1, 1, 1},{ 1, 1,-1},{-1, 1,-1}},
    {{-1,-1,-1},{ 1,-1,-1},{ 1,-1, 1},{-1,-1, 1}},
    {{ 1,-1,-1},{-1,-1,-1},{-1, 1,-1},{ 1, 1,-1}},
    {{-1,-1, 1},{ 1,-1, 1},{ 1, 1, 1},{-1, 1, 1}}
};

template <class Transform>
void appendBox(std::vector<Vertex>& out, float halfX, float halfY, float halfZ,
               const BoxUv& box, ed::Vec3 tint, bool shade, Transform transform) {
    // u, v, width, height of each face in the texture.
    const float regions[6][4] = {
        {box.u0, box.v0 + box.d, box.d, box.h},
        {box.u0 + box.d + box.w, box.v0 + box.d, box.d, box.h},
        {box.u0 + box.d, box.v0, box.w, box.d},
        {box.u0 + box.d + box.w, box.v0, box.w, box.d},
        {box.u0 + box.d, box.v0 + box.d, box.w, box.h},
        {box.u0 + 2.0f * box.d + box.w, box.v0 + box.d, box.w, box.h}
    };
    for (int face = 0; face < 6; ++face) {
        const float* r = regions[face];
        const float us[4] = {r[0], r[0] + r[2], r[0] + r[2], r[0]};
        const float vs[4] = {r[1] + r[3], r[1] + r[3], r[1], r[1]};
        const float light = shade ? FaceBrightness[face] : 1.0f;
        for (int index : VertexOrder) {
            const ed::Vec3 local{static_cast<float>(BoxCorners[face][index][0]) * halfX,
                                 static_cast<float>(BoxCorners[face][index][1]) * halfY,
                                 static_cast<float>(BoxCorners[face][index][2]) * halfZ};
            const ed::Vec3 p = transform(local);
            out.push_back({p.x, p.y, p.z, us[index] / 64.0f, vs[index] / 32.0f,
                           tint.x * light, tint.y * light, tint.z * light});
        }
    }
}

// Base slab and spinning core go into `opaque`; the two glass cubes into
// `glass` (drawn afterwards with blending). Without a texture the parts get
// plain colours instead.
void buildCrystalVertices(const std::vector<Crystal>& crystals, float time,
                          bool textured, std::vector<Vertex>& opaque,
                          std::vector<Vertex>& glass) {
    constexpr float RadiansPerDegree = Pi / 180.0f;
    const float spin = time * 60.0f * RadiansPerDegree;
    const ed::Vec3 white{1.0f, 1.0f, 1.0f};
    for (std::size_t i = 0; i < crystals.size(); ++i) {
        const Crystal& crystal = crystals[i];
        if (!crystal.alive) continue;
        const float centerY = 1.7f + 0.2f * std::sin(time * 2.0f + static_cast<float>(i) * 0.9f);
        const auto place = [&](ed::Vec3 v) {
            v = rotateY(v, spin);
            return ed::Vec3{v.x + crystal.x, v.y + crystal.y, v.z + crystal.z};
        };
        const auto lift = [&](ed::Vec3 v) { return ed::Vec3{v.x, v.y + centerY, v.z}; };

        appendBox(opaque, 0.75f, 0.25f, 0.75f, BoxUv{0.0f, 16.0f, 12.0f, 4.0f, 12.0f},
                  textured ? white : ed::Vec3{0.45f, 0.45f, 0.5f}, true,
                  [&](ed::Vec3 v) {
                      return ed::Vec3{v.x + crystal.x, v.y + crystal.y + 0.25f,
                                      v.z + crystal.z};
                  });
        appendBox(opaque, 0.5f, 0.5f, 0.5f, BoxUv{32.0f, 0.0f, 8.0f, 8.0f, 8.0f},
                  textured ? white : ed::Vec3{0.85f, 0.3f, 0.95f}, false,
                  [&](ed::Vec3 v) {
                      v = scaled(tiltRotate(rotateY(v, spin)), 0.875f);
                      v = scaled(tiltRotate(rotateY(v, spin)), 0.875f);
                      return place(lift(tiltRotate(v)));
                  });
        appendBox(glass, 0.5f, 0.5f, 0.5f, BoxUv{0.0f, 0.0f, 8.0f, 8.0f, 8.0f},
                  textured ? white : ed::Vec3{0.7f, 0.85f, 1.0f}, false,
                  [&](ed::Vec3 v) {
                      v = scaled(tiltRotate(rotateY(v, spin)), 0.875f);
                      return place(lift(tiltRotate(v)));
                  });
        appendBox(glass, 0.5f, 0.5f, 0.5f, BoxUv{0.0f, 0.0f, 8.0f, 8.0f, 8.0f},
                  textured ? white : ed::Vec3{0.7f, 0.85f, 1.0f}, false,
                  [&](ed::Vec3 v) { return place(lift(tiltRotate(v))); });
    }
}

bool rayAabb(ed::Vec3 origin, ed::Vec3 direction, ed::Vec3 low, ed::Vec3 high,
             float& hitDistance) {
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    const float lo[3] = {low.x, low.y, low.z};
    const float hi[3] = {high.x, high.y, high.z};
    float nearest = 0.0f;
    float farthest = 1.0e9f;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::abs(d[axis]) < 1.0e-8f) {
            if (o[axis] < lo[axis] || o[axis] > hi[axis]) return false;
            continue;
        }
        float t1 = (lo[axis] - o[axis]) / d[axis];
        float t2 = (hi[axis] - o[axis]) / d[axis];
        if (t1 > t2) std::swap(t1, t2);
        nearest = std::max(nearest, t1);
        farthest = std::min(farthest, t2);
        if (nearest > farthest) return false;
    }
    hitDistance = nearest;
    return true;
}

// A chorus plant stands on end stone. When the ground under all of a connected
// plant is gone (mined or blown away), or a stem is cut, what is left hanging
// breaks off. `changed` are the cells that just turned into air.
bool collapseUnsupportedChorus(ChunkMap& chunks, const std::vector<BlockTarget>& changed) {
    std::vector<BlockTarget> visited;
    std::vector<ChunkPosition> touched;
    const auto seen = [&visited](int x, int y, int z) {
        for (const BlockTarget& cell : visited) {
            if (cell.x == x && cell.y == y && cell.z == z) return true;
        }
        return false;
    };
    const auto touch = [&touched](ChunkPosition position) {
        for (const ChunkPosition& known : touched) {
            if (known == position) return;
        }
        touched.push_back(position);
    };
    for (const BlockTarget& origin : changed) {
        for (int face = 0; face < 6; ++face) {
            const int startX = origin.x + FaceDirections[face][0];
            const int startY = origin.y + FaceDirections[face][1];
            const int startZ = origin.z + FaceDirections[face][2];
            if (!ed::isChorus(blockAt(chunks, startX, startY, startZ)) || seen(startX, startY, startZ)) {
                continue;
            }
            std::vector<BlockTarget> plant{{startX, startY, startZ}};
            visited.push_back(plant.front());
            bool rooted = false;
            for (std::size_t i = 0; i < plant.size() && plant.size() < 800; ++i) {
                const BlockTarget cell = plant[i];
                if (blockAt(chunks, cell.x, cell.y - 1, cell.z) == ed::Block::EndStone) rooted = true;
                for (int f = 0; f < 6; ++f) {
                    const int nx = cell.x + FaceDirections[f][0];
                    const int ny = cell.y + FaceDirections[f][1];
                    const int nz = cell.z + FaceDirections[f][2];
                    if (!ed::isChorus(blockAt(chunks, nx, ny, nz)) || seen(nx, ny, nz)) continue;
                    visited.push_back({nx, ny, nz});
                    plant.push_back({nx, ny, nz});
                }
            }
            if (rooted) continue;
            for (const BlockTarget& cell : plant) {
                const int chunkX = floorDivide(cell.x, ed::Chunk::Size);
                const int chunkZ = floorDivide(cell.z, ed::Chunk::Size);
                const auto found = chunks.find({chunkX, chunkZ});
                if (found == chunks.end()) continue;
                found->second.data->set(cell.x - chunkX * ed::Chunk::Size, cell.y,
                                        cell.z - chunkZ * ed::Chunk::Size, ed::Block::Air);
                touch({chunkX, chunkZ});
                touch({chunkX - 1, chunkZ});
                touch({chunkX + 1, chunkZ});
                touch({chunkX, chunkZ - 1});
                touch({chunkX, chunkZ + 1});
            }
        }
    }
    bool ok = true;
    for (const ChunkPosition& position : touched) ok = rebuildChunk(chunks, position.x, position.z) && ok;
    return ok;
}

// Crystal blast: removes end stone around the centre with a ragged edge.
// Obsidian and bedrock survive, like in the real game.
bool explodeAt(ChunkMap& chunks, ed::Vec3 center, float radius) {
    const int minX = static_cast<int>(std::floor(center.x - radius));
    const int maxX = static_cast<int>(std::floor(center.x + radius));
    const int minY = static_cast<int>(std::floor(center.y - radius));
    const int maxY = static_cast<int>(std::floor(center.y + radius));
    const int minZ = static_cast<int>(std::floor(center.z - radius));
    const int maxZ = static_cast<int>(std::floor(center.z + radius));
    std::vector<BlockTarget> removed;
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                const float dx = static_cast<float>(x) + 0.5f - center.x;
                const float dy = static_cast<float>(y) + 0.5f - center.y;
                const float dz = static_cast<float>(z) + 0.5f - center.z;
                const float jitter = 0.7f + 0.3f * hash01(
                    static_cast<std::uint32_t>(x) * 73856093U
                    ^ static_cast<std::uint32_t>(y) * 19349663U
                    ^ static_cast<std::uint32_t>(z) * 83492791U);
                const float reach = radius * jitter;
                if (dx * dx + dy * dy + dz * dz > reach * reach) continue;
                if (blockAt(chunks, x, y, z) != ed::Block::EndStone) continue;
                const int chunkX = floorDivide(x, ed::Chunk::Size);
                const int chunkZ = floorDivide(z, ed::Chunk::Size);
                const auto found = chunks.find({chunkX, chunkZ});
                if (found == chunks.end()) continue;
                found->second.data->set(x - chunkX * ed::Chunk::Size, y,
                                        z - chunkZ * ed::Chunk::Size, ed::Block::Air);
                removed.push_back({x, y, z});
            }
        }
    }
    // Chorus plants that lost their ground fall apart.
    bool ok = collapseUnsupportedChorus(chunks, removed);
    for (int cz = floorDivide(minZ - 1, ed::Chunk::Size);
         cz <= floorDivide(maxZ + 1, ed::Chunk::Size); ++cz) {
        for (int cx = floorDivide(minX - 1, ed::Chunk::Size);
             cx <= floorDivide(maxX + 1, ed::Chunk::Size); ++cx) {
            ok = rebuildChunk(chunks, cx, cz) && ok;
        }
    }
    return ok;
}

void spawnBurst(std::vector<Burst>& bursts, ed::Vec3 center, std::uint32_t seed,
                std::uint32_t count = 60U) {
    for (std::uint32_t i = 0; i < count; ++i) {
        const std::uint32_t h = mixHash(seed * 2654435761U + i * 40503U + 7U);
        const float theta = hash01(h) * 2.0f * Pi;
        const float cosPhi = hash01(h + 1U) * 2.0f - 1.0f;
        const float sinPhi = std::sqrt(std::max(0.0f, 1.0f - cosPhi * cosPhi));
        const float speed = 2.0f + hash01(h + 2U) * 6.0f;
        bursts.push_back({center,
                          ed::Vec3{std::cos(theta) * sinPhi * speed, cosPhi * speed,
                                   std::sin(theta) * sinPhi * speed},
                          0.0f});
    }
}

// The healing beam: two crossed ribbons between a crystal and the dragon,
// with the texture scrolling along them.
void buildBeamVertices(ed::Vec3 from, ed::Vec3 to, float time, std::vector<Vertex>& out) {
    const float dx = to.x - from.x;
    const float dy = to.y - from.y;
    const float dz = to.z - from.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (length < 0.01f) return;
    const ed::Vec3 direction{dx / length, dy / length, dz / length};
    const ed::Vec3 helper = std::fabs(direction.y) > 0.95f ? ed::Vec3{1.0f, 0.0f, 0.0f}
                                                          : ed::Vec3{0.0f, 1.0f, 0.0f};
    ed::Vec3 sideA{direction.y * helper.z - direction.z * helper.y,
                   direction.z * helper.x - direction.x * helper.z,
                   direction.x * helper.y - direction.y * helper.x};
    const float sideLength = std::sqrt(sideA.x * sideA.x + sideA.y * sideA.y + sideA.z * sideA.z);
    sideA = ed::Vec3{sideA.x / sideLength, sideA.y / sideLength, sideA.z / sideLength};
    const ed::Vec3 sideB{direction.y * sideA.z - direction.z * sideA.y,
                         direction.z * sideA.x - direction.x * sideA.z,
                         direction.x * sideA.y - direction.y * sideA.x};
    constexpr float HalfWidth = 0.3f;
    const float v0 = -time * 1.2f;
    const float v1 = v0 + length / 8.0f;
    for (const ed::Vec3& side : {sideA, sideB}) {
        const ed::Vec3 corners[4] = {
            {from.x + side.x * HalfWidth, from.y + side.y * HalfWidth, from.z + side.z * HalfWidth},
            {from.x - side.x * HalfWidth, from.y - side.y * HalfWidth, from.z - side.z * HalfWidth},
            {to.x - side.x * HalfWidth, to.y - side.y * HalfWidth, to.z - side.z * HalfWidth},
            {to.x + side.x * HalfWidth, to.y + side.y * HalfWidth, to.z + side.z * HalfWidth}};
        const float us[4] = {0.0f, 1.0f, 1.0f, 0.0f};
        const float vs[4] = {v0, v0, v1, v1};
        for (int index : VertexOrder) {
            out.push_back({corners[index].x, corners[index].y, corners[index].z,
                           us[index], vs[index], 1.0f, 0.55f, 1.0f});
        }
    }
}

// Same, showing the texture area u0,v0 .. u1,v1.
void appendRectUv(std::vector<Vertex>& out, float left, float bottom, float right, float top,
                  float u0, float v0, float u1, float v1) {
    const float xs[4] = {left, right, right, left};
    const float ys[4] = {bottom, bottom, top, top};
    const float us[4] = {u0, u1, u1, u0};
    const float vs[4] = {v1, v1, v0, v0};
    for (int index : VertexOrder) {
        out.push_back({xs[index], ys[index], 0.0f, us[index], vs[index], 1.0f, 1.0f, 1.0f});
    }
}

// A flat rectangle in screen space (-1..1), used by the boss health bar.
void appendRect(std::vector<Vertex>& out, float left, float bottom, float right, float top,
                float r, float g, float b) {
    const float xs[4] = {left, right, right, left};
    const float ys[4] = {bottom, bottom, top, top};
    for (int index : VertexOrder) {
        out.push_back({xs[index], ys[index], 0.0f, 0.0f, 0.0f, r, g, b});
    }
}

// Right and up vectors that make a flat sprite face the camera.
void billboardAxes(ed::Vec3 forward, ed::Vec3& right, ed::Vec3& up) {
    const float horizontal = std::sqrt(forward.x * forward.x + forward.z * forward.z);
    right = horizontal < 0.0001f ? ed::Vec3{1.0f, 0.0f, 0.0f}
                                 : ed::Vec3{-forward.z / horizontal, 0.0f, forward.x / horizontal};
    up = ed::Vec3{right.y * forward.z - right.z * forward.y,
                  right.z * forward.x - right.x * forward.z,
                  right.x * forward.y - right.y * forward.x};
}

// A camera-facing square of half-size `half` around `centre`, showing the
// texture area u0,v0 .. u1,v1.
void appendBillboard(std::vector<Vertex>& out, ed::Vec3 centre, ed::Vec3 right, ed::Vec3 up,
                     float half, float u0, float v0, float u1, float v1,
                     float r, float g, float b) {
    const ed::Vec3 corners[4] = {
        {centre.x - (right.x + up.x) * half, centre.y - (right.y + up.y) * half,
         centre.z - (right.z + up.z) * half},
        {centre.x + (right.x - up.x) * half, centre.y + (right.y - up.y) * half,
         centre.z + (right.z - up.z) * half},
        {centre.x + (right.x + up.x) * half, centre.y + (right.y + up.y) * half,
         centre.z + (right.z + up.z) * half},
        {centre.x - (right.x - up.x) * half, centre.y - (right.y - up.y) * half,
         centre.z - (right.z - up.z) * half}};
    const float us[4] = {u0, u1, u1, u0};
    const float vs[4] = {v1, v1, v0, v0};
    for (int index : VertexOrder) {
        out.push_back({corners[index].x, corners[index].y, corners[index].z,
                       us[index], vs[index], r, g, b});
    }
}

// Opens a gateway: its bedrock frame and portal block go into the chunks that
// are loaded (the others get them when they are generated).
bool placeGatewayStructures(ChunkMap& chunks, int index, std::uint64_t seed) {
    std::vector<ChunkPosition> touched;
    const auto touch = [&touched](ChunkPosition position) {
        for (const ChunkPosition& known : touched) {
            if (known == position) return;
        }
        touched.push_back(position);
    };
    const ed::GatewayInfo gateways[2] = {ed::World::gatewayMain(index),
                                         ed::World::gatewayExit(index, seed)};
    for (const ed::GatewayInfo& gateway : gateways) {
        for (const ed::GatewayBlock& entry : ed::World::gatewayBlocks(gateway)) {
            const int chunkX = floorDivide(entry.x, ed::Chunk::Size);
            const int chunkZ = floorDivide(entry.z, ed::Chunk::Size);
            const auto found = chunks.find({chunkX, chunkZ});
            if (found == chunks.end()) continue;
            found->second.data->set(entry.x - chunkX * ed::Chunk::Size, entry.y,
                                    entry.z - chunkZ * ed::Chunk::Size, entry.block);
            touch({chunkX, chunkZ});
            touch({chunkX - 1, chunkZ});
            touch({chunkX + 1, chunkZ});
            touch({chunkX, chunkZ - 1});
            touch({chunkX, chunkZ + 1});
        }
    }
    bool ok = true;
    for (const ChunkPosition& position : touched) ok = rebuildChunk(chunks, position.x, position.z) && ok;
    return ok;
}

// The portal block of a gateway: a slightly larger translucent cube that pulses.
void appendGatewayCube(std::vector<Vertex>& out, const ed::GatewayInfo& gate, float time) {
    const float pulse = 0.75f + 0.25f * std::sin(time * 2.0f + static_cast<float>(gate.x) * 0.3f);
    constexpr float Grow = 0.002f;
    for (int face = 0; face < 6; ++face) {
        for (int index : VertexOrder) {
            out.push_back({static_cast<float>(gate.x) - Grow + FaceCorners[face][index][0] * (1.0f + 2.0f * Grow),
                           static_cast<float>(gate.y) - Grow + FaceCorners[face][index][1] * (1.0f + 2.0f * Grow),
                           static_cast<float>(gate.z) - Grow + FaceCorners[face][index][2] * (1.0f + 2.0f * Grow),
                           0.8f, 0.0f, 0.1f + 0.35f * pulse, 0.12f * pulse, 0.3f + 0.6f * pulse});
        }
    }
}

// The beam of light rising from a gateway: two crossed ribbons, brightest at the
// bottom. The first coordinate of each vertex carries its opacity.
void appendGatewayBeam(std::vector<Vertex>& out, const ed::GatewayInfo& gate, float time) {
    const float centreX = static_cast<float>(gate.x) + 0.5f;
    const float centreZ = static_cast<float>(gate.z) + 0.5f;
    const float bottom = static_cast<float>(gate.y) + 3.0f;
    const float top = bottom + 280.0f;
    const float half = 0.28f + 0.04f * std::sin(time * 3.0f + static_cast<float>(gate.x));
    for (int plane = 0; plane < 2; ++plane) {
        const float ax = plane == 0 ? half : 0.0f;
        const float az = plane == 0 ? 0.0f : half;
        const float xs[4] = {centreX - ax, centreX + ax, centreX + ax, centreX - ax};
        const float zs[4] = {centreZ - az, centreZ + az, centreZ + az, centreZ - az};
        const float ys[4] = {bottom, bottom, top, top};
        const float alphas[4] = {0.6f, 0.6f, 0.2f, 0.2f};
        for (int index : VertexOrder) {
            out.push_back({xs[index], ys[index], zs[index], alphas[index], 0.0f, 0.85f, 0.55f, 1.0f});
        }
    }
}

// The gateway beam like the beacon's: a square column of the given radius whose
// texture scrolls upwards. (The caller tints it purple.)
void appendGatewayPrism(std::vector<Vertex>& out, const ed::GatewayInfo& gate, float time,
                        float radius, float r, float g, float b) {
    const float centreX = static_cast<float>(gate.x) + 0.5f;
    const float centreZ = static_cast<float>(gate.z) + 0.5f;
    const float bottom = static_cast<float>(gate.y) + 3.0f;
    const float height = 280.0f;
    const float scroll = time * 2.0f - std::floor(time * 2.0f);
    const float v0 = -scroll;
    const float v1 = v0 + height * 1.667f;
    const float cornersX[4] = {centreX - radius, centreX + radius, centreX + radius, centreX - radius};
    const float cornersZ[4] = {centreZ - radius, centreZ - radius, centreZ + radius, centreZ + radius};
    for (int side = 0; side < 4; ++side) {
        const int next = (side + 1) % 4;
        const float xs[4] = {cornersX[side], cornersX[next], cornersX[next], cornersX[side]};
        const float zs[4] = {cornersZ[side], cornersZ[next], cornersZ[next], cornersZ[side]};
        const float ys[4] = {bottom, bottom, bottom + height, bottom + height};
        const float us[4] = {0.0f, 1.0f, 1.0f, 0.0f};
        const float vs[4] = {v0, v0, v1, v1};
        for (int index : VertexOrder) {
            out.push_back({xs[index], ys[index], zs[index], us[index], vs[index], r, g, b});
        }
    }
}

void buildBurstVertices(const std::vector<Burst>& bursts, ed::Vec3 forward,
                        std::vector<Vertex>& out) {
    const float horizontal = std::sqrt(forward.x * forward.x + forward.z * forward.z);
    const ed::Vec3 right = horizontal < 0.0001f
        ? ed::Vec3{1.0f, 0.0f, 0.0f}
        : ed::Vec3{-forward.z / horizontal, 0.0f, forward.x / horizontal};
    const ed::Vec3 up{right.y * forward.z - right.z * forward.y,
                      right.z * forward.x - right.x * forward.z,
                      right.x * forward.y - right.y * forward.x};
    for (const Burst& burst : bursts) {
        const float life = burst.age / BurstLife;
        const float size = 0.3f * (1.0f - life);
        const ed::Vec3 tint{1.0f - 0.4f * life, 0.65f - 0.35f * life, 0.2f + 0.2f * life};
        const ed::Vec3 corners[4] = {
            {burst.position.x - right.x * size - up.x * size,
             burst.position.y - right.y * size - up.y * size,
             burst.position.z - right.z * size - up.z * size},
            {burst.position.x - right.x * size + up.x * size,
             burst.position.y - right.y * size + up.y * size,
             burst.position.z - right.z * size + up.z * size},
            {burst.position.x + right.x * size + up.x * size,
             burst.position.y + right.y * size + up.y * size,
             burst.position.z + right.z * size + up.z * size},
            {burst.position.x + right.x * size - up.x * size,
             burst.position.y + right.y * size - up.y * size,
             burst.position.z + right.z * size - up.z * size},
        };
        for (int index : VertexOrder) {
            out.push_back({corners[index].x, corners[index].y, corners[index].z,
                           0.0f, 0.0f, tint.x, tint.y, tint.z});
        }
    }
}

}

int main() {
    if (glfwInit() != GLFW_TRUE) {
        std::cerr << "Could not initialize GLFW\n";
        return 1;
    }
    glfwWindowHint(GLFW_CONTEXT_VERSION_MAJOR, 3);
    glfwWindowHint(GLFW_CONTEXT_VERSION_MINOR, 3);
    glfwWindowHint(GLFW_OPENGL_PROFILE, GLFW_OPENGL_CORE_PROFILE);
    GLFWwindow* window = glfwCreateWindow(1100, 700, "Mini Voxel - The End", nullptr, nullptr);
    if (window == nullptr) {
        std::cerr << "Could not create the End window\n";
        glfwTerminate();
        return 1;
    }
    glfwMakeContextCurrent(window);
    glfwSwapInterval(1);
    if (glewInit() != GLEW_OK) {
        std::cerr << "Could not initialize GLEW\n";
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    glGetError();
    glEnable(GL_DEPTH_TEST);
    glDisable(GL_CULL_FACE);

    constexpr const char* vertexShader = R"(#version 330 core
layout(location=0) in vec3 position;
layout(location=1) in vec2 uv;
layout(location=2) in vec3 tint;
uniform mat4 projection;
uniform mat4 view;
out vec2 textureUv;
out vec3 vertexTint;
out float fogDistance;
void main() {
    textureUv = uv;
    vertexTint = tint;
    vec4 viewPosition = view * vec4(position, 1.0);
    fogDistance = length(viewPosition.xyz);
    gl_Position = projection * viewPosition;
})";
    constexpr const char* fragmentShader = R"(#version 330 core
in vec2 textureUv;
in vec3 vertexTint;
in float fogDistance;
uniform vec3 fogColor;
uniform float fogStart;
uniform float fogEnd;
uniform sampler2D atlas;
uniform sampler2D mask;      // dragon_exploding.png: its alpha is a dissolve pattern
uniform float dissolve;      // 0 = solid ... 1 = everything gone
uniform float alphaScale;    // makes textured beams fainter (mode 4)
uniform int useTexture;
out vec4 color;
void main() {
    vec4 texel = (useTexture == 1 || useTexture == 4) ? texture(atlas, textureUv) : vec4(1.0);
    if (dissolve > 0.0 && texture(mask, textureUv).a < dissolve) discard;
    float fogAmount = clamp((fogDistance - fogStart) / max(fogEnd - fogStart, 0.001),
                            0.0, 1.0);
    if (useTexture == 4) {
        // Textured beams (gateway): the texture tinted, not faded by the fog.
        color = vec4(texel.rgb * vertexTint, texel.a * alphaScale);
        return;
    }
    if (useTexture == 3) {
        // Gateway beams: like the rays, but never faded by the fog, so they show from far away.
        color = vec4(vertexTint, textureUv.x);
        return;
    }
    if (useTexture == 2) {
        // Light rays: the colour is the tint, the u coordinate carries the opacity.
        color = vec4(vertexTint * (1.0 - fogAmount), textureUv.x);
        return;
    }
    color = vec4(mix(texel.rgb * vertexTint, fogColor, fogAmount), texel.a);
})";
    const GLuint program = createProgram(vertexShader, fragmentShader);
    if (program == 0) {
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }
    const GLuint atlas = loadTextureAtlas(END_ATLAS_PATH);
    if (atlas == 0) {
        glDeleteProgram(program);
        glfwDestroyWindow(window);
        glfwTerminate();
        return 1;
    }

    // Crystal skin (optional): without it the crystals are drawn in plain colours.
    const GLuint crystalTexture = ed::loadPngTexture(END_CRYSTAL_TEXTURE_PATH);
    if (crystalTexture == 0) {
        std::cerr << "End crystals will be drawn without a texture\n";
    }

    // Dragon skin, glowing eyes and healing beam (all optional).
    const std::string dragonDirectory = END_DRAGON_TEXTURE_DIR;
    const GLuint dragonTexture = ed::loadPngTexture((dragonDirectory + "/dragon.png").c_str());
    const GLuint dragonEyesTexture =
        dragonTexture != 0 ? ed::loadPngTexture((dragonDirectory + "/dragon_eyes.png").c_str(), false) : 0;
    const GLuint beamTexture = ed::loadPngTexture(END_CRYSTAL_BEAM_TEXTURE_PATH, true);
    const GLuint gatewayBeamTexture = ed::loadPngTexture(END_GATEWAY_BEAM_TEXTURE_PATH, true);
    // The bitmap font for on-screen text (ascii.png).
    ed::BitmapFont font;
    GLuint fontTexture = 0;
    {
        std::vector<unsigned char> fontPixels;
        int fontWidth = 0;
        int fontHeight = 0;
        if (ed::readPngRgba(END_FONT_PATH, fontPixels, fontWidth, fontHeight)) {
            if (font.build(fontPixels, fontWidth, fontHeight)) {
                fontTexture = ed::createTextureRgba(fontPixels.data(), fontWidth, fontHeight);
            } else {
                std::cerr << "ascii.png must be a square sheet of 16x16 glyph cells\n";
            }
        } else {
            std::cerr << "There will be no text on screen without ascii.png\n";
        }
    }
    // The boss health bar: background and progress strip (sizes are read from the pictures).
    int barWidth = 0;
    int barHeight = 0;
    const std::string barDirectory = END_BOSS_BAR_DIR;
    const GLuint barBackgroundTexture =
        ed::loadPngTexture((barDirectory + "/purple_background.png").c_str(), false, &barWidth, &barHeight);
    const GLuint barProgressTexture =
        ed::loadPngTexture((barDirectory + "/purple_progress.png").c_str());
    const GLuint dragonExplodingTexture =
        dragonTexture != 0 ? ed::loadPngTexture((dragonDirectory + "/dragon_exploding.png").c_str()) : 0;
    // Fireball sprite, and the eight breath-cloud frames (generic_0 .. generic_7).
    const GLuint fireballTexture =
        ed::loadPngTexture((dragonDirectory + "/dragon_fireball.png").c_str());
    std::vector<std::string> breathPaths;
    for (int i = 0; i < ed::BreathFrames; ++i) {
        breathPaths.push_back(dragonDirectory + "/generic_" + std::to_string(i) + ".png");
    }
    const GLuint breathTexture = ed::loadPngStrip(breathPaths);
    // Enderman skin and glowing eyes (optional).
    const std::string endermanDirectory = END_ENDERMAN_TEXTURE_DIR;
    const GLuint endermanTexture =
        ed::loadPngTexture((endermanDirectory + "/enderman.png").c_str());
    const GLuint endermanEyesTexture =
        endermanTexture != 0 ? ed::loadPngTexture((endermanDirectory + "/enderman_eyes.png").c_str()) : 0;
    if (endermanTexture == 0) {
        std::cerr << "Endermen will be drawn without a texture\n";
    }
    if (dragonTexture == 0) {
        std::cerr << "The Ender Dragon will be drawn without a texture\n";
    } else {
        std::cout << (dragonExplodingTexture != 0
                          ? "Dragon death effect: dragon_exploding.png loaded\n"
                          : "Dragon death effect: dragon_exploding.png NOT loaded (no dissolve)\n");
    }

    // Sounds (optional): MINI_VOXEL_MASTER_VOLUME=0..1 sets the volume.
    float masterVolume = 0.35f;
    if (const char* volumeText = std::getenv("MINI_VOXEL_MASTER_VOLUME")) {
        char* volumeEnd = nullptr;
        const float parsedVolume = std::strtof(volumeText, &volumeEnd);
        if (volumeEnd != volumeText && *volumeEnd == '\0' && std::isfinite(parsedVolume)) {
            masterVolume = std::clamp(parsedVolume, 0.0f, 1.0f);
        }
    }
    ed::SoundPlayer sounds;
    sounds.initialize(END_AUDIO_DIR, masterVolume);

    Application application;
    glfwSetWindowUserPointer(window, &application);
    glfwSetCursorPosCallback(window, mouseCallback);
    glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_DISABLED);

    constexpr std::uint64_t Seed = 937;
    const ed::SpawnPoint spawn = ed::World::findSpawnPoint(Seed);
    const ed::Vec3 spawnPosition{static_cast<float>(spawn.x) + 0.5f,
                                 static_cast<float>(spawn.y) + 0.02f,
                                 static_cast<float>(spawn.z) + 0.5f};
    ed::Player player(spawnPosition);
    ChunkMap chunks;
    int lastChunkX = std::numeric_limits<int>::max();
    int lastChunkZ = std::numeric_limits<int>::max();
    GLuint playerVao = 0;
    GLuint playerVbo = 0;
    RenderChunk crackMesh;
    std::vector<Vertex> playerVertices;
    const ed::FogColor sky = ed::World::skyColor();
    bool failed = false;
    int displayedCrackStage = -1;
    BlockTarget displayedCrackTarget{};
    bool hasDisplayedCrackTarget = false;
    double previousTime = glfwGetTime();

    std::vector<Crystal> crystals;
    for (const ed::Pillar& tower : ed::World::pillars()) {
        crystals.push_back(Crystal{static_cast<float>(tower.x) + 0.5f,
                                   static_cast<float>(tower.crystalY()),
                                   static_cast<float>(tower.z) + 0.5f, true});
    }
    std::vector<Burst> bursts;
    std::vector<Vertex> crystalOpaqueVertices;
    std::vector<Vertex> crystalGlassVertices;
    std::vector<Vertex> burstVertices;
    RenderChunk crystalOpaqueMesh;
    RenderChunk crystalGlassMesh;
    RenderChunk burstMesh;
    bool previousBreakButtonDown = false;
    std::uint32_t explosionCounter = 0;

    // Gateways: none until the dragon dies. END_GATEWAYS=1 opens all twenty at once.
    int gatewaysOpen = std::getenv("END_GATEWAYS") != nullptr ? ed::World::GatewayCount : 0;
    float gatewayCooldown = 0.0f;
    bool flying = false;
    bool flyKeyDown = false;
    std::vector<ed::GatewayInfo> ringGateways;
    std::vector<ed::GatewayInfo> islandGateways;
    for (int i = 0; i < ed::World::GatewayCount; ++i) {
        ringGateways.push_back(ed::World::gatewayMain(i));
        islandGateways.push_back(ed::World::gatewayExit(i, Seed));
    }
    std::vector<Vertex> gatewayCubeVertices;
    std::vector<Vertex> gatewayBeamVertices;
    std::vector<Vertex> gatewayGlowVertices;
    RenderChunk gatewayCubeMesh;
    RenderChunk gatewayBeamMesh;
    RenderChunk gatewayGlowMesh;
    if (gatewaysOpen > 0) {
        std::cout << "END_GATEWAYS: all gateways are open (press F to fly up to one)\n";
    }

    ed::EntityManager entities;
    ed::EnderDragon* dragon =
        &entities.spawn<ed::EnderDragon>(ed::Vec3{50.0f, 95.0f, 0.0f}, Seed);

    // A few endermen strolling about the island.
    for (int i = 0; i < 4; ++i) {
        const float angle = 0.9f + static_cast<float>(i) * 1.7f;
        const float radius = 20.0f + static_cast<float>(i) * 5.0f;
        const int x = static_cast<int>(std::lround(std::cos(angle) * radius));
        const int z = static_cast<int>(std::lround(std::sin(angle) * radius));
        const int surface = ed::World::surfaceHeightAt(x, z, Seed);
        if (surface < 0) continue;
        entities.spawn<ed::Enderman>(
            ed::Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface) + 1.0f,
                     static_cast<float>(z) + 0.5f},
            Seed + 31U * static_cast<std::uint64_t>(i) + 1U);
    }
    std::vector<Vertex> dragonVertices;
    std::vector<Vertex> beamVertices;
    std::vector<Vertex> hudVertices;
    RenderChunk dragonMesh;
    RenderChunk rayMesh;
    RenderChunk fireballMesh;
    RenderChunk endermanMesh;
    std::vector<Vertex> endermanVertices;
    RenderChunk puffMesh;
    std::vector<Vertex> fireballVertices;
    std::vector<Vertex> puffVertices;
    std::vector<Vertex> rayVertices;
    RenderChunk beamMesh;
    RenderChunk hudMesh;
    float dragonFlapCycles = 0.0f;
    float dragonGrowlTimer = 6.0f;
    ed::DragonPhase dragonPreviousPhase = ed::DragonPhase::Circling;
    bool dragonDeathStarted = false;

    // END_DEMO=1: after 5 s every crystal blows up, the dragon drops to half
    // health, lands on the podium next to you and dies. Handy to see the whole
    // fight without being able to reach the towers.
    const bool demoMode = std::getenv("END_DEMO") != nullptr;
    float demoTime = 0.0f;
    float demoPerchedTime = 0.0f;
    int demoStage = 0;
    // END_FIREBALL=1: a fireball lands near you every 4 seconds, to look at it.
    const bool fireballDemo = std::getenv("END_FIREBALL") != nullptr;
    float fireballDemoTimer = 2.0f;
    if (demoMode) {
        std::cout << "END_DEMO: in 5 seconds the crystals explode, then the dragon lands and dies\n";
    }

    while (glfwWindowShouldClose(window) == GLFW_FALSE) {
        glfwPollEvents();
        if (glfwGetKey(window, GLFW_KEY_ESCAPE) == GLFW_PRESS) {
            glfwSetWindowShouldClose(window, GLFW_TRUE);
        }
        const bool thirdPersonToggle = glfwGetKey(window, GLFW_KEY_F5) == GLFW_PRESS;
        if (thirdPersonToggle && !application.thirdPersonToggleDown) {
            application.firstPerson = !application.firstPerson;
        }
        application.thirdPersonToggleDown = thirdPersonToggle;
        const bool flyKey = glfwGetKey(window, GLFW_KEY_F) == GLFW_PRESS;
        if (flyKey && !flyKeyDown) {
            flying = !flying;
            std::cout << (flying ? "Flying on: Space up, Ctrl down, Shift faster\n" : "Flying off\n");
        }
        flyKeyDown = flyKey;
        const double currentTime = glfwGetTime();
        const float deltaTime = static_cast<float>(
            std::clamp(currentTime - previousTime, 0.0, 0.05));
        previousTime = currentTime;

        // Stream chunks around the player: keep the ones still in range,
        // drop the far ones, generate the missing ones.
        const ed::Vec3 position = player.position();
        const int centerX = floorDivide(static_cast<int>(std::floor(position.x)),
                                        ed::Chunk::Size);
        const int centerZ = floorDivide(static_cast<int>(std::floor(position.z)),
                                        ed::Chunk::Size);
        if (centerX != lastChunkX || centerZ != lastChunkZ) {
            for (auto it = chunks.begin(); it != chunks.end();) {
                if (std::abs(it->first.x - centerX) > ViewDistanceChunks
                    || std::abs(it->first.z - centerZ) > ViewDistanceChunks) {
                    destroyMesh(it->second);
                    it = chunks.erase(it);
                } else {
                    ++it;
                }
            }
            for (int z = centerZ - ViewDistanceChunks; z <= centerZ + ViewDistanceChunks; ++z) {
                for (int x = centerX - ViewDistanceChunks; x <= centerX + ViewDistanceChunks; ++x) {
                    if (chunks.find({x, z}) != chunks.end()) continue;
                    RenderChunk chunk;
                    chunk.data = std::make_unique<ed::Chunk>(x, z);
                    ed::World::generateChunkData(*chunk.data, Seed, gatewaysOpen);
                    chunks.emplace(ChunkPosition{x, z}, std::move(chunk));
                }
            }
            for (auto& entry : chunks) {
                if (!uploadChunk(entry.second,
                                 buildChunkVertices(chunks, entry.first.x, entry.first.z))) {
                    std::cerr << "Could not upload End chunk mesh\n";
                    failed = true;
                    break;
                }
            }
            lastChunkX = centerX;
            lastChunkZ = centerZ;
        }
        if (failed) break;

        ed::PlayerInput input;
        input.forward = (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS ? 1.0f : 0.0f)
            - (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS ? 1.0f : 0.0f);
        input.sideways = (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS ? 1.0f : 0.0f)
            - (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS ? 1.0f : 0.0f);
        input.jump = glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS;
        input.sprint = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
        const auto solidAt = [&](int x, int y, int z) {
            const int chunkX = floorDivide(x, ed::Chunk::Size);
            const int chunkZ = floorDivide(z, ed::Chunk::Size);
            if (chunks.find({chunkX, chunkZ}) == chunks.end()) return true;
            return ed::isSolidBlock(blockAt(chunks, x, y, z));
        };
        if (flying) {
            // Creative-style flight: no gravity, one axis at a time so it slides along walls.
            const float yawRadians = application.yaw * Pi / 180.0f;
            const float flySpeed = input.sprint ? 30.0f : 12.0f;
            float wishX = std::cos(yawRadians) * input.forward - std::sin(yawRadians) * input.sideways;
            float wishZ = std::sin(yawRadians) * input.forward + std::cos(yawRadians) * input.sideways;
            const float wishLength = std::sqrt(wishX * wishX + wishZ * wishZ);
            if (wishLength > 1.0f) {
                wishX /= wishLength;
                wishZ /= wishLength;
            }
            const float rise = (input.jump ? 1.0f : 0.0f)
                - (glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS ? 1.0f : 0.0f);
            ed::Vec3 at = player.position();
            const float moves[3] = {wishX * flySpeed * deltaTime, rise * flySpeed * deltaTime,
                                    wishZ * flySpeed * deltaTime};
            for (int axis = 0; axis < 3; ++axis) {
                ed::Vec3 next = at;
                if (axis == 0) next.x += moves[0];
                else if (axis == 1) next.y += moves[1];
                else next.z += moves[2];
                if (ed::boxFree(next, ed::Player::Width, ed::Player::Height, solidAt)) at = next;
            }
            player.teleport(at);
        } else {
            player.update(input, deltaTime, application.yaw, solidAt, false);
        }
        if (player.position().y < VoidRespawnY) player.teleport(spawnPosition);

        // Stepping into a gateway's portal block takes you to the other end.
        gatewayCooldown = std::max(0.0f, gatewayCooldown - deltaTime);
        if (gatewayCooldown <= 0.0f && gatewaysOpen > 0) {
            const ed::Vec3 body = player.position();
            const int cellX = static_cast<int>(std::floor(body.x));
            const int cellY = static_cast<int>(std::floor(body.y + 0.9f));
            const int cellZ = static_cast<int>(std::floor(body.z));
            const int open = std::min(gatewaysOpen, ed::World::GatewayCount);
            for (int i = 0; i < open; ++i) {
                const ed::GatewayInfo& ringGate = ringGateways[static_cast<std::size_t>(i)];
                const ed::GatewayInfo& islandGate = islandGateways[static_cast<std::size_t>(i)];
                const bool inRing = ringGate.x == cellX && ringGate.z == cellZ
                    && (cellY == ringGate.y || cellY == ringGate.y + 1);
                const bool inIsland = islandGate.x == cellX && islandGate.z == cellZ
                    && (cellY == islandGate.y || cellY == islandGate.y + 1);
                if (!inRing && !inIsland) continue;
                const ed::SpawnPoint landing = inRing ? ed::World::gatewayLanding(i, Seed)
                                                      : ed::World::gatewayReturn(i);
                player.teleport(ed::Vec3{static_cast<float>(landing.x) + 0.5f,
                                         static_cast<float>(landing.y),
                                         static_cast<float>(landing.z) + 0.5f});
                gatewayCooldown = 2.0f;
                application.breakProgress = 0.0f;
                application.hasBreakTarget = false;
                std::cout << (inRing ? "Through the gateway: an island far out in the void\n"
                                     : "Back through the gateway\n");
                break;
            }
        }

        const ed::Vec3 feet = player.position();
        const float yawRadians = application.yaw * Pi / 180.0f;
        const float pitchRadians = application.pitch * Pi / 180.0f;
        const ed::Vec3 viewDirection{
            std::cos(yawRadians) * std::cos(pitchRadians),
            std::sin(pitchRadians),
            std::sin(yawRadians) * std::cos(pitchRadians)
        };
        ed::Vec3 eye{feet.x, feet.y + ed::Player::EyeHeight, feet.z};
        if (demoMode && dragon != nullptr) {
            demoTime += deltaTime;
            if (demoStage == 0 && demoTime >= 5.0f) {
                demoStage = 1;
                for (Crystal& crystal : crystals) {
                    if (!crystal.alive) continue;
                    crystal.alive = false;
                    spawnBurst(bursts, ed::Vec3{crystal.x, crystal.y + 1.0f, crystal.z},
                               ++explosionCounter);
                    sounds.play(ed::Sound::CrystalExplosion, 0.5f);
                }
                dragon->debugSetHealth(ed::EnderDragon::MaxHealth * 0.5f);
                dragon->debugLandNow();
            } else if (demoStage == 1) {
                if (dragon->phase() == ed::DragonPhase::Perched) demoPerchedTime += deltaTime;
                if (demoPerchedTime >= 3.0f || demoTime >= 50.0f) {
                    demoStage = 2;
                    dragon->debugSetHealth(0.0f);
                }
            }
        }

        if (fireballDemo) {
            fireballDemoTimer -= deltaTime;
            if (fireballDemoTimer <= 0.0f) {
                fireballDemoTimer = 4.0f;
                entities.spawn<ed::DragonFireball>(
                    ed::Vec3{feet.x + 28.0f, feet.y + 26.0f, feet.z + 14.0f},
                    ed::Vec3{feet.x + 7.0f, feet.y - 0.5f, feet.z + 3.0f});
            }
        }

        // The creatures think: the dragon looks at the player and the crystals.
        ed::EntityContext context;
        context.playerPosition = ed::Vec3{feet.x, feet.y + 1.0f, feet.z};
        context.islandCentre = ed::Vec3{0.0f, 0.0f, 0.0f};
        context.isSolid = solidAt;
        context.playerEye = eye;
        context.playerLook = viewDirection;
        context.perchPoint = ed::Vec3{0.0f, static_cast<float>(ed::World::IslandTop) + 4.6f, 0.0f};
        std::vector<std::size_t> crystalOfContext;
        for (std::size_t i = 0; i < crystals.size(); ++i) {
            if (!crystals[i].alive) continue;
            context.crystalPositions.push_back(
                ed::Vec3{crystals[i].x, crystals[i].y + 1.7f, crystals[i].z});
            crystalOfContext.push_back(i);
        }
        entities.update(deltaTime, context);

        // A fireball landing: a thud, quieter the farther away it is.
        entities.forEach<ed::DragonFireball>([&](ed::DragonFireball& ball) {
            ed::Vec3 landed;
            if (!ball.takeImpact(landed)) return;
            const float away = std::sqrt((landed.x - feet.x) * (landed.x - feet.x)
                                         + (landed.y - feet.y) * (landed.y - feet.y)
                                         + (landed.z - feet.z) * (landed.z - feet.z));
            sounds.play(ed::Sound::CrystalExplosion, std::clamp(0.6f - away / 150.0f, 0.1f, 0.6f));
        });

        // Enderman sounds: quieter the farther away it is.
        entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
            const ed::EndermanEvents ev = man.takeEvents();
            const auto hearingAt = [&](ed::Vec3 spot) {
                const float away = std::sqrt((spot.x - feet.x) * (spot.x - feet.x)
                                             + (spot.y - feet.y) * (spot.y - feet.y)
                                             + (spot.z - feet.z) * (spot.z - feet.z));
                return std::clamp(1.0f - away / 64.0f, 0.0f, 1.0f);
            };
            const float hearing = hearingAt(man.position());
            if (ev.idle) sounds.play(ed::Sound::EndermanIdle, hearing);
            if (ev.stare) sounds.play(ed::Sound::EndermanStare, std::max(0.6f, hearing));
            if (ev.scream) sounds.play(ed::Sound::EndermanScream, hearing);
            if (ev.hurt && !ev.death) sounds.play(ed::Sound::EndermanHit, std::max(0.4f, hearing));
            if (ev.death) sounds.play(ed::Sound::EndermanDeath, std::max(0.5f, hearing));
            if (ev.teleport) {
                sounds.play(ed::Sound::EndermanPortal, hearingAt(ev.from));
                sounds.play(ed::Sound::EndermanPortal, hearingAt(ev.to));
            }
        });

        // Dragon sounds: wings once per flap, growls when it attacks or lands and
        // now and then, a cry when it dies. Quieter the farther away it is.
        if (dragon != nullptr) {
            const ed::Vec3 at = dragon->position();
            const float away = std::sqrt((at.x - feet.x) * (at.x - feet.x)
                                         + (at.y - feet.y) * (at.y - feet.y)
                                         + (at.z - feet.z) * (at.z - feet.z));
            const float hearing = std::clamp(1.0f - away / 140.0f, 0.0f, 1.0f);
            const float cycles = std::floor(dragon->flapPhase() / (2.0f * Pi));
            if (cycles > dragonFlapCycles) sounds.play(ed::Sound::DragonWings, 0.9f * hearing);
            dragonFlapCycles = cycles;
            const ed::DragonPhase nowPhase = dragon->phase();
            if (nowPhase != dragonPreviousPhase) {
                if (nowPhase == ed::DragonPhase::Charging || nowPhase == ed::DragonPhase::Landing) {
                    sounds.play(ed::Sound::DragonGrowl, hearing);
                }
                dragonPreviousPhase = nowPhase;
            }
            if (dragon->deathAnimating() && !dragonDeathStarted) {
                dragonDeathStarted = true;
                sounds.play(ed::Sound::DragonDeath, 1.0f);
                std::cout << "The Ender Dragon is dying\n";
            }
            if (dragon->takeFireEvent()) sounds.play(ed::Sound::DragonGrowl, std::max(0.4f, hearing));
            dragonGrowlTimer -= deltaTime;
            if (dragonGrowlTimer <= 0.0f) {
                dragonGrowlTimer = 9.0f + 8.0f * hash01(++explosionCounter);
                if (nowPhase != ed::DragonPhase::Dying) {
                    sounds.play(ed::Sound::DragonGrowl, 0.7f * hearing);
                }
            }
        }
        int healingCrystalIndex = -1;
        if (dragon != nullptr && dragon->healingCrystal() >= 0
            && static_cast<std::size_t>(dragon->healingCrystal()) < crystalOfContext.size()) {
            healingCrystalIndex = static_cast<int>(
                crystalOfContext[static_cast<std::size_t>(dragon->healingCrystal())]);
        }
        if (dragon != nullptr && dragon->removable()) {
            std::cout << "The Ender Dragon has been defeated!\n";
            if (gatewaysOpen < 1) {
                gatewaysOpen = 1;
                if (!placeGatewayStructures(chunks, 0, Seed)) {
                    std::cerr << "Could not update the chunks around the gateway\n";
                    failed = true;
                }
                std::cout << "A gateway has opened in the void (press F to fly to it)\n";
            }
            dragon = nullptr;
            entities.removeFinished();
        }
        entities.removeFinished();   // spent fireballs and clouds

        BlockTarget aimedBlock{};
        float blockDistance = 1000.0f;
        bool hasAimedBlock = raycastBlock(chunks, eye, viewDirection, 6.0f, aimedBlock,
                                          blockDistance);
        const bool breakButtonDown =
            glfwGetMouseButton(window, GLFW_MOUSE_BUTTON_LEFT) == GLFW_PRESS;
        const bool clicked = breakButtonDown && !previousBreakButtonDown;
        previousBreakButtonDown = breakButtonDown;

        // A crystal in front of every block is hit instead of the block:
        // one click and it explodes.
        int aimedCrystal = -1;
        float crystalDistance = CrystalReach + 1.0f;
        for (std::size_t i = 0; i < crystals.size(); ++i) {
            if (!crystals[i].alive) continue;
            float hit = 0.0f;
            const ed::Vec3 low{crystals[i].x - 1.0f, crystals[i].y, crystals[i].z - 1.0f};
            const ed::Vec3 high{crystals[i].x + 1.0f, crystals[i].y + 2.0f,
                                crystals[i].z + 1.0f};
            if (rayAabb(eye, viewDirection, low, high, hit) && hit <= CrystalReach
                && hit < crystalDistance) {
                crystalDistance = hit;
                aimedCrystal = static_cast<int>(i);
            }
        }
        if (aimedCrystal >= 0 && crystalDistance < blockDistance) {
            hasAimedBlock = false;
            if (clicked) {
                Crystal& crystal = crystals[static_cast<std::size_t>(aimedCrystal)];
                crystal.alive = false;
                if (dragon != nullptr && aimedCrystal == healingCrystalIndex) {
                    dragon->crystalBlast();
                }
                const ed::Vec3 blast{crystal.x, crystal.y + 1.0f, crystal.z};
                if (!explodeAt(chunks, blast, ExplosionRadius)) {
                    std::cerr << "Could not update End chunks after an explosion\n";
                    failed = true;
                }
                spawnBurst(bursts, blast, ++explosionCounter);
                // One of the explosion sounds, quieter the farther away it is.
                const float dx = blast.x - eye.x;
                const float dy = blast.y - eye.y;
                const float dz = blast.z - eye.z;
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                sounds.play(ed::Sound::CrystalExplosion,
                            std::clamp(1.0f - distance / 60.0f, 0.15f, 1.0f));
            }
        }

        // Endermen: hold the button to hit the one in front of everything else.
        {
            ed::Enderman* aimedMan = nullptr;
            float manDistance = DragonReach + 1.0f;
            entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
                float hit = 0.0f;
                if (man.raycast(eye, viewDirection, DragonReach, hit) && hit < manDistance) {
                    manDistance = hit;
                    aimedMan = &man;
                }
            });
            if (aimedMan != nullptr && manDistance < blockDistance
                && (aimedCrystal < 0 || manDistance < crystalDistance)) {
                hasAimedBlock = false;
                if (breakButtonDown && aimedMan->damage(3.0f)) {
                    const ed::Vec3 spot{eye.x + viewDirection.x * manDistance,
                                        eye.y + viewDirection.y * manDistance,
                                        eye.z + viewDirection.z * manDistance};
                    spawnBurst(bursts, spot, ++explosionCounter, 10U);
                }
            }
        }

        // The dragon: hold the button to hit it while it is in front of everything else.
        if (dragon != nullptr) {
            float dragonDistance = 0.0f;
            bool headHit = false;
            if (dragon->raycast(eye, viewDirection, DragonReach, dragonDistance, headHit)
                && dragonDistance < blockDistance
                && (aimedCrystal < 0 || dragonDistance < crystalDistance)) {
                hasAimedBlock = false;
                if (breakButtonDown && dragon->damage(3.0f, headHit)) {
                    sounds.play(ed::Sound::DragonHit, 1.0f);
                    const ed::Vec3 spot{eye.x + viewDirection.x * dragonDistance,
                                        eye.y + viewDirection.y * dragonDistance,
                                        eye.z + viewDirection.z * dragonDistance};
                    spawnBurst(bursts, spot, ++explosionCounter, 14U);
                }
            }
        }
        float currentBreakDuration = -1.0f;
        if (hasAimedBlock) {
            currentBreakDuration = breakDuration(
                blockAt(chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z));
        }
        if (!breakButtonDown || !hasAimedBlock || currentBreakDuration < 0.0f) {
            application.breakProgress = 0.0f;
            application.hasBreakTarget = false;
        } else {
            if (!application.hasBreakTarget || !(application.breakTarget == aimedBlock)) {
                application.breakTarget = aimedBlock;
                application.breakProgress = 0.0f;
                application.hasBreakTarget = true;
            }
            application.breakProgress += deltaTime;
            if (application.breakProgress >= currentBreakDuration) {
                const int chunkX = floorDivide(aimedBlock.x, ed::Chunk::Size);
                const int chunkZ = floorDivide(aimedBlock.z, ed::Chunk::Size);
                const auto chunkIt = chunks.find({chunkX, chunkZ});
                if (chunkIt != chunks.end()) {
                    const int localX = aimedBlock.x - chunkX * ed::Chunk::Size;
                    const int localZ = aimedBlock.z - chunkZ * ed::Chunk::Size;
                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  ed::Block::Air)) {
                        // Only this chunk and the neighbours it touches change.
                        bool ok = rebuildChunk(chunks, chunkX, chunkZ);
                        if (localX == 0) ok = rebuildChunk(chunks, chunkX - 1, chunkZ) && ok;
                        if (localX == ed::Chunk::Size - 1) ok = rebuildChunk(chunks, chunkX + 1, chunkZ) && ok;
                        if (localZ == 0) ok = rebuildChunk(chunks, chunkX, chunkZ - 1) && ok;
                        if (localZ == ed::Chunk::Size - 1) ok = rebuildChunk(chunks, chunkX, chunkZ + 1) && ok;
                        // Mining the end stone under a chorus plant, or a stem, brings the rest down.
                        ok = collapseUnsupportedChorus(chunks, {aimedBlock}) && ok;
                        if (!ok) {
                            std::cerr << "Could not update End chunk after mining\n";
                            failed = true;
                        }
                    }
                }
                application.breakProgress = 0.0f;
                application.hasBreakTarget = false;
            }
        }
        if (failed) break;

        int crackStage = -1;
        if (application.hasBreakTarget && currentBreakDuration > 0.0f) {
            crackStage = std::clamp(
                static_cast<int>(application.breakProgress / currentBreakDuration * 10.0f),
                0, 9);
        }
        if (crackStage >= 0) {
            if (!hasDisplayedCrackTarget || !(displayedCrackTarget == application.breakTarget)
                || displayedCrackStage != crackStage) {
                if (!uploadChunk(crackMesh,
                                 buildCrackVertices(chunks, application.breakTarget, crackStage))) {
                    std::cerr << "Could not upload End block damage overlay\n";
                    failed = true;
                    break;
                }
                displayedCrackStage = crackStage;
                displayedCrackTarget = application.breakTarget;
                hasDisplayedCrackTarget = true;
            }
        } else {
            displayedCrackStage = -1;
            hasDisplayedCrackTarget = false;
        }

        ed::Vec3 target{
            eye.x + viewDirection.x * 10.0f,
            eye.y + viewDirection.y * 10.0f,
            eye.z + viewDirection.z * 10.0f
        };
        if (!application.firstPerson) {
            const ed::Vec3 focus{feet.x, feet.y + 0.95f, feet.z};
            eye = {
                focus.x - viewDirection.x * 5.2f,
                focus.y - viewDirection.y * 5.2f + 1.1f,
                focus.z - viewDirection.z * 5.2f
            };
            target = focus;
        }
        const Mat4 view = lookAt(eye, target, {0.0f, 1.0f, 0.0f});
        int width = 0;
        int height = 0;
        glfwGetFramebufferSize(window, &width, &height);
        glViewport(0, 0, width, height);
        // The void fades into the sky colour, so far islands dissolve into it.
        const float fogStart = 24.0f;
        const float fogEnd = static_cast<float>(ViewDistanceChunks * 16) - 8.0f;
        glClearColor(sky.r, sky.g, sky.b, 1.0f);
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT);
        glUseProgram(program);
        const Mat4 projection = Mat4::perspective(
            70.0f * Pi / 180.0f,
            height > 0 ? static_cast<float>(width) / static_cast<float>(height) : 1.0f,
            0.05f, 250.0f);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                           view.value.data());
        glUniform1i(glGetUniformLocation(program, "atlas"), 0);
        glUniform1i(glGetUniformLocation(program, "mask"), 1);
        glUniform1f(glGetUniformLocation(program, "alphaScale"), 1.0f);
        glUniform1f(glGetUniformLocation(program, "dissolve"), 0.0f);
        glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
        glUniform3f(glGetUniformLocation(program, "fogColor"), sky.r, sky.g, sky.b);
        glUniform1f(glGetUniformLocation(program, "fogStart"), fogStart);
        glUniform1f(glGetUniformLocation(program, "fogEnd"), fogEnd);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, atlas);
        for (const auto& entry : chunks) {
            glBindVertexArray(entry.second.vao);
            glDrawArrays(GL_TRIANGLES, 0, entry.second.vertexCount);
        }
        if (crackStage >= 0 && crackMesh.vao != 0) {
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(crackMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, crackMesh.vertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // End crystals: opaque parts first, then the glass with blending.
        crystalOpaqueVertices.clear();
        crystalGlassVertices.clear();
        buildCrystalVertices(crystals, static_cast<float>(currentTime),
                             crystalTexture != 0, crystalOpaqueVertices,
                             crystalGlassVertices);
        if (!crystalOpaqueVertices.empty()) {
            if (!uploadChunk(crystalOpaqueMesh, crystalOpaqueVertices)
                || !uploadChunk(crystalGlassMesh, crystalGlassVertices)) {
                std::cerr << "Could not upload End crystal meshes\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"),
                        crystalTexture != 0 ? 1 : 0);
            if (crystalTexture != 0) glBindTexture(GL_TEXTURE_2D, crystalTexture);
            glBindVertexArray(crystalOpaqueMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, crystalOpaqueMesh.vertexCount);
            glEnable(GL_BLEND);
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
            glDepthMask(GL_FALSE);
            glBindVertexArray(crystalGlassMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, crystalGlassMesh.vertexCount);
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // Explosion debris.
        for (Burst& burst : bursts) {
            burst.age += deltaTime;
            burst.velocity.y -= 9.0f * deltaTime;
            burst.position.x += burst.velocity.x * deltaTime;
            burst.position.y += burst.velocity.y * deltaTime;
            burst.position.z += burst.velocity.z * deltaTime;
        }
        bursts.erase(std::remove_if(bursts.begin(), bursts.end(),
                                    [](const Burst& burst) { return burst.age >= BurstLife; }),
                     bursts.end());
        if (!bursts.empty()) {
            burstVertices.clear();
            buildBurstVertices(bursts, viewDirection, burstVertices);
            if (!uploadChunk(burstMesh, burstVertices)) {
                std::cerr << "Could not upload explosion debris\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
            glBindVertexArray(burstMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, burstMesh.vertexCount);
        }

        // The Ender Dragon, then its glowing eyes on top (additive).
        if (dragon != nullptr) {
            dragonVertices.clear();
            ed::buildEnderDragonVertices(*dragon, dragonTexture != 0, dragonVertices);
            if (!uploadChunk(dragonMesh, dragonVertices)) {
                std::cerr << "Could not upload the Ender Dragon mesh\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), dragonTexture != 0 ? 1 : 0);
            // Dying: the skin dissolves away following the noise in dragon_exploding.png.
            if (dragon->deathAnimating() && dragonExplodingTexture != 0) {
                glActiveTexture(GL_TEXTURE1);
                glBindTexture(GL_TEXTURE_2D, dragonExplodingTexture);
                glActiveTexture(GL_TEXTURE0);
                // Starts at 25% so the first holes show right away.
                glUniform1f(glGetUniformLocation(program, "dissolve"),
                            std::min(1.0f, 0.25f + 0.75f * dragon->dyingProgress()));
            }
            if (dragonTexture != 0) glBindTexture(GL_TEXTURE_2D, dragonTexture);
            glBindVertexArray(dragonMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, dragonMesh.vertexCount);
            if (dragonEyesTexture != 0) {
                glEnable(GL_BLEND);
                glBlendFunc(GL_ONE, GL_ONE);
                glDepthFunc(GL_LEQUAL);
                glDepthMask(GL_FALSE);
                glBindTexture(GL_TEXTURE_2D, dragonEyesTexture);
                glDrawArrays(GL_TRIANGLES, 0, dragonMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDepthFunc(GL_LESS);
                glDisable(GL_BLEND);
            }
        }

        glUniform1f(glGetUniformLocation(program, "dissolve"), 0.0f);

        // Gateways: a pulsing portal block and a beam of light reaching the sky.
        if (gatewaysOpen > 0) {
            gatewayCubeVertices.clear();
            gatewayBeamVertices.clear();
            gatewayGlowVertices.clear();
            const float now = static_cast<float>(currentTime);
            const int open = std::min(gatewaysOpen, ed::World::GatewayCount);
            for (int i = 0; i < open; ++i) {
                for (const ed::GatewayInfo* gate : {&ringGateways[static_cast<std::size_t>(i)],
                                                    &islandGateways[static_cast<std::size_t>(i)]}) {
                    const float dx = static_cast<float>(gate->x) + 0.5f - feet.x;
                    const float dz = static_cast<float>(gate->z) + 0.5f - feet.z;
                    const float flat = dx * dx + dz * dz;
                    if (flat > 400.0f * 400.0f) continue;
                    if (gatewayBeamTexture != 0) {
                        // Purple, like the original (a dye colour), a little brightened.
                        appendGatewayPrism(gatewayGlowVertices, *gate, now, 0.175f, 0.68f, 0.25f, 0.9f);
                        appendGatewayPrism(gatewayBeamVertices, *gate, now, 0.15f, 0.68f, 0.25f, 0.9f);
                    } else {
                        appendGatewayBeam(gatewayBeamVertices, *gate, now);
                    }
                    if (flat < 160.0f * 160.0f) {
                        appendGatewayCube(gatewayCubeVertices, *gate, now);
                        appendGatewayCube(gatewayCubeVertices, ed::GatewayInfo{gate->x, gate->y + 1, gate->z}, now);
                    }
                }
            }
            glEnable(GL_BLEND);
            glDepthMask(GL_FALSE);
            if (!gatewayCubeVertices.empty()) {
                if (!uploadChunk(gatewayCubeMesh, gatewayCubeVertices)) {
                    std::cerr << "Could not upload the gateway blocks\n";
                    failed = true;
                    break;
                }
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 2);
                glBindVertexArray(gatewayCubeMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, gatewayCubeMesh.vertexCount);
            }
            if (gatewayBeamTexture != 0) {
                // The textured beam: a faint wider glow first, then the beam itself.
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 4);
                glBindTexture(GL_TEXTURE_2D, gatewayBeamTexture);
                if (!gatewayGlowVertices.empty()) {
                    if (!uploadChunk(gatewayGlowMesh, gatewayGlowVertices)) {
                        std::cerr << "Could not upload the gateway glow\n";
                        failed = true;
                        break;
                    }
                    glUniform1f(glGetUniformLocation(program, "alphaScale"), 0.25f);
                    glBindVertexArray(gatewayGlowMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, gatewayGlowMesh.vertexCount);
                }
                if (!gatewayBeamVertices.empty()) {
                    if (!uploadChunk(gatewayBeamMesh, gatewayBeamVertices)) {
                        std::cerr << "Could not upload the gateway beams\n";
                        failed = true;
                        break;
                    }
                    glUniform1f(glGetUniformLocation(program, "alphaScale"), 1.0f);
                    glBindVertexArray(gatewayBeamMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, gatewayBeamMesh.vertexCount);
                }
            } else if (!gatewayBeamVertices.empty()) {
                if (!uploadChunk(gatewayBeamMesh, gatewayBeamVertices)) {
                    std::cerr << "Could not upload the gateway beams\n";
                    failed = true;
                    break;
                }
                glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 3);
                glBindVertexArray(gatewayBeamMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, gatewayBeamMesh.vertexCount);
            }
            glDepthMask(GL_TRUE);
            glDisable(GL_BLEND);
        }

        // Endermen, then their glowing eyes on top (additive).
        endermanVertices.clear();
        entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
            ed::buildEndermanVertices(man, endermanTexture != 0, endermanVertices);
        });
        if (!endermanVertices.empty()) {
            if (!uploadChunk(endermanMesh, endermanVertices)) {
                std::cerr << "Could not upload the endermen\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), endermanTexture != 0 ? 1 : 0);
            if (endermanTexture != 0) glBindTexture(GL_TEXTURE_2D, endermanTexture);
            glBindVertexArray(endermanMesh.vao);
            glDrawArrays(GL_TRIANGLES, 0, endermanMesh.vertexCount);
            if (endermanEyesTexture != 0) {
                glEnable(GL_BLEND);
                glBlendFunc(GL_ONE, GL_ONE);
                glDepthFunc(GL_LEQUAL);
                glDepthMask(GL_FALSE);
                glBindTexture(GL_TEXTURE_2D, endermanEyesTexture);
                glDrawArrays(GL_TRIANGLES, 0, endermanMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDepthFunc(GL_LESS);
                glDisable(GL_BLEND);
            }
        }

        // Death: beams of light burst out of the dragon (additive, no depth writes).
        if (dragon != nullptr && dragon->deathAnimating()) {
            std::vector<ed::RayVertex> rays;
            ed::buildDragonDeathRays(dragon->beamTarget(), dragon->dyingProgress(), rays);
            rayVertices.clear();
            for (const ed::RayVertex& ray : rays) {
                rayVertices.push_back({ray.x, ray.y, ray.z, ray.alpha, 0.0f, ray.r, ray.g, ray.b});
            }
            if (!rayVertices.empty()) {
                if (!uploadChunk(rayMesh, rayVertices)) {
                    std::cerr << "Could not upload the death rays\n";
                    failed = true;
                    break;
                }
                glUniform1i(glGetUniformLocation(program, "useTexture"), 2);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                glDepthMask(GL_FALSE);
                glBindVertexArray(rayMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, rayMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
        }

        // Fireballs and breath clouds: sprites that always face the camera.
        {
            ed::Vec3 right{1.0f, 0.0f, 0.0f};
            ed::Vec3 up{0.0f, 1.0f, 0.0f};
            billboardAxes(viewDirection, right, up);
            fireballVertices.clear();
            puffVertices.clear();
            const auto addPuffs = [&](const std::vector<ed::Puff>& list, float tintR = 0.82f,
                                      float tintG = 0.45f, float tintB = 1.0f) {
                for (const ed::Puff& puff : list) {
                    const int frame = ed::breathFrame(puff);
                    const float fraction = puff.age / puff.life;
                    appendBillboard(puffVertices, puff.position, right, up,
                                    puff.size * 0.5f * (1.0f - 0.25f * fraction),
                                    0.0f, static_cast<float>(frame) / ed::BreathFrames,
                                    1.0f, static_cast<float>(frame + 1) / ed::BreathFrames,
                                    tintR, tintG, tintB);
                }
            };
            entities.forEach<ed::DragonFireball>([&](ed::DragonFireball& ball) {
                if (ball.flying()) {
                    appendBillboard(fireballVertices, ball.position(), right, up, 0.8f,
                                    0.0f, 0.0f, 1.0f, 1.0f, 1.0f, 1.0f, 1.0f);
                }
                addPuffs(ball.trail());
            });
            entities.forEach<ed::DragonBreathCloud>(
                [&](ed::DragonBreathCloud& cloud) { addPuffs(cloud.cloud()); });
            entities.forEach<ed::Enderman>([&](ed::Enderman& man) {
                addPuffs(man.portalParticles(), 0.72f, 0.25f, 1.0f);   // teleport sparks
            });
            if (!fireballVertices.empty() || !puffVertices.empty()) {
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glDepthMask(GL_FALSE);
                if (!fireballVertices.empty()) {
                    if (!uploadChunk(fireballMesh, fireballVertices)) {
                        std::cerr << "Could not upload the fireball\n";
                        failed = true;
                        break;
                    }
                    glUniform1i(glGetUniformLocation(program, "useTexture"), fireballTexture != 0 ? 1 : 0);
                    if (fireballTexture != 0) glBindTexture(GL_TEXTURE_2D, fireballTexture);
                    glBindVertexArray(fireballMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, fireballMesh.vertexCount);
                }
                if (!puffVertices.empty()) {
                    if (!uploadChunk(puffMesh, puffVertices)) {
                        std::cerr << "Could not upload the breath cloud\n";
                        failed = true;
                        break;
                    }
                    glUniform1i(glGetUniformLocation(program, "useTexture"), breathTexture != 0 ? 1 : 0);
                    if (breathTexture != 0) glBindTexture(GL_TEXTURE_2D, breathTexture);
                    glBindVertexArray(puffMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, puffMesh.vertexCount);
                }
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
        }

        // The healing beam from the crystal to the dragon.
        if (dragon != nullptr && healingCrystalIndex >= 0) {
            const Crystal& source = crystals[static_cast<std::size_t>(healingCrystalIndex)];
            beamVertices.clear();
            buildBeamVertices(ed::Vec3{source.x, source.y + 1.7f, source.z}, dragon->beamTarget(),
                              static_cast<float>(currentTime), beamVertices);
            if (!beamVertices.empty()) {
                if (!uploadChunk(beamMesh, beamVertices)) {
                    std::cerr << "Could not upload the healing beam\n";
                    failed = true;
                    break;
                }
                glUniform1i(glGetUniformLocation(program, "useTexture"), beamTexture != 0 ? 1 : 0);
                if (beamTexture != 0) glBindTexture(GL_TEXTURE_2D, beamTexture);
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                glDepthMask(GL_FALSE);
                glBindVertexArray(beamMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, beamMesh.vertexCount);
                glDepthMask(GL_TRUE);
                glDisable(GL_BLEND);
            }
        }

        if (!application.firstPerson) {
            const auto model = ed::PlayerModel::buildVertices(feet, application.yaw);
            if (!uploadModel(playerVao, playerVbo, playerVertices, model)) {
                std::cerr << "Could not upload End player model\n";
                failed = true;
                break;
            }
            glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
            glBindVertexArray(playerVao);
            glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(playerVertices.size()));
        }
        // Boss health bar at the top of the screen (flat, no depth, no fog).
        if (dragon != nullptr) {
            const float fraction =
                std::clamp(dragon->health() / ed::EnderDragon::MaxHealth, 0.0f, 1.0f);
            const bool barTextured = barBackgroundTexture != 0 && barProgressTexture != 0
                && barWidth > 0 && barHeight > 0 && width > 0 && height > 0;
            const float identity[16] = {1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f, 0.0f, 0.0f,
                                        0.0f, 0.0f, 1.0f, 0.0f, 0.0f, 0.0f, 0.0f, 1.0f};
            glDisable(GL_DEPTH_TEST);
            glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE, identity);
            glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, identity);
            if (barTextured) {
                // Pixel-exact like the original: the GUI scale is the biggest whole
                // number that fits a 320x240 screen; the bar sits 12 pixels from the top.
                const int guiScale = std::max(1, std::min(width / 320, height / 240));
                const float fullWidth = 2.0f * static_cast<float>(barWidth * guiScale) / static_cast<float>(width);
                const float barTall = 2.0f * static_cast<float>(barHeight * guiScale) / static_cast<float>(height);
                const float top = 1.0f - 2.0f * 12.0f * static_cast<float>(guiScale) / static_cast<float>(height);
                const float left = -fullWidth * 0.5f;
                glEnable(GL_BLEND);
                glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
                const struct {
                    GLuint texture;
                    float shown;   // how much of the strip to draw (the progress is cut short)
                } layers[2] = {{barBackgroundTexture, 1.0f}, {barProgressTexture, fraction}};
                for (const auto& layer : layers) {
                    if (layer.shown <= 0.0f) continue;
                    hudVertices.clear();
                    appendRectUv(hudVertices, left, top - barTall, left + fullWidth * layer.shown, top,
                                 0.0f, 0.0f, layer.shown, 1.0f);
                    if (!uploadChunk(hudMesh, hudVertices)) {
                        std::cerr << "Could not upload the boss bar\n";
                        failed = true;
                        break;
                    }
                    glBindTexture(GL_TEXTURE_2D, layer.texture);
                    glBindVertexArray(hudMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
                }
                glDisable(GL_BLEND);
            } else {
                hudVertices.clear();
                appendRect(hudVertices, -0.46f, 0.885f, 0.46f, 0.94f, 0.05f, 0.02f, 0.08f);
                if (fraction > 0.0f) {
                    appendRect(hudVertices, -0.45f, 0.895f, -0.45f + 0.90f * fraction, 0.93f,
                               0.78f, 0.12f, 0.88f);
                }
                if (!uploadChunk(hudMesh, hudVertices)) {
                    std::cerr << "Could not upload the boss bar\n";
                    failed = true;
                }
                glUniform1i(glGetUniformLocation(program, "useTexture"), 0);
                glBindVertexArray(hudMesh.vao);
                glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
            }
            // The dragon's name above the bar, white with a dark shadow like the original.
            if (fontTexture != 0 && width > 0 && height > 0) {
                const int textScale = std::max(1, std::min(width / 320, height / 240));
                const std::string title = "Ender Dragon";
                const float titleWidth = font.textWidth(title) * static_cast<float>(textScale);
                const float titleX = (static_cast<float>(width) - titleWidth) * 0.5f;
                const float titleY = 2.0f * static_cast<float>(textScale);
                hudVertices.clear();
                font.appendText(hudVertices, title, titleX + static_cast<float>(textScale),
                                titleY + static_cast<float>(textScale), static_cast<float>(textScale),
                                width, height, 0.25f, 0.25f, 0.25f);
                font.appendText(hudVertices, title, titleX, titleY, static_cast<float>(textScale),
                                width, height, 1.0f, 1.0f, 1.0f);
                if (!hudVertices.empty()) {
                    if (!uploadChunk(hudMesh, hudVertices)) {
                        std::cerr << "Could not upload the boss name\n";
                        failed = true;
                    }
                    glEnable(GL_BLEND);
                    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
                    glUniform1i(glGetUniformLocation(program, "useTexture"), 1);
                    glBindTexture(GL_TEXTURE_2D, fontTexture);
                    glBindVertexArray(hudMesh.vao);
                    glDrawArrays(GL_TRIANGLES, 0, hudMesh.vertexCount);
                    glDisable(GL_BLEND);
                }
            }
            glEnable(GL_DEPTH_TEST);
            if (failed) break;
        }
        glfwSwapBuffers(window);
    }

    for (auto& entry : chunks) destroyMesh(entry.second);
    destroyMesh(crackMesh);
    destroyMesh(crystalOpaqueMesh);
    destroyMesh(crystalGlassMesh);
    destroyMesh(burstMesh);
    destroyMesh(dragonMesh);
    destroyMesh(rayMesh);
    destroyMesh(fireballMesh);
    destroyMesh(endermanMesh);
    destroyMesh(gatewayCubeMesh);
    destroyMesh(gatewayBeamMesh);
    destroyMesh(gatewayGlowMesh);
    if (fontTexture != 0) glDeleteTextures(1, &fontTexture);
    if (barBackgroundTexture != 0) glDeleteTextures(1, &barBackgroundTexture);
    if (barProgressTexture != 0) glDeleteTextures(1, &barProgressTexture);
    if (gatewayBeamTexture != 0) glDeleteTextures(1, &gatewayBeamTexture);
    if (endermanTexture != 0) glDeleteTextures(1, &endermanTexture);
    if (endermanEyesTexture != 0) glDeleteTextures(1, &endermanEyesTexture);
    destroyMesh(puffMesh);
    if (fireballTexture != 0) glDeleteTextures(1, &fireballTexture);
    if (breathTexture != 0) glDeleteTextures(1, &breathTexture);
    destroyMesh(beamMesh);
    destroyMesh(hudMesh);
    if (dragonTexture != 0) glDeleteTextures(1, &dragonTexture);
    if (dragonEyesTexture != 0) glDeleteTextures(1, &dragonEyesTexture);
    if (dragonExplodingTexture != 0) glDeleteTextures(1, &dragonExplodingTexture);
    if (beamTexture != 0) glDeleteTextures(1, &beamTexture);
    if (crystalTexture != 0) glDeleteTextures(1, &crystalTexture);
    if (playerVbo != 0) glDeleteBuffers(1, &playerVbo);
    if (playerVao != 0) glDeleteVertexArrays(1, &playerVao);
    glDeleteTextures(1, &atlas);
    glDeleteProgram(program);
    glfwDestroyWindow(window);
    glfwTerminate();
    return failed ? 1 : 0;
}
'''

# ==========================================================================
# Files copied from nether/ with the namespace renamed
COPIES = {
    "NetherPlayer.hpp": "EndPlayer.hpp",
    "NetherPlayer.cpp": "EndPlayer.cpp",
    "NetherPlayerModel.hpp": "EndPlayerModel.hpp",
    "NetherPlayerModel.cpp": "EndPlayerModel.cpp",
}

TELEPORT_ANCHOR = "bool grounded() const { return isGrounded; }"
TELEPORT_CODE = (
    "\n    // Used to bring the player back after falling into the void.\n"
    "    void teleport(Vec3 feet) {\n"
    "        feetPosition = feet;\n"
    "        movementVelocity = {};\n"
    "        isGrounded = false;\n"
    "    }"
)

# Textures taken from nether/ (same Minecraft pack).
TEXTURES_FROM_NETHER = ["bedrock.png"] + [f"destroy_stage_{i}.png" for i in range(10)]
# Textures you must provide yourself if they are not found.
TEXTURES_NEEDED = ["end_stone.png", "obsidian.png", "chorus_plant.png",
                   "chorus_flower.png", "chorus_flower_dead.png"]
# Used by the end crystal (not part of the block atlas). Optional: without
# end_crystal.png the crystals are drawn in plain colours.
# end_crystal_beam.png is for the healing beam, which comes with the dragon.
TEXTURES_OPTIONAL = ["end_crystal.png"]
# The two beams (healing beam and gateway beam) live in textures/gui.
GUI_DIR = END / "assets" / "textures" / "gui"
GUI_TEXTURES = ["end_crystal_beam.png", "end_gateway_beam.png"]
# The dragon's health bar: a background and a progress strip (gui/boss_bar).
BOSS_BAR_DIR = END / "assets" / "textures" / "gui" / "boss_bar"
BOSS_BAR_TEXTURES = ["purple_background.png", "purple_progress.png"]
# The bitmap font for the text on screen (the dragon's name): textures/font/ascii.png.
FONT_DIR = END / "assets" / "textures" / "font"
FONT_TEXTURES = ["ascii.png"]
# The Ender Dragon skin (256x256) and its glowing eyes, wherever you put them
# under end/assets (or assets/): they are collected into the folder below.
DRAGON_DIR = END / "assets" / "textures" / "entity" / "enderdragon"
# The Enderman skin (64x32) and its glowing eyes, same idea.
ENDERMAN_DIR = END / "assets" / "textures" / "entity" / "enderman"
ENDERMAN_TEXTURES = ["enderman.png", "enderman_eyes.png"]
DRAGON_TEXTURES = (["dragon.png", "dragon_eyes.png", "dragon_exploding.png", "dragon_fireball.png"]
                   + [f"generic_{i}.png" for i in range(8)])


def rename_namespace(text):
    return text.replace("Nether", "End").replace("nether", "end_dim")


def write(relative, content, force):
    target = ROOT / relative
    if target.exists() and not force:
        print(f"  skip   {relative} (exists, use --force to overwrite)")
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    print(f"  write  {relative}")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--force", action="store_true", help="overwrite existing files")
    arguments = parser.parse_args()

    if not (ROOT / "src").is_dir() or not NETHER.is_dir():
        sys.exit("Run this script from the project root (the folder containing src/ and nether/).")

    print("New files:")
    for relative, content in FILES.items():
        write(relative, content, arguments.force)

    print("\nPlayer files copied from nether/:")
    for source_name, target_name in COPIES.items():
        source = NETHER / source_name
        if not source.is_file():
            sys.exit(f"Missing {source}. It is needed to build EndPlayer.")
        text = rename_namespace(source.read_text(encoding="utf-8"))
        if target_name == "EndPlayer.hpp":
            if TELEPORT_ANCHOR not in text:
                sys.exit(f"Could not find '{TELEPORT_ANCHOR}' in {source_name}; "
                         "add a Player::teleport(Vec3) method to EndPlayer.hpp by hand.")
            text = text.replace(TELEPORT_ANCHOR, TELEPORT_ANCHOR + TELEPORT_CODE, 1)
        write(f"end/{target_name}", text, arguments.force)

    print("\nTextures:")
    BLOCK_TEX.mkdir(parents=True, exist_ok=True)
    nether_textures = NETHER / "assets" / "textures" / "block"
    for name in TEXTURES_FROM_NETHER:
        source = nether_textures / name
        target = BLOCK_TEX / name
        if target.exists():
            print(f"  have   {name}")
        elif source.is_file():
            shutil.copyfile(source, target)
            print(f"  copy   {name}")
        else:
            print(f"  MISSING {name} (not found in {nether_textures})")

    missing = []
    for name in TEXTURES_NEEDED:
        target = BLOCK_TEX / name
        if target.exists():
            print(f"  have   {name}")
            continue
        found = None
        for search_root in (ROOT / "assets", NETHER / "assets"):
            if search_root.is_dir():
                found = next(search_root.rglob(name), None)
                if found:
                    break
        if found:
            shutil.copyfile(found, target)
            print(f"  copy   {name} (from {found.relative_to(ROOT)})")
        else:
            print(f"  MISSING {name}")
            missing.append(name)

    for name in TEXTURES_OPTIONAL:
        target = BLOCK_TEX / name
        if target.exists():
            print(f"  have   {name}")
        else:
            print(f"  missing {name} (optional: copy it to end/assets/textures/block/)")

    DRAGON_DIR.mkdir(parents=True, exist_ok=True)
    for name in DRAGON_TEXTURES:
        target = DRAGON_DIR / name
        if target.exists():
            print(f"  have   entity/enderdragon/{name}")
            continue
        found = None
        for search_root in (END / "assets", ROOT / "assets", NETHER / "assets"):
            if search_root.is_dir():
                found = next((f for f in search_root.rglob(name) if DRAGON_DIR not in f.parents), None)
                if found:
                    break
        if found:
            shutil.copyfile(found, target)
            print(f"  copy   {name} (from {found.relative_to(ROOT)})")
        elif name == "dragon.png":
            print(f"  MISSING {name}: put it in end/assets/textures/entity/enderdragon/ "
                  "(the dragon is drawn in plain purple without it)")
        else:
            print(f"  missing {name} (optional: glowing eyes / death dissolve)")

    GUI_DIR.mkdir(parents=True, exist_ok=True)
    for name in GUI_TEXTURES:
        target = GUI_DIR / name
        if target.exists():
            print(f"  have   gui/{name}")
            continue
        found = None
        for search_root in (END / "assets", ROOT / "assets", NETHER / "assets"):
            if search_root.is_dir():
                found = next((f for f in search_root.rglob(name) if GUI_DIR not in f.parents), None)
                if found:
                    break
        if found:
            shutil.copyfile(found, target)
            print(f"  copy   {name} (from {found.relative_to(ROOT)})")
        else:
            print(f"  missing {name} (optional: drawn in plain colours without it)")

    FONT_DIR.mkdir(parents=True, exist_ok=True)
    for name in FONT_TEXTURES:
        target = FONT_DIR / name
        if target.exists():
            print(f"  have   font/{name}")
            continue
        found = None
        for search_root in (END / "assets", ROOT / "assets", NETHER / "assets"):
            if search_root.is_dir():
                found = next((f for f in search_root.rglob(name) if FONT_DIR not in f.parents), None)
                if found:
                    break
        if found:
            shutil.copyfile(found, target)
            print(f"  copy   {name} (from {found.relative_to(ROOT)})")
        else:
            print(f"  missing {name}: put it in end/assets/textures/font/ (no text on screen without it)")

    BOSS_BAR_DIR.mkdir(parents=True, exist_ok=True)
    for name in BOSS_BAR_TEXTURES:
        target = BOSS_BAR_DIR / name
        if target.exists():
            print(f"  have   gui/boss_bar/{name}")
            continue
        found = None
        for search_root in (END / "assets", ROOT / "assets", NETHER / "assets"):
            if search_root.is_dir():
                found = next((f for f in search_root.rglob(name) if BOSS_BAR_DIR not in f.parents), None)
                if found:
                    break
        if found:
            shutil.copyfile(found, target)
            print(f"  copy   {name} (from {found.relative_to(ROOT)})")
        else:
            print(f"  missing {name} (optional: the health bar is plain rectangles without it)")

    ENDERMAN_DIR.mkdir(parents=True, exist_ok=True)
    for name in ENDERMAN_TEXTURES:
        target = ENDERMAN_DIR / name
        if target.exists():
            print(f"  have   entity/enderman/{name}")
            continue
        found = None
        for search_root in (END / "assets", ROOT / "assets", NETHER / "assets"):
            if search_root.is_dir():
                found = next((f for f in search_root.rglob(name) if ENDERMAN_DIR not in f.parents), None)
                if found:
                    break
        if found:
            shutil.copyfile(found, target)
            print(f"  copy   {name} (from {found.relative_to(ROOT)})")
        elif name == "enderman.png":
            print(f"  MISSING {name}: put it in end/assets/textures/entity/enderman/ "
                  "(endermen are drawn in plain black without it)")
        else:
            print(f"  missing {name} (optional: the glowing eyes)")

    audio_dirs = [END / "assets" / "audio" / name for name in ("end_crystal", "end_cristal")]
    found_audio = [d for d in audio_dirs if d.is_dir()]
    if found_audio:
        count = len(list(found_audio[0].glob("explode*.ogg")))
        print(f"  have   {found_audio[0].relative_to(ROOT)} ({count} explode*.ogg)")
    else:
        print("  missing end/assets/audio/end_crystal/explode1..4.ogg (optional: silent without them)")

    print("\nNext steps:")
    if missing:
        print(f"  1. Put {', '.join(missing)} (16x16) into end/assets/textures/block/")
    else:
        print("  1. Textures are complete.")
    print("  2. Add this line to the root CMakeLists.txt:   add_subdirectory(end)")
    print("  3. cmake -S . -B build && cmake --build build --target mini_end end_world_tests")
    print("  4. Run: ./build/end/mini_end        Test: ./build/end/end_world_tests")


if __name__ == "__main__":
    main()
