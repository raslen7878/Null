#include "NetherWorld.hpp"
#include "NetherFortress.hpp"
#include "NetherFossilData.hpp"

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
    return smooth(clamp01((value - 0.08f) / 0.22f));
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
[[maybe_unused]] float warpedForestWeight(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float value = noise2(seed, x / 85.0f, z / 85.0f, 55U) * 0.75f
        + noise2(seed, x / 36.0f, z / 36.0f, 56U) * 0.25f;
    return smooth(clamp01((value - 0.02f) / 0.22f))
        * (1.0f - soulValleyWeight(seed, worldX, worldZ))
        * (1.0f - basaltDeltasWeight(seed, worldX, worldZ));
}

struct BiomeWeights {
    float valley;
    float deltas;
    float warped;
    float crimson;
};

// All biome weights of a column in one pass. The single-biome functions above
// recompute each other, which is slow inside the terrain loop. The raw noise
// formulas below must match them; biome priority is valley, deltas, warped, crimson.
BiomeWeights biomeWeights(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float valley = soulValleyWeight(seed, worldX, worldZ);
    const float deltasRaw = smooth(clamp01(
        (noise2(seed, x / 95.0f, z / 95.0f, 53U) * 0.75f
         + noise2(seed, x / 40.0f, z / 40.0f, 54U) * 0.25f - 0.02f) / 0.22f));
    const float deltas = deltasRaw * (1.0f - valley);
    const float warpedRaw = smooth(clamp01(
        (noise2(seed, x / 85.0f, z / 85.0f, 55U) * 0.75f
         + noise2(seed, x / 36.0f, z / 36.0f, 56U) * 0.25f - 0.02f) / 0.22f));
    const float warped = warpedRaw * (1.0f - valley) * (1.0f - deltas);
    const float crimsonRaw = smooth(clamp01(
        (noise2(seed, x / 80.0f, z / 80.0f, 57U) * 0.75f
         + noise2(seed, x / 34.0f, z / 34.0f, 58U) * 0.25f + 0.08f) / 0.22f));
    const float crimson = crimsonRaw * (1.0f - valley) * (1.0f - deltas)
        * (1.0f - warped);
    return {valley, deltas, warped, crimson};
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
    const BiomeWeights weights = biomeWeights(seed, worldX, worldZ);
    const float valley = weights.valley;
    const float deltas = weights.deltas;
    const float warped = weights.warped;
    const float crimson = weights.crimson;
    const float floorBroad = noise2(seed, x / 70.0f, z / 70.0f, 21U) * 15.0f;
    const float floorDetail = noise2(seed, x / 28.0f, z / 28.0f, 22U) * 6.0f;
    float floorShift = lerp(floorBroad + floorDetail,
                            8.0f + floorDetail * 0.5f, valley);
    floorShift = lerp(floorShift, -5.0f + floorBroad * 0.3f + floorDetail * 1.8f
                                      + noise2(seed, x / 12.0f, z / 12.0f, 62U) * 4.0f,
                      deltas);
    // Warped Forests: rolling ground a little above the lava sea.
    floorShift = lerp(floorShift, 6.0f + floorDetail * 0.7f, warped);
    // Crimson Forests: a bit hillier than the warped ones.
    floorShift = lerp(floorShift, 5.0f + floorDetail * 0.95f, crimson);
    const float ceilingShift = (noise2(seed, x / 60.0f, z / 60.0f, 23U) * 14.0f
        + noise2(seed, x / 24.0f, z / 24.0f, 24U) * 5.0f)
        * lerp(1.0f, 0.6f, valley) * lerp(1.0f, 0.75f, warped)
        * lerp(1.0f, 0.8f, crimson);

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

// ANCIENT_DEBRIS: per chunk, one "large" vein (size 3, y 8..24, most around 16) and
// one "small" vein (size 2, y 8..119). A block touching air is dropped.
bool ancientDebrisAt(std::uint64_t seed, int worldX, int y, int worldZ) {
    const int chunkX = floorDivide(worldX, 16);
    const int chunkZ = floorDivide(worldZ, 16);
    for (int vein = 0; vein < 2; ++vein) {
        std::uint32_t draw = 0;
        const auto random = [&](int count) { // 0 .. count-1
            return static_cast<int>(
                blockHash(seed + 0xde5b15ULL, chunkX, static_cast<int>(vein * 64 + draw++),
                          chunkZ) %
                static_cast<std::uint32_t>(count));
        };
        const bool large = vein == 0;
        const int originX = chunkX * 16 + 2 + random(12);
        const int originZ = chunkZ * 16 + 2 + random(12);
        const int originY = large ? 8 + (random(9) + random(9)) : 8 + random(112);
        const int tries = random((large ? 3 : 2) + 1);
        for (int i = 0; i < tries; ++i) {
            const auto offset = [&] { // triangular, -i .. i
                const float a = static_cast<float>(random(1000)) / 1000.0f;
                const float b = static_cast<float>(random(1000)) / 1000.0f;
                return static_cast<int>(std::lround((a - b) * static_cast<float>(i)));
            };
            const int dx = offset();
            const int dy = offset();
            const int dz = offset();
            if (originX + dx != worldX || originY + dy != y || originZ + dz != worldZ)
                continue;
            constexpr int Sides[6][3] = {{1, 0, 0},  {-1, 0, 0}, {0, 1, 0},
                                         {0, -1, 0}, {0, 0, 1},  {0, 0, -1}};
            for (const auto& side : Sides) {
                const int ny = y + side[1];
                if (ny > World::LavaSeaLevel && // lava is not air
                    densityAt(seed, worldX + side[0], ny, worldZ + side[2]) <= 0.0f)
                    return false;
            }
            return true;
        }
    }
    return false;
}

// Ore veins are small blobs: a 3x3x3 cell is a vein, and most of its blocks
// are ore. Decided purely from world coordinates so veins cross chunk borders.
Block oreFor(std::uint64_t seed, int worldX, int y, int worldZ) {
    if (ancientDebrisAt(seed, worldX, y, worldZ))
        return Block::AncientDebris;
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
void growHugeFungi(Chunk& chunk, std::uint64_t seed, Biome biome, Block stem, Block cap,
                   std::uint64_t salt) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const int firstCellX = floorDivide(originX - TreeReach, TreeCell);
    const int lastCellX = floorDivide(originX + Chunk::Size + TreeReach, TreeCell);
    const int firstCellZ = floorDivide(originZ - TreeReach, TreeCell);
    const int lastCellZ = floorDivide(originZ + Chunk::Size + TreeReach, TreeCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const std::uint32_t cell = blockHash(seed + 0x7ee5ULL + salt, cellX, 7, cellZ);
            if (cell % 100U >= 62U) continue;  // not every cell has a tree
            const int baseX = cellX * TreeCell + static_cast<int>((cell >> 8U) % TreeCell);
            const int baseZ = cellZ * TreeCell + static_cast<int>((cell >> 16U) % TreeCell);
            if (baseX < originX - TreeReach || baseX >= originX + Chunk::Size + TreeReach
                || baseZ < originZ - TreeReach
                || baseZ >= originZ + Chunk::Size + TreeReach) {
                continue;
            }
            if (World::biomeAt(baseX, baseZ, seed) != biome) continue;
            const int height = 6 + static_cast<int>((cell >> 24U) % 6U);  // 6..11
            const int baseY = standingSurface(seed, baseX, baseZ, height + 6);
            if (baseY < 0) continue;

            for (int y = baseY; y < baseY + height; ++y) {
                placeIfAir(chunk, baseX, y, baseZ, stem);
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
                        placeIfAir(chunk, baseX + dx, top + layer.dy, baseZ + dz, cap);
                    }
                }
            }
            // At most one shroomlight per tree, hanging under the edge of the cap:
            // about two trees in three have one, the others have none.
            const std::uint32_t lightRoll =
                blockHash(seed + 0x51ULL + salt, baseX, top, baseZ);
            if (lightRoll % 100U < 65U) {
                constexpr int ringX[8] = {3, 2, 0, -2, -3, -2, 0, 2};
                constexpr int ringZ[8] = {0, 2, 3, 2, 0, -2, -3, -2};
                const std::uint32_t slot = (lightRoll >> 8U) % 8U;
                placeIfAir(chunk, baseX + ringX[slot], top - 2, baseZ + ringZ[slot],
                           Block::Shroomlight);
            }
        }
    }
}

