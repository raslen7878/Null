#include "VeilWorld.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>
#include <map>
#include <mutex>
#include <unordered_map>
#include <utility>

namespace veil_dim {
namespace {

constexpr int WaterLevel = World::PaleWaterLevel;
constexpr float IslandThreshold = -0.78f;
constexpr float FractureCellSize = 42.0f;

std::uint64_t mix(std::uint64_t value) {
    value += 0x9e3779b97f4a7c15ULL;
    value = (value ^ (value >> 30U)) * 0xbf58476d1ce4e5b9ULL;
    value = (value ^ (value >> 27U)) * 0x94d049bb133111ebULL;
    return value ^ (value >> 31U);
}

std::uint64_t coordinateHash(std::uint64_t seed, int x, int y, int z,
                             std::uint64_t salt) {
    std::uint64_t value = mix(seed ^ salt);
    value = mix(value ^ static_cast<std::uint32_t>(x));
    value = mix(value ^ (static_cast<std::uint64_t>(static_cast<std::uint32_t>(y))
                         << 1U));
    return mix(value ^ (static_cast<std::uint64_t>(static_cast<std::uint32_t>(z))
                        << 2U));
}

float randomValue(std::uint64_t seed, int x, int y, int z, std::uint64_t salt) {
    const std::uint32_t value = static_cast<std::uint32_t>(
        coordinateHash(seed, x, y, z, salt) >> 40U);
    return static_cast<float>(value) / 8388607.5f - 1.0f;
}

float smooth(float value) {
    return value * value * (3.0f - 2.0f * value);
}

float lerp(float a, float b, float t) {
    return a + (b - a) * t;
}

float noise2(std::uint64_t seed, float x, float z, std::uint64_t salt) {
    const int x0 = static_cast<int>(std::floor(x));
    const int z0 = static_cast<int>(std::floor(z));
    const float tx = smooth(x - static_cast<float>(x0));
    const float tz = smooth(z - static_cast<float>(z0));
    const float a = lerp(randomValue(seed, x0, 0, z0, salt),
                         randomValue(seed, x0 + 1, 0, z0, salt), tx);
    const float b = lerp(randomValue(seed, x0, 0, z0 + 1, salt),
                         randomValue(seed, x0 + 1, 0, z0 + 1, salt), tx);
    return lerp(a, b, tz);
}

float noise3(std::uint64_t seed, float x, float y, float z,
             std::uint64_t salt) {
    const int x0 = static_cast<int>(std::floor(x));
    const int y0 = static_cast<int>(std::floor(y));
    const int z0 = static_cast<int>(std::floor(z));
    const float tx = smooth(x - static_cast<float>(x0));
    const float ty = smooth(y - static_cast<float>(y0));
    const float tz = smooth(z - static_cast<float>(z0));
    const auto at = [&](int dx, int dy, int dz) {
        return randomValue(seed, x0 + dx, y0 + dy, z0 + dz, salt);
    };
    const float c00 = lerp(at(0, 0, 0), at(1, 0, 0), tx);
    const float c10 = lerp(at(0, 1, 0), at(1, 1, 0), tx);
    const float c01 = lerp(at(0, 0, 1), at(1, 0, 1), tx);
    const float c11 = lerp(at(0, 1, 1), at(1, 1, 1), tx);
    const float lower = lerp(c00, c10, ty);
    const float upper = lerp(c01, c11, ty);
    return lerp(lower, upper, tz);
}

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

int localCoordinate(int value) {
    return value - floorDivide(value, Chunk::Size) * Chunk::Size;
}

float islandField(int worldX, int worldZ, std::uint64_t seed) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    return noise2(seed, x / 190.0f, z / 190.0f, 0x49534c414e444cULL) * 0.66f
        + noise2(seed, x / 72.0f, z / 72.0f, 0x49534c414e444dULL) * 0.25f
        + noise2(seed, x / 25.0f, z / 25.0f, 0x49534c414e4453ULL) * 0.09f;
}

Biome rawBiomeAt(int worldX, int worldZ, std::uint64_t seed) {
    if (!World::isWithinBounds(worldX, worldZ)
        || islandField(worldX, worldZ, seed) <= IslandThreshold) {
        return Biome::OpenOcean;
    }

    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float highlands = noise2(seed, x / 215.0f, z / 215.0f,
                                   0x484947484c414e44ULL);
    if (highlands > 0.24f) return Biome::ShatteredHighlands;

    const float fractured = noise2(seed, x / 155.0f, z / 155.0f,
                                   0x4652414354555245ULL);
    if (fractured > 0.48f) return Biome::FracturedPlains;

    const float marsh = noise2(seed, x / 115.0f, z / 115.0f, 0x4d41525348ULL);
    if (marsh > 0.48f) return Biome::HollowMarsh;

    const float ruins = noise2(seed, x / 74.0f, z / 74.0f, 0x5255494e53ULL);
    if (ruins > 0.68f) return Biome::ForgottenRuins;

    const float ash = noise2(seed, x / 90.0f, z / 90.0f, 0x415348454eULL);
    if (ash < -0.22f) return Biome::AshenWaste;
    return Biome::WitheredForest;
}

float fractureDistance(int worldX, int worldZ, std::uint64_t seed) {
    const int cellX = floorDivide(worldX, static_cast<int>(FractureCellSize));
    const int cellZ = floorDivide(worldZ, static_cast<int>(FractureCellSize));
    float nearest = std::numeric_limits<float>::max();
    float secondNearest = std::numeric_limits<float>::max();

    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const int siteX = cellX + dx;
            const int siteZ = cellZ + dz;
            const float centerX = (static_cast<float>(siteX) + 0.5f
                + randomValue(seed, siteX, 0, siteZ, 0x4652414353495445ULL) * 0.25f)
                * FractureCellSize;
            const float centerZ = (static_cast<float>(siteZ) + 0.5f
                + randomValue(seed, siteX, 0, siteZ, 0x4652414353495446ULL) * 0.25f)
                * FractureCellSize;
            const float dxWorld = static_cast<float>(worldX) - centerX;
            const float dzWorld = static_cast<float>(worldZ) - centerZ;
            const float distance = std::sqrt(dxWorld * dxWorld + dzWorld * dzWorld);
            if (distance < nearest) {
                secondNearest = nearest;
                nearest = distance;
            } else if (distance < secondNearest) {
                secondNearest = distance;
            }
        }
    }

    return std::max(0.0f, (secondNearest - nearest) * 0.5f);
}

float smallHillRise(int worldX, int worldZ, std::uint64_t seed) {
    constexpr int HillCellSize = 76;
    const int cellX = floorDivide(worldX, HillCellSize);
    const int cellZ = floorDivide(worldZ, HillCellSize);
    float rise = 0.0f;

    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const int siteX = cellX + dx;
            const int siteZ = cellZ + dz;
            const std::uint64_t hill = coordinateHash(
                seed, siteX, 0, siteZ, 0x534d414c4c48494cULL);
            if (hill % 100U >= 43U) continue;

            const float centerX = (static_cast<float>(siteX) + 0.5f
                + randomValue(seed, siteX, 0, siteZ, 0x48494c4c504f5349ULL) * 0.32f)
                * static_cast<float>(HillCellSize);
            const float centerZ = (static_cast<float>(siteZ) + 0.5f
                + randomValue(seed, siteX, 0, siteZ, 0x48494c4c504f535aULL) * 0.32f)
                * static_cast<float>(HillCellSize);
            const float radius = 13.0f
                + static_cast<float>((hill >> 8U) % 10U);
            const float dxWorld = static_cast<float>(worldX) - centerX;
            const float dzWorld = static_cast<float>(worldZ) - centerZ;
            const float normalizedDistance =
                std::sqrt(dxWorld * dxWorld + dzWorld * dzWorld) / radius;
            if (normalizedDistance >= 1.0f) continue;

            const float height = 4.0f
                + static_cast<float>((hill >> 24U) % 5U);
            const float profile = 1.0f - smooth(normalizedDistance);
            rise = std::max(rise, height * profile);
        }
    }
    return rise;
}

int heightForBiome(int worldX, int worldZ, std::uint64_t seed, Biome biome) {
    if (biome == Biome::OpenOcean) return World::OceanFloorLevel;

    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float broad = noise2(seed, x / 92.0f, z / 92.0f, 0x5445525241494eULL);
    const float detail = noise2(seed, x / 23.0f, z / 23.0f, 0x44455441494cULL);
    const float crags = noise2(seed, x / 10.0f, z / 10.0f, 0x43524147534d4944ULL);
    if (biome == Biome::FracturedPlains) {
        const float distance = fractureDistance(worldX, worldZ, seed);
        const float cut = distance < 2.8f
            ? 1.0f - smooth(distance / 2.8f) : 0.0f;
        const float depth = 5.0f
            + (noise2(seed, x / 28.0f, z / 28.0f, 0x4652414344455054ULL) + 1.0f)
                * 1.5f;
        const float rollingHills = noise2(seed, x / 56.0f, z / 56.0f,
                                          0x504c41494e53484cULL);
        const float brokenRidges = noise2(seed, x / 27.0f, z / 27.0f,
                                          0x504c41494e535247ULL);
        const float hilltops = noise2(seed, x / 43.0f, z / 43.0f,
                                      0x504c41494e534d44ULL);
        const float scatteredRise = std::max(0.0f, hilltops - 0.28f) * 3.0f
            + smallHillRise(worldX, worldZ, seed);
        const float plains = 58.0f + broad * 3.6f + detail * 1.8f
            + rollingHills * 1.4f + brokenRidges * 1.0f + crags * 0.8f
            + scatteredRise;
        return std::clamp(static_cast<int>(std::lround(plains - cut * depth)),
                          World::SurfaceMin, World::SurfaceMax);
    }

    const float mountainMask = smooth(std::clamp(
        (noise2(seed, x / 215.0f, z / 215.0f, 0x484947484c414e44ULL) - 0.02f)
            / 0.62f,
        0.0f, 1.0f));
    const float ridgeNoise = noise2(seed, x / 39.0f, z / 39.0f,
                                    0x524944474553ULL);
    const float sharpRidges = 1.0f - std::abs(ridgeNoise);

    float height = 56.0f + broad * 16.0f + detail * 12.0f
        + crags * 5.0f;
    height += mountainMask * (18.0f + sharpRidges * 42.0f
                               + std::max(0.0f, crags) * 10.0f);
    switch (biome) {
    case Biome::WitheredForest:
        height += 3.0f;
        break;
    case Biome::AshenWaste:
        height += 8.0f + std::abs(detail) * 8.0f
            + std::max(0.0f, crags) * 12.0f;
        break;
    case Biome::ShatteredHighlands:
        height += 12.0f + sharpRidges * 18.0f
            + std::abs(crags) * 9.0f;
        break;
    case Biome::HollowMarsh:
        height = 53.0f + broad * 9.0f + detail * 4.0f
            + std::max(0.0f, crags) * 4.0f;
        break;
    case Biome::ForgottenRuins:
        height += 2.0f;
        break;
    case Biome::FracturedPlains:
        break;
    case Biome::OpenOcean:
        break;
    }

    const float landness = smooth(std::clamp(
        (islandField(worldX, worldZ, seed) - IslandThreshold) / 0.10f,
        0.0f, 1.0f));
    height = lerp(static_cast<float>(WaterLevel - 2), height, landness);
    return std::clamp(static_cast<int>(std::lround(height)),
                      World::SurfaceMin, World::SurfaceMax);
}

Block terrainSurfaceMaterial(int worldX, int worldZ, std::uint64_t seed,
                             Biome biome) {
    if (biome == Biome::OpenOcean) return Block::AshenStone;

    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    if (biome == Biome::FracturedPlains) {
        const float distance = fractureDistance(worldX, worldZ, seed);
        if (distance < 0.72f) return Block::BlueVeinStone;
        if (distance < 2.8f) return Block::FracturedVeilstone;
        if (coordinateHash(seed, worldX, 0, worldZ, 0x414e4349454e5450ULL)
            % 521U == 0U) {
            return Block::AncientFootprints;
        }
        const float scorched = noise2(seed, x / 34.0f, z / 34.0f,
                                      0x53434f5243484544ULL);
        if (scorched > 0.28f) return Block::ScorchedVeilstone;
        return Block::BrokenVeilstone;
    }

    const float crackedPatches = noise2(seed, x / 31.0f, z / 31.0f,
                                        0x435241434b4544ULL);
    const float mossPatches = noise2(seed, x / 22.0f, z / 22.0f,
                                     0x4d4f5353504154ULL);
    if (biome == Biome::HollowMarsh) {
        if (crackedPatches > 0.62f) return Block::CrackedVeilstone;
        if (mossPatches > -0.48f) return Block::HollowMossStone;
        return Block::Veilstone;
    }

    if (biome == Biome::ShatteredHighlands) {
        if (crackedPatches > -0.02f) return Block::CrackedVeilstone;
        if (mossPatches > 0.82f) return Block::HollowMossStone;
        return Block::Veilstone;
    }

    if (crackedPatches > 0.42f) return Block::CrackedVeilstone;
    if (mossPatches > 0.76f) return Block::HollowMossStone;
    return Block::Veilstone;
}

