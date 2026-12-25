#!/usr/bin/env python3
"""ICE_SPIKES_V3: Ice spikes with the real vanilla numbers (src/World.cpp).

Replaces the whole placeIceSpikes function (works on the original code and on top of
apply_ice_spikes_v2.py). Vanilla IceSpikeFeature:
  H = 7 + rand(0..3)                         height 7..10
  R = H/4 + rand(0..1)                       foot radius (1..3)
  rare giant (1/60 in vanilla): H += 10 + rand(0..29), R unchanged
  R_y = (1 - y/H) * R ; a column is ice if (|x|-0.25)^2 + (|z|-0.25)^2 <= R_y^2 (plus the axis)
  rim blocks are kept with 75% probability
Differences from v2: normal spikes are 7..10 (v2 had up to 14), the giant chance is a knob
(GiantChance, default 1/30 so you see some; vanilla = 1/60), the rim keeps 75% (was 70%),
and spikes are much denser: a 10x10 cell with 75% chance (about 2 per chunk, vanilla tries 3
per chunk); the old 24x24 cells gave only ~0.3 per chunk.

New chunks only (use a new world). Idempotent. Backup: src/World.cpp.before_ice_spikes_v3.
"""
import sys
from pathlib import Path

MARK = "ICE_SPIKES_V3"

FUNC_START = "void placeIceSpikes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n"

NEW_FUNC = """void placeIceSpikes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    // ICE_SPIKES_V3: vanilla numbers (see apply_ice_spikes_v3.py)
    constexpr int CellSize = 10;                    // one candidate per 10x10 cells
    constexpr float CellChance = 0.75f;             // ~2 spikes per chunk
    constexpr float GiantChance = 1.0f / 30.0f;     // vanilla: 1/60
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int firstCellX = floorDiv(minX - ColumnGrid::Margin, CellSize);
    const int lastCellX = floorDiv(minX + ChunkSize + ColumnGrid::Margin - 1, CellSize);
    const int firstCellZ = floorDiv(minZ - ColumnGrid::Margin, CellSize);
    const int lastCellZ = floorDiv(minZ + ChunkSize + ColumnGrid::Margin - 1, CellSize);

    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            if (coordinateRandom(seed, cellX, cellZ, IceSpikeCellSalt) >= CellChance) continue;
            const int worldX = cellX * CellSize + static_cast<int>(
                coordinateRandom(seed, cellX, cellZ, IceSpikePositionSalt) * CellSize);
            const int worldZ = cellZ * CellSize + static_cast<int>(
                coordinateRandom(seed, cellX, cellZ, IceSpikePositionSalt + 1) * CellSize);
            const int localCenterX = worldX - minX;
            const int localCenterZ = worldZ - minZ;
            if (localCenterX < -ColumnGrid::Margin
                || localCenterX >= ChunkSize + ColumnGrid::Margin
                || localCenterZ < -ColumnGrid::Margin
                || localCenterZ >= ChunkSize + ColumnGrid::Margin) {
                continue;
            }
            const Column& center = grid.at(localCenterX, localCenterZ);
            if (center.biome != BiomeType::IceSpikes) continue;

            int height = 7 + static_cast<int>(
                coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt) * 4.0f);      // 7..10
            const int radiusBase = height / 4 + static_cast<int>(
                coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 2) * 2.0f);   // 1..3
            if (radiusBase > 1 && coordinateRandom(
                    seed, cellX, cellZ, IceSpikeHeightSalt + 1) < GiantChance) {
                height += 10 + static_cast<int>(
                    coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 3) * 30.0f);
            }
            const float footRadius = static_cast<float>(radiusBase);
            const int baseY = center.height + 1;
            for (int dy = 0; dy < height && baseY + dy < ChunkHeight; ++dy) {
                const float taper = (1.0f - static_cast<float>(dy) / static_cast<float>(height))
                    * footRadius;
                const int radius = static_cast<int>(std::ceil(taper));
                for (int dz = -radius; dz <= radius; ++dz) {
                    for (int dx = -radius; dx <= radius; ++dx) {
                        const bool axis = dx == 0 && dz == 0;
                        const float offsetX = std::abs(static_cast<float>(dx)) - 0.25f;
                        const float offsetZ = std::abs(static_cast<float>(dz)) - 0.25f;
                        if (!axis && offsetX * offsetX + offsetZ * offsetZ > taper * taper) continue;
                        const bool rim = std::abs(dx) == radius || std::abs(dz) == radius;
                        if (!axis && rim && coordinateRandom(
                                seed, worldX + dx, worldZ + dz, IceSpikeShapeSalt + dy) < 0.25f) {
                            continue;   // ragged rim: 75% of the rim blocks are kept
                        }
                        const int localX = localCenterX + dx;
                        const int localZ = localCenterZ + dz;
                        if (localX < 0 || localX >= ChunkSize
                            || localZ < 0 || localZ >= ChunkSize) {
                            continue;
                        }
                        const int groundY = grid.at(localX, localZ).height;
                        // the foot reaches down to the ground (no floating spikes on slopes)
                        const int lowest = dy == 0 ? groundY + 1 : baseY + dy;
                        const int highest = baseY + dy;
                        for (int y = lowest; y <= highest; ++y) {
                            if (y >= ChunkHeight || y <= groundY) continue;
                            const Block current = chunk.get(localX, y, localZ);
                            if (current != Block::Air && current != Block::SnowLayer) continue;
                            chunk.set(localX, y, localZ, Block::Ice);
                        }
                    }
                }
            }
        }
    }
}
"""

SALT_HEIGHT = "constexpr std::uint64_t IceSpikeHeightSalt = 114;\n"
SALT_SHAPE = "constexpr std::uint64_t IceSpikeShapeSalt = 200;"


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "World.cpp").exists():
            return c / "src" / "World.cpp"
    sys.exit("src/World.cpp not found - run from the project root.")


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    if t.count(FUNC_START) != 1 or t.count(SALT_HEIGHT) != 1:
        sys.exit(f"{MARK}: nothing changed. placeIceSpikes / salt anchors not found.")
    s = t.index(FUNC_START)
    e = t.find("\n}\n", s)
    if e < 0:
        sys.exit(f"{MARK}: nothing changed. end of placeIceSpikes not found.")
    e += 3
    n = t[:s] + NEW_FUNC + t[e:]
    if SALT_SHAPE not in n:
        n = n.replace(SALT_HEIGHT, SALT_HEIGHT
                      + "constexpr std::uint64_t IceSpikeShapeSalt = 200;   // + layer (200..250)\n", 1)
    b = p.with_name("World.cpp.before_ice_spikes_v3")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/World.cpp. Now: cmake --build build, then a NEW world.")


main()