// ---------------------------------------------------------------------------
// Soul Sand Valley fossils
// ---------------------------------------------------------------------------

constexpr int FossilCell = 40;  // at most one fossil per 40x40 area

Block fossilBlock(unsigned char code, bool swapAxes) {
    switch (code) {
    case 1: return Block::BoneBlock;
    case 2: return swapAxes ? Block::BoneBlockZ : Block::BoneBlockX;
    case 3: return swapAxes ? Block::BoneBlockX : Block::BoneBlockZ;
    default: return Block::Air;
    }
}

bool fossilCanReplace(Block block) {
    return block == Block::Air || block == Block::Netherrack
        || block == Block::SoulSand || block == Block::SoulSoil;
}

// Bone-block fossils half-buried in the Soul Sand Valley floor. Like the huge
// fungi, a fossil is decided from world coordinates only (cell hash, centre
// column, surface height), so a fossil that crosses a chunk border is the same
// in both chunks. Each chunk places just the blocks that fall inside it.
void growFossils(Chunk& chunk, std::uint64_t seed) {
    if (kFossilCount == 0) return;
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const int reach = kFossilMaxExtent;
    const int firstCellX = floorDivide(originX - reach, FossilCell);
    const int lastCellX = floorDivide(originX + Chunk::Size + reach, FossilCell);
    const int firstCellZ = floorDivide(originZ - reach, FossilCell);
    const int lastCellZ = floorDivide(originZ + Chunk::Size + reach, FossilCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const std::uint32_t cell = blockHash(seed + 0xf055ULL, cellX, 11, cellZ);
            if (cell % 100U >= 35U) continue;  // not every cell has a fossil
            const int centerX = cellX * FossilCell
                + static_cast<int>((cell >> 8U) % static_cast<std::uint32_t>(FossilCell));
            const int centerZ = cellZ * FossilCell
                + static_cast<int>((cell >> 16U) % static_cast<std::uint32_t>(FossilCell));
            if (centerX < originX - reach || centerX >= originX + Chunk::Size + reach
                || centerZ < originZ - reach || centerZ >= originZ + Chunk::Size + reach) {
                continue;
            }
            if (World::biomeAt(centerX, centerZ, seed) != Biome::SoulSandValley) continue;
            const int surface = standingSurface(seed, centerX, centerZ, 4);
            if (surface < 0) continue;

            const FossilPiece& piece =
                kFossils[(cell >> 4U) % static_cast<std::uint32_t>(kFossilCount)];
            const int rotation = static_cast<int>((cell >> 26U) % 4U);
            const bool swapAxes = rotation % 2 == 1;
            const int rotatedSizeX = swapAxes ? piece.sizeZ : piece.sizeX;
            const int rotatedSizeZ = swapAxes ? piece.sizeX : piece.sizeZ;
            const int baseY = surface - 2;  // buried two blocks deep
            if (baseY < 1 || baseY + piece.sizeY >= Chunk::Height - 2) continue;

            for (int y = 0; y < piece.sizeY; ++y) {
                for (int z = 0; z < piece.sizeZ; ++z) {
                    for (int x = 0; x < piece.sizeX; ++x) {
                        const unsigned char code =
                            piece.cells[(y * piece.sizeZ + z) * piece.sizeX + x];
                        if (code == 0) continue;
                        int dx = x;
                        int dz = z;
                        switch (rotation) {
                        case 1: dx = piece.sizeZ - 1 - z; dz = x; break;
                        case 2: dx = piece.sizeX - 1 - x; dz = piece.sizeZ - 1 - z; break;
                        case 3: dx = z; dz = piece.sizeX - 1 - x; break;
                        default: break;
                        }
                        const int worldX = centerX - rotatedSizeX / 2 + dx;
                        const int worldZ = centerZ - rotatedSizeZ / 2 + dz;
                        const int localX = worldX - originX;
                        const int localZ = worldZ - originZ;
                        if (localX < 0 || localX >= Chunk::Size
                            || localZ < 0 || localZ >= Chunk::Size) {
                            continue;
                        }
                        const int worldY = baseY + y;
                        if (!fossilCanReplace(chunk.get(localX, worldY, localZ))) continue;
                        chunk.set(localX, worldY, localZ, fossilBlock(code, swapAxes));
                    }
                }
            }
        }
    }
}

