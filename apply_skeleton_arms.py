#!/usr/bin/env python3
"""apply_skeleton_arms.py - SKELETON_ARMS: bow-aiming arm yaw taken from Minecraft (BOW_AND_ARROW).

Minecraft: right arm yRot = -0.1 rad (5.7 deg), left arm yRot = +0.5 rad (28.6 deg), both xRot = -90 + head pitch.
Our yaw sign is the opposite of Minecraft's, so right = +5.7 and left = -28.6.
Run after apply_skeleton.py. Idempotent, backup Skeleton.cpp.before_arms, --dry-run only checks. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_ARMS"
rel = "src/entities/mobs/hostile/skeleton/Skeleton.cpp"
root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent) if (c / rel).exists()), None)
if root is None:
    sys.exit(f"{MARK}: Skeleton.cpp not found - run apply_skeleton.py first, from the project root.")
path = root / rel
text = path.read_text(encoding="utf-8")
if MARK in text:
    print(f"{MARK}: already applied.")
    sys.exit(0)
old = ("        yawAngles[SkeletonModel::RightArm] = 8.0f;    // toward the middle, like holding a bow\n"
       "        yawAngles[SkeletonModel::LeftArm] = -8.0f;\n")
if text.count(old) != 1:
    sys.exit(f"{MARK}: nothing changed. The arm yaw lines were not found once (file edited?).")
new = (f"        // {MARK}: Minecraft BOW_AND_ARROW values (-0.1 rad right, +0.5 rad left, sign flipped for our engine)\n"
       "        yawAngles[SkeletonModel::RightArm] = 5.7f;\n"
       "        yawAngles[SkeletonModel::LeftArm] = -28.6f;\n")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
b = path.with_name(path.name + ".before_arms")
if not b.exists():
    b.write_text(text, encoding="utf-8")
path.write_text(text.replace(old, new, 1), encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
