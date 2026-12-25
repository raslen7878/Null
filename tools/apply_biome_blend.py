#!/usr/bin/env python3
"""BIOME_BLEND: softer biome borders in sampleColumn (src/World.cpp).

Usage: python3 tools/apply_biome_blend.py   (project root)
Idempotent; makes src/World.cpp.before_biome_blend first.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_biome_blend")
MARK = "BIOME_BLEND"

JITTER = "    const float jitter = perlin2(fieldSeed(seed, 8), x / 9.0f, z / 9.0f) * 0.035f;\n"
DITHER = """    // BIOME_BLEND: the decision threshold wobbles (patches of 6 and 2 blocks), so a
    // border becomes a ragged mix of both biomes instead of one straight line.
    constexpr float BlendStrength = 0.38f;   // bigger = wider, patchier borders
    const float dither = (perlin2(fieldSeed(seed, 80), x / 6.0f, z / 6.0f) * 0.65f
        + perlin2(fieldSeed(seed, 81), x / 2.2f, z / 2.2f) * 0.35f) * BlendStrength;
    const float cut = 0.5f + dither;
"""

REPLACEMENTS = [
    # wider ramps, same centres
    ("smoothStep(0.02f, 0.14f, temperature + jitter)",
     "smoothStep(-0.04f, 0.20f, temperature + jitter)"),
    ("smoothStep(-0.02f, -0.14f, moisture + jitter)",
     "smoothStep(0.04f, -0.20f, moisture + jitter)"),
    ("smoothStep(0.04f, 0.14f, temperature + jitter)",
     "smoothStep(0.0f, 0.18f, temperature + jitter)"),
    ("smoothStep(0.08f, 0.20f, moisture + jitter)",
     "smoothStep(0.02f, 0.26f, moisture + jitter)"),
    ("smoothStep(0.06f, 0.16f, temperature + jitter)",
     "smoothStep(0.02f, 0.20f, temperature + jitter)"),
    ("smoothStep(0.14f, 0.06f, moisture + jitter)",
     "smoothStep(0.20f, 0.02f, moisture + jitter)"),
    ("smoothStep(-0.04f, -0.16f, temperature + jitter)",
     "smoothStep(0.02f, -0.22f, temperature + jitter)"),
    # dithered decisions
    ("} else if (desertWeight > 0.5f) {", "} else if (desertWeight > cut) {"),
    ("badlandsWeight > 0.5f ? BiomeType::Badlands",
     "badlandsWeight > cut ? BiomeType::Badlands"),
    ("} else if (jungleWeight > 0.5f) {", "} else if (jungleWeight > cut) {"),
    ("} else if (savannaWeight > 0.5f) {", "} else if (savannaWeight > cut) {"),
    ("} else if (expanded && coldWeight > 0.5f) {",
     "} else if (expanded && coldWeight > cut) {"),
    ("if (moisture + jitter > 0.02f) {",
     "if (moisture + jitter + dither * 0.25f > 0.02f) {"),
    ("} else if (moisture + jitter > 0.10f) {",
     "} else if (moisture + jitter + dither * 0.25f > 0.10f) {"),
]


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    if text.count(JITTER) != 1:
        print("ERROR: jitter line not found exactly once")
        return 1
    for old, _ in REPLACEMENTS:
        if text.count(old) != 1:
            print("ERROR: anchor not found exactly once:", old)
            return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    text = text.replace(JITTER, JITTER + DITHER, 1)
    for old, new in REPLACEMENTS:
        text = text.replace(old, new, 1)
    CPP.write_text(text)
    check = CPP.read_text()
    if MARK not in check or check.count("> cut") != 5:
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("Biome blending applied to src/World.cpp")
    return 0


if __name__ == "__main__":
    sys.exit(main())
