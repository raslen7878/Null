#!/usr/bin/env python3
"""apply_structures_pack2.py  (STRUCTURES_PACK2) - ruined portals, shipwrecks, ocean ruins and igloos.

New kinds (their blocks come from src/StructureData.* made by tools/convert_structures.py):
  ruined_portal         every land biome (not oceans / rivers / mushroom fields), 13 pieces (giant ones ~5%)
  shipwreck             all oceans, on the sea floor, flooded inside (20 pieces)
  shipwreck_beached     beaches and snowy beaches (the same ships, not the upside-down ones)
  underwater_ruin_warm  warm / lukewarm oceans (sandstone ruins)
  underwater_ruin_cold  the other oceans, frozen ones included (brick / cracked / mossy ruins)
  igloo                 snowy plains, snowy taiga, snowy slopes; half of them have the lab below

How often (one site per cell, chance per cell; change the numbers in StructureRules if you like):
  ruined portal 384 x 384 blocks 55%, shipwreck 384 55%, beached ship 512 40%, ocean ruins 320 55%,
  igloo 512 40%. Before the biome and ground checks, so they are rarer in practice.

What else it fixes: the "is the ground above the sea" test used the logical sea level against heights that
include the world depth, so it never refused anything (the biome check was the only guard). It now uses
SeaY, and structures on the sea floor use the opposite test.

Run (from the project root) after apply_structures_v1.py and tweak_outposts_wiki.py, and after
python3 tools/convert_structures.py:               python3 apply_structures_pack2.py
Backup src/World.cpp.before_structures_pack2     Undo: python3 apply_structures_pack2.py --undo
Use a NEW world (or unexplored land): the old chunks keep what they had.
"""
import re
import shutil
import sys
from pathlib import Path

TAG = "STRUCTURES_PACK2"
ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent
WORLD = ROOT / "src" / "World.cpp"
BACKUP = WORLD.with_name("World.cpp.before_structures_pack2")


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        fail(f"[{label}] expected exactly 1 match, found {text.count(old)}. Nothing was written.")
    return text.replace(old, new)


if "--undo" in sys.argv:
    if BACKUP.exists():
        shutil.copy2(BACKUP, WORLD)
        BACKUP.unlink()
        print("restored src/World.cpp")
    else:
        print("no backup found")
    sys.exit(0)

text = WORLD.read_text(encoding="utf-8")
if TAG in text:
    print("Already applied.")
    sys.exit(0)
if "OUTPOSTS_WIKI" not in text:
    fail("run apply_structures_v1.py and tweak_outposts_wiki.py first.")
data = (ROOT / "src" / "StructureData.cpp")
if not data.is_file() or "kRuinedPortal" not in data.read_text(encoding="utf-8"):
    fail("src/StructureData.cpp has no ruined portals yet: run  python3 tools/convert_structures.py  "
         "(the new version) first.")

# ---- the rules
rules = '''    {"ruined_portal", 6301, 384, 24, 0.55f, 80, 4, 24},        // STRUCTURES_PACK2
    {"shipwreck", 6401, 384, 24, 0.55f, 96, 3, 32},             // on the sea floor
    {"shipwreck_beached", 6411, 512, 24, 0.40f, 96, 3, 32},     // on beaches
    {"underwater_ruin_warm", 6501, 320, 24, 0.55f, 96, 2, 24},  // on the sea floor
    {"underwater_ruin_cold", 6511, 320, 24, 0.55f, 96, 2, 24},  // on the sea floor
    {"igloo", 6601, 512, 16, 0.40f, 64, 3, 16},'''
match = re.search(r"(constexpr StructureRule StructureRules\[\] = \{.*?)(\n\};)", text, re.S)
if not match:
    fail("the StructureRules table was not found")
text = text[:match.end(1)] + "\n" + rules + text[match.end(1):]

# ---- the biomes
helpers = '''// STRUCTURES_PACK2: the water biomes the new structures care about
bool isOceanBiome(BiomeType biome) {
    return biome == BiomeType::Ocean || biome == BiomeType::ColdOcean ||
           biome == BiomeType::LukewarmOcean || biome == BiomeType::WarmOcean ||
           biome == BiomeType::DeepOcean || biome == BiomeType::DeepColdOcean ||
           biome == BiomeType::DeepLukewarmOcean || biome == BiomeType::FrozenOcean ||
           biome == BiomeType::DeepFrozenOcean;
}

bool structureIsUnderwater(const char* kind) {
    return std::strcmp(kind, "shipwreck") == 0 || std::strncmp(kind, "underwater_ruin", 15) == 0;
}

'''
text = replace_once(text, "bool structureBiomeAllowed(const char* kind, BiomeType biome) {\n",
                    helpers + "bool structureBiomeAllowed(const char* kind, BiomeType biome) {\n", "helpers")
