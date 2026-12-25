#!/usr/bin/env python3
"""fix_golden_apple.py  - run from the project root: python3 fix_golden_apple.py

Fixes the build error in src/Crafting.cpp ("too many initializers for
std::array<RecipeIngredient, 9>"): the golden apple recipe lists its 9 ingredients with braces
around every ingredient, and std::array then needs ONE MORE pair of braces around the list.
Backup: src/Crafting.cpp.before_fix_golden_apple. Safe to run twice.
"""
import os, re, shutil, sys

PATH = "src/Crafting.cpp"
if not os.path.exists(PATH):
    print("Run from the project root (src/Crafting.cpp not found)."); sys.exit(1)
with open(PATH, encoding="utf-8", newline="") as h:
    text = h.read()

if "{{{Block::Air, CraftItem::GoldIngot, 1}" in text:
    print("Already fixed."); sys.exit(0)

# the recipe: "// GOLDEN_APPLE ..." then {3, 3, false, true, {{...} x9}}
pattern = re.compile(
    r"(// GOLDEN_APPLE[^\n]*\n\s*\{3, 3, false, true,\s*)(\{\{Block::Air, CraftItem::GoldIngot, 1\}.*?"
    r"\{Block::Air, CraftItem::GoldIngot, 1\})(\}\})", re.S)
match = pattern.search(text)
if not match:
    print("Golden apple recipe not found in the expected shape. Nothing changed."); sys.exit(1)
body = match.group(2)
if body.startswith("{{{"):
    print("Already fixed."); sys.exit(0)
if body.count("CraftItem::") != 9:
    print("Unexpected ingredient count (%d). Nothing changed." % body.count("CraftItem::")); sys.exit(1)
new = match.group(1) + "{" + body + "}" + match.group(3)
text = text[:match.start()] + new + text[match.end():]
backup = PATH + ".before_fix_golden_apple"
if not os.path.exists(backup):
    shutil.copy2(PATH, backup)
with open(PATH, "w", encoding="utf-8", newline="") as h:
    h.write(text)
print("Fixed the golden apple recipe in src/Crafting.cpp")
