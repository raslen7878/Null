#!/usr/bin/env python3
"""apply_biomes.py - adds 5 new biomes and improves 3 old ones (generator version 8).

New biomes : SnowyTundra, Taiga, BirchForest, Badlands, CherryGrove
Improved   : Mountains (snow caps + gravel), Desert (sandstone + dead bushes),
             Plains/Forest (5 new flowers)

Run from the project root (the folder that contains src/, tests/, CMakeLists.txt):

    python3 apply_biomes.py --dry-run     # check every patch, write nothing
    python3 apply_biomes.py               # apply (backups: <file>.before_biomes)
    python3 apply_biomes.py --revert      # restore the backups

Every patch is all-or-nothing: if any anchor text is not found exactly once,
nothing is written.
"""

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

MARKER = "BIOME_EXPANSION_V8"
BACKUP_SUFFIX = ".before_biomes"
FIRST_NEW_TILE = 44          # the block atlas currently holds tiles 0..43
BLOCK_COLUMNS = 6

# (TextureTile name, path relative to the texture source dir, label)
NEW_TILES = [
    ("SnowBlock",           "biomes/snowy_tundra/snow.png",                 "Snow"),
    ("SnowyGrassSide",      "biomes/snowy_tundra/grass_block_snow.png",     "Snowy grass side"),
    ("PodzolTop",           "biomes/taiga/podzol_top.png",                  "Podzol top"),
    ("PodzolSide",          "biomes/taiga/podzol_side.png",                 "Podzol side"),
    ("CoarseDirt",          "biomes/taiga/coarse_dirt.png",                 "Coarse dirt"),
    ("SpruceLogSide",       "biomes/taiga/spruce_log.png",                  "Spruce log bark"),
    ("SpruceLogTop",        "biomes/taiga/spruce_log_top.png",              "Spruce log end grain"),
    ("SpruceLeaves",        "biomes/taiga/spruce_leaves.png",               "Spruce leaves"),
    ("BirchLogSide",        "biomes/birch_forest/birch_log.png",            "Birch log bark"),
    ("BirchLogTop",         "biomes/birch_forest/birch_log_top.png",        "Birch log end grain"),
    ("BirchLeaves",         "biomes/birch_forest/birch_leaves.png",         "Birch leaves"),
    ("CherryLogSide",       "biomes/cherry_grove/cherry_log.png",           "Cherry log bark"),
    ("CherryLogTop",        "biomes/cherry_grove/cherry_log_top.png",       "Cherry log end grain"),
    ("CherryLeaves",        "biomes/cherry_grove/cherry_leaves.png",        "Cherry leaves"),
    ("Sandstone",           "biomes/desert/sandstone.png",                  "Sandstone"),
    ("SandstoneTop",        "biomes/desert/sandstone_top.png",              "Sandstone top"),
    ("SandstoneBottom",     "biomes/desert/sandstone_bottom.png",           "Sandstone bottom"),
    ("RedSand",             "biomes/badlands/red_sand.png",                 "Red sand"),
    ("Terracotta",          "biomes/badlands/terracotta.png",               "Terracotta"),
    ("OrangeTerracotta",    "biomes/badlands/orange_terracotta.png",        "Orange terracotta"),
    ("YellowTerracotta",    "biomes/badlands/yellow_terracotta.png",        "Yellow terracotta"),
    ("WhiteTerracotta",     "biomes/badlands/white_terracotta.png",         "White terracotta"),
    ("RedTerracotta",       "biomes/badlands/red_terracotta.png",           "Red terracotta"),
    ("BrownTerracotta",     "biomes/badlands/brown_terracotta.png",         "Brown terracotta"),
    ("LightGrayTerracotta", "biomes/badlands/light_gray_terracotta.png",    "Light gray terracotta"),
    ("Fern",                "biomes/taiga/fern.png",                        "Fern"),
    ("DeadBush",            "biomes/desert/dead_bush.png",                  "Dead bush"),
    ("AzureBluet",          "biomes/plains_flowers/azure_bluet.png",        "Azure bluet"),
    ("OxeyeDaisy",          "biomes/plains_flowers/oxeye_daisy.png",        "Oxeye daisy"),
    ("Cornflower",          "biomes/plains_flowers/cornflower.png",         "Cornflower"),
    ("RedTulip",            "biomes/plains_flowers/red_tulip.png",          "Red tulip"),
    ("Allium",              "biomes/plains_flowers/allium.png",             "Allium"),
]
BLOCK_ROWS = math.ceil((FIRST_NEW_TILE + len(NEW_TILES)) / BLOCK_COLUMNS)


class PatchError(Exception):
    pass


class Source:
    """A text file held in memory. Anchors must match exactly once."""

    def __init__(self, path):
        self.path = Path(path)
        raw = self.path.read_bytes().decode("utf-8")
        self.crlf = "\r\n" in raw
        self.text = raw.replace("\r\n", "\n")
        self.original = self.text

    def replace(self, old, new, label):
        found = self.text.count(old)
        if found != 1:
            raise PatchError(
                f"{self.path.name}: anchor '{label}' found {found} times "
                "(expected exactly 1) - the file differs from the one I analysed")
        self.text = self.text.replace(old, new)

    def replace_span(self, start_marker, end_marker, new, label):
        start = self.text.find(start_marker)
        end = self.text.find(end_marker)
        if (start < 0 or end < 0 or end <= start
                or self.text.count(start_marker) != 1
                or self.text.count(end_marker) != 1):
            raise PatchError(f"{self.path.name}: span '{label}' not found")
        self.text = self.text[:start] + new + self.text[end:]

    @property
    def changed(self):
        return self.text != self.original

    def write(self):
        out = self.text.replace("\n", "\r\n") if self.crlf else self.text
        self.path.write_bytes(out.encode("utf-8"))


# ---------------------------------------------------------------------------
# Chunk.hpp / Chunk.cpp : new blocks and textures
# ---------------------------------------------------------------------------

