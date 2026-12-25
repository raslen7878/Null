#!/usr/bin/env python3
"""REDSTONE_NOTE_DAYLIGHT_ITEMS (part 2): names + crafting recipes for the note block and the daylight sensor.
 * Crafting.hpp: CraftRecipeId::NoteBlock, DaylightSensor (appended just before Count).
 * Crafting.cpp: the 2 recipes at the end of Recipes and Patterns (same order as the enum).
     Note block      = 8 planks around 1 redstone dust            (PPP / PRP / PPP)
     Daylight sensor = 3 glass over 3 redstone dust over 3 planks (GGG / RRR / PPP; no quartz in the game)
 * Inventory.cpp: item names "Note Block" / "Daylight Detector".
The blocks are already valid inventory items (apply_note_daylight_core.py added them to isRedstonePlaceableItem).
Needs apply_note_daylight_core.py + apply_piston_place.py/recipes (Piston, StickyPiston) applied.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_NOTE_DAYLIGHT_ITEMS).
Backups: *.before_note_daylight_items"""
import sys
from pathlib import Path

MARK = "REDSTONE_NOTE_DAYLIGHT_ITEMS"
DRY = "--dry-run" in sys.argv


def die(msg):
    sys.exit(f"{MARK}: nothing changed. {msg}")


def locate(name):
    hits = [h for h in Path.cwd().rglob(name)
            if not any(p.startswith("build") for p in h.parts) and ".git" not in h.parts
            and ".before" not in h.name and h.parent.name == "src"]
    if len(hits) != 1:
        die(f"{name}: {len(hits)} candidates (expected 1) - run from the project root.")
    return hits[0]


def rep(t, old, new, label):
    n = t.count(old)
    if n != 1:
        raise ValueError(f"{label}: anchor found {n} times (expected 1): {old.strip()[:80]!r}")
    return t.replace(old, new, 1)


def t_hpp(t):
    if "StickyPiston" not in t:
        raise ValueError("Piston recipes are missing (CraftRecipeId::StickyPiston)")
    return rep(t, "    Piston, StickyPiston,   // REDSTONE_PISTON_RECIPES\n",
               "    Piston, StickyPiston,   // REDSTONE_PISTON_RECIPES\n"
               f"    NoteBlock, DaylightSensor,   // {MARK}\n", "enum")


RECIPES = f'''    // {MARK}
    {{CraftRecipeId::NoteBlock, "Note Block",
     {{Block::Air, CraftItem::WoodenPlanks, 8}}, {{Block::Air, CraftItem::RedstoneDust, 1}},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {{}}, redstone::noteBlockBlock(0, false)}},
    {{CraftRecipeId::DaylightSensor, "Daylight Detector",
     {{Block::Glass, CraftItem::None, 3}}, {{Block::Air, CraftItem::WoodenPlanks, 3}},
     CraftItem::None, ToolType::None, 1, ArmorType::None,
     {{Block::Air, CraftItem::RedstoneDust, 3}}, redstone::daylightSensorBlock(false, 0)}}
'''

PATTERNS = f'''    // {MARK}: PPP / PRP / PPP   and   GGG / RRR / PPP
    {{3, 3, false, true, std::array<RecipeIngredient, 9>{{{{
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}, RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}, RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}, RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}}}}}}},
    {{3, 3, false, true, std::array<RecipeIngredient, 9>{{{{
         RecipeIngredient{{Block::Glass, CraftItem::None, 1}}, RecipeIngredient{{Block::Glass, CraftItem::None, 1}},
         RecipeIngredient{{Block::Glass, CraftItem::None, 1}},
         RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}}, RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}},
         RecipeIngredient{{Block::Air, CraftItem::RedstoneDust, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}, RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}},
         RecipeIngredient{{Block::Air, CraftItem::WoodenPlanks, 1}}}}}}}}
'''


def t_cpp(t):
    t = rep(t, "     CraftItem::None, ToolType::None, 1, ArmorType::None, {}, redstone::pistonBlock(1, true, false)}\n}};",
            "     CraftItem::None, ToolType::None, 1, ArmorType::None, {}, redstone::pistonBlock(1, true, false)},\n"
            + RECIPES + "}};", "Recipes")
    t = rep(t, "         RecipeIngredient{redstone::pistonBlock(1, false, false), CraftItem::None, 1}}}}\n}};",
            "         RecipeIngredient{redstone::pistonBlock(1, false, false), CraftItem::None, 1}}}},\n"
            + PATTERNS + "}};", "Patterns")
    return t


def t_inv(t):
    return rep(t, 'if (redstone::isRedstoneLamp(block)) return "Redstone Lamp";',
               f'if (redstone::isNoteBlock(block)) return "Note Block";   // {MARK}\n'
               '    if (redstone::isDaylightSensor(block)) return "Daylight Detector";\n'
               '    if (redstone::isRedstoneLamp(block)) return "Redstone Lamp";', "name")


def main():
    plan = [(locate("Crafting.hpp"), t_hpp), (locate("Crafting.cpp"), t_cpp), (locate("Inventory.cpp"), t_inv)]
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
        die("Partly applied already - restore the *.before_note_daylight_items files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_note_daylight_items")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
