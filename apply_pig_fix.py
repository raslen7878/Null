#!/usr/bin/env python3
"""apply_pig_fix.py - fixes the pig model (body was rotated twice).

Run from the project root:  python3 apply_pig_fix.py
Backup: PigModel.cpp.before_pig_fix
"""
import glob
import re
import shutil
import sys

matches = glob.glob("**/entities/mobs/passive/pig/PigModel.cpp", recursive=True)
if not matches:
    sys.exit("PigModel.cpp not found - run this from the project root")
path = matches[0]
src = open(path, encoding="utf-8").read()

# Same layout as CowModel: values are Minecraft's pig model converted to this
# project's coordinates (y up, z forward). The body box is stored un-rotated
# (long axis on Y) because Pig::draw already rotates Body by 90 degrees.
NEW = {
    "Head": "parts[PigModel::Head] = {{0.0f, 12.0f, 6.0f}, {-4.0f, -4.0f, 0.0f},\n"
            "                             {4.0f, 4.0f, 8.0f}, 0, 0};",
    "Snout": "parts[PigModel::Snout] = {{0.0f, 12.0f, 6.0f}, {-2.0f, -3.0f, 8.0f},\n"
             "                              {2.0f, 0.0f, 9.0f}, 16, 16};",
    "Body": "parts[PigModel::Body] = {{0.0f, 13.0f, -2.0f}, {-5.0f, -6.0f, -1.0f},\n"
            "                             {5.0f, 10.0f, 7.0f}, 28, 8};",
    "RightHindLeg": "parts[PigModel::RightHindLeg] = {{-3.0f, 6.0f, -7.0f},\n"
                    "                                     {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f},\n"
                    "                                     0, 16};",
    "LeftHindLeg": "parts[PigModel::LeftHindLeg] = {{3.0f, 6.0f, -7.0f},\n"
                   "                                    {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f},\n"
                   "                                    0, 16};",
}

shutil.copyfile(path, path + ".before_pig_fix")

for name, text in NEW.items():
    pattern = re.compile(r"parts\[PigModel::%s\]\s*=\s*\{.*?\};" % name, re.S)
    src, n = pattern.subn(lambda _m, t=text: t, src, count=1)
    if n != 1:
        sys.exit("Could not patch part '%s' (file left untouched, backup kept)" % name)

open(path, "w", encoding="utf-8").write(src)
print("Patched", path)
print("Rebuild:  cmake --build build -j")