def patch_chunk_hpp(s):
    s.replace(
        "    Poppy = 32\n};",
        "    Poppy = 32,\n"
        "    // " + MARKER + ": plants must stay contiguous (isPlantBlock is a range).\n"
        "    Fern = 33,\n"
        "    DeadBush = 34,\n"
        "    AzureBluet = 35,\n"
        "    OxeyeDaisy = 36,\n"
        "    Cornflower = 37,\n"
        "    RedTulip = 38,\n"
        "    Allium = 39,\n"
        "    Snow = 40,\n"
        "    SnowyGrass = 41,\n"
        "    Podzol = 42,\n"
        "    CoarseDirt = 43,\n"
        "    SpruceLog = 44,\n"
        "    SpruceLeaves = 45,\n"
        "    BirchLog = 46,\n"
        "    BirchLeaves = 47,\n"
        "    CherryLog = 48,\n"
        "    CherryLeaves = 49,\n"
        "    Sandstone = 50,\n"
        "    RedSand = 51,\n"
        "    Terracotta = 52,\n"
        "    OrangeTerracotta = 53,\n"
        "    YellowTerracotta = 54,\n"
        "    WhiteTerracotta = 55,\n"
        "    RedTerracotta = 56,\n"
        "    BrownTerracotta = 57,\n"
        "    LightGrayTerracotta = 58\n"
        "};",
        "Block enum")

    tiles = ",\n".join("    " + name for name, _path, _label in NEW_TILES)
    s.replace(
        "    Dandelion,\n    Poppy\n};",
        "    Dandelion,\n    Poppy,\n" + tiles + "\n};",
        "TextureTile enum")

    s.replace(
        "return block >= Block::ShortGrass && block <= Block::Poppy;",
        "return block >= Block::ShortGrass && block <= Block::Allium;",
        "isPlantBlock range")

    s.replace(
        "inline float skyLightAfterBlock(Block block, float incomingLight) {",
        "inline bool isLeavesBlock(Block block) {\n"
        "    return block == Block::Leaves || block == Block::JungleLeaves\n"
        "        || block == Block::AcaciaLeaves || block == Block::SpruceLeaves\n"
        "        || block == Block::BirchLeaves || block == Block::CherryLeaves;\n"
        "}\n\n"
        "inline float skyLightAfterBlock(Block block, float incomingLight) {",
        "isLeavesBlock helper")

    s.replace(
        "    if (block == Block::Leaves || block == Block::JungleLeaves\n"
        "        || block == Block::AcaciaLeaves) {\n"
        "        return incomingLight * 0.68f;",
        "    if (isLeavesBlock(block)) {\n"
        "        return incomingLight * 0.68f;",
        "sky light through leaves")

    s.replace(
        "            && block != Block::Leaves && block != Block::JungleLeaves\n"
        "            && block != Block::AcaciaLeaves;",
        "            && !isLeavesBlock(block);",
        "ambient occlusion leaves")

    s.replace(
        "        if (block != Block::ShortGrass && block != Block::TallGrass\n"
        "            && block != Block::TallGrassTop) return;",
        "        if (block != Block::ShortGrass && block != Block::TallGrass\n"
        "            && block != Block::TallGrassTop && block != Block::Fern) return;",
        "fern uses the grass tint")


def patch_chunk_cpp(s):
    s.replace(
        "    if (block == Block::Poppy) return TextureTile::Poppy;\n"
        "    return TextureTile::Leaves;",
        """    if (block == Block::Poppy) return TextureTile::Poppy;
    if (block == Block::Fern) return TextureTile::Fern;
    if (block == Block::DeadBush) return TextureTile::DeadBush;
    if (block == Block::AzureBluet) return TextureTile::AzureBluet;
    if (block == Block::OxeyeDaisy) return TextureTile::OxeyeDaisy;
    if (block == Block::Cornflower) return TextureTile::Cornflower;
    if (block == Block::RedTulip) return TextureTile::RedTulip;
    if (block == Block::Allium) return TextureTile::Allium;
    if (block == Block::Snow) return TextureTile::SnowBlock;
    if (block == Block::SnowyGrass) {
        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::SnowBlock;
        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::Dirt;
        return TextureTile::SnowyGrassSide;
    }
    if (block == Block::Podzol) {
        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::PodzolTop;
        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::Dirt;
        return TextureTile::PodzolSide;
    }
    if (block == Block::CoarseDirt) return TextureTile::CoarseDirt;
    if (block == Block::SpruceLog || block == Block::BirchLog
        || block == Block::CherryLog) {
        const bool endGrain = face == static_cast<int>(BlockFace::Top)
            || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::SpruceLog) {
            return endGrain ? TextureTile::SpruceLogTop : TextureTile::SpruceLogSide;
        }
        if (block == Block::BirchLog) {
            return endGrain ? TextureTile::BirchLogTop : TextureTile::BirchLogSide;
        }
        return endGrain ? TextureTile::CherryLogTop : TextureTile::CherryLogSide;
    }
    if (block == Block::SpruceLeaves) return TextureTile::SpruceLeaves;
    if (block == Block::BirchLeaves) return TextureTile::BirchLeaves;
    if (block == Block::CherryLeaves) return TextureTile::CherryLeaves;
    if (block == Block::Sandstone) {
        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::SandstoneTop;
        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::SandstoneBottom;
        return TextureTile::Sandstone;
    }
    if (block == Block::RedSand) return TextureTile::RedSand;
    if (block == Block::Terracotta) return TextureTile::Terracotta;
    if (block == Block::OrangeTerracotta) return TextureTile::OrangeTerracotta;
    if (block == Block::YellowTerracotta) return TextureTile::YellowTerracotta;
    if (block == Block::WhiteTerracotta) return TextureTile::WhiteTerracotta;
    if (block == Block::RedTerracotta) return TextureTile::RedTerracotta;
    if (block == Block::BrownTerracotta) return TextureTile::BrownTerracotta;
    if (block == Block::LightGrayTerracotta) return TextureTile::LightGrayTerracotta;
    return TextureTile::Leaves;""",
        "textureForBlock")


def patch_atlas_layout(s):
    s.replace("constexpr int BlockRows = 8;",
              f"constexpr int BlockRows = {BLOCK_ROWS};", "BlockRows")


# ---------------------------------------------------------------------------
# generate_atlas.py and its test
# ---------------------------------------------------------------------------

