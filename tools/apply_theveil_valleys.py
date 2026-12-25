#!/usr/bin/env python3
"""Valley life for The Veil: bridges, gravel paths, glowing veins, vines, caves.

Needs the settlements script (v2) applied first. Everything is derived from the
world seed; every chunk rebuilds the same feature and writes only its own
columns. Safe to run twice (it replaces its own earlier block).
"""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
WORLD = ROOT / "src" / "VeilWorld.cpp"
TESTS = ROOT / "tests"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_veil_valleys"

SETTLEMENT_MARK = "// ---------------------------------------------------------------- camps and buildings"
VALLEY_MARK = "// ---------------------------------------------------------------- valleys: bridges, paths, veins, caves"
VALLEY_CODE = r'''// ---------------------------------------------------------------- valleys: bridges, paths, veins, caves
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

'''

TEST_CPP = r'''#include "VeilWorld.hpp"

#include <cstdint>
#include <iostream>

using namespace veil_dim;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}
}  // namespace

int main() {
    const std::uint64_t seed = 1337;
    const auto origin = World::findSpawnPointInBiome(Biome::FracturedPlains, seed);
    check(origin.has_value(), "the seed has a Fractured Plains area");
    if (!origin) return 1;

    constexpr int Radius = 18;  // chunks around the plains spawn
    const int centerX = origin->x / Chunk::Size;
    const int centerZ = origin->z / Chunk::Size;
    long bridgeBlocks = 0;
    long veinBlocks = 0;
    long vines = 0;
    long pathBlocks = 0;

    for (int cz = centerZ - Radius; cz <= centerZ + Radius; ++cz) {
        for (int cx = centerX - Radius; cx <= centerX + Radius; ++cx) {
            Chunk chunk(cx, cz);
            World::generateChunkData(chunk, seed);
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    const int wx = cx * Chunk::Size + x;
                    const int wz = cz * Chunk::Size + z;
                    if (World::biomeAt(wx, wz, seed) != Biome::FracturedPlains) continue;
                    const int ground = World::surfaceHeightAt(wx, wz, seed);
                    const Block natural = World::surfaceMaterialAt(wx, wz, seed);
                    const bool valley = natural == Block::FracturedVeilstone
                        || natural == Block::BlueVeinStone;
                    if (valley) {
                        if (chunk.get(x, ground, z) == Block::BlueVeinStone
                            && natural == Block::FracturedVeilstone) {
                            ++veinBlocks;
                        }
                        for (int y = ground + 1; y < ground + 12; ++y) {
                            const Block b = chunk.get(x, y, z);
                            if (b == Block::VeilWood) ++bridgeBlocks;
                            if (b == Block::VeilRoots) ++vines;
                        }
                    } else if (chunk.get(x, ground, z) == Block::VeilGravel) {
                        ++pathBlocks;
                    }
                }
            }
        }
    }
    check(bridgeBlocks > 0, "bridges span the valleys");
    check(veinBlocks > 50, "valley walls have glowing veins");
    check(vines > 0, "vines hang in the valleys");
    check(pathBlocks > 50, "gravel paths run across the plains");

    Chunk a(centerX, centerZ);
    Chunk b(centerX, centerZ);
    World::generateChunkData(a, seed);
    World::generateChunkData(b, seed);
    bool same = true;
    for (int y = 0; y < Chunk::Height && same; ++y)
        for (int z = 0; z < Chunk::Size && same; ++z)
            for (int x = 0; x < Chunk::Size; ++x)
                if (a.get(x, y, z) != b.get(x, y, z)) { same = false; break; }
    check(same, "chunks generate identically every time");

    if (failures == 0) {
        std::cout << "Valley tests passed (" << bridgeBlocks << " bridge blocks, "
                  << veinBlocks << " veins, " << vines << " vines, "
                  << pathBlocks << " path blocks).\n";
    }
    return failures == 0 ? 0 : 1;
}
'''

CMAKE_APPEND = '''
add_executable(the_veil_valley_tests tests/VeilValleyTests.cpp)
target_link_libraries(the_veil_valley_tests PRIVATE the_veil)
target_compile_options(the_veil_valley_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_valley_tests COMMAND the_veil_valley_tests)
'''

ANCHOR_FUNCTION = "void placeScatteredBlueOutcrops(Chunk& chunk, std::uint64_t seed,"
INCLUDE_ANCHOR = "#include <mutex>\n"
PLACE_DEF = "void placeSettlements(Chunk& chunk, std::uint64_t seed,"
FORWARD_DECL = (
    "Settlement cachedSettlement(int cellX, int cellZ, std::uint64_t seed,\n"
    "                            const std::optional<SpawnPoint>& landmark);\n\n")
OLD_FIND = "const Settlement site = findSettlement(cellX, cellZ, seed, landmark);"
NEW_FIND = "const Settlement site = cachedSettlement(cellX, cellZ, seed, landmark);"
SETTLE_CALL = "    placeSettlements(chunk, seed, blueVeinMountain);\n"
VALLEY_CALL = "    placeValleyFeatures(chunk, seed, blueVeinMountain);\n"


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def need_once(text, anchor, label):
    if text.count(anchor) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}): {anchor.strip()!r}\n"
                         "VeilWorld.cpp changed since this script was written; "
                         "send me the file and I will adapt it.")


def main():
    if not WORLD.exists():
        raise SystemExit(f"Run from the project root. Missing {WORLD}")
    text = WORLD.read_text(encoding="utf-8")
    if SETTLEMENT_MARK not in text:
        raise SystemExit("Run apply_theveil_settlements_v2.py first "
                         "(this script builds on its camps and buildings).")
    backup(WORLD)

    if "#include <unordered_map>" not in text:
        need_once(text, INCLUDE_ANCHOR, "includes")
        text = text.replace(INCLUDE_ANCHOR, INCLUDE_ANCHOR + "#include <unordered_map>\n")
    if FORWARD_DECL not in text:
        need_once(text, PLACE_DEF, "placeSettlements")
        text = text.replace(PLACE_DEF, FORWARD_DECL + PLACE_DEF)
    if OLD_FIND in text:
        text = text.replace(OLD_FIND, NEW_FIND)

    need_once(text, ANCHOR_FUNCTION, "function")
    if VALLEY_MARK in text:
        need_once(text, VALLEY_MARK, "old valley block")
        begin = text.index(VALLEY_MARK)
        end = text.index(ANCHOR_FUNCTION)
        text = text[:begin] + VALLEY_CODE + text[end:]
        print("Replaced the earlier valley code.")
    else:
        text = text.replace(ANCHOR_FUNCTION, VALLEY_CODE + ANCHOR_FUNCTION)
        print("Inserted the valley code.")

    if VALLEY_CALL not in text:
        need_once(text, SETTLE_CALL, "settlement call")
        text = text.replace(SETTLE_CALL, VALLEY_CALL + SETTLE_CALL)
    WORLD.write_text(text, encoding="utf-8")

    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilValleyTests.cpp").write_text(TEST_CPP, encoding="utf-8")
    cmake = CMAKE.read_text(encoding="utf-8")
    if "the_veil_valley_tests" not in cmake:
        backup(CMAKE)
        CMAKE.write_text(cmake.rstrip("\n") + "\n" + CMAKE_APPEND, encoding="utf-8")

    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
