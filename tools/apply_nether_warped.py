#!/usr/bin/env python3
"""Nether biomes, part 3: Warped Forest (huge warped fungi, nylium, plants).

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_caves.py, apply_nether_biomes.py and apply_nether_deltas.py:

    python3 apply_nether_warped.py            # apply
    python3 apply_nether_warped.py --restore  # undo, using the .before_nether_warped backups

What it changes
  nether/NetherChunk.hpp        new blocks: WarpedNylium, WarpedStem, WarpedWartBlock,
                                Shroomlight, WarpedFungus, WarpedRoots, NetherSprouts,
                                TwistingVines (+ plant); isPlant / isTargetable helpers
  nether/NetherWorld.hpp/.cpp   Warped Forest biome: rolling ground above the lava sea,
                                warped nylium floor, huge fungi (stem + wart cap + shroomlights,
                                identical across chunk borders), roots, sprouts, fungi, vines
  nether/NetherTextureAtlas.hpp 11 new tiles, per-face textures for nylium and stems
  nether/generate_atlas.py      the 11 new textures
  nether/CMakeLists.txt         atlas depends on the new textures
  nether/NetherGame.cpp         cross-shaped plants (alpha cut-out), instant breaking of plants,
                                plants break with the block under them, and the texture of every
                                side face is now upright (before, side textures were rotated 90 degrees)
  tests/NetherWorldTests.cpp    Warped Forest tests
Textures are looked up in nether/assets/textures/block/ (or copied from nether/assets/textures/).
Every changed file is first copied to <file>.before_nether_warped.
"""

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_warped"
TEXTURE_DIR = ROOT / "nether" / "assets" / "textures" / "block"
TEXTURE_PARENT = ROOT / "nether" / "assets" / "textures"
TEXTURES = (
    "warped_nylium.png", "warped_nylium_side.png", "warped_stem.png",
    "warped_stem_top.png", "warped_wart_block.png", "shroomlight.png",
    "warped_fungus.png", "warped_roots.png", "nether_sprouts.png",
    "twisting_vines.png", "twisting_vines_plant.png",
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
    Lava,
    Gravel,
    Basalt,
    Blackstone,
    WarpedNylium,
    WarpedStem,
    WarpedWartBlock,
    Shroomlight,
    WarpedFungus,
    WarpedRoots,
    NetherSprouts,
    TwistingVines,       // the growing tip of a twisting vine
    TwistingVinesPlant   // the body below the tip
};

