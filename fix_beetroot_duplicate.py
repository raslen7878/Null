#!/usr/bin/env python3
# Fixes: "duplicate case value: case CraftItem::Beetroot" in DroppedItems.cpp (craftItemTile).
# Beetroot is mapped twice: `return 311; // BEETROOT_SEEDS` (same tile the first-person hand uses)
# and `UiTextureTile::Beetroot` further down. This removes the second one.
# Run from the project root:  python3 fix_beetroot_duplicate.py
# Backup: DroppedItems.cpp.bak_beetroot
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}
DUPLICATE = (
    "    case CraftItem::Beetroot:\n"
    "        return static_cast<int>(UiTextureTile::Beetroot);\n"
)
FIRST = "    case CraftItem::Beetroot:\n        return 311; // BEETROOT_SEEDS\n"

hits = []
for folder, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    if "DroppedItems.cpp" in files:
        hits.append(os.path.join(folder, "DroppedItems.cpp"))
if len(hits) != 1:
    print("ERROR: expected exactly one DroppedItems.cpp, found", hits)
    sys.exit(1)
path = hits[0]
text = open(path, encoding="utf-8").read()
if text.count("case CraftItem::Beetroot:") < 2:
    print("nothing to do: Beetroot is mapped only once in", path)
    sys.exit(0)
if text.count(FIRST) != 1 or text.count(DUPLICATE) != 1:
    print("ERROR: the two Beetroot cases do not look as expected, nothing changed.")
    print("       Remove one of the two 'case CraftItem::Beetroot:' lines in craftItemTile by hand.")
    sys.exit(1)
shutil.copy2(path, path + ".bak_beetroot")
open(path, "w", encoding="utf-8", newline="\n").write(text.replace(DUPLICATE, "", 1))
print("fixed", path)
