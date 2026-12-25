#!/usr/bin/env python3
"""apply_iron_start.py - always have 3 Iron Ingots in the inventory.

At startup, after the inventory is loaded, if you carry fewer than 3 Iron Ingots the
missing ones are added (stacks together with the ones you already have).
  default             : every launch (spent ingots come back to 3 next launch)
  --only-new-world    : only when the world has no saved inventory yet
  --amount N          : give N ingots instead of 3
  --undo              : puts main.cpp back as it was before this script

Run from the project root:
    python3 apply_iron_start.py
    python3 apply_iron_start.py --only-new-world
    python3 apply_iron_start.py --amount 5
    python3 apply_iron_start.py --undo
Backup: src/main.cpp.before_iron_start
"""
import argparse
import shutil
import sys
from pathlib import Path

ANCHOR = "    SurvivalStats survival;\n"
MARKER = "START IRON"

CODE = """    // START IRON: carry at least {amount} Iron Ingots ({when}).
    if (inventoryLoaded{extra}) {{
        const int missingIron = {amount} - inventory.count(CraftItem::IronIngot);
        if (missingIron > 0 && inventory.add(CraftItem::IronIngot, missingIron) != 0) {{
            std::cerr << "Could not give the start Iron Ingots (inventory full)\\n";
        }}
    }}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--only-new-world", action="store_true")
    parser.add_argument("--amount", type=int, default=3)
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    path = args.root.resolve() / "src" / "main.cpp"
    backup = path.with_name("main.cpp.before_iron_start")

    if args.undo:
        if not backup.exists():
            print("Nothing to undo: no backup found.")
            return 1
        shutil.copy2(backup, path)
        print("main.cpp restored from", backup.name)
        return 0

    if not path.exists():
        print("src/main.cpp not found (run from the project root)")
        return 1
    if not 1 <= args.amount <= 64:
        print("--amount must be between 1 and 64")
        return 1
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied (use --undo first to change the mode).")
        return 0
    if text.count(ANCHOR) != 1:
        print("NOTHING CHANGED: the line 'SurvivalStats survival;' was not found exactly "
              "once. Send me src/main.cpp.")
        return 1
    if "inventorySaveExists" not in text or "inventoryLoaded" not in text:
        print("NOTHING CHANGED: main.cpp has no inventoryLoaded / inventorySaveExists.")
        return 1

    when = "only in a new world" if args.only_new_world else "every launch"
    extra = " && !inventorySaveExists" if args.only_new_world else ""
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(
        text.replace(ANCHOR,
                     CODE.format(amount=args.amount, when=when, extra=extra) + ANCHOR),
        encoding="utf-8")
    print(f"Done ({when}, {args.amount} Iron Ingots). Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