float floatingIslandField(int worldX, int worldZ, std::uint64_t seed) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    return noise2(seed, x / 54.0f, z / 54.0f, 0x464c4f4154494e47ULL) * 0.78f
        + noise2(seed, x / 19.0f, z / 19.0f, 0x464c4f4154444554ULL) * 0.22f;
}

bool hasTreeAt(int worldX, int worldZ, std::uint64_t seed) {
    return coordinateHash(seed, worldX, 0, worldZ, 0x54524545ULL) % 83U < 3U;
}

void placeTree(Chunk& chunk, int worldX, int worldZ, int groundY,
               std::uint64_t seed) {
    const auto setWood = [&](int x, int y, int z) {
        if (floorDivide(x, Chunk::Size) != chunk.chunkX()
            || floorDivide(z, Chunk::Size) != chunk.chunkZ()) {
            return;
        }
        chunk.set(localCoordinate(x), y, localCoordinate(z), Block::VeilWood);
    };
    const auto setLeaf = [&](int x, int y, int z) {
        if (floorDivide(x, Chunk::Size) != chunk.chunkX()
            || floorDivide(z, Chunk::Size) != chunk.chunkZ()
            || chunk.get(localCoordinate(x), y, localCoordinate(z)) != Block::Air) {
            return;
        }
        chunk.set(localCoordinate(x), y, localCoordinate(z), Block::WitheredLeaves);
    };
    const auto setRoot = [&](int x, int z) {
        if (floorDivide(x, Chunk::Size) != chunk.chunkX()
            || floorDivide(z, Chunk::Size) != chunk.chunkZ()
            || !World::isWithinBounds(x, z)
            || !World::isLandAt(x, z, seed)
            || rawBiomeAt(x, z, seed) != Biome::WitheredForest) {
            return;
        }
        const int rootY = World::surfaceHeightAt(x, z, seed) + 1;
        if (rootY < Chunk::Height
            && chunk.get(localCoordinate(x), rootY, localCoordinate(z)) == Block::Air) {
            chunk.set(localCoordinate(x), rootY, localCoordinate(z), Block::VeilRoots);
        }
    };

    const std::uint64_t tree = coordinateHash(seed, worldX, 0, worldZ,
                                               0x4445414454524545ULL);
    const int trunkHeight = 6 + static_cast<int>(tree % 5U);
    const int brokenTop = trunkHeight - static_cast<int>((tree >> 4U) % 3U);
    for (int dy = 1; dy <= brokenTop; ++dy) {
        if ((tree >> static_cast<unsigned>(dy % 32)) % 13U != 0U) {
            setWood(worldX, groundY + dy, worldZ);
        }
    }

    for (int direction = 0; direction < 4; ++direction) {
        const unsigned shift = static_cast<unsigned>(20 + direction * 7);
        const int length = 1 + static_cast<int>((tree >> shift) % 3U);
        const int dx = direction == 0 ? 1 : direction == 1 ? -1 : 0;
        const int dz = direction == 2 ? 1 : direction == 3 ? -1 : 0;
        for (int step = 1; step <= length; ++step) {
            setRoot(worldX + dx * step, worldZ + dz * step);
        }
    }

    for (int branch = 0; branch < 4; ++branch) {
        if ((tree >> static_cast<unsigned>(8 + branch * 5)) % 5U == 0U) continue;
        const int level = 2 + static_cast<int>(
            (tree >> static_cast<unsigned>(10 + branch * 4)) % 4U);
        const int direction = static_cast<int>(
            (tree >> static_cast<unsigned>(12 + branch * 5)) % 4U);
        const int dx = direction == 0 ? 1 : direction == 1 ? -1 : 0;
        const int dz = direction == 2 ? 1 : direction == 3 ? -1 : 0;
        const int reach = 2 + static_cast<int>(
            (tree >> static_cast<unsigned>(14 + branch * 3)) % 3U);
        for (int step = 1; step <= reach; ++step) {
            const int branchY = groundY + level + step / 3;
            setWood(worldX + dx * step, branchY, worldZ + dz * step);
        }

        if ((tree >> static_cast<unsigned>(16 + branch * 4)) % 3U != 0U) {
            const int tipX = worldX + dx * reach;
            const int tipZ = worldZ + dz * reach;
            setLeaf(tipX, groundY + level + reach / 3, tipZ);
            if (reach > 2 && (branch % 2 == 0)) {
                setLeaf(tipX + dz, groundY + level + reach / 3, tipZ + dx);
            }
        }
    }
}

void placeRuin(Chunk& chunk, int anchorX, int anchorZ, std::uint64_t seed) {
    constexpr int RuinSize = 11;
    constexpr int Center = RuinSize / 2;
    const auto groundHeight = [seed](int x, int z) {
        return heightForBiome(x, z, seed, rawBiomeAt(x, z, seed));
    };
    const int baseY = groundHeight(anchorX + Center, anchorZ + Center);
    const std::uint64_t ruinStyle =
        coordinateHash(seed, anchorX, 0, anchorZ, 0x5255494e5354594cULL);

    for (int dz = 0; dz < RuinSize; ++dz) {
        for (int dx = 0; dx < RuinSize; ++dx) {
            const int worldX = anchorX + dx;
            const int worldZ = anchorZ + dz;
            const int localX = localCoordinate(worldX);
            const int localZ = localCoordinate(worldZ);
            const int groundY = groundHeight(worldX, worldZ);

            if (groundY < baseY) {
                for (int y = groundY + 1; y <= baseY; ++y) {
                    chunk.set(localX, y, localZ, Block::CrackedVeilstone);
                }
            }
            chunk.set(localX, groundY, localZ, Block::ForgottenBricks);

            const std::uint64_t variation =
                coordinateHash(seed, worldX, 0, worldZ, 0x5255494e57414c4cULL);

            const bool edge = dx == 0 || dx == RuinSize - 1
                || dz == 0 || dz == RuinSize - 1;
            const bool corner = (dx == 0 || dx == RuinSize - 1)
                && (dz == 0 || dz == RuinSize - 1);
            const bool innerColumn = (dx == 3 || dx == 7)
                && (dz == 3 || dz == 7);
            const bool brokenWall = edge && !corner && variation % 5U != 0U;
            if (!corner && !innerColumn && !brokenWall) continue;

            int wallHeight = corner ? 3 + static_cast<int>(variation % 6U)
                : innerColumn ? 2 + static_cast<int>(variation % 5U)
                : 1 + static_cast<int>(variation % 3U);
            if (corner && variation % 4U == 0U) {
                wallHeight = 1;
            }

            for (int dy = 1; dy <= wallHeight; ++dy) {
                const int wallY = groundY + dy;
                const Block wall = (variation + static_cast<std::uint64_t>(dy)) % 3U == 0U
                    ? Block::CrackedVeilstone
                    : ((corner && dy == wallHeight) ? Block::Veilstone
                                                     : Block::ForgottenBricks);
                chunk.set(localX, wallY, localZ, wall);
            }

            if (corner && wallHeight > 3 && variation % 2U == 0U) {
                chunk.set(localX, groundY + wallHeight + 1, localZ, Block::CrackedVeilstone);
            }
        }
    }

    const int centerX = anchorX + Center;
    const int centerZ = anchorZ + Center;
    const int centerY = groundHeight(centerX, centerZ);
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const int x = centerX + dx;
            const int z = centerZ + dz;
            const int y = groundHeight(x, z);
            chunk.set(localCoordinate(x), y, localCoordinate(z),
                      (dx == 0 && dz == 0) ? Block::VeilStair
                                           : Block::CrackedVeilstone);
            if (dx == 0 && dz == 0) {
                for (int rise = 1; rise <= 2; ++rise) {
                    chunk.set(localCoordinate(x), centerY + rise,
                              localCoordinate(z), Block::Veilstone);
                }
            }
        }
    }

    for (int debris = 0; debris < 8; ++debris) {
        const int dx = static_cast<int>((ruinStyle >> (debris * 6)) % 15U) - 2;
        const int dz = static_cast<int>((ruinStyle >> (debris * 4 + 8)) % 15U) - 2;
        const int x = anchorX + dx;
        const int z = anchorZ + dz;
        if (floorDivide(x, Chunk::Size) != chunk.chunkX()
            || floorDivide(z, Chunk::Size) != chunk.chunkZ()) {
            continue;
        }
        const int y = groundHeight(x, z);
        const Block rubble = debris % 2 == 0
            ? Block::CrackedVeilstone : Block::Veilstone;
        chunk.set(localCoordinate(x), y + 1, localCoordinate(z), rubble);
    }
}

void placeFloatingIslandColumn(Chunk& chunk, int localX, int localZ,
                               int worldX, int worldZ, std::uint64_t seed) {
    const float field = floatingIslandField(worldX, worldZ, seed);
    constexpr float threshold = 0.48f;
    if (field <= threshold) return;

    const float size = smooth(std::clamp((field - threshold) / 0.48f,
                                         0.0f, 1.0f));
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float heightNoise = noise2(seed, x / 46.0f, z / 46.0f,
                                     0x464c4f4154484549ULL);
    const int top = std::clamp(
        96 + static_cast<int>(std::lround(heightNoise * 8.0f + size * 5.0f)),
        World::FloatingIslandMin + 8, World::FloatingIslandMax);
    const int thickness = 3 + static_cast<int>(size * 15.0f);
    const int bottom = std::max(World::FloatingIslandMin, top - thickness);
    const int middle = bottom + (top - bottom) / 2;

    for (int y = bottom; y <= top; ++y) {
        Block block = Block::Veilstone;
        if (y == top) {
            const float cracked = noise2(seed, x / 16.0f, z / 16.0f,
                                         0x464c4f4154435241ULL);
            block = cracked > 0.22f ? Block::CrackedVeilstone
                                    : Block::Veilstone;
        } else if (y < middle && (worldX + worldZ + y) % 5 == 0) {
            block = Block::CrackedVeilstone;
        }
        chunk.set(localX, y, localZ, block);
    }
}

void placeBlueVeinMountain(Chunk& chunk, const SpawnPoint& anchor,
                           std::uint64_t seed) {
    constexpr int Radius = 5;
    constexpr int Height = 8;
    constexpr int EchoHeight = 4;

    const int chunkStartX = chunk.chunkX() * Chunk::Size;
    const int chunkStartZ = chunk.chunkZ() * Chunk::Size;
    const int minX = std::max(chunkStartX, anchor.x - Radius);
    const int maxX = std::min(chunkStartX + Chunk::Size - 1, anchor.x + Radius);
    const int minZ = std::max(chunkStartZ, anchor.z - Radius);
    const int maxZ = std::min(chunkStartZ + Chunk::Size - 1, anchor.z + Radius);
    const float variation = noise2(seed, static_cast<float>(anchor.x) / 5.0f,
                                   static_cast<float>(anchor.z) / 5.0f,
                                   0x424c55455645494eULL);

    for (int z = minZ; z <= maxZ; ++z) {
        for (int x = minX; x <= maxX; ++x) {
            if (rawBiomeAt(x, z, seed) != Biome::FracturedPlains) continue;

            const float dx = static_cast<float>(x - anchor.x);
            const float dz = static_cast<float>(z - anchor.z);
            const float distance = std::sqrt(dx * dx + dz * dz);
            const float irregularity = noise2(
                seed, static_cast<float>(x) / 4.0f,
                static_cast<float>(z) / 4.0f, 0x4d4f554e5441494eULL) * 0.6f;
            const float radius = static_cast<float>(Radius) + irregularity;
            if (distance > radius) continue;

            const float profile = std::sqrt(std::max(
                0.0f, 1.0f - (distance * distance) / (radius * radius)));
            const int columnHeight = static_cast<int>(
                std::lround(static_cast<float>(Height) * profile));
            const int ground = heightForBiome(
                x, z, seed, Biome::FracturedPlains);
            for (int rise = 1; rise <= columnHeight; ++rise) {
                if (x == anchor.x && z == anchor.z && rise == EchoHeight) {
                    chunk.set(localCoordinate(x), ground + rise,
                              localCoordinate(z), Block::EchoStoneT);
                } else {
                    const bool outerRubble = rise <= 2
                        && noise2(seed, static_cast<float>(x) / 3.0f,
                                  static_cast<float>(z) / 3.0f,
                                  0x4d4f554e54524f43ULL) + variation > 0.55f;
                    chunk.set(localCoordinate(x), ground + rise,
                              localCoordinate(z),
                              outerRubble ? Block::FracturedVeilstone
                                          : Block::BlueVeinStone);
                }
            }
        }
    }
}

