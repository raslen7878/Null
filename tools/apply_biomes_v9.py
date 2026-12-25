#!/usr/bin/env python3
"""apply_biomes_v9.py - adds 4 biomes and 15 new blocks (generator version 9).

New biomes : SnowyTaiga, FlowerForest, Meadow, OldGrowthTaiga
New blocks : MossyCobblestone + LargeFern, LilyOfTheValley, Pink/Orange/White
             tulips, Lilac, Peony, RoseBush, Sunflower (tall ones have a top half)
New tiles  : 15 more block-atlas tiles (atlas grows from 13 to 16 rows)

Run from the project root (the folder that contains src/, tests/, CMakeLists.txt):

    python3 tools/apply_biomes_v9.py --dry-run     # check every patch, write nothing
    python3 tools/apply_biomes_v9.py               # apply (backups: <file>.before_biomes_v9)
    python3 tools/apply_biomes_v9.py --revert      # restore the backups
    python3 tools/apply_biomes_v9.py --run-atlas   # apply, then rebuild atlas.png

Every patch is all-or-nothing: if any anchor text is not found exactly once,
nothing is written. Worlds saved with generator version 3..8 keep generating
exactly as before; only NEW worlds (version 9) get the new biomes.
"""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

MARKER = "BIOME_EXPANSION_V9"
BACKUP_SUFFIX = ".before_biomes_v9"
NEW_BLOCK_ROWS = 16

# (TextureTile name, path relative to the texture source dir, label)
NEW_TILES = [
    ("MossyCobblestone", "blocks/mossy_cobblestone.png",   "Mossy cobblestone"),
    ("LargeFernBottom",  "plants/large_fern_bottom.png",   "Large fern bottom"),
    ("LargeFernTop",     "plants/large_fern_top.png",      "Large fern top"),
    ("LilyOfTheValley",  "plants/lily_of_the_valley.png",  "Lily of the valley"),
    ("PinkTulip",        "plants/pink_tulip.png",          "Pink tulip"),
    ("OrangeTulip",      "plants/orange_tulip.png",        "Orange tulip"),
    ("WhiteTulip",       "plants/white_tulip.png",         "White tulip"),
    ("LilacBottom",      "plants/lilac_bottom.png",        "Lilac bottom"),
    ("LilacTop",         "plants/lilac_top.png",           "Lilac top"),
    ("PeonyBottom",      "plants/peony_bottom.png",        "Peony bottom"),
    ("PeonyTop",         "plants/peony_top.png",           "Peony top"),
    ("RoseBushBottom",   "plants/rose_bush_bottom.png",    "Rose bush bottom"),
    ("RoseBushTop",      "plants/rose_bush_top.png",       "Rose bush top"),
    ("SunflowerBottom",  "plants/sunflower_bottom.png",    "Sunflower bottom"),
    ("SunflowerTop",     "plants/sunflower_top.png",       "Sunflower top"),
]


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        if not self.path.exists():
            raise PatchError(f"file not found: {self.path}")
        self.original = self.path.read_text(encoding="utf-8")
        self.text = self.original

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError(f"{self.path.name}: anchor '{label}' found {count} "
                             "times (expected exactly 1)")
        self.text = self.text.replace(old, new, 1)

    def changed(self):
        return self.text != self.original

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Chunk.hpp / Chunk.cpp : blocks, tiles, plant range
# ---------------------------------------------------------------------------

def patch_chunk_hpp(s):
    s.replace(
        "    LightGrayTerracotta = 58\n};",
        '''    LightGrayTerracotta = 58,
    // BIOME_EXPANSION_V9: these plants form a second contiguous range (see
    // isPlantBlock). Every tall plant keeps its top half at bottom + 1.
    MossyCobblestone = 59,
    LargeFern = 60, LargeFernTop = 61,
    LilyOfTheValley = 62,
    PinkTulip = 63, OrangeTulip = 64, WhiteTulip = 65,
    Lilac = 66, LilacTop = 67,
    Peony = 68, PeonyTop = 69,
    RoseBush = 70, RoseBushTop = 71,
    Sunflower = 72, SunflowerTop = 73
};''', "Block enum tail")

    tiles = "".join(f",\n    {name}" for name, _p, _l in NEW_TILES)
    s.replace("    RedTulip,\n    Allium\n};",
              "    RedTulip,\n    Allium" + tiles + "\n};", "TextureTile enum tail")

    s.replace(
        "    return block >= Block::ShortGrass && block <= Block::Allium;\n",
        "    return (block >= Block::ShortGrass && block <= Block::Allium)\n"
        "        || (block >= Block::LargeFern && block <= Block::SunflowerTop);\n",
        "isPlantBlock")

    s.replace(
        "            && block != Block::TallGrassTop && block != Block::Fern) return;",
        "            && block != Block::TallGrassTop && block != Block::Fern\n"
        "            && block != Block::LargeFern && block != Block::LargeFernTop) return;",
        "plantTint")