def patch_generate_atlas(s):
    s.replace("BLOCK_ROWS = 8\n", f"BLOCK_ROWS = {BLOCK_ROWS}\n", "BLOCK_ROWS")
    entries = "".join(f'    ("{path}", "{label}"),\n'
                      for _name, path, label in NEW_TILES)
    s.replace('    ("composite:poppy", "Poppy"),\n)\n',
              '    ("composite:poppy", "Poppy"),\n' + entries + ")\n",
              "BLOCK_TILES tail")
    s.replace(
        "def build_atlas(source_dir=DEFAULT_SOURCE_DIR, output_dir=DEFAULT_OUTPUT_DIR):",
        '''# Minecraft stores these leaves in grey and colours them at run time. Our shader
# only tints oak leaves, so they are multiplied once here - and only when the
# file really is grey (a texture pack that already ships green leaves is kept).
LEAF_TINTS = {
    "biomes/taiga/spruce_leaves.png": (97, 153, 97),
    "biomes/birch_forest/birch_leaves.png": (128, 167, 85),
}


def _is_grey(rows):
    spread = count = 0
    for row in rows:
        for i in range(0, len(row), 4):
            if row[i + 3] < 128:
                continue
            spread += max(row[i:i + 3]) - min(row[i:i + 3])
            count += 1
    return count > 0 and spread / count < 12


def tint_if_grey(relative_path, rows):
    tint = LEAF_TINTS.get(relative_path)
    if tint is None or not _is_grey(rows):
        return rows
    tinted = []
    for row in rows:
        out = bytearray(row)
        for i in range(0, len(out), 4):
            for channel in range(3):
                out[i + channel] = out[i + channel] * tint[channel] // 255
        tinted.append(out)
    print(f"note: {relative_path} is grey, multiplied by {tint}")
    return tinted


def build_atlas(source_dir=DEFAULT_SOURCE_DIR, output_dir=DEFAULT_OUTPUT_DIR):''',
        "tint helper")
    s.replace(
        "            else:\n                rgba = read_rgba_png(path)\n",
        "            else:\n                rgba = tint_if_grey(relative_path, read_rgba_png(path))\n",
        "apply leaf tint")


def patch_atlas_tests(s):
    s.replace("(120, 160))", f"(120, {BLOCK_ROWS * 20}))", "block atlas size")
    s.replace(
        "    def test_nearest_neighbor_resizes_different_source_sizes(self):",
        '''    def test_new_biome_tiles_are_in_block_atlas(self):
        with tempfile.TemporaryDirectory(prefix="mini_voxel_biomes_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")
        cell = ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        paths = [path for path, _label in ATLAS.BLOCK_TILES]
        self.assertEqual(len(atlas), ATLAS.BLOCK_ROWS * cell)
        self.assertLessEqual(len(paths), ATLAS.BLOCK_COLUMNS * ATLAS.BLOCK_ROWS)
        for relative in (
            "biomes/snowy_tundra/snow.png",
            "biomes/snowy_tundra/grass_block_snow.png",
            "biomes/desert/sandstone.png",
            "biomes/badlands/terracotta.png",
        ):
            with self.subTest(texture=relative):
                tile_index = paths.index(relative)
                source = ATLAS.read_rgba_png(ATLAS.resolve_tile_path(SOURCE_DIR, relative))
                tile_x = (tile_index % ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                self.assertEqual(
                    bytes(atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(source[0][:4]),
                )

    def test_nearest_neighbor_resizes_different_source_sizes(self):''',
        "new atlas test")


# ---------------------------------------------------------------------------
# Biome.hpp / Biome.cpp / BiomeTests.cpp
# ---------------------------------------------------------------------------

def patch_biome_hpp(s):
    s.replace(
        "enum class BiomeType { Plains, Forest, Desert, Mountains, Jungle, Savanna };",
        "// " + MARKER + ": the order is the index into the profile table in Biome.cpp.\n"
        "enum class BiomeType { Plains, Forest, Desert, Mountains, Jungle, Savanna,\n"
        "                       SnowyTundra, Taiga, BirchForest, Badlands, CherryGrove };",
        "BiomeType")
    s.replace(
        "enum class TreeKind { None, Oak, Dead, Giant, Acacia };",
        "enum class TreeKind { None, Oak, Dead, Giant, Acacia, Spruce, Birch, Cherry };",
        "TreeKind")


def patch_biome_cpp(s):
    s.replace(
        "        {0.008f, TreeKind::Acacia, 0.0f, TreeKind::None, 2, 2,\n"
        "            Block::AcaciaLog, Block::AcaciaLeaves}\n"
        "    };",
        "        {0.008f, TreeKind::Acacia, 0.0f, TreeKind::None, 2, 2,\n"
        "            Block::AcaciaLog, Block::AcaciaLeaves},\n"
        "        // SnowyTundra: a few lone spruces\n"
        "        {0.0015f, TreeKind::Spruce, 0.0f, TreeKind::None, 3, 1,\n"
        "            Block::SpruceLog, Block::SpruceLeaves},\n"
        "        // Taiga: dense spruce forest\n"
        "        {0.050f, TreeKind::Spruce, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::SpruceLog, Block::SpruceLeaves},\n"
        "        // BirchForest\n"
        "        {0.040f, TreeKind::Birch, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::BirchLog, Block::BirchLeaves},\n"
        "        // Badlands: no trees (cacti and dead bushes come from World.cpp)\n"
        "        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::Wood, Block::Leaves},\n"
        "        // CherryGrove\n"
        "        {0.035f, TreeKind::Cherry, 0.0f, TreeKind::None, 2, 1,\n"
        "            Block::CherryLog, Block::CherryLeaves}\n"
        "    };",
        "profiles")
    s.replace(
        "TreeKind selectBiomeTree(BiomeType biome, Block surface, float roll) {",
        "namespace {\n\n"
        "// Ground a tree may stand on in the grass-like biomes.\n"
        "bool isTreeGround(Block surface) {\n"
        "    return surface == Block::Grass || surface == Block::SnowyGrass\n"
        "        || surface == Block::Podzol || surface == Block::CoarseDirt;\n"
        "}\n\n"
        "}\n\n"
        "TreeKind selectBiomeTree(BiomeType biome, Block surface, float roll) {",
        "tree ground helper")
    s.replace(
        "    if (surface != Block::Grass) return TreeKind::None;\n"
        "    if (roll < profile.primaryTreeChance) return profile.primaryTree;",
        "    if (biome == BiomeType::Badlands) return TreeKind::None;\n"
        "    if (!isTreeGround(surface)) return TreeKind::None;\n"
        "    if (roll < profile.primaryTreeChance) return profile.primaryTree;",
        "tree ground check")