void placeAncientFootprintTrail(Chunk& chunk, const SpawnPoint& origin,
                               const SpawnPoint& landmark,
                               std::uint64_t seed) {
    constexpr float TrailEndOffset = 12.0f;
    constexpr float FootstepSpacing = 3.5f;
    const float dx = static_cast<float>(landmark.x - origin.x);
    const float dz = static_cast<float>(landmark.z - origin.z);
    const float length = std::sqrt(dx * dx + dz * dz);
    if (length <= TrailEndOffset) return;

    const float forwardX = dx / length;
    const float forwardZ = dz / length;
    const float sideX = -forwardZ;
    const float sideZ = forwardX;
    const float trailLength = length - TrailEndOffset;
    const int steps = static_cast<int>(trailLength / FootstepSpacing);
    for (int step = 1; step <= steps; ++step) {
        const float distance = static_cast<float>(step) * FootstepSpacing;
        const float side = step % 2 == 0 ? 0.45f : -0.45f;
        const int x = static_cast<int>(std::lround(
            static_cast<float>(origin.x) + forwardX * distance + sideX * side));
        const int z = static_cast<int>(std::lround(
            static_cast<float>(origin.z) + forwardZ * distance + sideZ * side));
        if (floorDivide(x, Chunk::Size) != chunk.chunkX()
            || floorDivide(z, Chunk::Size) != chunk.chunkZ()
            || rawBiomeAt(x, z, seed) != Biome::FracturedPlains
            || !World::isLandAt(x, z, seed)) {
            continue;
        }

        const int surface = heightForBiome(x, z, seed, Biome::FracturedPlains);
        const Block material = terrainSurfaceMaterial(
            x, z, seed, Biome::FracturedPlains);
        if (surface < WaterLevel || material == Block::BlueVeinStone
            || material == Block::FracturedVeilstone) {
            continue;
        }
        chunk.set(localCoordinate(x), surface, localCoordinate(z),
                  Block::AncientFootprints);
    }
}

// ---------------------------------------------------------------- camps and buildings
// Camps sit on the banks of the fracture valleys; the other sites stand on flat
// ground. At most one site per 56x56 cell, derived from the seed only, so every
// chunk rebuilds the same site and writes just its own columns.

enum class SiteKind {
    Camp, Hut, Tower, Longhouse, Well, Shrine, StoneCircle,
    Graveyard, Crypt, Gate, Fort
};

constexpr int SettlementCell = 56;
constexpr int SettlementMargin = 10;
constexpr int GridHalf = 7;
constexpr int GridSize = GridHalf * 2 + 1;
constexpr float ValleyEdge = 2.9f;
constexpr int DirX[4] = {0, 1, 0, -1};
constexpr int DirZ[4] = {1, 0, -1, 0};

struct Settlement {
    bool found{false};
    SiteKind kind{SiteKind::Camp};
    int x{0};
    int z{0};
    int baseY{0};
    int dirX{0};   // local +z points this way (camps: toward the valley)
    int dirZ{1};
    std::uint64_t style{0};
    int ground[GridSize][GridSize]{};
    bool usable[GridSize][GridSize]{};   // plains land, not inside a valley cut
};

// Local (lx right, lz forward) to world.
void siteToWorld(const Settlement& site, int lx, int lz, int& wx, int& wz) {
    wx = site.x + site.dirZ * lx + site.dirX * lz;
    wz = site.z - site.dirX * lx + site.dirZ * lz;
}

// Every column a site may touch. Must contain the whole footprint.
bool inSiteRegion(SiteKind kind, int lx, int lz) {
    const int ax = std::abs(lx);
    const int az = std::abs(lz);
    switch (kind) {
    case SiteKind::Camp: return lx * lx + lz * lz <= 16;
    case SiteKind::Hut: return ax <= 4 && az <= 3;
    case SiteKind::Tower: return ax <= 3 && az <= 3;
    case SiteKind::Longhouse: return ax <= 6 && az <= 3;
    case SiteKind::Well: return ax <= 3 && az <= 3;
    case SiteKind::Shrine: return ax <= 4 && az <= 4;
    case SiteKind::StoneCircle: return lx * lx + lz * lz <= 25;
    case SiteKind::Graveyard: return ax <= 5 && az <= 4;
    case SiteKind::Crypt: return ax <= 4 && az <= 4;
    case SiteKind::Gate: return ax <= 5 && az <= 2;
    case SiteKind::Fort: return ax <= 6 && az <= 6;
    }
    return false;
}

int siteClearTop(SiteKind kind) {
    switch (kind) {
    case SiteKind::Tower: return 11;
    case SiteKind::Longhouse:
    case SiteKind::Gate:
    case SiteKind::Fort: return 9;
    default: return 7;
    }
}

void scanSettlement(Settlement& site, std::uint64_t seed) {
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            // Camps also need to know which neighbours are valley.
            if (site.kind != SiteKind::Camp && !inSiteRegion(site.kind, lx, lz)) {
                continue;
            }
            int wx = 0;
            int wz = 0;
            siteToWorld(site, lx, lz, wx, wz);
            const bool ok = World::isLandAt(wx, wz, seed)
                && rawBiomeAt(wx, wz, seed) == Biome::FracturedPlains
                && fractureDistance(wx, wz, seed) >= ValleyEdge;
            site.usable[lz + GridHalf][lx + GridHalf] = ok;
            site.ground[lz + GridHalf][lx + GridHalf] = ok
                ? heightForBiome(wx, wz, seed, Biome::FracturedPlains) : 0;
        }
    }
}

// Flat enough and dry? Sets baseY (the highest ground in the core).
bool settleSite(Settlement& site) {
    int lowest = 1000;
    int highest = -1000;
    int count = 0;
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!inSiteRegion(site.kind, lx, lz)) continue;
            if (site.kind == SiteKind::Camp && lx * lx + lz * lz > 12) continue;
            if (!site.usable[lz + GridHalf][lx + GridHalf]) {
                if (site.kind != SiteKind::Camp) return false;
                continue;
            }
            const int g = site.ground[lz + GridHalf][lx + GridHalf];
            lowest = std::min(lowest, g);
            highest = std::max(highest, g);
            ++count;
        }
    }
    if (site.kind == SiteKind::Camp && count < 24) return false;
    if (count == 0 || highest - lowest > 2 || lowest <= WaterLevel + 3) return false;
    site.baseY = highest;
    return true;
}

SiteKind pickBuildingKind(std::uint64_t style) {
    const unsigned pick = static_cast<unsigned>((style >> 8U) % 100U);
    if (pick < 16U) return SiteKind::Hut;
    if (pick < 26U) return SiteKind::Tower;
    if (pick < 38U) return SiteKind::Longhouse;
    if (pick < 48U) return SiteKind::Well;
    if (pick < 58U) return SiteKind::Shrine;
    if (pick < 66U) return SiteKind::StoneCircle;
    if (pick < 74U) return SiteKind::Graveyard;
    if (pick < 82U) return SiteKind::Crypt;
    if (pick < 90U) return SiteKind::Gate;
    return SiteKind::Fort;
}

Settlement findSettlement(int cellX, int cellZ, std::uint64_t seed,
                          const std::optional<SpawnPoint>& landmark) {
    Settlement none;
    const std::uint64_t roll = coordinateHash(seed, cellX, 0, cellZ, 0x53455454ULL);
    if (roll % 100U >= 58U) return none;
    const bool campFirst = (roll >> 8U) % 100U < 35U;

    for (int pass = 0; pass < 2; ++pass) {
        const bool wantCamp = (pass == 0) == campFirst;
        for (int attempt = 0; attempt < 20; ++attempt) {
            const std::uint64_t h = coordinateHash(
                seed, cellX, attempt + pass * 32, cellZ, 0x5349544543414e44ULL);
            const int x = cellX * SettlementCell + SettlementMargin
                + static_cast<int>((h >> 8U)
                    % static_cast<unsigned>(SettlementCell - 2 * SettlementMargin));
            const int z = cellZ * SettlementCell + SettlementMargin
                + static_cast<int>((h >> 24U)
                    % static_cast<unsigned>(SettlementCell - 2 * SettlementMargin));
            if (!World::isLandAt(x, z, seed)
                || rawBiomeAt(x, z, seed) != Biome::FracturedPlains) {
                continue;
            }
            if (landmark) {
                const int dx = x - landmark->x;
                const int dz = z - landmark->z;
                if (dx * dx + dz * dz < 26 * 26) continue;
            }

            Settlement site;
            site.x = x;
            site.z = z;
            site.style = coordinateHash(seed, x, 0, z, 0x5354594c45ULL);
            const float edge = fractureDistance(x, z, seed);
            if (wantCamp) {
                if (edge < 3.3f || edge > 6.5f) continue;
                float best = edge;
                int bestDirection = -1;
                for (int d = 0; d < 4; ++d) {
                    const float sample = fractureDistance(
                        x + DirX[d] * 4, z + DirZ[d] * 4, seed);
                    if (sample < best) {
                        best = sample;
                        bestDirection = d;
                    }
                }
                if (bestDirection < 0) continue;
                site.kind = SiteKind::Camp;
                site.dirX = DirX[bestDirection];
                site.dirZ = DirZ[bestDirection];
            } else {
                if (edge < 7.0f) continue;
                site.kind = pickBuildingKind(site.style);
                const int d = static_cast<int>((site.style >> 16U) % 4U);
                site.dirX = DirX[d];
                site.dirZ = DirZ[d];
            }
            scanSettlement(site, seed);
            if (!settleSite(site)) continue;
            site.found = true;
            return site;
        }
    }
    return none;
}

// Writes one site into one chunk. All coordinates are local to the site.
struct SiteBuilder {
    Chunk& chunk;
    const Settlement& site;
    std::uint64_t seed;
    int base;

    SiteBuilder(Chunk& c, const Settlement& s, std::uint64_t worldSeed)
        : chunk(c), site(s), seed(worldSeed), base(s.baseY) {}

    void put(int lx, int lz, int y, Block block) const {
        int wx = 0;
        int wz = 0;
        siteToWorld(site, lx, lz, wx, wz);
        if (floorDivide(wx, Chunk::Size) != chunk.chunkX()
            || floorDivide(wz, Chunk::Size) != chunk.chunkZ()
            || y < 0 || y >= Chunk::Height) {
            return;
        }
        chunk.set(localCoordinate(wx), y, localCoordinate(wz), block);
    }
    void column(int lx, int lz, int y0, int y1, Block block) const {
        for (int y = y0; y <= y1; ++y) put(lx, lz, y, block);
    }
    bool usable(int lx, int lz) const {
        return std::abs(lx) <= GridHalf && std::abs(lz) <= GridHalf
            && site.usable[lz + GridHalf][lx + GridHalf];
    }
    int groundAt(int lx, int lz) const {
        return site.ground[lz + GridHalf][lx + GridHalf];
    }
    bool ok(int lx, int lz) const {
        return usable(lx, lz) && inSiteRegion(site.kind, lx, lz);
    }
    // 0..99, fixed per column and salt.
    int roll(int lx, int lz, std::uint64_t salt) const {
        int wx = 0;
        int wz = 0;
        siteToWorld(site, lx, lz, wx, wz);
        return static_cast<int>(coordinateHash(seed, wx, 0, wz, salt) % 100U);
    }
};

