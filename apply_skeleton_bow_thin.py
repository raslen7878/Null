#!/usr/bin/env python3
"""apply_skeleton_bow_thin.py - SKELETON_BOW_THIN: the bow becomes a very thin sheet.

Seen from the front or at a slant, the two faces of the bow box (1 px apart) looked like two separate
sticks. The bow is now 0.1 px thick (inflate -0.45; the UV layout does not change) and 15.1 px tall, close to
Minecraft's 0.9 scale. Run after apply_skeleton_bow.py. Idempotent, backup SkeletonModel.cpp.before_bow_thin,
--dry-run only checks. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_BOW_THIN"
path = next((c / "src/entities/mobs/hostile/skeleton/SkeletonModel.cpp" for c in (Path.cwd(), Path(__file__).resolve().parent)
             if (c / "src/entities/mobs/hostile/skeleton/SkeletonModel.cpp").exists()), None)
if path is None:
    sys.exit(f"{MARK}: SkeletonModel.cpp not found - run from the project root after the skeleton scripts.")
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
old = "        bow.parent = SkeletonModel::RightArm;\n"
if text.count(old) != 1:
    sys.exit(f"{MARK}: nothing changed. 'bow.parent = ...' not found once (apply_skeleton_bow.py applied?).")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
b = path.with_name(path.name + ".before_bow_thin")
if not b.exists():
    b.write_text(text, encoding="utf-8")
new = old + f"        bow.inflate = -0.45f;   // {MARK}: 0.1 px thick sheet, 15.1 px tall\n"
path.write_text(text.replace(old, new, 1), encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