inline bool isLiquid(Block block) { return block == Block::Lava; }
// Cross-shaped vegetation: no collision, breaks instantly, never hides a face.
inline bool isPlant(Block block) {
    return block == Block::WarpedFungus || block == Block::WarpedRoots
        || block == Block::NetherSprouts || block == Block::TwistingVines
        || block == Block::TwistingVinesPlant;
}
// Full blocks that collide with the player and hide the faces next to them.
inline bool isSolidBlock(Block block) {
    return block != Block::Air && !isLiquid(block) && !isPlant(block);
}
// Anything the player can aim at and mine (everything except air and liquids).
inline bool isTargetable(Block block) {
    return block != Block::Air && !isLiquid(block);
}
inline bool emitsLight(Block block) {
    return block == Block::Glowstone || block == Block::Lava
        || block == Block::Shroomlight;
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

enum class Biome : unsigned char {
    NetherWastes,
    SoulSandValley,
    BasaltDeltas,
    WarpedForest
};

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
    // Biome of a column; the terrain blends smoothly across biome borders.
    static Biome biomeAt(int worldX, int worldZ, std::uint64_t seed);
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

// 0 in the Nether Wastes, 1 deep inside a Soul Sand Valley; used both for the
// terrain shape (smooth) and for the biome of a column (weight > 0.5).
float soulValleyWeight(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float value = noise2(seed, x / 90.0f, z / 90.0f, 51U) * 0.75f
        + noise2(seed, x / 38.0f, z / 38.0f, 52U) * 0.25f;
    return smooth(clamp01((value - 0.0f) / 0.22f));
}

// 0 outside, 1 deep inside Basalt Deltas. Valleys take priority.
float basaltDeltasWeight(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float value = noise2(seed, x / 95.0f, z / 95.0f, 53U) * 0.75f
        + noise2(seed, x / 40.0f, z / 40.0f, 54U) * 0.25f;
    return smooth(clamp01((value - 0.02f) / 0.22f))
        * (1.0f - soulValleyWeight(seed, worldX, worldZ));
}

// 0 outside, 1 deep inside a Warped Forest. Valleys and deltas take priority.
float warpedForestWeight(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float value = noise2(seed, x / 85.0f, z / 85.0f, 55U) * 0.75f
        + noise2(seed, x / 36.0f, z / 36.0f, 56U) * 0.25f;
    return smooth(clamp01((value - 0.02f) / 0.22f))
        * (1.0f - soulValleyWeight(seed, worldX, worldZ))
        * (1.0f - basaltDeltasWeight(seed, worldX, worldZ));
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

    // Soul Sand Valleys have a flatter, higher floor (no lava lakes) and a
    // calmer ceiling than the Nether Wastes. Basalt Deltas have a rugged floor
    // that dips under the lava sea level and sprouts basalt pillars.
    const float valley = soulValleyWeight(seed, worldX, worldZ);
    const float deltas = basaltDeltasWeight(seed, worldX, worldZ);
    const float warped = warpedForestWeight(seed, worldX, worldZ);
    const float floorBroad = noise2(seed, x / 70.0f, z / 70.0f, 21U) * 15.0f;
    const float floorDetail = noise2(seed, x / 28.0f, z / 28.0f, 22U) * 6.0f;
    float floorShift = lerp(floorBroad + floorDetail,
                            8.0f + floorDetail * 0.5f, valley);
    floorShift = lerp(floorShift, -5.0f + floorBroad * 0.3f + floorDetail * 1.8f
                                      + noise2(seed, x / 12.0f, z / 12.0f, 62U) * 4.0f,
                      deltas);
    // Warped Forests: rolling ground a little above the lava sea.
    floorShift = lerp(floorShift, 6.0f + floorDetail * 0.7f, warped);
    const float ceilingShift = (noise2(seed, x / 60.0f, z / 60.0f, 23U) * 14.0f
        + noise2(seed, x / 24.0f, z / 24.0f, 24U) * 5.0f)
        * lerp(1.0f, 0.6f, valley) * lerp(1.0f, 0.75f, warped);

    const float lowT = clamp01(1.0f - (yf - floorShift) / 34.0f);
    const float highT = clamp01(1.0f - ((static_cast<float>(Chunk::Height - 1)
                                         - yf) + ceilingShift) / 30.0f);
    float bias = smooth(lowT) * 1.6f + smooth(highT) * 1.6f - 0.16f;
    const float pillar = smooth(clamp01(
        (noise2(seed, x / 7.0f, z / 7.0f, 61U) - 0.34f) / 0.08f));
    bias += deltas * pillar * clamp01((84.0f - yf) / 12.0f) * 2.6f;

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


// ---------------------------------------------------------------------------
// Warped Forest vegetation
// ---------------------------------------------------------------------------

constexpr int TreeCell = 7;   // one huge fungus per 7x7 cell at most
constexpr int TreeReach = 5;  // how far a cap can reach sideways from its trunk

// First air block above the lowest standing surface (above the lava sea) in a
// column that has `clearance` free blocks overhead, or -1. It uses the same
// terrain density as the chunk generator, so every chunk that needs this column
// agrees on the answer without looking at its neighbours.
int standingSurface(std::uint64_t seed, int worldX, int worldZ, int clearance) {
    const int cellX = floorDivide(worldX, CellSize);
    const int cellZ = floorDivide(worldZ, CellSize);
    float column[2][2][GridY];
    for (int dz = 0; dz < 2; ++dz) {
        for (int dx = 0; dx < 2; ++dx) {
            for (int gy = 0; gy < GridY; ++gy) {
                column[dz][dx][gy] = cornerDensity(
                    seed, (cellX + dx) * CellSize, gy * CellSize,
                    (cellZ + dz) * CellSize);
            }
        }
    }
    const float tx = static_cast<float>(worldX - cellX * CellSize) / CellSize;
    const float tz = static_cast<float>(worldZ - cellZ * CellSize) / CellSize;
    const auto density = [&](int y) {
        const int cy = y / CellSize;
        const float ty = static_cast<float>(y % CellSize) / CellSize;
        const std::array<float, 8> corners = {
            column[0][0][cy], column[0][1][cy], column[0][0][cy + 1],
            column[0][1][cy + 1], column[1][0][cy], column[1][1][cy],
            column[1][0][cy + 1], column[1][1][cy + 1]
        };
        return densityFromCorners(corners, tx, ty, tz);
    };
    for (int y = World::LavaSeaLevel + 1; y + clearance < Chunk::Height - 2; ++y) {
        if (density(y - 1) <= 0.0f) continue;
        bool clear = true;
        for (int k = 0; k < clearance && clear; ++k) clear = density(y + k) <= 0.0f;
        if (clear) return y;
    }
    return -1;
}

void placeIfAir(Chunk& chunk, int worldX, int y, int worldZ, Block block) {
    const int localX = worldX - chunk.chunkX() * Chunk::Size;
    const int localZ = worldZ - chunk.chunkZ() * Chunk::Size;
    if (localX < 0 || localX >= Chunk::Size || localZ < 0 || localZ >= Chunk::Size) {
        return;
    }
    if (chunk.get(localX, y, localZ) == Block::Air) chunk.set(localX, y, localZ, block);
}

// Huge warped fungi: a stem topped by a wart-block cap with shroomlights under it.
// Trees are decided per 7x7 cell from world coordinates only, so trees that cross
// a chunk border are identical in both chunks.
void growWarpedFungi(Chunk& chunk, std::uint64_t seed) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const int firstCellX = floorDivide(originX - TreeReach, TreeCell);
    const int lastCellX = floorDivide(originX + Chunk::Size + TreeReach, TreeCell);
    const int firstCellZ = floorDivide(originZ - TreeReach, TreeCell);
    const int lastCellZ = floorDivide(originZ + Chunk::Size + TreeReach, TreeCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const std::uint32_t cell = blockHash(seed + 0x7ee5ULL, cellX, 7, cellZ);
            if (cell % 100U >= 62U) continue;  // not every cell has a tree
            const int baseX = cellX * TreeCell + static_cast<int>((cell >> 8U) % TreeCell);
            const int baseZ = cellZ * TreeCell + static_cast<int>((cell >> 16U) % TreeCell);
            if (baseX < originX - TreeReach || baseX >= originX + Chunk::Size + TreeReach
                || baseZ < originZ - TreeReach
                || baseZ >= originZ + Chunk::Size + TreeReach) {
                continue;
            }
            if (World::biomeAt(baseX, baseZ, seed) != Biome::WarpedForest) continue;
            const int height = 6 + static_cast<int>((cell >> 24U) % 6U);  // 6..11
            const int baseY = standingSurface(seed, baseX, baseZ, height + 6);
            if (baseY < 0) continue;

            for (int y = baseY; y < baseY + height; ++y) {
                placeIfAir(chunk, baseX, y, baseZ, Block::WarpedStem);
            }
            const int top = baseY + height;
            struct Layer { int dy; float radius; };
            const Layer layers[] = {{-1, 3.3f}, {0, 3.7f}, {1, 2.7f}, {2, 1.6f}};
            for (const Layer& layer : layers) {
                const int reach = static_cast<int>(std::ceil(layer.radius));
                for (int dz = -reach; dz <= reach; ++dz) {
                    for (int dx = -reach; dx <= reach; ++dx) {
                        const float distance2 = static_cast<float>(dx * dx + dz * dz);
                        if (distance2 > layer.radius * layer.radius) continue;
                        if (dx == 0 && dz == 0 && layer.dy < 0) continue;  // the stem
                        const std::uint32_t value =
                            blockHash(seed, baseX + dx, top + layer.dy, baseZ + dz);
                        const bool rim = distance2 > (layer.radius - 1.2f) * (layer.radius - 1.2f);
                        if (rim && value % 9U == 0U) continue;  // ragged edge
                        const bool light = layer.dy <= 0 && rim && value % 4U == 1U;
                        placeIfAir(chunk, baseX + dx, top + layer.dy, baseZ + dz,
                                   light ? Block::Shroomlight : Block::WarpedWartBlock);
                    }
                }
            }
            // Shroomlights hanging under the edge of the cap.
            for (int dz = -4; dz <= 4; ++dz) {
                for (int dx = -4; dx <= 4; ++dx) {
                    const int distance2 = dx * dx + dz * dz;
                    if (distance2 < 6 || distance2 > 11) continue;
                    if (blockHash(seed + 0x51ULL, baseX + dx, top, baseZ + dz) % 6U != 0U) {
                        continue;
                    }
                    placeIfAir(chunk, baseX + dx, top - 2, baseZ + dz, Block::Shroomlight);
                }
            }
        }
    }
}

