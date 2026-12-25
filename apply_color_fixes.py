#!/usr/bin/env python3
"""Leaf and plant colours like Minecraft's BlockColors:
  spruce leaves #619961 and birch leaves #80A755 (fixed), cherry leaves untinted,
  lily pad #208030 (fixed), sugar cane tinted like grass.

Run from the project root:  python3 apply_color_fixes.py          (apply)
                            python3 apply_color_fixes.py --undo   (restore)
"""
import shutil
import sys
from pathlib import Path

found = [p for p in Path("src").rglob("Chunk.hpp")]
if len(found) != 1:
    sys.exit("Run from the project root (src/Chunk.hpp not found).")
path = found[0]
backup = Path(str(path) + ".before_color_fixes")

if "--undo" in sys.argv:
    if backup.is_file():
        shutil.move(backup, path)
        path.touch()
        print("restored", path)
    sys.exit()

text = path.read_text(encoding="utf-8")
if "COLOR_FIXES" in text:
    sys.exit("Already applied.")

EDITS = [
    ("        if (!grass && !foliage)\n            return;\n"
     "        const std::array<float, TintCells * 3>& source = foliage ? foliageSource : grassSource;\n",
     "        // COLOR_FIXES: cherry leaves are not tinted; spruce and birch leaves have a fixed colour.\n"
     "        if (block == Block::CherryLeaves)\n"
     "            return;\n"
     "        if (block == Block::SpruceLeaves || block == Block::BirchLeaves) {\n"
     "            const bool spruce = block == Block::SpruceLeaves;\n"
     "            out[0] = spruce ? 0.380f : 0.502f; // #619961 / #80A755\n"
     "            out[1] = spruce ? 0.600f : 0.655f;\n"
     "            out[2] = spruce ? 0.380f : 0.333f;\n"
     "            out[3] = 1.0f;\n"
     "            return;\n"
     "        }\n"
     "        if (!grass && !foliage)\n            return;\n"
     "        const std::array<float, TintCells * 3>& source = foliage ? foliageSource : grassSource;\n"),
    ("                              int localX, int localZ, float* out) {\n"
     "        out[0] = out[1] = out[2] = 1.0f;\n        out[3] = 0.0f;\n",
     "                              int localX, int localZ, float* out) {\n"
     "        out[0] = out[1] = out[2] = 1.0f;\n        out[3] = 0.0f;\n"
     "        if (block == Block::LilyPad) { // COLOR_FIXES: a fixed colour in the world (#208030)\n"
     "            out[0] = 0.125f;\n            out[1] = 0.502f;\n            out[2] = 0.188f;\n"
     "            out[3] = 1.0f;\n            return;\n        }\n"
     "        if (block == Block::SugarCane) { // COLOR_FIXES: tinted like grass\n"
     "            const int cane = tintIndex(localX, localZ);\n"
     "            out[0] = grassSource[static_cast<std::size_t>(cane)];\n"
     "            out[1] = grassSource[static_cast<std::size_t>(cane + 1)];\n"
     "            out[2] = grassSource[static_cast<std::size_t>(cane + 2)];\n"
     "            out[3] = 1.0f;\n            return;\n        }\n"),
]
for old, new in EDITS:
    if text.count(old) != 1:
        sys.exit(f"Code not found ({old[:50]!r}). Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(path, backup)
path.write_text(text, encoding="utf-8")
print("patched", path)
