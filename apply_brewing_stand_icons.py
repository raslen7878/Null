#!/usr/bin/env python3
"""BREWING_STAND_ICONS: draws the brewing stand as a flat item icon in the hotbar and the
inventory (InventoryUI.cpp), and plays the placing sound for it (main.cpp).

Run from the project root:  python3 apply_brewing_stand_icons.py [--root DIR]
All-or-nothing; backups are <file>.before_brewing_stand_icons.
"""
import argparse
import pathlib
import shutil
import sys

TAG = "BREWING_STAND_ICONS"

EDITS = {
    "InventoryUI.cpp": [
        ("        || item == CraftItem::Brick || item == CraftItem::FlowerPot\n"
         "        || isDoorItem(item)) {   // WOOD_DOORS\n",
         "        || item == CraftItem::Brick || item == CraftItem::FlowerPot\n"
         "        || item == CraftItem::BrewingStand   // BREWING_STAND_ICONS\n"
         "        || isDoorItem(item)) {   // WOOD_DOORS\n"),
        ("                : item == CraftItem::FlowerPot ? UiTextureTile::FlowerPot\n"
         "                : doorItemUiTile(item)));\n",
         "                : item == CraftItem::FlowerPot ? UiTextureTile::FlowerPot\n"
         "                : item == CraftItem::BrewingStand ? UiTextureTile::BrewingStand\n"
         "                : doorItemUiTile(item)));\n"),
    ],
    "main.cpp": [
        ("                            } else if (held.craftItem == CraftItem::FlowerPot) {\n"
         "                                placedBlock = Block::FlowerPot;\n"
         "                            }\n",
         "                            } else if (held.craftItem == CraftItem::FlowerPot) {\n"
         "                                placedBlock = Block::FlowerPot;\n"
         "                            } else if (held.craftItem == CraftItem::BrewingStand) {\n"
         "                                placedBlock = Block::BrewingStand;   // BREWING_STAND_ICONS\n"
         "                            }\n"),
    ],
}


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", ".git") for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    raise SystemExit(f"Could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()

    results = {}
    for name, edits in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for index, (old, new) in enumerate(edits, 1):
            count = text.count(old)
            if count != 1:
                raise SystemExit(f"{path}: edit {index} matches {count} times "
                                 f"(expected 1). Nothing written.\n--- anchor ---\n{old}")
            text = text.replace(old, new)
        results[path] = text

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_brewing_stand_icons")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print("Done. Rebuild.")


if __name__ == "__main__":
    sys.exit(main())
