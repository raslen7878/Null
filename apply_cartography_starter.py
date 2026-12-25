#!/usr/bin/env python3
"""apply_cartography_starter.py

Run from the project root (after apply_cartography_table.py):
    python3 apply_cartography_starter.py

Puts 1 Cartography Table and 16 Paper in the starter items of a NEW player inventory
(the block next to the brewing stand in src/main.cpp). It only applies when there is no saved
inventory yet. Backup: src/main.cpp.before_cartography_starter. Safe to run twice.
"""
import os, shutil, sys

PATH = "src/main.cpp"
OLD = "        if (inventory.add(CraftItem::BrewingStand, 1) != 0) starterItemsReady = false;\n"
NEW = (OLD +
       "        if (inventory.add(Block::CartographyTable, 1) != 0) starterItemsReady = false;   // CARTOGRAPHY_TABLE\n"
       "        if (inventory.add(CraftItem::Paper, 16) != 0) starterItemsReady = false;   // CARTOGRAPHY_TABLE\n")

if not os.path.exists(PATH):
    print("Run from the project root (src/main.cpp not found)."); sys.exit(1)
with open(PATH, encoding="utf-8", newline="") as h:
    text = h.read()
if NEW in text:
    print("Already applied."); sys.exit(0)
if text.count(OLD) != 1:
    print("Nothing was changed: anchor found %d times (expected 1)." % text.count(OLD)); sys.exit(1)
backup = PATH + ".before_cartography_starter"
if not os.path.exists(backup):
    shutil.copy2(PATH, backup)
with open(PATH, "w", encoding="utf-8", newline="") as h:
    h.write(text.replace(OLD, NEW, 1))
print("Done: new players start with 1 Cartography Table and 16 Paper.")
