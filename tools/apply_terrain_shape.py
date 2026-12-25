#!/usr/bin/env python3
"""TERRAIN_SHAPE: warped, more varied and smoother terrain in sampleColumn.

Usage: python3 tools/apply_terrain_shape.py   (project root)
Idempotent; makes src/World.cpp.before_terrain_shape first.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_terrain_shape")
MARK = "TERRAIN_SHAPE"

REPLACEMENTS = [
    ("    const float continental = fbm2(fieldSeed(seed, 1), x / 260.0f, z / 260.0f, 3);\n",
     """    // TERRAIN_SHAPE: terrain fields are sampled at warped coordinates (organic
    // shapes); biome fields below keep the plain ones so biome centres stay put.
    constexpr float WarpStrength = 22.0f;     // blocks; 0 turns the warp off
    const float tx = x + perlin2(fieldSeed(seed, 95), x / 120.0f, z / 120.0f) * WarpStrength;
    const float tz = z + perlin2(fieldSeed(seed, 96), x / 120.0f, z / 120.0f) * WarpStrength;
    // 0.45 = calm flat land, 1.4 = clearly hilly land, changing over ~200 blocks.
    const float rough = 0.45f + 0.95f * smoothStep(-0.35f, 0.45f,
        fbm2(fieldSeed(seed, 97), x / 210.0f, z / 210.0f, 2));
    const float continental = fbm2(fieldSeed(seed, 1), tx / 260.0f, tz / 260.0f, 3);
"""),
    ("    const float hills = fbm2(fieldSeed(seed, 2), x / 64.0f, z / 64.0f, 4);\n",
     "    const float hills = fbm2(fieldSeed(seed, 2), tx / 64.0f, tz / 64.0f, 3);\n"),
    ("    const float detail = perlin2(fieldSeed(seed, 3), x / 14.0f, z / 14.0f);\n",
     "    const float detail = perlin2(fieldSeed(seed, 3), tx / 14.0f, tz / 14.0f);\n"),
    ("    const float ridge = ridged2(fieldSeed(seed, 5), x / 85.0f, z / 85.0f, 3);\n",
     "    const float ridge = ridged2(fieldSeed(seed, 5), tx / 85.0f, tz / 85.0f, 3);\n"),
    ("    const float plains = 22.0f + continental * 14.0f + hills * 12.0f + detail * 2.0f;\n",
     "    const float plains = 22.0f + continental * 14.0f + hills * 12.0f * rough\n"
     "        + detail * 1.4f * rough;\n"),
]


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    for old, _ in REPLACEMENTS:
        if text.count(old) != 1:
            print("ERROR: anchor not found exactly once:", old.strip())
            return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    for old, new in REPLACEMENTS:
        text = text.replace(old, new, 1)
    CPP.write_text(text)
    check = CPP.read_text()
    if MARK not in check or "hills * 12.0f * rough" not in check:
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Terrain shaping applied to src/World.cpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
