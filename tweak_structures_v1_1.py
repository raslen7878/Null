#!/usr/bin/env python3
"""tweak_structures_v1_1.py  (STRUCTURES_V1_1) - the ground check of apply_structures_v1.py looked at the
four corners of the whole bounding box, and the pillager outpost is 56 x 52 blocks with its feature
plates spread out, so corners in thin air rejected most sites.

  * the flatness check now looks at the middle of the structure (the centre and four points a quarter
    of the width / depth away from it)
  * the pillager outpost may stand on ground with 7 blocks of height difference (was 5)

Run from the project root, after apply_structures_v1.py:    python3 tweak_structures_v1_1.py
Backup: src/World.cpp.before_structures_v1_1        Undo: python3 tweak_structures_v1_1.py --undo
"""
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent
WORLD = ROOT / "src" / "World.cpp"
BACKUP = WORLD.with_name("World.cpp.before_structures_v1_1")

if "--undo" in sys.argv:
    if BACKUP.exists():
        shutil.copy2(BACKUP, WORLD)
        BACKUP.unlink()
        print("restored src/World.cpp")
    else:
        print("no backup found")
    sys.exit(0)

text = WORLD.read_text(encoding="utf-8")
if "STRUCTURES_V1_1" in text:
    print("Already applied.")
    sys.exit(0)
if "STRUCTURES_V1" not in text:
    sys.exit("ERROR: run apply_structures_v1.py first.")

OLD_SAMPLES = (
    "    // The ground under the structure: five samples (the corners and the middle).\n"
    "    const int sampleX[5] = {minX, maxX, minX, maxX, centerX};\n"
    "    const int sampleZ[5] = {minZ, minZ, maxZ, maxZ, centerZ};\n"
)
NEW_SAMPLES = (
    "    // The ground under the structure: five samples in its middle (STRUCTURES_V1_1: a big outpost\n"
    "    // has feature plates far out, so the corners of its box say little about the ground).\n"
    "    const int quarterX = std::max(1, width / 4);\n"
    "    const int quarterZ = std::max(1, depth / 4);\n"
    "    const int sampleX[5] = {centerX - quarterX, centerX + quarterX, centerX - quarterX,\n"
    "                            centerX + quarterX, centerX};\n"
    "    const int sampleZ[5] = {centerZ - quarterZ, centerZ - quarterZ, centerZ + quarterZ,\n"
    "                            centerZ + quarterZ, centerZ};\n"
)
OLD_RULE = '    {"pillager_outpost", 6201, 256, 48, 0.55f, 160, 5, 48},'
NEW_RULE = '    {"pillager_outpost", 6201, 256, 48, 0.55f, 160, 7, 48}, // STRUCTURES_V1_1: spread 7'
OLD_MAX = (
    "    const int maxX = minX + width - 1;\n"
    "    const int maxZ = minZ + depth - 1;\n"
    "\n"
)
for old in (OLD_SAMPLES, OLD_RULE, OLD_MAX):
    if text.count(old) != 1:
        sys.exit("ERROR: the text to change was not found exactly once (was World.cpp edited by hand?). Nothing written.")
text = text.replace(OLD_SAMPLES, NEW_SAMPLES).replace(OLD_RULE, NEW_RULE).replace(OLD_MAX, "")
shutil.copy2(WORLD, BACKUP)
WORLD.write_text(text, encoding="utf-8")
print("patched src/World.cpp. Rebuild; world generation of NEW chunks changes (existing chunks stay as they are).")