def patch_biome_tests(s):
    s.replace(
        "    return passed ? 0 : 1;",
        """    passed &= expect(selectBiomeTree(BiomeType::Taiga, Block::Podzol, 0.02f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::Taiga, Block::Grass, 0.02f)
                         == TreeKind::Spruce
                     && biomeProfile(BiomeType::Taiga).logBlock == Block::SpruceLog
                     && biomeProfile(BiomeType::Taiga).leavesBlock == Block::SpruceLeaves,
                     "taiga grows spruce on grass and podzol");
    passed &= expect(selectBiomeTree(BiomeType::SnowyTundra, Block::SnowyGrass, 0.001f)
                         == TreeKind::Spruce
                     && selectBiomeTree(BiomeType::SnowyTundra, Block::Snow, 0.001f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::SnowyTundra, Block::SnowyGrass, 0.01f)
                         == TreeKind::None,
                     "tundra has very rare spruce, only on snowy grass");
    passed &= expect(selectBiomeTree(BiomeType::BirchForest, Block::Grass, 0.03f)
                         == TreeKind::Birch
                     && biomeProfile(BiomeType::BirchForest).logBlock == Block::BirchLog
                     && biomeProfile(BiomeType::BirchForest).leavesBlock
                         == Block::BirchLeaves,
                     "birch forest uses birch trees and blocks");
    passed &= expect(selectBiomeTree(BiomeType::CherryGrove, Block::Grass, 0.02f)
                         == TreeKind::Cherry
                     && biomeProfile(BiomeType::CherryGrove).logBlock == Block::CherryLog
                     && biomeProfile(BiomeType::CherryGrove).leavesBlock
                         == Block::CherryLeaves,
                     "cherry grove uses cherry trees and blocks");
    passed &= expect(selectBiomeTree(BiomeType::Badlands, Block::RedSand, 0.0f)
                         == TreeKind::None
                     && selectBiomeTree(BiomeType::Badlands, Block::Grass, 0.0f)
                         == TreeKind::None,
                     "badlands never grow trees");
    return passed ? 0 : 1;""",
        "new biome tests")


# ---------------------------------------------------------------------------
# WorldSave
# ---------------------------------------------------------------------------

def patch_worldsave_hpp(s):
    s.replace(
        "    static constexpr std::uint32_t PlantGeneratorVersion = 7;\n"
        "    static constexpr std::uint32_t GeneratorVersion = 7;",
        "    static constexpr std::uint32_t PlantGeneratorVersion = 7;\n"
        "    static constexpr std::uint32_t BiomeExpansionGeneratorVersion = 8;\n"
        "    static constexpr std::uint32_t GeneratorVersion = 8;",
        "generator version")


def patch_worldsave_cpp(s):
    s.replace("static_cast<std::uint8_t>(Block::Poppy);",
              "static_cast<std::uint8_t>(Block::LightGrayTerracotta);",
              "MaximumBlockId")
    # Version 7 used to equal GeneratorVersion, so it was never listed on its own.
    s.replace(
        "                && generator != WorldSave::CactusGeneratorVersion\n"
        "                && generator != GeneratorVersion)",
        "                && generator != WorldSave::CactusGeneratorVersion\n"
        "                && generator != WorldSave::PlantGeneratorVersion\n"
        "                && generator != GeneratorVersion)",
        "accept version 7 saves")


# ---------------------------------------------------------------------------
# World.cpp : the generator
# ---------------------------------------------------------------------------

SAMPLE_COLUMN_CLIMATE = """    // Generator version 8: cold biomes (the so far unused negative side of the
    // temperature field) and sub-variants of desert, forest and plains.
    const bool expanded = generatorVersion >= WorldSave::BiomeExpansionGeneratorVersion;
    float coldWeight = 0.0f;
    float badlandsWeight = 0.0f;
    float birchNoise = 0.0f;
    float cherryNoise = 0.0f;
    if (expanded) {
        coldWeight = (1.0f - mountainWeight)
            * smoothStep(-0.04f, -0.16f, temperature + jitter);
        badlandsWeight = desertWeight * smoothStep(0.04f, 0.16f,
            fbm2(fieldSeed(seed, 61), x / 190.0f, z / 190.0f, 2) + jitter);
        birchNoise = fbm2(fieldSeed(seed, 62), x / 170.0f, z / 170.0f, 2) + jitter;
        cherryNoise = fbm2(fieldSeed(seed, 63), x / 150.0f, z / 150.0f, 2) + jitter;
    }

"""

COLD_HEIGHT = """    height = lerp(height, savannaHeight, savannaWeight);
    if (expanded) {
        // Cold lowlands: flat tundra, hillier taiga where it is wetter.
        const float coldHills = 4.0f + 5.0f * smoothStep(0.0f, 0.2f, moisture);
        const float coldHeight = 22.0f + continental * 11.0f + hills * coldHills
            + detail * 1.5f;
        height = lerp(height, coldHeight, coldWeight);
    }
"""

MESA_HEIGHT = """        if (expanded) outcrop *= 1.0f - badlandsWeight;
        height += outcrop;
        if (expanded && badlandsWeight > 0.0f) {
            // Mesas: broad terraces with short cliffs between the steps.
            const float terraceNoise = std::clamp(
                fbm2(fieldSeed(seed, 64), x / 55.0f, z / 55.0f, 3) * 0.9f + 0.5f,
                0.0f, 0.999f);
            const float scaled = terraceNoise * 4.0f;
            const float step = std::floor(scaled);
            const float mesa = 22.0f + continental * 4.0f
                + (step + smoothStep(0.82f, 1.0f, scaled - step)) * 5.0f;
            height = lerp(height, mesa, badlandsWeight);
        }
    }
    height += hills * 3.0f * forestWeight;"""

BIOME_CHAIN = """    if (mountainWeight > 0.5f) {
        column.biome = BiomeType::Mountains;
    } else if (desertWeight > 0.5f) {
        column.biome = expanded && badlandsWeight > 0.5f ? BiomeType::Badlands
                                                         : BiomeType::Desert;
    } else if (jungleWeight > 0.5f) {
        column.biome = BiomeType::Jungle;
    } else if (savannaWeight > 0.5f) {
        column.biome = BiomeType::Savanna;
    } else if (expanded && coldWeight > 0.5f) {
        column.biome = moisture + jitter > 0.02f ? BiomeType::Taiga
                                                 : BiomeType::SnowyTundra;
    } else if (expanded && cherryNoise > 0.20f && moisture + jitter > 0.0f) {
        column.biome = BiomeType::CherryGrove;
    } else if (moisture + jitter > 0.10f) {
        column.biome = expanded && birchNoise > 0.06f ? BiomeType::BirchForest
                                                      : BiomeType::Forest;
    } else {
        column.biome = BiomeType::Plains;
    }"""

