#!/usr/bin/env python3
"""apply_pale_oak_wood.py  (PALE_OAK_WOOD)  - Pale Oak Wood and Stripped Pale Oak Wood

Run it after apply_pale_garden.py (it needs the Pale Oak log and the planks recipe of that script)
and after apply_shapes.py (the recipes are added to its generated recipe table).

  Pale Oak Wood          bark on all six faces (the log side texture), made from 4 logs (2x2) -> 3
  Stripped Pale Oak Wood the stripped log side on all faces, 4 stripped logs -> 3; or an axe on a Pale Oak Wood
  Planks                 Wood and Stripped Wood give 4 Pale Oak Planks (like the log, which already accepts the stripped log)
They behave like the log: axe, hardness, wood sounds, drops. No new texture is needed.

Usage: python3 apply_pale_oak_wood.py [project_root]    Backups: <file>.before_pale_oak_wood
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import re
import sys
from pathlib import Path

TAG = "PALE_OAK_WOOD"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
SUFFIX = ".before_pale_oak_wood"
STAGED = {}
NEW_BLOCKS = ["PaleOakWood", "StrippedPaleOakWood"]


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def all_files(suffixes):
    for path in ROOT.rglob("*"):
        if (path.suffix in suffixes and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") or p.startswith("cmake-build")
                            for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def load(path):
    return STAGED.get(path, path.read_text(encoding="utf-8"))


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


def append_enumerators(text, header_re, names, label):
    match = re.search(header_re, text)
    if match is None:
        fail(f"{label}: enum not found")
    close = text.index("\n};", match.end())
    lines = text[match.end():close].rstrip().split("\n")
    last = lines[-1]
    if "//" in last:
        code, comment = last.split("//", 1)
        code = code.rstrip()
        lines[-1] = code + ("" if code.endswith(",") else ",") + "   //" + comment
    else:
        code = last.rstrip()
        lines[-1] = code + ("" if code.endswith(",") else ",")
    lines.append("    // " + TAG + ": appended so saved block IDs stay stable.")
    for index, name in enumerate(names):
        lines.append("    " + name + ("," if index < len(names) - 1 else ""))
    return text[:match.end()] + "\n".join(lines) + text[close:]


if "--undo" in sys.argv:
    restored = 0
    for path in ROOT.rglob("*" + SUFFIX):
        original = path.with_name(path.name[:-len(SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    print(f"{restored} file(s) restored.")
    sys.exit(0)

# =================================================================== Chunk.hpp
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
text = load(chunk_h)
if "PaleOakWood" in text:
    fail("already applied (run --undo first)")
if "StrippedPaleOakLog" not in text:
    fail("run apply_pale_garden.py first (Block::StrippedPaleOakLog not found)")
text = append_enumerators(text, r"enum class Block\s*(?::[^{]*)?\{", NEW_BLOCKS, "Chunk.hpp Block")
text = sub_once(text, r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)",
                lambda m: m.group(1) + "StrippedPaleOakWood" + m.group(3), "BlockCount")
text = sub_once(text, r"(\|\| block == Block::StrippedPaleOakLog)(;)",
                lambda m: m.group(1) + "\n        || block == Block::StrippedPaleOakWood" + m.group(2), "isStrippedLogBlock")
text = sub_once(text, r"(case Block::StrippedPaleOakLog: return Block::PaleOakLog;[^\n]*)",
                lambda m: m.group(1) + "\n    case Block::StrippedPaleOakWood: return Block::PaleOakWood;   // " + TAG, "unstripped wood")
text = sub_once(text, r"(case Block::PaleOakLog: return Block::StrippedPaleOakLog;[^\n]*)",
                lambda m: m.group(1) + "\n    case Block::PaleOakWood: return Block::StrippedPaleOakWood;   // " + TAG, "stripped wood")
text = sub_once(text, r"(\|\| base == Block::PaleOakLog)(;)",
                lambda m: m.group(1) + " || base == Block::PaleOakWood" + m.group(2), "isLogBlock")
STAGED[chunk_h] = text
print("Chunk.hpp: patched")

# =================================================================== Chunk.cpp
chunk_cpp = find_one("Chunk.cpp", "TextureTile Chunk::textureForBlock")
text = load(chunk_cpp)
text = sub_once(
    text, r"(\n)(    if \(block == Block::PaleOakLog \|\| block == Block::StrippedPaleOakLog\) \{)",
    lambda m: m.group(1) + "    // " + TAG + ": bark on every face (the side texture of the log)\n"
    "    if (block == Block::PaleOakWood) return TextureTile::PaleOakLogSide;\n"
    "    if (block == Block::StrippedPaleOakWood) return TextureTile::StrippedPaleOakLogSide;\n" + m.group(2),
    "wood texture")
STAGED[chunk_cpp] = text
print("Chunk.cpp: patched")

# =================================================================== Inventory.cpp
inv = find_one("Inventory.cpp", "craftItemDisplayName")
text = load(inv)
text = sub_once(text, r"(\|\| type == Block::PaleOakLog \|\| type == Block::PaleOakLeaves)",
                lambda m: m.group(1) + " || type == Block::PaleOakWood   // " + TAG, "isValidBlock")
text = sub_once(text, r"(    case Block::StrippedPaleOakLog: return \"Stripped Pale Oak Log\";[^\n]*)",
                lambda m: m.group(1) + '\n    case Block::StrippedPaleOakWood: return "Stripped Pale Oak Wood";   // ' + TAG, "stripped name")
text = sub_once(text, r'(    case Block::PaleOakLog: return "Pale Oak Log";[^\n]*)',
                lambda m: m.group(1) + '\n    case Block::PaleOakWood: return "Pale Oak Wood";   // ' + TAG, "name")
STAGED[inv] = text
print("Inventory.cpp: patched")

# =================================================================== Crafting.cpp
craft = find_one("Crafting.cpp", "shapedRecipeTable")
text = load(craft)
RECIPES = '''        // PALE_OAK_WOOD: 4 logs -> 3 wood (only logs), 4 stripped logs -> 3 stripped wood (only stripped logs);
        // wood (or stripped wood) -> 4 planks, like the log. `exact` keeps a stripped log from counting as a log.
        const auto addPaleWood = [&](const char* name, Block ingredient, bool exact, Block output, int width,
                                     int height, int outputQuantity, CraftItem outputItem) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            const int total = width * height;
            RecipeIngredient unit{ingredient, CraftItem::None, 1, exact};
            CraftRecipe recipe{static_cast<CraftRecipeId>(id), "", unit, {}, outputItem,
                               ToolType::None, outputQuantity, ArmorType::None, {}, output};
            recipe.first.quantity = total;
            result.recipes.push_back(recipe);
            CraftPattern pattern;
            pattern.width = width;
            pattern.height = height;
            pattern.shapeless = false;
            pattern.mirrorable = true;
            for (int cell = 0; cell < total; ++cell) pattern.cells[static_cast<std::size_t>(cell)] = unit;
            result.patterns.push_back(pattern);
        };
        addPaleWood("Pale Oak Wood", Block::PaleOakLog, true, Block::PaleOakWood, 2, 2, 3, CraftItem::None);
        addPaleWood("Stripped Pale Oak Wood", Block::StrippedPaleOakLog, true, Block::StrippedPaleOakWood, 2, 2, 3,
                    CraftItem::None);
        addPaleWood("Pale Oak Planks (from wood)", Block::PaleOakWood, false, Block::Air, 1, 1, 4,
                    CraftItem::PaleOakPlanks);
'''
anchor = "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n            result.recipes[index].displayName"
if text.count(anchor) != 1:
    fail("anchor not found: the end of shapedRecipeTable in Crafting.cpp (is apply_shapes.py applied?)")
text = text.replace(anchor, RECIPES + anchor)
# a log ingredient with `exact` set accepts only that block (a stripped log is not a log for it)
text = sub_once(text, r"(    if \(isLogBlock\(ingredient\.block\))( && !stack\.isCraftItem\(\))",
                lambda m: m.group(1) + " && !ingredient.exact   // " + TAG + "\n        " + m.group(2).lstrip(),
                "cell matching")
text = sub_once(text, r"(    if \(isLogBlock\(ingredient\.block\))(\) \{\n        int remaining = ingredient\.quantity;)",
                lambda m: m.group(1) + " && !ingredient.exact" + m.group(2), "consuming")
text = sub_once(text, r"(    if \(isLogBlock\(ingredient\.block\))(\) \{\n        const Block stripped = strippedLogBlock)",
                lambda m: m.group(1) + " && !ingredient.exact" + m.group(2), "counting")
STAGED[craft] = text
print("Crafting.cpp: patched")

for path, new_text in STAGED.items():
    backup = path.with_name(path.name + SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written. Rebuild (no atlas change needed).")