def patch_chunk_cpp(s):
    lines = [
        ("MossyCobblestone", "MossyCobblestone"),
        ("LargeFern", "LargeFernBottom"), ("LargeFernTop", "LargeFernTop"),
        ("LilyOfTheValley", "LilyOfTheValley"),
        ("PinkTulip", "PinkTulip"), ("OrangeTulip", "OrangeTulip"),
        ("WhiteTulip", "WhiteTulip"),
        ("Lilac", "LilacBottom"), ("LilacTop", "LilacTop"),
        ("Peony", "PeonyBottom"), ("PeonyTop", "PeonyTop"),
        ("RoseBush", "RoseBushBottom"), ("RoseBushTop", "RoseBushTop"),
        ("Sunflower", "SunflowerBottom"), ("SunflowerTop", "SunflowerTop"),
    ]
    body = "".join(
        f"    if (block == Block::{b}) return TextureTile::{t};\n" for b, t in lines)
    s.replace(
        "    if (block == Block::LightGrayTerracotta) return TextureTile::LightGrayTerracotta;\n"
        "    return TextureTile::Leaves;\n}",
        "    if (block == Block::LightGrayTerracotta) return TextureTile::LightGrayTerracotta;\n"
        "    // BIOME_EXPANSION_V9\n" + body + "    return TextureTile::Leaves;\n}",
        "textureForBlock tail")


# ---------------------------------------------------------------------------
# Atlas: layout header, generator script, test
# ---------------------------------------------------------------------------

def patch_atlas_layout(s):
    s.replace("constexpr int BlockRows = 13;",
              f"constexpr int BlockRows = {NEW_BLOCK_ROWS};", "BlockRows")


def patch_generate_atlas(s):
    s.replace("BLOCK_ROWS = 13\n", f"BLOCK_ROWS = {NEW_BLOCK_ROWS}\n", "BLOCK_ROWS")
    entries = "".join(f'    ("{path}", "{label}"),\n' for _n, path, label in NEW_TILES)
    s.replace('    ("biomes/plains_flowers/allium.png", "Allium"),\n)\n',
              '    ("biomes/plains_flowers/allium.png", "Allium"),\n' + entries + ")\n",
              "BLOCK_TILES tail")


def patch_atlas_tests(s):
    s.replace("(120, 260)", f"(120, {NEW_BLOCK_ROWS * 20})", "block atlas size")
    paths = ", ".join(f'"{p}"' for _n, p, _l in NEW_TILES)
    s.replace(
        "    def test_nearest_neighbor_resizes_different_source_sizes(self):",
        '''    def test_v9_biome_tiles_are_in_block_atlas(self):
        new_paths = (''' + paths + ''',)
        with tempfile.TemporaryDirectory(prefix="mini_voxel_v9_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")
        cell = ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        paths = [path for path, _label in ATLAS.BLOCK_TILES]
        self.assertLessEqual(len(paths), ATLAS.BLOCK_COLUMNS * ATLAS.BLOCK_ROWS)
        for relative in new_paths:
            with self.subTest(texture=relative):
                tile_index = paths.index(relative)
                source = ATLAS.read_rgba_png(ATLAS.resolve_tile_path(SOURCE_DIR, relative))
                resized = ATLAS._resize_nearest(
                    source, len(source[0]) // 4, len(source), ATLAS.BLOCK_TILE_SIZE)
                tile_x = (tile_index % ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                self.assertEqual(
                    bytes(atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(resized[0][:4]),
                )

    def test_nearest_neighbor_resizes_different_source_sizes(self):''',
        "new atlas test")


# ---------------------------------------------------------------------------
# WorldSave
# ---------------------------------------------------------------------------

