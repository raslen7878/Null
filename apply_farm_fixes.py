#!/usr/bin/env python3
"""Farming fixes: farmland trampling, beetroot harvest, bone meal / growth limit on beetroot.

Run from the project root:  python3 apply_farm_fixes.py          (apply)
                            python3 apply_farm_fixes.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

MARK = "FARM_FIXES"
SUFFIX = ".before_farm_fixes"
CPP, HPP, MAIN = "src/BlockInteraction.cpp", "src/BlockInteraction.hpp", "src/main.cpp"

# (file, old text, new text)
EDITS = [
    (HPP,
     "void updateFarming(World& world,",
     "// FARM_FIXES: landing on farmland can turn it back into dirt.\n"
     "bool trampleFarmland(World& world, DroppedItems& droppedItems, Vec3 feet, float fallDistance);\n"
     "void updateFarming(World& world,"),
    (CPP,
     "    if (isPotatoCrop(crop)) return CraftItem::Potato;\n    return CraftItem::None;\n",
     "    if (isPotatoCrop(crop)) return CraftItem::Potato;\n"
     "    if (crop >= Block::BeetrootStage0 && crop <= Block::BeetrootStage3)\n"
     "        return CraftItem::Beetroot;   // FARM_FIXES\n"
     "    return CraftItem::None;\n"),
    (CPP,
     "    if (stage < 0) return 0;\n    if (isWheatCrop(crop)) {\n",
     "    if (stage < 0) return 0;\n"
     "    if (crop >= Block::BeetrootStage0 && crop <= Block::BeetrootStage3) {   // FARM_FIXES\n"
     "        if (stage < 3) return 0;   // no beetroot seeds item yet\n"
     "        return droppedItems.spawnCraftStack(CraftItem::Beetroot, 1, position) ? 1 : -1;\n"
     "    }\n"
     "    if (isWheatCrop(crop)) {\n"),
    (CPP,
     "        if (stage < 0 || stage >= 7) return false;\n        const int growth = 2 +",
     "        const int maxStage = (hit.blockType >= Block::BeetrootStage0\n"
     "            && hit.blockType <= Block::BeetrootStage3) ? 3 : 7;   // FARM_FIXES\n"
     "        if (stage < 0 || stage >= maxStage) return false;\n"
     "        const int growth = 2 +"),
    (CPP,
     "                    || cropGrowthStage(crop) >= 7) {\n",
     "                    || cropGrowthStage(crop) >= ((crop >= Block::BeetrootStage0\n"
     "                        && crop <= Block::BeetrootStage3) ? 3 : 7)) {   // FARM_FIXES\n"),
    (CPP,
     "bool useFarmingItem(World& world,",
     "// FARM_FIXES: like Minecraft, the chance is (fall distance - 0.5).\n"
     "bool trampleFarmland(World& world, DroppedItems& droppedItems, Vec3 feet, float fallDistance) {\n"
     "    const int x = static_cast<int>(std::floor(feet.x));\n"
     "    const int y = static_cast<int>(std::floor(feet.y - 0.2f));\n"
     "    const int z = static_cast<int>(std::floor(feet.z));\n"
     "    Block soil = Block::Air;\n"
     "    if (!world.tryGetBlockAtWorld(x, y, z, soil) || !isFarmlandBlock(soil)) return false;\n"
     "    if (static_cast<float>(randomInt(0, 999)) >= (fallDistance - 0.5f) * 1000.0f) return false;\n"
     "    Block crop = Block::Air;\n"
     "    if (world.tryGetBlockAtWorld(x, y + 1, z, crop) && isCropBlock(crop)) {\n"
     "        dropCrop(droppedItems, crop, {static_cast<float>(x) + 0.5f,\n"
     "                 static_cast<float>(y) + 1.2f, static_cast<float>(z) + 0.5f});\n"
     "        world.setBlockAtWorld(x, y + 1, z, Block::Air);\n"
     "    }\n"
     "    return world.setBlockAtWorld(x, y, z, Block::Dirt);\n"
     "}\n\n"
     "bool useFarmingItem(World& world,"),
    (MAIN,
     "            // JUMP_BOOST: every level absorbs one block of the fall",
     "            if (landingDistance > 0.5f && !player.inWater()) {   // FARM_FIXES\n"
     "                trampleFarmland(world, droppedItems, player.position(), landingDistance);\n"
     "            }\n"
     "            // JUMP_BOOST: every level absorbs one block of the fall"),
]


def main():
    files = [Path(p) for p in (CPP, HPP, MAIN)]
    missing = [str(p) for p in files if not p.is_file()]
    if missing:
        sys.exit("Run from the project root. Missing: " + ", ".join(missing))

    if "--undo" in sys.argv:
        for path in files:
            backup = Path(str(path) + SUFFIX)
            if backup.is_file():
                shutil.move(backup, path)
                path.touch()
                print("restored", path)
        return

    text = {str(p): p.read_text(encoding="utf-8") for p in files}
    if any(MARK in t for t in text.values()):
        sys.exit("Already applied.")
    for name, old, new in EDITS:
        count = text[name].count(old)
        if count != 1:
            sys.exit(f"{name}: expected 1 match, found {count}: {old!r}\nNothing was changed.")
        text[name] = text[name].replace(old, new)
    for path in files:
        shutil.copy2(path, str(path) + SUFFIX)
        path.write_text(text[str(path)], encoding="utf-8")
        print("patched", path)


if __name__ == "__main__":
    main()
