#!/usr/bin/env python3
"""BREWING_STAND: adds the brewing stand block (model, texture, item, placing, breaking,
temporary recipe). No brewing logic yet.

Run from the project root:  python3 apply_brewing_stand.py [--root DIR]
Every edit is checked first; if one anchor is missing nothing is written. Each changed
file is backed up as <file>.before_brewing_stand.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "BREWING_STAND"

# file name -> list of (old, new). `old` must occur exactly once in the file.
EDITS = {}


def edit(name, old, new):
    EDITS.setdefault(name, []).append((old, new))


# ---------------------------------------------------------------- Chunk.hpp
edit("Chunk.hpp",
     "    Mycelium\n};\ninline constexpr std::size_t BlockCount =\n"
     "    static_cast<std::size_t>(Block::Mycelium) + 1;   // MUSHROOM_FIELDS",
     "    Mycelium,\n"
     "    // BREWING_STAND: appended so saved block ids stay stable.\n"
     "    BrewingStand\n};\ninline constexpr std::size_t BlockCount =\n"
     "    static_cast<std::size_t>(Block::BrewingStand) + 1;   // BREWING_STAND")

edit("Chunk.hpp",
     "    MyceliumTop, MyceliumSide\n};",
     "    MyceliumTop, MyceliumSide,\n"
     "    // BREWING_STAND: rod texture, then plate texture (patchBlockAtlas loads them).\n"
     "    BrewingStand, BrewingStandBase\n};")

edit("Chunk.hpp",
     "            && block != Block::IronBars && block != Block::IronChain\n"
     "            && !isPlantBlock(block)\n",
     "            && block != Block::IronBars && block != Block::IronChain\n"
     "            && block != Block::BrewingStand   // BREWING_STAND\n"
     "            && !isPlantBlock(block)\n")

edit("Chunk.hpp",
     "                    || other == Block::IronChain || other == Block::SnowLayer\n",
     "                    || other == Block::IronChain || other == Block::SnowLayer\n"
     "                    || other == Block::BrewingStand   // BREWING_STAND\n")

edit("Chunk.hpp",
     "                    if (block == Block::IronBars) {\n"
     "                        // BARS_CHAIN_FIX: a post",
     "                    if (block == Block::BrewingStand) {   // BREWING_STAND\n"
     "                        addBrewingStand(vertices, worldX, y, worldZ,\n"
     "                                        TextureTile::BrewingStand,\n"
     "                                        TextureTile::BrewingStandBase,\n"
     "                                        blockFaceLight(BlockFace::Top,\n"
     "                                            columnSkyLight[static_cast<std::size_t>(y)]));\n"
     "                        continue;\n"
     "                    }\n\n"
     "                    if (block == Block::IronBars) {\n"
     "                        // BARS_CHAIN_FIX: a post")

edit("Chunk.hpp",
     "                            || neighbor == Block::IronChain\n"
     "                            || isBedBlock(neighbor)\n",
     "                            || neighbor == Block::IronChain\n"
     "                            || neighbor == Block::BrewingStand   // BREWING_STAND\n"
     "                            || isBedBlock(neighbor)\n")

edit("Chunk.hpp",
     "                                && !isThinGroundCover(other) && other != Block::FlowerPot\n",
     "                                && !isThinGroundCover(other) && other != Block::FlowerPot\n"
     "                                && other != Block::BrewingStand   // BREWING_STAND\n")

edit("Chunk.hpp",
     "    static void addFlowerPot(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                             TextureTile tile, float light);\n",
     "    static void addFlowerPot(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                             TextureTile tile, float light);\n"
     "    // BREWING_STAND: a rod on three plates.\n"
     "    static void addBrewingStand(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                                TextureTile standTile, TextureTile baseTile, float light);\n")

# ---------------------------------------------------------------- Chunk.cpp
edit("Chunk.cpp",
     '              "Mycelium texture tiles exceed the block atlas");\n',
     '              "Mycelium texture tiles exceed the block atlas");\n'
     "static_assert(static_cast<int>(TextureTile::BrewingStandBase)   // BREWING_STAND\n"
     "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
     '              "Brewing stand texture tiles exceed the block atlas");\n')

edit("Chunk.cpp",
     "    if (block == Block::FlowerPot) return TextureTile::FlowerPot;\n",
     "    if (block == Block::FlowerPot) return TextureTile::FlowerPot;\n"
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n")

edit("Chunk.cpp",
     "// Two crossed quads, visible from both sides, nudged randomly like Minecraft.\n"
     "void Chunk::addPlant(",
     "// BREWING_STAND: like Minecraft, a 2/16 rod (14/16 tall) in the middle and three plates\n"
     "// (6/16 x 2/16 x 6/16) for the bottles. addTextureBox maps a tile by position, so the rod and\n"
     "// the plates show the part of their texture that lies at the same place in the block.\n"
     "void Chunk::addBrewingStand(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                            TextureTile standTile, TextureTile baseTile, float light) {\n"
     "    constexpr float p = 1.0f / 16.0f;\n"
     "    addTextureBox(vertices, worldX, y, worldZ, 7 * p, 0.0f, 7 * p, 9 * p, 14 * p, 9 * p,\n"
     "                  standTile, light);\n"
     "    addTextureBox(vertices, worldX, y, worldZ, 9 * p, 0.0f, 5 * p, 15 * p, 2 * p, 11 * p,\n"
     "                  baseTile, light);   // east plate\n"
     "    addTextureBox(vertices, worldX, y, worldZ, 2 * p, 0.0f, 1 * p, 8 * p, 2 * p, 7 * p,\n"
     "                  baseTile, light);   // north-west plate\n"
     "    addTextureBox(vertices, worldX, y, worldZ, 2 * p, 0.0f, 9 * p, 8 * p, 2 * p, 15 * p,\n"
     "                  baseTile, light);   // south-west plate\n"
     "}\n\n"
     "// Two crossed quads, visible from both sides, nudged randomly like Minecraft.\n"
     "void Chunk::addPlant(")

# ---------------------------------------------------------------- World.cpp
edit("World.cpp",
     "        && block != Block::IronBars && block != Block::IronChain\n"
     "        && !isThinGroundCover(block)\n",
     "        && block != Block::IronBars && block != Block::IronChain\n"
     "        && block != Block::BrewingStand   // BREWING_STAND\n"
     "        && !isThinGroundCover(block)\n")

# ----------------------------------------------------------- TextureAtlas.hpp
edit("TextureAtlas.hpp",
     "PoplarDoor,\n\n};",
     "PoplarDoor,\n    BrewingStand,   // BREWING_STAND\n};")

# ----------------------------------------------------------- TextureAtlas.cpp
edit("TextureAtlas.cpp",
     '              "Wood door block textures exceed the block atlas");\n',
     '              "Wood door block textures exceed the block atlas");\n'
     "static_assert(static_cast<int>(UiTextureTile::BrewingStand)   // BREWING_STAND\n"
     "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
     '              "Brewing stand item texture tile exceeds the UI atlas");\n')

edit("TextureAtlas.cpp",
     "        static_cast<int>(TextureTile::MyceliumTop),    // MUSHROOM_FIELDS\n"
     "        static_cast<int>(TextureTile::MyceliumSide)\n    };",
     "        static_cast<int>(TextureTile::MyceliumTop),    // MUSHROOM_FIELDS\n"
     "        static_cast<int>(TextureTile::MyceliumSide),\n"
     "        static_cast<int>(TextureTile::BrewingStand),   // BREWING_STAND\n"
     "        static_cast<int>(TextureTile::BrewingStandBase)\n    };")

edit("TextureAtlas.cpp",
     '"mycelium_top.png", "mycelium_side.png"};',
     '"mycelium_top.png", "mycelium_side.png",\n'
     '                           "brewing_stand.png", "brewing_stand_base.png"};')

edit("TextureAtlas.cpp",
     "        std::cerr << \"Could not add flower pot item texture '\" << flowerPotPath << \"'\\n\";\n"
     "        return false;\n    }\n",
     "        std::cerr << \"Could not add flower pot item texture '\" << flowerPotPath << \"'\\n\";\n"
     "        return false;\n    }\n\n"
     "    // BREWING_STAND: a missing icon only blanks its tile.\n"
     "    LoadedImage brewingStand;\n"
     "    const std::filesystem::path brewingStandPath = directory / \"items\" / \"brewing_stand.png\";\n"
     "    if (!loadPngRgba(brewingStandPath.string(), brewingStand)\n"
     "        || !copyAtlasTile(atlas, brewingStand,\n"
     "                          static_cast<int>(UiTextureTile::BrewingStand),\n"
     "                          TextureAtlasLayout::UiTileSize,\n"
     "                          TextureAtlasLayout::UiPadding,\n"
     "                          TextureAtlasLayout::UiColumns)) {\n"
     "        std::cerr << \"Could not add brewing stand item texture '\" << brewingStandPath << \"'\\n\";\n"
     "    }\n")

# ------------------------------------------------------------- Inventory.hpp
edit("Inventory.hpp",
     "    PoplarDoor = 129,\n    Count = 130\n};",
     "    PoplarDoor = 129,\n"
     "    // BREWING_STAND: appended to preserve saved item IDs.\n"
     "    BrewingStand = 130,\n    Count = 131\n};")

# ------------------------------------------------------------- Inventory.cpp
edit("Inventory.cpp",
     "        || type == Block::FlowerPot\n",
     "        || type == Block::FlowerPot\n        || type == Block::BrewingStand   // BREWING_STAND\n")

edit("Inventory.cpp",
     '    case Block::FlowerPot: return "Flower Pot";\n',
     '    case Block::FlowerPot: return "Flower Pot";\n'
     '    case Block::BrewingStand: return "Brewing Stand";   // BREWING_STAND\n')

edit("Inventory.cpp",
     '    case CraftItem::FlowerPot: return "Flower Pot";\n',
     '    case CraftItem::FlowerPot: return "Flower Pot";\n'
     '    case CraftItem::BrewingStand: return "Brewing Stand";   // BREWING_STAND\n')

edit("Inventory.cpp",
     "    if (type == Block::Chest) return add(CraftItem::Chest, count);\n",
     "    if (type == Block::Chest) return add(CraftItem::Chest, count);\n"
     "    if (type == Block::BrewingStand) return add(CraftItem::BrewingStand, count);   // BREWING_STAND\n")

# -------------------------------------------------------------- Crafting.hpp
edit("Crafting.hpp",
     "PoplarTrapdoor,\nCount\n};",
     "PoplarTrapdoor,\n    // BREWING_STAND\n    BrewingStand,\nCount\n};")

# -------------------------------------------------------------- Crafting.cpp
edit("Crafting.cpp",
     "     ArmorType::None, {}, Block::PoplarTrapdoorNorthClosed}\n}};",
     "     ArmorType::None, {}, Block::PoplarTrapdoorNorthClosed},\n"
     "    // BREWING_STAND: temporary recipe (Minecraft uses a blaze rod instead of the stick).\n"
     "    {CraftRecipeId::BrewingStand, \"Brewing Stand\",\n"
     "     {Block::Cobblestone, CraftItem::None, 3},\n"
     "     {Block::Air, CraftItem::Stick, 1}, CraftItem::BrewingStand, ToolType::None, 1}\n}};")

edit("Crafting.cpp",
     "    // Poplar trapdoor\n"
     "    {3, 2, false, true, {PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem, "
     "PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem}}\n",
     "    // Poplar trapdoor\n"
     "    {3, 2, false, true, {PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem, "
     "PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem}},\n"
     "    // Brewing Stand (temporary): _S_ / CCC\n"
     "    {3, 2, false, true, {{}, Stick, {}, Cobble, Cobble, Cobble}}\n")

# ---------------------------------------------------------- DroppedItems.cpp
edit("DroppedItems.cpp",
     "    case CraftItem::FlowerPot: return static_cast<int>(UiTextureTile::FlowerPot);\n",
     "    case CraftItem::FlowerPot: return static_cast<int>(UiTextureTile::FlowerPot);\n"
     "    case CraftItem::BrewingStand: return static_cast<int>(UiTextureTile::BrewingStand);   // BREWING_STAND\n")

# ----------------------------------------------------------- HandRenderer.hpp
edit("HandRenderer.hpp",
     "            case CraftItem::FlowerPot: return static_cast<int>(UiTextureTile::FlowerPot);\n",
     "            case CraftItem::FlowerPot: return static_cast<int>(UiTextureTile::FlowerPot);\n"
     "            case CraftItem::BrewingStand: return static_cast<int>(UiTextureTile::BrewingStand);   // BREWING_STAND\n")

# ------------------------------------------------------- BlockInteraction.cpp
edit("BlockInteraction.cpp",
     "    const bool flowerPotDrop = actual == Block::FlowerPot;\n",
     "    const bool flowerPotDrop = actual == Block::FlowerPot;\n"
     "    const bool brewingStandDrop = actual == Block::BrewingStand;   // BREWING_STAND\n")

edit("BlockInteraction.cpp",
     "    } else if (flowerPotDrop) {\n"
     "        if (!droppedItems.spawnCraftStack(CraftItem::FlowerPot, 1, dropPosition)) {\n"
     "            if (dropsApple) droppedItems.removeLast();\n"
     "            return false;\n"
     "        }\n",
     "    } else if (flowerPotDrop) {\n"
     "        if (!droppedItems.spawnCraftStack(CraftItem::FlowerPot, 1, dropPosition)) {\n"
     "            if (dropsApple) droppedItems.removeLast();\n"
     "            return false;\n"
     "        }\n"
     "    } else if (brewingStandDrop) {   // BREWING_STAND\n"
     "        if (!droppedItems.spawnCraftStack(CraftItem::BrewingStand, 1, dropPosition)) {\n"
     "            if (dropsApple) droppedItems.removeLast();\n"
     "            return false;\n"
     "        }\n")

edit("BlockInteraction.cpp",
     "(dropsBlock || snowballDrop || clayBallDrop || flowerPotDrop)",
     "(dropsBlock || snowballDrop || clayBallDrop || flowerPotDrop\n"
     "                || brewingStandDrop)")

edit("BlockInteraction.cpp",
     "        } else if (stack.craftItem == CraftItem::FlowerPot) {\n"
     "            placementBlock = Block::FlowerPot;\n"
     "        }\n",
     "        } else if (stack.craftItem == CraftItem::FlowerPot) {\n"
     "            placementBlock = Block::FlowerPot;\n"
     "        } else if (stack.craftItem == CraftItem::BrewingStand) {   // BREWING_STAND\n"
     "            placementBlock = Block::BrewingStand;\n"
     "        }\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name)
            if p.is_file()
            and not any(part in ("tests", "tools", "build", ".git") for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit(f"Could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()

    results = {}
    for name, edits in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for index, (old, new) in enumerate(edits, 1):
            count = text.count(old)
            if count != 1:
                raise SystemExit(
                    f"{path}: edit {index} matches {count} times (expected 1). Nothing written.\n"
                    f"--- anchor ---\n{old}")
            text = text.replace(old, new)
        results[path] = text

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_brewing_stand")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild, then craft: _S_ / CCC  (1 stick + 3 cobblestone).")


if __name__ == "__main__":
    sys.exit(main())
