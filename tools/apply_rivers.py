#!/usr/bin/env python3
"""RIVERS: meandering rivers (generator version 10).

Rivers follow the zero line of a warped noise field. They cut a valley down to the sea
level in low terrain (they fade out on high ground and in mountains, and stay away
from the spawn), so lakes and sea connect through them. The bed is sand and gravel.
Old worlds (generator version 9 and lower) keep generating without rivers.

Touches src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp.
Usage: python3 tools/apply_rivers.py   (project root; apply_water_gen.py first)
Idempotent; makes *.before_rivers backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "RIVERS"

RIVER_CARVE = """    // RIVERS (generator version 10): rivers run along the zero line of a warped noise
    // field and cut a valley down to the sea level, so lake and sea water connects
    // through them. They fade out on high ground, in mountains and near the spawn.
    float riverChannel = 0.0f;
    if (generatorVersion >= WorldSave::RiverGeneratorVersion) {
        const float warpX = perlin2(fieldSeed(seed, 82), x / 90.0f, z / 90.0f) * 34.0f;
        const float warpZ = perlin2(fieldSeed(seed, 83), x / 90.0f, z / 90.0f) * 34.0f;
        const float line = std::abs(perlin2(fieldSeed(seed, 84),
                                            (x + warpX) / 210.0f, (z + warpZ) / 210.0f));
        // Half-width in noise units: roughly 3 to 6 blocks.
        const float width = 0.020f + 0.022f * (
            perlin2(fieldSeed(seed, 85), x / 140.0f, z / 140.0f) * 0.5f + 0.5f);
        const float spawnDx = x - static_cast<float>(SpawnX);
        const float spawnDz = z - static_cast<float>(SpawnZ);
        const float lowland = 1.0f - smoothStep(SeaLevel + 6.0f, SeaLevel + 16.0f, height);
        const float strength = smoothStep(18.0f, 48.0f,
                                          std::sqrt(spawnDx * spawnDx + spawnDz * spawnDz))
            * (1.0f - 0.85f * mountainWeight) * lowland;
        riverChannel = (1.0f - smoothStep(width * 0.6f, width, line)) * strength;
        const float valley = (1.0f - smoothStep(width, width * 2.8f, line)) * strength;
        height = lerp(height, std::min(height, SeaLevel + 1.0f), valley);
        height = lerp(height, std::min(height, SeaLevel - 3.0f), riverChannel);
    }

    Column column{};
    column.height = std::clamp(static_cast<int>(std::lround(height)), 4, TerrainTop - 2)
        + Depth;
    column.river = riverChannel;
"""

RIVER_BED = """        column.top = Block::Grass;
    }
    // RIVERS: sand and gravel patches on the river bed.
    if (riverChannel > 0.30f && column.height - Depth < SeaLevel) {
        column.top = perlin2(fieldSeed(seed, 86), x / 5.0f, z / 5.0f) > 0.05f
            ? Block::Gravel : Block::Sand;
    }
    return column;
}
"""

EDITS = {
    "src/World.cpp": [
        ("struct Column {\n    int height;\n    BiomeType biome;\n    Block top;\n};\n",
         "struct Column {\n    int height;\n    BiomeType biome;\n    Block top;\n"
         "    float river{0.0f};   // RIVERS: 0 = no river, 1 = middle of the channel\n};\n"),
        ("    Column column{};\n"
         "    column.height = std::clamp(static_cast<int>(std::lround(height)), 4, TerrainTop - 2)\n"
         "        + Depth;\n",
         RIVER_CARVE),
        ("        column.top = Block::Grass;\n    }\n    return column;\n}\n", RIVER_BED),
    ],
    "src/WorldSave.hpp": [
        ("    static constexpr std::uint32_t GeneratorVersion = 9;\n",
         "    static constexpr std::uint32_t RiverGeneratorVersion = 10;   // RIVERS\n"
         "    static constexpr std::uint32_t GeneratorVersion = 10;\n"),
    ],
    "src/WorldSave.cpp": [
        ("                && generator != WorldSave::BiomeExpansionGeneratorVersion\n",
         "                && generator != WorldSave::BiomeExpansionGeneratorVersion\n"
         "                && generator != WorldSave::BiomeExpansion2GeneratorVersion   // RIVERS\n"),
    ],
}


def main():
    texts = {}
    for name in EDITS:
        path = Path(name)
        if not path.exists():
            print("ERROR: missing", name, "(run from the project root)")
            return 1
        texts[name] = path.read_text()
    if MARK in texts["src/World.cpp"]:
        print("Already applied, nothing to do.")
        return 0
    if "WATER_GEN" not in texts["src/World.cpp"]:
        print("ERROR: run tools/apply_water_gen.py first")
        return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:70])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_rivers")
        if not backup.exists():
            shutil.copy2(name, backup)
            print("Backup:", backup)
    for name, edits in EDITS.items():
        text = texts[name]
        for old, new in edits:
            text = text.replace(old, new, 1)
        Path(name).write_text(text)
    for name in EDITS:
        if MARK not in Path(name).read_text():
            for other in EDITS:
                shutil.copy2(other + ".before_rivers", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Rivers applied (generator version 10). Use a NEW world to see them.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
