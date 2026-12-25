#!/usr/bin/env python3
"""apply_fix_spider_eye_recipe.py - SPIDER_EYE_FIX: fixes "too many initializers for std::array<RecipeIngredient, 9>".

The FERMENTED_SPIDER_EYE pattern in src/Crafting.cpp wrote its three ingredients with single braces around the
list; the nine-ingredient array needs one more pair of braces, otherwise the compiler reads the first ingredient as
the whole inner array. Only that pattern is rewritten (same ingredients, same order).
Run from the project root. Idempotent, backup src/Crafting.cpp.before_spider_eye_fix, --dry-run only checks.
Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SPIDER_EYE_FIX"
path = next((c / "src/Crafting.cpp" for c in (Path.cwd(), Path(__file__).resolve().parent)
             if (c / "src/Crafting.cpp").exists()), None)
if path is None:
    sys.exit(f"{MARK}: src/Crafting.cpp not found - run from the project root.")
text = path.read_text(encoding="utf-8")
OLD = ("    {3, 1, true, true, {{Block::Air, CraftItem::SpiderEye, 1},\n"
       "                        {Block::BrownMushroom, CraftItem::None, 1},\n"
       "                        {Block::Air, CraftItem::Sugar, 1}}}\n")
NEW = ("    {3, 1, true, true, {{{Block::Air, CraftItem::SpiderEye, 1},   // " + MARK + ": double braces\n"
       "                         {Block::BrownMushroom, CraftItem::None, 1},\n"
       "                         {Block::Air, CraftItem::Sugar, 1}}}}\n")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
if text.count(OLD) != 1:
    sys.exit(f"{MARK}: nothing changed. The spider eye pattern was not found exactly once in the form shown "
             "(file edited?). Send me the lines around 'FERMENTED_SPIDER_EYE' in src/Crafting.cpp.")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
backup = path.with_name(path.name + ".before_spider_eye_fix")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(text.replace(OLD, NEW, 1), encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
