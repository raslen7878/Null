#!/usr/bin/env python3
"""Beetroot seeds: new item, planting, harvest drops, icons, composting.

Needs apply_farm_fixes.py first, and these textures:
    assets/textures/items/beetroot.png
    assets/textures/items/beetroot_seeds.png

Run from the project root:  python3 apply_beetroot_seeds.py          (apply)
                            python3 apply_beetroot_seeds.py --undo   (restore)
Then:                       python3 assets/textures/generate_atlas.py   and rebuild.
"""
import shutil
import sys
from pathlib import Path

MARK = "BEETROOT_SEEDS"
SUFFIX = ".before_beetroot_seeds"
INV_H, INV_C = "src/Inventory.hpp", "src/Inventory.cpp"
BLOCK = "src/BlockInteraction.cpp"
DROPS, UI = "src/DroppedItems.cpp", "src/InventoryUI.cpp"
LAYOUT = "src/TextureAtlasLayout.hpp"
ATLAS = "assets/textures/generate_atlas.py"
TEXTURES = ("assets/textures/items/beetroot.png",
            "assets/textures/items/beetroot_seeds.png")

# (file, old text, new text)
EDITS = [
    (INV_H, "    Beetroot = 208,\n    Count = 209\n",
     "    Beetroot = 208,\n    BeetrootSeeds = 209,   // BEETROOT_SEEDS\n    Count = 210\n"),
    (INV_C, "    case CraftItem::Beetroot: return \"Beetroot\";",
     "    case CraftItem::BeetrootSeeds: return \"Beetroot Seeds\";   // BEETROOT_SEEDS\n"
     "    case CraftItem::Beetroot: return \"Beetroot\";"),
    (BLOCK, "        case CraftItem::WheatSeeds:\n        case CraftItem::DriedKelp:\n",
     "        case CraftItem::BeetrootSeeds:   // BEETROOT_SEEDS\n"
     "        case CraftItem::WheatSeeds:\n        case CraftItem::DriedKelp:\n"),
    (BLOCK, "        || item == CraftItem::Potato || item == CraftItem::SweetBerries;",
     "        || item == CraftItem::Potato || item == CraftItem::SweetBerries\n"
     "        || item == CraftItem::BeetrootSeeds;   // BEETROOT_SEEDS"),
    (BLOCK, "    if (item == CraftItem::SweetBerries) return Block::SweetBerryBush0;\n",
     "    if (item == CraftItem::SweetBerries) return Block::SweetBerryBush0;\n"
     "    if (item == CraftItem::BeetrootSeeds) return Block::BeetrootStage0;   // BEETROOT_SEEDS\n"),
    # harvest: immature = 1 seed, mature = 1 beetroot + 1..4 seeds
    (BLOCK,
     "        if (stage < 3) return 0;   // no beetroot seeds item yet\n"
     "        return droppedItems.spawnCraftStack(CraftItem::Beetroot, 1, position) ? 1 : -1;\n",
     "        if (stage < 3) {   // BEETROOT_SEEDS\n"
     "            return droppedItems.spawnCraftStack(CraftItem::BeetrootSeeds, 1, position) ? 1 : -1;\n"
     "        }\n"
     "        if (!droppedItems.spawnCraftStack(CraftItem::Beetroot, 1, position)) return -1;\n"
     "        if (droppedItems.spawnCraftStack(CraftItem::BeetrootSeeds, randomInt(1, 4), position)) {\n"
     "            return 2;\n"
     "        }\n"
     "        droppedItems.removeLast();\n"
     "        return -1;\n"),
    # not vanilla: a small chance from grass, because no farm in the world grows beetroot yet
    (BLOCK, "        if (actual == Block::Kelp || actual == Block::KelpPlant) {\n",
     "        if ((actual == Block::ShortGrass || actual == Block::TallGrass\n"
     "             || actual == Block::TallGrassTop)\n"
     "            && randomDrop(40)) {   // BEETROOT_SEEDS\n"
     "            droppedItems.spawnCraftStack(\n"
     "                CraftItem::BeetrootSeeds, 1,\n"
     "                {static_cast<float>(hit.block.x) + 0.5f,\n"
     "                 static_cast<float>(hit.block.y) + 0.5f,\n"
     "                 static_cast<float>(hit.block.z) + 0.5f});\n"
     "        }\n"
     "        if (actual == Block::Kelp || actual == Block::KelpPlant) {\n"),
    (DROPS, "    case CraftItem::WheatSeeds: return static_cast<int>(UiTextureTile::WheatSeeds);\n",
     "    case CraftItem::WheatSeeds: return static_cast<int>(UiTextureTile::WheatSeeds);\n"
     "    case CraftItem::Beetroot: return 311;        // BEETROOT_SEEDS\n"
     "    case CraftItem::BeetrootSeeds: return 312;\n"),
    (UI, "    // Small items with square icons.\n",
     "    if (item == CraftItem::Beetroot || item == CraftItem::BeetrootSeeds) {   // BEETROOT_SEEDS\n"
     "        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(\n"
     "            item == CraftItem::Beetroot ? 311 : 312);\n"
     "        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n"
     "                r.u0, r.vTop, r.u1, r.vBottom);\n"
     "        return;\n"
     "    }\n"
     "    // Small items with square icons.\n"),
    (LAYOUT, "constexpr int UiRows = 52;", "constexpr int UiRows = 53;   // BEETROOT_SEEDS"),
    (ATLAS, "UI_ROWS = 52", "UI_ROWS = 53  # BEETROOT_SEEDS; was 52"),
    (ATLAS, "    (310, \"entity/ender_pearl/ender_pearl.png\"",
     "    (311, \"items/beetroot.png\", \"Beetroot\"),   # BEETROOT_SEEDS\n"
     "    (312, \"items/beetroot_seeds.png\", \"Beetroot seeds\"),\n"
     "    (310, \"entity/ender_pearl/ender_pearl.png\""),
]


def main():
    names = sorted({name for name, _, _ in EDITS})
    missing = [name for name in names if not Path(name).is_file()]
    if missing:
        sys.exit("Run from the project root. Missing: " + ", ".join(missing))

    if "--undo" in sys.argv:
        for name in names:
            backup = Path(name + SUFFIX)
            if backup.is_file():
                shutil.move(backup, name)
                Path(name).touch()
                print("restored", name)
        return

    absent = [t for t in TEXTURES if not Path(t).is_file()]
    if absent:
        sys.exit("Put these textures first: " + ", ".join(absent))
    text = {name: Path(name).read_text(encoding="utf-8") for name in names}
    if any(MARK in t for t in text.values()):
        sys.exit("Already applied.")
    for name, old, new in EDITS:
        count = text[name].count(old)
        if count != 1:
            sys.exit(f"{name}: expected 1 match, found {count}: {old!r}\nNothing was changed.")
        text[name] = text[name].replace(old, new)
    for name in names:
        shutil.copy2(name, name + SUFFIX)
        Path(name).write_text(text[name], encoding="utf-8")
        print("patched", name)
    print("Now run: python3 assets/textures/generate_atlas.py  then rebuild.")


if __name__ == "__main__":
    main()
