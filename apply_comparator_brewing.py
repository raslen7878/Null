#!/usr/bin/env python3
"""COMPARATOR_BREWING: a comparator reads a brewing stand (5 slots), like it already reads
chests, barrels, hoppers, dispensers, composters and furnaces.

One line in the comparator callback in main.cpp. Run from the project root:
    python3 apply_comparator_brewing.py [--root DIR]        Backup: main.cpp.before_comparator_brewing
"""
import argparse
import pathlib
import shutil

TAG = "COMPARATOR_BREWING"
OLD = "                else if (redstone::isDispenser(container)) capacity = DispenserSlotCount;\n"
NEW = (OLD +
       "                else if (container == Block::BrewingStand) capacity = 5;   // COMPARATOR_BREWING\n")

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=".")
root = pathlib.Path(parser.parse_args().root).resolve()
path = root / "src" / "main.cpp"
text = path.read_text(encoding="utf-8")
if TAG in text:
    raise SystemExit("main.cpp: already patched")
if text.count(OLD) != 1:
    raise SystemExit(f"main.cpp: anchor expected 1x, found {text.count(OLD)}x. Nothing changed.\n{OLD}")
backup = path.with_name("main.cpp.before_comparator_brewing")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path, "- a comparator now reads a brewing stand")
