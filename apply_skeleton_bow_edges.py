#!/usr/bin/env python3
"""apply_skeleton_bow_edges.py - SKELETON_BOW_EDGES: the thin edges of the bow box become transparent,
so only the bow icon shows (no brown square frame around it). Run after apply_skeleton_bow.py.
Idempotent, backup SkeletonModel.cpp.before_bow_edges, --dry-run only checks. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_BOW_EDGES"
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
old = "    const unsigned char wood[4] = {84, 56, 28, 255};\n"
if text.count(old) != 1 or "SKELETON_BOW" not in text:
    sys.exit(f"{MARK}: nothing changed. The wood-edge line was not found once "
             "(apply_skeleton_bow.py applied? file edited?).")
new = (f"    // {MARK}: the thin edges are fully transparent (the shader discards them), so only the\n"
       "    // icon is visible and not the box around it.\n"
       "    const unsigned char wood[4] = {0, 0, 0, 0};\n")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
backup = path.with_name(path.name + ".before_bow_edges")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(text.replace(old, new, 1), encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