def patch_worldsave_hpp(s):
    s.replace(
        "    static constexpr std::uint32_t GeneratorVersion = 8;",
        "    static constexpr std::uint32_t BiomeExpansion2GeneratorVersion = 9;\n"
        "    static constexpr std::uint32_t GeneratorVersion = 9;",
        "GeneratorVersion")


def patch_worldsave_cpp(s):
    s.replace("    static_cast<std::uint8_t>(Block::LightGrayTerracotta);",
              "    static_cast<std::uint8_t>(Block::SunflowerTop);", "MaximumBlockId")
    # GeneratorVersion used to be 8 and so covered version 8 worlds implicitly;
    # it is 9 now, so version 8 has to be listed on its own.
    s.replace(
        "                && generator != WorldSave::PlantGeneratorVersion\n",
        "                && generator != WorldSave::PlantGeneratorVersion\n"
        "                && generator != WorldSave::BiomeExpansionGeneratorVersion\n",
        "accepted generator versions")


# ---------------------------------------------------------------------------
# Biome.hpp / Biome.cpp / BiomeTests.cpp
# ---------------------------------------------------------------------------

def patch_biome_hpp(s):
    s.replace("BirchForest, Badlands, CherryGrove };",
              "BirchForest, Badlands, CherryGrove,\n"
              "                       // BIOME_EXPANSION_V9\n"
              "                       SnowyTaiga, FlowerForest, Meadow, OldGrowthTaiga };",
              "BiomeType enum")
    s.replace("Spruce, Birch, Cherry };", "Spruce, Birch, Cherry, GiantSpruce };",
              "TreeKind enum")


def patch_biome_cpp(s):
    s.replace(
        "            Block::CherryLog, Block::CherryLeaves}\n    };",
        '''            Block::CherryLog, Block::CherryLeaves},
        // SnowyTaiga (v9): dense spruce on snowy ground
        {0.045f, TreeKind::Spruce, 0.0f, TreeKind::None, 1, 1,
            Block::SpruceLog, Block::SpruceLeaves},
        // FlowerForest (v9): sparse oak and birch (birch blocks are swapped in
        // by World.cpp, a profile only holds one log type)
        {0.012f, TreeKind::Oak, 0.028f, TreeKind::Birch, 1, 1,
            Block::Wood, Block::Leaves},
        // Meadow (v9): open flower meadow, no trees
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1,
            Block::Wood, Block::Leaves},
        // OldGrowthTaiga (v9): giant 2x2 spruces among ordinary spruces
        {0.012f, TreeKind::GiantSpruce, 0.060f, TreeKind::Spruce, 3, 1,
            Block::SpruceLog, Block::SpruceLeaves}
    };''', "profile table tail")


def patch_biome_tests(s):
    s.replace(
        "    return passed ? 0 : 1;\n}",
        '''    // BIOME_EXPANSION_V9
    passed &= expect(selectBiomeTree(BiomeType::SnowyTaiga, Block::SnowyGrass, 0.02f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::SnowyTaiga, Block::Snow, 0.02f)
                         == TreeKind::None
                     && biomeProfile(BiomeType::SnowyTaiga).primaryTreeChance
                         > biomeProfile(BiomeType::SnowyTundra).primaryTreeChance,
                     "snowy taiga is a dense spruce forest on snowy grass");
    passed &= expect(selectBiomeTree(BiomeType::FlowerForest, Block::Grass, 0.005f)
                         == TreeKind::Oak
                     && selectBiomeTree(BiomeType::FlowerForest, Block::Grass, 0.02f)
                         == TreeKind::Birch
                     && selectBiomeTree(BiomeType::FlowerForest, Block::Grass, 0.05f)
                         == TreeKind::None,
                     "flower forest mixes oak and birch and stays fairly open");
    passed &= expect(selectBiomeTree(BiomeType::Meadow, Block::Grass, 0.0f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::Meadow, Block::Grass, 0.5f)
                         == TreeKind::None,
                     "meadows have no trees");
    passed &= expect(selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Podzol, 0.005f)
                         == TreeKind::GiantSpruce
                     && selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Podzol, 0.03f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Podzol, 0.08f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::OldGrowthTaiga, Block::Snow, 0.005f)
                         == TreeKind::None
                     && biomeProfile(BiomeType::OldGrowthTaiga).logBlock == Block::SpruceLog,
                     "old growth taiga grows giant and normal spruce on podzol");
    passed &= expect(isPlantBlock(Block::LargeFernTop) && isPlantBlock(Block::SunflowerTop)
                     && isPlantBlock(Block::Allium) && !isPlantBlock(Block::Snow)
                     && !isPlantBlock(Block::MossyCobblestone),
                     "plant ranges cover the new flowers but not mossy cobblestone");
    return passed ? 0 : 1;
}''', "test main tail")