SURFACE_CHAIN = """    const float surfaceHeight = static_cast<float>(column.height - Depth);
    if (expanded && column.biome == BiomeType::Mountains
        && surfaceHeight > 46.0f + jitter * 60.0f) {
        column.top = Block::Snow;        // snow cap
    } else if (expanded && column.biome == BiomeType::Mountains
               && surfaceHeight > 38.0f + jitter * 80.0f
               && perlin2(fieldSeed(seed, 65), x / 9.0f, z / 9.0f) > 0.35f) {
        column.top = Block::Gravel;      // loose gravel among the bare rock
    } else if (expanded && column.biome == BiomeType::Badlands) {
        column.top = perlin2(fieldSeed(seed, 66), x / 8.0f, z / 8.0f) > 0.18f
            ? Block::Terracotta : Block::RedSand;
    } else if (expanded && column.biome == BiomeType::SnowyTundra) {
        column.top = perlin2(fieldSeed(seed, 67), x / 10.0f, z / 10.0f) > 0.40f
            ? Block::Snow : Block::SnowyGrass;
    } else if (expanded && column.biome == BiomeType::Taiga) {
        const float patch = perlin2(fieldSeed(seed, 68), x / 8.0f, z / 8.0f);
        column.top = patch > 0.30f ? Block::Podzol
            : (patch < -0.55f ? Block::CoarseDirt : Block::Grass);
    } else if (column.biome == BiomeType::Desert) {
        column.top = outcrop > 1.5f ? Block::Stone : Block::Sand;
"""

TERRAIN_HELPERS = """// ----- generator version 8: surface layers of the new biomes ------------------

// Horizontal clay strata of the badlands, one entry per block of height.
Block badlandsBand(int y, int shift) {
    static constexpr Block Bands[24] = {
        Block::Terracotta, Block::Terracotta, Block::OrangeTerracotta,
        Block::OrangeTerracotta, Block::Terracotta, Block::YellowTerracotta,
        Block::WhiteTerracotta, Block::Terracotta, Block::Terracotta,
        Block::RedTerracotta, Block::RedTerracotta, Block::OrangeTerracotta,
        Block::Terracotta, Block::BrownTerracotta, Block::Terracotta,
        Block::LightGrayTerracotta, Block::Terracotta, Block::OrangeTerracotta,
        Block::YellowTerracotta, Block::Terracotta, Block::Terracotta,
        Block::BrownTerracotta, Block::OrangeTerracotta, Block::WhiteTerracotta
    };
    return Bands[((y + shift) % 24 + 24) % 24];
}

// Soft ground that sits on a few layers of dirt, like grass does.
bool isEarthSurface(Block top) {
    return top == Block::SnowyGrass || top == Block::Podzol
        || top == Block::CoarseDirt;
}

// Returns true when it chose the block; false leaves the choice to the original code.
bool expandedSurfaceBlock(const Column& column, std::uint64_t seed, int worldX,
                          int worldZ, int y, int depth, int dirtDepth,
                          int bandShift, Block& block) {
    if (column.biome == BiomeType::Badlands) {
        if (depth == 0 && column.top == Block::RedSand) block = Block::RedSand;
        else if (depth <= 18) block = badlandsBand(y, bandShift);
        else block = undergroundRock(seed, worldX, depth, worldZ);
        return true;
    }
    if (column.top == Block::Sand && depth > 2 && depth <= 5) {
        block = Block::Sandstone;
        return true;
    }
    const bool tundraSnow = column.top == Block::Snow
        && column.biome == BiomeType::SnowyTundra;
    if (column.top == Block::Snow && !tundraSnow) {   // snow cap on a mountain
        if (depth > 1) return false;
        block = Block::Snow;
        return true;
    }
    if (column.top == Block::Gravel) {
        if (depth > 1) return false;
        block = Block::Gravel;
        return true;
    }
    if (isEarthSurface(column.top) || tundraSnow) {
        if (depth == 0) block = column.top;
        else if (depth <= dirtDepth) block = Block::Dirt;
        else return false;
        return true;
    }
    return false;
}

void generateTerrain(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    const bool expanded = generatorVersion >= WorldSave::BiomeExpansionGeneratorVersion;
"""

BAND_SHIFT = """            int dirtDepth = 3;
            const int bandShift = expanded && column.biome == BiomeType::Badlands
                ? static_cast<int>(std::lround(perlin2(fieldSeed(seed, 69),
                      static_cast<float>(worldX) / 45.0f,
                      static_cast<float>(worldZ) / 45.0f) * 3.0f))
                : 0;
"""

TERRAIN_CHAIN = """                Block block;
                if (expanded
                    && expandedSurfaceBlock(column, seed, worldX, worldZ, y, depth,
                                            dirtDepth, bandShift, block)) {
                    // surface layers of the version 8 biomes
                } else if (column.top == Block::Sand && depth <= 4) {
                    block = Block::Sand;
                } else if (column.top == Block::Grass && depth == 0) {"""

SPRUCE_AND_CHERRY = """            if (kind == TreeKind::Spruce) {
                // Conical crown: a one-block tip that widens towards the bottom.
                const int trunkHeight = 6 + static_cast<int>(trunkRoll * 4.0f);   // 6..9
                const int topY = surface + trunkHeight;
                if (topY + 2 >= ChunkHeight) continue;
                const int layers = trunkHeight - 1;
                for (int layer = 0; layer < layers; ++layer) {
                    const int y = topY + 1 - layer;
                    const int radius = layer == 0 ? 0 : std::min(3, 1 + (layer - 1) / 2);
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            if (radius >= 2 && std::abs(dx) == radius
                                && std::abs(dz) == radius) {
                                continue;   // cut the corners: round, cone-like layers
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
                for (int dy = 1; dy <= trunkHeight; ++dy) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (inside(localX, surface + dy, localZ)) {
                        chunk.set(localX, surface + dy, localZ, logBlock);
                    }
                }
                continue;
            }

            if (kind == TreeKind::Cherry) {
                // Short trunk under a broad, rounded canopy.
                const int trunkHeight = 4 + static_cast<int>(trunkRoll * 2.0f);   // 4..5
                const int crownY = surface + trunkHeight;
                if (crownY + 3 >= ChunkHeight) continue;
                constexpr int layerRadius[5] = {2, 3, 3, 2, 1};   // dy = -1 .. +3
                for (int layer = 0; layer < 5; ++layer) {
                    const int dy = layer - 1;
                    const int radius = layerRadius[layer];
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius + 1) continue;
                            if (distance2 > (radius - 1) * (radius - 1) + 1
                                && (seededHash(fieldSeed(seed, LeafSalt), worldX + dx,
                                               crownY + dy, worldZ + dz) & 3U) == 0U) {
                                continue;   // ragged rim
                            }
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ)
                                && chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight + 1; ++dy) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (inside(localX, surface + dy, localZ)) {
                        chunk.set(localX, surface + dy, localZ, logBlock);
                    }
                }
                continue;
            }

            if (kind == TreeKind::Giant) {
                // Tall trunk under a wide, rounded, multi-layer canopy."""

