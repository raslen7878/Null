#!/usr/bin/env python3
"""HOPPER_DISPENSER: hoppers work with dispensers and droppers.

  * a hopper whose spout points at a dispenser / dropper fills it (9 slots)
  * a hopper under a dispenser / dropper empties it, one item per 0.4 s
So hopper -> dropper -> hopper chains and the usual item machines work.

Adds two branches to the hopper tick in main.cpp. Run from the project root, AFTER
apply_hopper_transfer.py:   python3 apply_hopper_dispenser.py [--root DIR]
Backup: main.cpp.before_hopper_dispenser
"""
import argparse
import pathlib
import shutil

TAG = "HOPPER_DISPENSER"
EDITS = [
    ("                        } else if (targetBlock == Block::Chest || isBarrelBlock(targetBlock)) {\n"
     "                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz), ChestSlotCount);\n",
     "                        } else if (redstone::isDispenser(targetBlock)) {   // HOPPER_DISPENSER\n"
     "                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz), DispenserSlotCount);\n"
     "                        } else if (targetBlock == Block::Chest || isBarrelBlock(targetBlock)) {\n"
     "                            chestMoveOne(hopper, HopperSlotCount, chests.open(tx, ty, tz), ChestSlotCount);\n"),
    ("                    if (redstone::isHopper(above) || above == Block::Chest || isBarrelBlock(above)) {\n"
     "                        chestMoveOne(chests.open(key.x, key.y + 1, key.z),\n"
     "                                     redstone::isHopper(above) ? HopperSlotCount : ChestSlotCount,\n"
     "                                     hopper, HopperSlotCount);\n",
     "                    if (redstone::isHopper(above) || redstone::isDispenser(above)   // HOPPER_DISPENSER\n"
     "                        || above == Block::Chest || isBarrelBlock(above)) {\n"
     "                        chestMoveOne(chests.open(key.x, key.y + 1, key.z),\n"
     "                                     redstone::isHopper(above) ? HopperSlotCount\n"
     "                                         : redstone::isDispenser(above) ? DispenserSlotCount\n"
     "                                         : ChestSlotCount,\n"
     "                                     hopper, HopperSlotCount);\n"),
]

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=".")
root = pathlib.Path(parser.parse_args().root).resolve()
path = root / "src" / "main.cpp"
text = path.read_text(encoding="utf-8")
if TAG in text:
    raise SystemExit("main.cpp: already patched")
if "HOPPER_TRANSFER" not in text:
    raise SystemExit("main.cpp has no HOPPER_TRANSFER block: run apply_hopper_transfer.py first. Nothing changed.")
for old, _ in EDITS:
    if text.count(old) != 1:
        raise SystemExit(f"main.cpp: anchor expected 1x, found {text.count(old)}x. Nothing changed.\n{old}")
for old, new in EDITS:
    text = text.replace(old, new)
backup = path.with_name("main.cpp.before_hopper_dispenser")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path, "- hoppers now fill and empty dispensers / droppers")