# ---------------------------------------------------------------------------
# World.cpp : selection, terrain, trees, boulders, plants, colours
# ---------------------------------------------------------------------------

GIANT_SPRUCE = r'''            if (kind == TreeKind::GiantSpruce) {
                // BIOME_EXPANSION_V9: 2x2 trunk under a tall tiered cone. The
                // crown reaches -3..+4 blocks around the origin, which stays
                // inside ColumnGrid::Margin so chunk borders never cut it.
                const int trunkHeight = 13 + static_cast<int>(trunkRoll * 6.0f);   // 13..18
                const int topY = surface + trunkHeight;
                if (topY + 3 >= ChunkHeight) continue;
                const int layers = trunkHeight - 1;
                for (int layer = 0; layer < layers; ++layer) {
                    const int y = topY + 2 - layer;
                    const int base = layer == 0 ? 0 : std::min(3, 1 + (layer - 1) / 3);
                    const int radius = (layer % 3 == 2 && base > 1) ? base - 1 : base;
                    for (int dz = -radius; dz <= radius + 1; ++dz) {
                        for (int dx = -radius; dx <= radius + 1; ++dx) {
                            const int reachX = dx < 1 ? -dx : dx - 1;
                            const int reachZ = dz < 1 ? -dz : dz - 1;
                            if (radius >= 2 && reachX == radius && reachZ == radius) {
                                continue;   // cut the corners
                            }
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, y, localZ)
                                && chunk.get(localX, y, localZ) == Block::Air) {
                                chunk.set(localX, y, localZ, leavesBlock);
                            }
                        }
                    }
                }
                // Trunk down to the lowest of its four columns, so it never floats.
                const int gridLimit = ChunkSize + ColumnGrid::Margin - 1;
                int baseY = surface;
                for (int oz = 0; oz <= 1; ++oz) {
                    for (int ox = 0; ox <= 1; ++ox) {
                        baseY = std::min(baseY, grid.at(
                            std::min(worldX - minX + ox, gridLimit),
                            std::min(worldZ - minZ + oz, gridLimit)).height);
                    }
                }
                for (int y = baseY + 1; y <= topY + 1; ++y) {
                    for (int oz = 0; oz <= 1; ++oz) {
                        for (int ox = 0; ox <= 1; ++ox) {
                            const int localX = worldX + ox - minX;
                            const int localZ = worldZ + oz - minZ;
                            if (!inside(localX, y, localZ)) continue;
                            const Block there = chunk.get(localX, y, localZ);
                            if (there == Block::Air || isLeavesBlock(there)) {
                                chunk.set(localX, y, localZ, logBlock);
                            }
                        }
                    }
                }
                continue;
            }

'''

