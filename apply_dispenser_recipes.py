#!/usr/bin/env python3
"""REDSTONE_DISPENSER_RECIPES: crafting recipes (appended at the END of the id enum and of both tables, same order).
 * Dispenser = 7 cobblestone + 1 bow + 1 redstone dust   (shapeless, 3x3)
 * Dropper   = 7 cobblestone + 1 redstone dust            (shapeless, 3x3)
 Option --remove-kit: also deletes the "REDSTONE_DISPENSER: test kit" block from main.cpp (you can craft them now).
Needs apply_dispenser_block.py and apply_piston_recipes.py. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_DISPENSER_RECIPES). Backups: *.before_dispenser_recipes"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_DISPENSER_RECIPES"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name, folder):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and "nether" not in h.parts and h.parent.name.lower() == folder]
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
    pattern = r"\n\s*Count\s*\n\};\s*\n\s*struct RecipeIngredient"
    if len(re.findall(pattern, t)) != 1:
        raise ValueError("CraftRecipeId enum end (Count) not found exactly once")
    m = re.search(pattern, t)
    pos = m.start() + 1
    return t[:pos] + f"    Dispenser, Dropper,   // {MARK}\n" + t[pos:]


COBBLE = "RecipeIngredient{Block::Cobblestone, CraftItem::None, 1}"
REC = f'''    // {MARK}
    {{CraftRecipeId::Dispenser, "Dispenser",
     {{Block::Cobblestone, CraftItem::None, 7}}, {{Block::Air, CraftItem::Bow, 1}},
     CraftItem::None, ToolType::None, 1, ArmorType::None,
     {{Block::Air, CraftItem::RedstoneDust, 1}}, redstone::dispenserBlock(false, 0, false)}},
    {{CraftRecipeId::Dropper, "Dropper",
     {{Block::Cobblestone, CraftItem::None, 7}}, {{Block::Air, CraftItem::RedstoneDust, 1}},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {{}}, redstone::dispenserBlock(true, 0, false)}}'''

PAT = f'''    // {MARK}
    {{3, 3, true, true, std::array<RecipeIngredient, 9>{{{{
         {COBBLE}, {COBBLE}, {COBBLE},
         {COBBLE}, {COBBLE}, {COBBLE}, {COBBLE},
         RecipeIngredient{{Block::Air, CraftItem::Bow, 1}}, RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}}}}}}}},
    {{3, 3, true, true, std::array<RecipeIngredient, 9>{{{{
         {COBBLE}, {COBBLE}, {COBBLE},
         {COBBLE}, {COBBLE}, {COBBLE}, {COBBLE},
         RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}}}}}}}}'''


def t_cpp(t):
    if "REDSTONE_PISTON_RECIPES" not in t:
        raise ValueError("apply_piston_recipes.py has not been applied (Crafting.cpp)")
    t = append_to_array(t, "Recipes{{", REC, "Recipes")
    return append_to_array(t, "Patterns{{", PAT, "Patterns")


def t_kit(t):
    new, n = re.subn(r"    // REDSTONE_DISPENSER: test kit.*?\n    \}\n(?=    // PLAYER_BOW)", "", t, count=1, flags=re.S)
    if n != 1:
        raise ValueError("the REDSTONE_DISPENSER test kit block was not found (already removed?)")
    return new


def main():
    plan = [(locate("Crafting.hpp", "src"), t_hpp), (locate("Crafting.cpp", "src"), t_cpp)]
    states = locate("BlockStates.hpp", "redstone")
    if "REDSTONE_DISPENSER" not in states.read_text(encoding="utf-8"):
        die("apply_dispenser_block.py has not been applied.")
    kit_path = None
    if "--remove-kit" in sys.argv:
        kit_path = locate("main.cpp", "src")
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            done += 1
            continue
        try:
            new[path] = fn(text)
        except ValueError as e:
            die(f"{path.name}: {e}")
    if done == len(plan):
        print(f"{MARK}: recipes already applied.")
    elif done:
        die("Partly applied already - restore the *.before_dispenser_recipes files first.")
    if kit_path is not None:
        text = kit_path.read_text(encoding="utf-8")
        try:
            new[kit_path] = t_kit(text)
        except ValueError as e:
            print(f"note: main.cpp: {e}")
    if not new:
        print(f"{MARK}: nothing to do.")
        return
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_dispenser_recipes")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
