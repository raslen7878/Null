#!/usr/bin/env python3
"""HOPPER_KIT: on every launch, top the inventory up to 4 hoppers and 2 chests (test kit).

Same style as the other STARTER_* / REDSTONE_KIT blocks in main.cpp: it only tops up (never piles
up). Remove the block when you are done testing.

Run from the project root:  python3 apply_hopper_kit.py [--root DIR]
Backup: main.cpp.before_hopper_kit
"""
import argparse
import pathlib
import shutil

OLD = ("        if (arrowsHave < 16) inventory.add(CraftItem::Arrow, 16 - arrowsHave);\n"
       "    }\n"
       "    SurvivalStats survival;\n")
NEW = ("        if (arrowsHave < 16) inventory.add(CraftItem::Arrow, 16 - arrowsHave);\n"
       "    }\n"
       "    // HOPPER_KIT: hopper test kit - top up to 4 hoppers and 2 chests (remove when done).\n"
       "    {\n"
       "        if (inventory.count(CraftItem::Hopper) < 4)\n"
       "            inventory.add(CraftItem::Hopper, 4 - inventory.count(CraftItem::Hopper));\n"
       "        if (inventory.count(CraftItem::Chest) < 2)\n"
       "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
       "    }\n"
       "    SurvivalStats survival;\n")

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=".")
root = pathlib.Path(parser.parse_args().root).resolve()
path = root / "src" / "main.cpp"
text = path.read_text(encoding="utf-8")
if "HOPPER_KIT" in text:
    raise SystemExit("main.cpp: already patched")
if "CraftItem::Hopper" not in text and not (root / "src" / "Inventory.hpp").read_text(encoding="utf-8").count("Hopper"):
    raise SystemExit("CraftItem::Hopper does not exist: run apply_hopper_block.py first")
if text.count(OLD) != 1:
    raise SystemExit(f"main.cpp: anchor expected 1x, found {text.count(OLD)}x. Nothing written.")
backup = path.with_name("main.cpp.before_hopper_kit")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path, "- rebuild and you start with 4 hoppers and 2 chests")
