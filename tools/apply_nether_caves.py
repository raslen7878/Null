#!/usr/bin/env python3
"""Upgrade the Nether: 3D-noise caves, lava sea, glowstone, nether gold ore.

Run from the project root (the folder that contains nether/ and tests/):

    python3 apply_nether_caves.py            # apply
    python3 apply_nether_caves.py --restore  # undo, using the .before_nether_caves backups

What it changes
  nether/NetherChunk.hpp        new blocks (Glowstone, NetherGoldOre, Lava), Height 192 -> 128
  nether/NetherWorld.hpp/.cpp   3D density caves, lava sea at y=32, ores, glowstone, spawn finder
  nether/NetherTextureAtlas.hpp tiles for the new blocks
  nether/generate_atlas.py      new textures, first frame of animated lava_still.png
  nether/CMakeLists.txt         atlas depends on the new textures
  nether/NetherPlayer.*         optional `inLiquid` argument (wading through lava)
  nether/NetherGame.cpp         lava rendering/collision, emissive blocks, safe spawn
  tests/NetherWorldTests.cpp    tests for the new world generation
Every changed file is first copied to <file>.before_nether_caves.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_caves"

REQUIRED_TEXTURES = (
    "glowstone.png",
    "nether_gold_ore.png",
    "lava_still.png",
)

FULL_FILES = {
    'nether/NetherChunk.hpp': r'''#pragma once

#include <cstddef>
#include <vector>

namespace nether {

enum class Block : unsigned char {
    Air = 0,
    Netherrack,
    NetherQuartzOre,
    SoulSand,
    Bedrock,
    SoulSoil,
    Glowstone,
    NetherGoldOre,
    Lava
};

inline bool isLiquid(Block block) { return block == Block::Lava; }
inline bool isSolidBlock(Block block) {
    return block != Block::Air && !isLiquid(block);
}
inline bool emitsLight(Block block) {
    return block == Block::Glowstone || block == Block::Lava;
}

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
''',
    'nether/NetherWorld.hpp': r'''#pragma once

#include "NetherChunk.hpp"

#include <cstdint>

namespace nether {

struct SpawnPoint {
    int x;
    int y;
    int z;
};

class World {
public:
    // Air at or below this height is filled with lava (the lava sea).
    static constexpr int LavaSeaLevel = 32;

    explicit World(std::uint64_t seed = 1337) : worldSeed(seed) {}

    std::uint64_t seed() const { return worldSeed; }

    // Height of the lowest standing surface above the lava sea in this column
    // (solid block with two blocks of air above it), or LavaSeaLevel when the
    // column has none. Uses the same terrain density as generateChunkData.
    static int floorHeightAt(int worldX, int worldZ, std::uint64_t seed);
    static void generateChunkData(Chunk& chunk, std::uint64_t seed);
    // A safe place to stand: y is the first air block above a solid block.
    static SpawnPoint findSpawnPoint(std::uint64_t seed);

private:
    std::uint64_t worldSeed;
};

}
''',
    'nether/NetherWorld.cpp': r'''#include "NetherWorld.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <unordered_map>

namespace nether {
namespace {

constexpr int CellSize = 4;
constexpr int GridX = Chunk::Size / CellSize + 1;
constexpr int GridY = Chunk::Height / CellSize + 1;
constexpr int GridZ = Chunk::Size / CellSize + 1;

std::uint32_t mix(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

std::uint32_t blockHash(std::uint64_t seed, int worldX, int y, int worldZ) {
    std::uint32_t value = static_cast<std::uint32_t>(seed)
        ^ static_cast<std::uint32_t>(seed >> 32U);
    value = mix(value ^ (static_cast<std::uint32_t>(worldX) * 0x9e3779b9U));
    value = mix(value ^ (static_cast<std::uint32_t>(y) * 0x85ebca6bU));
    return mix(value ^ (static_cast<std::uint32_t>(worldZ) * 0xc2b2ae35U));
}

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

float smooth(float t) { return t * t * (3.0f - 2.0f * t); }

float lerp(float a, float b, float t) { return a + (b - a) * t; }

float clamp01(float value) { return std::clamp(value, 0.0f, 1.0f); }

// Random lattice value in [-1, 1].
float lattice(std::uint64_t seed, int x, int y, int z, std::uint32_t salt) {
    const std::uint32_t hash = blockHash(
        seed + static_cast<std::uint64_t>(salt) * 0x9e3779b97f4a7c15ULL,
        x, y + static_cast<int>(salt) * 31, z);
    return static_cast<float>(hash & 0x00ffffffU) / 8388607.5f - 1.0f;
}

// Smooth 3D value noise; coordinates are in lattice units. Range [-1, 1].
float noise3(std::uint64_t seed, float x, float y, float z, std::uint32_t salt) {
    const int x0 = static_cast<int>(std::floor(x));
    const int y0 = static_cast<int>(std::floor(y));
    const int z0 = static_cast<int>(std::floor(z));
    const float tx = smooth(x - static_cast<float>(x0));
    const float ty = smooth(y - static_cast<float>(y0));
    const float tz = smooth(z - static_cast<float>(z0));
    const auto at = [&](int dx, int dy, int dz) {
        return lattice(seed, x0 + dx, y0 + dy, z0 + dz, salt);
    };
    const float c00 = lerp(at(0, 0, 0), at(1, 0, 0), tx);
    const float c10 = lerp(at(0, 1, 0), at(1, 1, 0), tx);
    const float c01 = lerp(at(0, 0, 1), at(1, 0, 1), tx);
    const float c11 = lerp(at(0, 1, 1), at(1, 1, 1), tx);
    return lerp(lerp(c00, c10, ty), lerp(c01, c11, ty), tz);
}

float noise2(std::uint64_t seed, float x, float z, std::uint32_t salt) {
    return noise3(seed, x, 0.5f, z, salt);
}

// Terrain density at a coarse grid corner. Positive means solid.
//  - the floor and the ceiling are pushed solid so the cavern is sealed,
//  - 2D noise raises and lowers the floor and ceiling by many blocks, which
//    leaves valleys below the lava sea level and hills above it,
//  - 3D noise carves the huge open caves, pillars and overhangs in between.
float cornerDensity(std::uint64_t seed, int worldX, int y, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float yf = static_cast<float>(y);

    const float floorShift = noise2(seed, x / 70.0f, z / 70.0f, 21U) * 15.0f
        + noise2(seed, x / 28.0f, z / 28.0f, 22U) * 6.0f;
    const float ceilingShift = noise2(seed, x / 60.0f, z / 60.0f, 23U) * 14.0f
        + noise2(seed, x / 24.0f, z / 24.0f, 24U) * 5.0f;

    const float lowT = clamp01(1.0f - (yf - floorShift) / 34.0f);
    const float highT = clamp01(1.0f - ((static_cast<float>(Chunk::Height - 1)
                                         - yf) + ceilingShift) / 30.0f);
    const float bias = smooth(lowT) * 1.6f + smooth(highT) * 1.6f - 0.16f;

    const float shape = noise3(seed, x / 44.0f, yf / 22.0f, z / 44.0f, 11U) * 0.50f
        + noise3(seed, x / 20.0f, yf / 12.0f, z / 20.0f, 12U) * 0.32f
        + noise3(seed, x / 9.0f, yf / 6.0f, z / 9.0f, 13U) * 0.18f;
    return shape * 1.15f + bias;
}

float densityFromCorners(const std::array<float, 8>& corners, float tx, float ty,
                         float tz) {
    // corners index: x + 2 * y + 4 * z
    const float c00 = lerp(corners[0], corners[1], tx);
    const float c10 = lerp(corners[2], corners[3], tx);
    const float c01 = lerp(corners[4], corners[5], tx);
    const float c11 = lerp(corners[6], corners[7], tx);
    return lerp(lerp(c00, c10, ty), lerp(c01, c11, ty), tz);
}

// Density of any block, interpolated from the same coarse grid used while
// generating chunks, so both agree exactly.
float densityAt(std::uint64_t seed, int worldX, int y, int worldZ) {
    const int cellX = floorDivide(worldX, CellSize);
    const int cellY = floorDivide(y, CellSize);
    const int cellZ = floorDivide(worldZ, CellSize);
    std::array<float, 8> corners{};
    for (int i = 0; i < 8; ++i) {
        corners[static_cast<std::size_t>(i)] = cornerDensity(
            seed, (cellX + (i & 1)) * CellSize, (cellY + ((i >> 1) & 1)) * CellSize,
            (cellZ + ((i >> 2) & 1)) * CellSize);
    }
    return densityFromCorners(
        corners,
        static_cast<float>(worldX - cellX * CellSize) / CellSize,
        static_cast<float>(y - cellY * CellSize) / CellSize,
        static_cast<float>(worldZ - cellZ * CellSize) / CellSize);
}

bool isBedrock(std::uint64_t seed, int worldX, int y, int worldZ) {
    constexpr int Top = Chunk::Height - 1;
    if (y == 0 || y == Top) return true;
    // A ragged 4-block layer, like the real Nether.
    const int depth = y < 5 ? y : (y > Top - 5 ? Top - y : 99);
    if (depth >= 5) return false;
    const std::uint32_t value = blockHash(seed + 0x5bd1e995ULL, worldX, y, worldZ);
    return static_cast<int>(value % 5U) > depth;
}

// Ore veins are small blobs: a 3x3x3 cell is a vein, and most of its blocks
// are ore. Decided purely from world coordinates so veins cross chunk borders.
Block oreFor(std::uint64_t seed, int worldX, int y, int worldZ) {
    constexpr int VeinCell = 3;
    const int cx = floorDivide(worldX, VeinCell);
    const int cy = floorDivide(y, VeinCell);
    const int cz = floorDivide(worldZ, VeinCell);
    const std::uint32_t cell = blockHash(seed + 0x7a11eULL, cx, cy, cz);
    Block ore = Block::Netherrack;
    if (cell % 61U == 0U) {
        ore = Block::NetherQuartzOre;
    } else if (cell % 97U == 1U) {
        ore = Block::NetherGoldOre;
    } else {
        return Block::Netherrack;
    }
    return blockHash(seed + 0x0baeULL, worldX, y, worldZ) % 100U < 62U
        ? ore : Block::Netherrack;
}

}

int World::floorHeightAt(int worldX, int worldZ, std::uint64_t seed) {
    for (int y = LavaSeaLevel + 1; y < Chunk::Height - 3; ++y) {
        if (densityAt(seed, worldX, y - 1, worldZ) > 0.0f
            && densityAt(seed, worldX, y, worldZ) <= 0.0f
            && densityAt(seed, worldX, y + 1, worldZ) <= 0.0f) {
            return y - 1;
        }
    }
    return LavaSeaLevel;
}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;

    float grid[GridX][GridY][GridZ];
    for (int gx = 0; gx < GridX; ++gx) {
        for (int gy = 0; gy < GridY; ++gy) {
            for (int gz = 0; gz < GridZ; ++gz) {
                grid[gx][gy][gz] = cornerDensity(
                    seed, originX + gx * CellSize, gy * CellSize,
                    originZ + gz * CellSize);
            }
        }
    }

    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = originX + localX;
            const int worldZ = originZ + localZ;
            const int cellX = localX / CellSize;
            const int cellZ = localZ / CellSize;
            const float tx = static_cast<float>(localX % CellSize) / CellSize;
            const float tz = static_cast<float>(localZ % CellSize) / CellSize;
            const float soulNoise = noise3(seed, static_cast<float>(worldX) / 14.0f,
                                           0.5f, static_cast<float>(worldZ) / 14.0f,
                                           31U);

            for (int y = 0; y < Chunk::Height; ++y) {
                const int cellY = y / CellSize;
                const float ty = static_cast<float>(y % CellSize) / CellSize;
                const std::array<float, 8> corners = {
                    grid[cellX][cellY][cellZ], grid[cellX + 1][cellY][cellZ],
                    grid[cellX][cellY + 1][cellZ], grid[cellX + 1][cellY + 1][cellZ],
                    grid[cellX][cellY][cellZ + 1], grid[cellX + 1][cellY][cellZ + 1],
                    grid[cellX][cellY + 1][cellZ + 1],
                    grid[cellX + 1][cellY + 1][cellZ + 1]
                };
                Block block = Block::Air;
                if (isBedrock(seed, worldX, y, worldZ)) {
                    block = Block::Bedrock;
                } else if (densityFromCorners(corners, tx, ty, tz) > 0.0f) {
                    block = oreFor(seed, worldX, y, worldZ);
                } else if (y <= LavaSeaLevel) {
                    block = Block::Lava;
                }
                chunk.set(localX, y, localZ, block);
            }

            // Soul sand / soul soil patches on the floors that lie above the
            // lava sea, and glowstone hanging from the ceilings.
            for (int y = 1; y < Chunk::Height - 1; ++y) {
                const Block here = chunk.get(localX, y, localZ);
                if (here == Block::Netherrack
                    && chunk.get(localX, y + 1, localZ) == Block::Air
                    && y > LavaSeaLevel && soulNoise > 0.18f) {
                    chunk.set(localX, y, localZ,
                              blockHash(seed, worldX, y, worldZ) % 2U == 0U
                                  ? Block::SoulSand : Block::SoulSoil);
                }
            }
            for (int y = Chunk::Height - 3; y > LavaSeaLevel + 6; --y) {
                if (chunk.get(localX, y, localZ) != Block::Netherrack
                    || !isSolidBlock(chunk.get(localX, y + 1, localZ))
                    || chunk.get(localX, y - 1, localZ) != Block::Air) {
                    continue;
                }
                const float cluster = noise3(seed, static_cast<float>(worldX) / 7.0f,
                                             static_cast<float>(y) / 7.0f,
                                             static_cast<float>(worldZ) / 7.0f, 41U);
                if (cluster < 0.38f) continue;
                const int length = 1 + static_cast<int>(
                    (cluster - 0.38f) * 12.0f
                    + static_cast<float>(blockHash(seed, worldX, y, worldZ) % 3U));
                chunk.set(localX, y, localZ, Block::Glowstone);
                for (int d = 1; d <= std::min(length, 5); ++d) {
                    if (chunk.get(localX, y - d, localZ) != Block::Air) break;
                    chunk.set(localX, y - d, localZ, Block::Glowstone);
                }
            }
        }
    }
}

SpawnPoint World::findSpawnPoint(std::uint64_t seed) {
    // Prefers the lowest flat standing spot above the lava sea close to the
    // origin; high floating ledges are only used when nothing lower exists.
    SpawnPoint best{8, Chunk::Height - 6, 8};
    bool found = false;
    for (int ring = 0; ring <= 10; ++ring) {
        for (int chunkZ = -ring; chunkZ <= ring; ++chunkZ) {
            for (int chunkX = -ring; chunkX <= ring; ++chunkX) {
                if (std::max(std::abs(chunkX), std::abs(chunkZ)) != ring) continue;
                Chunk chunk(chunkX, chunkZ);
                generateChunkData(chunk, seed);
                for (int localZ = 2; localZ < Chunk::Size - 2; ++localZ) {
                    for (int localX = 2; localX < Chunk::Size - 2; ++localX) {
                        for (int y = LavaSeaLevel + 1; y < Chunk::Height - 4; ++y) {
                            if (found && y >= best.y) break;
                            const Block ground = chunk.get(localX, y - 1, localZ);
                            if (!isSolidBlock(ground) || ground == Block::Bedrock
                                || chunk.get(localX, y, localZ) != Block::Air
                                || chunk.get(localX, y + 1, localZ) != Block::Air
                                || chunk.get(localX, y + 2, localZ) != Block::Air) {
                                continue;
                            }
                            // Needs solid footing around it, not a one-block pillar.
                            int footing = 0;
                            for (int dz = -1; dz <= 1; ++dz) {
                                for (int dx = -1; dx <= 1; ++dx) {
                                    footing += isSolidBlock(
                                        chunk.get(localX + dx, y - 1, localZ + dz))
                                        && chunk.get(localX + dx, y, localZ + dz)
                                            == Block::Air;
                                }
                            }
                            if (footing < 9) continue;
                            best = {chunkX * Chunk::Size + localX, y,
                                    chunkZ * Chunk::Size + localZ};
                            found = true;
                            break;
                        }
                    }
                }
            }
        }
        if (found && best.y <= 64) break;
    }
    return best;
}

}
''',
    'nether/NetherTextureAtlas.hpp': r'''#pragma once

#include "NetherChunk.hpp"

namespace nether {

enum class TextureTile : int {
    None = -1,
    Netherrack,
    NetherQuartzOre,
    SoulSand,
    Bedrock,
    SoulSoil,
    Glowstone,
    NetherGoldOre,
    Lava,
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
    case Block::Netherrack: return TextureTile::Netherrack;
    case Block::NetherQuartzOre: return TextureTile::NetherQuartzOre;
    case Block::SoulSand: return TextureTile::SoulSand;
    case Block::Bedrock: return TextureTile::Bedrock;
    case Block::SoulSoil: return TextureTile::SoulSoil;
    case Block::Glowstone: return TextureTile::Glowstone;
    case Block::NetherGoldOre: return TextureTile::NetherGoldOre;
    case Block::Lava: return TextureTile::Lava;
    case Block::Air: return TextureTile::None;
    }
    return TextureTile::None;
}

inline TextureTile destroyStageTexture(int stage) {
    if (stage < 0 || stage > 9) return TextureTile::None;
    return static_cast<TextureTile>(
        static_cast<int>(TextureTile::DestroyStage0) + stage);
}

}
''',
    'tests/NetherWorldTests.cpp': r'''#include "NetherWorld.hpp"
#include "NetherTextureAtlas.hpp"

#include <iostream>

namespace {

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAIL: " << message << '\n';
    return condition;
}

}

int main() {
    bool passed = true;
    nether::World world(937);
    nether::Chunk first(0, 0);
    nether::Chunk repeated(0, 0);
    nether::Chunk otherSeed(0, 0);

    nether::World::generateChunkData(first, world.seed());
    nether::World::generateChunkData(repeated, world.seed());
    nether::World::generateChunkData(otherSeed, world.seed() + 1);

    bool differsBySeed = false;
    for (int y = 0; y < nether::Chunk::Height; ++y) {
        for (int z = 0; z < nether::Chunk::Size; ++z) {
            for (int x = 0; x < nether::Chunk::Size; ++x) {
                const nether::Block block = first.get(x, y, z);
                passed &= expect(block == repeated.get(x, y, z),
                                 "the same seed generates identical Nether chunks");
                differsBySeed = differsBySeed
                    || block != otherSeed.get(x, y, z);
                if (y == 0 || y == nether::Chunk::Height - 1) {
                    passed &= expect(block == nether::Block::Bedrock,
                                     "Nether chunks have a bedrock floor and ceiling");
                }
            }
        }
    }
    passed &= expect(differsBySeed, "different seeds generate different caves");

    long airInCavern = 0;
    long cavernBlocks = 0;
    long lavaBlocks = 0;
    long solidAboveLava = 0;
    long columnsAboveLava = 0;
    bool foundQuartz = false;
    bool foundGold = false;
    bool foundGlowstone = false;
    bool foundSoul = false;
    bool airBelowLavaSea = false;
    bool lavaAboveSea = false;
    bool glowstoneHangsFromCeiling = true;
    for (int chunkZ = -3; chunkZ <= 3; ++chunkZ) {
        for (int chunkX = -3; chunkX <= 3; ++chunkX) {
            nether::Chunk sample(chunkX, chunkZ);
            nether::World::generateChunkData(sample, world.seed());
            for (int z = 0; z < nether::Chunk::Size; ++z) {
                for (int x = 0; x < nether::Chunk::Size; ++x) {
                    for (int y = 0; y < nether::Chunk::Height; ++y) {
                        const nether::Block block = sample.get(x, y, z);
                        foundQuartz = foundQuartz
                            || block == nether::Block::NetherQuartzOre;
                        foundGold = foundGold
                            || block == nether::Block::NetherGoldOre;
                        foundGlowstone = foundGlowstone
                            || block == nether::Block::Glowstone;
                        foundSoul = foundSoul || block == nether::Block::SoulSand
                            || block == nether::Block::SoulSoil;
                        if (block == nether::Block::Lava) {
                            ++lavaBlocks;
                            lavaAboveSea = lavaAboveSea
                                || y > nether::World::LavaSeaLevel;
                        }
                        if (y <= nether::World::LavaSeaLevel
                            && block == nether::Block::Air) {
                            airBelowLavaSea = true;
                        }
                        if (y >= 50 && y <= 90) {
                            ++cavernBlocks;
                            if (block == nether::Block::Air) ++airInCavern;
                        }
                        if (block == nether::Block::Glowstone) {
                            // A hanging column always ends at the ceiling.
                            int above = y;
                            while (above < nether::Chunk::Height
                                   && sample.get(x, above, z) == nether::Block::Glowstone) {
                                ++above;
                            }
                            glowstoneHangsFromCeiling = glowstoneHangsFromCeiling
                                && nether::isSolidBlock(sample.get(x, above, z));
                        }
                    }
                    ++columnsAboveLava;
                    if (nether::isSolidBlock(
                            sample.get(x, nether::World::LavaSeaLevel + 1, z))) {
                        ++solidAboveLava;
                    }
                }
            }
        }
    }
    passed &= expect(foundQuartz, "Nether terrain includes quartz ore");
    passed &= expect(foundGold, "Nether terrain includes nether gold ore");
    passed &= expect(foundGlowstone, "Nether ceilings grow glowstone");
    passed &= expect(foundSoul, "Nether floors have soul sand or soul soil patches");
    passed &= expect(glowstoneHangsFromCeiling,
                     "glowstone hangs from solid ceilings");
    passed &= expect(lavaBlocks > 0, "the Nether has a lava sea");
    passed &= expect(!lavaAboveSea, "lava never sits above the lava sea level");
    passed &= expect(!airBelowLavaSea,
                     "air below the lava sea level is always filled with lava");
    passed &= expect(airInCavern * 100 / cavernBlocks >= 55,
                     "the middle of the Nether is a huge open cavern");
    passed &= expect(solidAboveLava * 100 / columnsAboveLava >= 15
                     && solidAboveLava * 100 / columnsAboveLava <= 85,
                     "the lava sea level leaves both land and lava");

    const nether::SpawnPoint spawn = nether::World::findSpawnPoint(world.seed());
    const int spawnChunkX = spawn.x >= 0 ? spawn.x / 16 : (spawn.x - 15) / 16;
    const int spawnChunkZ = spawn.z >= 0 ? spawn.z / 16 : (spawn.z - 15) / 16;
    nether::Chunk spawnChunk(spawnChunkX, spawnChunkZ);
    nether::World::generateChunkData(spawnChunk, world.seed());
    const int spawnLocalX = spawn.x - spawnChunkX * 16;
    const int spawnLocalZ = spawn.z - spawnChunkZ * 16;
    passed &= expect(spawn.y > nether::World::LavaSeaLevel
                     && nether::isSolidBlock(
                         spawnChunk.get(spawnLocalX, spawn.y - 1, spawnLocalZ))
                     && spawnChunk.get(spawnLocalX, spawn.y, spawnLocalZ)
                         == nether::Block::Air
                     && spawnChunk.get(spawnLocalX, spawn.y + 1, spawnLocalZ)
                         == nether::Block::Air,
                     "the Nether spawn point is safe solid ground above the lava");

    int checkedColumns = 0;
    for (int z = 0; z < nether::Chunk::Size; ++z) {
        for (int x = 0; x < nether::Chunk::Size; ++x) {
            const int surface = nether::World::floorHeightAt(x, z, world.seed());
            if (surface <= nether::World::LavaSeaLevel) continue;
            ++checkedColumns;
            passed &= expect(nether::isSolidBlock(first.get(x, surface, z)),
                             "floorHeightAt agrees with the generated terrain");
        }
    }
    passed &= expect(checkedColumns > 0, "some columns of the first chunk have land");

    passed &= expect(first.get(-1, 0, 0) == nether::Block::Air
                     && !first.set(0, nether::Chunk::Height, 0,
                                   nether::Block::Netherrack),
                     "out-of-bounds Nether chunk access is safe");
    passed &= expect(nether::isLiquid(nether::Block::Lava)
                     && !nether::isSolidBlock(nether::Block::Lava)
                     && !nether::isSolidBlock(nether::Block::Air)
                     && nether::isSolidBlock(nether::Block::Netherrack)
                     && nether::emitsLight(nether::Block::Glowstone)
                     && nether::emitsLight(nether::Block::Lava)
                     && !nether::emitsLight(nether::Block::Netherrack),
                     "block properties distinguish solids, liquids and light sources");
    passed &= expect(nether::textureForBlock(nether::Block::Netherrack)
                         == nether::TextureTile::Netherrack
                     && nether::textureForBlock(nether::Block::NetherQuartzOre)
                         == nether::TextureTile::NetherQuartzOre
                     && nether::textureForBlock(nether::Block::SoulSand)
                         == nether::TextureTile::SoulSand
                     && nether::textureForBlock(nether::Block::Bedrock)
                         == nether::TextureTile::Bedrock
                     && nether::textureForBlock(nether::Block::SoulSoil)
                         == nether::TextureTile::SoulSoil
                     && nether::textureForBlock(nether::Block::Glowstone)
                         == nether::TextureTile::Glowstone
                     && nether::textureForBlock(nether::Block::NetherGoldOre)
                         == nether::TextureTile::NetherGoldOre
                     && nether::textureForBlock(nether::Block::Lava)
                         == nether::TextureTile::Lava
                     && nether::textureForBlock(nether::Block::Air)
                         == nether::TextureTile::None
                     && nether::destroyStageTexture(0)
                         == nether::TextureTile::DestroyStage0
                     && nether::destroyStageTexture(9)
                         == nether::TextureTile::DestroyStage9
                     && nether::destroyStageTexture(10)
                         == nether::TextureTile::None,
                     "Nether blocks and destruction progress map to their texture atlas tiles");
    passed &= expect(spawnChunk.set(spawnLocalX, spawn.y - 1, spawnLocalZ,
                                    nether::Block::Air)
                     && spawnChunk.get(spawnLocalX, spawn.y - 1, spawnLocalZ)
                         == nether::Block::Air,
                     "a mined Nether block becomes air in its chunk data");
    return passed ? 0 : 1;
}
''',
}

PATCHES = {
    'nether/NetherPlayer.hpp': [
        (r'''    void update(const PlayerInput& input, float deltaTime, float yawDegrees,
                const SolidBlockQuery& isSolid);''',
         r'''    void update(const PlayerInput& input, float deltaTime, float yawDegrees,
                const SolidBlockQuery& isSolid, bool inLiquid = false);'''),
    ],
    'nether/NetherPlayer.cpp': [
        (r'''void Player::update(const PlayerInput& input, float deltaTime, float yawDegrees,
                    const SolidBlockQuery& isSolid) {''',
         r'''void Player::update(const PlayerInput& input, float deltaTime, float yawDegrees,
                    const SolidBlockQuery& isSolid, bool inLiquid) {'''),
        (r'''    const float speed = WalkSpeed * (input.sprint ? SprintMultiplier : 1.0f);''',
         r'''    const float speed = WalkSpeed * (input.sprint ? SprintMultiplier : 1.0f)
        * (inLiquid ? 0.45f : 1.0f);'''),
        (r'''    if (input.jump && isGrounded) {
        movementVelocity.y = JumpSpeed;
        isGrounded = false;
    }
    movementVelocity.y = std::max(movementVelocity.y - Gravity * dt, -40.0f);''',
         r'''    if (inLiquid) {
        // Wading through lava: sink slowly, hold jump to swim up.
        movementVelocity.y = input.jump
            ? 4.8f : std::max(movementVelocity.y - 8.0f * dt, -2.5f);
        isGrounded = false;
    } else {
        if (input.jump && isGrounded) {
            movementVelocity.y = JumpSpeed;
            isGrounded = false;
        }
        movementVelocity.y = std::max(movementVelocity.y - Gravity * dt, -40.0f);
    }'''),
    ],
    'nether/generate_atlas.py': [
        (r'''    ("block/soul_soil.png", "Soul soil"),
''',
         r'''    ("block/soul_soil.png", "Soul soil"),
    ("block/glowstone.png", "Glowstone"),
    ("block/nether_gold_ore.png", "Nether gold ore"),
    ("block/lava_still.png", "Lava (first animation frame)"),
'''),
        (r'''        source_width = len(source[0]) // 4
''',
         r'''        source_width = len(source[0]) // 4
        if len(source) > source_width:
            # Animated textures are a vertical strip of frames: keep the first.
            source = source[:source_width]
'''),
    ],
    'nether/CMakeLists.txt': [
        (r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_soil.png"
''',
         r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_soil.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/glowstone.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_gold_ore.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/lava_still.png"
'''),
    ],
    'nether/NetherGame.cpp': [
        (r'''        if (blockAt(chunks, x, y, z) == nether::Block::Air) continue;
        target = {x, y, z};''',
         r'''        if (!nether::isSolidBlock(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};'''),
        (r'''                const int tileIndex = static_cast<int>(tile);
                for (int face = 0; face < 6; ++face) {
                    if (blockAt(chunks, originX + x + directions[face][0],
                                y + directions[face][1],
                                originZ + z + directions[face][2]) != nether::Block::Air) {
                        continue;
                    }''',
         r'''                const int tileIndex = static_cast<int>(tile);
                const bool lowerSurface = nether::isLiquid(block)
                    && blockAt(chunks, originX + x, y + 1, originZ + z)
                        == nether::Block::Air;
                for (int face = 0; face < 6; ++face) {
                    const nether::Block neighbour = blockAt(
                        chunks, originX + x + directions[face][0],
                        y + directions[face][1],
                        originZ + z + directions[face][2]);
                    // Solids show their face next to air or lava; lava only
                    // shows its face next to air.
                    if (neighbour != nether::Block::Air
                        && !(nether::isLiquid(neighbour)
                             && !nether::isLiquid(block))) {
                        continue;
                    }'''),
        (r'''                        const float py = static_cast<float>(y)
                            + corners[face][vertexIndex][1];''',
         r'''                        float cornerY = corners[face][vertexIndex][1];
                        if (lowerSurface && cornerY > 0.5f) cornerY = 0.88f;
                        const float py = static_cast<float>(y) + cornerY;'''),
        (r'''                        const float light = brightness[face];
                        vertices.push_back({px, py, pz, u, v, light, light, light});''',
         r'''                        const float light = nether::emitsLight(block)
                            ? 1.0f : brightness[face];
                        vertices.push_back({px, py, pz, u, v, light, light, light});'''),
        (r'''        if (blockAt(chunks, target.x + directions[face][0],
                    target.y + directions[face][1],
                    target.z + directions[face][2]) != nether::Block::Air) {
            continue;
        }''',
         r'''        if (nether::isSolidBlock(blockAt(chunks, target.x + directions[face][0],
                                         target.y + directions[face][1],
                                         target.z + directions[face][2]))) {
            continue;
        }'''),
        (r'''    nether::Player player({
        8.0f,
        static_cast<float>(nether::World::floorHeightAt(8, 8, Seed)) + 0.02f,
        8.0f
    });''',
         r'''    const nether::SpawnPoint spawn = nether::World::findSpawnPoint(Seed);
    nether::Player player({
        static_cast<float>(spawn.x) + 0.5f,
        static_cast<float>(spawn.y) + 0.02f,
        static_cast<float>(spawn.z) + 0.5f
    });'''),
        (r'''            return blockAt(chunks, x, y, z) != nether::Block::Air;
        };
        player.update(input, deltaTime, application.yaw, solidAt);''',
         r'''            return nether::isSolidBlock(blockAt(chunks, x, y, z));
        };
        const nether::Vec3 bodyPosition = player.position();
        const bool inLiquid = nether::isLiquid(blockAt(
            chunks, static_cast<int>(std::floor(bodyPosition.x)),
            static_cast<int>(std::floor(bodyPosition.y + 0.6f)),
            static_cast<int>(std::floor(bodyPosition.z))));
        player.update(input, deltaTime, application.yaw, solidAt, inLiquid);'''),
    ],
}


def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def restore():
    restored = 0
    for relative in sorted(set(FULL_FILES) | set(PATCHES)):
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    existing = [r for r in sorted(set(FULL_FILES) | set(PATCHES))
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): the upgrade was probably applied. Use --restore first to redo it.")

    # Work out every new file content first; write nothing until all checks pass.
    results = {}
    for relative, content in FULL_FILES.items():
        if not (ROOT / relative).is_file():
            fail(f"missing file: {relative}")
        results[relative] = content
    for relative, replacements in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from the version this script was written for; "
                     "send me the file and I will adapt the patch.\n--- looking for:\n"
                     + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    textures = ROOT / "nether" / "assets" / "textures" / "block"
    missing = [n for n in REQUIRED_TEXTURES if not (textures / n).is_file()]
    if missing:
        fail("missing textures in nether/assets/textures/block: " + ", ".join(missing))

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")

    print("\nDone. Rebuild and test:")
    print("  cmake -S nether -B build_nether && cmake --build build_nether -j")
    print("  ctest --test-dir build_nether --output-on-failure")
    print("  ./build_nether/nether/mini_nether")
    print("To undo: python3 apply_nether_caves.py --restore")


if __name__ == "__main__":
    main()