// Ground cover on warped nylium: roots, sprouts, fungi and twisting vines.
void growWarpedGroundCover(Chunk& chunk, std::uint64_t seed) {
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = chunk.chunkX() * Chunk::Size + localX;
            const int worldZ = chunk.chunkZ() * Chunk::Size + localZ;
            for (int y = World::LavaSeaLevel + 1; y < Chunk::Height - 8; ++y) {
                if (chunk.get(localX, y, localZ) != Block::WarpedNylium
                    || chunk.get(localX, y + 1, localZ) != Block::Air) {
                    continue;
                }
                const std::uint32_t value = blockHash(seed + 0x6a5ULL, worldX, y, worldZ);
                const std::uint32_t roll = value % 100U;
                if (roll < 9U) {
                    chunk.set(localX, y + 1, localZ, Block::WarpedRoots);
                } else if (roll < 14U) {
                    chunk.set(localX, y + 1, localZ, Block::NetherSprouts);
                } else if (roll < 16U) {
                    chunk.set(localX, y + 1, localZ, Block::WarpedFungus);
                } else if (roll < 19U) {
                    const int length = 1 + static_cast<int>((value >> 8U) % 4U);
                    for (int k = 0; k < length; ++k) {
                        if (chunk.get(localX, y + 1 + k, localZ) != Block::Air) break;
                        chunk.set(localX, y + 1 + k, localZ,
                                  k == length - 1 ? Block::TwistingVines
                                                  : Block::TwistingVinesPlant);
                    }
                }
            }
        }
    }
}

}

