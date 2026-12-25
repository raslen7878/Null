#!/usr/bin/env python3
"""PEAKS_V2: Frozen Peaks and Jagged Peaks closer to Minecraft (src/World.cpp).

Three problems found in the code:
  1. Flat-topped peaks. The terrain is capped at 62 blocks above the base (TerrainTop - 2),
     and the Jagged Peaks formula reaches ~80 (Frozen Peaks ~66), so every high ridge was cut
     flat at 62. A soft cap now bends the height smoothly towards 62 (a knee from 50), so the
     summits keep their shape and stay pointed instead of becoming plateaus.
  2. Jagged Peaks had the colours upside down: stone on almost everything above 39 and snow
     in the low parts. Vanilla: snow on the summits, bare rock on the steep faces below.
     Now: snow below 38 (the foot), stone between, snow above a snow line of ~52 (+-4 noise).
  3. Snow on the peaks lay on a layer of DIRT, so the cliffs showed brown streaks. On Frozen
     and Jagged Peaks the layers under the snow are now stone.

New chunks only (use a new world). Idempotent. Backup: src/World.cpp.before_peaks_v2.
Knobs: knee/limit in peakSoftCap, snowLine (52 / 4) in the Jagged surface.
"""
import sys
from pathlib import Path

MARK = "PEAKS_V2"

FUNC_ANCHOR = ("// Height, biome and surface block of one column. Biomes are blended through\n"
               "// smooth weights, so the height never jumps at a biome border.\n"
               "Column sampleColumn(std::uint64_t seed, int worldX, int worldZ,")
FUNC_NEW = """// PEAKS_V2: the terrain is cut at 62 blocks (TerrainTop - 2). Instead of a hard cut that makes
// flat tops, bend the height smoothly towards that limit above a knee at 50.
float peakSoftCap(float height) {
    constexpr float Knee = 50.0f;
    constexpr float Limit = 61.5f;
    if (height <= Knee) return height;
    return Knee + (Limit - Knee) * std::tanh((height - Knee) / (Limit - Knee));
}

"""

FROZEN_OLD = """            height = std::max(height, 35.0f + continental * 5.0f
                + ridge * 22.0f + hills * 4.0f + detail * 1.5f);
"""
FROZEN_NEW = """            height = peakSoftCap(std::max(height, 35.0f + continental * 5.0f
                + ridge * 22.0f + hills * 4.0f + detail * 1.5f));   // PEAKS_V2
"""
JAGGED_OLD = """            height = std::max(height, 39.0f + continental * 5.0f
                + ridge * 25.0f + sharpRidge * 11.0f + hills * 5.0f);
"""
JAGGED_NEW = """            height = peakSoftCap(std::max(height, 39.0f + continental * 5.0f
                + ridge * 25.0f + sharpRidge * 11.0f + hills * 5.0f));   // PEAKS_V2
"""

SURFACE_OLD = """        column.top = surfaceHeight > 39.0f && exposedRock > -0.20f
            ? Block::Stone : Block::Snow;
"""
SURFACE_NEW = """        // PEAKS_V2: snow at the foot, bare rock on the faces, snow on the summits
        const float snowLine = 52.0f + exposedRock * 4.0f;
        column.top = (surfaceHeight < 38.0f || surfaceHeight > snowLine)
            ? Block::Snow : Block::Stone;
"""

DIRT_OLD = "    if (isEarthSurface(column.top) || tundraSnow) {\n"
DIRT_NEW = """    // PEAKS_V2: on the peaks the snow lies on rock, not on dirt
    if (column.top == Block::Snow
        && (column.biome == BiomeType::FrozenPeaks || column.biome == BiomeType::JaggedPeaks)) {
        if (depth == 0) block = Block::Snow;
        else if (depth <= dirtDepth) block = Block::Stone;
        else return false;
        return true;
    }
""" + DIRT_OLD


def find():
    here = Path(__file__).resolve().parent
    for c in (here, here.parent, Path.cwd()):
        if (c / "src" / "World.cpp").exists():
            return c / "src" / "World.cpp"
    sys.exit("src/World.cpp not found - run from the project root.")


def sub(t, old, new, what):
    if t.count(old) != 1:
        sys.exit(f"{MARK}: nothing changed. {what}: expected 1 match, found {t.count(old)}")
    return t.replace(old, new)


def main():
    p = find()
    t = p.read_text(encoding="utf-8")
    if MARK in t:
        print(f"{MARK}: already applied.")
        return
    n = sub(t, FUNC_ANCHOR, FUNC_NEW + FUNC_ANCHOR, "sampleColumn")
    n = sub(n, FROZEN_OLD, FROZEN_NEW, "Frozen Peaks height")
    n = sub(n, JAGGED_OLD, JAGGED_NEW, "Jagged Peaks height")
    n = sub(n, SURFACE_OLD, SURFACE_NEW, "Jagged Peaks surface")
    n = sub(n, DIRT_OLD, DIRT_NEW, "dirt under snow")
    b = p.with_name("World.cpp.before_peaks_v2")
    if not b.exists():
        b.write_text(t, encoding="utf-8")
    p.write_text(n, encoding="utf-8")
    print(f"{MARK}: patched src/World.cpp. Now: cmake --build build, then a NEW world.")


main()
