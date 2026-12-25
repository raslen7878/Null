#!/usr/bin/env python3
"""apply_biomes_v9_blocks.py - makes the new (and the v8) biome blocks playable.

Run AFTER apply_biomes_v9.py, from the project root:

    python3 tools/apply_biomes_v9_blocks.py --dry-run
    python3 tools/apply_biomes_v9_blocks.py
    python3 tools/apply_biomes_v9_blocks.py --revert

What it fixes
  * Inventory::isValidBlock only accepted blocks 1..18 plus a few others, so
    snow, podzol, spruce/birch/cherry wood, sandstone, terracotta... (v8) could
    not be broken at all. Now every solid block up to MossyCobblestone is valid:
    it can be broken, picked up, stacked, placed, shown in the UI and saved.
  * Dropped-item models are built for all of those blocks (they used to stop
    at Cactus, so a dropped snow block would have been invisible).
  * Tall plants (large fern, lilac, peony, rose bush, sunflower) lose both
    halves when one is broken, like tall grass.
  * Snowy grass drops dirt.
  * Tools: new logs count as wood, stone-like blocks as stone, with mining times.
  * Sounds: new "snow" category (Snow, SnowyGrass) and sounds for every new block
    (they were silent before).
  * Display names for all of them.
"""

import argparse
import shutil
import sys
from pathlib import Path

MARKER = "BIOME_EXPANSION_V9_BLOCKS"
PHASE1_MARKER = "BIOME_EXPANSION_V9"
BACKUP_SUFFIX = ".before_biomes_v9_blocks"

SNOW_SOUNDS = [f"{kind}/snow/snow{i}.ogg" for kind in ("break", "step") for i in range(1, 5)]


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

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


# ---------------------------------------------------------------------------
# Inventory.cpp
# ---------------------------------------------------------------------------

NAMES = [
    ("Snow", "Snow Block"), ("SnowyGrass", "Snowy Grass Block"), ("Podzol", "Podzol"),
    ("CoarseDirt", "Coarse Dirt"), ("SpruceLog", "Spruce Log"),
    ("SpruceLeaves", "Spruce Leaves"), ("BirchLog", "Birch Log"),
    ("BirchLeaves", "Birch Leaves"), ("CherryLog", "Cherry Log"),
    ("CherryLeaves", "Cherry Leaves"), ("Sandstone", "Sandstone"),
    ("RedSand", "Red Sand"), ("Terracotta", "Terracotta"),
    ("OrangeTerracotta", "Orange Terracotta"), ("YellowTerracotta", "Yellow Terracotta"),
    ("WhiteTerracotta", "White Terracotta"), ("RedTerracotta", "Red Terracotta"),
    ("BrownTerracotta", "Brown Terracotta"),
    ("LightGrayTerracotta", "Light Gray Terracotta"),
    ("MossyCobblestone", "Mossy Cobblestone"),
]


def patch_inventory(s):
    s.replace(
        "        || type == Block::Cactus;\n",
        "        || type == Block::Cactus\n"
        "        // BIOME_EXPANSION_V9_BLOCKS: Snow .. MossyCobblestone are all solid blocks\n"
        "        || (type >= Block::Snow && type <= Block::MossyCobblestone);\n",
        "isValidBlock")
    names = "".join(f'    case Block::{b}: return "{n}";\n' for b, n in NAMES)
    s.replace(
        '    case Block::Chest: return "Chest";\n    }\n    return "Unknown Item";',
        '    case Block::Chest: return "Chest";\n' + names + '    default: break;\n    }\n'
        '    return "Unknown Item";',
        "blockDisplayName")


# ---------------------------------------------------------------------------
# DroppedItems
# ---------------------------------------------------------------------------

def patch_dropped_hpp(s):
    s.replace("        static_cast<std::size_t>(Block::Cactus) + 1;",
              "        static_cast<std::size_t>(Block::MossyCobblestone) + 1;",
              "ModelCount")


def patch_dropped_cpp(s):
    s.replace("         blockId <= static_cast<int>(Block::Cactus); ++blockId) {",
              "         blockId <= static_cast<int>(Block::MossyCobblestone); ++blockId) {",
              "model loop")


# ---------------------------------------------------------------------------
# BlockInteraction.cpp
# ---------------------------------------------------------------------------