text = replace_once(
    text,
    '    if (std::strcmp(kind, "desert_well") == 0)\n        return biome == BiomeType::Desert;\n',
    '    if (std::strcmp(kind, "desert_well") == 0)\n        return biome == BiomeType::Desert;\n'
    '''    if (std::strcmp(kind, "ruined_portal") == 0) { // STRUCTURES_PACK2
        return !isOceanBiome(biome) && biome != BiomeType::River && biome != BiomeType::FrozenRiver &&
               biome != BiomeType::MushroomFields;
    }
    if (std::strcmp(kind, "shipwreck") == 0)
        return isOceanBiome(biome);
    if (std::strcmp(kind, "shipwreck_beached") == 0)
        return biome == BiomeType::Beach || biome == BiomeType::SnowyBeach;
    if (std::strcmp(kind, "underwater_ruin_warm") == 0) {
        return biome == BiomeType::WarmOcean || biome == BiomeType::LukewarmOcean ||
               biome == BiomeType::DeepLukewarmOcean;
    }
    if (std::strcmp(kind, "underwater_ruin_cold") == 0) {
        return biome == BiomeType::Ocean || biome == BiomeType::ColdOcean ||
               biome == BiomeType::DeepOcean || biome == BiomeType::DeepColdOcean ||
               biome == BiomeType::FrozenOcean || biome == BiomeType::DeepFrozenOcean;
    }
    if (std::strcmp(kind, "igloo") == 0) {
        return biome == BiomeType::SnowyPlains || biome == BiomeType::SnowyTaiga ||
               biome == BiomeType::SnowySlopes;
    }
''',
    "biomes")

# ---- the site knows whether it is on the sea floor
text = replace_once(text, "    int anchorZ{0};\n};",
                    "    int anchorZ{0};\n    bool underwater{false}; // STRUCTURES_PACK2: on the sea floor, its flooded air stops at the surface\n};",
                    "StructureSite")
text = replace_once(
    text,
    "        if (!structureBiomeAllowed(rule.kind, column.biome) || column.river >= 0.05f ||\n"
    "            column.height <= SeaLevel + 1) {\n            return false;\n        }\n",
    "        // STRUCTURES_PACK2: land structures need ground above the sea (SeaY: heights include the depth),\n"
    "        // structures of the sea floor need water above it\n"
    "        const bool underwater = structureIsUnderwater(rule.kind);\n"
    "        const int lowestLand = std::strcmp(rule.kind, \"shipwreck_beached\") == 0 ? SeaY : SeaY + 1;\n"
    "        if (!structureBiomeAllowed(rule.kind, column.biome) || (!underwater && column.river >= 0.05f) ||\n"
    "            (underwater ? column.height >= SeaY - 2 : column.height <= lowestLand)) {\n"
    "            return false;\n        }\n",
    "ground test")
text = replace_once(text, "    site.anchorY = site.y0 + variant.anchorY;\n",
                    "    site.anchorY = site.y0 + variant.anchorY;\n    site.underwater = structureIsUnderwater(rule.kind);\n",
                    "underwater flag")

# ---- stamping: no water above the sea surface
text = replace_once(
    text,
    "                const int y = site.y0 + layer;\n                if (y >= 1 && y < ChunkHeight)\n                    chunk.set(localX, y, localZ, block);\n",
    "                const int y = site.y0 + layer;\n"
    "                if (site.underwater && block == Block::Water && y > SeaY)\n"
    "                    continue; // STRUCTURES_PACK2: a flooded room stops at the sea surface\n"
    "                if (y >= 1 && y < ChunkHeight)\n                    chunk.set(localX, y, localZ, block);\n",
    "stamp")

shutil.copy2(WORLD, BACKUP)
WORLD.write_text(text, encoding="utf-8")
print("patched src/World.cpp")
print("Rebuild and make a NEW world. To walk to them: apply_structure_teleport_more.py (Shift+F10).")
