#!/usr/bin/env python3
"""Melon and pumpkin stems coloured by age like Minecraft (BlockTintSources.stem):
colour = (age*32, 255 - age*8, age*4). The stem texture goes back to the grey original.

Run from the project root:  python3 apply_stem_tint.py          (apply)
                            python3 apply_stem_tint.py --undo   (restore)
Then:                       python3 assets/textures/generate_atlas.py   and rebuild.
"""
import shutil
import sys
from pathlib import Path

chunk = list(Path("src").rglob("Chunk.hpp"))
atlas = Path("assets/textures/generate_atlas.py")
if len(chunk) != 1 or not atlas.is_file():
    sys.exit("Run from the project root (src/Chunk.hpp or generate_atlas.py not found).")
files = (chunk[0], atlas)
suffix = ".before_stem_tint"

if "--undo" in sys.argv:
    for path in files:
        backup = Path(str(path) + suffix)
        if backup.is_file():
            shutil.move(backup, path)
            path.touch()
            print("restored", path)
    sys.exit()

text = {p: p.read_text(encoding="utf-8") for p in files}
if "STEM_TINT" in text[chunk[0]]:
    sys.exit("Already applied.")
EDITS = [
    (chunk[0],
     "                              int localX, int localZ, float* out) {\n"
     "        out[0] = out[1] = out[2] = 1.0f;\n        out[3] = 0.0f;\n",
     "                              int localX, int localZ, float* out) {\n"
     "        out[0] = out[1] = out[2] = 1.0f;\n        out[3] = 0.0f;\n"
     "        if (isStemBlock(block)) { // STEM_TINT: (age*32, 255-age*8, age*4)\n"
     "            const int age = cropGrowthStage(block);\n"
     "            out[0] = static_cast<float>(age * 32) / 255.0f;\n"
     "            out[1] = static_cast<float>(255 - age * 8) / 255.0f;\n"
     "            out[2] = static_cast<float>(age * 4) / 255.0f;\n"
     "            out[3] = 1.0f;\n            return;\n        }\n"),
    (atlas, '(697, "blocks/stem_green.png"', '(697, "blocks/melon_stem.png"'),
]
for path, old, new in EDITS:
    if text[path].count(old) != 1:
        sys.exit(f"{path}: code not found ({old[:50]!r}). Nothing was changed.")
    text[path] = text[path].replace(old, new)
for path in files:
    shutil.copy2(path, str(path) + suffix)
    path.write_text(text[path], encoding="utf-8")
    print("patched", path)
print("Now run: python3 assets/textures/generate_atlas.py  then rebuild.")
