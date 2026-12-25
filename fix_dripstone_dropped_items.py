#!/usr/bin/env python3
"""Fixes "Could not initialize dropped-item renderer" after apply_dripstone_blocks.py.

Cause: DroppedItems::initializeRenderer only reports success when EVERY block id from 1
up to the last one has a model. apply_dripstone_blocks.py skipped the ids between
DeepslateGoldOre and DripstoneBlock, so the check failed. This removes the skip, so a
(never used) cube model is also built for those ids, like for all the other blocks.

Usage: python3 fix_dripstone_dropped_items.py        (project root; idempotent)
Backup: DroppedItems.cpp.before_dripstone_fix
"""
import shutil
import sys
from pathlib import Path

SKIP = (
    "        // DRIPSTONE: the ids in between (flowing water, crops...) never drop.\n"
    "        if (blockId > static_cast<int>(Block::DeepslateGoldOre)\n"
    "            && blockId < static_cast<int>(Block::DripstoneBlock)) continue;\n"
)


def main():
    path = Path("src") / "DroppedItems.cpp"
    if not path.exists():
        hits = [p for p in Path(".").rglob("DroppedItems.cpp") if "build" not in p.parts]
        if len(hits) != 1:
            print("ERROR: DroppedItems.cpp not found - run from the project root")
            return 1
        path = hits[0]
    text = path.read_text(encoding="utf-8")
    if SKIP not in text:
        print("Nothing to fix (the skip lines are not there).")
        return 0
    if text.count(SKIP) != 1:
        print("ERROR: the skip block was found more than once; not touching the file.")
        return 1
    backup = path.with_name(path.name + ".before_dripstone_fix")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text.replace(SKIP, "", 1), encoding="utf-8")
    print("fixed %s - rebuild the game." % path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