BOULDERS = r'''constexpr std::uint64_t BoulderSalt = 92;

// BIOME_EXPANSION_V9: half-buried mossy cobblestone boulders in old growth
// taiga. A boulder only depends on its own origin column, and it reaches at
// most 2 blocks, so visiting the 4-block margin is enough for chunk borders.
void placeBoulders(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int gridLimit = ChunkSize + ColumnGrid::Margin - 1;
    const auto columnAt = [&](int worldX, int worldZ) -> const Column& {
        return grid.at(std::clamp(worldX - minX, -ColumnGrid::Margin, gridLimit),
                       std::clamp(worldZ - minZ, -ColumnGrid::Margin, gridLimit));
    };
    for (int worldZ = minZ - ColumnGrid::Margin; worldZ < minZ + ChunkSize + ColumnGrid::Margin; ++worldZ) {
        for (int worldX = minX - ColumnGrid::Margin; worldX < minX + ChunkSize + ColumnGrid::Margin; ++worldX) {
            const Column& column = columnAt(worldX, worldZ);
            if (column.biome != BiomeType::OldGrowthTaiga) continue;
            if (column.top != Block::Podzol && column.top != Block::Grass
                && column.top != Block::CoarseDirt) continue;
            if (std::abs(worldX - SpawnX) <= 4 && std::abs(worldZ - SpawnZ) <= 4) continue;
            if (coordinateRandom(seed, worldX, worldZ, BoulderSalt) >= 0.0022f) continue;
            if (nearSinkhole(seed, worldX, worldZ, 3.0f)) continue;

            const int radius = 1 + static_cast<int>(
                seededHash(fieldSeed(seed, BoulderSalt + 1), worldX, 0, worldZ) % 2U);
            const int centerY = column.height;
            for (int dz = -radius; dz <= radius; ++dz) {
                for (int dx = -radius; dx <= radius; ++dx) {
                    const int groundY = columnAt(worldX + dx, worldZ + dz).height;
                    const int localX = worldX + dx - minX;
                    const int localZ = worldZ + dz - minZ;
                    if (localX < 0 || localX >= ChunkSize || localZ < 0 || localZ >= ChunkSize) {
                        continue;
                    }
                    for (int dy = -1; dy <= radius; ++dy) {
                        if (dx * dx + dz * dz + dy * dy > radius * radius + 1) continue;
                        const int y = centerY + dy;
                        if (y < 0 || y >= ChunkHeight) continue;
                        // Above the ground only into empty cells; at or below it the
                        // ground block itself becomes boulder.
                        if (y > groundY && chunk.get(localX, y, localZ) != Block::Air) continue;
                        chunk.set(localX, y, localZ, Block::MossyCobblestone);
                    }
                    // Fill any gap between the boulder and a lower neighbouring column.
                    for (int y = groundY + 1; y < centerY - 1; ++y) {
                        if (chunk.get(localX, y, localZ) == Block::Air) {
                            chunk.set(localX, y, localZ, Block::MossyCobblestone);
                        }
                    }
                }
            }
        }
    }
}

'''