Biome World::biomeAt(int worldX, int worldZ, std::uint64_t seed) {
    if (soulValleyWeight(seed, worldX, worldZ) > 0.5f) return Biome::SoulSandValley;
    if (basaltDeltasWeight(seed, worldX, worldZ) > 0.5f) return Biome::BasaltDeltas;
    if (warpedForestWeight(seed, worldX, worldZ) > 0.5f) return Biome::WarpedForest;
    return Biome::NetherWastes;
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
            const Biome biome = biomeAt(worldX, worldZ, seed);
            const bool deltas = biome == Biome::BasaltDeltas;
            const bool warpedForest = biome == Biome::WarpedForest;
            const float shellNoise = noise2(seed, static_cast<float>(worldX) / 14.0f,
                                            static_cast<float>(worldZ) / 14.0f, 63U);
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
                } else if (const float density = densityFromCorners(corners, tx, ty, tz);
                           density > 0.0f) {
                    if (deltas && density < 0.16f) {
                        // Every exposed surface of the deltas is a basalt /
                        // blackstone shell, walls and ceilings included.
                        const bool mixed = std::abs(shellNoise - 0.08f) < 0.06f;
                        const bool blackstone = mixed
                            ? blockHash(seed, worldX, y, worldZ) % 2U == 0U
                            : shellNoise > 0.08f;
                        block = blackstone ? Block::Blackstone : Block::Basalt;
                    } else {
                        block = oreFor(seed, worldX, y, worldZ);
                    }
                } else if (y <= LavaSeaLevel) {
                    block = Block::Lava;
                }
                chunk.set(localX, y, localZ, block);
            }

            // Surface blocks depend on the biome.
            //  - Soul Sand Valley: soul sand and soul soil patches, 3 blocks deep.
            //  - Nether Wastes: gravel patches and a few soul sand / soil spots.
            const bool valley = biome == Biome::SoulSandValley;
            const float patchNoise = noise2(seed, static_cast<float>(worldX) / 18.0f,
                                            static_cast<float>(worldZ) / 18.0f, 32U);
            const float gravelNoise = noise2(seed, static_cast<float>(worldX) / 9.0f,
                                             static_cast<float>(worldZ) / 9.0f, 33U);
            for (int y = LavaSeaLevel + 1; y < Chunk::Height - 1; ++y) {
                if (chunk.get(localX, y, localZ) != Block::Netherrack
                    || chunk.get(localX, y + 1, localZ) != Block::Air) {
                    continue;
                }
                const std::uint32_t value = blockHash(seed, worldX, y, worldZ);
                Block top = Block::Netherrack;
                int depth = 1;
                if (valley) {
                    const bool mixed = std::abs(patchNoise) < 0.08f;
                    const bool soil = mixed ? value % 2U == 0U : patchNoise > 0.0f;
                    top = soil ? Block::SoulSoil : Block::SoulSand;
                    depth = 3;
                } else if (deltas) {
                    continue;
                } else if (warpedForest) {
                    top = Block::WarpedNylium;
                    depth = 1;
                } else if (gravelNoise > 0.42f) {
                    top = Block::Gravel;
                    depth = 2;
                } else if (soulNoise > 0.46f) {
                    top = value % 2U == 0U ? Block::SoulSand : Block::SoulSoil;
                }
                if (top == Block::Netherrack) continue;
                for (int d = 0; d < depth; ++d) {
                    if (chunk.get(localX, y - d, localZ) != Block::Netherrack) break;
                    chunk.set(localX, y - d, localZ, top);
                }
            }
            for (int y = Chunk::Height - 3;
                 !valley && !deltas && !warpedForest && y > LavaSeaLevel + 6; --y) {
                if (chunk.get(localX, y, localZ) != Block::Netherrack
                    || !isSolidBlock(chunk.get(localX, y + 1, localZ))
                    || chunk.get(localX, y - 1, localZ) != Block::Air) {
                    continue;
                }
                const float cluster = noise3(seed, static_cast<float>(worldX) / 7.0f,
                                             static_cast<float>(y) / 7.0f,
                                             static_cast<float>(worldZ) / 7.0f, 41U);
                if (cluster < 0.68f) continue;
                const int length = 1 + static_cast<int>(
                    (cluster - 0.68f) * 12.0f
                    + static_cast<float>(blockHash(seed, worldX, y, worldZ) % 3U));
                chunk.set(localX, y, localZ, Block::Glowstone);
                for (int d = 1; d <= std::min(length, 5); ++d) {
                    if (chunk.get(localX, y - d, localZ) != Block::Air) break;
                    chunk.set(localX, y - d, localZ, Block::Glowstone);
                }
            }
        }
    }
    growWarpedFungi(chunk, seed);
    growWarpedGroundCover(chunk, seed);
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
    Gravel,
    BasaltSide,
    BasaltTop,
    Blackstone,
    BlackstoneTop,
    WarpedNyliumTop,
    WarpedNyliumSide,
    WarpedStem,
    WarpedStemTop,
    WarpedWartBlock,
    Shroomlight,
    WarpedFungus,
    WarpedRoots,
    NetherSprouts,
    TwistingVines,
    TwistingVinesPlant,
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
    case Block::Gravel: return TextureTile::Gravel;
    case Block::Basalt: return TextureTile::BasaltSide;
    case Block::Blackstone: return TextureTile::Blackstone;
    case Block::WarpedNylium: return TextureTile::WarpedNyliumSide;
    case Block::WarpedStem: return TextureTile::WarpedStem;
    case Block::WarpedWartBlock: return TextureTile::WarpedWartBlock;
    case Block::Shroomlight: return TextureTile::Shroomlight;
    case Block::WarpedFungus: return TextureTile::WarpedFungus;
    case Block::WarpedRoots: return TextureTile::WarpedRoots;
    case Block::NetherSprouts: return TextureTile::NetherSprouts;
    case Block::TwistingVines: return TextureTile::TwistingVines;
    case Block::TwistingVinesPlant: return TextureTile::TwistingVinesPlant;
    case Block::Air: return TextureTile::None;
    }
    return TextureTile::None;
}