// Soul fire: sparse blue flames on the soul sand and soul soil of the Soul Sand
// Valleys. Every column is decided on its own from world coordinates, so nothing
// depends on the neighbouring chunks.
void growSoulFire(Chunk& chunk, std::uint64_t seed) {
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = chunk.chunkX() * Chunk::Size + localX;
            const int worldZ = chunk.chunkZ() * Chunk::Size + localZ;
            for (int y = World::LavaSeaLevel + 1; y < Chunk::Height - 8; ++y) {
                const Block ground = chunk.get(localX, y, localZ);
                if ((ground != Block::SoulSand && ground != Block::SoulSoil)
                    || chunk.get(localX, y + 1, localZ) != Block::Air) {
                    continue;
                }
                if (blockHash(seed + 0x50f1ULL, worldX, y, worldZ) % 1000U >= 9U) continue;
                // Soul sand patches also exist in the Nether Wastes: flames only in valleys.
                if (World::biomeAt(worldX, worldZ, seed) != Biome::SoulSandValley) continue;
                chunk.set(localX, y + 1, localZ, Block::SoulFire);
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

// Ground cover on crimson nylium: roots and fungi.
void growCrimsonGroundCover(Chunk& chunk, std::uint64_t seed) {
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = chunk.chunkX() * Chunk::Size + localX;
            const int worldZ = chunk.chunkZ() * Chunk::Size + localZ;
            for (int y = World::LavaSeaLevel + 1; y < Chunk::Height - 8; ++y) {
                if (chunk.get(localX, y, localZ) != Block::CrimsonNylium
                    || chunk.get(localX, y + 1, localZ) != Block::Air) {
                    continue;
                }
                const std::uint32_t roll =
                    blockHash(seed + 0xc41ULL, worldX, y, worldZ) % 100U;
                if (roll < 14U) {
                    chunk.set(localX, y + 1, localZ, Block::CrimsonRoots);
                } else if (roll < 18U) {
                    chunk.set(localX, y + 1, localZ, Block::CrimsonFungus);
                }
            }
        }
    }
}

}

