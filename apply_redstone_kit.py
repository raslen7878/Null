#!/usr/bin/env python3
"""REDSTONE_KIT: bigger redstone test kit at start (top-up on every launch, never piles up; remove the block when done):
 64 redstone dust, 8 pistons, 8 sticky pistons, 16 redstone blocks, 6 levers, 4 repeaters, 4 redstone torches, 4 lamps,
 Goes right before the "PLAYER_BOW / STARTER_BOW" comment in src/main.cpp.
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_KIT). Backup main.cpp.before_redstone_kit"""
import sys
from pathlib import Path

MARK = "REDSTONE_KIT"
DRY = "--dry-run" in sys.argv
hits = [h for h in Path.cwd().rglob("main.cpp") if h.parent.name == "src" and ".before" not in h.name
        and not any(p.startswith("build") for p in h.parts)]
if len(hits) != 1:
    sys.exit(f"{MARK}: nothing changed. main.cpp: {len(hits)} candidates - run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    sys.exit(f"{MARK}: already applied, nothing to do.")
anchor = "    // PLAYER_BOW / STARTER_BOW"
if t.count(anchor) != 1:
    sys.exit(f"{MARK}: nothing changed. Anchor '{anchor.strip()}' found {t.count(anchor)} times (expected 1).")
if "redstone::pistonBlock" not in t:
    print("note: piston kit from apply_piston_place.py not found; pistons are added here anyway.")
blocks = [("redstone::pistonBlock(1, false, false)", 8), ("redstone::pistonBlock(1, true, false)", 8),
          ("Block::RedstoneBlock", 16), ("Block::RedstoneLeverFloorXOff", 6), ("Block::RedstoneLamp", 4),
          ("redstone::repeaterBlock(redstone::RepeaterFacing::North, 1, false)", 4),
          ("redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true)", 4)]
code = f"    // {MARK}: redstone test kit (top-up on every launch; remove this block when done).\n    {{\n"
code += "        if (inventory.count(CraftItem::RedstoneDust) < 64) inventory.add(CraftItem::RedstoneDust, 64 - inventory.count(CraftItem::RedstoneDust));\n"
for b, n in blocks:
    code += f"        if (inventory.count({b}) < {n}) inventory.add({b}, {n} - inventory.count({b}));\n"
code += "    }\n"
print(f"{'would change' if DRY else 'changed'}: {p}")
if not DRY:
    bk = p.with_name(p.name + ".before_redstone_kit")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t.replace(anchor, code + anchor, 1), encoding="utf-8")
