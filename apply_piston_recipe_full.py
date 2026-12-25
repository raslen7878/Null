#!/usr/bin/env python3
"""REDSTONE_PISTON_RECIPE_FULL: the real piston recipe: 3 planks + 4 cobblestone + 1 iron ingot + 1 redstone dust.
 * Crafting.hpp: CraftRecipe gets a 4th ingredient `fourth` (appended last, so every existing recipe keeps working).
 * Crafting.cpp: availability check and consumption also count `fourth`.
 * Crafting.cpp: the Piston recipe (made by apply_piston_recipes.py) gets the 3 planks as its 4th ingredient and its
   crafting-grid pattern becomes the 9 cells (3 planks, 4 cobblestone, iron, redstone). Sticky piston is unchanged.
Needs apply_piston_recipes.py first. Run from the project root. --dry-run supported.
Idempotent (marker REDSTONE_PISTON_RECIPE_FULL). Backups: *.before_piston_recipe_full"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_RECIPE_FULL"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name):
    hits = [h for h in Path.cwd().rglob(name) if h.parent.name == "src" and ".before" not in h.name
            and not any(p.startswith("build") for p in h.parts)]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label, count=1):
    n = t.count(old)
    if n != count:
        raise ValueError(f"{label}: anchor found {n} times (expected {count}): {old.strip()[:80]!r}")
    return t.replace(old, new)


def t_hpp(t):
    return rep(t, "    Block outputBlock{Block::Air};\n};",
               "    Block outputBlock{Block::Air};\n"
               f"    // {MARK}: a fourth ingredient (the piston needs planks, cobblestone, iron and redstone).\n"
               "    RecipeIngredient fourth{};\n};", "CraftRecipe struct")


OLD_PISTON = ("     {Block::Air, CraftItem::RedstoneDust, 1}, redstone::pistonBlock(1, false, false)},\n")
NEW_PISTON = ("     {Block::Air, CraftItem::RedstoneDust, 1}, redstone::pistonBlock(1, false, false),\n"
              f"     {{Block::Air, CraftItem::WoodenPlanks, 3}}}},   // {MARK}\n")

OLD_PATTERN = '''    {3, 2, true, true, std::array<RecipeIngredient, 9>{{
         RecipeIngredient{Block::Cobblestone, CraftItem::None, 1}, RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
         RecipeIngredient{Block::Cobblestone, CraftItem::None, 1}, RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
         RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}, RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1}}}},
'''
NEW_PATTERN = f'''    {{3, 3, true, true, std::array<RecipeIngredient, 9>{{{{   // {MARK}
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}, RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}}, RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}},
         RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}}, RecipeIngredient{{Block::Cobblestone, CraftItem::None, 1}},
         RecipeIngredient{{Block::Air, CraftItem::IronIngot, 1}}, RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}}}}}}}},
'''


def t_cpp(t):
    if "REDSTONE_PISTON_RECIPES" not in t:
        raise ValueError("apply_piston_recipes.py has not been applied")
    t = rep(t, OLD_PISTON, NEW_PISTON, "Piston recipe")
    t = rep(t, OLD_PATTERN, NEW_PATTERN, "Piston pattern")
    t = rep(t, "        || availableIngredientCount(inventory, recipe.third) < recipe.third.quantity) {",
            "        || availableIngredientCount(inventory, recipe.third) < recipe.third.quantity\n"
            f"        || availableIngredientCount(inventory, recipe.fourth) < recipe.fourth.quantity) {{   // {MARK}",
            "availability check")
    t = rep(t, "        || !consume(candidate, recipe.third)) {",
            "        || !consume(candidate, recipe.third) || !consume(candidate, recipe.fourth)) {   // "
            + MARK, "consume", count=2)
    return t


def main():
    hpp, cpp = locate("Crafting.hpp"), locate("Crafting.cpp")
    plan = [(hpp, t_hpp), (cpp, t_cpp)]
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
        print(f"{MARK}: already applied, nothing to do.")
        return
    if done:
        die("Partly applied already - restore the *.before_piston_recipe_full files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_piston_recipe_full")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    others = [p.name for p in Path.cwd().rglob("*.cpp")
              if "recipe.third" in p.read_text(encoding="utf-8", errors="ignore") and p != cpp
              and not any(x.startswith("build") for x in p.parts)]
    if others:
        print("note: these files also use recipe.third and may want recipe.fourth too (ingredient lists):",
              ", ".join(others))
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild with cbuild.")


main()