void buildCamp(const SiteBuilder& b) {
    const int base = b.base;
    // Stakes along the valley rim (first, so the camp overrides them).
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!b.ok(lx, lz)) continue;
            const bool rim = !b.usable(lx + 1, lz) || !b.usable(lx - 1, lz)
                || !b.usable(lx, lz + 1) || !b.usable(lx, lz - 1);
            if (!rim || b.roll(lx, lz, 0x5354414b45ULL) >= 62) continue;
            const int top = std::max(b.groundAt(lx, lz), base);
            b.put(lx, lz, top + 1, Block::VeilWood);
            if (b.roll(lx, lz, 0x5354414b46ULL) < 40) {
                b.put(lx, lz, top + 2, Block::VeilWood);
            }
        }
    }

    // Fire pit: scorched ground and a broken ring of stones.
    if (b.ok(0, 1)) b.put(0, 1, base, Block::ScorchedVeilstone);
    constexpr int ringX[8] = {-1, 0, 1, -1, 1, -1, 0, 1};
    constexpr int ringZ[8] = {-1, -1, -1, 0, 0, 1, 1, 1};
    for (int i = 0; i < 8; ++i) {
        const int lx = ringX[i];
        const int lz = 1 + ringZ[i];
        if (!b.ok(lx, lz)) continue;
        if (ringX[i] == 0 || ringZ[i] == 0) {
            b.put(lx, lz, base, Block::ScorchedVeilstone);
        }
        if (b.roll(lx, lz, 0x52494e47ULL) < 72) {
            b.put(lx, lz, base + 1,
                  i % 2 == 0 ? Block::CrackedVeilstone : Block::Veilstone);
        }
    }

    // Log seats around the fire.
    constexpr int seatX[3] = {-3, 3, 1};
    constexpr int seatZ[3] = {1, 2, 3};
    for (int i = 0; i < 3; ++i) {
        if (b.ok(seatX[i], seatZ[i])
            && b.roll(seatX[i], seatZ[i], 0x53454154ULL) < 85) {
            b.put(seatX[i], seatZ[i], base + 1, Block::VeilWood);
        }
    }

    // Tent behind the fire: posts, leaf walls, torn leaf roof.
    for (int lz = -3; lz <= -1; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) {
            if (!b.ok(lx, lz)) continue;
            b.put(lx, lz, base, Block::VeilGravel);
            const bool corner = lx != 0 && lz != -2;
            const bool wall = (lx == 0 && lz == -3) || (lx != 0 && lz == -2);
            if (corner) {
                b.put(lx, lz, base + 1, Block::VeilWood);
                if (b.roll(lx, lz, 0x504f5354ULL) < 88) {
                    b.put(lx, lz, base + 2, Block::VeilWood);
                }
            } else if (wall) {
                b.put(lx, lz, base + 1, Block::WitheredLeaves);
                if (b.roll(lx, lz, 0x57414c4cULL) < 85) {
                    b.put(lx, lz, base + 2, Block::WitheredLeaves);
                }
            }
            if (b.roll(lx, lz, 0x54454e54ULL) < 88) {
                b.put(lx, lz, base + 3, Block::WitheredLeaves);
            }
        }
    }

    // A small supply pile.
    if (b.ok(3, -2)) {
        b.put(3, -2, base + 1, Block::ForgottenBricks);
        if (b.roll(3, -2, 0x43524154ULL) < 55) {
            b.put(3, -2, base + 2, Block::VeilWood);
        }
    }
    if (b.ok(3, -1)) b.put(3, -1, base + 1, Block::VeilWood);
    if (b.ok(-3, -2)) b.put(-3, -2, base + 1, Block::CrackedVeilstone);
}

// 7x5 cabin: brick base, rotten timber walls, collapsed roof.
void buildHut(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -3; lx <= 3; ++lx) {
            const bool wallX = std::abs(lx) == 3;
            const bool wallZ = std::abs(lz) == 2;
            const bool edge = wallX || wallZ;
            const bool corner = wallX && wallZ;
            b.put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
            if (edge) {
                const bool door = lx == 0 && lz == 2;
                const bool window = (wallX && lz == 0) || (lx == 0 && lz == -2);
                if (!door && b.roll(lx, lz, 0x48555431ULL) < 92) {
                    b.put(lx, lz, base + 1, Block::ForgottenBricks);
                }
                if (!door && !window && b.roll(lx, lz, 0x48555432ULL) < 82) {
                    b.put(lx, lz, base + 2, Block::VeilWood);
                }
                if (door || b.roll(lx, lz, 0x48555433ULL) < 68) {
                    b.put(lx, lz, base + 3, Block::VeilWood);
                }
                if (corner && b.roll(lx, lz, 0x48555434ULL) < 62) {
                    b.put(lx, lz, base + 4, Block::VeilWood);
                }
            } else if (b.roll(lx, lz, 0x52554242ULL) < 12) {
                b.put(lx, lz, base + 1, Block::CrackedVeilstone);
            }
            if (!corner && b.roll(lx, lz, 0x524f4f46ULL) < 58) {
                b.put(lx, lz, base + 4,
                      (lx + lz) % 2 == 0 ? Block::VeilWood
                                         : Block::CrackedVeilstone);
            }
        }
    }
    b.put(-2, -1, base + 1, Block::VeilWood);
    b.put(2, -1, base + 1, Block::ForgottenBricks);
    b.put(0, 3, base, Block::VeilGravel);
}

// 5x5 tower with an inner stair up to a timber platform.
void buildTower(const SiteBuilder& b) {
    const int base = b.base;
    const auto step = [&](int lx, int lz, int height) {
        b.column(lx, lz, base + 1, base + height - 1, Block::ForgottenBricks);
        b.put(lx, lz, base + height, Block::VeilStair);
    };
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -2; lx <= 2; ++lx) {
            const bool edge = std::abs(lx) == 2 || std::abs(lz) == 2;
            const bool corner = std::abs(lx) == 2 && std::abs(lz) == 2;
            b.put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
            if (!edge) continue;
            const bool door = lx == 0 && lz == 2;
            const int height = 6 + b.roll(lx, lz, 0x544f5748ULL) % 3
                + (corner ? 1 : 0);
            const int top = height - ((!corner && (lx + lz) % 2 != 0) ? 1 : 0);
            for (int dy = 1; dy <= top; ++dy) {
                if (door && dy <= 2) continue;
                const bool cracked = b.roll(lx, lz, 0x544f5752ULL
                    + static_cast<std::uint64_t>(dy)) < 9;
                b.put(lx, lz, base + dy,
                      cracked ? Block::CrackedVeilstone : Block::ForgottenBricks);
            }
            if (corner && b.roll(lx, lz, 0x54435250ULL) < 40) {
                b.put(lx, lz, base + top + 1, Block::CrackedVeilstone);
            }
        }
    }
    step(-1, 1, 1);
    step(-1, 0, 2);
    step(-1, -1, 3);
    step(0, -1, 4);
    step(1, -1, 5);
    constexpr int deckX[4] = {1, 0, 1, 0};
    constexpr int deckZ[4] = {0, 0, 1, 1};
    for (int i = 0; i < 4; ++i) {
        if (b.roll(deckX[i], deckZ[i], 0x4445434bULL) < 82) {
            b.put(deckX[i], deckZ[i], base + 5, Block::VeilWood);
        }
    }
}

// 11x5 hall with pillars and a gabled roof that has partly fallen in.
void buildLonghouse(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -5; lx <= 5; ++lx) {
            const bool wallX = std::abs(lx) == 5;
            const bool wallZ = std::abs(lz) == 2;
            const bool edge = wallX || wallZ;
            const bool corner = wallX && wallZ;
            b.put(lx, lz, base, edge ? Block::ForgottenBricks : Block::VeilGravel);
            if (edge) {
                const bool door = (lz == 2 && lx == 0) || (lz == -2 && lx == 3);
                const bool window = (wallZ && (lx == -3 || lx == 3 || lx == -1))
                    || (wallX && lz == 0);
                if (!door && b.roll(lx, lz, 0x4c4f4e31ULL) < 94) {
                    b.put(lx, lz, base + 1, Block::ForgottenBricks);
                }
                if (!door && !window && b.roll(lx, lz, 0x4c4f4e32ULL) < 84) {
                    b.put(lx, lz, base + 2, Block::VeilWood);
                }
                if (door || b.roll(lx, lz, 0x4c4f4e33ULL) < 72) {
                    b.put(lx, lz, base + 3, Block::VeilWood);
                }
                if (corner && b.roll(lx, lz, 0x4c4f4e34ULL) < 60) {
                    b.put(lx, lz, base + 4, Block::VeilWood);
                }
            } else if (lz == 0 && (lx == -3 || lx == 0 || lx == 3)) {
                if (b.roll(lx, lz, 0x4c4f4e35ULL) < 88) {
                    b.column(lx, lz, base + 1, base + 4, Block::VeilWood);
                }
            } else if (b.roll(lx, lz, 0x4c4f4e36ULL) < 10) {
                b.put(lx, lz, base + 1, Block::CrackedVeilstone);
            }
            const int roofY = base + 4 + (2 - std::abs(lz));
            if (b.roll(lx, lz, 0x4c4f4e37ULL) < 62) {
                b.put(lx, lz, roofY,
                      lz == 0 ? Block::VeilWood
                              : ((lx + lz) % 2 == 0 ? Block::VeilWood
                                                    : Block::CrackedVeilstone));
            }
        }
    }
    b.put(0, 3, base, Block::VeilGravel);
    b.put(3, -3, base, Block::VeilGravel);
}

// Dry stone well with a timber frame; the shaft holds a little pale water.
void buildWell(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -2; lz <= 2; ++lz) {
        for (int lx = -2; lx <= 2; ++lx) {
            const int ring = std::max(std::abs(lx), std::abs(lz));
            if (ring == 2 && b.roll(lx, lz, 0x57454c32ULL) < 55) {
                b.put(lx, lz, base, Block::VeilGravel);
            } else if (ring == 1 && b.roll(lx, lz, 0x57454c31ULL) < 96) {
                b.put(lx, lz, base + 1, Block::ForgottenBricks);
                if (b.roll(lx, lz, 0x57454c33ULL) < 25) {
                    b.put(lx, lz, base + 2, Block::CrackedVeilstone);
                }
            }
        }
    }
    b.put(0, 0, base, Block::Air);
    b.put(0, 0, base - 1, Block::PaleVeilWater);
    b.put(0, 0, base - 2, Block::PaleVeilWater);
    b.put(0, 0, base - 3, Block::VeilGravel);
    for (int side = -1; side <= 1; side += 2) {
        b.column(side, 0, base + 2, base + 4, Block::VeilWood);
    }
    for (int lx = -1; lx <= 1; ++lx) {
        if (b.roll(lx, 0, 0x57454c34ULL) < 90) {
            b.put(lx, 0, base + 5, Block::VeilWood);
        }
    }
}

// Seal altar on a dais between four broken pillars.
void buildShrine(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -3; lz <= 3; ++lz) {
        for (int lx = -3; lx <= 3; ++lx) {
            const int ring = std::max(std::abs(lx), std::abs(lz));
            if (ring == 3) {
                if (b.roll(lx, lz, 0x53484e31ULL) < 55) {
                    b.put(lx, lz, base, Block::ScorchedVeilstone);
                }
            } else {
                b.put(lx, lz, base,
                      b.roll(lx, lz, 0x53484e32ULL) < 40 ? Block::Veilstone
                                                         : Block::CrackedVeilstone);
            }
        }
    }
    for (int lz = -1; lz <= 1; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) b.put(lx, lz, base + 1, Block::Veilstone);
    }
    b.put(0, 0, base + 2, Block::Veilstone);
    b.put(0, 0, base + 3, Block::VeilSeal);
    for (int lz = -2; lz <= 2; lz += 4) {
        for (int lx = -2; lx <= 2; lx += 4) {
            const int height = 2 + b.roll(lx, lz, 0x53484e33ULL) % 3;
            b.column(lx, lz, base + 1, base + height - 1, Block::Veilstone);
            b.put(lx, lz, base + height, Block::CrackedVeilstone);
        }
    }
    b.put(0, 2, base + 1, Block::VeilStair);
}

