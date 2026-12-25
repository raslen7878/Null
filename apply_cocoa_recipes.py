#!/usr/bin/env python3
"""Cocoa recipes: brown dye from a cocoa bean, and the cookie (wheat, cocoa beans, wheat -> 8).
Run from the project root, after apply_cocoa.py. Needs a cookie icon at assets/textures/items/cookie.png.
Numbers (item id, icon tile) are computed from your files as they are now."""
import pathlib
import re
import shutil
import sys

MARK = "COCOA_RECIPES"
P = pathlib.Path

RECIPE_ENTRIES = """     {CraftRecipeId::BrownDyeFromCocoa, // COCOA_RECIPES
      "Brown Dye",
      {Block::Air, CraftItem::CocoaBeans, 1},
      {},
      CraftItem::BrownDye,
      ToolType::None,
      1},
     {CraftRecipeId::Cookie,
      "Cookie",
      {Block::Air, CraftItem::Wheat, 2},
      {Block::Air, CraftItem::CocoaBeans, 1},
      CraftItem::Cookie,
      ToolType::None,
      8}"""

PATTERN_ENTRIES = """     // BrownDyeFromCocoa (COCOA_RECIPES)
     {1, 1, true, true, {CocoaBeanIngredient}},
     // Cookie: wheat, cocoa beans, wheat in a row
     {3, 1, false, true, {CookieWheatIngredient, CocoaBeanIngredient, CookieWheatIngredient}}"""

INGREDIENTS = """constexpr RecipeIngredient CocoaBeanIngredient{Block::Air, CraftItem::CocoaBeans, 1}; // COCOA_RECIPES
constexpr RecipeIngredient CookieWheatIngredient{Block::Air, CraftItem::Wheat, 1};
"""


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def add_comma_to_last_entry(text):
    lines = text.rstrip().split("\n")
    for index in range(len(lines) - 1, -1, -1):
        code = lines[index].split("//")[0].split("#")[0].strip()
        if not code:
            continue
        if not code.endswith(","):
            m = re.match(r"^(.*?\S)(\s*(//|#).*)?$", lines[index])
            lines[index] = m.group(1) + "," + (m.group(2) or "")
        break
    return "\n".join(lines) + "\n"


def last_enum_value(body, what):
    body = re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", body), flags=re.S)
    values, value = {}, -1
    for item in (x.strip() for x in body.split(",")):
        if not item:
            continue
        m = re.fullmatch(r"(\w+)\s*(?:=\s*(.+))?", item, re.S)
        if not m:
            sys.exit(f"Cannot read the enum {what} (entry {item!r}). Nothing was changed.")
        name, expr = m.group(1), m.group(2)
        if expr is None:
            value += 1
        else:
            expr = expr.strip()
            m2 = re.fullmatch(r"(\w+)(?:\s*\+\s*(\d+))?", expr)
            if re.fullmatch(r"-?(0x[0-9a-fA-F]+|\d+)", expr):
                value = int(expr, 0)
            elif m2 and m2.group(1) in values:
                value = values[m2.group(1)] + int(m2.group(2) or 0)
            else:
                sys.exit(f"Cannot read the enum {what} (value {expr!r}). Nothing was changed.")
        values[name] = value
    return value


def matching_brace(text, start):
    """Index of the brace that closes the one at `start` (skips strings and comments)."""
    depth, i, n = 0, start, len(text)
    while i < n:
        c = text[i]
        if text.startswith("//", i):
            i = text.find("\n", i)
            if i < 0:
                break
            continue
        if text.startswith("/*", i):
            i = text.find("*/", i) + 2
            continue
        if c in "\"'":
            quote = c
            i += 1
            while i < n and text[i] != quote:
                i += 2 if text[i] == "\\" else 1
            i += 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    raise ValueError("unbalanced braces")


def append_to_array(text, declaration, entries):
    """Appends `entries` (text, comma separated) as the last element of a std::array
    initializer; works for `Name{ {a, b} };` and `Name{ a, b };`."""
    m = re.search(declaration, text)
    if not m:
        return None
    outer_start = m.end() - 1
    outer_end = matching_brace(text, outer_start)
    j = outer_start + 1
    while text[j].isspace():
        j += 1
    insert = outer_end
    if text[j] == "{":
        inner_end = matching_brace(text, j)
        if text[inner_end + 1:outer_end].strip() == "":
            insert = inner_end
    head = text[:insert].rstrip()
    if not head.endswith(","):
        head += ","
    return head + "\n" + entries + text[insert:]