def patch_block_interaction(s):
    s.replace(
        "// Removes the plant in this cell together with the other half of a tall plant.\n",
        '''// BIOME_EXPANSION_V9_BLOCKS: every tall plant is a bottom block with its top at +1.
bool isTallPlantBottom(Block block) {
    return block == Block::TallGrass || block == Block::LargeFern
        || block == Block::Lilac || block == Block::Peony
        || block == Block::RoseBush || block == Block::Sunflower;
}

bool isTallPlantTop(Block block) {
    return block == Block::TallGrassTop || block == Block::LargeFernTop
        || block == Block::LilacTop || block == Block::PeonyTop
        || block == Block::RoseBushTop || block == Block::SunflowerTop;
}

// Removes the plant in this cell together with the other half of a tall plant.
''', "clearPlantCell comment")
    s.replace(
        "    if (block == Block::TallGrass) clearPlantCell(world, x, y + 1, z);\n"
        "    else if (block == Block::TallGrassTop) clearPlantCell(world, x, y - 1, z);\n",
        '''    Block other = Block::Air;
    if (isTallPlantBottom(block)) {
        if (world.tryGetBlockAtWorld(x, y + 1, z, other)
            && other == static_cast<Block>(static_cast<unsigned char>(block) + 1U)) {
            clearPlantCell(world, x, y + 1, z);
        }
    } else if (isTallPlantTop(block)) {
        if (world.tryGetBlockAtWorld(x, y - 1, z, other)
            && other == static_cast<Block>(static_cast<unsigned char>(block) - 1U)) {
            clearPlantCell(world, x, y - 1, z);
        }
    }
''', "tall plant clearing")
    s.replace(
        "    const Block dropped = actual == Block::Stone ? Block::Cobblestone\n"
        "        : actual == Block::DirtPath ? Block::Dirt\n",
        "    const Block dropped = actual == Block::Stone ? Block::Cobblestone\n"
        "        : actual == Block::DirtPath ? Block::Dirt\n"
        "        : actual == Block::SnowyGrass ? Block::Dirt\n",
        "drop mapping")


# ---------------------------------------------------------------------------
# Tools.cpp
# ---------------------------------------------------------------------------

def patch_tools(s):
    s.replace(
        "        || block == Block::Furnace || block == Block::LitFurnace) {\n"
        "        return BlockCategory::Stone;",
        "        || block == Block::Furnace || block == Block::LitFurnace\n"
        "        // BIOME_EXPANSION_V9_BLOCKS\n"
        "        || block == Block::MossyCobblestone || block == Block::Sandstone\n"
        "        || (block >= Block::Terracotta && block <= Block::LightGrayTerracotta)) {\n"
        "        return BlockCategory::Stone;",
        "stone category")
    s.replace(
        "        || block == Block::AcaciaLog || block == Block::Chest) {\n"
        "        return BlockCategory::Wood;",
        "        || block == Block::AcaciaLog || block == Block::Chest\n"
        "        || block == Block::SpruceLog || block == Block::BirchLog\n"
        "        || block == Block::CherryLog) {\n"
        "        return BlockCategory::Wood;",
        "wood category")
    s.replace(
        "    } else if (block == Block::Gravel) {\n        duration = 0.3f;\n",
        "    } else if (block == Block::Gravel) {\n        duration = 0.3f;\n"
        "    } else if (block == Block::MossyCobblestone) {\n        duration = 1.0f;\n"
        "    } else if (block == Block::Sandstone) {\n        duration = 0.8f;\n"
        "    } else if (block >= Block::Terracotta && block <= Block::LightGrayTerracotta) {\n"
        "        duration = 0.9f;\n"
        "    } else if (block == Block::Snow) {\n        duration = 0.2f;\n",
        "mining durations")
    s.replace(
        "               || block == Block::AcaciaLog\n               || block == Block::CraftingTable",
        "               || block == Block::AcaciaLog\n"
        "               || block == Block::SpruceLog || block == Block::BirchLog\n"
        "               || block == Block::CherryLog\n"
        "               || block == Block::CraftingTable",
        "log mining duration")


# ---------------------------------------------------------------------------
# SoundManager
# ---------------------------------------------------------------------------

def patch_sound_hpp(s):
    s.replace("    Wood,\n    Count\n};", "    Wood,\n    Snow,   // BIOME_EXPANSION_V9_BLOCKS\n    Count\n};",
              "SoundCategory")