// Face order matches the mesher: 0 = -x, 1 = +x, 2 = top, 3 = bottom, 4 = -z, 5 = +z.
inline TextureTile textureForBlockFace(Block block, int face) {
    const bool topOrBottom = face == 2 || face == 3;
    if (block == Block::Basalt && topOrBottom) return TextureTile::BasaltTop;
    if (block == Block::Blackstone && topOrBottom) return TextureTile::BlackstoneTop;
    if (block == Block::WarpedStem && topOrBottom) return TextureTile::WarpedStemTop;
    if (block == Block::WarpedNylium) {
        if (face == 2) return TextureTile::WarpedNyliumTop;
        if (face == 3) return TextureTile::Netherrack;
    }
    return textureForBlock(block);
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
    bool foundGravel = false;
    bool foundValley = false;
    bool foundWastes = false;
    bool valleyHasGlowstoneOrGravel = false;
    bool foundDeltas = false;
    bool foundBasalt = false;
    bool foundBlackstone = false;
    bool basaltOutsideDeltas = false;
    bool deltasHaveOtherBiomeBlocks = false;
    long deltaSurfaces = 0;
    long deltaShellSurfaces = 0;
    bool foundWarped = false;
    bool foundStem = false;
    bool foundWart = false;
    bool foundShroomlight = false;
    bool foundFungus = false;
    bool foundRoots = false;
    bool foundSprouts = false;
    bool foundVineTip = false;
    bool nyliumOutsideWarped = false;
    bool plantOnWrongGround = false;
    bool stemOnNothing = false;
    long warpedSurfaces = 0;
    long warpedNyliumSurfaces = 0;
    long valleySurfaces = 0;
    long valleySoilSurfaces = 0;
    bool airBelowLavaSea = false;
    bool lavaAboveSea = false;
    bool glowstoneHangsFromCeiling = true;
    for (int chunkZ = -3; chunkZ <= 3; ++chunkZ) {
        for (int chunkX = -3; chunkX <= 3; ++chunkX) {
            nether::Chunk sample(chunkX, chunkZ);
            nether::World::generateChunkData(sample, world.seed());
            for (int z = 0; z < nether::Chunk::Size; ++z) {
                for (int x = 0; x < nether::Chunk::Size; ++x) {
                    const bool valley = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::SoulSandValley;
                    const bool deltas = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::BasaltDeltas;
                    const bool warpedColumn = nether::World::biomeAt(
                        chunkX * nether::Chunk::Size + x,
                        chunkZ * nether::Chunk::Size + z, world.seed())
                        == nether::Biome::WarpedForest;
                    foundValley = foundValley || valley;
                    foundDeltas = foundDeltas || deltas;
                    foundWarped = foundWarped || warpedColumn;
                    foundWastes = foundWastes || (!valley && !deltas && !warpedColumn);
                    for (int y = 0; y < nether::Chunk::Height; ++y) {
                        const nether::Block block = sample.get(x, y, z);
                        foundGravel = foundGravel || block == nether::Block::Gravel;
                        foundStem = foundStem || block == nether::Block::WarpedStem;
                        foundWart = foundWart || block == nether::Block::WarpedWartBlock;
                        foundShroomlight = foundShroomlight
                            || block == nether::Block::Shroomlight;
                        foundFungus = foundFungus || block == nether::Block::WarpedFungus;
                        foundRoots = foundRoots || block == nether::Block::WarpedRoots;
                        foundSprouts = foundSprouts
                            || block == nether::Block::NetherSprouts;
                        foundVineTip = foundVineTip
                            || block == nether::Block::TwistingVines;
                        if (block == nether::Block::WarpedNylium && !warpedColumn) {
                            nyliumOutsideWarped = true;
                        }
                        if (nether::isPlant(block)) {
                            const nether::Block below = sample.get(x, y - 1, z);
                            if (below != nether::Block::WarpedNylium
                                && below != nether::Block::TwistingVinesPlant) {
                                plantOnWrongGround = true;
                            }
                        }
                        if (block == nether::Block::WarpedStem) {
                            // A stem always stands on the ground or on more stem.
                            const nether::Block below = sample.get(x, y - 1, z);
                            if (y > 0 && below != nether::Block::WarpedStem
                                && !nether::isSolidBlock(below)) {
                                stemOnNothing = true;
                            }
                        }
                        if (warpedColumn && y > nether::World::LavaSeaLevel
                            && (block == nether::Block::WarpedNylium
                                || block == nether::Block::Netherrack)
                            && (sample.get(x, y + 1, z) == nether::Block::Air
                                || nether::isPlant(sample.get(x, y + 1, z)))) {
                            ++warpedSurfaces;
                            if (block == nether::Block::WarpedNylium) ++warpedNyliumSurfaces;
                        }
                        foundBasalt = foundBasalt || block == nether::Block::Basalt;
                        foundBlackstone = foundBlackstone
                            || block == nether::Block::Blackstone;
                        if (!deltas && (block == nether::Block::Basalt
                                        || block == nether::Block::Blackstone)) {
                            basaltOutsideDeltas = true;
                        }
                        if (deltas && (block == nether::Block::Glowstone
                                       || block == nether::Block::Gravel
                                       || block == nether::Block::SoulSand
                                       || block == nether::Block::SoulSoil)) {
                            deltasHaveOtherBiomeBlocks = true;
                        }
                        if (deltas && y > nether::World::LavaSeaLevel
                            && nether::isSolidBlock(block)
                            && block != nether::Block::Bedrock
                            && sample.get(x, y + 1, z) == nether::Block::Air) {
                            ++deltaSurfaces;
                            if (block == nether::Block::Basalt
                                || block == nether::Block::Blackstone) {
                                ++deltaShellSurfaces;
                            }
                        }
                        if (valley && (block == nether::Block::Glowstone
                                       || block == nether::Block::Gravel)) {
                            valleyHasGlowstoneOrGravel = true;
                        }
                        if (valley && y > nether::World::LavaSeaLevel
                            && nether::isSolidBlock(block)
                            && block != nether::Block::Bedrock
                            && sample.get(x, y + 1, z) == nether::Block::Air) {
                            ++valleySurfaces;
                            if (block == nether::Block::SoulSand
                                || block == nether::Block::SoulSoil) {
                                ++valleySoilSurfaces;
                            }
                        }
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
    passed &= expect(foundGravel, "Nether Wastes floors have gravel patches");
    passed &= expect(foundValley && foundWastes,
                     "both the Nether Wastes and Soul Sand Valley biomes generate");
    passed &= expect(!valleyHasGlowstoneOrGravel,
                     "Soul Sand Valleys have no glowstone or gravel");
    passed &= expect(valleySurfaces > 0
                     && valleySoilSurfaces * 100 / valleySurfaces >= 85,
                     "Soul Sand Valley floors are soul sand and soul soil");
    passed &= expect(foundDeltas && foundBasalt && foundBlackstone,
                     "Basalt Deltas generate basalt and blackstone");
    passed &= expect(!basaltOutsideDeltas,
                     "basalt and blackstone only appear inside Basalt Deltas");
    passed &= expect(!deltasHaveOtherBiomeBlocks,
                     "Basalt Deltas have no glowstone, gravel or soul blocks");
    passed &= expect(deltaSurfaces > 0 && deltaShellSurfaces * 100 / deltaSurfaces >= 90,
                     "Basalt Deltas surfaces are basalt and blackstone");
    passed &= expect(foundWarped && foundStem && foundWart && foundShroomlight,
                     "Warped Forests grow huge fungi: stems, wart blocks and shroomlights");
    passed &= expect(foundFungus && foundRoots && foundSprouts && foundVineTip,
                     "Warped Forest floors have fungi, roots, sprouts and twisting vines");
    passed &= expect(!nyliumOutsideWarped,
                     "warped nylium only covers the ground inside Warped Forests");
    passed &= expect(!plantOnWrongGround,
                     "plants only grow on warped nylium or on their own vine");
    passed &= expect(!stemOnNothing, "warped fungus stems never float");
    passed &= expect(warpedSurfaces > 0 && warpedNyliumSurfaces * 100 / warpedSurfaces >= 90,
                     "Warped Forest ground is warped nylium");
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
    passed &= expect(nether::isPlant(nether::Block::WarpedRoots)
                     && !nether::isSolidBlock(nether::Block::WarpedRoots)
                     && nether::isTargetable(nether::Block::WarpedRoots)
                     && !nether::isTargetable(nether::Block::Lava)
                     && !nether::isTargetable(nether::Block::Air)
                     && nether::isSolidBlock(nether::Block::WarpedStem)
                     && nether::emitsLight(nether::Block::Shroomlight),
                     "plants are passable and mineable, shroomlight glows");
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
                     && nether::textureForBlock(nether::Block::Gravel)
                         == nether::TextureTile::Gravel
                     && nether::textureForBlock(nether::Block::Basalt)
                         == nether::TextureTile::BasaltSide
                     && nether::textureForBlock(nether::Block::Blackstone)
                         == nether::TextureTile::Blackstone
                     && nether::textureForBlockFace(nether::Block::Basalt, 2)
                         == nether::TextureTile::BasaltTop
                     && nether::textureForBlockFace(nether::Block::Basalt, 3)
                         == nether::TextureTile::BasaltTop
                     && nether::textureForBlockFace(nether::Block::Basalt, 0)
                         == nether::TextureTile::BasaltSide
                     && nether::textureForBlockFace(nether::Block::Blackstone, 2)
                         == nether::TextureTile::BlackstoneTop
                     && nether::textureForBlockFace(nether::Block::Netherrack, 2)
                         == nether::TextureTile::Netherrack
                     && nether::textureForBlockFace(nether::Block::WarpedNylium, 2)
                         == nether::TextureTile::WarpedNyliumTop
                     && nether::textureForBlockFace(nether::Block::WarpedNylium, 3)
                         == nether::TextureTile::Netherrack
                     && nether::textureForBlockFace(nether::Block::WarpedNylium, 0)
                         == nether::TextureTile::WarpedNyliumSide
                     && nether::textureForBlockFace(nether::Block::WarpedStem, 2)
                         == nether::TextureTile::WarpedStemTop
                     && nether::textureForBlockFace(nether::Block::WarpedStem, 5)
                         == nether::TextureTile::WarpedStem
                     && nether::textureForBlock(nether::Block::Shroomlight)
                         == nether::TextureTile::Shroomlight
                     && nether::textureForBlock(nether::Block::TwistingVines)
                         == nether::TextureTile::TwistingVines
                     && nether::textureForBlock(nether::Block::TwistingVinesPlant)
                         == nether::TextureTile::TwistingVinesPlant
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
    'nether/NetherGame.cpp': [
        (r'''    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
''',
         r'''    vec4 texel = useTexture == 1 ? texture(atlas, textureUv) : vec4(1.0);
    if (texel.a < 0.1) discard;
'''),
        (r'''std::vector<Vertex> buildChunkVertices(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    int chunkX, int chunkZ) {''',
         r'''// Texture coordinates (0..1, v pointing down the image) of a block corner on a
// face. Side faces keep the texture upright and unmirrored seen from outside.
void faceUv(int face, float cornerX, float cornerY, float cornerZ, float& u, float& v) {
    switch (face) {
    case 0: u = cornerZ; v = 1.0f - cornerY; break;         // -x
    case 1: u = 1.0f - cornerZ; v = 1.0f - cornerY; break;  // +x
    case 4: u = 1.0f - cornerX; v = 1.0f - cornerY; break;  // -z
    case 5: u = cornerX; v = 1.0f - cornerY; break;         // +z
    default: u = cornerX; v = cornerZ; break;               // top and bottom
    }
}

// Roots, fungi, sprouts and vines are two crossing vertical quads.
void appendPlantVertices(std::vector<Vertex>& vertices, int worldX, int y, int worldZ,
                         int tileIndex) {
    constexpr float cellSize = 20.0f;
    const int tileColumn = tileIndex % nether::TextureAtlasColumns;
    const int tileRow = tileIndex / nether::TextureAtlasColumns;
    struct Plane { float x0; float z0; float x1; float z1; };
    const Plane planes[2] = {{0.1f, 0.1f, 0.9f, 0.9f}, {0.9f, 0.1f, 0.1f, 0.9f}};
    const float ys[4] = {0.0f, 1.0f, 1.0f, 0.0f};
    const float us[4] = {0.0f, 0.0f, 1.0f, 1.0f};
    const float vs[4] = {1.0f, 0.0f, 0.0f, 1.0f};
    const int order[6] = {0, 1, 2, 2, 3, 0};
    for (const Plane& plane : planes) {
        const float xs[4] = {plane.x0, plane.x0, plane.x1, plane.x1};
        const float zs[4] = {plane.z0, plane.z0, plane.z1, plane.z1};
        for (int i : order) {
            const float u = (static_cast<float>(tileColumn) * cellSize + 2.0f
                             + us[i] * 15.0f)
                / (static_cast<float>(nether::TextureAtlasColumns) * cellSize);
            const float v = (static_cast<float>(tileRow) * cellSize + 2.0f
                             + vs[i] * 15.0f)
                / (static_cast<float>(nether::TextureAtlasRows) * cellSize);
            vertices.push_back({static_cast<float>(worldX) + xs[i],
                                static_cast<float>(y) + ys[i],
                                static_cast<float>(worldZ) + zs[i], u, v,
                                0.95f, 0.95f, 0.95f});
        }
    }
}

std::vector<Vertex> buildChunkVertices(
    const std::unordered_map<ChunkPosition, RenderChunk, ChunkPositionHash>& chunks,
    int chunkX, int chunkZ) {'''),
        (r'''                if (tile == nether::TextureTile::None) continue;
                const bool lowerSurface''',
         r'''                if (tile == nether::TextureTile::None) continue;
                if (nether::isPlant(block)) {
                    appendPlantVertices(vertices, originX + x, y, originZ + z,
                                        static_cast<int>(tile));
                    continue;
                }
                const bool lowerSurface'''),
        (r'''                    // Solids show their face next to air or lava; lava only
                    // shows its face next to air.
                    if (neighbour != nether::Block::Air
                        && !(nether::isLiquid(neighbour)
                             && !nether::isLiquid(block))) {
                        continue;
                    }''',
         r'''                    // A face is hidden by a full solid block, and lava hides
                    // lava; air and plants never hide anything.
                    if (nether::isSolidBlock(neighbour)
                        || (nether::isLiquid(neighbour) && nether::isLiquid(block))) {
                        continue;
                    }'''),
        (r'''                        constexpr float uOffsets[4] = {0.0f, 15.0f, 15.0f, 0.0f};
                        constexpr float vOffsets[4] = {17.0f, 17.0f, 2.0f, 2.0f};
                        const float u = (uvX + uOffsets[vertexIndex])
                            / (nether::TextureAtlasColumns * cellSize);
                        const float v = (tileRow * cellSize + vOffsets[vertexIndex])
                            / (nether::TextureAtlasRows * cellSize);
                        const float light = nether::emitsLight(block)''',
         r'''                        float faceU = 0.0f;
                        float faceV = 0.0f;
                        faceUv(face, corners[face][vertexIndex][0],
                               corners[face][vertexIndex][1],
                               corners[face][vertexIndex][2], faceU, faceV);
                        const float u = (uvX + faceU * 15.0f)
                            / (nether::TextureAtlasColumns * cellSize);
                        const float v = (static_cast<float>(tileRow) * cellSize + 2.0f
                                         + faceV * 15.0f)
                            / (nether::TextureAtlasRows * cellSize);
                        const float light = nether::emitsLight(block)'''),
        (r'''        if (!nether::isSolidBlock(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};''',
         r'''        if (!nether::isTargetable(blockAt(chunks, x, y, z))) continue;
        target = {x, y, z};'''),
        (r'''            application.breakProgress += deltaTime;
            constexpr float BreakDuration = 0.9f;
            if (application.breakProgress >= BreakDuration) {''',
         r'''            application.breakProgress += deltaTime;
            const float BreakDuration = nether::isPlant(blockAt(
                chunks, aimedBlock.x, aimedBlock.y, aimedBlock.z)) ? 0.0f : 0.9f;
            if (application.breakProgress >= BreakDuration) {'''),
        (r'''                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
''',
         r'''                    if (chunkIt->second.data->set(localX, aimedBlock.y, localZ,
                                                  nether::Block::Air)) {
                        // Plants standing on the broken block break with it.
                        for (int plantY = aimedBlock.y + 1;
                             plantY < nether::Chunk::Height
                             && nether::isPlant(chunkIt->second.data->get(
                                    localX, plantY, localZ));
                             ++plantY) {
                            chunkIt->second.data->set(localX, plantY, localZ,
                                                      nether::Block::Air);
                        }
'''),
    ],
    'nether/generate_atlas.py': [
        (r'''    ("block/blackstone_top.png", "Blackstone top and bottom"),
''',
         r'''    ("block/blackstone_top.png", "Blackstone top and bottom"),
    ("block/warped_nylium.png", "Warped nylium top"),
    ("block/warped_nylium_side.png", "Warped nylium side"),
    ("block/warped_stem.png", "Warped stem side"),
    ("block/warped_stem_top.png", "Warped stem top and bottom"),
    ("block/warped_wart_block.png", "Warped wart block"),
    ("block/shroomlight.png", "Shroomlight"),
    ("block/warped_fungus.png", "Warped fungus"),
    ("block/warped_roots.png", "Warped roots"),
    ("block/nether_sprouts.png", "Nether sprouts"),
    ("block/twisting_vines.png", "Twisting vines tip"),
    ("block/twisting_vines_plant.png", "Twisting vines plant"),
'''),
    ],
    'nether/CMakeLists.txt': [
        (r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
''',
         r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/blackstone_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_nylium.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_nylium_side.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_stem.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_stem_top.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_wart_block.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/shroomlight.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_fungus.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/warped_roots.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/nether_sprouts.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/twisting_vines_plant.png"
'''),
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
    chunk_header = ROOT / "nether" / "NetherChunk.hpp"
    if not chunk_header.is_file() or "Blackstone" not in chunk_header.read_text():
        fail("apply_nether_caves.py, apply_nether_biomes.py and apply_nether_deltas.py "
             "must be applied first")
    existing = [r for r in sorted(set(FULL_FILES) | set(PATCHES))
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    if existing:
        fail("backups already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    results = dict(FULL_FILES)
    for relative, replacements in PATCHES.items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    missing = []
    for name in TEXTURES:
        if (TEXTURE_DIR / name).is_file():
            continue
        if (TEXTURE_PARENT / name).is_file():
            shutil.copyfile(TEXTURE_PARENT / name, TEXTURE_DIR / name)
            print(f"copied {name} into nether/assets/textures/block/")
        else:
            missing.append(name)
    if missing:
        fail("missing textures: " + ", ".join(missing)
             + " (put them in nether/assets/textures/block/)")

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")

    print("\nDone. Rebuild and test; look for the huge warped fungi in a Warped Forest.")
    print("To undo: python3 apply_nether_warped.py --restore")


if __name__ == "__main__":
    main()