CACTUS_HELPER = """// Cacti grow on desert sand and on the red sand of the badlands.
bool cactusGround(const Column& column) {
    return (column.biome == BiomeType::Desert && column.top == Block::Sand)
        || (column.biome == BiomeType::Badlands && column.top == Block::RedSand);
}

void placeCacti(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {"""

PLANTS_BLOCK = """struct PlantDensity {
    float shortGrass;
    float tallGrass;
    float flowers;
    float ferns;
};

PlantDensity plantDensity(BiomeType biome) {
    switch (biome) {
    case BiomeType::Plains:      return {0.32f, 0.06f, 0.07f, 0.0f};
    case BiomeType::Forest:      return {0.24f, 0.05f, 0.04f, 0.0f};
    case BiomeType::Jungle:      return {0.30f, 0.16f, 0.0f, 0.0f};
    case BiomeType::Savanna:     return {0.20f, 0.14f, 0.0f, 0.0f};
    case BiomeType::Mountains:   return {0.08f, 0.0f, 0.0f, 0.0f};
    case BiomeType::Desert:      return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::SnowyTundra: return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::Taiga:       return {0.06f, 0.0f, 0.0f, 0.30f};
    case BiomeType::BirchForest: return {0.22f, 0.05f, 0.05f, 0.0f};
    case BiomeType::Badlands:    return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::CherryGrove: return {0.26f, 0.04f, 0.14f, 0.0f};
    }
    return {0.0f, 0.0f, 0.0f, 0.0f};
}

// The flowers each biome picks from (generator version 8 and later). `noise`
// is the slow flower-kind noise, so a whole patch shares one kind.
Block flowerFor(BiomeType biome, float noise) {
    static constexpr Block Meadow[6] = {Block::Dandelion, Block::Poppy,
        Block::AzureBluet, Block::OxeyeDaisy, Block::Cornflower, Block::RedTulip};
    static constexpr Block Woodland[4] = {Block::Dandelion, Block::Poppy,
        Block::Allium, Block::AzureBluet};
    static constexpr Block BirchSet[4] = {Block::Dandelion, Block::OxeyeDaisy,
        Block::Cornflower, Block::AzureBluet};
    static constexpr Block CherrySet[4] = {Block::Allium, Block::AzureBluet,
        Block::RedTulip, Block::OxeyeDaisy};
    const Block* list = Meadow;
    std::size_t count = 6;
    switch (biome) {
    case BiomeType::Forest:      list = Woodland; count = 4; break;
    case BiomeType::BirchForest: list = BirchSet; count = 4; break;
    case BiomeType::CherryGrove: list = CherrySet; count = 4; break;
    default: break;
    }
    const float t = std::clamp(noise * 0.7f + 0.5f, 0.0f, 0.999f);
    return list[static_cast<std::size_t>(t * static_cast<float>(count))];
}

constexpr std::uint64_t DeadBushSalt = 91;

// Runs after caves and sinkholes, so a plant only ever stands on a block that
// really exists and in a cell that is really empty.
void placePlants(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                 std::uint32_t generatorVersion) {
    const bool expanded = generatorVersion >= WorldSave::BiomeExpansionGeneratorVersion;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            const int y = column.height + 1;
            if (y + 1 >= ChunkHeight) continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;

            // Dead bushes on the dry sand of deserts and badlands.
            if (expanded && (column.biome == BiomeType::Desert
                             || column.biome == BiomeType::Badlands)) {
                const Block sandGround = chunk.get(localX, column.height, localZ);
                if ((sandGround == Block::Sand || sandGround == Block::RedSand)
                    && chunk.get(localX, y, localZ) == Block::Air) {
                    const float chance = column.biome == BiomeType::Badlands
                        ? 0.012f : 0.005f;
                    if (coordinateRandom(seed, worldX, worldZ, DeadBushSalt) < chance) {
                        chunk.set(localX, y, localZ, Block::DeadBush);
                    }
                }
                continue;
            }

            const Block ground = expanded && column.top == Block::Podzol
                ? Block::Podzol : Block::Grass;
            if (column.top != ground) continue;
            if (chunk.get(localX, column.height, localZ) != ground) continue;
            if (chunk.get(localX, y, localZ) != Block::Air) continue;

            const PlantDensity density = plantDensity(column.biome);

            // Flowers grow in clusters of a single kind.
            const float flowerPatch = smoothStep(0.10f, 0.45f, perlin2(
                fieldSeed(seed, FlowerPatchSalt), worldX / 13.0f, worldZ / 13.0f));
            const float flowerRoll = coordinateRandom(seed, worldX, worldZ, FlowerRollSalt);
            if (density.flowers > 0.0f && flowerRoll < density.flowers * flowerPatch * 6.0f) {
                const float kind = perlin2(fieldSeed(seed, FlowerKindSalt),
                                           worldX / 17.0f, worldZ / 17.0f);
                if (expanded) {
                    chunk.set(localX, y, localZ, flowerFor(column.biome, kind));
                } else {
                    chunk.set(localX, y, localZ,
                              kind > 0.0f ? Block::Dandelion : Block::Poppy);
                }
                continue;
            }

            // Grass grows in meadows: a slow noise decides how dense it is.
            const float meadow = smoothStep(-0.40f, 0.40f, perlin2(
                fieldSeed(seed, PlantPatchSalt), worldX / 10.0f, worldZ / 10.0f));
            const float roll = coordinateRandom(seed, worldX, worldZ, PlantSalt);
            if (roll < density.tallGrass * meadow
                && chunk.get(localX, y + 1, localZ) == Block::Air) {
                chunk.set(localX, y, localZ, Block::TallGrass);
                chunk.set(localX, y + 1, localZ, Block::TallGrassTop);
            } else if (roll < (density.tallGrass + density.shortGrass) * meadow) {
                chunk.set(localX, y, localZ, Block::ShortGrass);
            } else if (roll < (density.tallGrass + density.shortGrass
                               + density.ferns) * meadow) {
                chunk.set(localX, y, localZ, Block::Fern);
            }
        }
    }
}
"""


