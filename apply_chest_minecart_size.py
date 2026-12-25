#!/usr/bin/env python3
"""Chest inside the minecart at 3/4 size, like Minecraft. Needs apply_chest_minecart.py first.

Run from the project root:  python3 apply_chest_minecart_size.py          (apply)
                            python3 apply_chest_minecart_size.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = list(Path("src").rglob("Minecart.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/.../Minecart.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_chest_size")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

OLD = ("        std::vector<ModelPart>{part({0, 0, 0}, {-7, 3, -7}, {7, 13, 7}, 0, 19),\n"
       "                               part({0, 0, 0}, {-7, 13, -7}, {7, 18, 7}, 0, 0)},\n"
       "        1.0f / 16.0f);\n")
NEW = ("        // CHEST_SIZE: 3/4 of a chest, its bottom 3.5 pixels above the cart's floor.\n"
       "        std::vector<ModelPart>{part({0, 4.7f, 0}, {-7, 0, -7}, {7, 10, 7}, 0, 19),\n"
       "                               part({0, 4.7f, 0}, {-7, 10, -7}, {7, 15, 7}, 0, 0)},\n"
       "        0.75f / 16.0f);\n")
text = path.read_text(encoding="utf-8")
if "CHEST_SIZE" in text:
    sys.exit("Already applied.")
if text.count(OLD) != 1:
    sys.exit("Chest model code not found (apply apply_chest_minecart.py first). Nothing was changed.")
shutil.copy2(path, backup)
path.write_text(text.replace(OLD, NEW), encoding="utf-8")
print("patched", path)
