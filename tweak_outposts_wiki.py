#!/usr/bin/env python3
"""tweak_outposts_wiki.py  (OUTPOSTS_WIKI) - the outposts follow the Minecraft wiki (Java Edition).

  * biomes: plains, desert, savanna, snowy plains, taiga, meadow, cherry grove + grove, snowy slopes,
    jagged peaks, frozen peaks and stony peaks. Sunflower plains, snowy taiga and savanna plateau
    are gone (the wiki lists the first two for Bedrock only; the plateau is not listed at all).
  * rarity: "every several hundred to a couple of thousand blocks": one site per 512 x 512 blocks
    with a 50% chance (it was 256 x 256 with 55%), before the biome and ground checks
  * the peaks are steep, so they accept twice the height difference under the structure
  * every site now knows where its watchtower is (the middle of its top floor, at the chest):
    that is where the pillagers of the outpost live (see apply_outpost_pillagers.py)

Run after apply_structures_v1.py, with the NEW src/StructureData.* (python3 tools/convert_structures.py
first: it now writes the tower position).             python3 tweak_outposts_wiki.py
Backup: src/World.cpp.before_outposts_wiki     Undo: python3 tweak_outposts_wiki.py --undo
Use a NEW world afterwards: the sites moved.
"""
import re
import shutil
import sys
from pathlib import Path

TAG = "OUTPOSTS_WIKI"
ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent
WORLD = ROOT / "src" / "World.cpp"
BACKUP = WORLD.with_name("World.cpp.before_outposts_wiki")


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
if "STRUCTURES_V1: desert wells" not in text:
    fail("run apply_structures_v1.py first.")
header = (ROOT / "src" / "StructureData.hpp")
if not header.is_file() or "anchorX" not in header.read_text(encoding="utf-8"):
    fail("src/StructureData.hpp has no tower position: run  python3 tools/convert_structures.py  "
         "(the new version) first.")

# ---- the site knows its tower
text = replace_once(
    text,
    "    int minZ{0};\n    int y0{0};\n};",
    "    int minZ{0};\n    int y0{0};\n"
    "    int anchorX{0}; // OUTPOSTS_WIKI: the middle of the watchtower, at its top floor (the chest)\n"
    "    int anchorY{0};\n"
    "    int anchorZ{0};\n};",
    "StructureSite")

# ---- biomes
start = text.index("bool structureBiomeAllowed(const char* kind, BiomeType biome) {")
end = text.index("struct StructureSite {")
text = text[:start] + '''bool isMountainBiome(BiomeType biome) { // OUTPOSTS_WIKI
    return biome == BiomeType::Grove || biome == BiomeType::SnowySlopes ||
           biome == BiomeType::JaggedPeaks || biome == BiomeType::FrozenPeaks ||
           biome == BiomeType::StonyPeaks;
}

bool structureBiomeAllowed(const char* kind, BiomeType biome) {
    if (std::strcmp(kind, "desert_well") == 0)
        return biome == BiomeType::Desert;
    switch (biome) { // pillager outpost: the Java Edition list of the wiki (OUTPOSTS_WIKI)
    case BiomeType::Plains:
    case BiomeType::Desert:
    case BiomeType::Savanna:
    case BiomeType::SnowyPlains:
    case BiomeType::Taiga:
    case BiomeType::Meadow:
    case BiomeType::CherryGrove:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
    case BiomeType::JaggedPeaks:
    case BiomeType::FrozenPeaks:
    case BiomeType::StonyPeaks:
        return true;
    default:
        return false;
    }
}

''' + text[end:]

# ---- steep ground on the peaks
text = replace_once(
    text, "    int centerHeight = 0;\n",
    "    int centerHeight = 0;\n    BiomeType centerBiome = BiomeType::Plains;\n", "centerBiome")
text = replace_once(
    text,
    "        if (i == 4)\n            centerHeight = column.height;\n    }\n"
    "    if (highest - lowest > rule.maxSpread)\n        return false;\n",
    "        if (i == 4) {\n            centerHeight = column.height;\n            centerBiome = column.biome;\n        }\n    }\n"
    "    // OUTPOSTS_WIKI: the peaks are steep, so twice the height difference is accepted there\n"
    "    if (highest - lowest > rule.maxSpread * (isMountainBiome(centerBiome) ? 2 : 1))\n        return false;\n",
    "spread")

# ---- the tower position of the site
text = replace_once(
    text,
    "    site.y0 = centerHeight + 1 - variant.embed;\n",
    "    site.y0 = centerHeight + 1 - variant.embed;\n"
    "    int turnedAnchorX = 0; // OUTPOSTS_WIKI: where the watchtower stands after the turn\n"
    "    int turnedAnchorZ = 0;\n"
    "    structures::toTurned(variant, turn, variant.anchorX, variant.anchorZ, turnedAnchorX, turnedAnchorZ);\n"
    "    site.anchorX = minX + turnedAnchorX;\n"
    "    site.anchorZ = minZ + turnedAnchorZ;\n"
    "    site.anchorY = site.y0 + variant.anchorY;\n",
    "anchor")

# ---- rarity
text, count = re.subn(
    r'\{"pillager_outpost", 6201, 256, 48, 0\.55f, 160, \d+, 48\},[^\n]*',
    '{"pillager_outpost", 6201, 512, 48, 0.5f, 160, 7, 48}, // OUTPOSTS_WIKI: one per 512 x 512, 50%',
    text)
if count != 1:
    fail("the pillager_outpost rule line was not found exactly once (was World.cpp edited by hand?)")

shutil.copy2(WORLD, BACKUP)
WORLD.write_text(text, encoding="utf-8")
print("patched src/World.cpp")
print("Make a NEW world: the outposts are in other places now. Then:  python3 apply_outpost_pillagers.py")
