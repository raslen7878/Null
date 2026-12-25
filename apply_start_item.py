#!/usr/bin/env python3
"""apply_start_item.py - start every game with Flint and Steel in the inventory.

At startup, after the inventory is loaded, if you carry no Flint and Steel one is put in
the first free hotbar slot (or the main inventory when the hotbar is full).
  default             : every launch (a lost one comes back next time)
  --only-new-world    : only when the world has no saved inventory yet
  --undo              : puts main.cpp back as it was before this script

Run from the project root:
    python3 apply_start_item.py
    python3 apply_start_item.py --only-new-world
    python3 apply_start_item.py --undo
Backup: src/main.cpp.before_start_item
"""
import argparse
import shutil
import sys
from pathlib import Path

ANCHOR = "    SurvivalStats survival;\n"
MARKER = "START ITEM"

CODE = """    // START ITEM: carry Flint and Steel ({when}).
    if (inventoryLoaded{extra} && inventory.count(CraftItem::FlintAndSteel) == 0) {{
        bool givenStartItem = false;
        for (std::size_t slot = Inventory::MainSlotCount;
             slot < Inventory::SlotCount && !givenStartItem; ++slot) {{
            if (inventory.slot(slot).empty()) {{
                givenStartItem = inventory.setSlot(
                    slot, {{Block::Air, 1, ToolType::None, 0, CraftItem::FlintAndSteel}});
            }}
        }}
        if (!givenStartItem) inventory.add(CraftItem::FlintAndSteel, 1);
    }}
"""


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--only-new-world", action="store_true")
    parser.add_argument("--undo", action="store_true")
    args = parser.parse_args()
    path = args.root.resolve() / "src" / "main.cpp"
    backup = path.with_name("main.cpp.before_start_item")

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
    path.write_text(text.replace(ANCHOR, CODE.format(when=when, extra=extra) + ANCHOR),
                    encoding="utf-8")
    print(f"Done ({when}). Rebuild:  cmake --build build")
    return 0


if __name__ == "__main__":
    sys.exit(main())
