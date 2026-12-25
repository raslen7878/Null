#!/usr/bin/env python3
"""Turns the chest's top texture over (it was upside down). Needs apply_chest_minecart.py first.

Run from the project root:  python3 apply_chest_minecart_top.py          (apply)
                            python3 apply_chest_minecart_top.py --undo   (restore)
"""
import re
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("Minecart.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/.../Minecart.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_chest_top")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "CHEST_TOP" in text:
    sys.exit("Already applied.")
HELPER = ("ModelPart part(Vec3 pivot, Vec3 lo, Vec3 hi, int u, int v) {\n"
          "    return ModelPart{pivot, lo, hi, u, v};\n}\n")
if text.count(HELPER) != 1:
    sys.exit("part() helper not found. Nothing was changed.")
text = text.replace(HELPER, HELPER +
    "// CHEST_TOP: the chest skin has its top and bottom faces upside down.\n"
    "ModelPart flipped(ModelPart p) {\n    p.flipTopBottomV = true;\n    return p;\n}\n")

pattern = re.compile(r"(chestModel = std::make_unique<SkinModel>\(.*?std::vector<ModelPart>\{)"
                     r"(part\([^\n]*\),)(\s+)(part\([^\n]*\))\},", re.S)
text, count = pattern.subn(lambda m: m.group(1) + "flipped(" + m.group(2)[:-1] + ")," +
                           m.group(3) + "flipped(" + m.group(4) + ")},", text)
if count != 1:
    sys.exit("Chest model code not found. Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
