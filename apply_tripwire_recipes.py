#!/usr/bin/env python3
"""TRIPWIRE_RECIPES: you can craft the tripwire hook and the trapped chest.

  * Tripwire Hook : iron ingot / stick / planks in a column (any planks) -> 2 hooks
  * Trapped Chest : a chest + a tripwire hook, anywhere in the grid (shapeless) -> 1 trapped chest

They are added with the same addExtra() helper the barrel / composter / blast furnace recipes use,
at the very END of that list, so no existing recipe id shifts.

Run from the project root, AFTER apply_tripwire.py and apply_trapped_chest.py:
    python3 apply_tripwire_recipes.py [--root DIR]        Backup: Crafting.cpp.before_tripwire_recipes
"""
import argparse
import pathlib
import shutil

TAG = "TRIPWIRE_RECIPES"
OLD = ("        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n"
       "            result.recipes[index].displayName = result.names[index].c_str();\n")
NEW = ("        // TRIPWIRE_RECIPES: iron / stick / planks in a column -> 2 hooks; chest + hook -> trapped chest\n"
       "        const Block tripwireHookItem = redstone::tripwireHookBlock(0, false, false);\n"
       "        addExtra(\"Tripwire Hook\", {iron, itemIngredient(CraftItem::Stick), plank},\n"
       "                 1, 3, {{1, 2, 3, 0, 0, 0, 0, 0, 0}}, tripwireHookItem, 2);\n"
       "        addExtra(\"Trapped Chest\", {itemIngredient(CraftItem::Chest), blockIngredient(tripwireHookItem)},\n"
       "                 2, 1, {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, Block::TrappedChest, 1, true);\n"
       + OLD)


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) != 1:
        raise SystemExit(f"could not find a unique {name} (found {len(hits)}). Nothing changed.")
    return hits[0]


parser = argparse.ArgumentParser()
parser.add_argument("--root", default=".")
root = pathlib.Path(parser.parse_args().root).resolve()
if "isTripwireHook" not in find_file(root, "BlockStates.hpp").read_text(encoding="utf-8"):
    raise SystemExit("BlockStates.hpp has no isTripwireHook: run apply_tripwire.py first. Nothing changed.")
if "TrappedChest" not in find_file(root, "Chunk.hpp").read_text(encoding="utf-8"):
    raise SystemExit("Chunk.hpp has no TrappedChest: run apply_trapped_chest.py first. Nothing changed.")
path = find_file(root, "Crafting.cpp")
text = path.read_text(encoding="utf-8")
if TAG in text:
    raise SystemExit("Crafting.cpp: already patched")
for needed in ("const RecipeIngredient plank = ", "const RecipeIngredient iron = ", "const auto addExtra = "):
    if needed not in text:
        raise SystemExit(f"Crafting.cpp: '{needed}' not found (the recipe builder changed). Nothing changed.")
if text.count(OLD) != 1:
    raise SystemExit(f"Crafting.cpp: anchor expected 1x, found {text.count(OLD)}x. Nothing changed.")
backup = path.with_name("Crafting.cpp.before_tripwire_recipes")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path, "- tripwire hook and trapped chest are craftable")
