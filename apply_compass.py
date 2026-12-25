#!/usr/bin/env python3
"""apply_compass.py  (the compass needle moves)

Run from the project root, AFTER apply_maps_items.py:
    python3 apply_compass.py

The Compass item now shows one of the 32 pictures assets/textures/items/compass_00.png ..
compass_31.png: the needle points to the world spawn (8, 20), measured from where the player
looks (as in the game: frame 16 = needle straight ahead). Every compass in the inventory, in the
hand and on the ground shows the same frame.

Adds 31 UI icon tiles (UiTextureTile::CompassFrame1..31, UiRows grows if needed) and
src/CompassIcon.hpp. If the needle turns the wrong way, change the sign of `turn` in
compassUpdate() in src/CompassIcon.hpp.

Each changed file first gets a copy named <file>.before_compass. Nothing is written unless ALL
anchors are found. Running it twice is safe.
"""
import glob
import math
import os
import re
import shutil
import sys

ROOT = os.getcwd()

COMPASS_HPP = '''#pragma once

#include "TextureAtlas.hpp"

#include <cmath>

// COMPASS: the needle of every Compass item. Frame 16 = straight ahead, 1 frame = 11.25 degrees
// clockwise. compassUpdate() is called once per frame; compassUiTile() is the UI icon tile.
inline int compassFrameValue = 16;

inline void compassUpdate(float playerX, float playerZ, float forwardX, float forwardZ,
                          float spawnX, float spawnZ) {
    const float toSpawnX = spawnX - playerX;
    const float toSpawnZ = spawnZ - playerZ;
    const float forwardLength = std::sqrt(forwardX * forwardX + forwardZ * forwardZ);
    const float spawnLength = std::sqrt(toSpawnX * toSpawnX + toSpawnZ * toSpawnZ);
    if (forwardLength < 0.0001f || spawnLength < 0.5f) return;   // keep the last needle
    const float cross = forwardX * toSpawnZ - forwardZ * toSpawnX;
    const float dot = forwardX * toSpawnX + forwardZ * toSpawnZ;
    const float turn = std::atan2(cross, dot);   // clockwise from the view direction to the spawn
    int step = static_cast<int>(std::lround(turn / 6.28318530718f * 32.0f));
    compassFrameValue = ((16 + step) % 32 + 32) % 32;
}

inline int compassUiTile() {
    return compassFrameValue == 0
        ? static_cast<int>(UiTextureTile::Compass)
        : static_cast<int>(UiTextureTile::CompassFrame1) + compassFrameValue - 1;
}
'''

FRAME_NAMES = ["CompassFrame%d" % number for number in range(1, 32)]

ATLAS_OLD = "    // MAPS: a missing icon only blanks that tile.\n"
ATLAS_NEW = '''    // COMPASS: the other 31 pictures of the needle (compass_01.png .. compass_31.png)
    for (int frame = 1; frame < 32; ++frame) {
        const std::string frameName = std::string("compass_") + (frame < 10 ? "0" : "")
            + std::to_string(frame) + ".png";
        LoadedImage frameIcon;
        const std::filesystem::path framePath = directory / "items" / frameName;
        if (!loadPngRgba(framePath.string(), frameIcon)
            || !copyAtlasTile(atlas, frameIcon,
                              static_cast<int>(UiTextureTile::CompassFrame1) + frame - 1,
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add compass texture '" << framePath << "'\\n";
        }
    }
''' + ATLAS_OLD

INVENTORY_UI_OLD = "item == CraftItem::Compass ? UiTextureTile::Compass"
INVENTORY_UI_NEW = "item == CraftItem::Compass ? static_cast<UiTextureTile>(compassUiTile())"
HAND_OLD = "case CraftItem::Compass: return static_cast<int>(UiTextureTile::Compass);"
HAND_NEW = "case CraftItem::Compass: return compassUiTile();"

MAIN_OLD = "        {   // MAPS: the held map is redrawn from the chunks around the player\n"
MAIN_NEW = '''        {   // COMPASS: the needle points to the world spawn
            const Vec3 compassLook = camera.forward();
            compassUpdate(player.position().x, player.position().z, compassLook.x, compassLook.z,
                          8.0f, 20.0f);
        }
''' + MAIN_OLD
MAIN_INCLUDE_OLD = '#include "MapSystem.hpp"   // MAPS\n'
MAIN_INCLUDE_NEW = MAIN_INCLUDE_OLD + '#include "CompassIcon.hpp"   // COMPASS\n'


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def add_include(text):
    if '#include "CompassIcon.hpp"' in text:
        return text
    first = text.find('#include "')
    if first < 0:
        once = text.find("#pragma once\n")
        at = once + len("#pragma once\n") if once >= 0 else 0
        return text[:at] + '#include "CompassIcon.hpp"   // COMPASS\n' + text[at:]
    line_end = text.index("\n", first) + 1
    return text[:line_end] + '#include "CompassIcon.hpp"   // COMPASS\n' + text[line_end:]


