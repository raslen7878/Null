#!/usr/bin/env python3
"""DYES: adds the 16 dyes, their flower/mix recipes and their UI icons.

Run from the project root (the folder that contains src/ and assets/):

    python3 apply_dyes.py

What it does
  * src/DyeColor.hpp        NEW  - DyeColor enum + RGB tint table (used later by the sheep)
  * src/Inventory.hpp       CraftItem 58..73 = the 16 dyes, Count = 74, dye helpers
  * src/Inventory.cpp       display names
  * src/Crafting.hpp/.cpp   25 shapeless recipes (flowers -> dye, dye mixes, ink sac)
  * src/TextureAtlas.hpp    UiTextureTile::WhiteDye .. BlackDye
  * src/TextureAtlasLayout.hpp  UiRows 16 -> 19
  * src/TextureAtlas.cpp    loads assets/textures/items/<color>_dye.png into the UI atlas
                            and pads an older 16-row atlas PNG to 19 rows
  * src/InventoryUI.cpp     draws the dye icons

Every edited file is first copied to <file>.before_dyes.  Nothing is written unless
every anchor was found, so a failed run leaves the project untouched.  Running it a
second time does nothing.
"""
import pathlib
import shutil
import sys

SRC = pathlib.Path("src")
TAG = "before_dyes"

# (enum name, display name, icon file, vanilla diffuse color) in vanilla DyeColor order.
DYES = [
    ("White",     "White Dye",      "white_dye.png",      0xF9FFFE),
    ("Orange",    "Orange Dye",     "orange_dye.png",     0xF9801D),
    ("Magenta",   "Magenta Dye",    "magenta_dye.png",    0xC74EBD),
    ("LightBlue", "Light Blue Dye", "light_blue_dye.png", 0x3AB3DA),
    ("Yellow",    "Yellow Dye",     "yellow_dye.png",     0xFED83D),
    ("Lime",      "Lime Dye",       "lime_dye.png",       0x80C71F),
    ("Pink",      "Pink Dye",       "pink_dye.png",       0xF38BAA),
    ("Gray",      "Gray Dye",       "gray_dye.png",       0x474F52),
    ("LightGray", "Light Gray Dye", "light_gray_dye.png", 0x9D9D97),
    ("Cyan",      "Cyan Dye",       "cyan_dye.png",       0x169C9C),
    ("Purple",    "Purple Dye",     "purple_dye.png",     0x8932B8),
    ("Blue",      "Blue Dye",       "blue_dye.png",       0x3C44AA),
    ("Brown",     "Brown Dye",      "brown_dye.png",      0x835432),
    ("Green",     "Green Dye",      "green_dye.png",      0x5E7C16),
    ("Red",       "Red Dye",        "red_dye.png",        0xB02E26),
    ("Black",     "Black Dye",      "black_dye.png",      0x1D1D21),
]
FIRST_DYE_ID = 58   # CraftItem::InkSac is 57

# ("b", Block) = a flower block, ("d", DyeColor) = a dye, ("c", CraftItem) = other item.
# (recipe id, outputs dye, output count, ingredients)
RECIPES = [
    ("RedDyeFromPoppy",            "Red",       1, [("b", "Poppy")]),
    ("RedDyeFromRedTulip",         "Red",       1, [("b", "RedTulip")]),
    ("RedDyeFromRoseBush",         "Red",       2, [("b", "RoseBush")]),
    ("YellowDyeFromDandelion",     "Yellow",    1, [("b", "Dandelion")]),
    ("YellowDyeFromSunflower",     "Yellow",    2, [("b", "Sunflower")]),
    ("OrangeDyeFromOrangeTulip",   "Orange",    1, [("b", "OrangeTulip")]),
    ("OrangeDyeFromMix",           "Orange",    2, [("d", "Red"), ("d", "Yellow")]),
    ("PinkDyeFromPinkTulip",       "Pink",      1, [("b", "PinkTulip")]),
    ("PinkDyeFromPeony",           "Pink",      2, [("b", "Peony")]),
    ("PinkDyeFromMix",             "Pink",      2, [("d", "Red"), ("d", "White")]),
    ("MagentaDyeFromAllium",       "Magenta",   1, [("b", "Allium")]),
    ("MagentaDyeFromLilac",        "Magenta",   2, [("b", "Lilac")]),
    ("MagentaDyeFromMix",          "Magenta",   2, [("d", "Purple"), ("d", "Pink")]),
    ("BlueDyeFromCornflower",      "Blue",      1, [("b", "Cornflower")]),
    ("LightGrayDyeFromAzureBluet", "LightGray", 1, [("b", "AzureBluet")]),
    ("LightGrayDyeFromOxeyeDaisy", "LightGray", 1, [("b", "OxeyeDaisy")]),
    ("LightGrayDyeFromWhiteTulip", "LightGray", 1, [("b", "WhiteTulip")]),
    ("LightGrayDyeFromMix",        "LightGray", 2, [("d", "Gray"), ("d", "White")]),
    ("WhiteDyeFromLilyOfTheValley", "White",    1, [("b", "LilyOfTheValley")]),
    ("LightBlueDyeFromMix",        "LightBlue", 2, [("d", "Blue"), ("d", "White")]),
    ("LimeDyeFromMix",             "Lime",      2, [("d", "Green"), ("d", "White")]),
    ("GrayDyeFromMix",             "Gray",      2, [("d", "Black"), ("d", "White")]),
    ("CyanDyeFromMix",             "Cyan",      2, [("d", "Blue"), ("d", "Green")]),
    ("PurpleDyeFromMix",           "Purple",    2, [("d", "Blue"), ("d", "Red")]),
    ("BlackDyeFromInkSac",         "Black",     1, [("c", "InkSac")]),
]


