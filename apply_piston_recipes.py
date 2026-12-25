#!/usr/bin/env python3
"""REDSTONE_PISTON_RECIPES: crafting recipes (appended at the END of the id enum and of both tables, in the same order).
 * Piston        = 4 cobblestone + 1 iron ingot + 1 redstone dust (shapeless; the 3-ingredient recipe struct has no room for planks)
 * Sticky Piston = 1 piston + 1 slime ball (shapeless)
 * redstone/BlockStates.hpp: pistonBlock becomes constexpr (needed inside the constexpr recipe table).
Needs apply_piston_core.py and the slime ball item (apply_slime_loot.py). Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_RECIPES). Backups: *.before_piston_recipes"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_RECIPES"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and h.parent.name.lower() == folder]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def append_to_array(t, opener, entries, label):
    i = t.find(opener)
    if i < 0 or t.count(opener) != 1:
        raise ValueError(f"{label}: start of the table not found exactly once")
    j = t.find("\n}};", i)
    if j < 0:
        raise ValueError(f"{label}: end of the table not found")
    head = t[:j].rstrip()
    if not head.endswith(","):
        head += ","
    return head + "\n" + entries + t[j:]


def t_hpp(t):
    m = re.search(r"\n(\s*)Count\s*\n\};\s*\n\s*struct RecipeIngredient", t)
    if not m or len(re.findall(r"\n\s*Count\s*\n\};\s*\n\s*struct RecipeIngredient", t)) != 1:
        raise ValueError("CraftRecipeId enum end (Count) not found")
    pos = m.start() + 1
    return t[:pos] + f"    Piston, StickyPiston,   // {MARK}\n" + t[pos:]


REC = f'''    // {MARK}
    {{CraftRecipeId::Piston, "Piston",
     {{Block::Cobblestone, CraftItem::None, 4}}, {{Block::Air, CraftItem::IronIngot, 1}},
     CraftItem::None, ToolType::None, 1, ArmorType::None,
     {{Block::Air, CraftItem::RedstoneDust, 1}}, redstone::pistonBlock(1, false, false)}},
    {{CraftRecipeId::StickyPiston, "Sticky Piston",
     {{Block::Air, CraftItem::SlimeBall, 1}}, {{redstone::pistonBlock(1, false, false), CraftItem::None, 1}},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {{}}, redstone::pistonBlock(1, true, false)}}'''

PAT = f'''    // {MARK}
    {{3, 2, true, true, std::array<RecipeIngredient, 9>{{{{
         RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}}, RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}},
         RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}}, RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}},
         RecipeIngredient{{Block::Air, CraftItem::IronIngot, 1}}, RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}}}}}}}},
    {{2, 1, true, true, std::array<RecipeIngredient, 9>{{{{
         RecipeIngredient{{Block::Air, CraftItem::SlimeBall, 1}},
         RecipeIngredient{{redstone::pistonBlock(1, false, false), CraftItem::None, 1}}}}}}}}'''


def t_cpp(t):
    t = append_to_array(t, "Recipes{{", REC, "Recipes")
    t = append_to_array(t, "Patterns{{", PAT, "Patterns")
    return t


def t_states(t):
    return t.replace("inline Block pistonBlock(", "inline constexpr Block pistonBlock(", 1) \
        if "inline Block pistonBlock(" in t else (_ for _ in ()).throw(ValueError("pistonBlock not found"))


def main():
    hpp = locate("Crafting.hpp", "src")
    cpp = locate("Crafting.cpp", "src")
    states = locate("BlockStates.hpp", "redstone")
    if "REDSTONE_PISTON" not in states.read_text(encoding="utf-8"):
        die("apply_piston_core.py has not been applied.")
    if "CraftItem::SlimeBall" not in "".join(p.read_text(encoding="utf-8") for p in (hpp.parent).glob("*.hpp")):
        pass
    if "SlimeBall" not in hpp.read_text(encoding="utf-8"):
        die("CraftItem::SlimeBall does not exist - apply apply_slime_loot.py first.")
    plan = [(hpp, t_hpp), (cpp, t_cpp), (states, t_states)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text or (fn is t_states and "inline constexpr Block pistonBlock(" in text):
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_piston_recipes files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_recipes")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
