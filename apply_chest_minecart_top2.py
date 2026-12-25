#!/usr/bin/env python3
"""Swaps the top and bottom faces of the minecart's chest (in a copy of the chest skin).

Needs apply_chest_minecart.py first. Replaces apply_chest_minecart_top.py (undo that one first
if you applied it).
Run from the project root:  python3 apply_chest_minecart_top2.py          (apply)
                            python3 apply_chest_minecart_top2.py --undo   (restore)
"""
import importlib.util
import shutil
import sys
from pathlib import Path

ATLAS = Path("assets/textures/generate_atlas.py")
SOURCE = Path("assets/textures/entity/chest/normal.png")
COPY = Path("assets/textures/entity/chest/normal_cart.png")
OLD = ('"assets/textures/entity/chest/normal.png",\n        '
       '// CHEST_SIZE') 
found = list(Path("src").rglob("Minecart.cpp"))
if len(found) != 1:
    sys.exit("Run from the project root (src/.../Minecart.cpp not found).")
path = found[0]
backup = Path(str(path) + ".before_chest_top2")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    COPY.unlink(missing_ok=True)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "normal_cart.png" in text:
    sys.exit("Already applied.")
if "flipped(" in text:
    sys.exit("Undo apply_chest_minecart_top.py first (python3 apply_chest_minecart_top.py --undo).")
old = '"assets/textures/entity/chest/normal.png",'
if text.count(old) != 1:
    sys.exit("Chest model code not found. Nothing was changed.")
if not SOURCE.is_file():
    sys.exit(f"{SOURCE} not found.")

spec = importlib.util.spec_from_file_location("atlas_tool", ATLAS)
atlas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atlas)
rows = [bytearray(row) for row in atlas.read_rgba_png(SOURCE)]
if len(rows) != 64 or len(rows[0]) != 64 * 4:
    sys.exit("The chest skin is not 64x64. Nothing was changed.")
for top in (0, 19):                     # lid, body
    for y in range(top, top + 14):      # the 14x14 top and bottom faces
        a = bytes(rows[y][14 * 4:28 * 4])
        b = bytes(rows[y][28 * 4:42 * 4])
        rows[y][14 * 4:28 * 4] = b
        rows[y][28 * 4:42 * 4] = a
atlas.write_png(COPY, [bytes(row) for row in rows], 64)

shutil.copy2(path, backup)
path.write_text(text.replace(old, '"assets/textures/entity/chest/normal_cart.png",'), encoding="utf-8")
print("patched", path, "and wrote", COPY)