// Ring of leaning standing stones around a seal.
void buildStoneCircle(const SiteBuilder& b) {
    const int base = b.base;
    constexpr int stoneX[8] = {4, 3, 0, -3, -4, -3, 0, 3};
    constexpr int stoneZ[8] = {0, 3, 4, 3, 0, -3, -4, -3};
    for (int i = 0; i < 8; ++i) {
        const int lx = stoneX[i];
        const int lz = stoneZ[i];
        if (b.roll(lx, lz, 0x43495231ULL) < 12) {
            b.put(lx, lz, base + 1, Block::CrackedVeilstone);  // fallen stone
            continue;
        }
        const int height = 3 + b.roll(lx, lz, 0x43495232ULL) % 3;
        b.column(lx, lz, base + 1, base + height - 1, Block::Veilstone);
        b.put(lx, lz, base + height,
              b.roll(lx, lz, 0x43495233ULL) < 50 ? Block::CrackedVeilstone
                                                 : Block::Veilstone);
    }
    b.put(0, 0, base, Block::VeilSeal);
    constexpr int nearX[4] = {1, -1, 0, 0};
    constexpr int nearZ[4] = {0, 0, 1, -1};
    for (int i = 0; i < 4; ++i) {
        if (b.roll(nearX[i], nearZ[i], 0x43495234ULL) < 70) {
            b.put(nearX[i], nearZ[i], base, Block::ScorchedVeilstone);
        }
    }
    b.put(1, -2, base + 1, Block::CrackedVeilstone);
}

// Walled burial ground: crooked headstones and a broken wooden gate.
void buildGraveyard(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -4; lz <= 4; ++lz) {
        for (int lx = -5; lx <= 5; ++lx) {
            const bool wall = std::abs(lx) == 5 || lz == -4;
            if (!wall) continue;
            if (b.roll(lx, lz, 0x47524131ULL) < 86) {
                b.put(lx, lz, base + 1, Block::ForgottenBricks);
                if (b.roll(lx, lz, 0x47524132ULL) < 40) {
                    b.put(lx, lz, base + 2, Block::CrackedVeilstone);
                }
            }
        }
    }
    for (int lz = -2; lz <= 2; lz += 2) {
        for (int lx = -3; lx <= 3; lx += 2) {
            if (lz == 2 && std::abs(lx) != 3) continue;
            if (b.roll(lx, lz, 0x47524133ULL) >= 80) continue;
            b.put(lx, lz, base, Block::ScorchedVeilstone);
            const int height = 1 + b.roll(lx, lz, 0x47524134ULL) % 2;
            b.column(lx, lz + 1, base + 1, base + height,
                     b.roll(lx, lz, 0x47524135ULL) < 40 ? Block::Veilstone
                                                       : Block::CrackedVeilstone);
        }
    }
    for (int side = -1; side <= 1; side += 2) {
        b.column(side, 4, base + 1, base + 3, Block::VeilWood);
    }
    if (b.roll(0, 4, 0x47524136ULL) < 70) b.put(0, 4, base + 3, Block::VeilWood);
    b.put(0, 3, base, Block::VeilGravel);
}

// Burial mound with a stair sunk into the ground and a small chamber beneath.
void buildCrypt(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -3; lz <= 3; ++lz) {
        for (int lx = -3; lx <= 3; ++lx) {
            if (lx == 0 && lz >= 1) continue;  // the stair trench
            const int height = 4 - std::max(std::abs(lx), std::abs(lz));
            for (int dy = 1; dy <= height; ++dy) {
                b.put(lx, lz, base + dy,
                      b.roll(lx, lz, 0x43525950ULL + static_cast<std::uint64_t>(dy)) < 35
                          ? Block::Veilstone : Block::CrackedVeilstone);
            }
        }
    }
    // Chamber: floor at base-3, three blocks of air above it.
    for (int lz = -2; lz <= 0; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) {
            b.put(lx, lz, base - 3, Block::VeilGravel);
            b.column(lx, lz, base - 2, base, Block::Air);
        }
    }
    // Stair down: each step one block lower.
    b.put(0, 3, base, Block::Air);
    b.put(0, 3, base - 1, Block::VeilStair);
    b.column(0, 2, base - 1, base, Block::Air);
    b.put(0, 2, base - 2, Block::VeilStair);
    b.column(0, 1, base - 2, base, Block::Air);
    b.put(0, 1, base - 3, Block::VeilStair);
    b.put(0, 1, base + 2, Block::CrackedVeilstone);  // arch over the stair
    for (int side = -1; side <= 1; side += 2) {
        b.column(side, 3, base + 1, base + 2, Block::VeilWood);
    }
    b.put(0, -1, base - 3, Block::VeilSeal);
    b.put(0, -2, base - 2, Block::Veilstone);
    b.put(0, -2, base - 1, Block::CrackedVeilstone);
}

// Freestanding broken archway with short wall stubs.
void buildGate(const SiteBuilder& b) {
    const int base = b.base;
    for (int side = -1; side <= 1; side += 2) {
        const int pillar = 6 + b.roll(side * 3, 0, 0x47415431ULL) % 2;
        b.column(side * 3, 0, base + 1, base + pillar, Block::ForgottenBricks);
        b.put(side * 3, 0, base + pillar + 1, Block::CrackedVeilstone);
        for (int lx = 4; lx <= 5; ++lx) {
            const int height = 1 + b.roll(side * lx, 0, 0x47415432ULL) % 3;
            b.column(side * lx, 0, base + 1, base + height, Block::ForgottenBricks);
        }
    }
    for (int lx = -2; lx <= 2; ++lx) {
        if (b.roll(lx, 0, 0x47415433ULL) < 72) {
            b.put(lx, 0, base + 7,
                  lx == 0 ? Block::CrackedVeilstone : Block::ForgottenBricks);
        }
    }
    for (int lz = -1; lz <= 1; ++lz) {
        for (int lx = -2; lx <= 2; ++lx) {
            if (b.roll(lx, lz, 0x47415434ULL) < 70) {
                b.put(lx, lz, base, Block::VeilGravel);
            }
        }
    }
    for (int side = -1; side <= 1; side += 2) {
        if (b.roll(side * 2, 1, 0x47415435ULL) < 45) {
            b.put(side * 2, 1, base + 1, Block::CrackedVeilstone);
        }
    }
}

// Walled courtyard with corner posts, a gate gap and a small altar keep.
void buildFort(const SiteBuilder& b) {
    const int base = b.base;
    for (int lz = -5; lz <= 5; ++lz) {
        for (int lx = -5; lx <= 5; ++lx) {
            const bool wallX = std::abs(lx) == 5;
            const bool wallZ = std::abs(lz) == 5;
            if (!wallX && !wallZ) {
                if (b.roll(lx, lz, 0x464f5231ULL) < 40) {
                    b.put(lx, lz, base, Block::VeilGravel);
                }
                continue;
            }
            const bool corner = wallX && wallZ;
            const bool gate = lz == 5 && std::abs(lx) <= 1;
            if (gate) continue;
            if (corner) {
                const int height = 5 + b.roll(lx, lz, 0x464f5232ULL) % 2;
                b.column(lx, lz, base + 1, base + height, Block::ForgottenBricks);
                b.put(lx, lz, base + height + 1, Block::CrackedVeilstone);
                continue;
            }
            if (b.roll(lx, lz, 0x464f5233ULL) < 12) continue;  // breach
            const int height = 2 + b.roll(lx, lz, 0x464f5234ULL) % 2;
            for (int dy = 1; dy <= height; ++dy) {
                b.put(lx, lz, base + dy,
                      b.roll(lx, lz, 0x464f5235ULL + static_cast<std::uint64_t>(dy)) < 15
                          ? Block::CrackedVeilstone : Block::ForgottenBricks);
            }
        }
    }
    for (int side = -1; side <= 1; side += 2) {
        b.column(side * 2, 5, base + 1, base + 4, Block::VeilWood);
    }
    for (int lz = -1; lz <= 1; ++lz) {
        for (int lx = -1; lx <= 1; ++lx) b.put(lx, lz, base + 1, Block::ForgottenBricks);
    }
    b.put(0, 0, base + 2, Block::ForgottenBricks);
    b.put(0, 0, base + 3, Block::VeilSeal);
    b.put(3, 2, base, Block::ScorchedVeilstone);
    b.put(-3, -3, base + 1, Block::VeilWood);
    if (b.roll(-3, -2, 0x464f5236ULL) < 70) b.put(-3, -2, base + 1, Block::VeilWood);
    b.put(0, 3, base, Block::VeilGravel);
}

void placeSettlement(Chunk& chunk, const Settlement& site, std::uint64_t seed) {
    const SiteBuilder b(chunk, site, seed);
    const int clearTop = siteClearTop(site.kind);

    // Level the ground (raise low columns) and clear the space above.
    for (int lz = -GridHalf; lz <= GridHalf; ++lz) {
        for (int lx = -GridHalf; lx <= GridHalf; ++lx) {
            if (!b.ok(lx, lz)) continue;
            const int g = b.groundAt(lx, lz);
            for (int y = g + 1; y <= b.base; ++y) {
                b.put(lx, lz, y, Block::BrokenVeilstone);
            }
            for (int y = std::max(b.base, g) + 1; y <= b.base + clearTop; ++y) {
                b.put(lx, lz, y, Block::Air);
            }
        }
    }

    switch (site.kind) {
    case SiteKind::Camp: buildCamp(b); break;
    case SiteKind::Hut: buildHut(b); break;
    case SiteKind::Tower: buildTower(b); break;
    case SiteKind::Longhouse: buildLonghouse(b); break;
    case SiteKind::Well: buildWell(b); break;
    case SiteKind::Shrine: buildShrine(b); break;
    case SiteKind::StoneCircle: buildStoneCircle(b); break;
    case SiteKind::Graveyard: buildGraveyard(b); break;
    case SiteKind::Crypt: buildCrypt(b); break;
    case SiteKind::Gate: buildGate(b); break;
    case SiteKind::Fort: buildFort(b); break;
    }
}

Settlement cachedSettlement(int cellX, int cellZ, std::uint64_t seed,
                            const std::optional<SpawnPoint>& landmark);

void placeSettlements(Chunk& chunk, std::uint64_t seed,
                      const std::optional<SpawnPoint>& landmark) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    const int firstCellX = floorDivide(startX, SettlementCell);
    const int lastCellX = floorDivide(startX + Chunk::Size - 1, SettlementCell);
    const int firstCellZ = floorDivide(startZ, SettlementCell);
    const int lastCellZ = floorDivide(startZ + Chunk::Size - 1, SettlementCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const Settlement site = cachedSettlement(cellX, cellZ, seed, landmark);
            if (site.found) placeSettlement(chunk, site, seed);
        }
    }
}

// ---------------------------------------------------------------- valleys: bridges, paths, veins, caves
// Everything here is derived from the seed. Features that span several chunks
// (bridges, paths, caves) are rebuilt identically by every chunk they touch and
// each chunk writes only its own columns.

constexpr float ValleyWall = 2.8f;   // fractureDistance below this is the cut

// Sites are searched with a lot of noise, so remember the last few hundred.
Settlement cachedSettlement(int cellX, int cellZ, std::uint64_t seed,
                            const std::optional<SpawnPoint>& landmark) {
    thread_local std::unordered_map<std::uint64_t, Settlement> cache;
    thread_local std::uint64_t cacheSeed = 0;
    thread_local bool cacheReady = false;
    if (!cacheReady || cacheSeed != seed) {
        cache.clear();
        cacheSeed = seed;
        cacheReady = true;
    }
    const std::uint64_t key =
        (static_cast<std::uint64_t>(static_cast<std::uint32_t>(cellX)) << 32U)
        | static_cast<std::uint32_t>(cellZ);
    const auto found = cache.find(key);
    if (found != cache.end()) return found->second;
    if (cache.size() > 400) cache.clear();
    const Settlement site = findSettlement(cellX, cellZ, seed, landmark);
    cache.emplace(key, site);
    return site;
}

bool inChunkColumn(const Chunk& chunk, int wx, int wz) {
    return floorDivide(wx, Chunk::Size) == chunk.chunkX()
        && floorDivide(wz, Chunk::Size) == chunk.chunkZ();
}

void putWorld(Chunk& chunk, int wx, int y, int wz, Block block) {
    if (!inChunkColumn(chunk, wx, wz) || y < 0 || y >= Chunk::Height) return;
    chunk.set(localCoordinate(wx), y, localCoordinate(wz), block);
}