Atmosphere World::atmosphereAt(int worldX, int worldZ, std::uint64_t seed) {
    // The weights are the same smooth fields that shape the terrain, so the fog
    // fades from one biome's colour to the next instead of switching at borders.
    const BiomeWeights weights = biomeWeights(seed, worldX, worldZ);
    const float valley = weights.valley;
    const float deltas = weights.deltas;
    const float warped = weights.warped;
    const float crimson = weights.crimson;
    float r = 0.20f;  // Nether Wastes: dark red
    float g = 0.045f;
    float b = 0.04f;
    const auto blend = [&](float weight, float targetR, float targetG, float targetB) {
        r = lerp(r, targetR, weight);
        g = lerp(g, targetG, weight);
        b = lerp(b, targetB, weight);
    };
    blend(valley, 0.10f, 0.26f, 0.26f);    // Soul Sand Valley: teal
    blend(deltas, 0.30f, 0.26f, 0.32f);    // Basalt Deltas: grey-violet
    blend(warped, 0.04f, 0.13f, 0.30f);    // Warped Forest: blue
    blend(crimson, 0.31f, 0.035f, 0.075f);  // Crimson Forest: deep red-purple
    return {{r, g, b}, valley, deltas, warped, crimson};
}

Biome World::biomeAt(int worldX, int worldZ, std::uint64_t seed) {
    const BiomeWeights weights = biomeWeights(seed, worldX, worldZ);
    if (weights.valley > 0.5f) return Biome::SoulSandValley;
    if (weights.deltas > 0.5f) return Biome::BasaltDeltas;
    if (weights.warped > 0.5f) return Biome::WarpedForest;
    if (weights.crimson > 0.5f) return Biome::CrimsonForest;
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
            const bool crimsonForest = biome == Biome::CrimsonForest;
            const bool wastes = biome == Biome::NetherWastes;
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
                        // Nether Wastes: blobs of blackstone buried in the netherrack.
                        if (wastes && block == Block::Netherrack
                            && noise3(seed, static_cast<float>(worldX) / 6.5f,
                                      static_cast<float>(y) / 5.0f,
                                      static_cast<float>(worldZ) / 6.5f, 72U) > 0.52f) {
                            block = Block::Blackstone;
                        }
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
                } else if (crimsonForest) {
                    top = Block::CrimsonNylium;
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
            // Magma blocks along the lava shores of the Nether Wastes and the
            // Soul Sand Valleys.
            if (!deltas && !warpedForest && !crimsonForest
                && noise2(seed, static_cast<float>(worldX) / 8.0f,
                          static_cast<float>(worldZ) / 8.0f, 71U) > 0.34f) {
                for (int y = LavaSeaLevel - 4; y <= LavaSeaLevel + 2; ++y) {
                    if (chunk.get(localX, y, localZ) != Block::Netherrack) continue;
                    const Block above = chunk.get(localX, y + 1, localZ);
                    if (above == Block::Lava || above == Block::Air) {
                        chunk.set(localX, y, localZ, Block::MagmaBlock);
                    }
                }
            }
            for (int y = Chunk::Height - 3;
                 !valley && !deltas && !warpedForest && !crimsonForest
                     && y > LavaSeaLevel + 6; --y) {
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
    growHugeFungi(chunk, seed, Biome::WarpedForest, Block::WarpedStem,
                  Block::WarpedWartBlock, 0U);
    growHugeFungi(chunk, seed, Biome::CrimsonForest, Block::CrimsonStem,
                  Block::NetherWartBlock, 0x3c1ULL);
    growWarpedGroundCover(chunk, seed);
    growCrimsonGroundCover(chunk, seed);
    growFossils(chunk, seed);
    growSoulFire(chunk, seed);
    generateFortresses(chunk, seed);
}

SpawnPoint World::fortressStandPoint(std::uint64_t seed) {
    const FortressSite site = startFortress(seed);
    return {site.centerX, site.floorY + 1, site.centerZ};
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
                                || ground == Block::MagmaBlock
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
