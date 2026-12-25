#!/usr/bin/env python3
"""STARTER_PUFFER_SADDLE: on every launch top the player up to 8 Pufferfish
and 1 Saddle (new players and existing saves). Run from the project root.
Usage: python3 apply_starter_pufferfish_saddle.py [--dry-run]"""
import sys, shutil
from pathlib import Path

MARK = "STARTER_PUFFER_SADDLE"
dry = "--dry-run" in sys.argv
p = Path("src/main.cpp")
if not p.exists():
    sys.exit(f"{MARK}: src/main.cpp not found - run from the project root. Nothing changed.")
t = p.read_text()
if MARK in t:
    sys.exit(f"{MARK}: already applied. Nothing changed.")
anchor = """    if (!newPlayerInventory && copperBuildingBlocks == 0) {
        inventory.add(Block::CopperBlock, 8);
        inventory.add(Block::CutCopperBlock, 4);
    }
"""
if t.count(anchor) != 1:
    sys.exit(f"{MARK}: anchor (COPPER_GRATE_TEST_KIT block) not found exactly once. Nothing changed.")
new = anchor + """    // STARTER_PUFFER_SADDLE: keep 8 pufferfish and one saddle in the inventory
    // (for nautilus / horse tests); only tops up, never piles up.
    {
        const int pufferHave = inventory.count(CraftItem::Pufferfish);
        if (pufferHave < 8) inventory.add(CraftItem::Pufferfish, 8 - pufferHave);
        if (inventory.count(CraftItem::Saddle) < 1) inventory.add(CraftItem::Saddle, 1);
    }
"""
if dry:
    print(f"{MARK}: dry-run OK, would patch src/main.cpp"); sys.exit(0)
shutil.copy(p, "src/main.cpp.before_puffer_saddle")
p.write_text(t.replace(anchor, new))
print(f"{MARK}: applied. Backup: src/main.cpp.before_puffer_saddle")