def spaced(name):
    out = ""
    for ch in name:
        if ch.isupper() and out:
            out += " "
        out += ch
    return out


def ingredient_expr(kind, name):
    if kind == "b":
        return "{Block::%s, CraftItem::None, 1}" % name
    if kind == "d":
        return "{Block::Air, CraftItem::%sDye, 1}" % name
    return "{Block::Air, CraftItem::%s, 1}" % name


def ingredient_const(kind, name):
    if kind == "b":
        return "DyeFlower" + name
    if kind == "d":
        return "DyeItem" + name
    return "DyeOther" + name


# ---------------------------------------------------------------- generated text

def dye_color_header():
    names = ",\n    ".join(d[0] for d in DYES)
    rows = []
    for name, _display, _file, rgb in DYES:
        r, g, b = (rgb >> 16) & 255, (rgb >> 8) & 255, rgb & 255
        rows.append("        {%d / 255.0f, %d / 255.0f, %d / 255.0f},   // %s" % (r, g, b, name))
    cases = "\n".join('    case DyeColor::%s: return "%s";' % (d[0], spaced(d[0])) for d in DYES)
    return f"""#pragma once
// DYES: the 16 vanilla dye colors, in vanilla order. The CraftItem dyes in
// Inventory.hpp use the same order, so dyeColorOf(item) is a plain subtraction.

#include <array>
#include <cstddef>

enum class DyeColor : unsigned char {{
    {names},
    Count
}};

inline constexpr std::size_t DyeColorCount = static_cast<std::size_t>(DyeColor::Count);

struct DyeRgb {{
    float r;
    float g;
    float b;
}};

// Multiply this into a grayscale texture (sheep wool, beds, ...) to tint it.
inline DyeRgb dyeColorRgb(DyeColor color) {{
    constexpr std::array<DyeRgb, DyeColorCount> table{{{{
{chr(10).join(rows)}
    }}}};
    const std::size_t index = static_cast<std::size_t>(color);
    return index < table.size() ? table[index] : table[0];
}}

inline const char* dyeColorName(DyeColor color) {{
    switch (color) {{
{cases}
    case DyeColor::Count: break;
    }}
    return "";
}}
"""


def craft_item_enum_text():
    lines = ["    InkSac = 57,   // FISH_ITEMS",
             "    // DYES: 16 dyes in DyeColor order; appended to preserve saved item IDs."]
    for index, dye in enumerate(DYES):
        lines.append("    %sDye = %d," % (dye[0], FIRST_DYE_ID + index))
    lines.append("    Count = %d" % (FIRST_DYE_ID + len(DYES)))
    return "\n".join(lines) + "\n"


