#!/usr/bin/env python3
"""apply_cartography_table.py  (CARTOGRAPHY TABLE, phase 1)

Run from the project root:
    python3 apply_cartography_table.py

Adds
  * the block Cartography Table (top / front / left / right+back textures, planks underneath),
    a plain placeable block like the Stonecutter: it is mined, dropped, picked up and placed
  * the item Paper (assets/textures/items/paper.png)
  * recipes (inventory crafting): 3 sugar cane -> 3 paper;
                                  2 paper + 4 planks -> 1 cartography table

Needs the textures
    assets/textures/blocks/cartography_table_top.png, cartography_table_side1.png,
    cartography_table_side2.png, cartography_table_side3.png and assets/textures/items/paper.png
(a missing one only leaves that tile blank).

The table does not open a screen yet (phase 2) and there are no maps yet (phase 3).

Each changed file first gets a copy named <file>.before_cartography. Nothing is written unless
ALL anchors are found. Running it twice is safe. The block atlas gets one more row of cells
(BlockRows) because the 4 new tiles do not fit in the old one; an old atlas.png is padded at load.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()
TAG = "CARTOGRAPHY_TABLE"

BLOCK_TILES = ["CartographyTableTop", "CartographyTableSide1", "CartographyTableSide2",
               "CartographyTableSide3"]
BLOCK_FILES = ["cartography_table_top.png", "cartography_table_side1.png",
               "cartography_table_side2.png", "cartography_table_side3.png"]

ATLAS_BLOCK_LOAD = '''    // CARTOGRAPHY_TABLE: a missing texture only leaves that tile blank.
    {
        constexpr const char* cartographyFiles[] = {
            "cartography_table_top.png", "cartography_table_side1.png",
            "cartography_table_side2.png", "cartography_table_side3.png"
        };
        for (std::size_t index = 0; index < std::size(cartographyFiles); ++index) {
            LoadedImage cartographyTile;
            const std::filesystem::path cartographyPath = directory / cartographyFiles[index];
            if (!loadPngRgba(cartographyPath.string(), cartographyTile)
                || !copyAtlasTile(atlas, cartographyTile,
                                  static_cast<int>(TextureTile::CartographyTableTop)
                                      + static_cast<int>(index),
                                  TextureAtlasLayout::BlockTileSize,
                                  TextureAtlasLayout::BlockPadding,
                                  TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add cartography table texture '"
                          << cartographyPath << "'\\n";
            }
        }
    }
'''

ATLAS_PAPER_LOAD = '''    // CARTOGRAPHY_TABLE: a missing icon only blanks that tile.
    LoadedImage paperIcon;
    const std::filesystem::path paperPath = directory / "items" / "paper.png";
    if (!loadPngRgba(paperPath.string(), paperIcon)
        || !copyAtlasTile(atlas, paperIcon,
                          static_cast<int>(UiTextureTile::Paper),
                          TextureAtlasLayout::UiTileSize,
                          TextureAtlasLayout::UiPadding,
                          TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add paper item texture '" << paperPath << "'\\n";
    }

'''

KELP_ANCHOR = ('    LoadedImage kelp;\n'
               '    const std::filesystem::path kelpPath = directory / "blocks" / "kelp.png";\n')
STORAGE_LOOP = '    for (std::size_t index = 0; index < std::size(storageBlockNames); ++index) {\n'
EGG_COMMENT = '    // TURTLE_EGGS: a missing texture only leaves that tile blank.\n'

TILE_MAPPING = '''    if (block == Block::CartographyTable) {   // CARTOGRAPHY_TABLE
        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::CartographyTableTop;
        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::DarkOakPlanks;
        if (face == static_cast<int>(BlockFace::Front)) return TextureTile::CartographyTableSide1;
        if (face == static_cast<int>(BlockFace::Left)) return TextureTile::CartographyTableSide2;
        return TextureTile::CartographyTableSide3;   // right and back
    }
'''

NEW_RECIPES = '''    // CARTOGRAPHY_TABLE
    {CraftRecipeId::CartographyTable, "Cartography Table",
     {Block::Air, CraftItem::Paper, 2}, {Block::Air, CraftItem::WoodenPlanks, 4},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {}, Block::CartographyTable},
    {CraftRecipeId::Paper, "Paper",
     {Block::Air, CraftItem::SugarCane, 3}, {}, CraftItem::Paper, ToolType::None, 3}'''

# (path, old, new, required)
PATCHES = [
    ("src/Chunk.cpp", "    if (block == Block::Stonecutter) {\n",
     TILE_MAPPING + "    if (block == Block::Stonecutter) {\n", True),

    ("src/Inventory.cpp", "        || type == Block::Stonecutter\n",
     "        || type == Block::Stonecutter\n"
     "        || type == Block::CartographyTable   // CARTOGRAPHY_TABLE\n", True),
    ("src/Inventory.cpp", '    case Block::Stonecutter: return "Stonecutter";\n',
     '    case Block::Stonecutter: return "Stonecutter";\n'
     '    case Block::CartographyTable: return "Cartography Table";   // CARTOGRAPHY_TABLE\n', True),
    ("src/Inventory.cpp", '    case CraftItem::ArmadilloScute: return "Armadillo Scute";\n',
     '    case CraftItem::ArmadilloScute: return "Armadillo Scute";\n'
     '    case CraftItem::Paper: return "Paper";   // CARTOGRAPHY_TABLE\n', True),

    ("src/InventoryUI.cpp", "           || item == CraftItem::ArmadilloScute\n",
     "           || item == CraftItem::ArmadilloScute\n"
     "           || item == CraftItem::Paper   // CARTOGRAPHY_TABLE\n", True),
    ("src/InventoryUI.cpp",
     "        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n",
     "        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n"
     "        : item == CraftItem::Paper ? UiTextureTile::Paper   // CARTOGRAPHY_TABLE\n", True),

    ("src/HandRenderer.hpp",
     "            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n",
     "            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n"
     "            case CraftItem::Paper: return static_cast<int>(UiTextureTile::Paper);   // CARTOGRAPHY_TABLE\n",
     True),
    ("src/DroppedItems.cpp",
     "    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n",
     "    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n"
     "    case CraftItem::Paper: return static_cast<int>(UiTextureTile::Paper);   // CARTOGRAPHY_TABLE\n",
     True),

    ("src/Tools.cpp", "    case Block::CraftingTable:\n    case Block::Chest: return 2.5f;\n",
     "    case Block::CraftingTable:\n    case Block::CartographyTable:   // CARTOGRAPHY_TABLE\n"
     "    case Block::Chest: return 2.5f;\n", True),

    ("src/SoundManager.cpp", "    case Block::CraftingTable:\n",
     "    case Block::CraftingTable:\n    case Block::CartographyTable:   // CARTOGRAPHY_TABLE\n", True),

    ("src/Crafting.hpp", "    GoldenApple,   // GOLDEN_APPLE\n",
     "    GoldenApple,   // GOLDEN_APPLE\n    CartographyTable,   // CARTOGRAPHY_TABLE\n    Paper,\n", True),

    ("src/TextureAtlas.cpp", KELP_ANCHOR, ATLAS_PAPER_LOAD + KELP_ANCHOR, True),

    # the tab of the recipe book (Building = blocks): optional, the default tab is fine too
    ("src/RecipeBook.cpp", "    case CraftRecipeId::Stonecutter:\n",
     "    case CraftRecipeId::Stonecutter:\n    case CraftRecipeId::CartographyTable:   // CARTOGRAPHY_TABLE\n",
     False),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def append_to_enum(text, header_pattern, addition):
    """Appends `addition` after the last enumerator of the enum whose header matches."""
    start = re.search(header_pattern, text)
    if not start:
        return None
    end = text.index("\n};\n", start.end())
    lines = text[start.end():end].split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return None
    last = lines[-1]
    comment = ""
    if "//" in last:
        last, comment = last.split("//", 1)
        comment = "   //" + comment
    last = last.rstrip()
    if not last.strip():
        return None
    if not last.endswith(","):
        last += ","
    lines[-1] = last + comment
    return text[:start.end()] + "\n".join(lines) + "\n" + addition + text[end:]


def enum_names(text, header_pattern):
    match = re.search(header_pattern + r"(.*?)\n\};", text, re.S)
    if not match:
        return None
    body = re.sub(r"//[^\n]*", "", match.group(1))
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    names = [item.strip() for item in body.split(",") if item.strip()]
    if any("=" in name for name in names):
        return None
    return names


def patch_chunk_hpp(text):
    if "Block::CartographyTable) + 1" in text:
        return text, None
    out = append_to_enum(text, r"enum class Block\s*:\s*std::uint16_t\s*\{",
                         "    CartographyTable   // CARTOGRAPHY_TABLE (appended: block ids stay stable)")
    if out is None:
        return None, "Chunk.hpp: could not find the end of 'enum class Block'"
    text = out
    count_pattern = re.compile(r"static_cast<std::size_t>\(Block::\w+\)\s*\+\s*1;[^\n]*")
    if len(count_pattern.findall(text)) != 1:
        return None, "Chunk.hpp: could not find the BlockCount line"
    text = count_pattern.sub(
        "static_cast<std::size_t>(Block::CartographyTable) + 1;   // CARTOGRAPHY_TABLE", text, 1)
    tiles = "    CartographyTableTop,   // CARTOGRAPHY_TABLE\n" + ",\n".join(
        "    %s" % name for name in BLOCK_TILES[1:])
    out = append_to_enum(text, r"enum class TextureTile\s*:\s*int\s*\{", tiles)
    if out is None:
        return None, "Chunk.hpp: could not find the end of 'enum class TextureTile'"
    return out, None


def patch_craft_count(text):
    if re.search(r"\bPaper\s*=\s*\d+", text):
        return text, None
    matches = list(re.finditer(r"(?m)^([ \t]*)Count\s*=\s*(\d+)\b", text))
    if len(matches) != 1:
        return None, "Inventory.hpp: 'Count = N' found %d times (expected 1)" % len(matches)
    match = matches[0]
    indent, number = match.group(1), int(match.group(2))
    new = "%sPaper = %d,   // %s\n%sCount = %d" % (indent, number, TAG, indent, number + 1)
    return text[:match.start()] + new + text[match.end():], None


def patch_ui_enum(text):
    if re.search(r"\bPaper\b", text):
        return text, None
    out = append_to_enum(text, r"enum class UiTextureTile[^{]*\{",
                         "    Paper   // CARTOGRAPHY_TABLE: the last tile, so no other icon moves")
    if out is None:
        return None, "TextureAtlas.hpp: enum class UiTextureTile not found"
    return out, None


def raise_constant(texts, constant, columns_name, needed_tiles, what):
    """Raises `constant` (e.g. BlockRows) so that columns * rows >= needed_tiles."""
    rows_pattern = re.compile(r"(\b%s\s*(?:=|\{)\s*)(\d+)" % constant)
    cols_pattern = re.compile(r"\b%s\s*(?:=|\{)\s*(\d+)" % columns_name)
    rows_file = None
    columns = None
    for path in sorted(glob.glob(os.path.join(ROOT, "src", "*.hpp"))):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        text = texts.get(rel)
        if text is None:
            text = read(path)
        if columns is None:
            found = cols_pattern.search(text)
            if found:
                columns = int(found.group(1))
        if rows_file is None and rows_pattern.search(text):
            rows_file = rel
            texts.setdefault(rel, text)
    if rows_file is None or columns is None:
        return "%s / %s not found: check the %s atlas size by hand" % (constant, columns_name, what)
    current = int(rows_pattern.search(texts[rows_file]).group(2))
    needed = int(math.ceil(needed_tiles / float(columns)))
    if current >= needed:
        return None
    texts[rows_file] = rows_pattern.sub(lambda m: m.group(1) + str(needed), texts[rows_file], count=1)
    return "%s raised from %d to %d in %s" % (constant, current, needed, rows_file)


def patch_recipes(text):
    if "CraftRecipeId::CartographyTable," in text:
        return text, None
    start = text.find("Recipes{{")
    if start < 0:
        return None, "Crafting.cpp: the Recipes array was not found"
    end = text.find("\n}};", start)
    if end < 0:
        return None, "Crafting.cpp: the end of the Recipes array was not found"
    before = text[:end].rstrip()
    if not before.endswith(","):
        before += ","
    return before + "\n" + NEW_RECIPES + text[end:], None


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    for name in BLOCK_FILES:
        if not os.path.exists(os.path.join(ROOT, "assets/textures/blocks", name)):
            print("warning: missing assets/textures/blocks/%s (that face stays blank)" % name)
    if not os.path.exists(os.path.join(ROOT, "assets/textures/items/paper.png")):
        print("warning: missing assets/textures/items/paper.png (the icon stays blank)")

    texts = {}
    errors = []
    warnings = []

    def load(path):
        if path in texts:
            return True
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            return False
        texts[path] = read(full)
        return True

    for path, old, new, required in PATCHES:
        if not load(path):
            (errors if required else warnings).append("missing file: " + path)
            continue
        text = texts[path]
        if new in text:
            continue
        count = text.count(old)
        if count != 1:
            message = "%s: anchor found %d times (expected 1): %r" % (path, count, old[:70])
            (errors if required else warnings).append(message)
            continue
        texts[path] = text.replace(old, new, 1)

    # TextureAtlas.cpp: the 4 block tiles go before the egg block (or before the storage loop)
    if load("src/TextureAtlas.cpp"):
        text = texts["src/TextureAtlas.cpp"]
        if ATLAS_BLOCK_LOAD not in text:
            anchor = EGG_COMMENT if text.count(EGG_COMMENT) == 1 else STORAGE_LOOP
            if text.count(anchor) != 1:
                errors.append("src/TextureAtlas.cpp: block tile anchor found %d times"
                              % text.count(anchor))
            else:
                texts["src/TextureAtlas.cpp"] = text.replace(anchor, ATLAS_BLOCK_LOAD + anchor, 1)
    else:
        errors.append("missing file: src/TextureAtlas.cpp")

    for path, function in (("src/Chunk.hpp", patch_chunk_hpp), ("src/Inventory.hpp", patch_craft_count),
                           ("src/TextureAtlas.hpp", patch_ui_enum), ("src/Crafting.cpp", patch_recipes)):
        if not load(path):
            errors.append("missing file: " + path)
            continue
        result, error = function(texts[path])
        if error:
            errors.append(error)
        else:
            texts[path] = result

    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    notes = []
    tile_names = enum_names(texts["src/Chunk.hpp"], r"enum class TextureTile\s*:\s*int\s*\{")
    if tile_names is None:
        notes.append("could not count the block tiles: check BlockRows yourself")
    else:
        note = raise_constant(texts, "BlockRows", "BlockColumns", len(tile_names), "block")
        if note:
            notes.append(note)
    ui_names = enum_names(texts["src/TextureAtlas.hpp"], r"enum class UiTextureTile[^{]*\{")
    if ui_names is None:
        notes.append("could not count the UI tiles: check UiRows yourself")
    else:
        note = raise_constant(texts, "UiRows", "UiColumns", len(ui_names), "UI")
        if note:
            notes.append(note)

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_cartography"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Cartography table applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    for note in notes + ["warning: " + w for w in warnings]:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
