#!/usr/bin/env python3
"""apply_maps_items.py  (MAPS, part 1: items, recipes, saving rules)

Run from the project root:
    python3 apply_maps_items.py

Adds the items
  * Compass     (icon items/compass_00.png)
  * Empty Map   (icon items/map.png)
  * Map         (icon items/filled_map.png): a filled map. It can not be stacked and the id of its
                picture is kept in ItemStack::durability (like the bow keeps its durability), so
                the inventory / save / chest / dropped-item checks must accept "durability > 0"
                for it. This script patches those checks.
and the recipes (inventory crafting)
  * Compass   = 4 iron ingots + 1 redstone block
  * Empty Map = 8 paper + 1 compass

Nothing draws or fills a map yet: run apply_maps_system.py afterwards (part 2).

Each changed file first gets a copy named <file>.before_maps. Nothing is written unless ALL
anchors are found. Running it twice is safe. The UI atlas gets more rows (UiRows) if needed.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()
TAG = "MAPS"
ITEMS = ["Compass", "EmptyMap", "FilledMap"]
NAMES = {"Compass": "Compass", "EmptyMap": "Empty Map", "FilledMap": "Map"}
ICONS = {"Compass": "compass_00.png", "EmptyMap": "map.png", "FilledMap": "filled_map.png"}

PAPER_NAME = '    case CraftItem::Paper: return "Paper";   // CARTOGRAPHY_TABLE\n'
PAPER_UI_OR = "           || item == CraftItem::Paper   // CARTOGRAPHY_TABLE\n"
PAPER_UI_TERNARY = "        : item == CraftItem::Paper ? UiTextureTile::Paper   // CARTOGRAPHY_TABLE\n"
PAPER_HAND = ("            case CraftItem::Paper: return static_cast<int>(UiTextureTile::Paper);"
              "   // CARTOGRAPHY_TABLE\n")
PAPER_DROP = ("    case CraftItem::Paper: return static_cast<int>(UiTextureTile::Paper);"
              "   // CARTOGRAPHY_TABLE\n")

ATLAS_ICON_LOAD = '''    // MAPS: a missing icon only blanks that tile.
    {
        const struct {
            UiTextureTile tile;
            const char* file;
        } mapIcons[] = {
            {UiTextureTile::Compass, "compass_00.png"},
            {UiTextureTile::EmptyMap, "map.png"},
            {UiTextureTile::FilledMap, "filled_map.png"}
        };
        for (const auto& mapIcon : mapIcons) {
            LoadedImage icon;
            const std::filesystem::path iconPath = directory / "items" / mapIcon.file;
            if (!loadPngRgba(iconPath.string(), icon)
                || !copyAtlasTile(atlas, icon, static_cast<int>(mapIcon.tile),
                                  TextureAtlasLayout::UiTileSize,
                                  TextureAtlasLayout::UiPadding,
                                  TextureAtlasLayout::UiColumns)) {
                std::cerr << "Could not add map item texture '" << iconPath << "'\\n";
            }
        }
    }

'''
KELP_ANCHOR = ('    LoadedImage kelp;\n'
               '    const std::filesystem::path kelpPath = directory / "blocks" / "kelp.png";\n')

NEW_RECIPES = '''    // MAPS
    {CraftRecipeId::Compass, "Compass",
     {Block::Air, CraftItem::IronIngot, 4}, {Block::RedstoneBlock, CraftItem::None, 1},
     CraftItem::Compass, ToolType::None, 1},
    {CraftRecipeId::EmptyMap, "Empty Map",
     {Block::Air, CraftItem::Paper, 8}, {Block::Air, CraftItem::Compass, 1},
     CraftItem::EmptyMap, ToolType::None, 1}'''

# the held map has a durability > 0: every "valid stack" check must allow that
MAP_LINE_OLD = "|| (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel);"
MAP_LINE_NEW = ("|| (item.isCraftItem() && item.craftItem == CraftItem::FlintAndSteel)\n"
                "        || (item.isCraftItem()\n"
                "            && item.craftItem == CraftItem::FilledMap);   // MAPS")

# (path, old, new)
PATCHES = [
    ("src/Inventory.cpp", PAPER_NAME,
     PAPER_NAME
     + ''.join('    case CraftItem::%s: return "%s";   // MAPS\n' % (i, NAMES[i]) for i in ITEMS)),
    ("src/InventoryUI.cpp", PAPER_UI_OR,
     PAPER_UI_OR + ''.join("           || item == CraftItem::%s   // MAPS\n" % i for i in ITEMS)),
    ("src/InventoryUI.cpp", PAPER_UI_TERNARY,
     PAPER_UI_TERNARY
     + ''.join("        : item == CraftItem::%s ? UiTextureTile::%s   // MAPS\n" % (i, i)
               for i in ITEMS)),
    ("src/HandRenderer.hpp", PAPER_HAND,
     PAPER_HAND + ''.join(
         "            case CraftItem::%s: return static_cast<int>(UiTextureTile::%s);   // MAPS\n"
         % (i, i) for i in ITEMS)),
    ("src/DroppedItems.cpp", PAPER_DROP,
     PAPER_DROP + ''.join(
         "    case CraftItem::%s: return static_cast<int>(UiTextureTile::%s);   // MAPS\n"
         % (i, i) for i in ITEMS)),
    ("src/Crafting.hpp", "    CartographyTable,   // CARTOGRAPHY_TABLE\n    Paper,\n",
     "    CartographyTable,   // CARTOGRAPHY_TABLE\n    Paper,\n    Compass,   // MAPS\n    EmptyMap,\n"),
    ("src/TextureAtlas.cpp", KELP_ANCHOR, ATLAS_ICON_LOAD + KELP_ANCHOR),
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


def raise_constant(texts, constant, columns_name, needed_tiles, what):
    """Raises `constant` (e.g. UiRows) so that columns * rows >= needed_tiles."""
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


def patch_craft_count(text):
    if re.search(r"\bFilledMap\s*=\s*\d+", text):
        return text, None
    matches = list(re.finditer(r"(?m)^([ \t]*)Count\s*=\s*(\d+)\b", text))
    if len(matches) != 1:
        return None, "Inventory.hpp: 'Count = N' found %d times (expected 1)" % len(matches)
    match = matches[0]
    indent, number = match.group(1), int(match.group(2))
    if number + len(ITEMS) > 255:
        return None, "Inventory.hpp: CraftItem would pass 255 (%d + %d)" % (number, len(ITEMS))
    new = "".join("%s%s = %d,   // %s\n" % (indent, name, number + k, TAG)
                  for k, name in enumerate(ITEMS))
    new += "%sCount = %d" % (indent, number + len(ITEMS))
    return text[:match.start()] + new + text[match.end():], None


STACK_LIMIT = re.compile(
    r"(item\s*>=\s*CraftItem::HorseArmorLeather\s*&&\s*item\s*<=\s*CraftItem::HorseArmorNetherite)"
    r"(\s*\?\s*1\s*:\s*64)")


def patch_stack_limit(text):
    if "CraftItem::FilledMap" in text:
        return text, None
    matches = STACK_LIMIT.findall(text)
    if len(matches) != 1:
        return None, ("Inventory.hpp: craftItemStackLimit (HorseArmorLeather..HorseArmorNetherite "
                      "? 1 : 64) found %d times (expected 1)" % len(matches))
    return STACK_LIMIT.sub(
        lambda m: "(" + m.group(1) + ") || item == CraftItem::FilledMap" + m.group(2), text, 1), None


def patch_ui_enum(text):
    if re.search(r"\bFilledMap\b", text):
        return text, None
    addition = ("    Compass,   // MAPS: the last tiles, so no other icon moves\n"
                "    EmptyMap,\n    FilledMap")
    out = append_to_enum(text, r"enum class UiTextureTile[^{]*\{", addition)
    if out is None:
        return None, "TextureAtlas.hpp: enum class UiTextureTile not found"
    return out, None


def patch_recipes(text):
    if "CraftRecipeId::Compass," in text:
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


# "? durableFlintAndSteel : stack.durability == 0" (and the same with a bow before it)
DURABLE_CHAIN = re.compile(r"(\?\s*durable\w+\s*:\s*)(\w+)\.durability\s*==\s*0")


def patch_durable_chain(text, label):
    if "CraftItem::FilledMap   // MAPS\n" in text:
        return text, None
    count = len(DURABLE_CHAIN.findall(text))
    if count < 1:
        return None, "%s: the 'durable... : x.durability == 0' check was not found" % label
    return DURABLE_CHAIN.sub(
        lambda m: "%s(%s.craftItem == CraftItem::FilledMap   // MAPS\n"
                  "                    ? %s.durability > 0 : %s.durability == 0)"
                  % (m.group(1), m.group(2), m.group(2), m.group(2)), text), None


def patch_allowance_line(text, label):
    if "item.craftItem == CraftItem::FilledMap);   // MAPS" in text:
        return text, None
    if text.count(MAP_LINE_OLD) != 1:
        return None, "%s: the FlintAndSteel durability allowance line was found %d times (expected 1)" % (
            label, text.count(MAP_LINE_OLD))
    return text.replace(MAP_LINE_OLD, MAP_LINE_NEW, 1), None


CHEST_TAIL_OLD = "&& item.craftItem == CraftItem::FlintAndSteel))) {"
CHEST_TAIL_NEW = ("&& (item.craftItem == CraftItem::FlintAndSteel\n"
                  "                    || item.craftItem == CraftItem::FilledMap)))) {   // MAPS")


def patch_chest(text):
    text, error = patch_allowance_line(text, "src/Chest.cpp")
    if error:
        return None, error
    if "item.craftItem == CraftItem::FilledMap)))) {" not in text:
        if text.count(CHEST_TAIL_OLD) != 1:
            return None, "src/Chest.cpp: 'FlintAndSteel))) {' found %d times (expected 1)" % (
                text.count(CHEST_TAIL_OLD))
        text = text.replace(CHEST_TAIL_OLD, CHEST_TAIL_NEW, 1)
    return patch_durable_chain(text, "src/Chest.cpp")


def patch_inventory_save(text):
    text, error = patch_allowance_line(text, "src/InventorySave.cpp")
    if error:
        return None, error
    return patch_durable_chain(text, "src/InventorySave.cpp")


DROPPED_ORDINARY = "    const bool validOrdinaryItem = (validBlock || validCraftItem)\n"
DROPPED_RETURN_OLD = "return (validOrdinaryItem || validTool || validArmor || validBow) && item.count > 0"
DROPPED_RETURN_NEW = ("return (validOrdinaryItem || validTool || validArmor || validBow || validMap)\n"
                      "        && item.count > 0")
DROPPED_MAP = ("    // MAPS: a dropped filled map keeps the id of its picture in durability\n"
               "    const bool validMap = item.type == Block::Air\n"
               "        && item.craftItem == CraftItem::FilledMap\n"
               "        && item.tool == ToolType::None && item.armor == ArmorType::None\n"
               "        && item.count == 1 && item.durability > 0\n"
               "        && item.unbreakingLevel == 0 && item.efficiencyLevel == 0;\n")
DROPPED_PICKUP_OLD = "|| (item.craftItem == CraftItem::Bow && item.durability > 0)) {"
DROPPED_PICKUP_NEW = ("|| (item.craftItem == CraftItem::Bow && item.durability > 0)\n"
                      "            || (item.craftItem == CraftItem::FilledMap\n"
                      "                && item.durability > 0)) {")


def patch_dropped(text):
    if "validMap" not in text:
        if text.count(DROPPED_ORDINARY) != 1 or text.count(DROPPED_RETURN_OLD) != 1:
            return None, ("src/DroppedItems.cpp: validOrdinaryItem / return line found %d / %d times "
                          "(expected 1 / 1)" % (text.count(DROPPED_ORDINARY),
                                                text.count(DROPPED_RETURN_OLD)))
        text = text.replace(DROPPED_ORDINARY, DROPPED_MAP + DROPPED_ORDINARY, 1)
        text = text.replace(DROPPED_RETURN_OLD, DROPPED_RETURN_NEW, 1)
    if "item.craftItem == CraftItem::FilledMap\n                && item.durability > 0)) {" not in text:
        index = text.find(DROPPED_PICKUP_OLD)
        if index < 0 or text.count(DROPPED_PICKUP_OLD) != 1:
            return None, ("src/DroppedItems.cpp: the bow pick-up condition was found %d times "
                          "(expected 1)" % text.count(DROPPED_PICKUP_OLD))
        text = text.replace(DROPPED_PICKUP_OLD, DROPPED_PICKUP_NEW, 1)
    return text, None


FILE_FUNCTIONS = [
    ("src/Inventory.hpp", [patch_craft_count, patch_stack_limit]),
    ("src/TextureAtlas.hpp", [patch_ui_enum]),
    ("src/Crafting.cpp", [patch_recipes]),
    ("src/Inventory.cpp", [lambda t: patch_durable_chain(t, "src/Inventory.cpp")]),
    ("src/InventorySave.cpp", [patch_inventory_save]),
    ("src/Chest.cpp", [patch_chest]),
    ("src/DroppedItems.cpp", [patch_dropped]),
]


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    for name in ICONS.values():
        if not os.path.exists(os.path.join(ROOT, "assets/textures/items", name)):
            print("warning: missing assets/textures/items/%s (the icon stays blank)" % name)

    texts = {}
    errors = []

    def load(path):
        if path in texts:
            return True
        full = os.path.join(ROOT, path)
        if not os.path.exists(full):
            return False
        texts[path] = read(full)
        return True

    for path, old, new in PATCHES:
        if not load(path):
            errors.append("missing file: " + path)
            continue
        text = texts[path]
        if new in text:
            continue
        # the icon loading block is recognised by its comment, not by the anchor
        if "MAPS: a missing icon only blanks that tile" in text and new.startswith(ATLAS_ICON_LOAD):
            continue
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)

    for path, functions in FILE_FUNCTIONS:
        if not load(path):
            errors.append("missing file: " + path)
            continue
        for function in functions:
            result, error = function(texts[path])
            if error:
                errors.append(error)
                break
            texts[path] = result

    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    notes = []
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
        backup = full + ".before_maps"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Map items applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    for note in notes:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
