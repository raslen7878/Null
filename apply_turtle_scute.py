#!/usr/bin/env python3
"""apply_turtle_scute.py  (TURTLE, part 3)

Run AFTER apply_turtle.py, from the project root:
    python3 apply_turtle_scute.py

Adds the turtle scute item (CraftItem::TurtleScute = 180, icon assets/textures/items/turtle_scute.png)
and makes a baby turtle drop one when it grows up.

Registered next to ArmadilloScute in: Inventory.hpp (id 180, Count -> 181), Inventory.cpp
(name), InventoryUI.cpp (flat icon list + tile), TextureAtlas.hpp (new UI tile at the END of
the enum, so no existing icon moves), TextureAtlas.cpp (loads the png), HandRenderer.hpp,
DroppedItems.cpp. If the UI atlas has too few rows for the new tile, UiRows is raised.

Every changed file first gets a copy named <file>.before_turtle_scute. Nothing is written
unless ALL the anchors are found. Running it twice is safe.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()

TURTLE_CPP = "src/entities/mobs/passive/turtle/Turtle.cpp"

ATLAS_LOAD_BLOCK = '''    // TURTLE_SCUTE: a missing icon only blanks that tile.
    LoadedImage turtleScute;
    const std::filesystem::path turtleScutePath = directory / "items" / "turtle_scute.png";
    if (!loadPngRgba(turtleScutePath.string(), turtleScute)
        || !copyAtlasTile(atlas, turtleScute,
                          static_cast<int>(UiTextureTile::TurtleScute),
                          TextureAtlasLayout::UiTileSize,
                          TextureAtlasLayout::UiPadding,
                          TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add turtle scute item texture '" << turtleScutePath << "'\\n";
    }

'''

KELP_ANCHOR = ('    LoadedImage kelp;\n'
               '    const std::filesystem::path kelpPath = directory / "blocks" / "kelp.png";\n')

SIGN_ASSERT = '              "Sign icons exceed the UI atlas");   // WOOD_SIGN_ITEMS\n'

PATCHES = [
    ("src/Inventory.hpp",
     "    Bow = 179,   // PLAYER_BOW\n    Count = 180",
     "    Bow = 179,   // PLAYER_BOW\n    TurtleScute = 180,   // TURTLE_SCUTE\n    Count = 181"),

    ("src/Inventory.cpp",
     '    case CraftItem::ArmadilloScute: return "Armadillo Scute";',
     '    case CraftItem::ArmadilloScute: return "Armadillo Scute";\n'
     '    case CraftItem::TurtleScute: return "Turtle Scute";   // TURTLE_SCUTE'),

    ("src/InventoryUI.cpp",
     "           || item == CraftItem::ArmadilloScute\n",
     "           || item == CraftItem::ArmadilloScute\n"
     "           || item == CraftItem::TurtleScute   // TURTLE_SCUTE\n"),

    ("src/InventoryUI.cpp",
     "        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n",
     "        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n"
     "        : item == CraftItem::TurtleScute ? UiTextureTile::TurtleScute   // TURTLE_SCUTE\n"),

    ("src/TextureAtlas.hpp",
     "    PoplarSign\n};",
     "    PoplarSign,\n    TurtleScute   // TURTLE_SCUTE: the last tile, so no other icon moves\n};"),

    ("src/TextureAtlas.cpp",
     SIGN_ASSERT,
     SIGN_ASSERT + "\nstatic_assert(static_cast<int>(UiTextureTile::TurtleScute)\n"
     "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
     "              \"Turtle scute icon exceeds the UI atlas (raise UiRows)\");   // TURTLE_SCUTE\n"),

    ("src/TextureAtlas.cpp",
     KELP_ANCHOR,
     ATLAS_LOAD_BLOCK + KELP_ANCHOR),

    ("src/HandRenderer.hpp",
     "            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);",
     "            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n"
     "            case CraftItem::TurtleScute: return static_cast<int>(UiTextureTile::TurtleScute);   // TURTLE_SCUTE"),

    ("src/DroppedItems.cpp",
     "    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);",
     "    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n"
     "    case CraftItem::TurtleScute: return static_cast<int>(UiTextureTile::TurtleScute);   // TURTLE_SCUTE"),

    (TURTLE_CPP,
     "#define TURTLE_SCUTE_ITEM 0",
     "#define TURTLE_SCUTE_ITEM 1"),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def tile_count_for_scute(atlas_hpp_text):
    """Number of tiles up to and including TurtleScute (enumerators have no explicit values)."""
    match = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", atlas_hpp_text, re.S)
    if not match:
        return None
    body = re.sub(r"//[^\n]*", "", match.group(1))
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    names = [item.strip() for item in body.split(",") if item.strip()]
    if any("=" in name for name in names) or "TurtleScute" not in names:
        return None
    return names.index("TurtleScute") + 1


def raise_ui_rows(texts, errors):
    """Make sure UiRows * UiColumns covers the new tile. Returns a message or None."""
    needed_tiles = tile_count_for_scute(texts.get("src/TextureAtlas.hpp", ""))
    if needed_tiles is None:
        return "could not count the UI tiles: check UiRows yourself (static_assert will tell)"
    pattern_rows = re.compile(r"(UiRows\s*(?:=|\{)\s*)(\d+)")
    pattern_cols = re.compile(r"UiColumns\s*(?:=|\{)\s*(\d+)")
    rows_file = None
    columns = None
    for path in sorted(glob.glob(os.path.join(ROOT, "src", "*.hpp"))):
        rel = os.path.relpath(path, ROOT).replace(os.sep, "/")
        text = texts.get(rel)
        if text is None:
            text = read(path)
        if columns is None:
            found = pattern_cols.search(text)
            if found:
                columns = int(found.group(1))
        if rows_file is None and pattern_rows.search(text):
            rows_file = rel
            texts.setdefault(rel, text)
    if rows_file is None or columns is None:
        return "UiRows/UiColumns not found: the static_assert will tell if rows must be raised"
    current = int(pattern_rows.search(texts[rows_file]).group(2))
    needed = int(math.ceil(needed_tiles / float(columns)))
    if current >= needed:
        return None
    texts[rows_file] = pattern_rows.sub(lambda m: m.group(1) + str(needed), texts[rows_file],
                                        count=1)
    return "UiRows raised from %d to %d in %s" % (current, needed, rows_file)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    if not os.path.exists(os.path.join(ROOT, TURTLE_CPP)):
        print("Run apply_turtle.py first (Turtle.cpp not found).")
        return 1
    if not os.path.exists(os.path.join(ROOT, "assets/textures/items/turtle_scute.png")):
        print("warning: missing assets/textures/items/turtle_scute.png (the icon stays blank)")

    texts = {}
    errors = []
    for path, old, new in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text:
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    note = raise_ui_rows(texts, errors)

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_turtle_scute"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    print("Turtle scute applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    if note:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
