#!/usr/bin/env python3
"""RIVER_SHAPE: random river width and depth (replaces the RIVERS carving block).

The width and depth wander along each river between limits you set in blocks, the bed
is rounded (deepest in the middle), banks are ragged and the course has small kinks.

Usage: python3 tools/apply_river_shape.py   (project root; after apply_rivers.py)
Idempotent; makes src/World.cpp.before_river_shape first.
NOTE: this changes the generation of generator-10 worlds; make a NEW world to see it.
"""
import shutil
import sys
from pathlib import Path

CPP = Path("src/World.cpp")
BACKUP = Path("src/World.cpp.before_river_shape")
MARK = "RIVER_SHAPE"

START = "    // RIVERS (generator version 10): rivers run along"
END = "    Column column{};\n    column.height = std::clamp("

NEW_BLOCK = """    // RIVER_SHAPE (generator version 10): rivers run along the zero line of a bent noise
    // field and cut a valley down to the sea level. Width and depth wander along the
    // river between the limits below (all in blocks). They fade out on high ground, in
    // mountains and near the spawn.
    constexpr float RiverMinHalfWidth = 2.0f;    // half of the narrowest river
    constexpr float RiverMaxHalfWidth = 9.0f;    // half of the widest river
    constexpr float RiverMinDepth = 1.0f;        // water depth in the shallows
    constexpr float RiverMaxDepth = 6.0f;        // water depth in the deepest pools
    constexpr float RiverBankRagged = 1.3f;      // random wobble of the banks
    constexpr float RiverMeander = 44.0f;        // how far the course is bent sideways
    float riverChannel = 0.0f;
    if (generatorVersion >= WorldSave::RiverGeneratorVersion) {
        // The river runs where `course` is zero; the noise is bent by two warps.
        const auto course = [&](float px, float pz) {
            const float bendX = perlin2(fieldSeed(seed, 82), px / 90.0f, pz / 90.0f)
                    * RiverMeander
                + perlin2(fieldSeed(seed, 87), px / 31.0f, pz / 31.0f) * 7.0f;
            const float bendZ = perlin2(fieldSeed(seed, 83), px / 90.0f, pz / 90.0f)
                    * RiverMeander
                + perlin2(fieldSeed(seed, 88), px / 31.0f, pz / 31.0f) * 7.0f;
            return perlin2(fieldSeed(seed, 84), (px + bendX) / 210.0f, (pz + bendZ) / 210.0f);
        };
        const float line = course(x, z);
        // Noise value -> distance to the river in blocks, using the local slope.
        const float slopeX = (course(x + 2.0f, z) - line) * 0.5f;
        const float slopeZ = (course(x, z + 2.0f) - line) * 0.5f;
        const float slope = std::max(std::sqrt(slopeX * slopeX + slopeZ * slopeZ), 0.0015f);
        const float distance = std::max(0.0f, std::abs(line) / slope
            + perlin2(fieldSeed(seed, 89), x / 6.0f, z / 6.0f) * RiverBankRagged);

        // Width and depth change along the river on a long and a short scale.
        const float widthMix = std::clamp(0.5f
            + 0.75f * perlin2(fieldSeed(seed, 85), x / 120.0f, z / 120.0f)
            + 0.45f * perlin2(fieldSeed(seed, 98), x / 38.0f, z / 38.0f), 0.0f, 1.0f);
        const float depthMix = std::clamp(0.5f
            + 0.75f * perlin2(fieldSeed(seed, 99), x / 95.0f, z / 95.0f)
            + 0.45f * perlin2(fieldSeed(seed, 100), x / 29.0f, z / 29.0f), 0.0f, 1.0f);
        const float halfWidth = lerp(RiverMinHalfWidth, RiverMaxHalfWidth, widthMix);
        const float depth = lerp(RiverMinDepth, RiverMaxDepth, depthMix);

        const float spawnDx = x - static_cast<float>(SpawnX);
        const float spawnDz = z - static_cast<float>(SpawnZ);
        const float lowland = 1.0f - smoothStep(SeaLevel + 6.0f, SeaLevel + 16.0f, height);
        const float strength = smoothStep(18.0f, 48.0f,
                                          std::sqrt(spawnDx * spawnDx + spawnDz * spawnDz))
            * (1.0f - 0.85f * mountainWeight) * lowland;
        const float valley = (1.0f - smoothStep(halfWidth, halfWidth * 3.0f, distance))
            * strength;
        riverChannel = (1.0f - smoothStep(halfWidth * 0.9f, halfWidth * 1.15f, distance))
            * strength;
        // Rounded bed: deepest in the middle, reaching the bank (sea level + 1) at the edge.
        const float across = std::min(distance / halfWidth, 1.0f);
        const float bedHeight = (SeaLevel + 1.0f) - (depth + 1.0f) * (1.0f - across * across);
        height = lerp(height, std::min(height, SeaLevel + 1.0f), valley);
        height = lerp(height, std::min(height, bedHeight), riverChannel);
    }

"""


def main():
    if not CPP.exists():
        print("ERROR: run from the project root")
        return 1
    text = CPP.read_text()
    if MARK in text:
        print("Already applied, nothing to do.")
        return 0
    if text.count(START) != 1 or text.count(END) != 1:
        print("ERROR: RIVERS block anchors not found (apply tools/apply_rivers.py first)")
        return 1
    begin, finish = text.index(START), text.index(END)
    if finish <= begin:
        print("ERROR: anchors in the wrong order")
        return 1
    if not BACKUP.exists():
        shutil.copy2(CPP, BACKUP)
        print("Backup:", BACKUP)
    CPP.write_text(text[:begin] + NEW_BLOCK + text[finish:])
    if MARK not in CPP.read_text() or "column.river = riverChannel;" not in CPP.read_text():
        shutil.copy2(BACKUP, CPP)
        print("ERROR: verification failed, backup restored")
        return 1
    print("River shape applied. Use a NEW world to see it.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