def patch_world_cpp(s):
    # --- 1. climate fields -------------------------------------------------
    s.replace(
        "    float cherryNoise = 0.0f;\n",
        '''    float cherryNoise = 0.0f;
    // BIOME_EXPANSION_V9
    const bool grouped = generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion;
    float oldGrowthNoise = 0.0f;
    float flowerForestNoise = 0.0f;
    float meadowNoise = 0.0f;
''', "v9 declarations")
    s.replace(
        "        cherryNoise = fbm2(fieldSeed(seed, 63), x / 150.0f, z / 150.0f, 2) + jitter;\n    }\n",
        '''        cherryNoise = fbm2(fieldSeed(seed, 63), x / 150.0f, z / 150.0f, 2) + jitter;
    }
    if (grouped) {
        oldGrowthNoise = fbm2(fieldSeed(seed, 70), x / 130.0f, z / 130.0f, 2) + jitter;
        flowerForestNoise = fbm2(fieldSeed(seed, 71), x / 140.0f, z / 140.0f, 2) + jitter;
        meadowNoise = fbm2(fieldSeed(seed, 72), x / 180.0f, z / 180.0f, 2) + jitter;
    }
''', "v9 noise fields")

    # --- 2. which biome a column belongs to -----------------------------------
    s.replace(
        '''    } else if (expanded && coldWeight > 0.5f) {
        column.biome = moisture + jitter > 0.02f ? BiomeType::Taiga
                                                 : BiomeType::SnowyTundra;
    } else if (expanded && cherryNoise > 0.20f && moisture + jitter > 0.0f) {
        column.biome = BiomeType::CherryGrove;
    } else if (moisture + jitter > 0.10f) {
        column.biome = expanded && birchNoise > 0.06f ? BiomeType::BirchForest
                                                      : BiomeType::Forest;
''',
        '''    } else if (expanded && coldWeight > 0.5f) {
        if (moisture + jitter > 0.02f) {
            if (grouped && temperature + jitter < -0.20f) {
                column.biome = BiomeType::SnowyTaiga;       // the coldest wet land
            } else if (grouped && oldGrowthNoise > 0.04f) {
                column.biome = BiomeType::OldGrowthTaiga;
            } else {
                column.biome = BiomeType::Taiga;
            }
        } else {
            column.biome = BiomeType::SnowyTundra;
        }
    } else if (grouped && mountainWeight > 0.18f && meadowNoise > -0.15f) {
        column.biome = BiomeType::Meadow;                   // mountain foothills
    } else if (expanded && cherryNoise > 0.20f && moisture + jitter > 0.0f) {
        column.biome = BiomeType::CherryGrove;
    } else if (moisture + jitter > 0.10f) {
        if (grouped && flowerForestNoise > 0.07f) {
            column.biome = BiomeType::FlowerForest;
        } else {
            column.biome = expanded && birchNoise > 0.06f ? BiomeType::BirchForest
                                                          : BiomeType::Forest;
        }
''', "biome selection chain")

    # --- 3. surface block of the new biomes -----------------------------------
    s.replace(
        "    } else if (expanded && column.biome == BiomeType::Taiga) {\n",
        '''    } else if (grouped && column.biome == BiomeType::SnowyTaiga) {
        column.top = perlin2(fieldSeed(seed, 73), x / 10.0f, z / 10.0f) > 0.45f
            ? Block::Snow : Block::SnowyGrass;
    } else if (grouped && column.biome == BiomeType::OldGrowthTaiga) {
        const float patch = perlin2(fieldSeed(seed, 68), x / 8.0f, z / 8.0f);
        column.top = patch > -0.25f ? Block::Podzol
            : (patch < -0.60f ? Block::CoarseDirt : Block::Grass);
    } else if (expanded && column.biome == BiomeType::Taiga) {
''', "v9 surface blocks")

    # Snow ground in the snowy taiga is soft earth like the tundra, not a mountain cap.
    s.replace(
        "    const bool tundraSnow = column.top == Block::Snow\n"
        "        && column.biome == BiomeType::SnowyTundra;",
        "    const bool tundraSnow = column.top == Block::Snow\n"
        "        && (column.biome == BiomeType::SnowyTundra\n"
        "            || column.biome == BiomeType::SnowyTaiga);",
        "tundraSnow")

    # --- 4. trees ---------------------------------------------------------------
    s.replace(
        '''            const Block logBlock = generatorVersion <= WorldSave::LegacyGeneratorVersion
                ? Block::Wood : profile.logBlock;
            const Block leavesBlock = generatorVersion <= WorldSave::LegacyGeneratorVersion
                ? Block::Leaves : profile.leavesBlock;
''',
        '''            Block logBlock = generatorVersion <= WorldSave::LegacyGeneratorVersion
                ? Block::Wood : profile.logBlock;
            Block leavesBlock = generatorVersion <= WorldSave::LegacyGeneratorVersion
                ? Block::Leaves : profile.leavesBlock;
            if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion
                && kind == TreeKind::Birch) {
                logBlock = Block::BirchLog;       // birch in a mixed (oak) biome
                leavesBlock = Block::BirchLeaves;
            }
''', "log and leaves blocks")
    s.replace(
        "            if (kind == TreeKind::Spruce) {\n"
        "                // Conical crown: a one-block tip that widens towards the bottom.\n",
        GIANT_SPRUCE +
        "            if (kind == TreeKind::Spruce) {\n"
        "                // Conical crown: a one-block tip that widens towards the bottom.\n",
        "giant spruce")

    # --- 5. boulders ------------------------------------------------------------
    s.replace("constexpr std::uint64_t BushSalt = 14;\n",
              BOULDERS + "constexpr std::uint64_t BushSalt = 14;\n", "boulder function")
    s.replace(
        "    placeBushes(chunk, seed, grid, generatorVersion);\n",
        "    placeBushes(chunk, seed, grid, generatorVersion);\n"
        "    if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion) {\n"
        "        placeBoulders(chunk, seed, grid);\n"
        "    }\n", "boulder call")

    # --- 6. colours and plant density --------------------------------------------
    s.replace(
        "    case BiomeType::CherryGrove: return {0.71f, 0.86f, 0.38f};\n",
        "    case BiomeType::CherryGrove: return {0.71f, 0.86f, 0.38f};\n"
        "    case BiomeType::SnowyTaiga:     return {0.50f, 0.68f, 0.55f};\n"
        "    case BiomeType::FlowerForest:   return {0.47f, 0.73f, 0.33f};\n"
        "    case BiomeType::Meadow:         return {0.51f, 0.75f, 0.43f};\n"
        "    case BiomeType::OldGrowthTaiga: return {0.53f, 0.70f, 0.48f};\n",
        "grass tint")
    s.replace(
        "    case BiomeType::CherryGrove: return {0.40f, 0.78f, 0.28f};\n",
        "    case BiomeType::CherryGrove: return {0.40f, 0.78f, 0.28f};\n"
        "    case BiomeType::SnowyTaiga:     return {0.38f, 0.64f, 0.42f};\n"
        "    case BiomeType::FlowerForest:   return {0.36f, 0.78f, 0.24f};\n"
        "    case BiomeType::Meadow:         return {0.40f, 0.76f, 0.30f};\n"
        "    case BiomeType::OldGrowthTaiga: return {0.38f, 0.64f, 0.40f};\n",
        "foliage tint")
    s.replace(
        "    case BiomeType::CherryGrove: return {0.26f, 0.04f, 0.14f, 0.0f};\n",
        "    case BiomeType::CherryGrove: return {0.26f, 0.04f, 0.14f, 0.0f};\n"
        "    case BiomeType::SnowyTaiga:     return {0.0f, 0.0f, 0.0f, 0.0f};\n"
        "    case BiomeType::FlowerForest:   return {0.20f, 0.05f, 0.12f, 0.0f};\n"
        "    case BiomeType::Meadow:         return {0.30f, 0.18f, 0.10f, 0.0f};\n"
        "    case BiomeType::OldGrowthTaiga: return {0.05f, 0.0f, 0.0f, 0.34f};\n",
        "plant density")

    # --- 7. flowers (tall ones need two blocks) ----------------------------------
    s.replace(
        "// The flowers each biome picks from (generator version 8 and later).",
        '''// BIOME_EXPANSION_V9: flowers made of two stacked blocks (top = bottom + 1).
bool isTallFlower(Block block) {
    return block == Block::Lilac || block == Block::Peony
        || block == Block::RoseBush || block == Block::Sunflower;
}

// The flowers each biome picks from (generator version 8 and later).''',
        "isTallFlower")
    s.replace(
        "    const Block* list = Meadow;\n    std::size_t count = 6;\n    switch (biome) {\n",
        '''    static constexpr Block MeadowGrove[8] = {Block::Dandelion, Block::AzureBluet,
        Block::Cornflower, Block::Allium, Block::Poppy, Block::OxeyeDaisy,
        Block::WhiteTulip, Block::PinkTulip};
    static constexpr Block FlowerForestSet[15] = {Block::Dandelion, Block::Poppy,
        Block::Allium, Block::AzureBluet, Block::RedTulip, Block::OrangeTulip,
        Block::WhiteTulip, Block::PinkTulip, Block::OxeyeDaisy, Block::Cornflower,
        Block::LilyOfTheValley, Block::Lilac, Block::Peony, Block::RoseBush,
        Block::Sunflower};
    const Block* list = Meadow;
    std::size_t count = 6;
    switch (biome) {
    case BiomeType::Meadow:       list = MeadowGrove; count = 8; break;
    case BiomeType::FlowerForest: list = FlowerForestSet; count = 15; break;
''', "flower lists")
    s.replace(
        "                if (expanded) {\n"
        "                    chunk.set(localX, y, localZ, flowerFor(column.biome, kind));\n"
        "                } else {",
        '''                if (expanded) {
                    const Block flower = flowerFor(column.biome, kind);
                    if (!isTallFlower(flower)) {
                        chunk.set(localX, y, localZ, flower);
                    } else if (chunk.get(localX, y + 1, localZ) == Block::Air) {
                        chunk.set(localX, y, localZ, flower);
                        chunk.set(localX, y + 1, localZ, static_cast<Block>(
                            static_cast<unsigned char>(flower) + 1U));
                    }
                } else {''', "flower placement")

    # --- 8. large ferns ------------------------------------------------------------
    s.replace("constexpr std::uint64_t DeadBushSalt = 91;\n",
              "constexpr std::uint64_t DeadBushSalt = 91;\n"
              "constexpr std::uint64_t FernSizeSalt = 93;\n", "fern salt")
    s.replace(
        '''            } else if (roll < (density.tallGrass + density.shortGrass
                               + density.ferns) * meadow) {
                chunk.set(localX, y, localZ, Block::Fern);
            }''',
        '''            } else if (roll < (density.tallGrass + density.shortGrass
                               + density.ferns) * meadow) {
                const bool large = column.biome == BiomeType::OldGrowthTaiga
                    && coordinateRandom(seed, worldX, worldZ, FernSizeSalt) < 0.4f
                    && chunk.get(localX, y + 1, localZ) == Block::Air;
                if (large) {
                    chunk.set(localX, y, localZ, Block::LargeFern);
                    chunk.set(localX, y + 1, localZ, Block::LargeFernTop);
                } else {
                    chunk.set(localX, y, localZ, Block::Fern);
                }
            }''', "large fern placement")


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------

