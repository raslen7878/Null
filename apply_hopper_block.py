#!/usr/bin/env python3
"""HOPPER_BLOCK (patch 1 of 3): the hopper as a block and an item. No storage / UI / transfer yet.

  * Chunk.hpp / Chunk.cpp / redstone/BlockStates.hpp : 5 block states (facing: down, N, E, S, W)
    appended after PistonHeadStateLast, 3 block tiles (594..596), the funnel mesh, and every
    "this block is not a full cube" list the brewing stand is already in
  * TextureAtlasLayout.hpp / assets/textures/generate_atlas.py : BlockRows 99 -> 100
  * TextureAtlas.hpp/.cpp : block tiles hopper_outside / hopper_inside / hopper_top (blocks/) and
    the item icon items/hopper.png (UI tile after DiamondSpear)
  * Inventory.hpp/.cpp, Crafting.hpp/.cpp : CraftItem::Hopper, recipe = 5 iron ingots + 1 chest
    (I.I / ICI / .I.)
  * BlockInteraction.cpp : placing (facing down for now) and dropping the item when broken
  * DroppedItems.cpp, HandRenderer.hpp, InventoryUI.cpp : the icon
  * World.cpp, ShapedNeighbours.hpp : not a full cube
  * main.cpp : breaking a hopper releases its (future) contents; placing sound

Run from the project root, AFTER apply_spears.py:   python3 apply_hopper_block.py [--root DIR]
All-or-nothing: every anchor is checked first. Backups: <file>.before_hopper_block.
"""
import argparse
import pathlib
import re
import shutil
import sys

TAG = "HOPPER_BLOCK"
EDITS = {}      # file name -> list of callables(text) -> text


