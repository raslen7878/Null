#!/usr/bin/env python3
"""apply_skeleton_bow_faces.py - SKELETON_BOW_FACES: removes the second, tilted bow.

The bow is a thin box with the icon on both big faces. The far face showed through the see-through
parts of the near one, mirrored: that was the extra tilted bow. The far face now gets the icon flipped,
so both faces draw the bow in the same place and you see one bow. Run after apply_skeleton_bow.py.
Idempotent, backup SkeletonModel.cpp.before_bow_faces, --dry-run only checks. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_BOW_FACES"
root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent)
             if (c / "src/entities/mobs/hostile/skeleton/SkeletonModel.cpp").exists()), None)
if root is None:
    sys.exit("SkeletonModel.cpp not found - run apply_skeleton.py and apply_skeleton_bow.py first, "
             "from the project root.")
path = root / "src/entities/mobs/hostile/skeleton/SkeletonModel.cpp"
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
old = "                         &icon.rgba[(static_cast<std::size_t>(y) * 16 + x) * 4]);\n"
if text.count(old) != 1 or "SKELETON_BOW" not in text:
    sys.exit(f"{MARK}: nothing changed. The icon copy line was not found once "
             "(apply_skeleton_bow.py applied? file edited?).")
new = (f"                         // {MARK}: the +X face is flipped, so both faces show the bow in the same place\n"
       "                         &icon.rgba[(static_cast<std::size_t>(y) * 16 + (face == 0 ? x : 15 - x)) * 4]);\n")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
backup = path.with_name(path.name + ".before_bow_faces")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(text.replace(old, new, 1), encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