def patch_world_cpp(s):
    # --- plumbing: the generator version reaches every sampleColumn call ----
    s.replace(
        "Column sampleColumn(std::uint64_t seed, int worldX, int worldZ) {",
        "Column sampleColumn(std::uint64_t seed, int worldX, int worldZ,\n"
        "                    std::uint32_t generatorVersion) {",
        "sampleColumn signature")
    s.replace(
        "    ColumnGrid(std::uint64_t seed, int chunkX, int chunkZ) {",
        "    ColumnGrid(std::uint64_t seed, int chunkX, int chunkZ,\n"
        "               std::uint32_t generatorVersion) {",
        "ColumnGrid constructor")
    s.replace(
        "                    seed, chunkX * ChunkSize + localX, chunkZ * ChunkSize + localZ);",
        "                    seed, chunkX * ChunkSize + localX, chunkZ * ChunkSize + localZ,\n"
        "                    generatorVersion);",
        "ColumnGrid sampleColumn call")
    s.replace(
        "void carveSinkholes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {",
        "void carveSinkholes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                    std::uint32_t generatorVersion) {",
        "carveSinkholes signature")
    s.replace(
        "const int centerSurface = sampleColumn(seed, sinkhole.x, sinkhole.z).height;",
        "const int centerSurface = sampleColumn(seed, sinkhole.x, sinkhole.z,\n"
        "                                                   generatorVersion).height;",
        "sinkhole sampleColumn call")
    s.replace(
        "    return sampleColumn(worldSeed, worldX, worldZ).height;",
        "    return sampleColumn(worldSeed, worldX, worldZ, worldGeneratorVersion).height;",
        "terrainHeightAt")
    s.replace(
        "    const ColumnGrid grid(seed, chunk.x, chunk.z);",
        "    const ColumnGrid grid(seed, chunk.x, chunk.z, generatorVersion);",
        "generateChunkData grid")
    s.replace(
        "    carveSinkholes(chunk, seed, grid);",
        "    carveSinkholes(chunk, seed, grid, generatorVersion);",
        "generateChunkData sinkholes")
    s.replace(
        "        placePlants(chunk, seed, grid);",
        "        placePlants(chunk, seed, grid, generatorVersion);",
        "generateChunkData plants")

    # --- climate, heights and biome selection -------------------------------
    s.replace(
        "    const float plains = 22.0f + continental * 14.0f + hills * 12.0f + detail * 2.0f;",
        SAMPLE_COLUMN_CLIMATE
        + "    const float plains = 22.0f + continental * 14.0f + hills * 12.0f + detail * 2.0f;",
        "climate weights")
    s.replace("    height = lerp(height, savannaHeight, savannaWeight);\n",
              COLD_HEIGHT, "cold height")
    s.replace("        height += outcrop;\n    }\n    height += hills * 3.0f * forestWeight;",
              MESA_HEIGHT, "mesa height")
    s.replace(
        "    if (mountainWeight > 0.5f) column.biome = BiomeType::Mountains;\n"
        "    else if (desertWeight > 0.5f) column.biome = BiomeType::Desert;\n"
        "    else if (jungleWeight > 0.5f) column.biome = BiomeType::Jungle;\n"
        "    else if (savannaWeight > 0.5f) column.biome = BiomeType::Savanna;\n"
        "    else if (moisture + jitter > 0.10f) column.biome = BiomeType::Forest;\n"
        "    else column.biome = BiomeType::Plains;",
        BIOME_CHAIN, "biome selection")
    s.replace(
        "    if (column.biome == BiomeType::Desert) {\n"
        "        column.top = outcrop > 1.5f ? Block::Stone : Block::Sand;\n",
        SURFACE_CHAIN, "surface blocks")

    # --- terrain fill --------------------------------------------------------
    s.replace(
        "void generateTerrain(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                     std::uint32_t generatorVersion) {\n",
        TERRAIN_HELPERS, "terrain helpers")
    s.replace("            int dirtDepth = 3;\n", BAND_SHIFT, "band shift")
    s.replace(
        "                Block block;\n"
        "                if (column.top == Block::Sand && depth <= 4) {\n"
        "                    block = Block::Sand;\n"
        "                } else if (column.top == Block::Grass && depth == 0) {",
        TERRAIN_CHAIN, "terrain chain")

    # --- trees ---------------------------------------------------------------
    s.replace(
        "            if (kind == TreeKind::Giant) {\n"
        "                // Tall trunk under a wide, rounded, multi-layer canopy.",
        SPRUCE_AND_CHERRY, "spruce and cherry trees")
    s.replace(
        "            const int trunkHeight = 4 + static_cast<int>(trunkRoll * 3.0f);",
        "            const int trunkHeight = (kind == TreeKind::Birch ? 5 : 4)\n"
        "                + static_cast<int>(trunkRoll * 3.0f);",
        "birch trunk height")

    # --- cacti on badlands sand ---------------------------------------------
    s.replace("void placeCacti(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {",
              CACTUS_HELPER, "cactus helper")
    s.replace(
        "            if (column.biome != BiomeType::Desert || column.top != Block::Sand) continue;",
        "            if (!cactusGround(column)) continue;", "cactus ground")
    s.replace(
        "                    if (other.biome != BiomeType::Desert || other.top != Block::Sand) continue;",
        "                    if (!cactusGround(other)) continue;", "cactus neighbour ground")

    # --- colours -------------------------------------------------------------
    s.replace(
        "    case BiomeType::Savanna:   return {0.75f, 0.72f, 0.33f};\n"
        "    }\n"
        "    return {0.57f, 0.74f, 0.35f};",
        "    case BiomeType::Savanna:   return {0.75f, 0.72f, 0.33f};\n"
        "    case BiomeType::SnowyTundra: return {0.50f, 0.68f, 0.55f};\n"
        "    case BiomeType::Taiga:       return {0.53f, 0.70f, 0.48f};\n"
        "    case BiomeType::BirchForest: return {0.53f, 0.74f, 0.38f};\n"
        "    case BiomeType::Badlands:    return {0.56f, 0.51f, 0.30f};\n"
        "    case BiomeType::CherryGrove: return {0.71f, 0.86f, 0.38f};\n"
        "    }\n"
        "    return {0.57f, 0.74f, 0.35f};",
        "grass tints")
    s.replace(
        "    case BiomeType::Savanna:   return {0.68f, 0.68f, 0.20f};\n"
        "    }\n"
        "    return {0.36f, 0.78f, 0.24f};",
        "    case BiomeType::Savanna:   return {0.68f, 0.68f, 0.20f};\n"
        "    case BiomeType::SnowyTundra: return {0.38f, 0.64f, 0.42f};\n"
        "    case BiomeType::Taiga:       return {0.38f, 0.64f, 0.40f};\n"
        "    case BiomeType::BirchForest: return {0.42f, 0.74f, 0.30f};\n"
        "    case BiomeType::Badlands:    return {0.58f, 0.48f, 0.26f};\n"
        "    case BiomeType::CherryGrove: return {0.40f, 0.78f, 0.28f};\n"
        "    }\n"
        "    return {0.36f, 0.78f, 0.24f};",
        "foliage tints")

    # --- plants --------------------------------------------------------------
    s.replace_span("struct PlantDensity {",
                   "\n}\n\nvoid World::generateChunkData(",
                   PLANTS_BLOCK, "plant section")


