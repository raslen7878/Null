#!/usr/bin/env python3
"""REDSTONE_PISTON_NAMES: item names "Piston" / "Sticky Piston" in src/Inventory.cpp (next to the repeater name).
Run from the project root. --dry-run supported. Idempotent (marker REDSTONE_PISTON_NAMES). Backup Inventory.cpp.before_piston_names"""
import sys
from pathlib import Path

MARK = "REDSTONE_PISTON_NAMES"
DRY = "--dry-run" in sys.argv
hits = [h for h in Path.cwd().rglob("Inventory.cpp") if not any(p.startswith("build") for p in h.parts)
        and ".before" not in h.name and h.parent.name == "src"]
if len(hits) != 1:
    sys.exit(f"{MARK}: nothing changed. Inventory.cpp: {len(hits)} candidates - run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK in t:
    sys.exit(f"{MARK}: already applied, nothing to do.")
a = '    if (redstone::isRepeater(block)) return "Redstone Repeater";\n'
if t.count(a) != 1:
    sys.exit(f"{MARK}: nothing changed. Anchor for the repeater name found {t.count(a)} times (expected 1).")
if "REDSTONE_PISTON" not in (p.parent / "redstone" / "BlockStates.hpp").read_text(encoding="utf-8"):
    sys.exit(f"{MARK}: nothing changed. apply_piston_core.py has not been applied.")
new = (f"    if (redstone::isPiston(block)) return redstone::pistonSticky(block) ? \"Sticky Piston\" : \"Piston\";   // {MARK}\n"
       + a)
print(f"{'would change' if DRY else 'changed'}: {p}")
if not DRY:
    bk = p.with_name(p.name + ".before_piston_names")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t.replace(a, new, 1), encoding="utf-8")