Block getWorld(const Chunk& chunk, int wx, int y, int wz) {
    if (!inChunkColumn(chunk, wx, wz) || y < 0 || y >= Chunk::Height) {
        return Block::Air;
    }
    return chunk.get(localCoordinate(wx), y, localCoordinate(wz));
}

bool plainsLand(int wx, int wz, std::uint64_t seed) {
    return World::isLandAt(wx, wz, seed)
        && rawBiomeAt(wx, wz, seed) == Biome::FracturedPlains;
}

int plainsGround(int wx, int wz, std::uint64_t seed) {
    return heightForBiome(wx, wz, seed, Biome::FracturedPlains);
}

// ---- Glowing veins in the valley walls and vines hanging from the rim ----
void decorateValleys(Chunk& chunk, std::uint64_t seed) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    constexpr int offX[4] = {1, -1, 0, 0};
    constexpr int offZ[4] = {0, 0, 1, -1};
    for (int z = 0; z < Chunk::Size; ++z) {
        for (int x = 0; x < Chunk::Size; ++x) {
            const int wx = startX + x;
            const int wz = startZ + z;
            if (!plainsLand(wx, wz, seed)) continue;
            const float edge = fractureDistance(wx, wz, seed);
            if (edge >= ValleyWall || edge < 0.9f) continue;
            const int ground = plainsGround(wx, wz, seed);
            const std::uint64_t h = coordinateHash(seed, wx, 0, wz, 0x56414c4c4559ULL);

            // A dashed seam of light running along the wall.
            if (edge >= 1.75f && edge < 2.0f && h % 100U < 72U) {
                if (isSolidBlock(chunk.get(x, ground, z))) {
                    chunk.set(x, ground, z, Block::BlueVeinStone);
                }
            }
            // Veins dripping down the face.
            if ((h >> 8U) % 100U < 15U) {
                const int length = 2 + static_cast<int>((h >> 16U) % 5U);
                for (int y = ground; y > ground - length; --y) {
                    if (isSolidBlock(chunk.get(x, y, z))) {
                        chunk.set(x, y, z, Block::BlueVeinStone);
                    }
                }
            }
            // Vines hanging from the rim, attached to the taller neighbour.
            if (edge >= 1.0f && (h >> 24U) % 100U < 22U) {
                int rim = ground;
                for (int i = 0; i < 4; ++i) {
                    rim = std::max(rim, plainsGround(wx + offX[i], wz + offZ[i], seed));
                }
                if (rim - ground >= 2) {
                    const int length = 2 + static_cast<int>((h >> 32U) % 4U);
                    for (int y = rim; y > rim - length && y > ground; --y) {
                        if (chunk.get(x, y, z) == Block::Air) {
                            chunk.set(x, y, z, Block::VeilRoots);
                        }
                    }
                }
            }
        }
    }
}

// ---- Bridges across the valleys ----
struct Bridge {
    bool found{false};
    int x0{0};            // first deck column
    int z0{0};
    int dirX{1};
    int dirZ{0};
    int length{0};        // deck columns along the direction
    int firstValley{0};   // deck index of the first / last column over the cut
    int lastValley{0};
    int deckY{0};
    bool broken{false};
    std::uint64_t style{0};
};

constexpr int BridgeCell = 64;
constexpr int BridgeMargin = 20;
constexpr int BridgeReach = 18;

Bridge findBridge(int cellX, int cellZ, std::uint64_t seed,
                  const std::optional<SpawnPoint>& landmark) {
    Bridge none;
    if (coordinateHash(seed, cellX, 0, cellZ, 0x42524447ULL) % 100U >= 70U) return none;
    for (int attempt = 0; attempt < 32; ++attempt) {
        const std::uint64_t h = coordinateHash(seed, cellX, attempt, cellZ,
                                               0x4252444741544d50ULL);
        const int px = cellX * BridgeCell + BridgeMargin
            + static_cast<int>((h >> 8U)
                % static_cast<unsigned>(BridgeCell - 2 * BridgeMargin));
        const int pz = cellZ * BridgeCell + BridgeMargin
            + static_cast<int>((h >> 24U)
                % static_cast<unsigned>(BridgeCell - 2 * BridgeMargin));
        if (!plainsLand(px, pz, seed)) continue;
        if (landmark) {
            const int dx = px - landmark->x;
            const int dz = pz - landmark->z;
            if (dx * dx + dz * dz < 22 * 22) continue;
        }
        const float start = fractureDistance(px, pz, seed);
        if (start < ValleyEdge || start > 7.0f) continue;

        for (int turn = 0; turn < 4; ++turn) {
            const int d = static_cast<int>(((h >> 40U) + static_cast<unsigned>(turn)) % 4U);
            int tIn = -1;
            int tOut = -1;
            bool bad = false;
            for (int t = 1; t <= BridgeReach; ++t) {
                const int wx = px + DirX[d] * t;
                const int wz = pz + DirZ[d] * t;
                if (!plainsLand(wx, wz, seed)) { bad = true; break; }
                const float f = fractureDistance(wx, wz, seed);
                if (tIn < 0) {
                    if (f < ValleyEdge) tIn = t;
                } else if (f >= ValleyEdge) {
                    tOut = t;
                    break;
                }
            }
            if (bad || tIn < 1 || tOut < 0) continue;
            const int width = tOut - tIn;
            if (width < 3 || width > 12) continue;
            const int heightA = plainsGround(px + DirX[d] * (tIn - 1),
                                             pz + DirZ[d] * (tIn - 1), seed);
            const int heightB = plainsGround(px + DirX[d] * tOut,
                                             pz + DirZ[d] * tOut, seed);
            if (std::abs(heightA - heightB) > 3
                || std::min(heightA, heightB) <= WaterLevel + 2) {
                continue;
            }
            Bridge bridge;
            bridge.found = true;
            bridge.x0 = px + DirX[d] * (tIn - 2);
            bridge.z0 = pz + DirZ[d] * (tIn - 2);
            bridge.dirX = DirX[d];
            bridge.dirZ = DirZ[d];
            bridge.length = width + 4;
            bridge.firstValley = 2;
            bridge.lastValley = width + 1;
            bridge.deckY = std::max(heightA, heightB);
            bridge.style = coordinateHash(seed, px, 0, pz, 0x42525354ULL);
            bridge.broken = (bridge.style >> 8U) % 100U < 45U;
            return bridge;
        }
    }
    return none;
}

void placeBridge(Chunk& chunk, const Bridge& bridge, std::uint64_t seed) {
    const int perpX = -bridge.dirZ;
    const int perpZ = bridge.dirX;
    const int mid = (bridge.firstValley + bridge.lastValley) / 2;
    const int span = bridge.lastValley - bridge.firstValley + 1;
    const int deckY = bridge.deckY;
    for (int i = 0; i < bridge.length; ++i) {
        const float u = bridge.length > 1
            ? static_cast<float>(i) / static_cast<float>(bridge.length - 1) : 0.0f;
        const float centre = 1.0f - (2.0f * u - 1.0f) * (2.0f * u - 1.0f);
        const bool end = i < 2 || i >= bridge.length - 2;
        for (int lat = -1; lat <= 1; ++lat) {
            const int wx = bridge.x0 + bridge.dirX * i + perpX * lat;
            const int wz = bridge.z0 + bridge.dirZ * i + perpZ * lat;
            if (!inChunkColumn(chunk, wx, wz)) continue;
            const auto roll = [&](std::uint64_t salt) {
                return static_cast<int>(coordinateHash(seed, wx, 0, wz, salt) % 100U);
            };
            for (int y = deckY + 1; y <= deckY + 3; ++y) {
                putWorld(chunk, wx, y, wz, Block::Air);
            }
            float gap = bridge.broken ? 0.14f + 0.50f * centre
                                      : 0.04f + 0.10f * centre;
            if (lat == 0) gap *= 0.5f;
            const bool present = end
                || static_cast<float>(roll(0x42504c4bULL)) >= gap * 100.0f;
            if (present) putWorld(chunk, wx, deckY, wz, Block::VeilWood);

            if (end) {
                const int ground = plainsGround(wx, wz, seed);
                for (int y = ground + 1; y < deckY; ++y) {
                    putWorld(chunk, wx, y, wz, Block::ForgottenBricks);
                }
            }
            if (i == mid && span >= 6 && lat != 0 && roll(0x42504c52ULL) < 75) {
                const int ground = plainsGround(wx, wz, seed);
                for (int y = ground + 1; y < deckY; ++y) {
                    putWorld(chunk, wx, y, wz, Block::VeilWood);
                }
            }
            if (present && lat != 0 && i % 2 == 0 && roll(0x42525049ULL) < 72) {
                putWorld(chunk, wx, deckY + 1, wz, Block::VeilWood);
                if (roll(0x42525050ULL) < 35) {
                    putWorld(chunk, wx, deckY + 2, wz, Block::VeilWood);
                }
            }
            if (present && roll(0x42525454ULL) < 18) {
                for (int dy = 1; dy <= 3; ++dy) {
                    if (getWorld(chunk, wx, deckY - dy, wz) == Block::Air) {
                        putWorld(chunk, wx, deckY - dy, wz, Block::VeilRoots);
                    }
                }
            }
        }
    }
}

void placeBridges(Chunk& chunk, std::uint64_t seed,
                  const std::optional<SpawnPoint>& landmark) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    for (int cellZ = floorDivide(startZ, BridgeCell);
         cellZ <= floorDivide(startZ + Chunk::Size - 1, BridgeCell); ++cellZ) {
        for (int cellX = floorDivide(startX, BridgeCell);
             cellX <= floorDivide(startX + Chunk::Size - 1, BridgeCell); ++cellX) {
            const Bridge bridge = findBridge(cellX, cellZ, seed, landmark);
            if (bridge.found) placeBridge(chunk, bridge, seed);
        }
    }
}

// ---- Winding gravel paths between neighbouring sites ----
void drawPath(Chunk& chunk, const Settlement& a, const Settlement& b,
              std::uint64_t seed) {
    constexpr float PathPi = 3.14159265f;
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    const float ax = static_cast<float>(a.x);
    const float az = static_cast<float>(a.z);
    const float dx = static_cast<float>(b.x) - ax;
    const float dz = static_cast<float>(b.z) - az;
    const float length = std::sqrt(dx * dx + dz * dz);
    if (length < 6.0f || length > 110.0f) return;
    constexpr float Slack = 7.0f;
    if (std::max(ax, ax + dx) + Slack < static_cast<float>(startX)
        || std::min(ax, ax + dx) - Slack >= static_cast<float>(startX + Chunk::Size)
        || std::max(az, az + dz) + Slack < static_cast<float>(startZ)
        || std::min(az, az + dz) - Slack >= static_cast<float>(startZ + Chunk::Size)) {
        return;
    }
    const std::uint64_t h = coordinateHash(seed, a.x, a.z, b.x ^ (b.z * 7919),
                                           0x504154484c4e4bULL);
    const float phase = static_cast<float>(h % 628U) / 100.0f;
    const float amplitude = 2.0f + static_cast<float>((h >> 10U) % 4U);
    const float waves = 1.5f + 0.5f * static_cast<float>((h >> 16U) % 3U);
    const float perpX = -dz / length;
    const float perpZ = dx / length;
    const bool alongX = std::fabs(dx) > std::fabs(dz);

    for (float s = 0.0f; s <= length; s += 1.0f) {
        const float t = s / length;
        const float lateral = std::sin(t * PathPi * waves + phase) * amplitude
            * std::sin(t * PathPi);
        const int wx = static_cast<int>(std::lround(ax + dx * t + perpX * lateral));
        const int wz = static_cast<int>(std::lround(az + dz * t + perpZ * lateral));
        for (int w = 0; w < 2; ++w) {
            const int cx = wx + (w == 1 && !alongX ? 1 : 0);
            const int cz = wz + (w == 1 && alongX ? 1 : 0);
            if (!inChunkColumn(chunk, cx, cz)) continue;
            if (w == 1 && coordinateHash(seed, cx, 0, cz, 0x50575744ULL) % 100U >= 60U) {
                continue;
            }
            if (coordinateHash(seed, cx, 0, cz, 0x50524147ULL) % 100U >= 90U) continue;
            if (!plainsLand(cx, cz, seed)
                || fractureDistance(cx, cz, seed) < ValleyEdge + 0.5f) {
                continue;
            }
            const int ground = plainsGround(cx, cz, seed);
            if (ground <= WaterLevel) continue;
            const int lx = localCoordinate(cx);
            const int lz = localCoordinate(cz);
            if (chunk.get(lx, ground, lz) == Block::Air
                || chunk.get(lx, ground + 1, lz) != Block::Air) {
                continue;
            }
            chunk.set(lx, ground, lz, Block::VeilGravel);
        }
    }
}