# ---------------------------------------------------------------------------
# driver
# ---------------------------------------------------------------------------

def find_atlas_script(root, override):
    if override:
        return Path(override).resolve()
    found = []
    for candidate in sorted(root.rglob("generate_atlas.py")):
        parts = candidate.relative_to(root).parts
        if any(
            p.startswith("build")
            or p.startswith(".")
            or p == "__pycache__"
            for p in parts
        ):
            continue
        found.append(candidate)
    if not found:
        raise PatchError("generate_atlas.py not found under the project root "
                         "(use --atlas-script PATH)")
    if len(found) > 1:
        print("note: several generate_atlas.py found, using " + str(found[0]))
        for other in found[1:]:
            print("      ignored: " + str(other))
    return found[0]


def scan_other_files(src, patched):
    """Lists code outside the patched files that special-cases blocks or biomes."""
    import re
    pattern = re.compile(r"Block::(AcaciaLeaves|Cactus|DirtPath|Poppy|JungleLog|Gravel)"
                         r"|TextureTile::|BiomeType::|isPlantBlock")
    print("\nFiles that mention blocks/biomes but were NOT changed "
          "(drops, sounds, mining speed, inventory...):")
    shown = False
    for path in sorted(src.rglob("*")):
        if path.suffix not in (".cpp", ".hpp") or path in patched:
            continue
        hits = [i for i, line in enumerate(
                    path.read_text(errors="replace").splitlines(), 1)
                if pattern.search(line)]
        if hits:
            shown = True
            print(f"  {path.relative_to(src.parent)}: lines "
                  + ", ".join(map(str, hits[:8])) + (" ..." if len(hits) > 8 else ""))
    if not shown:
        print("  (none)")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."),
                        help="project root (default: current directory)")
    parser.add_argument("--atlas-script", type=Path,
                        help="path of generate_atlas.py if auto-detection fails")
    parser.add_argument("--dry-run", action="store_true",
                        help="check all patches, change nothing")
    parser.add_argument("--revert", action="store_true",
                        help="restore every file from its .before_biomes backup")
    parser.add_argument("--build-atlas", action="store_true",
                        help="run generate_atlas.py afterwards (default arguments)")
    args = parser.parse_args()

    root = args.root.resolve()
    src = root / "src"
    if not (src / "World.cpp").exists():
        sys.exit(f"error: {src / 'World.cpp'} not found - run this from the project root")

    try:
        atlas_script = find_atlas_script(root, args.atlas_script)
    except PatchError as error:
        sys.exit(f"error: {error}")

    targets = [
        (src / "Chunk.hpp", patch_chunk_hpp),
        (src / "Chunk.cpp", patch_chunk_cpp),
        (src / "TextureAtlasLayout.hpp", patch_atlas_layout),
        (src / "biomes" / "Biome.hpp", patch_biome_hpp),
        (src / "biomes" / "Biome.cpp", patch_biome_cpp),
        (src / "WorldSave.hpp", patch_worldsave_hpp),
        (src / "WorldSave.cpp", patch_worldsave_cpp),
        (src / "World.cpp", patch_world_cpp),
        (atlas_script, patch_generate_atlas),
    ]
    optional = [
        (root / "tests" / "BiomeTests.cpp", patch_biome_tests),
        (root / "tests" / "TextureAtlasTests.py", patch_atlas_tests),
    ]

    if args.revert:
        restored = 0
        for path, _fn in targets + optional:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copyfile(backup, path)
                print(f"restored {path.relative_to(root)}")
                restored += 1
        print(f"{restored} file(s) restored.")
        return

    for path, _fn in targets:
        if not path.exists():
            sys.exit(f"error: missing file {path}")
    if MARKER in (src / "biomes" / "Biome.hpp").read_text():
        sys.exit("The biome expansion is already applied (use --revert to undo it).")

    sources = []
    try:
        for path, fn in targets + [(p, f) for p, f in optional if p.exists()]:
            source = Source(path)
            fn(source)
            sources.append(source)
    except PatchError as error:
        sys.exit(f"error: {error}\nNothing was written.")

    # --- textures -------------------------------------------------------------
    texture_dir = atlas_script.parent
    biome_dir = texture_dir / "biomes"
    warnings = []
    if not biome_dir.exists():
        candidate = root / "assets" / "textures" / "biomes"
        if candidate.exists():
            print(f"note: copying {candidate} -> {biome_dir}")
            if not args.dry_run:
                shutil.copytree(candidate, biome_dir)
            biome_dir = candidate
        else:
            warnings.append(f"no 'biomes' folder next to {atlas_script.name}")
    missing = [path for _n, path, _l in NEW_TILES
               if not (biome_dir.parent / path).exists()]
    if missing:
        warnings.append("missing textures:\n    " + "\n    ".join(missing))

    print(f"\nWill modify {sum(1 for s in sources if s.changed)} files "
          f"(block atlas: {FIRST_NEW_TILE} -> {FIRST_NEW_TILE + len(NEW_TILES)} tiles, "
          f"{BLOCK_ROWS} rows):")
    for source in sources:
        print(f"  {source.path.relative_to(root)}")
    for warning in warnings:
        print("WARNING: " + warning)

    if args.dry_run:
        print("\nDry run: every anchor matched, nothing was written.")
        scan_other_files(src, {s.path for s in sources})
        return

    for source in sources:
        backup = source.path.with_name(source.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copyfile(source.path, backup)
        source.write()
    print("\nDone. Backups are next to each file as *" + BACKUP_SUFFIX)

    if args.build_atlas:
        print("\nRunning generate_atlas.py ...")
        subprocess.run([sys.executable, str(atlas_script)], check=True)

    scan_other_files(src, {s.path for s in sources})
    print("""
Next steps:
  1. python3 {atlas}      # rebuild atlas.png (now {rows} rows) - or your usual command
  2. rebuild the game and the tests
  3. the saved world 'worlds/default' is generator version 7 and keeps the OLD
     terrain on purpose; to see the new biomes start a new world
     (e.g. mv worlds/default worlds/default_old)""".format(
        atlas=atlas_script.relative_to(root), rows=BLOCK_ROWS))


if __name__ == "__main__":
    main()
