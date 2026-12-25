#!/usr/bin/env python3
"""REDSTONE_OBSERVER_TARGET_ITEMS (part 2): names + crafting recipes for the observer and the target block.
 * Crafting.hpp: CraftRecipeId::ObserverBlock, TargetBlock (appended just before Count).
 * Crafting.cpp: the 2 recipes at the end of Recipes and Patterns (same order as the enum).
     Observer = 6 cobblestone + 3 redstone dust   (CCC / RRR / CCC;  there is no quartz in the game)
     Target   = 4 redstone dust around 1 hay bale  (_R_ / RHR / _R_)
 * Inventory.cpp: item names "Observer" / "Target".
Needs apply_observer_target.py (part 1) applied.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_OBSERVER_TARGET_ITEMS).
Backups: *.before_observer_target_items"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_OBSERVER_TARGET_ITEMS"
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


def append_to_array(t, decl, entries, label):
    """Insert `entries` as extra elements at the end of the brace-initialised array that starts at `decl`."""
    if t.count(decl) != 1:
        raise ValueError(f"{label}: array start found {t.count(decl)} times (expected 1)")
    start = t.index(decl)
    end = t.find("\n}};", start)
    if end < 0:
        raise ValueError(f"{label}: end of the array not found")
    body = t[:end].rstrip()
    if not body.endswith(","):
        body += ","
    return body + "\n" + entries.rstrip("\n") + t[end:]


def t_hpp(t):
    if "Piston, StickyPiston,   // REDSTONE_PISTON_RECIPES" not in t:
        raise ValueError("Piston recipes are missing (CraftRecipeId::StickyPiston)")
    if re.search(r"\bObserverBlock\b|\bTargetBlock\b", t):
        raise ValueError("CraftRecipeId::ObserverBlock / TargetBlock already exist under another marker")
    anchor = "    NoteBlock, DaylightSensor,   // REDSTONE_NOTE_DAYLIGHT_ITEMS\n"
    if anchor not in t:
        anchor = "    Piston, StickyPiston,   // REDSTONE_PISTON_RECIPES\n"
    return rep(t, anchor, anchor + f"    ObserverBlock, TargetBlock,   // {MARK}\n", "enum")


RECIPES = f'''    // {MARK}
    {{CraftRecipeId::ObserverBlock, "Observer",
     {{Block::Cobblestone, CraftItem::None, 6}}, {{Block::Air, CraftItem::RedstoneDust, 3}},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {{}}, redstone::observerBlock(0, false)}},
    {{CraftRecipeId::TargetBlock, "Target",
     {{Block::Air, CraftItem::RedstoneDust, 4}}, {{Block::HayBlock, CraftItem::None, 1}},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {{}}, redstone::targetBlock(0)}}
'''

def _ri(kind):
    return {"C": "RecipeIngredient{Block::Cobblestone, CraftItem::None, 1}",
            "R": "RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1}",
            "H": "RecipeIngredient{Block::HayBlock, CraftItem::None, 1}", "_": "{}"}[kind]


def _pattern(rows):
    cells = ",\n         ".join(", ".join(_ri(c) for c in row) for row in rows)
    return "    {3, 3, false, true, std::array<RecipeIngredient, 9>{{\n         " + cells + "}}}"


PATTERNS = ("    // " + MARK + " (v2): CCC / RRR / CCC   and   _R_ / RHR / _R_\n"
            + _pattern(["CCC", "RRR", "CCC"]) + ",\n" + _pattern(["_R_", "RHR", "_R_"]) + "\n")


def t_cpp(t):
    if "StickyPiston" not in t:
        raise ValueError("Piston recipes are missing")
    t = append_to_array(t, "Recipes{{", RECIPES, "Recipes")
    t = append_to_array(t, "Patterns{{", PATTERNS, "Patterns")
    return t


def t_states(t):
    """Recipes are constexpr, so the helpers used in them must be constexpr too."""
    done = False
    for name in ("observerBlock", "targetBlock", "noteBlockBlock", "daylightSensorBlock"):
        old = f"inline Block {name}("
        if old in t:
            t = t.replace(old, f"constexpr Block {name}(", 1)
            done = True
    if not done and "constexpr Block observerBlock(" not in t:
        raise ValueError("observerBlock not found")
    return t


def t_inv(t):
    return rep(t, 'if (redstone::isRedstoneLamp(block)) return "Redstone Lamp";',
               f'if (redstone::isObserver(block)) return "Observer";   // {MARK}\n'
               '    if (redstone::isTargetBlock(block)) return "Target";\n'
               '    if (redstone::isRedstoneLamp(block)) return "Redstone Lamp";', "name")


def main():
    states = [h for h in Path.cwd().rglob("BlockStates.hpp") if ".before" not in h.name and h.parent.name == "redstone"]
    if len(states) != 1 or "isObserver" not in states[0].read_text(encoding="utf-8"):
        die("apply_observer_target.py (part 1) was not applied.")
    plan = [(states[0], t_states), (locate("Crafting.hpp"), t_hpp), (locate("Crafting.cpp"), t_cpp), (locate("Inventory.cpp"), t_inv)]
    new, done = {}, 0
    for path, fn in plan:
        text = path.read_text(encoding="utf-8")
        if path.name == "BlockStates.hpp":
            try:
                fixed = fn(text)
            except ValueError as e:
                die(f"{path.name}: {e}")
            if fixed == text:
                done += 1
            else:
                new[path] = fixed
            continue
        if MARK in text:
            if path.name == "Crafting.cpp" and "(v2)" not in text:
                die("Crafting.cpp has the recipes of the first (broken) version of this script. Restore first:\n"
                    "  cp src/Crafting.hpp.before_observer_target_items src/Crafting.hpp\n"
                    "  cp src/Crafting.cpp.before_observer_target_items src/Crafting.cpp\n"
                    "  cp src/Inventory.cpp.before_observer_target_items src/Inventory.cpp\n"
                    "then run this script again.")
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
        die("Partly applied already - restore the *.before_observer_target_items files first.")
    for path, text in new.items():
        print(f"{'would change' if DRY else 'changed'}: {path}")
        if not DRY:
            bk = path.with_name(path.name + ".before_observer_target_items")
            if not bk.exists():
                bk.write_bytes(path.read_bytes())
            path.write_text(text, encoding="utf-8")
    print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")


main()