def patch_sound_cpp(s):
    s.replace('    case SoundCategory::Wood: return "wood";\n',
              '    case SoundCategory::Wood: return "wood";\n'
              '    case SoundCategory::Snow: return "snow/snow";   // <dir>/snow/snowN.ogg\n',
              "categoryName")
    s.replace(
        'const char* eventDirectory(SoundEvent event) {\n'
        '    return event == SoundEvent::Break ? "dig" : "step";\n}\n',
        'const char* eventDirectory(SoundEvent event) {\n'
        '    return event == SoundEvent::Break ? "dig" : "step";\n}\n\n'
        '// Snow breaking sounds live in audio/break/snow, not in audio/dig.\n'
        'std::filesystem::path sampleDirectory(const std::filesystem::path& audioDirectory,\n'
        '                                      SoundEvent event, SoundCategory category) {\n'
        '    if (category == SoundCategory::Snow) {\n'
        '        return audioDirectory / (event == SoundEvent::Break ? "break" : "step");\n'
        '    }\n'
        '    return audioDirectory / eventDirectory(event);\n}\n',
        "eventDirectory")
    s.replace(
        "int variantCount(SoundEvent event, SoundCategory category) {\n",
        "int variantCount(SoundEvent event, SoundCategory category) {\n"
        "    if (category == SoundCategory::Snow) return 4;\n",
        "variantCount")
    s.replace(
        "                audioDirectory / eventDirectory(event), categoryName(category))",
        "                sampleDirectory(audioDirectory, event, category), categoryName(category))",
        "loadSamples directory")
    s.replace("    case Block::AcaciaLeaves:\n        category = SoundCategory::Grass;",
              "    case Block::AcaciaLeaves:\n"
              "    case Block::CoarseDirt:\n    case Block::Podzol:\n"
              "    case Block::SpruceLeaves:\n    case Block::BirchLeaves:\n"
              "    case Block::CherryLeaves:\n"
              "        category = SoundCategory::Grass;", "grass sounds")
    s.replace("    case Block::Glass:\n        category = SoundCategory::Stone;",
              "    case Block::Glass:\n"
              "    case Block::MossyCobblestone:\n    case Block::Sandstone:\n"
              "    case Block::Terracotta:\n    case Block::OrangeTerracotta:\n"
              "    case Block::YellowTerracotta:\n    case Block::WhiteTerracotta:\n"
              "    case Block::RedTerracotta:\n    case Block::BrownTerracotta:\n"
              "    case Block::LightGrayTerracotta:\n"
              "        category = SoundCategory::Stone;", "stone sounds")
    s.replace("    case Block::Sand:\n        category = SoundCategory::Sand;",
              "    case Block::Sand:\n    case Block::RedSand:\n        category = SoundCategory::Sand;",
              "sand sounds")
    s.replace("    case Block::Chest:\n        category = SoundCategory::Wood;",
              "    case Block::Chest:\n"
              "    case Block::SpruceLog:\n    case Block::BirchLog:\n    case Block::CherryLog:\n"
              "        category = SoundCategory::Wood;", "wood sounds")
    s.replace("    case Block::Air:\n        return false;\n    }\n    return false;",
              "    case Block::Snow:\n    case Block::SnowyGrass:\n"
              "        category = SoundCategory::Snow;\n        return true;\n"
              "    case Block::Air:\n        return false;\n    default:\n        break;\n    }\n"
              "    return false;", "snow sounds")


# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    src = root / "src"

    targets = [
        (src / "Inventory.cpp", patch_inventory),
        (src / "DroppedItems.hpp", patch_dropped_hpp),
        (src / "DroppedItems.cpp", patch_dropped_cpp),
        (src / "BlockInteraction.cpp", patch_block_interaction),
        (src / "Tools.cpp", patch_tools),
        (src / "SoundManager.hpp", patch_sound_hpp),
        (src / "SoundManager.cpp", patch_sound_cpp),
    ]

    if args.revert:
        count = 0
        for path, _fn in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print(f"restored {path.relative_to(root)}")
                count += 1
        print(f"{count} file(s) restored.")
        return 0

    try:
        chunk = (src / "Chunk.hpp").read_text(encoding="utf-8")
        if PHASE1_MARKER not in chunk or "MossyCobblestone" not in chunk:
            raise PatchError("run apply_biomes_v9.py first (the new blocks do not exist yet)")
        if MARKER in (src / "Inventory.cpp").read_text(encoding="utf-8"):
            print(f"{MARKER} is already applied - nothing to do.")
            return 0
        patches = []
        for path, fn in targets:
            patch = Patch(path)
            fn(patch)
            patches.append(patch)
    except PatchError as error:
        print(f"ERROR: {error}\nNothing was written.")
        return 1

    audio = root / "assets" / "audio"
    missing = [p for p in SNOW_SOUNDS if not (audio / p).exists()]
    if missing:
        print("warning: snow sound files not found (the game will just stay silent for snow):")
        for p in missing:
            print("   " + str(audio / p))

    if args.dry_run:
        for patch in patches:
            print(f"ok (dry run): {patch.path.name}")
        print("\nAll patches apply cleanly. Nothing was written.")
        return 0

    for patch in patches:
        patch.write()
        print(f"patched {patch.path.relative_to(root)}")
    print(f"\nDone. Backups end in {BACKUP_SUFFIX}. Rebuild the game.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