def fail(message):
    raise SystemExit("apply_hopper_block.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


# ===================================================================== BlockStates.hpp
edit("BlockStates.hpp",
     "inline bool isRedstonePlaceableItem(Block block) {\n",
     "// HOPPER_BLOCK: facing 0 = down (the spout points at the block below), 1 north (-z),\n"
     "// 2 east (+x), 3 south (+z), 4 west (-x).\n"
     "inline bool isHopper(Block block) {\n"
     "    return block >= Block::HopperState0 && block <= Block::HopperStateLast;\n}\n"
     "inline Block hopperBlock(int facing) {\n"
     "    return static_cast<Block>(static_cast<int>(Block::HopperState0)\n"
     "        + (facing < 0 ? 0 : facing > 4 ? 4 : facing));\n}\n"
     "inline int hopperFacing(Block block) {\n"
     "    return isHopper(block)\n"
     "        ? static_cast<int>(block) - static_cast<int>(Block::HopperState0) : 0;\n}\n\n"
     "inline bool isRedstonePlaceableItem(Block block) {\n")

# ========================================================================== Chunk.hpp
edit("Chunk.hpp",
     "    PistonHeadStateLast = PistonHeadState0 + 11\n};\n",
     "    PistonHeadStateLast = PistonHeadState0 + 11,\n"
     "    // HOPPER_BLOCK: facing(5) = down, north, east, south, west. Appended: saved ids stay valid.\n"
     "    HopperState0,\n"
     "    HopperStateLast = HopperState0 + 4\n};\n")
edit("Chunk.hpp",
     "    static_cast<std::size_t>(Block::PistonHeadStateLast) + 1;",
     "    static_cast<std::size_t>(Block::HopperStateLast) + 1;   // HOPPER_BLOCK")
edit("Chunk.hpp",
     "    FloweringAzaleaTop,\n    AzaleaPlant\n};",
     "    FloweringAzaleaTop,\n    AzaleaPlant,\n"
     "    // HOPPER_BLOCK: tiles 594..596 (BlockRows raised from 99 to 100)\n"
     "    HopperOutside, HopperInside, HopperTop\n};")
edit("Chunk.hpp",
     "            && block != Block::BrewingStand   // BREWING_STAND\n"
     "            && !isComposterBlock(block)   // COMPOSTER\n",
     "            && block != Block::BrewingStand   // BREWING_STAND\n"
     "            && !redstone::isHopper(block)   // HOPPER_BLOCK\n"
     "            && !isComposterBlock(block)   // COMPOSTER\n")
edit("Chunk.hpp",
     "                    || other == Block::BrewingStand   // BREWING_STAND\n"
     "                    || isTurtleEgg(other)   // TURTLE_EGGS\n",
     "                    || other == Block::BrewingStand   // BREWING_STAND\n"
     "                    || redstone::isHopper(other)   // HOPPER_BLOCK\n"
     "                    || isTurtleEgg(other)   // TURTLE_EGGS\n")
edit("Chunk.hpp",
     "                    if (block == Block::BrewingStand) {   // BREWING_STAND\n"
     "                        addBrewingStand(",
     "                    if (redstone::isHopper(block)) {   // HOPPER_BLOCK\n"
     "                        addHopper(vertices, worldX, y, worldZ, redstone::hopperFacing(block),\n"
     "                                  blockFaceLight(BlockFace::Top,\n"
     "                                      columnSkyLight[static_cast<std::size_t>(y)]));\n"
     "                        continue;\n"
     "                    }\n\n"
     "                    if (block == Block::BrewingStand) {   // BREWING_STAND\n"
     "                        addBrewingStand(")
edit("Chunk.hpp",
     "                                && other != Block::BrewingStand   // BREWING_STAND\n",
     "                                && other != Block::BrewingStand   // BREWING_STAND\n"
     "                                && !redstone::isHopper(other)   // HOPPER_BLOCK\n")
edit("Chunk.hpp",
     "                            || neighbor == Block::BrewingStand   // BREWING_STAND\n",
     "                            || neighbor == Block::BrewingStand   // BREWING_STAND\n"
     "                            || redstone::isHopper(neighbor)   // HOPPER_BLOCK\n")
edit("Chunk.hpp",
     "    static void addBrewingStand(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                                TextureTile standTile, TextureTile baseTile, float light);\n",
     "    static void addBrewingStand(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                                TextureTile standTile, TextureTile baseTile, float light);\n"
     "    // HOPPER_BLOCK: funnel + spout. facing: 0 down, 1 north, 2 east, 3 south, 4 west.\n"
     "    static void addHopper(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                          int facing, float light);\n")

# ========================================================================== Chunk.cpp
edit("Chunk.cpp",
     '              "Brewing stand texture tiles exceed the block atlas");\n',
     '              "Brewing stand texture tiles exceed the block atlas");\n'
     "static_assert(static_cast<int>(TextureTile::HopperTop)   // HOPPER_BLOCK\n"
     "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
     '              "Hopper texture tiles exceed the block atlas (raise BlockRows)");\n')
edit("Chunk.cpp",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n"
     "    if (redstone::isHopper(block))   // HOPPER_BLOCK\n"
     "        return face == static_cast<int>(BlockFace::Top) ? TextureTile::HopperTop\n"
     "                                                        : TextureTile::HopperOutside;\n")
edit("Chunk.cpp",
     "                  baseTile, light);   // south-west plate\n}\n",
     "                  baseTile, light);   // south-west plate\n}\n\n"
     "// HOPPER_BLOCK: like the vanilla model. Bowl: a plate at 10..11 (the inside texture on top)\n"
     "// with four walls 11..16 (the top texture on their rim); under it the funnel 4..10 and the\n"
     "// spout, which points down or sideways.\n"
     "void Chunk::addHopper(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                      int facing, float light) {\n"
     "    constexpr float p = 1.0f / 16.0f;\n"
     "    const TextureTile outside = TextureTile::HopperOutside;\n"
     "    const TextureTile inside = TextureTile::HopperInside;\n"
     "    const TextureTile rim = TextureTile::HopperTop;\n"
     "    // plate with the funnel opening shown on its top face\n"
     "    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 10 * p, 0.0f, 1.0f, 11 * p, 1.0f,\n"
     "                       outside, inside, outside, light);\n"
     "    // four walls\n"
     "    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 11 * p, 0.0f, 2 * p, 1.0f, 1.0f,\n"
     "                       outside, rim, outside, light);\n"
     "    addTextureBoxTiles(vertices, worldX, y, worldZ, 14 * p, 11 * p, 0.0f, 1.0f, 1.0f, 1.0f,\n"
     "                       outside, rim, outside, light);\n"
     "    addTextureBoxTiles(vertices, worldX, y, worldZ, 2 * p, 11 * p, 0.0f, 14 * p, 1.0f, 2 * p,\n"
     "                       outside, rim, outside, light);\n"
     "    addTextureBoxTiles(vertices, worldX, y, worldZ, 2 * p, 11 * p, 14 * p, 14 * p, 1.0f, 1.0f,\n"
     "                       outside, rim, outside, light);\n"
     "    // funnel\n"
     "    addTextureBoxTiles(vertices, worldX, y, worldZ, 4 * p, 4 * p, 4 * p, 12 * p, 10 * p, 12 * p,\n"
     "                       outside, outside, outside, light);\n"
     "    // spout\n"
     "    switch (facing) {\n"
     "    case 1:   // north (-z)\n"
     "        addTextureBoxTiles(vertices, worldX, y, worldZ, 6 * p, 4 * p, 0.0f, 10 * p, 8 * p, 4 * p,\n"
     "                           outside, outside, outside, light);\n"
     "        break;\n"
     "    case 2:   // east (+x)\n"
     "        addTextureBoxTiles(vertices, worldX, y, worldZ, 12 * p, 4 * p, 6 * p, 1.0f, 8 * p, 10 * p,\n"
     "                           outside, outside, outside, light);\n"
     "        break;\n"
     "    case 3:   // south (+z)\n"
     "        addTextureBoxTiles(vertices, worldX, y, worldZ, 6 * p, 4 * p, 12 * p, 10 * p, 8 * p, 1.0f,\n"
     "                           outside, outside, outside, light);\n"
     "        break;\n"
     "    case 4:   // west (-x)\n"
     "        addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 4 * p, 6 * p, 4 * p, 8 * p, 10 * p,\n"
     "                           outside, outside, outside, light);\n"
     "        break;\n"
     "    default:  // down\n"
     "        addTextureBoxTiles(vertices, worldX, y, worldZ, 6 * p, 0.0f, 6 * p, 10 * p, 4 * p, 10 * p,\n"
     "                           outside, outside, outside, light);\n"
     "        break;\n"
     "    }\n}\n")

# ============================================================ TextureAtlasLayout.hpp
edit("TextureAtlasLayout.hpp",
     "constexpr int BlockRows = 99;",
     "constexpr int BlockRows = 100;   // HOPPER_BLOCK (was 99; tiles through 596)")

# ============================================================== TextureAtlas.hpp / .cpp
edit("TextureAtlas.hpp",
     "    GoldenSpear,\n    DiamondSpear\n};",
     "    GoldenSpear,\n    DiamondSpear,\n    // HOPPER_BLOCK: item icon, tile 303 (items/hopper.png, loaded at runtime like the brewing stand)\n"
     "    Hopper\n};")
edit("TextureAtlas.cpp",
     '              "Brewing stand item texture tile exceeds the UI atlas");\n',
     '              "Brewing stand item texture tile exceeds the UI atlas");\n'
     "static_assert(static_cast<int>(UiTextureTile::Hopper)   // HOPPER_BLOCK\n"
     "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
     '              "Hopper item texture tile exceeds the UI atlas");\n')
# the tile list and the file-name list are parallel: the hopper goes right after the brewing stand
edit("TextureAtlas.cpp",
     "        static_cast<int>(TextureTile::BrewingStandBase),\n",
     "        static_cast<int>(TextureTile::BrewingStandBase),\n"
     "        static_cast<int>(TextureTile::HopperOutside),   // HOPPER_BLOCK\n"
     "        static_cast<int>(TextureTile::HopperInside),\n"
     "        static_cast<int>(TextureTile::HopperTop),\n")
edit("TextureAtlas.cpp",
     '"brewing_stand_base.png"',
     '"brewing_stand_base.png",\n                           "hopper_outside.png", "hopper_inside.png", "hopper_top.png"')
edit("TextureAtlas.cpp",
     "        std::cerr << \"Could not add brewing stand item texture '\" << brewingStandPath << \"'\\n\";\n    }\n",
     "        std::cerr << \"Could not add brewing stand item texture '\" << brewingStandPath << \"'\\n\";\n    }\n\n"
     "    // HOPPER_BLOCK: a missing icon only blanks its tile.\n"
     "    LoadedImage hopperIcon;\n"
     "    const std::filesystem::path hopperIconPath = directory / \"items\" / \"hopper.png\";\n"
     "    if (!loadPngRgba(hopperIconPath.string(), hopperIcon)\n"
     "        || !copyAtlasTile(atlas, hopperIcon,\n"
     "                          static_cast<int>(UiTextureTile::Hopper),\n"
     "                          TextureAtlasLayout::UiTileSize,\n"
     "                          TextureAtlasLayout::UiPadding,\n"
     "                          TextureAtlasLayout::UiColumns)) {\n"
     "        std::cerr << \"Could not add hopper item texture '\" << hopperIconPath << \"'\\n\";\n"
     "    }\n")

# ============================================================ Inventory.hpp / .cpp
def craft_item_enum(text):
    start = text.find("enum class CraftItem")
    if start < 0:
        fail("Inventory.hpp: 'enum class CraftItem' not found")
    match = re.compile(r"(\n[ \t]*)Count\s*=\s*(\d+)").search(text, start)
    if match is None:
        fail("Inventory.hpp: 'Count = <number>' not found in the CraftItem enum")
    nl, number = match.group(1), int(match.group(2))
    new = (f"{nl}// HOPPER_BLOCK: appended to preserve saved item IDs."
           f"{nl}Hopper = {number},{nl}Count = {number + 1}")
    return text[:match.start()] + new + text[match.end():]


fn_edit("Inventory.hpp", craft_item_enum)
edit("Inventory.cpp",
     "        || type == Block::BrewingStand   // BREWING_STAND\n",
     "        || type == Block::BrewingStand   // BREWING_STAND\n"
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n")
edit("Inventory.cpp",
     "    if (type == Block::BrewingStand) return add(CraftItem::BrewingStand, count);   // BREWING_STAND\n",
     "    if (type == Block::BrewingStand) return add(CraftItem::BrewingStand, count);   // BREWING_STAND\n"
     "    if (redstone::isHopper(type)) return add(CraftItem::Hopper, count);   // HOPPER_BLOCK\n")
edit("Inventory.cpp",
     '    case CraftItem::BrewingStand: return "Brewing Stand";   // BREWING_STAND\n',
     '    case CraftItem::BrewingStand: return "Brewing Stand";   // BREWING_STAND\n'
     '    case CraftItem::Hopper: return "Hopper";   // HOPPER_BLOCK\n')

# ============================================================ Crafting.hpp / .cpp
def recipe_id_enum(text):
    start = text.find("enum class CraftRecipeId")
    if start < 0:
        fail("Crafting.hpp: 'enum class CraftRecipeId' not found")
    match = re.compile(r"\n([ \t]*)Count[ \t]*\n\};").search(text, start)
    if match is None:
        fail("Crafting.hpp: the closing 'Count' of CraftRecipeId was not found")
    return (text[:match.start()] + "\n    // HOPPER_BLOCK\n    Hopper," + text[match.start():])


fn_edit("Crafting.hpp", recipe_id_enum)
edit("Crafting.cpp",
     "ToolType::DiamondSpear, 1}\n}};",
     "ToolType::DiamondSpear, 1},\n"
     "    // HOPPER_BLOCK: 5 iron ingots + a chest (I.I / ICI / .I.)\n"
     '    {CraftRecipeId::Hopper, "Hopper",\n'
     "     {Block::Air, CraftItem::IronIngot, 5},\n"
     "     {Block::Air, CraftItem::Chest, 1}, CraftItem::Hopper, ToolType::None, 1}\n}};")


def hopper_pattern(text):
    pattern = re.compile(
        r"(,\{3, 3, false, true, \{\{+\}, \{\}, DiamondItem[^\n]*\n)(\}\};)")
    if len(pattern.findall(text)) != 1:
        fail("Crafting.cpp: the last spear pattern (DiamondItem) was not found exactly once "
             "(run apply_spears.py first)")
    iron = "{Block::Air, CraftItem::IronIngot, 1}"
    chest = "{Block::Air, CraftItem::Chest, 1}"
    cells = ", ".join([iron, "{}", iron, iron, chest, iron, "{}", iron, "{}"])
    entry = ("    // HOPPER_BLOCK: I.I / ICI / .I.\n"
             f"    ,{{3, 3, false, true, {{{{{cells}}}}}}}\n")
    return pattern.sub(lambda m: m.group(1) + entry + m.group(2), text, count=1)


fn_edit("Crafting.cpp", hopper_pattern)

# ============================================= icons: DroppedItems / HandRenderer / InventoryUI
edit("DroppedItems.cpp",
     "    case CraftItem::BrewingStand: return static_cast<int>(UiTextureTile::BrewingStand);   // BREWING_STAND\n",
     "    case CraftItem::BrewingStand: return static_cast<int>(UiTextureTile::BrewingStand);   // BREWING_STAND\n"
     "    case CraftItem::Hopper: return static_cast<int>(UiTextureTile::Hopper);   // HOPPER_BLOCK\n")
edit("HandRenderer.hpp",
     "            case CraftItem::BrewingStand: return static_cast<int>(UiTextureTile::BrewingStand);   // BREWING_STAND\n",
     "            case CraftItem::BrewingStand: return static_cast<int>(UiTextureTile::BrewingStand);   // BREWING_STAND\n"
     "            case CraftItem::Hopper: return static_cast<int>(UiTextureTile::Hopper);   // HOPPER_BLOCK\n")
edit("InventoryUI.cpp",
     "        || item == CraftItem::BrewingStand   // BREWING_STAND_ICONS\n",
     "        || item == CraftItem::BrewingStand   // BREWING_STAND_ICONS\n"
     "        || item == CraftItem::Hopper   // HOPPER_BLOCK\n")
edit("InventoryUI.cpp",
     "                : item == CraftItem::BrewingStand ? UiTextureTile::BrewingStand\n",
     "                : item == CraftItem::BrewingStand ? UiTextureTile::BrewingStand\n"
     "                : item == CraftItem::Hopper ? UiTextureTile::Hopper   // HOPPER_BLOCK\n")

# ====================================================== not a full cube: World / ShapedNeighbours
edit("World.cpp",
     "        && block != Block::BrewingStand   // BREWING_STAND\n",
     "        && block != Block::BrewingStand   // BREWING_STAND\n"
     "        && !(block >= Block::HopperState0 && block <= Block::HopperStateLast)   // HOPPER_BLOCK\n")
edit("ShapedNeighbours.hpp",
     "        && other != Block::IronChain && other != Block::BrewingStand\n",
     "        && other != Block::IronChain && other != Block::BrewingStand\n"
     "        && !(other >= Block::HopperState0 && other <= Block::HopperStateLast)   // HOPPER_BLOCK\n")

# ============================================================ BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "    const bool brewingStandDrop = actual == Block::BrewingStand;   // BREWING_STAND\n",
     "    const bool brewingStandDrop = actual == Block::BrewingStand\n"
     "        || redstone::isHopper(actual);   // BREWING_STAND / HOPPER_BLOCK (drops its own item)\n")
edit("BlockInteraction.cpp",
     "        if (!droppedItems.spawnCraftStack(CraftItem::BrewingStand, 1, dropPosition)) {\n",
     "        if (!droppedItems.spawnCraftStack(\n"
     "                redstone::isHopper(actual) ? CraftItem::Hopper : CraftItem::BrewingStand,\n"
     "                1, dropPosition)) {   // HOPPER_BLOCK\n")
edit("BlockInteraction.cpp",
     "        } else if (stack.craftItem == CraftItem::BrewingStand) {   // BREWING_STAND\n"
     "            placementBlock = Block::BrewingStand;\n",
     "        } else if (stack.craftItem == CraftItem::Hopper) {   // HOPPER_BLOCK: facing down for now\n"
     "            placementBlock = redstone::hopperBlock(0);\n"
     "        } else if (stack.craftItem == CraftItem::BrewingStand) {   // BREWING_STAND\n"
     "            placementBlock = Block::BrewingStand;\n")

# ================================================================================ main.cpp
edit("main.cpp",
     "                const bool brewingTarget = target.blockType == Block::BrewingStand;\n",
     "                const bool brewingTarget = target.blockType == Block::BrewingStand\n"
     "                    || redstone::isHopper(target.blockType);   // HOPPER_BLOCK\n")
edit("main.cpp",
     "                            } else if (held.craftItem == CraftItem::BrewingStand) {\n"
     "                                placedBlock = Block::BrewingStand;   // BREWING_STAND_ICONS\n",
     "                            } else if (held.craftItem == CraftItem::Hopper) {\n"
     "                                placedBlock = Block::IronBlock;   // HOPPER_BLOCK: metal sound\n"
     "                            } else if (held.craftItem == CraftItem::BrewingStand) {\n"
     "                                placedBlock = Block::BrewingStand;   // BREWING_STAND_ICONS\n")


# ============================================================================ driver
def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()

    if "WoodenSpear" not in find_file(root, "Tools.hpp").read_text(encoding="utf-8"):
        fail("Tools.hpp has no WoodenSpear: run apply_spears.py (and apply_spears_render.py) first")

    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text

    # generate_atlas.py (block atlas rows): optional, a warning if the constant is not found
    atlas_script = root / "assets" / "textures" / "generate_atlas.py"
    atlas_note = ""
    if atlas_script.is_file():
        text = atlas_script.read_text(encoding="utf-8")
        if TAG not in text:
            new_text, count = re.subn(r"(?m)^([ \t]*\w*BLOCK_ROWS\w*[ \t]*=[ \t]*)99\b",
                                      r"\g<1>100   # HOPPER_BLOCK (was 99)", text, count=1)
            if count == 1:
                results[atlas_script] = new_text
            else:
                atlas_note = (f"WARNING: could not find BLOCK_ROWS = 99 in {atlas_script}; "
                              "set the block rows there to 100 yourself.")
    else:
        atlas_note = "WARNING: assets/textures/generate_atlas.py not found; set its block rows to 100."

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_hopper_block")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    if atlas_note:
        print(atlas_note)
    print("Done. Next: cd assets/textures && python3 generate_atlas.py ; rebuild. "
          "Craft: I.I / ICI / .I.  (5 iron ingots + 1 chest).")


if __name__ == "__main__":
    sys.exit(main())