def append_to_enum(text, header_pattern, addition):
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
    if not last.endswith(","):
        last += ","
    lines[-1] = last + comment
    return text[:start.end()] + "\n".join(lines) + "\n" + addition + text[end:]


def enum_count(text, header_pattern):
    match = re.search(header_pattern + r"(.*?)\n\};", text, re.S)
    if not match:
        return None
    body = re.sub(r"//[^\n]*", "", match.group(1))
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    names = [item.strip() for item in body.split(",") if item.strip()]
    return None if any("=" in name for name in names) else len(names)


def raise_ui_rows(texts, needed_tiles):
    rows_pattern = re.compile(r"(\bUiRows\s*(?:=|\{)\s*)(\d+)")
    cols_pattern = re.compile(r"\bUiColumns\s*(?:=|\{)\s*(\d+)")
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
        return "UiRows / UiColumns not found: check the UI atlas size by hand"
    current = int(rows_pattern.search(texts[rows_file]).group(2))
    needed = int(math.ceil(needed_tiles / float(columns)))
    if current >= needed:
        return None
    texts[rows_file] = rows_pattern.sub(lambda m: m.group(1) + str(needed), texts[rows_file], count=1)
    return "UiRows raised from %d to %d in %s" % (current, needed, rows_file)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    files = ["src/main.cpp", "src/InventoryUI.cpp", "src/HandRenderer.hpp", "src/DroppedItems.cpp",
             "src/TextureAtlas.cpp", "src/TextureAtlas.hpp"]
    texts = {}
    errors = []
    for path in files:
        if not os.path.exists(os.path.join(ROOT, path)):
            errors.append("missing file: " + path)
        else:
            texts[path] = read(os.path.join(ROOT, path))
    if errors:
        print("Nothing was changed. Problems:\n  - " + "\n  - ".join(errors))
        return 1
    if "CraftItem::Compass" not in texts["src/HandRenderer.hpp"]:
        print("Run apply_maps_items.py first (the Compass item does not exist yet).")
        return 1

    def replace_once(path, old, new, marker):
        text = texts[path]
        if marker in text:
            return
        if text.count(old) != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, text.count(old), old[:70]))
            return
        texts[path] = text.replace(old, new, 1)

    replace_once("src/InventoryUI.cpp", INVENTORY_UI_OLD, INVENTORY_UI_NEW, "compassUiTile()")
    replace_once("src/HandRenderer.hpp", HAND_OLD, HAND_NEW, "compassUiTile()")
    replace_once("src/DroppedItems.cpp", HAND_OLD, HAND_NEW, "compassUiTile()")
    replace_once("src/TextureAtlas.cpp", ATLAS_OLD, ATLAS_NEW, "COMPASS: the other 31 pictures")
    replace_once("src/main.cpp", MAIN_INCLUDE_OLD, MAIN_INCLUDE_NEW, '#include "CompassIcon.hpp"')
    replace_once("src/main.cpp", MAIN_OLD, MAIN_NEW, "compassUpdate(")
    for path in ("src/InventoryUI.cpp", "src/HandRenderer.hpp", "src/DroppedItems.cpp",
                 "src/TextureAtlas.cpp"):
        if '#include "CompassIcon.hpp"' not in texts[path]:
            with_include = add_include(texts[path])
            if with_include is None:
                errors.append(path + ": no #include line found")
            else:
                texts[path] = with_include
    if "CompassFrame1" not in texts["src/TextureAtlas.hpp"]:
        addition = "".join("    %s,\n" % name for name in FRAME_NAMES[:-1]) + "    %s" % FRAME_NAMES[-1]
        result = append_to_enum(texts["src/TextureAtlas.hpp"], r"enum class UiTextureTile[^{]*\{", addition)
        if result is None:
            errors.append("src/TextureAtlas.hpp: enum class UiTextureTile not found")
        else:
            texts["src/TextureAtlas.hpp"] = result
    if errors:
        print("Nothing was changed. Problems:\n  - " + "\n  - ".join(errors))
        return 1

    notes = []
    count = enum_count(texts["src/TextureAtlas.hpp"], r"enum class UiTextureTile[^{]*\{")
    if count is None:
        notes.append("could not count the UI tiles: check UiRows yourself")
    else:
        note = raise_ui_rows(texts, count)
        if note:
            notes.append(note)
    texts["src/CompassIcon.hpp"] = COMPASS_HPP

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        old = read(full) if os.path.exists(full) else None
        if old == text:
            continue
        if old is not None:
            backup = full + ".before_compass"
            if not os.path.exists(backup):
                shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)
    print("Compass needle applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    for note in notes:
        print("note: " + note)
    return 0


if __name__ == "__main__":
    sys.exit(main())