DYE_HELPERS = """
// DYES
inline bool isDyeItem(CraftItem item) {
    return item >= CraftItem::WhiteDye && item <= CraftItem::BlackDye;
}
inline DyeColor dyeColorOf(CraftItem item) {
    return static_cast<DyeColor>(static_cast<int>(item) - static_cast<int>(CraftItem::WhiteDye));
}
inline CraftItem dyeItemOf(DyeColor color) {
    return static_cast<CraftItem>(static_cast<int>(CraftItem::WhiteDye)
                                  + static_cast<int>(color));
}
"""


def display_name_cases():
    return "".join('    case CraftItem::%sDye: return "%s";   // DYES\n' % (d[0], d[1])
                   for d in DYES)


def recipe_id_text():
    return "    DarkOakPlanks,\n    // DYES\n" \
        + "".join("    %s,\n" % r[0] for r in RECIPES) + "Count\n};"


def recipes_text():
    entries = []
    for rid, out, qty, ingredients in RECIPES:
        first = ingredient_expr(*ingredients[0])
        second = ingredient_expr(*ingredients[1]) if len(ingredients) > 1 else "{}"
        entries.append(
            '    {CraftRecipeId::%s, "%s",\n     %s, %s,\n'
            "     CraftItem::%sDye, ToolType::None, %d}" % (rid, spaced(out) + " Dye", first, second, out, qty))
    return "     ToolType::None, 4},\n    // DYES\n" + ",\n".join(entries) \
        + "\n}};\n\nconstexpr CraftRecipe InvalidRecipe{"


def pattern_constants_text():
    used = []
    for _rid, _out, _qty, ingredients in RECIPES:
        for ing in ingredients:
            if ing not in used:
                used.append(ing)
    lines = ["constexpr RecipeIngredient DriedKelpItem{Block::Air, CraftItem::DriedKelp, 1};",
             "// DYES"]
    for kind, name in used:
        lines.append("constexpr RecipeIngredient %s%s;" % (ingredient_const(kind, name),
                                                             ingredient_expr(kind, name)))
    return "\n".join(lines) + "\n"


def patterns_text():
    entries = []
    for rid, _out, _qty, ingredients in RECIPES:
        cells = ", ".join(ingredient_const(*i) for i in ingredients)
        entries.append("    // %s\n    {%d, 1, true, true, {%s}}" % (rid, len(ingredients), cells))
    return "    // Dark oak planks: one dark oak log\n    {1, 1, false, true, {DarkOakLog}},\n" \
        + ",\n".join(entries) + "\n}};"


def ui_tile_enum_text():
    return "    InkSac,   // FISH_ITEMS\n    // DYES: DyeColor order\n" \
        + "".join("    %sDye,\n" % d[0] for d in DYES) + "};"


def atlas_patch_text():
    files = ",\n        ".join('"%s"' % d[2] for d in DYES)
    return """        std::cerr << "Could not add kelp item texture '" << kelpPath << "'\\n";
        return false;
    }

    // DYES: one icon per dye, in DyeColor order. A missing icon only blanks that tile.
    constexpr const char* dyeFiles[] = {
        %s
    };
    for (std::size_t index = 0; index < std::size(dyeFiles); ++index) {
        LoadedImage dye;
        const std::filesystem::path dyePath = directory / "items" / dyeFiles[index];
        if (!loadPngRgba(dyePath.string(), dye)
            || !copyAtlasTile(atlas, dye,
                              static_cast<int>(UiTextureTile::WhiteDye)
                                  + static_cast<int>(index),
                              TextureAtlasLayout::UiTileSize,
                              TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add dye item texture '" << dyePath << "'\\n";
        }
    }
    return true;
}""" % files


ATLAS_PAD_BEFORE = """    if (image.width == TextureAtlasLayout::BlockWidth
        && image.height == TextureAtlasLayout::BlockHeight) {
        if (!patchBlockAtlas("""

ATLAS_PAD_AFTER = """    // DYES: the UI atlas gained rows (16 -> 19). Pad an older atlas PNG with empty rows
    // so the new tiles have somewhere to go.
    if (image.width == TextureAtlasLayout::UiWidth
        && image.height < TextureAtlasLayout::UiHeight
        && (TextureAtlasLayout::UiHeight - image.height)
               % TextureAtlasLayout::UiCellSize == 0) {
        image.rgba.resize(static_cast<std::size_t>(TextureAtlasLayout::UiWidth)
                          * TextureAtlasLayout::UiHeight * 4, 0);
        image.height = TextureAtlasLayout::UiHeight;
    }
""" + ATLAS_PAD_BEFORE

