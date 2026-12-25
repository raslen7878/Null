#!/usr/bin/env python3
"""SEAGRASS: seagrass and tall seagrass growing on lake, river and sea beds.

- 3 new blocks (ids 76-78) and 3 atlas tiles (first frame of the animated textures);
- generated in meadows on sand/gravel/dirt beds under at least 2 water cells;
- breaking seagrass leaves water behind; swimming and the underwater fog treat a
  seagrass cell as water.

Usage: python3 tools/apply_seagrass.py   (project root; water + rivers scripts first)
Idempotent; makes *.before_seagrass backups first.
Needs assets/textures/plants/{seagrass,tall_seagrass_bottom,tall_seagrass_top}.png
"""
import shutil
import sys
from pathlib import Path

MARK = "SEAGRASS"

PLACE_SEAGRASS = """namespace {

constexpr std::uint64_t SeagrassSalt = 110;
constexpr std::uint64_t SeagrassTallSalt = 111;

// SEAGRASS: meadows on lake, river and sea beds. Short seagrass needs a water cell
// above it and tall seagrass two, so the water surface stays closed.
void placeSeagrass(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int bed = grid.at(localX, localZ).height;
            if (bed + 2 > SeaY) continue;
            const Block ground = chunk.get(localX, bed, localZ);
            if (ground != Block::Sand && ground != Block::Gravel
                && ground != Block::Dirt) {
                continue;
            }
            if (chunk.get(localX, bed + 1, localZ) != Block::Water
                || chunk.get(localX, bed + 2, localZ) != Block::Water) {
                continue;
            }
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const float patch = smoothStep(-0.15f, 0.45f, perlin2(
                fieldSeed(seed, SeagrassSalt), worldX / 12.0f, worldZ / 12.0f));
            // A few single plants everywhere, dense meadows inside the patches.
            if (coordinateRandom(seed, worldX, worldZ, SeagrassSalt)
                >= 0.03f + 0.55f * patch) {
                continue;
            }
            const bool tall = bed + 3 <= SeaY
                && chunk.get(localX, bed + 3, localZ) == Block::Water
                && coordinateRandom(seed, worldX, worldZ, SeagrassTallSalt) < 0.35f;
            if (tall) {
                chunk.set(localX, bed + 1, localZ, Block::TallSeagrass);
                chunk.set(localX, bed + 2, localZ, Block::TallSeagrassTop);
            } else {
                chunk.set(localX, bed + 1, localZ, Block::Seagrass);
            }
        }
    }
}

}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed,
"""

PLANT_CALL_OLD = """    if (generatorVersion >= WorldSave::PlantGeneratorVersion) {
        placePlants(chunk, seed, grid, generatorVersion);
    }
"""
PLANT_CALL_NEW = PLANT_CALL_OLD + """    if (generatorVersion >= WorldSave::RiverGeneratorVersion) {   // SEAGRASS
        placeSeagrass(chunk, seed, grid);
    }
"""

PLANT_FUNCTION_OLD = """inline bool isPlantBlock(Block block) {
    return (block >= Block::ShortGrass && block <= Block::Allium)
        || (block >= Block::LargeFern && block <= Block::SunflowerTop);
}
"""
PLANT_FUNCTION_NEW = """// SEAGRASS: plants that stand in a water cell; the cell still counts as water.
inline bool isSeagrassBlock(Block block) {
    return block >= Block::Seagrass && block <= Block::TallSeagrassTop;
}

inline bool isWaterBlock(Block block) {
    return block == Block::Water || isSeagrassBlock(block);
}

inline bool isPlantBlock(Block block) {
    return (block >= Block::ShortGrass && block <= Block::Allium)
        || (block >= Block::LargeFern && block <= Block::SunflowerTop)
        || isSeagrassBlock(block);
}
"""

WATER_NEIGHBOR_OLD = """                            if (!(neighbor == Block::Air || isPlantBlock(neighbor)
                                  || neighbor == Block::SnowLayer)) continue;
"""
WATER_NEIGHBOR_NEW = """                            if (!(neighbor == Block::Air
                                  || (isPlantBlock(neighbor) && !isSeagrassBlock(neighbor))
                                  || neighbor == Block::SnowLayer)) continue;   // SEAGRASS
"""

