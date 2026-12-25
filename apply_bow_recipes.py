#!/usr/bin/env python3
"""BOW_RECIPES: crafting recipes for the bow and the arrow (needs apply_player_bow.py applied first).

  Bow   : 3 sticks + 3 string, the vanilla pattern (mirrorable)      _ S T
                                                                      S _ T
                                                                      _ S T
  Arrow : flint / stick / feather in a column -> 4 arrows            (S = stick, T = string)

Adds two entries to the end of CraftRecipeId (Crafting.hpp) and of the Recipes and Patterns tables
(Crafting.cpp), in the same order (the tables are indexed by the id). The recipe book lists them under its
default tab. Run from the project root:   python3 apply_bow_recipes.py [--dry-run]    then cbuild
Idempotent (marker BOW_RECIPES), backups <file>.before_bow_recipes. Stops with a message, changing nothing,
if an anchor or an item is missing."""
import re, shutil, sys
from pathlib import Path

MARK = "BOW_RECIPES"
dry = "--dry-run" in sys.argv


def die(message):
    sys.exit(f"{MARK}: {message} Nothing changed.")


def find(name):
    for rel in (f"src/{name}",):
        if Path(rel).exists():
            return Path(rel)
    hits = [h for h in Path(".").rglob(name) if "build" not in h.parts[0] and ".before" not in h.name]
    if len(hits) != 1:
        die(f"{name}: expected one file, found {len(hits)} - run from the project root.")
    return hits[0]


inv = find("Inventory.hpp").read_text(encoding="utf-8")
for item in ("Bow", "Arrow", "String", "Feather", "Flint", "Stick"):
    body = inv[inv.index("enum class CraftItem"):]
    if not re.search(rf"^\s*{item}\b", body, re.M):
        die(f"CraftItem::{item} not found in Inventory.hpp"
            + (" (apply_player_bow.py first)." if item == "Bow" else "."))

hpp_path, cpp_path = find("Crafting.hpp"), find("Crafting.cpp")
hpp, cpp = hpp_path.read_text(encoding="utf-8"), cpp_path.read_text(encoding="utf-8")
if MARK in hpp or MARK in cpp:
    die("already applied.")

# ---- Crafting.hpp: two ids before Count
start = hpp.find("enum class CraftRecipeId")
end = hpp.find("\nCount\n};", start) if start >= 0 else -1
if end < 0:
    die("Crafting.hpp: end of enum CraftRecipeId ('Count') not found.")
new_hpp = hpp[:end] + f"\n    Bow,   // {MARK}\n    Arrow," + hpp[end:]


# ---- Crafting.cpp
def append_to_array(text, opener, entries, label):
    s = text.find(opener)
    if s < 0:
        die(f"Crafting.cpp: {label} table not found.")
    e = text.find("\n}};", s)
    if e < 0:
        die(f"Crafting.cpp: end of the {label} table not found.")
    head = text[:e].rstrip()
    comma = "" if head.endswith(",") else ","
    return head + comma + "\n" + entries.rstrip("\n") + text[e:]


recipes = f"""    // {MARK}
    {{CraftRecipeId::Bow, "Bow",
     {{Block::Air, CraftItem::Stick, 3}}, {{Block::Air, CraftItem::String, 3}},
     CraftItem::Bow, ToolType::None, 1}},
    {{CraftRecipeId::Arrow, "Arrow",
     {{Block::Air, CraftItem::Flint, 1}}, {{Block::Air, CraftItem::Stick, 1}},
     CraftItem::Arrow, ToolType::None, 4, ArmorType::None,
     {{Block::Air, CraftItem::Feather, 1}}}}
"""
patterns = f"""    // {MARK}: bow = sticks on the left, string on the right (vanilla); arrow = flint / stick / feather
    {{3, 3, false, true,
     {{RecipeIngredient{{}}, StickItem, StringItem,
      StickItem, {{}}, StringItem,
      {{}}, StickItem, StringItem}}}},
    {{1, 3, false, true, {{FlintItem, StickItem, FeatherItem}}}}
"""
new_cpp = append_to_array(cpp, "Recipes{{", recipes, "Recipes")
new_cpp = append_to_array(new_cpp, "Patterns{{", patterns, "Patterns")
anchor = "constexpr RecipeIngredient FlintItem{Block::Air, CraftItem::Flint, 1};\n"
if new_cpp.count(anchor) != 1:
    die("Crafting.cpp: the 'FlintItem' ingredient helper was not found exactly once.")
helpers = (f"constexpr RecipeIngredient StickItem{{Block::Air, CraftItem::Stick, 1}};   // {MARK}\n"
           "constexpr RecipeIngredient StringItem{Block::Air, CraftItem::String, 1};\n"
           "constexpr RecipeIngredient FeatherItem{Block::Air, CraftItem::Feather, 1};\n")
if re.search(r"constexpr RecipeIngredient (StickItem|StringItem|FeatherItem)\b", new_cpp):
    die("Crafting.cpp already defines StickItem/StringItem/FeatherItem - tell Claude.")
new_cpp = new_cpp.replace(anchor, anchor + helpers, 1)

if dry:
    print(f"{MARK}: dry run OK ({hpp_path}, {cpp_path}).")
    sys.exit(0)
for path, old, new in ((hpp_path, hpp, new_hpp), (cpp_path, cpp, new_cpp)):
    shutil.copy(path, str(path) + ".before_bow_recipes")
    path.write_text(new, encoding="utf-8")
    print(f"  {path}: patched")
print(f"{MARK}: done. Now: cbuild. Bow = 3 sticks + 3 string; arrows = flint, stick, feather (4 arrows).")
