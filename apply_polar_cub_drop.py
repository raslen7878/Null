#!/usr/bin/env python3
"""POLAR_CUB_DROP: a killed polar bear cub drops fish too (0-1 raw cod or salmon).
The adult keeps 0-2. Needs apply_fish_items.py (and apply_polar_bear.py) applied first.
Run from the project root. Backup: PolarBear.cpp.before_polar_cub_drop
"""
import sys
from pathlib import Path

MARK = "POLAR_CUB_DROP"
OLD1 = "        if (!isBaby()) {   // FISH_ITEMS: 0-2 raw cod or salmon (3 cod : 1 salmon)\n"
NEW1 = f"        {{   // FISH_ITEMS + {MARK}: adult 0-2, cub 0-1 raw cod or salmon (3 cod : 1 salmon)\n"
OLD2 = "            const int amount = static_cast<int>((counter >> 16) % 3U);\n"
NEW2 = "            const int amount = static_cast<int>((counter >> 16) % (isBaby() ? 2U : 3U));\n"


def main():
    root = Path.cwd()
    hits = [h for h in root.rglob("PolarBear.cpp") if "build" not in h.parts]
    if len(hits) != 1:
        sys.exit(f"{MARK}: PolarBear.cpp: {len(hits)} candidates - run from the project root.")
    path = hits[0]
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print(f"{MARK}: already patched"); return
    if text.count(OLD1) != 1 or text.count(OLD2) != 1:
        sys.exit(f"{MARK}: nothing changed - apply_fish_items.py must be applied first "
                 "(its polar bear drop block was not found).")
    backup = path.with_name(path.name + ".before_polar_cub_drop")
    if not backup.exists():
        backup.write_text(text, encoding="utf-8")
    path.write_text(text.replace(OLD1, NEW1, 1).replace(OLD2, NEW2, 1), encoding="utf-8")
    print(f"{MARK}: done. Rebuild: cmake --build build")


main()
