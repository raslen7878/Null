#!/usr/bin/env python3
"""Roof eaves were carried down to the ground as walls, boxing the village houses in.
Only the columns that start at floor level get a foundation now. Run once from the project root."""
import sys
from pathlib import Path

path = Path("src/World.cpp")
text = path.read_text(encoding="utf-8")
if "VILLAGE_EAVES" in text:
    sys.exit("already applied")
edits = [
    ("            if (structures::villageGroundAnchor(v, localCellX, localCellZ, anchorX, anchorZ)) {\n",
     "            const bool villageColumn = // VILLAGE_EAVES\n"
     "                structures::villageGroundAnchor(v, localCellX, localCellZ, anchorX, anchorZ);\n"
     "            if (villageColumn) {\n"),
    ("            if (site.fillBelow && bottomLayer >= 0) {\n",
     "            // A village floor is at most one block above the ground layer (embed - 1); anything\n"
     "            // that starts higher (eaves, lantern arms) hangs free.\n"
     "            if (site.fillBelow && bottomLayer >= 0 && (!villageColumn || bottomLayer <= v.embed)) {\n"),
]
for old, new in edits:
    if text.count(old) != 1:
        sys.exit("src/World.cpp: expected text not found; nothing changed")
    text = text.replace(old, new)
path.write_text(text, encoding="utf-8")
print("done: src/World.cpp")
