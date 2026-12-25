#!/usr/bin/env python3
"""WOOD_SIGN_ITEMS: the sign item is a flat icon, like in Minecraft (inventory, hand, ground).

Run from the project root, after apply_signs.py:
    python3 apply_sign_items.py [root]

Icons: assets/textures/items/<wood>_sign.png (oak_sign.png, spruce_sign.png ...). Poplar has no
icon yet: it uses the oak one until poplar_sign.png exists. Get the others with mcassets.py:
    python3 mcassets.py '*_sign' -x '*hanging*' -k item
Nothing is written unless every anchor is found. Backups: <file>.before_sign_items
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "WOOD_SIGN_ITEMS"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
root = Path(args[0]) if args else Path(".")
src = root / "src"

SNAKE = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry",
         "pale_oak", "bamboo", "crimson", "warped", "poplar"]
PASCAL = ["Oak", "Spruce", "Birch", "Jungle", "Acacia", "DarkOak", "Mangrove", "Cherry",
          "PaleOak", "Bamboo", "Crimson", "Warped", "Poplar"]
ICON_FILES = [f"{s}_sign" for s in SNAKE]
UI_TILES = [f"{p}Sign" for p in PASCAL]

# ------------------------------------------------------------------ plumbing
files = {}
new_files = {}
failures = []


def get(name):
    if name in files:
        return files[name]
    path = src / name
    if not path.exists():
        sys.exit(f"missing {path}")
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        sys.exit(f"{name}: already patched ({MARK})")
    files[name] = text
    return text


def put(name, text):
    files[name] = text


def fail(name, label, detail):
    failures.append(f"[{name}] {label}: {detail}")


def rep(name, old, new, label=None):
    text = get(name)
    n = text.count(old)
    if n != 1:
        fail(name, label or repr(old[:60]), f"anchor found {n} times (expected 1)")
        return
    put(name, text.replace(old, new))


def rep_first(name, options, label):
    """Tries several (old, new) anchors in order; the first one that is found once is used."""
    text = get(name)
    for old, new in options:
        if text.count(old) == 1:
            put(name, text.replace(old, new))
            return
    fail(name, label, "none of the %d known forms of this code was found exactly once" % len(options))


def rep_regex(name, pattern, replacement, label):
    text = get(name)
    found = re.findall(pattern, text)
    if len(found) != 1:
        fail(name, label, f"pattern found {len(found)} times (expected 1)")
        return
    put(name, re.sub(pattern, replacement, text))


def rep_between(name, start, end, new, label):
    """Replaces the text from `start` up to (not including) `end`."""
    text = get(name)
    a = text.find(start)
    b = text.find(end, a + 1) if a >= 0 else -1
    if text.count(start) != 1 or b < 0:
        fail(name, label, f"start found {text.count(start)} times / end {'found' if b >= 0 else 'missing'}")
        return
    put(name, text[:a] + new + text[b:])


def enum_span(text, header):
    m = re.search(header, text)
    if not m:
        return None
    end = text.find("\n};", m.end())
    return (m.end(), end) if end >= 0 else None


def append_enumerators(name, header, items, label):
    text = get(name)
    span = enum_span(text, header)
    if span is None:
        fail(name, label, "enum not found")
        return
    body = text[:span[1]].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n" + items + text[span[1]:])


def count_enumerators(text, header):
    span = enum_span(text, header)
    if span is None:
        return 0
    body = re.sub(r"//[^\n]*", "", text[span[0]:span[1]])
    return len([x for x in body.split(",") if x.strip()])


def append_table(name, header, entries, label):
    text = get(name)
    m = re.search(header, text)
    end = text.find("\n}};", m.end()) if m else -1
    if end < 0:
        fail(name, label, "table not found")
        return
    body = text[:end].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n    // WOOD_FENCES\n" + entries + text[end:])


def join_lines(items, per=4, indent="    "):
    return ",\n".join(indent + ", ".join(items[i:i + per]) for i in range(0, len(items), per))



# ============================================================ new file: SignIcons.hpp
ICON_NAME_LIST = ", ".join(f'"{n}"' for n in ICON_FILES)
new_files["SignIcons.hpp"] = r'''#pragma once
// WOOD_SIGN_ITEMS: the flat icons of the signs (assets/textures/items/<wood>_sign.png), one per
// wood, in wood type order.
#include "Chunk.hpp"
#include "TextureAtlas.hpp"

inline constexpr int SignItemCount = 13;

// -1 when `block` is not the sign item.
inline int signItemIndex(Block block) {
    return isSignItemBlock(block) ? signWoodType(block) : -1;
}

// The tile of the icon in the UI atlas, or -1.
inline int signItemUiTile(Block block) {
    const int index = signItemIndex(block);
    return index < 0 ? -1 : static_cast<int>(UiTextureTile::OakSign) + index;
}

inline const char* signItemFileName(int index) {
    static const char* const names[SignItemCount] = {''' + ICON_NAME_LIST + r'''};
    return names[index];
}
'''

# ============================================================ UI atlas: tiles, rows, loading
append_enumerators("TextureAtlas.hpp", r"enum class UiTextureTile : int \{",
                   "    // WOOD_SIGN_ITEMS: the sign icons, one per wood\n" + join_lines(UI_TILES), "UiTextureTile enum")
layout = get("TextureAtlasLayout.hpp")
m = re.search(r"constexpr int UiRows = (\d+);", layout)
cols = re.search(r"constexpr int UiColumns = (\d+);", layout)
if not m or not cols:
    fail("TextureAtlasLayout.hpp", "rows", "UiRows / UiColumns not found")
else:
    tile_count = count_enumerators(get("TextureAtlas.hpp"), r"enum class UiTextureTile : int \{")
    needed = -(-tile_count // int(cols.group(1))) + 1
    if int(m.group(1)) < needed:
        put("TextureAtlasLayout.hpp", layout.replace(m.group(0), f"constexpr int UiRows = {needed};   // WOOD_SIGN_ITEMS"))
    else:
        put("TextureAtlasLayout.hpp", layout.replace(
            m.group(0), m.group(0) + "   // WOOD_SIGN_ITEMS: enough rows for the sign icons"))

rep("TextureAtlas.cpp", '#include "TextureAtlasLayout.hpp"\n',
    '#include "TextureAtlasLayout.hpp"\n#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS\n', "include")
rep("TextureAtlas.cpp", "namespace {\n\nbool copyAtlasTile(",
    "static_assert(static_cast<int>(UiTextureTile::PoplarSign)\n"
    "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
    "              \"Sign icons exceed the UI atlas\");   // WOOD_SIGN_ITEMS\n\n"
    "namespace {\n\nbool copyAtlasTile(", "atlas assert")
rep("TextureAtlas.cpp", "    return true;\n}\n\n} // namespace\n",
    '''    // WOOD_SIGN_ITEMS: sign icons from items/. Poplar has no icon of its own yet: it takes the
    // oak one. A missing file only leaves its tile empty.
    for (int index = 0; index < SignItemCount; ++index) {
        std::string name = signItemFileName(index);
        std::filesystem::path iconPath = directory / "items" / (name + ".png");
        std::error_code ignored;
        if (!std::filesystem::exists(iconPath, ignored) && name.rfind("poplar_", 0) == 0) {
            iconPath = directory / "items" / "oak_sign.png";
        }
        LoadedImage icon;
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::OakSign) + index,
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add sign item icon '" << iconPath << "'\\n";
        }
    }
    return true;
}

} // namespace
''', "atlas icons")

# ============================================================ inventory icon
rep("InventoryUI.cpp", '#include "TextureAtlas.hpp"\n',
    '#include "TextureAtlas.hpp"\n#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS\n', "include")
rep("InventoryUI.cpp", "void InventoryUI::addBlockIcon(float x, float y, float size, Block block) {\n",
    "void InventoryUI::addBlockIcon(float x, float y, float size, Block block) {\n"
    "    if (const int signTile = signItemUiTile(block); signTile >= 0) {   // WOOD_SIGN_ITEMS\n"
    "        // A sign is a flat icon, like in Minecraft.\n"
    "        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(signTile);\n"
    "        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n"
    "                r.u0, r.vTop, r.u1, r.vBottom);\n"
    "        return;\n"
    "    }\n", "addBlockIcon")

# ============================================================ in the hand
rep("HandRenderer.hpp", '#include "TextureAtlasLayout.hpp"\n',
    '#include "TextureAtlasLayout.hpp"\n#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS\n', "include")
rep("HandRenderer.hpp",
    "        if (stack.isTool() || stack.isArmor()) return Block::Air;\n        return stack.type;\n",
    "        if (stack.isTool() || stack.isArmor()) return Block::Air;\n"
    "        if (signItemIndex(stack.type) >= 0) return Block::Air;   // WOOD_SIGN_ITEMS: flat icon\n"
    "        return stack.type;\n", "blockForItem")
rep("HandRenderer.hpp",
    "    static int uiTileForItem(const ItemStack& stack) {\n        if (stack.isTool()) {\n",
    "    static int uiTileForItem(const ItemStack& stack) {\n"
    "        if (!stack.isTool() && !stack.isArmor() && !stack.isCraftItem()) {   // WOOD_SIGN_ITEMS\n"
    "            const int signTile = signItemUiTile(stack.type);\n"
    "            if (signTile >= 0) return signTile;\n"
    "        }\n"
    "        if (stack.isTool()) {\n", "uiTileForItem")

# ============================================================ on the ground
rep("DroppedItems.hpp", '#include "Inventory.hpp"\n#include "Math.hpp"\n',
    '#include "Inventory.hpp"\n#include "Math.hpp"\n#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS\n', "include")
rep("DroppedItems.hpp", "    VoxelModel pointedDripstoneVoxel;   // DRIPSTONE_ITEM\n",
    "    VoxelModel pointedDripstoneVoxel;   // DRIPSTONE_ITEM\n"
    "    std::array<VoxelModel, SignItemCount> signVoxels{};   // WOOD_SIGN_ITEMS\n", "member")
rep("DroppedItems.cpp", "    release(pointedDripstoneVoxel);   // DRIPSTONE_ITEM\n",
    "    release(pointedDripstoneVoxel);   // DRIPSTONE_ITEM\n"
    "    for (VoxelModel& model : signVoxels) release(model);   // WOOD_SIGN_ITEMS\n", "release")
rep("DroppedItems.cpp",
    '    fromFiles(craftVoxels[static_cast<std::size_t>(CraftItem::FlowerPot)],\n              {"flower_pot"});\n',
    '    fromFiles(craftVoxels[static_cast<std::size_t>(CraftItem::FlowerPot)],\n              {"flower_pot"});\n'
    "    // WOOD_SIGN_ITEMS: a dropped sign is its flat icon from items/, as a slab of cubes.\n"
    "    // Poplar has no icon of its own yet: it takes the oak one.\n"
    "    for (int index = 0; index < SignItemCount; ++index) {\n"
    "        const std::string name = signItemFileName(index);\n"
    "        std::vector<std::string> names{name};\n"
    '        if (name.rfind("poplar_", 0) == 0) names.push_back("oak_sign");\n'
    "        fromFiles(signVoxels[static_cast<std::size_t>(index)], names);\n"
    "    }\n", "build")
rep("DroppedItems.cpp",
    "    } else if (isPointedDripstone(item.type)) {   // DRIPSTONE_ITEM\n        model = &pointedDripstoneVoxel;\n    }\n",
    "    } else if (isPointedDripstone(item.type)) {   // DRIPSTONE_ITEM\n        model = &pointedDripstoneVoxel;\n"
    "    } else if (const int signIndex = signItemIndex(item.type); signIndex >= 0) {   // WOOD_SIGN_ITEMS\n"
    "        model = &signVoxels[static_cast<std::size_t>(signIndex)];\n"
    "    }\n", "voxelModelFor")

# ============================================================ check, then write
if failures:
    print("NOTHING WAS CHANGED. These places were not found as expected:\n")
    for line in failures:
        print("  " + line)
    print("\nSend me the lines around them and I will adjust the script.")
    sys.exit(1)
for name, text in files.items():
    path = src / name
    shutil.copyfile(path, str(path) + ".before_sign_items")
    path.write_text(text, encoding="utf-8")
for name, text in new_files.items():
    (src / name).write_text(text, encoding="utf-8")
print("Done. Patched: " + ", ".join(sorted(files)))
print("New file: " + ", ".join(sorted(new_files)))
print("Backups: <file>.before_sign_items")
print("Icons: assets/textures/items/<wood>_sign.png (poplar uses oak until poplar_sign.png exists).")