def find_generate_atlas(root, explicit):
    if explicit:
        return Path(explicit)
    found = [c for c in sorted(root.rglob("generate_atlas.py"))
             if not any(p.startswith("build") or p.startswith(".") or p == "__pycache__"
                        for p in c.relative_to(root).parts[:-1])]
    if not found:
        raise PatchError("generate_atlas.py not found under the project root "
                         "(use --atlas-script PATH)")
    if len(found) > 1:
        print("note: several generate_atlas.py found, using " + str(found[0]))
    return found[0]


def check_textures(atlas_script):
    source = atlas_script.parent
    missing = []
    for _name, relative, _label in NEW_TILES:
        name = Path(relative).name
        hits = [p for p in source.rglob(name) if "__pycache__" not in p.parts]
        if not hits:
            missing.append(relative)
    return source, missing


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    parser.add_argument("--run-atlas", action="store_true",
                        help="run generate_atlas.py afterwards (default arguments)")
    parser.add_argument("--atlas-script", type=Path,
                        help="path of generate_atlas.py if auto-detection fails")
    args = parser.parse_args()
    root = args.root.resolve()

    try:
        atlas_script = find_generate_atlas(root, args.atlas_script)
        targets = [
            (root / "src" / "Chunk.hpp", patch_chunk_hpp),
            (root / "src" / "Chunk.cpp", patch_chunk_cpp),
            (root / "src" / "TextureAtlasLayout.hpp", patch_atlas_layout),
            (root / "src" / "WorldSave.hpp", patch_worldsave_hpp),
            (root / "src" / "WorldSave.cpp", patch_worldsave_cpp),
            (root / "src" / "biomes" / "Biome.hpp", patch_biome_hpp),
            (root / "src" / "biomes" / "Biome.cpp", patch_biome_cpp),
            (root / "src" / "World.cpp", patch_world_cpp),
            (root / "tests" / "BiomeTests.cpp", patch_biome_tests),
            (root / "tests" / "TextureAtlasTests.py", patch_atlas_tests),
            (atlas_script, patch_generate_atlas),
        ]

        if args.revert:
            restored = 0
            for path, _fn in targets:
                backup = path.with_name(path.name + BACKUP_SUFFIX)
                if backup.exists():
                    shutil.copy2(backup, path)
                    print(f"restored {path.relative_to(root)}")
                    restored += 1
            print(f"{restored} file(s) restored. (atlas.png is not touched; "
                  "re-run generate_atlas.py to rebuild it.)")
            return 0

        if MARKER in (root / "src" / "Chunk.hpp").read_text(encoding="utf-8"):
            print(f"{MARKER} is already applied - nothing to do.")
            return 0

        source, missing = check_textures(atlas_script)
        if missing:
            print(f"MISSING TEXTURES (searched under {source}):")
            for relative in missing:
                print("   " + relative)
            print("Add them first - the atlas build would stop on them.")
            return 1

        patches = []
        for path, fn in targets:
            patch = Patch(path)
            fn(patch)
            patches.append(patch)
    except PatchError as error:
        print(f"ERROR: {error}\nNothing was written.")
        return 1

    if args.dry_run:
        for patch in patches:
            print(f"ok (dry run): {patch.path.name}")
        print("\nAll patches apply cleanly. Nothing was written.")
        return 0

    for patch in patches:
        if patch.changed():
            patch.write()
            print(f"patched {patch.path.relative_to(root)}")
    print(f"\nDone. Backups end in {BACKUP_SUFFIX}. Atlas source: {source}")

    if args.run_atlas:
        print("\nRunning generate_atlas.py ...")
        result = subprocess.run([sys.executable, str(atlas_script)],
                                cwd=str(atlas_script.parent))
        return result.returncode
    print("Next: python3 " + str(atlas_script.relative_to(root))
          + "   (rebuilds atlas.png), then rebuild the game and start a NEW world.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
