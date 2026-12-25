#!/usr/bin/env python3
"""LAVA_FALL_FIX: falling lava (waterfall of lava) in the overworld.
 - a falling cell above another falling cell no longer spreads sideways at every height
 - lava that lands spreads normally (its side flows no longer dry up at once)
Edits src/LavaFlow.hpp. Run from the project root. --dry-run supported. Idempotent (marker LAVA_FALL_FIX).
Backup: LavaFlow.hpp.before_lava_fall_fix"""
import sys
from pathlib import Path

MARK = "LAVA_FALL_FIX"
DRY = "--dry-run" in sys.argv
path = Path("src/LavaFlow.hpp")
if not path.exists():
    sys.exit(f"{MARK}: nothing changed. src/LavaFlow.hpp not found - run from the project root.")
t = path.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied, nothing to do.")
    sys.exit(0)
old1 = "            if (neighbour == Block::LavaFall) continue;   // falling lava feeds the cell below, not the sides\n"
new1 = ("            if (neighbour == Block::LavaFall) {   // " + MARK + ": it feeds the sides only where it lands\n"
        "                Block under = Block::Air;\n"
        "                if (!world.tryGetBlockAtWorld(x + direction[0], y - 1, z + direction[1], under)\n"
        "                    || canFlowInto(under, 4) || isAnyLava(under)) {\n"
        "                    continue;\n"
        "                }\n"
        "            }\n")
old2 = "        const int outgoing = here == Block::LavaFall ? 3 : amount(here) - 1;\n"
new2 = ("        if (below == Block::LavaFall) return;   // " + MARK + ": already pouring down\n" + old2)
for label, old in (("falling neighbour", old1), ("outgoing", old2)):
    if t.count(old) != 1:
        sys.exit(f"{MARK}: nothing changed. anchor '{label}' found {t.count(old)} times (expected 1).")
t = t.replace(old1, new1, 1).replace(old2, new2, 1)
if DRY:
    print(f"{MARK}: dry run OK.")
else:
    bk = path.with_name("LavaFlow.hpp.before_lava_fall_fix")
    if not bk.exists():
        bk.write_bytes(path.read_bytes())
    path.write_text(t, encoding="utf-8")
    print(f"{MARK}: done. Rebuild with cbuild.")