EDITS = {
    "src/Chunk.hpp": [
        ("    // WATER_TILE: inert until generation/meshing use it.\n    Water = 75\n};",
         "    // WATER_TILE: inert until generation/meshing use it.\n    Water = 75,\n"
         "    // SEAGRASS: plants in water cells (ids must stay contiguous).\n"
         "    Seagrass = 76,\n    TallSeagrass = 77,       // bottom half\n"
         "    TallSeagrassTop = 78     // top half, always bottom + 1\n};"),
        ("    SunflowerBottom,\n    SunflowerTop,\n    Water\n};",
         "    SunflowerBottom,\n    SunflowerTop,\n    Water,\n"
         "    Seagrass,\n    TallSeagrassBottom,\n    TallSeagrassTop\n};"),
        (PLANT_FUNCTION_OLD, PLANT_FUNCTION_NEW),
        (WATER_NEIGHBOR_OLD, WATER_NEIGHBOR_NEW),
    ],
    "src/Chunk.cpp": [
        ("    if (block == Block::Water) return TextureTile::Water;",
         "    if (block == Block::Seagrass) return TextureTile::Seagrass;   // SEAGRASS\n"
         "    if (block == Block::TallSeagrass) return TextureTile::TallSeagrassBottom;\n"
         "    if (block == Block::TallSeagrassTop) return TextureTile::TallSeagrassTop;\n"
         "    if (block == Block::Water) return TextureTile::Water;"),
    ],
    "src/WorldSave.cpp": [
        ("static_cast<std::uint8_t>(Block::Water);   // WATER_TILE",
         "static_cast<std::uint8_t>(Block::TallSeagrassTop);   // SEAGRASS"),
    ],
    "assets/textures/generate_atlas.py": [
        ('    ("blocks/water_still.png", "Water"),\n)',
         '    ("blocks/water_still.png", "Water"),\n'
         '    ("plants/seagrass.png", "Seagrass"),\n'
         '    ("plants/tall_seagrass_bottom.png", "Tall seagrass bottom"),\n'
         '    ("plants/tall_seagrass_top.png", "Tall seagrass top"),\n)'),
        ('def prepare_tile(relative_path, rows):\n    if not relative_path.endswith("water_still.png"):\n        return rows\n',
         'def prepare_tile(relative_path, rows):\n'
         '    if "seagrass" in relative_path:   # SEAGRASS: animated strip -> first frame\n'
         '        width = len(rows[0]) // 4\n'
         '        if len(rows) > width and len(rows) % width == 0:\n'
         '            rows = rows[:width]\n'
         '        return rows\n'
         '    if not relative_path.endswith("water_still.png"):\n        return rows\n'),
    ],
    "src/World.cpp": [
        ("void World::generateChunkData(Chunk& chunk, std::uint64_t seed,\n", PLACE_SEAGRASS),
        (PLANT_CALL_OLD, PLANT_CALL_NEW),
    ],
    "src/BlockInteraction.cpp": [
        ("        || block == Block::RoseBush || block == Block::Sunflower;\n}",
         "        || block == Block::RoseBush || block == Block::Sunflower\n"
         "        || block == Block::TallSeagrass;   // SEAGRASS\n}"),
        ("        || block == Block::RoseBushTop || block == Block::SunflowerTop;\n}",
         "        || block == Block::RoseBushTop || block == Block::SunflowerTop\n"
         "        || block == Block::TallSeagrassTop;   // SEAGRASS\n}"),
        ("    world.setBlockAtWorld(x, y, z, Block::Air);\n    Block other = Block::Air;\n",
         "    // SEAGRASS: breaking seagrass leaves water behind, not a hole.\n"
         "    world.setBlockAtWorld(x, y, z, isSeagrassBlock(block) ? Block::Water : Block::Air);\n"
         "    Block other = Block::Air;\n"),
    ],
    "src/Player.cpp": [
        ("        && block == Block::Water;\n",
         "        && isWaterBlock(block);   // SEAGRASS\n"),
    ],
    "src/main.cpp": [
        ("                    && eyeBlock == Block::Water) {\n",
         "                    && isWaterBlock(eyeBlock)) {   // SEAGRASS\n"),
        ("                    underwater = aboveEye == Block::Water\n",
         "                    underwater = isWaterBlock(aboveEye)\n"),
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
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return 0
    if "RIVERS" not in texts["src/World.cpp"] or "WATER_TILE" not in texts["src/Chunk.cpp"]:
        print("ERROR: apply the water tile/gen and rivers scripts first")
        return 1
    for name in ("seagrass", "tall_seagrass_bottom", "tall_seagrass_top"):
        if not Path("assets/textures/plants/%s.png" % name).exists():
            print("ERROR: missing assets/textures/plants/%s.png" % name)
            return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:70])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_seagrass")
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
                shutil.copy2(other + ".before_seagrass", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Seagrass applied. Now run: python3 assets/textures/generate_atlas.py")
    return 0


if __name__ == "__main__":
    sys.exit(main())
