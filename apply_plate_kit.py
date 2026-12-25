#!/usr/bin/env python3
"""PLATE_KIT: you start (every launch, top-up) with one pressure plate of EVERY type (16 kinds:
oak ... bamboo, crimson, warped, polished blackstone, stone, light/heavy weighted) to check their textures.
Edits src/main.cpp (inserted before the bow test kit). Remove the block when done.
Run from the project root. --dry-run supported. Idempotent (marker PLATE_KIT). Backup: main.cpp.before_plate_kit"""
import sys
from pathlib import Path

MARK = "PLATE_KIT"
DRY = "--dry-run" in sys.argv
ANCHOR = "    // PLAYER_BOW / STARTER_BOW: test kit"
BLOCK = f'''    // {MARK}: one pressure plate of every type (top-up on every launch; remove this block when done).
    {{
        for (int plateVariant = 0; plateVariant <= static_cast<int>(redstone::PressurePlateVariant::HeavyWeighted); ++plateVariant) {{
            const Block plateItem = redstone::pressurePlateBlock(static_cast<redstone::PressurePlateVariant>(plateVariant), 0);
            if (inventory.count(plateItem) < 1) inventory.add(plateItem, 1);
        }}
    }}
'''
hits = [h for h in Path.cwd().rglob("main.cpp") if h.parent.name == "src" and ".before" not in h.name
        and not any(p.startswith("build") for p in h.parts) and "nether" not in h.parts]
if len(hits) != 1:
    sys.exit(f"{MARK}: nothing changed. main.cpp: {len(hits)} candidates - run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    sys.exit(f"{MARK}: already applied, nothing to do.")
if t.count(ANCHOR) != 1:
    sys.exit(f"{MARK}: nothing changed. anchor found {t.count(ANCHOR)} times (expected 1).")
print(f"{'would change' if DRY else 'changed'}: {p}")
if not DRY:
    bk = p.with_name("main.cpp.before_plate_kit")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t.replace(ANCHOR, BLOCK + ANCHOR, 1), encoding="utf-8")
print(f"{MARK}: {'dry run only' if DRY else 'done'}. Rebuild.")
