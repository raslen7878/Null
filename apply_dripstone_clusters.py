#!/usr/bin/env python3
"""apply_dripstone_clusters.py - dripstone clusters and small pointed dripstone (generator version 25).

    python3 apply_dripstone_clusters.py --dry-run     (checks every patch, writes nothing)
    python3 apply_dripstone_clusters.py               (patches)
    python3 apply_dripstone_clusters.py --revert

Run after apply_pointed_dripstone_v2.py (it needs the five shapes and pointedDripstoneAt()).

For NEW chunks only (generator version >= 25) this replaces the random 1-5 block spikes of
the dripstone caves with what Minecraft does (written from its idea, not from its code):

  * CLUSTERS: a rectangle 2-8 blocks from its middle inside a dripstone zone. Every column
    of it looks 12 blocks up and down for the ceiling and the floor of the cave; the chance
    to decorate a column is 10% at the edge of the cluster and 100% from 3 blocks inside.
      - wetness: a pool of water may replace the floor block (only when stone all around);
      - a layer of dripstone (2-4 blocks) replaces the rock under the ceiling / over the floor;
      - a stalactite and a stalagmite grow from the layers: taller near the middle, thinner
        outside; where they would cross they meet exactly, and when together they fill the
        whole gap the two tips merge (half of the time);
      - columns are built base / middle / frustum / tip, like Minecraft, and a last pass makes
        every column follow the same shape rule the game uses when you edit it.
  * SMALL POINTED DRIPSTONE: 192-256 spots per chunk, each repeated 1-5 times around itself.
    A spike of 1 (sometimes 2) blocks on a ceiling or a floor, on a plus-shaped patch of
    dripstone that may spread.
  * Dripstone block patches and extra copper of the old dripstone caves stay as they are.

Chunk borders: every chunk builds the part of every cluster that lies inside itself. A
cluster only comes from (seed, source chunk, number); the random numbers of a column are
hashes of its position; a column only looks at its own blocks (a pool treats the columns
outside the chunk as "not stone", so it never touches a chunk border).

Existing worlds (generator version <= 24) are not touched. Create a new world, or delete
worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_dripstone_clusters)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_CLUSTERS"
BACKUP_SUFFIX = ".before_dripstone_clusters"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


NEW_CODE = r'''// ----- dripstone clusters (DRIPSTONE_CLUSTERS) ----------------------------------
//
// Written from what the dripstone features of Minecraft do (the idea, not its code):
//  * a cluster is a rectangle, 2 to 8 blocks from its middle, in a dripstone zone. A column
//    of it is decorated with a chance of 10% at the very edge, 100% from 3 blocks inside.
//    Around the height of the cluster the column is scanned, 12 blocks up and down, for the
//    ceiling and the floor of the cave;
//  * with the wetness of the cluster a pool of water replaces the floor block (when stone
//    surrounds it); a layer of dripstone, 2 to 4 blocks thick, replaces the rock under the
//    ceiling and over the floor; from these layers a stalactite and a stalagmite grow, taller
//    near the middle of the cluster; where they would cross they meet exactly, and when
//    together they fill the whole gap their tips merge (half of the time);
//  * small pointed dripstone: spots scattered in groups; each puts a patch of dripstone (a
//    plus that may spread) on a ceiling or a floor and a spike of 1, sometimes 2 blocks on it.
// Clusters cross chunk borders. A cluster only comes from (seed, source chunk, number), the
// random numbers of a column are hashes of its position, and a column looks only at its own
// blocks, so every chunk builds the part that lies inside itself and the borders match. (The
// one look at a neighbour column, the rim of a pool, treats a column outside the chunk as
// "not stone": a pool never touches a chunk border.)
namespace DripstoneCluster {
constexpr int SourceRadius = 1;            // chunks: a cluster reaches at most 8 blocks, a spot 13
constexpr int BaseAttempts = 48;           // clusters tried per chunk: 48 to 96
constexpr int ExtraAttempts = 48;
constexpr int LowestY = CaveFloor + 2;
constexpr int HighestY = Depth + SeaLevel + 24;
constexpr int SearchRange = 12;            // blocks up and down to the ceiling and the floor
constexpr int MinHeight = 3;
constexpr int MaxHeight = 6;
constexpr int MinRadius = 2;
constexpr int MaxRadius = 8;
constexpr int MaxHeightDiff = 1;           // stalagmite height = stalactite height +- this
constexpr float HeightDeviation = 3.0f;
constexpr int MinLayer = 2;                // thickness of the dripstone layer
constexpr int MaxLayer = 4;
constexpr float MinDensity = 0.3f;         // share of the columns that grow a spike
constexpr float MaxDensity = 0.7f;
constexpr float WetnessMean = 0.1f;        // chance of a pool in a column
constexpr float WetnessDeviation = 0.3f;
constexpr float WetnessMin = 0.1f;
constexpr float WetnessMax = 0.9f;
constexpr float ChanceAtEdge = 0.1f;
constexpr int EdgeDistance = 3;
constexpr int CenterBiasDistance = 8;      // spikes are taller within this distance of the middle
constexpr float MinZone = 0.25f;           // zone strength (0..1) needed at the middle
constexpr int PointedBaseCount = 192;      // spots per chunk: 192 to 256
constexpr int PointedExtraCount = 64;
constexpr int PointedMaxRepeats = 5;       // each spot is used 1 to 5 times around itself
constexpr float PointedSpread = 0.7f;
constexpr float PointedSpread2 = 0.5f;
constexpr float PointedSpread3 = 0.5f;
constexpr float PointedTaller = 0.2f;
}

namespace dripstone_cluster_detail {
// Salts of the random numbers of one column.
enum Salt : int {
    SaltPool = 1, SaltWantStalactite, SaltWantStalagmite, SaltCeilingLayer, SaltFloorLayer,
    SaltStalactiteRoll, SaltStalactiteA, SaltStalactiteB,
    SaltStalagmiteRoll, SaltStalagmiteA, SaltStalagmiteB,
    SaltHeightDiff, SaltOverlap, SaltMerge,
    SaltPointedDirection, SaltTaller, SaltPatch = 20
};

struct DripCluster {
    int centerX;
    int centerZ;
    int y;
    int height;
    int xRadius;
    int zRadius;
    float wetness;
    float density;
    std::uint64_t key;
};

bool emptyOrWater(Block block) { return block == Block::Air || isAnyWater(block); }
bool replaceable(Block block) {
    return block == Block::Stone || block == Block::Deepslate || block == Block::Dirt;
}
bool baseBlock(Block block) { return block == Block::DripstoneBlock || replaceable(block); }
bool baseStone(Block block) { return block == Block::Stone || block == Block::Deepslate; }
bool inColumn(int localX, int localZ) {
    return localX >= 0 && localX < ChunkSize && localZ >= 0 && localZ < ChunkSize;
}
bool inHeight(int y) { return y >= 1 && y < ChunkHeight - 1; }

float unitAt(std::uint64_t key, int x, int salt, int z) {
    return static_cast<float>(seededHash(key, x, salt, z) & 0x00ffffffU) / 16777216.0f;
}

// A normal-distributed number from two uniform numbers in [0, 1), clamped.
float clampedNormal(float u1, float u2, float mean, float deviation, float low, float high) {
    const float radius = std::sqrt(-2.0f * std::log(std::max(u1, 1.0e-6f)));
    const float gauss = radius * std::cos(6.2831853f * u2);
    return std::clamp(mean + deviation * gauss, low, high);
}

float clampedMap(float value, float inLow, float inHigh, float outLow, float outHigh) {
    const float t = std::clamp((value - inLow) / (inHigh - inLow), 0.0f, 1.0f);
    return outLow + (outHigh - outLow) * t;
}

// low..high, both included, from a number in [0, 1).
int betweenInclusive(float unit, int low, int high) {
    if (high <= low) return low;
    return low + std::min(high - low, static_cast<int>(unit * static_cast<float>(high - low + 1)));
}

float zoneAt(std::uint64_t zoneSeed, int worldX, int worldZ) {
    const float zone = perlin2(zoneSeed, static_cast<float>(worldX) / DripstoneCave::ZoneScale,
                               static_cast<float>(worldZ) / DripstoneCave::ZoneScale);
    return std::clamp((zone - DripstoneCave::ZoneThreshold) / DripstoneCave::ZoneRamp, 0.0f, 1.0f);
}

int clusterTop(const ColumnGrid& grid, int localX, int localZ) {
    return std::min(grid.at(localX, localZ).height - DripstoneCave::MinDepth, ChunkHeight - 3);
}

// A pool needs stone all around and below, and no water above.
bool canPlacePool(Chunk& chunk, int localX, int floorY, int localZ) {
    const Block floorBlock = chunk.get(localX, floorY, localZ);
    if (isAnyWater(floorBlock) || floorBlock == Block::DripstoneBlock
        || isPointedDripstone(floorBlock)) {
        return false;
    }
    if (isAnyWater(chunk.get(localX, floorY + 1, localZ))) return false;
    constexpr int steps[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    for (const auto& step : steps) {
        const int x = localX + step[0];
        const int z = localZ + step[1];
        if (!inColumn(x, z)) return false;
        const Block side = chunk.get(x, floorY, z);
        if (!baseStone(side) && !isAnyWater(side)) return false;
    }
    const Block below = chunk.get(localX, floorY - 1, localZ);
    return baseStone(below) || isAnyWater(below);
}

// Turns up to `count` blocks of rock into dripstone, from y in direction `step`.
void replaceWithBase(Chunk& chunk, int localX, int y, int localZ, int count, int step) {
    for (int i = 0; i < count; ++i, y += step) {
        if (!inHeight(y)) return;
        const Block block = chunk.get(localX, y, localZ);
        if (block == Block::DripstoneBlock) continue;   // already dripstone: one layer done
        if (!replaceable(block)) return;
        chunk.set(localX, y, localZ, Block::DripstoneBlock);
    }
}

// A column of pointed dripstone from `startY` (next to its root) in the direction of its
// tip. It only grows from dripstone or from rock it may replace.
void growColumn(Chunk& chunk, int localX, int startY, int localZ, bool up, int height,
                bool merged) {
    if (height <= 0) return;
    const int step = up ? 1 : -1;
    if (!baseBlock(chunk.get(localX, startY - step, localZ))) return;
    int room = 0;
    while (room < height && inHeight(startY + step * room)
           && emptyOrWater(chunk.get(localX, startY + step * room, localZ))) {
        ++room;
    }
    if (room == 0) return;
    const bool mergedTip = merged && room == height;   // a column cut short is not a merged one
    for (int i = 0; i < room; ++i) {
        chunk.set(localX, startY + step * i, localZ, pointedDripstoneAt(up, room, i, mergedTip));
    }
}

// The shape of every cell of pointed dripstone follows its neighbours in the column, the same
// rule as when the cell is edited in the game (BlockInteraction.cpp): a merged tip needs the
// opposite tip in front of it, the cell behind a tip is a frustum, then middles, and a base at
// the root. Overlapping clusters can leave a column that does not follow it (a merged tip with
// no partner); this puts such a column right. It only looks at the column itself.
void settlePointedColumn(Chunk& chunk, int localX, int localZ) {
    for (int pass = 0; pass < 16; ++pass) {
        bool changed = false;
        for (int y = CaveFloor; y < ChunkHeight - 1; ++y) {
            const Block block = chunk.get(localX, y, localZ);
            if (!isPointedDripstone(block)) continue;
            const bool up = isStalagmiteBlock(block);
            const int tipStep = up ? 1 : -1;
            const Block inFront = chunk.get(localX, y + tipStep, localZ);
            const Block behind = chunk.get(localX, y - tipStep, localZ);
            const bool frontIsPointed = isPointedDripstone(inFront);
            PointedThickness shape = PointedThickness::Tip;
            if (frontIsPointed && isStalagmiteBlock(inFront) != up) {
                shape = (pointedThickness(block) == PointedThickness::TipMerge
                         || pointedThickness(inFront) == PointedThickness::TipMerge)
                    ? PointedThickness::TipMerge : PointedThickness::Tip;
            } else if (frontIsPointed) {
                const PointedThickness frontShape = pointedThickness(inFront);
                if (frontShape == PointedThickness::Tip || frontShape == PointedThickness::TipMerge) {
                    shape = PointedThickness::Frustum;
                } else {
                    const bool behindIsSame = isPointedDripstone(behind)
                        && isStalagmiteBlock(behind) == up;
                    shape = behindIsSame ? PointedThickness::Middle : PointedThickness::Base;
                }
            }
            const Block wanted = makePointedDripstone(up, shape);
            if (wanted != block) {
                chunk.set(localX, y, localZ, wanted);
                changed = true;
            }
        }
        if (!changed) return;
    }
}

// How tall a spike of the cluster is in this column: none with the chance 1 - density,
// else a normal number around half of `maxHeight` in the middle of the cluster and around 0
// from 8 blocks away.
int speleothemHeight(const DripCluster& cluster, int dx, int dz, int maxHeight,
                     float densityRoll, float u1, float u2) {
    if (maxHeight <= 0 || densityRoll > cluster.density) return 0;
    const int distance = std::abs(dx) + std::abs(dz);
    const float mean = clampedMap(static_cast<float>(distance), 0.0f,
                                  static_cast<float>(DripstoneCluster::CenterBiasDistance),
                                  static_cast<float>(maxHeight) / 2.0f, 0.0f);
    return static_cast<int>(clampedNormal(u1, u2, mean, DripstoneCluster::HeightDeviation,
                                          0.0f, static_cast<float>(maxHeight)));
}

void placeClusterColumn(Chunk& chunk, const DripCluster& cluster, int localX, int localZ,
                        int dx, int dz, int top) {
    using namespace DripstoneCluster;
    const int worldX = chunk.x * ChunkSize + localX;
    const int worldZ = chunk.z * ChunkSize + localZ;
    const auto draw = [&](int salt) { return unitAt(cluster.key, worldX, salt, worldZ); };

    // The cluster only works where its height is inside the cave.
    const int y0 = cluster.y;
    if (y0 < CaveFloor + 1 || y0 > top || !emptyOrWater(chunk.get(localX, y0, localZ))) return;

    int ceilingY = -1;
    for (int y = y0 + 1; y <= y0 + SearchRange && y <= top; ++y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            ceilingY = y;
            break;
        }
    }
    int floorY = -1;
    for (int y = y0 - 1; y >= y0 - SearchRange && y >= CaveFloor; --y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            floorY = y;
            break;
        }
    }
    if (ceilingY < 0 && floorY < 0) return;
    const bool hasCeiling = ceilingY >= 0;
    const bool hasFloor = floorY >= 0;

    const int fromEdge = std::min(cluster.xRadius - std::abs(dx), cluster.zRadius - std::abs(dz));
    const float chance = clampedMap(static_cast<float>(fromEdge), 0.0f,
                                    static_cast<float>(EdgeDistance), ChanceAtEdge, 1.0f);

    // A pool: the floor block becomes water and the floor moves one block down.
    if (hasFloor && draw(SaltPool) < cluster.wetness
        && canPlacePool(chunk, localX, floorY, localZ)) {
        chunk.set(localX, floorY, localZ, Block::Water);
        --floorY;
    }

    const auto layer = [&](float unit) { return betweenInclusive(unit, MinLayer, MaxLayer); };
    int stalactiteHeight = 0;
    if (hasCeiling && draw(SaltWantStalactite) < chance) {
        replaceWithBase(chunk, localX, ceilingY, localZ, layer(draw(SaltCeilingLayer)), 1);
        const int maxHeight = hasFloor ? std::min(cluster.height, ceilingY - floorY)
                                       : cluster.height;
        stalactiteHeight = speleothemHeight(cluster, dx, dz, maxHeight, draw(SaltStalactiteRoll),
                                            draw(SaltStalactiteA), draw(SaltStalactiteB));
    }
    int stalagmiteHeight = 0;
    if (hasFloor && draw(SaltWantStalagmite) < chance) {
        replaceWithBase(chunk, localX, floorY, localZ, layer(draw(SaltFloorLayer)), -1);
        stalagmiteHeight = hasCeiling
            ? std::max(0, stalactiteHeight
                              + betweenInclusive(draw(SaltHeightDiff), -MaxHeightDiff, MaxHeightDiff))
            : speleothemHeight(cluster, dx, dz, cluster.height, draw(SaltStalagmiteRoll),
                               draw(SaltStalagmiteA), draw(SaltStalagmiteB));
    }

    // Where the two would cross, they meet exactly.
    int actualStalactite = stalactiteHeight;
    int actualStalagmite = stalagmiteHeight;
    if (hasCeiling && hasFloor && ceilingY - stalactiteHeight <= floorY + stalagmiteHeight) {
        const int lowestBottom = std::max(ceilingY - stalactiteHeight, floorY + 1);
        const int highestTop = std::min(floorY + stalagmiteHeight, ceilingY - 1);
        const int bottom = betweenInclusive(draw(SaltOverlap), lowestBottom, highestTop + 1);
        actualStalactite = ceilingY - bottom;
        actualStalagmite = bottom - 1 - floorY;
    }
    const bool merged = draw(SaltMerge) < 0.5f && hasCeiling && hasFloor
        && actualStalactite > 0 && actualStalagmite > 0
        && actualStalactite + actualStalagmite == ceilingY - floorY - 1;

    if (hasCeiling) growColumn(chunk, localX, ceilingY - 1, localZ, false, actualStalactite, merged);
    if (hasFloor) growColumn(chunk, localX, floorY + 1, localZ, true, actualStalagmite, merged);
}

// One spot of small pointed dripstone: looks (up or down, 12 blocks) for rock, puts a patch of
// dripstone on it and a spike of 1, sometimes 2 blocks.
void placeSmallPointed(Chunk& chunk, int localX, int y, int localZ, int top, bool scanDown,
                       std::uint64_t key) {
    using namespace DripstoneCluster;
    if (y < CaveFloor + 1 || y > top || !emptyOrWater(chunk.get(localX, y, localZ))) return;
    const int worldX = chunk.x * ChunkSize + localX;
    const int worldZ = chunk.z * ChunkSize + localZ;
    const auto draw = [&](int salt) { return unitAt(key, worldX, salt, worldZ); };

    const int scanStep = scanDown ? -1 : 1;
    int solidY = -1;
    int scanY = y;
    for (int i = 0; i < SearchRange; ++i, scanY += scanStep) {
        if (scanY < CaveFloor || scanY > top) break;
        if (!emptyOrWater(chunk.get(localX, scanY, localZ))) {
            solidY = scanY;
            break;
        }
    }
    if (solidY < 0) return;
    const int cellY = solidY - scanStep;   // the free cell next to the rock

    const bool above = baseBlock(chunk.get(localX, cellY + 1, localZ));
    const bool below = baseBlock(chunk.get(localX, cellY - 1, localZ));
    bool up = false;
    if (above && below) {
        up = draw(SaltPointedDirection) >= 0.5f;
    } else if (below) {
        up = true;
    } else if (!above) {
        return;
    }
    const int tipStep = up ? 1 : -1;
    const int rootY = cellY - tipStep;

    const auto putBase = [&](int x, int py, int z) {
        if (!inColumn(x, z) || !inHeight(py)) return;
        if (replaceable(chunk.get(x, py, z))) chunk.set(x, py, z, Block::DripstoneBlock);
    };
    constexpr int dirs4[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    constexpr int dirs6[6][3] = {{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}};
    putBase(localX, rootY, localZ);
    for (int d = 0; d < 4; ++d) {
        const int salt = SaltPatch + d * 5;
        if (draw(salt) > PointedSpread) continue;
        const int x1 = localX + dirs4[d][0];
        const int z1 = localZ + dirs4[d][1];
        putBase(x1, rootY, z1);
        if (draw(salt + 1) > PointedSpread2) continue;
        const int* dir2 = dirs6[std::min(5, static_cast<int>(draw(salt + 2) * 6.0f))];
        const int x2 = x1 + dir2[0];
        const int y2 = rootY + dir2[1];
        const int z2 = z1 + dir2[2];
        putBase(x2, y2, z2);
        if (draw(salt + 3) > PointedSpread3) continue;
        const int* dir3 = dirs6[std::min(5, static_cast<int>(draw(salt + 4) * 6.0f))];
        putBase(x2 + dir3[0], y2 + dir3[1], z2 + dir3[2]);
    }

    const bool taller = draw(SaltTaller) < PointedTaller
        && emptyOrWater(chunk.get(localX, cellY + tipStep, localZ));
    growColumn(chunk, localX, cellY, localZ, up, taller ? 2 : 1, false);
}
}  // namespace dripstone_cluster_detail

void carveDripstoneClusters(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    using namespace DripstoneCluster;
    using namespace dripstone_cluster_detail;
    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const auto sourceKey = [](std::uint64_t base, int sourceX, int sourceZ, int a, int b) {
        return base + static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceX)) * 0x9E3779B97F4A7C15ULL
                    + static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceZ)) * 0xC2B2AE3D27D4EB4FULL
                    + static_cast<std::uint64_t>(a) * 0x165667B19E3779F9ULL
                    + static_cast<std::uint64_t>(b) * 0x27D4EB2F165667C5ULL;
    };

    // 1. Clusters.
    for (int sourceZ = chunk.z - SourceRadius; sourceZ <= chunk.z + SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - SourceRadius; sourceX <= chunk.x + SourceRadius; ++sourceX) {
            CaveRandom random(fieldSeed(seed, 196), sourceX, sourceZ);
            const int attempts = BaseAttempts + random.below(ExtraAttempts + 1);
            for (int attempt = 0; attempt < attempts; ++attempt) {
                // The same numbers in the same order for every chunk, whatever happens next.
                DripCluster cluster{};
                cluster.centerX = sourceX * ChunkSize + random.below(ChunkSize);
                cluster.centerZ = sourceZ * ChunkSize + random.below(ChunkSize);
                cluster.y = LowestY + random.below(HighestY - LowestY + 1);
                cluster.height = MinHeight + random.below(MaxHeight - MinHeight + 1);
                cluster.xRadius = MinRadius + random.below(MaxRadius - MinRadius + 1);
                cluster.zRadius = MinRadius + random.below(MaxRadius - MinRadius + 1);
                const float wetA = random.unit();
                const float wetB = random.unit();
                cluster.wetness = clampedNormal(wetA, wetB, WetnessMean, WetnessDeviation,
                                                WetnessMin, WetnessMax);
                cluster.density = MinDensity + (MaxDensity - MinDensity) * random.unit();

                if (cluster.centerX + cluster.xRadius < minX
                    || cluster.centerX - cluster.xRadius >= minX + ChunkSize
                    || cluster.centerZ + cluster.zRadius < minZ
                    || cluster.centerZ - cluster.zRadius >= minZ + ChunkSize) {
                    continue;
                }
                if (zoneAt(zoneSeed, cluster.centerX, cluster.centerZ) < MinZone) continue;
                cluster.key = sourceKey(fieldSeed(seed, 197), sourceX, sourceZ, attempt, 0);

                const int fromDx = std::max(-cluster.xRadius, minX - cluster.centerX);
                const int toDx = std::min(cluster.xRadius, minX + ChunkSize - 1 - cluster.centerX);
                const int fromDz = std::max(-cluster.zRadius, minZ - cluster.centerZ);
                const int toDz = std::min(cluster.zRadius, minZ + ChunkSize - 1 - cluster.centerZ);
                for (int dz = fromDz; dz <= toDz; ++dz) {
                    for (int dx = fromDx; dx <= toDx; ++dx) {
                        const int localX = cluster.centerX + dx - minX;
                        const int localZ = cluster.centerZ + dz - minZ;
                        placeClusterColumn(chunk, cluster, localX, localZ, dx, dz,
                                           clusterTop(grid, localX, localZ));
                    }
                }
            }
        }
    }

    // 2. Small pointed dripstone: spots in groups.
    for (int sourceZ = chunk.z - SourceRadius; sourceZ <= chunk.z + SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - SourceRadius; sourceX <= chunk.x + SourceRadius; ++sourceX) {
            CaveRandom random(fieldSeed(seed, 198), sourceX, sourceZ);
            const int spots = PointedBaseCount + random.below(PointedExtraCount + 1);
            for (int spot = 0; spot < spots; ++spot) {
                const int baseX = sourceX * ChunkSize + random.below(ChunkSize);
                const int baseZ = sourceZ * ChunkSize + random.below(ChunkSize);
                const int baseY = LowestY + random.below(HighestY - LowestY + 1);
                const int repeats = 1 + random.below(PointedMaxRepeats);
                int zoneKnown = 0;   // 0 = not looked at yet, 1 = in a zone, -1 = outside
                for (int repeat = 0; repeat < repeats; ++repeat) {
                    float u[7];
                    for (float& value : u) value = random.unit();
                    const int x = baseX + static_cast<int>(std::lround(
                        clampedNormal(u[0], u[1], 0.0f, 3.0f, -10.0f, 10.0f)));
                    const int z = baseZ + static_cast<int>(std::lround(
                        clampedNormal(u[2], u[3], 0.0f, 3.0f, -10.0f, 10.0f)));
                    const int y = baseY + static_cast<int>(std::lround(
                        clampedNormal(u[4], u[5], 0.0f, 0.6f, -2.0f, 2.0f)));
                    const int localX = x - minX;
                    const int localZ = z - minZ;
                    if (!inColumn(localX, localZ)) continue;
                    if (zoneKnown == 0) {
                        zoneKnown = zoneAt(zoneSeed, baseX, baseZ) >= MinZone ? 1 : -1;
                    }
                    if (zoneKnown < 0) continue;
                    placeSmallPointed(chunk, localX, y, localZ, clusterTop(grid, localX, localZ),
                                      u[6] < 0.5f,
                                      sourceKey(fieldSeed(seed, 199), sourceX, sourceZ, spot, repeat));
                }
            }
        }
    }

    // 3. Every column follows the shape rule (overlapping clusters can leave a loose end).
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) settlePointedColumn(chunk, localX, localZ);
    }
}

'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError("%s: anchor '%s' found %d times (expected exactly 1)"
                             % (self.path.name, label, count))
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    world_path, hpp_path, cpp_path = find("World.cpp"), find("WorldSave.hpp"), find("WorldSave.cpp")
    chunk_path = find("Chunk.hpp")
    for label, path in (("World.cpp", world_path), ("WorldSave.hpp", hpp_path),
                        ("WorldSave.cpp", cpp_path), ("Chunk.hpp", chunk_path)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1
    targets = [world_path, hpp_path, cpp_path]

    if args.revert:
        count = 0
        for path in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path)
                count += 1
        print("%d file(s) restored." % count)
        return 0

    world = Patch(world_path)
    hpp = Patch(hpp_path)
    cpp = Patch(cpp_path)
    if MARK in world.text and "DripstoneClusterGeneratorVersion" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "carveLargeDripstone" not in world.text or "LargeDripstoneGeneratorVersion" not in hpp.text:
        print("ERROR: the large dripstone (LARGE_DRIPSTONE) is missing - run the earlier scripts first.")
        return 1
    if "pointedDripstoneAt" not in chunk_path.read_text(encoding="utf-8"):
        print("ERROR: run apply_pointed_dripstone_v2.py first (the five shapes do not exist yet).")
        return 1
    for name in ("namespace DripstoneCluster", "carveDripstoneClusters", "dripstone_cluster_detail"):
        if name in world.text:
            print("ERROR: '%s' already exists in World.cpp" % name)
            return 1

    try:
        world.replace(
            "void carveDripstoneCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {",
            "void carveDripstoneCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
            "                         std::uint32_t generatorVersion) {",
            "carveDripstoneCaves signature")
        world.replace(
            "            // 2. Stalagmites on dripstone floors and stalactites under dripstone ceilings.\n"
            "            for (int y = CaveFloor + 2; y <= top; ++y) {\n"
            "                if (chunk.get(localX, y, localZ) != Block::DripstoneBlock) continue;",
            "            // 2. Stalagmites on dripstone floors and stalactites under dripstone ceilings.\n"
            "            //    DRIPSTONE_CLUSTERS: new worlds get clusters and small pointed dripstone\n"
            "            //    instead (carveDripstoneClusters), so this loop does not run for them.\n"
            "            const int spikeTop = generatorVersion >= WorldSave::DripstoneClusterGeneratorVersion\n"
            "                ? CaveFloor + 1 : top;\n"
            "            for (int y = CaveFloor + 2; y <= spikeTop; ++y) {\n"
            "                if (chunk.get(localX, y, localZ) != Block::DripstoneBlock) continue;",
            "old spikes loop")
        world.replace("        carveDripstoneCaves(chunk, seed, grid);\n",
                      "        carveDripstoneCaves(chunk, seed, grid, generatorVersion);\n",
                      "carveDripstoneCaves call")
        world.replace(
            "// ----- geodes (GEODES) ----------------------------------------------------------\n",
            NEW_CODE + "// ----- geodes (GEODES) ----------------------------------------------------------\n",
            "geodes comment")
        large_call = ("    if (generatorVersion >= WorldSave::LargeDripstoneGeneratorVersion) {   // LARGE_DRIPSTONE\n"
                      "        carveLargeDripstone(chunk, seed, grid);\n    }")
        world.replace(large_call,
                      large_call + "\n"
                      "    if (generatorVersion >= WorldSave::DripstoneClusterGeneratorVersion) {   // DRIPSTONE_CLUSTERS\n"
                      "        carveDripstoneClusters(chunk, seed, grid);\n    }",
                      "large dripstone call")
        hpp.replace("    static constexpr std::uint32_t GeneratorVersion = SeaFloorGeneratorVersion;",
                    "    static constexpr std::uint32_t DripstoneClusterGeneratorVersion = 25;   // DRIPSTONE_CLUSTERS\n"
                    "    static constexpr std::uint32_t GeneratorVersion = DripstoneClusterGeneratorVersion;",
                    "GeneratorVersion constant")
        cpp.replace("                && generator != WorldSave::GeodeGeneratorVersion   // SEA_FLOOR\n",
                    "                && generator != WorldSave::GeodeGeneratorVersion   // SEA_FLOOR\n"
                    "                && generator != WorldSave::SeaFloorGeneratorVersion   // DRIPSTONE_CLUSTERS\n",
                    "accepted generator versions")
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (world, hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in world_path.read_text(encoding="utf-8")
          and "DripstoneClusterGeneratorVersion = 25" in hpp_path.read_text(encoding="utf-8")
          and "SeaFloorGeneratorVersion   // DRIPSTONE_CLUSTERS" in cpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Dripstone clusters applied (generator version 25).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