void placePaths(Chunk& chunk, std::uint64_t seed,
                const std::optional<SpawnPoint>& landmark) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    const int firstX = floorDivide(startX, SettlementCell) - 1;
    const int lastX = floorDivide(startX + Chunk::Size - 1, SettlementCell);
    const int firstZ = floorDivide(startZ, SettlementCell) - 1;
    const int lastZ = floorDivide(startZ + Chunk::Size - 1, SettlementCell);
    for (int cellZ = firstZ; cellZ <= lastZ; ++cellZ) {
        for (int cellX = firstX; cellX <= lastX; ++cellX) {
            const Settlement a = cachedSettlement(cellX, cellZ, seed, landmark);
            if (!a.found) continue;
            for (int link = 0; link < 2; ++link) {
                if (coordinateHash(seed, cellX, link + 1, cellZ, 0x50415448ULL)
                    % 100U >= 85U) {
                    continue;
                }
                const Settlement b = cachedSettlement(
                    cellX + (link == 0 ? 1 : 0), cellZ + (link == 1 ? 1 : 0),
                    seed, landmark);
                if (b.found) drawPath(chunk, a, b, seed);
            }
        }
    }
}

// ---- Hidden caves dug into the valley walls ----
struct WallCave {
    bool found{false};
    int x{0};            // entrance column, on the wall
    int z{0};
    int dirX{0};         // outward, away from the valley
    int dirZ{1};
    int floorY{0};
    std::uint64_t style{0};
};

constexpr int CaveCell = 64;
constexpr int CaveMargin = 16;

WallCave findWallCave(int cellX, int cellZ, std::uint64_t seed) {
    WallCave none;
    if (coordinateHash(seed, cellX, 0, cellZ, 0x43415645ULL) % 100U >= 55U) return none;
    for (int attempt = 0; attempt < 40; ++attempt) {
        const std::uint64_t h = coordinateHash(seed, cellX, attempt, cellZ,
                                               0x4341564550544bULL);
        const int px = cellX * CaveCell + CaveMargin
            + static_cast<int>((h >> 8U)
                % static_cast<unsigned>(CaveCell - 2 * CaveMargin));
        const int pz = cellZ * CaveCell + CaveMargin
            + static_cast<int>((h >> 24U)
                % static_cast<unsigned>(CaveCell - 2 * CaveMargin));
        if (!plainsLand(px, pz, seed)) continue;
        const float edge = fractureDistance(px, pz, seed);
        if (edge < 0.9f || edge > 1.8f) continue;

        int outward = -1;
        float best = edge + 1.5f;
        for (int d = 0; d < 4; ++d) {
            const float sample = fractureDistance(px + DirX[d] * 3, pz + DirZ[d] * 3, seed);
            if (sample > best) {
                best = sample;
                outward = d;
            }
        }
        if (outward < 0) continue;
        const int dx = DirX[outward];
        const int dz = DirZ[outward];
        const int floorY = plainsGround(px, pz, seed);
        if (floorY <= WaterLevel + 3) continue;
        if (plainsGround(px - dx, pz - dz, seed) > floorY) continue;

        bool fits = true;
        for (int k = 3; k <= 6 && fits; ++k) {
            const int wx = px + dx * k;
            const int wz = pz + dz * k;
            fits = plainsLand(wx, wz, seed) && plainsGround(wx, wz, seed) >= floorY + 3;
        }
        for (int k = 7; k <= 10 && fits; ++k) {
            for (int lat = -1; lat <= 1 && fits; ++lat) {
                const int wx = px + dx * k - dz * lat;
                const int wz = pz + dz * k + dx * lat;
                fits = plainsLand(wx, wz, seed)
                    && plainsGround(wx, wz, seed) >= floorY + 4;
            }
        }
        if (!fits) continue;

        WallCave cave;
        cave.found = true;
        cave.x = px;
        cave.z = pz;
        cave.dirX = dx;
        cave.dirZ = dz;
        cave.floorY = floorY;
        cave.style = coordinateHash(seed, px, 0, pz, 0x43565354ULL);
        return cave;
    }
    return none;
}

void placeWallCave(Chunk& chunk, const WallCave& cave, std::uint64_t seed) {
    const int y0 = cave.floorY;
    const int perpX = -cave.dirZ;
    const int perpZ = cave.dirX;
    const auto at = [&](int k, int lat, int y, Block block) {
        putWorld(chunk, cave.x + cave.dirX * k + perpX * lat, y,
                 cave.z + cave.dirZ * k + perpZ * lat, block);
    };
    const auto roll = [&](int k, int lat, std::uint64_t salt) {
        return static_cast<int>(coordinateHash(
            seed, cave.x + cave.dirX * k + perpX * lat, 0,
            cave.z + cave.dirZ * k + perpZ * lat, salt) % 100U);
    };

    // Tunnel: two blocks high, one wide.
    for (int k = 0; k <= 6; ++k) {
        at(k, 0, y0 + 1, Block::Air);
        at(k, 0, y0 + 2, Block::Air);
    }
    // Chamber: 3 x 3, three blocks high, with glowing veins in the stone.
    for (int k = 7; k <= 9; ++k) {
        for (int lat = -1; lat <= 1; ++lat) {
            at(k, lat, y0, Block::VeilGravel);
            for (int y = y0 + 1; y <= y0 + 3; ++y) at(k, lat, y, Block::Air);
            if (roll(k, lat, 0x43454c4cULL) < 45) at(k, lat, y0 + 4, Block::BlueVeinStone);
        }
    }
    for (int k = 7; k <= 10; ++k) {
        for (int lat = -2; lat <= 2; lat += (k == 10 ? 1 : 4)) {
            for (int y = y0 + 1; y <= y0 + 2; ++y) {
                if (roll(k, lat, 0x43574c4cULL + static_cast<std::uint64_t>(y)) < 38) {
                    at(k, lat, y, Block::BlueVeinStone);
                }
            }
        }
    }
    // What was left inside.
    if ((cave.style >> 8U) % 100U < 40U) {
        at(9, 0, y0, Block::VeilSeal);
    } else {
        at(9, 0, y0 + 1, Block::CrackedVeilstone);
        at(9, 1, y0 + 1, Block::VeilWood);
    }
    at(8, -1, y0 + 1, Block::CrackedVeilstone);
    // A curtain of roots over the mouth.
    for (int y = y0 + 1; y <= y0 + 2; ++y) {
        if (roll(0, 0, 0x4352544eULL + static_cast<std::uint64_t>(y)) < 70) {
            at(0, 0, y, Block::VeilRoots);
        }
    }
}

void placeWallCaves(Chunk& chunk, std::uint64_t seed) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    for (int cellZ = floorDivide(startZ, CaveCell);
         cellZ <= floorDivide(startZ + Chunk::Size - 1, CaveCell); ++cellZ) {
        for (int cellX = floorDivide(startX, CaveCell);
             cellX <= floorDivide(startX + Chunk::Size - 1, CaveCell); ++cellX) {
            const WallCave cave = findWallCave(cellX, cellZ, seed);
            if (cave.found) placeWallCave(chunk, cave, seed);
        }
    }
}

void placeValleyFeatures(Chunk& chunk, std::uint64_t seed,
                         const std::optional<SpawnPoint>& landmark) {
    decorateValleys(chunk, seed);
    placePaths(chunk, seed, landmark);
    placeBridges(chunk, seed, landmark);
    placeWallCaves(chunk, seed);
}

void placeScatteredBlueOutcrops(Chunk& chunk, std::uint64_t seed,
                                const std::optional<SpawnPoint>& landmark) {
    constexpr int CellSize = 32;
    constexpr int SearchMargin = 4;
    const int chunkStartX = chunk.chunkX() * Chunk::Size;
    const int chunkStartZ = chunk.chunkZ() * Chunk::Size;
    const int firstCellX = floorDivide(chunkStartX - SearchMargin, CellSize);
    const int lastCellX = floorDivide(
        chunkStartX + Chunk::Size - 1 + SearchMargin, CellSize);
    const int firstCellZ = floorDivide(chunkStartZ - SearchMargin, CellSize);
    const int lastCellZ = floorDivide(
        chunkStartZ + Chunk::Size - 1 + SearchMargin, CellSize);

    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const std::uint64_t feature = coordinateHash(
                seed, cellX, 0, cellZ, 0x5645494e4f555443ULL);
            if (feature % 100U >= 35U) continue;

            const int centerX = cellX * CellSize + CellSize / 2
                + static_cast<int>((feature >> 8U) % 25U) - 12;
            const int centerZ = cellZ * CellSize + CellSize / 2
                + static_cast<int>((feature >> 16U) % 25U) - 12;
            if (floorDivide(centerX, Chunk::Size) != chunk.chunkX()
                && (centerX - 2 > chunkStartX + Chunk::Size - 1
                    || centerX + 2 < chunkStartX)) {
                continue;
            }
            if (floorDivide(centerZ, Chunk::Size) != chunk.chunkZ()
                && (centerZ - 2 > chunkStartZ + Chunk::Size - 1
                    || centerZ + 2 < chunkStartZ)) {
                continue;
            }
            if (rawBiomeAt(centerX, centerZ, seed) != Biome::FracturedPlains
                || !World::isLandAt(centerX, centerZ, seed)
                || fractureDistance(centerX, centerZ, seed) < 2.0f) {
                continue;
            }
            if (landmark) {
                const int dx = centerX - landmark->x;
                const int dz = centerZ - landmark->z;
                if (dx * dx + dz * dz < 15 * 15) continue;
            }

            const int columnHeight = 2 + static_cast<int>((feature >> 24U) % 2U);
            for (int dz = -1; dz <= 1; ++dz) {
                for (int dx = -1; dx <= 1; ++dx) {
                    const int stonePattern = static_cast<int>(feature % 3U)
                        + dx * 3 + dz * 5;
                    if ((dx == 0 && dz == 0) || stonePattern % 3 == 0) {
                        const int x = centerX + dx;
                        const int z = centerZ + dz;
                        if (floorDivide(x, Chunk::Size) != chunk.chunkX()
                            || floorDivide(z, Chunk::Size) != chunk.chunkZ()
                            || rawBiomeAt(x, z, seed) != Biome::FracturedPlains
                            || fractureDistance(x, z, seed) < 3.0f) {
                            continue;
                        }
                        const int y = heightForBiome(
                            x, z, seed, Biome::FracturedPlains);
                        if (y + 1 >= Chunk::Height
                            || chunk.get(localCoordinate(x), y + 1,
                                         localCoordinate(z)) != Block::Air) {
                            continue;
                        }
                        chunk.set(localCoordinate(x), y + 1, localCoordinate(z),
                                  Block::FracturedVeilstone);
                        if (dx == 0 && dz == 0) {
                            for (int rise = 2; rise <= columnHeight; ++rise) {
                                chunk.set(localCoordinate(x), y + rise,
                                          localCoordinate(z),
                                          rise == columnHeight
                                              ? Block::BlueVeinStone
                                              : Block::FracturedVeilstone);
                            }
                        }
                    }
                }
            }
        }
    }
}

}

bool World::isWithinBounds(int worldX, int worldZ) {
    return worldX >= WorldMin && worldX < WorldMax
        && worldZ >= WorldMin && worldZ < WorldMax;
}

bool World::isLandAt(int worldX, int worldZ, std::uint64_t seed) {
    return isWithinBounds(worldX, worldZ)
        && islandField(worldX, worldZ, seed) > IslandThreshold;
}

Biome World::biomeAt(int worldX, int worldZ, std::uint64_t seed) {
    return rawBiomeAt(worldX, worldZ, seed);
}

Block World::surfaceMaterialAt(int worldX, int worldZ, std::uint64_t seed) {
    return terrainSurfaceMaterial(worldX, worldZ, seed,
                                  rawBiomeAt(worldX, worldZ, seed));
}

