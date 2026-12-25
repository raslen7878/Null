#!/usr/bin/env python3
"""HOPPER_FURNACE_OUT: a hopper under a furnace / blast furnace / smoker takes the finished item
(the output slot) out of it, one item per 0.4 s, like vanilla.

Adds one branch to the hopper tick that apply_hopper_transfer.py put in main.cpp.
Run from the project root, AFTER apply_hopper_transfer.py:  python3 apply_hopper_furnace_out.py [--root DIR]
Backup: main.cpp.before_hopper_furnace_out
"""
import argparse
import pathlib
import shutil

TAG = "HOPPER_FURNACE_OUT"
OLD = ("                                     redstone::isHopper(above) ? HopperSlotCount : ChestSlotCount,\n"
       "                                     hopper, HopperSlotCount);\n"
       "                    } else {\n"
       "                        droppedItems.takeOneWith(\n")
NEW = ("                                     redstone::isHopper(above) ? HopperSlotCount : ChestSlotCount,\n"
       "                                     hopper, HopperSlotCount);\n"
       "                    } else if (isFurnaceLikeBlock(above)) {   // HOPPER_FURNACE_OUT: the finished item\n"
       "                        if (FurnaceState* furnace = furnaces.find(key.x, key.y + 1, key.z)) {\n"
       "                            if (!furnace->output.empty()) {\n"
       "                                ItemStack one = furnace->output;\n"
       "                                one.count = 1;\n"
       "                                if (chestInsertOne(hopper, HopperSlotCount, one)\n"
       "                                    && --furnace->output.count <= 0) {\n"
       "                                    furnace->output = {};\n"
       "                                }\n"
       "                            }\n"
       "                        }\n"
       "                    } else {\n"
       "                        droppedItems.takeOneWith(\n")

parser = argparse.ArgumentParser()
parser.add_argument("--root", default=".")
root = pathlib.Path(parser.parse_args().root).resolve()
path = root / "src" / "main.cpp"
text = path.read_text(encoding="utf-8")
if TAG in text:
    raise SystemExit("main.cpp: already patched")
if "HOPPER_TRANSFER" not in text:
    raise SystemExit("main.cpp has no HOPPER_TRANSFER block: run apply_hopper_transfer.py first. Nothing changed.")
if text.count(OLD) != 1:
    raise SystemExit(f"main.cpp: anchor expected 1x, found {text.count(OLD)}x. Nothing changed.")
backup = path.with_name("main.cpp.before_hopper_furnace_out")
if not backup.exists():
    shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path, "- a hopper under a furnace now takes its output")