def main():
    files = {
        "crafting_hpp": P("src/Crafting.hpp"), "crafting_cpp": P("src/Crafting.cpp"),
        "book": P("src/RecipeBook.cpp"), "inventory_hpp": P("src/Inventory.hpp"),
        "inventory_cpp": P("src/Inventory.cpp"), "hand": P("src/HandRenderer.hpp"),
        "dropped": P("src/DroppedItems.cpp"), "ui": P("src/InventoryUI.cpp"),
        "atlas_hpp": P("src/TextureAtlas.hpp"), "layout": P("src/TextureAtlasLayout.hpp"),
        "stats": P("src/SurvivalStats.cpp"), "atlas_py": P("assets/textures/generate_atlas.py"),
    }
    texts, crlf = {}, {}
    for key, path in files.items():
        if not path.is_file():
            sys.exit(f"Missing {path}: run this from the project root.")
        texts[key], crlf[key] = read(path)
    if any(MARK in t for t in texts.values()):
        print("Already applied, nothing to do.")
        return
    if "CocoaBeans" not in texts["inventory_hpp"]:
        sys.exit("Run apply_cocoa.py first (CraftItem::CocoaBeans is missing).")
    if re.search(r"\bCookie\b", texts["inventory_hpp"]):
        sys.exit("CraftItem::Cookie seems to exist already. Nothing was changed.")

    errors = []

    def sub_one(key, pattern, repl, flags=0):
        texts[key], n = re.subn(pattern, repl, texts[key], flags=flags)
        if n != 1:
            errors.append(f"{files[key]}: {pattern!r} matched {n} times")

    def table_entries(name):
        m = re.search(name + r"\s*=\s*[\(\[]\n(.*?\n)[\)\]]", texts["atlas_py"], re.S)
        if not m:
            sys.exit(f"Cannot find {name} in generate_atlas.py. Nothing was changed.")
        return m, [int(i) for i in re.findall(r"^\s*\((\d+),", m.group(1), re.M)]

    after = lambda extra: (lambda m: m.group(0) + extra)

    # --- the two recipe ids (before Count), the book category, the two tables
    sub_one("crafting_hpp", r"(enum class CraftRecipeId[^{]*\{.*?)(\n    Count\n\};)",
            lambda m: m.group(1) + "\n    BrownDyeFromCocoa, // COCOA_RECIPES\n    Cookie," + m.group(2),
            re.S)
    sub_one("book", r"    case CraftRecipeId::Bread:\n",
            after("    case CraftRecipeId::BrownDyeFromCocoa: // COCOA_RECIPES\n    case CraftRecipeId::Cookie:\n"))
    sub_one("crafting_cpp", r"constexpr RecipeIngredient DyeItemBrown\{[^\n]*\n", after(INGREDIENTS))
    for label, declaration, entries in (
            ("Recipes", r"std::array<CraftRecipe,\s*static_cast<std::size_t>\(CraftRecipeId::Count\)>\s+\w+\s*\{",
             RECIPE_ENTRIES),
            ("Patterns", r"std::array<CraftPattern,\s*static_cast<std::size_t>\(CraftRecipeId::Count\)>\s+\w+\s*\{",
             PATTERN_ENTRIES)):
        try:
            result = append_to_array(texts["crafting_cpp"], declaration, entries)
        except ValueError:
            result = None
        if result is None:
            errors.append(f"{files['crafting_cpp']}: the {label} table (std::array<..., CraftRecipeId::Count>) was not found")
        else:
            texts["crafting_cpp"] = result

    # --- the cookie item: id, name, icon, food values
    # The id is the old end of CraftItem (its Count); it works wherever CocoaBeans sits.
    m = re.search(r"\n    Count = (\d+)([^\n]*)\n\};", texts["inventory_hpp"])
    if not m or texts["inventory_hpp"].count("\n    Count = " + m.group(1)) != 1:
        lines = texts["inventory_hpp"].split("\n")
        shown = [f"{i + 1}: {line}" for i, line in enumerate(lines) if "Count" in line][:12]
        sys.exit("Cannot find the end of CraftItem ('    Count = N' followed by '};') in Inventory.hpp. "
                 "Nothing was changed.\nLines with 'Count':\n  " + "\n  ".join(shown))
    cookie_item = int(m.group(1))
    sub_one("inventory_hpp", r"\n    Count = (\d+)([^\n]*)\n\};",
            lambda m: f"\n    Cookie = {m.group(1)}, // COCOA_RECIPES\n    Count = {int(m.group(1)) + 1}{m.group(2)}\n}};")
    sub_one("inventory_cpp", r'    case CraftItem::CocoaBeans:\s*return "Cocoa Beans";[^\n]*\n',
            after('    case CraftItem::Cookie:\n        return "Cookie"; // COCOA_RECIPES\n'))
    sub_one("hand", r"            case CraftItem::CocoaBeans:[^\n]*\n\s*return static_cast<int>\(UiTextureTile::CocoaBeans\);\n",
            after("            case CraftItem::Cookie: // COCOA_RECIPES\n"
                  "                return static_cast<int>(UiTextureTile::Cookie);\n"))
    sub_one("dropped", r"    case CraftItem::CocoaBeans:[^\n]*\n\s*return static_cast<int>\(UiTextureTile::CocoaBeans\);\n",
            after("    case CraftItem::Cookie: // COCOA_RECIPES\n"
                  "        return static_cast<int>(UiTextureTile::Cookie);\n"))
    sub_one("ui", r"    if \(item == CraftItem::CocoaBeans\) \{.*?\n    \} // COCOA\n",
            lambda m: m.group(0) + m.group(0).replace("CocoaBeans", "Cookie").replace("// COCOA", "// COCOA_RECIPES"),
            re.S)
    sub_one("stats", r"    case CraftItem::SweetBerries:\n        return 0\.4f;\n",
            after("    case CraftItem::Cookie:\n        return 0.4f; // COCOA_RECIPES\n"))
    sub_one("stats", r"    case CraftItem::SweetBerries:\n        return 2;\n",
            after("    case CraftItem::Cookie:\n        return 2; // COCOA_RECIPES\n"))

    # --- the cookie icon: the next free UI tile
    ui_probe = re.search(r"(enum class UiTextureTile[^{]*\{)(.*?)(\n\};)", texts["atlas_hpp"], re.S)
    if not ui_probe:
        sys.exit("enum class UiTextureTile not found in TextureAtlas.hpp. Nothing was changed.")
    _, ui_indices = table_entries("PATCHED_UI_TILES")
    ui_tile = max(last_enum_value(ui_probe.group(2), "UiTextureTile"), max(ui_indices)) + 1
    texts["atlas_hpp"] = (texts["atlas_hpp"][:ui_probe.start()] + ui_probe.group(1)
                          + add_comma_to_last_entry(ui_probe.group(2))
                          + f"    Cookie = {ui_tile} // COCOA_RECIPES" + ui_probe.group(3)
                          + texts["atlas_hpp"][ui_probe.end():])
    ui_match, _ = table_entries("PATCHED_UI_TILES")
    texts["atlas_py"] = (texts["atlas_py"][:ui_match.start(1)] + add_comma_to_last_entry(ui_match.group(1))
                         + f'    ({ui_tile}, "items/cookie.png", "Cookie"),   # COCOA_RECIPES\n'
                         + texts["atlas_py"][ui_match.end(1):])
    need = ui_tile // 6 + 1
    m_py = re.search(r"UI_ROWS\s*=\s*(\d+)", texts["atlas_py"])
    m_cpp = re.search(r"constexpr int UiRows = (\d+);", texts["layout"])
    if not m_py or not m_cpp or m_py.group(1) != m_cpp.group(1):
        errors.append("cannot read UI_ROWS / UiRows (the UI atlas rows) or they differ")
    elif need > int(m_py.group(1)):
        texts["atlas_py"] = texts["atlas_py"][:m_py.start(1)] + str(need) + texts["atlas_py"][m_py.end(1):]
        texts["layout"] = texts["layout"][:m_cpp.start(1)] + str(need) + texts["layout"][m_cpp.end(1):]
        print(f"note: UI_ROWS / UiRows raised {m_py.group(1)} -> {need} for the new icon")

    if errors:
        print("Nothing was changed. These places were not found (the file differs from what I know):")
        for error in errors:
            print("  -", error)
        sys.exit(1)

    for key, path in files.items():
        shutil.copy2(path, str(path) + ".bak_cocoa_recipes")
        text = texts[key].replace("\n", "\r\n") if crlf[key] else texts[key]
        path.write_bytes(text.encode("utf-8"))
        print("patched", path)
    print()
    print(f"cookie item {cookie_item}, cookie icon tile {ui_tile}")
    print("Next: regenerate the atlas and rebuild:")
    print("  python3 assets/textures/generate_atlas.py")
    print("  cmake -B build && cmake --build build --target mini_voxel")


if __name__ == "__main__":
    main()