int World::surfaceHeightAt(int worldX, int worldZ, std::uint64_t seed) {
    return heightForBiome(worldX, worldZ, seed,
                          rawBiomeAt(worldX, worldZ, seed));
}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed) {
    const int worldStartX = chunk.chunkX() * Chunk::Size;
    const int worldStartZ = chunk.chunkZ() * Chunk::Size;

    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = worldStartX + localX;
            const int worldZ = worldStartZ + localZ;
            if (!isWithinBounds(worldX, worldZ)) continue;
            const Biome biome = rawBiomeAt(worldX, worldZ, seed);
            const int surface = heightForBiome(worldX, worldZ, seed, biome);
            const bool ocean = biome == Biome::OpenOcean;
            Block topBlock = ocean ? Block::AshenStone
                : terrainSurfaceMaterial(worldX, worldZ, seed, biome);
            if (!ocean && biome != Biome::HollowMarsh
                && topBlock != Block::Veilstone
                && coordinateHash(seed, worldX, 0, worldZ, 0x47524156454cULL) % 31U == 0U) {
                topBlock = Block::Veilstone;
            }

            const int solidFloor = ocean
                ? std::max(16, surface - 2) : surface;
            for (int y = 0; y <= solidFloor; ++y) {
                Block block = Block::Veilstone;
                if (y == solidFloor) {
                    block = topBlock;
                } else if (!ocean && y >= solidFloor - 2) {
                    block = terrainSurfaceMaterial(worldX, worldZ, seed, biome);
                } else if (!ocean && biome == Biome::AshenWaste
                           && y >= solidFloor - 7) {
                    block = Block::AshenStone;
                } else if (!ocean && biome == Biome::ShatteredHighlands
                           && y >= solidFloor - 5) {
                    block = Block::CrackedVeilstone;
                } else if (ocean && y >= solidFloor - 1) {
                    block = Block::AshenStone;
                }

                if (y > 5 && y < solidFloor - 3) {
                    const float cave = noise3(seed,
                        static_cast<float>(worldX) / 12.0f,
                        static_cast<float>(y) / 8.0f,
                        static_cast<float>(worldZ) / 12.0f,
                        0x4341564553ULL);
                    if (cave > 0.48f) continue;
                }
                chunk.set(localX, y, localZ, block);
            }

            const bool floodedMarsh = biome == Biome::HollowMarsh
                && surface < WaterLevel;
            if (ocean || floodedMarsh || surface < WaterLevel - 5) {
                for (int y = solidFloor + 1; y <= WaterLevel; ++y) {
                    chunk.set(localX, y, localZ, Block::PaleVeilWater);
                }
            }

            placeFloatingIslandColumn(chunk, localX, localZ,
                                      worldX, worldZ, seed);
        }
    }

    const int minWorldX = worldStartX - 2;
    const int maxWorldX = worldStartX + Chunk::Size + 1;
    const int minWorldZ = worldStartZ - 2;
    const int maxWorldZ = worldStartZ + Chunk::Size + 1;
    for (int worldZ = minWorldZ; worldZ <= maxWorldZ; ++worldZ) {
        for (int worldX = minWorldX; worldX <= maxWorldX; ++worldX) {
            if (floorDivide(worldX, Chunk::Size) != chunk.chunkX()
                || floorDivide(worldZ, Chunk::Size) != chunk.chunkZ()
                || !isLandAt(worldX, worldZ, seed)
                || rawBiomeAt(worldX, worldZ, seed) != Biome::WitheredForest
                || !hasTreeAt(worldX, worldZ, seed)) {
                continue;
            }
            placeTree(chunk, worldX, worldZ,
                      surfaceHeightAt(worldX, worldZ, seed), seed);
        }
    }

    const int regionChunkX = floorDivide(chunk.chunkX(), 8) * 8;
    const int regionChunkZ = floorDivide(chunk.chunkZ(), 8) * 8;
    if (chunk.chunkX() == regionChunkX && chunk.chunkZ() == regionChunkZ) {
        const int anchorX = regionChunkX * Chunk::Size + 2;
        const int anchorZ = regionChunkZ * Chunk::Size + 2;
        const std::uint64_t ruinRoll =
            coordinateHash(seed, anchorX, 0, anchorZ, 0x5255494eULL);
        const Biome siteBiome = rawBiomeAt(anchorX + 5, anchorZ + 5, seed);
        if (isLandAt(anchorX + 5, anchorZ + 5, seed)
            && siteBiome != Biome::OpenOcean
            && siteBiome != Biome::HollowMarsh
            && ruinRoll % 2U == 0U) {
            placeRuin(chunk, anchorX, anchorZ, seed);
        }
    }

    const auto blueVeinMountain = findBlueVeinMountain(seed);
    const auto plainsSpawn = findSpawnPointInBiome(Biome::FracturedPlains, seed);
    if (blueVeinMountain) {
        placeBlueVeinMountain(chunk, *blueVeinMountain, seed);
        if (plainsSpawn) {
            placeAncientFootprintTrail(chunk, *plainsSpawn,
                                       *blueVeinMountain, seed);
        }
    }
    placeScatteredBlueOutcrops(chunk, seed, blueVeinMountain);
    placeValleyFeatures(chunk, seed, blueVeinMountain);
    placeSettlements(chunk, seed, blueVeinMountain);
}

SpawnPoint World::findSpawnPoint(std::uint64_t seed) {
    for (int radius = 0; radius <= 1024; radius += 8) {
        for (int z = -radius; z <= radius; z += 8) {
            for (int x = -radius; x <= radius; x += 8) {
                if (radius != 0 && std::abs(x) != radius
                    && std::abs(z) != radius) {
                    continue;
                }
                const Biome biome = rawBiomeAt(x, z, seed);
                const int surface = heightForBiome(x, z, seed, biome);
                if (biome == Biome::OpenOcean || biome == Biome::HollowMarsh
                    || surface < WaterLevel) {
                    continue;
                }

                int nearbyLand = 0;
                for (int sampleZ = -16; sampleZ <= 16; sampleZ += 8) {
                    for (int sampleX = -16; sampleX <= 16; sampleX += 8) {
                        nearbyLand += isLandAt(x + sampleX, z + sampleZ, seed)
                            ? 1 : 0;
                    }
                }
                if (nearbyLand >= 25) return {x, surface + 1, z};
            }
        }
    }
    for (int radius = 0; radius <= 1024; radius += 4) {
        for (int z = -radius; z <= radius; z += 4) {
            for (int x = -radius; x <= radius; x += 4) {
                if (radius != 0 && std::abs(x) != radius
                    && std::abs(z) != radius) {
                    continue;
                }
                const Biome biome = rawBiomeAt(x, z, seed);
                if (biome == Biome::OpenOcean || biome == Biome::HollowMarsh) continue;
                const int surface = heightForBiome(x, z, seed, biome);
                if (surface >= WaterLevel) return {x, surface + 1, z};
            }
        }
    }
    const int surface = heightForBiome(0, 0, seed, rawBiomeAt(0, 0, seed));
    return {0, surface + 1, 0};
}

std::optional<SpawnPoint> World::findSpawnPointInBiome(
    Biome targetBiome, std::uint64_t seed) {
    using CacheKey = std::pair<std::uint64_t, Biome>;
    static std::mutex cacheMutex;
    static std::map<CacheKey, std::optional<SpawnPoint>> cache;
    const CacheKey key{seed, targetBiome};
    {
        std::lock_guard<std::mutex> lock(cacheMutex);
        const auto found = cache.find(key);
        if (found != cache.end()) return found->second;
    }

    constexpr int SearchRadius = 32768;
    constexpr int SearchStep = 8;
    for (int radius = 0; radius <= SearchRadius; radius += SearchStep) {
        for (int z = -radius; z <= radius; z += SearchStep) {
            for (int x = -radius; x <= radius; x += SearchStep) {
                if (radius != 0 && std::abs(x) != radius
                    && std::abs(z) != radius) {
                    continue;
                }

                if (rawBiomeAt(x, z, seed) != targetBiome
                    || !isLandAt(x, z, seed)) {
                    continue;
                }
                const int surface = heightForBiome(x, z, seed, targetBiome);
                if (surface < WaterLevel) continue;

                const Block surfaceBlock = terrainSurfaceMaterial(
                    x, z, seed, targetBiome);
                if (surfaceBlock == Block::BlueVeinStone
                    || surfaceBlock == Block::FracturedVeilstone) {
                    continue;
                }

                int nearbyBiome = 0;
                for (int sampleZ = -16; sampleZ <= 16; sampleZ += 8) {
                    for (int sampleX = -16; sampleX <= 16; sampleX += 8) {
                        nearbyBiome += rawBiomeAt(x + sampleX, z + sampleZ, seed)
                            == targetBiome ? 1 : 0;
                    }
                }
                if (nearbyBiome >= 17) {
                    const std::optional<SpawnPoint> result =
                        SpawnPoint{x, surface + 1, z};
                    std::lock_guard<std::mutex> lock(cacheMutex);
                    return cache.emplace(key, result).first->second;
                }
            }
        }
    }
    std::lock_guard<std::mutex> lock(cacheMutex);
    return cache.emplace(key, std::nullopt).first->second;
}

std::optional<SpawnPoint> World::findBlueVeinMountain(std::uint64_t seed) {
    static std::mutex cacheMutex;
    static std::map<std::uint64_t, std::optional<SpawnPoint>> cache;
    {
        std::lock_guard<std::mutex> lock(cacheMutex);
        const auto found = cache.find(seed);
        if (found != cache.end()) return found->second;
    }

    std::optional<SpawnPoint> mountain;
    const auto origin = findSpawnPointInBiome(Biome::FracturedPlains, seed);
    if (origin) {
        constexpr int SearchRadius = 256;
        constexpr int SearchStep = 4;
        for (int radius = 20; radius <= SearchRadius && !mountain;
             radius += SearchStep) {
            for (int z = -radius; z <= radius && !mountain; z += SearchStep) {
                for (int x = -radius; x <= radius; x += SearchStep) {
                    if (std::abs(x) != radius && std::abs(z) != radius) continue;
                    const int worldX = origin->x + x;
                    const int worldZ = origin->z + z;
                    if (!isLandAt(worldX, worldZ, seed)
                        || rawBiomeAt(worldX, worldZ, seed)
                            != Biome::FracturedPlains) {
                        continue;
                    }

                    int plainsNeighbors = 0;
                    for (int sampleZ = -8; sampleZ <= 8; sampleZ += 4) {
                        for (int sampleX = -8; sampleX <= 8; sampleX += 4) {
                            plainsNeighbors += rawBiomeAt(
                                worldX + sampleX, worldZ + sampleZ, seed)
                                == Biome::FracturedPlains ? 1 : 0;
                        }
                    }
                    const int surface = heightForBiome(
                        worldX, worldZ, seed, Biome::FracturedPlains);
                    if (plainsNeighbors >= 20 && surface >= WaterLevel
                        && terrainSurfaceMaterial(worldX, worldZ, seed,
                            Biome::FracturedPlains) != Block::BlueVeinStone) {
                        mountain = SpawnPoint{worldX, surface + 1, worldZ};
                        break;
                    }
                }
            }
        }
    }

    {
        std::lock_guard<std::mutex> lock(cacheMutex);
        cache.emplace(seed, mountain);
    }
    return mountain;
}

std::vector<World::LairSite> World::findCreatureLairs(
    int centerX, int centerZ, int radius, std::uint64_t seed) {
    std::vector<LairSite> lairs;
    const std::optional<SpawnPoint> landmark = findBlueVeinMountain(seed);
    const int firstCellX = floorDivide(centerX - radius, SettlementCell);
    const int lastCellX = floorDivide(centerX + radius, SettlementCell);
    const int firstCellZ = floorDivide(centerZ - radius, SettlementCell);
    const int lastCellZ = floorDivide(centerZ + radius, SettlementCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const Settlement site = findSettlement(cellX, cellZ, seed, landmark);
            if (!site.found) continue;
            const char* kind = nullptr;
            switch (site.kind) {
            case SiteKind::Shrine: kind = "shrine"; break;
            case SiteKind::StoneCircle: kind = "stone circle"; break;
            case SiteKind::Crypt: kind = "crypt"; break;
            case SiteKind::Fort: kind = "ruined fort"; break;
            default: break;
            }
            if (kind != nullptr) lairs.push_back({site.x, site.baseY, site.z, kind});
        }
    }
    return lairs;
}

FogColor World::skyColor() {
    return {0.12f, 0.105f, 0.15f};
}

}