UI_ICON_BEFORE = """    if (item == CraftItem::InkSac) {
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(
            static_cast<int>(UiTextureTile::InkSac));"""

UI_ICON_AFTER = """    if (isDyeItem(item)) {   // DYES
        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(
            static_cast<int>(UiTextureTile::WhiteDye)
            + static_cast<int>(dyeColorOf(item)));
        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,
                r.u0, r.vTop, r.u1, r.vBottom);
        return;
    }
""" + UI_ICON_BEFORE


# ---------------------------------------------------------------- patch machinery

texts = {}


def load(name):
    if name not in texts:
        path = SRC / name
        if not path.exists():
            sys.exit("Missing %s - run this from the project root." % path)
        texts[name] = path.read_text(encoding="utf-8")
    return texts[name]


def replace_once(name, old, new):
    text = load(name)
    count = text.count(old)
    if count != 1:
        sys.exit("Anchor not found exactly once in %s (found %d):\n%s" % (name, count, old))
    texts[name] = text.replace(old, new)


def main():
    if (SRC / "DyeColor.hpp").exists():
        print("src/DyeColor.hpp already exists - dyes were already applied. Nothing to do.")
        return

    replace_once("Inventory.hpp", "#include \"Tools.hpp\"\n",
                 "#include \"Tools.hpp\"\n#include \"DyeColor.hpp\"   // DYES\n")
    replace_once("Inventory.hpp", "    InkSac = 57,   // FISH_ITEMS\n    Count = 58\n",
                 craft_item_enum_text())
    replace_once("Inventory.hpp",
                 "inline bool isValidCraftItem(CraftItem item) {\n"
                 "    return item >= CraftItem::WoodenPlanks\n"
                 "        && item < CraftItem::Count;\n}\n",
                 "inline bool isValidCraftItem(CraftItem item) {\n"
                 "    return item >= CraftItem::WoodenPlanks\n"
                 "        && item < CraftItem::Count;\n}\n" + DYE_HELPERS)

    replace_once("Inventory.cpp",
                 '    case CraftItem::InkSac: return "Ink Sac";   // FISH_ITEMS\n',
                 '    case CraftItem::InkSac: return "Ink Sac";   // FISH_ITEMS\n'
                 + display_name_cases())

    replace_once("Crafting.hpp", "    DarkOakPlanks,\nCount\n};", recipe_id_text())
    replace_once("Crafting.cpp",
                 "     ToolType::None, 4}\n}};\n\nconstexpr CraftRecipe InvalidRecipe{",
                 recipes_text())
    replace_once("Crafting.cpp",
                 "constexpr RecipeIngredient DriedKelpItem{Block::Air, CraftItem::DriedKelp, 1};\n",
                 pattern_constants_text())
    replace_once("Crafting.cpp",
                 "    // Dark oak planks: one dark oak log\n    {1, 1, false, true, {DarkOakLog}}\n}};",
                 patterns_text())

    replace_once("TextureAtlas.hpp", "    InkSac,   // FISH_ITEMS\n};", ui_tile_enum_text())
    replace_once("TextureAtlasLayout.hpp",
                 "constexpr int UiRows = 16;   // FISH_ITEMS (was 15)",
                 "constexpr int UiRows = 19;   // DYES (was 16)")

    replace_once("TextureAtlas.cpp",
                 """        std::cerr << "Could not add kelp item texture '" << kelpPath << "'\\n";
        return false;
    }
    return true;
}""", atlas_patch_text())
    replace_once("TextureAtlas.cpp", ATLAS_PAD_BEFORE, ATLAS_PAD_AFTER)

    replace_once("InventoryUI.cpp", UI_ICON_BEFORE, UI_ICON_AFTER)

    # Every anchor matched: back up and write.
    for name, text in texts.items():
        path = SRC / name
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print("patched", path)
    (SRC / "DyeColor.hpp").write_text(dye_color_header(), encoding="utf-8")
    print("created", SRC / "DyeColor.hpp")

    icons = pathlib.Path("assets/textures/items")
    missing = [d[2] for d in DYES if not (icons / d[2]).exists()]
    if missing:
        print("WARNING: missing dye icons in %s: %s" % (icons, ", ".join(missing)))
    print("Done. %d dyes, %d recipes. Rebuild the project." % (len(DYES), len(RECIPES)))


if __name__ == "__main__":
    main()
