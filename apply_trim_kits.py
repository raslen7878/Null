#!/usr/bin/env python3
"""TRIM_KITS: frees inventory slots at start by removing old test kits from main.cpp:
 * STARTER_PUFFER_SADDLE (8 pufferfish + saddle)      * STARTER_BLACKSTONE (blackstone + netherrack)
 * the first piston kit (REDSTONE_PISTON_PLACE; REDSTONE_KIT already gives the same things)
 and makes the dispenser kit 1 dispenser + 1 dropper.
Options: --keep-nether keeps the blackstone/netherrack kit. --keep-puffer keeps the puffer/saddle kit.
Run from the project root. --dry-run supported. Idempotent (marker TRIM_KITS). Backup main.cpp.before_trim_kits"""
import sys
from pathlib import Path

MARK = "TRIM_KITS"
DRY = "--dry-run" in sys.argv
hits = [h for h in Path.cwd().rglob("main.cpp") if h.parent.name == "src" and ".before" not in h.name
        and not any(p.startswith("build") for p in h.parts)]
if len(hits) != 1:
    sys.exit(f"{MARK}: nothing changed. main.cpp: {len(hits)} candidates - run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    sys.exit(f"{MARK}: already applied, nothing to do.")

PUFFER = '''    // STARTER_PUFFER_SADDLE: keep 8 pufferfish and one saddle in the inventory
    // (for nautilus / horse tests); only tops up, never piles up.
    {
        const int pufferHave = inventory.count(CraftItem::Pufferfish);
        if (pufferHave < 8) inventory.add(CraftItem::Pufferfish, 8 - pufferHave);
        if (inventory.count(CraftItem::Saddle) < 1) inventory.add(CraftItem::Saddle, 1);
    }
'''
BLACK = '''    // STARTER_BLACKSTONE: test blocks for the Nether (top-up, never piles up; remove when done).
    {
    if (inventory.count(Block::Blackstone) < 32) inventory.add(Block::Blackstone, 32 - inventory.count(Block::Blackstone));
    if (inventory.count(Block::Netherrack) < 16) inventory.add(Block::Netherrack, 16 - inventory.count(Block::Netherrack));
    }
'''
PISTON = '''    // REDSTONE_PISTON_PLACE: piston test kit
    if (inventory.count(redstone::pistonBlock(1, false, false)) < 4) inventory.add(redstone::pistonBlock(1, false, false), 4 - inventory.count(redstone::pistonBlock(1, false, false)));
    if (inventory.count(redstone::pistonBlock(1, true, false)) < 4) inventory.add(redstone::pistonBlock(1, true, false), 4 - inventory.count(redstone::pistonBlock(1, true, false)));
    if (inventory.count(Block::RedstoneBlock) < 4) inventory.add(Block::RedstoneBlock, 4 - inventory.count(Block::RedstoneBlock));
    if (inventory.count(Block::RedstoneLeverFloorXOff) < 2) inventory.add(Block::RedstoneLeverFloorXOff, 2 - inventory.count(Block::RedstoneLeverFloorXOff));
'''
DISP = '''        if (inventory.count(redstone::dispenserBlock(false, 0, false)) < 4)
            inventory.add(redstone::dispenserBlock(false, 0, false), 4 - inventory.count(redstone::dispenserBlock(false, 0, false)));
        if (inventory.count(redstone::dispenserBlock(true, 0, false)) < 4)
            inventory.add(redstone::dispenserBlock(true, 0, false), 4 - inventory.count(redstone::dispenserBlock(true, 0, false)));
'''
DISP1 = DISP.replace("< 4)", "< 1)").replace("4 - ", "1 - ")

jobs = [("dispenser kit", DISP, DISP1, False)]
jobs.append(("piston kit", PISTON, f"    // {MARK}: the first piston kit was removed (REDSTONE_KIT gives the same)\n", False))
if "--keep-puffer" not in sys.argv:
    jobs.append(("puffer kit", PUFFER, f"    // {MARK}: puffer/saddle kit removed\n", False))
if "--keep-nether" not in sys.argv:
    jobs.append(("blackstone kit", BLACK, f"    // {MARK}: blackstone/netherrack kit removed\n", False))

new = t
for label, old, rep, required in jobs:
    n = new.count(old)
    if n == 1:
        new = new.replace(old, rep, 1)
        print(f"{'would change' if DRY else 'changed'}: {label}")
    elif required:
        sys.exit(f"{MARK}: nothing changed. {label}: block found {n} times (expected 1).")
    else:
        print(f"skipped: {label} (found {n} times - already removed or edited by hand)")
if new == t:
    sys.exit(f"{MARK}: nothing to change (the kits are already removed or edited by hand).")
if DRY:
    print(f"{MARK}: dry run only.")
    sys.exit(0)
bk = p.with_name(p.name + ".before_trim_kits")
if not bk.exists():
    bk.write_bytes(p.read_bytes())
p.write_text(new + f"// {MARK}\n" if False else new.replace("    SurvivalStats survival;\n", f"    // {MARK}\n    SurvivalStats survival;\n", 1), encoding="utf-8")
print(f"{MARK}: done. Now run cbuild.")
