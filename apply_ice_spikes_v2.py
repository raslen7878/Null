#!/usr/bin/env python3
"""ICE_SPIKES_V2: tapering needles like Minecraft's ice spikes (src/World.cpp).

placeIceSpikes drew thick pillars: a 3x3 (5x5 at the foot) cylinder that only narrowed in the
last two blocks, 10..22 tall. Vanilla spikes are needles: wide at the foot and thinning
smoothly to a one-block tip, with an irregular rim, and now and then a giant one.

New shape (same cells / positions / biome check as before):
  * height 7..10 (60% of the spikes 8..14); about 1 in 6 is a giant, 24..48 tall
  * foot radius = height/4 (+1 sometimes), at most 4 (the chunk margin)
  * the radius at every layer is (1 - layer/height) * foot radius, the rim is ragged
  * the foot reaches down to the ground, so spikes on slopes do not float
Everything is derived from world coordinates, so spikes are identical in neighbour chunks.
Existing, already generated chunks keep their old spikes.

Idempotent. Backup: src/World.cpp.before_ice_spikes_v2. Run from the project root; rebuild.
"""
import sys
from pathlib import Path

MARK = "ICE_SPIKES_V2"

START = "            const bool tall = coordinateRandom(\n                seed, cellX, cellZ, IceSpikeHeightSalt) < 0.72f;\n"
END = "                        chunk.set(localX, y, localZ, Block::Ice);\n                    }\n                }\n            }\n"

NEW = """            // ICE_SPIKES_V2: a needle that thins out from the foot to a one-block tip.
            const float sizeRoll = coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt);
            const float extraRoll = coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 1);
            int height = 7 + static_cast<int>(extraRoll * 4.0f);            // 7..10
            if (sizeRoll < 0.60f) height += 1 + static_cast<int>(sizeRoll * 6.0f);   // 8..14
            const float footRoll = coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 2);
            const float footRadius = std::min(
                4.0f, static_cast<float>(height / 4) + (footRoll < 0.5f ? 1.0f : 0.0f));
            if (sizeRoll > 0.84f) {   // a giant spike
                height = 24 + static_cast<int>(extraRoll * 25.0f);          // 24..48
            }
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
                                seed, worldX + dx, worldZ + dz, IceSpikeShapeSalt + dy) < 0.30f) {
                            continue;   // ragged rim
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
"""

SALT_OLD = "constexpr std::uint64_t IceSpikeHeightSalt = 114;\n"
SALT_NEW = SALT_OLD + "constexpr std::uint64_t IceSpikeShapeSalt = 200;   // ICE_SPIKES_V2: + layer (200..250)\n"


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
    if t.count(SALT_OLD) != 1:
        sys.exit(f"{MARK}: nothing changed. salt anchor not found (placeIceSpikes edited?).")
    s = t.find(START)
    if s < 0 or t.count(START) != 1:
        sys.exit(f"{MARK}: nothing changed. start of the spike shape not found.")
    e = t.find(END, s)
    if e < 0:
        sys.exit(f"{MARK}: nothing changed. end of the spike shape not found.")
    e += len(END)
    n = t[:s] + NEW + t[e:]
    n = n.replace(SALT_OLD, SALT_NEW, 1)
    b = p.with_name("World.cpp.before_ice_spikes_v2")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/World.cpp. Now: cmake --build build (explore NEW chunks)")


main()
