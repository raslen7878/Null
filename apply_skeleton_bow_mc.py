#!/usr/bin/env python3
"""apply_skeleton_bow_mc.py - SKELETON_BOW_MC: bow placed in the hand with Minecraft's real numbers.

From ItemInHandLayer (-90 X, 180 Y, offset 1/2/-10 px), SkeletonModel.translateToHand (hand 1 px toward the
body) and bow.json thirdperson_righthand (rotation -80/260/-40, translation -1/-2/2.5, scale 0.9).
Result, relative to the right arm: pivot (-4, 14.5, 0); rotation pitch 50.15, yaw -9.85, roll 178.25
(order roll*yaw*pitch, as SkinModel::draw). The bow now simply follows the arm, like in Minecraft.
Run after apply_skeleton_bow.py (and _edges/_faces). Idempotent, backups *.before_bow_mc, --dry-run only checks.
If the bow looks tilted the wrong way sideways, flip the sign of BowYaw in Skeleton.cpp. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_BOW_MC"
D = "src/entities/mobs/hostile/skeleton/"
root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent) if (c / (D + "Skeleton.cpp")).exists()), None)
if root is None:
    sys.exit(f"{MARK}: Skeleton.cpp not found - run apply_skeleton.py and apply_skeleton_bow.py first, from the project root.")
sk, md = root / (D + "Skeleton.cpp"), root / (D + "SkeletonModel.cpp")
st, mt = sk.read_text(encoding="utf-8"), md.read_text(encoding="utf-8")
if MARK in st and MARK in mt:
    print(f"{MARK}: already applied.")
    sys.exit(0)

old_pitch = ("    angles[SkeletonModel::Bow] = -225.0f - angles[SkeletonModel::RightArm];\n")
old_draw = "                yawAngles.data(), nullptr);\n"
old_decl = "    std::array<float, SkeletonModel::PartCount> yawAngles{};\n"
old_pivot = "ModelPart bow = {{-5.0f, 12.0f, 0.0f}, {-0.5f, -8.0f, -8.0f}, {0.5f, 8.0f, 8.0f},"
problems = []
for name, text, old in (("pitch line", st, old_pitch), ("draw call", st, old_draw),
                        ("yaw array", st, old_decl), ("bow pivot", mt, old_pivot)):
    if text.count(old) != 1:
        problems.append(name)
if problems:
    sys.exit(f"{MARK}: nothing changed. Not found exactly once: {', '.join(problems)} "
             "(scripts applied in order? file edited?).")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)

new_pitch = (f"    // {MARK}: fixed rotation of the bow inside the hand (from Minecraft's item transforms).\n"
             "    // BowYaw: if the bow leans the wrong way sideways, flip its sign.\n"
             "    constexpr float BowPitch = 50.15f;\n"
             "    constexpr float BowYaw = -9.85f;\n"
             "    constexpr float BowRoll = 178.25f;\n"
             "    angles[SkeletonModel::Bow] = BowPitch;\n"
             "    yawAngles[SkeletonModel::Bow] = BowYaw;\n"
             "    rollAngles[SkeletonModel::Bow] = BowRoll;\n")
st = st.replace(old_pitch, new_pitch, 1)
st = st.replace(old_draw, "                yawAngles.data(), rollAngles.data());\n", 1)
st = st.replace(old_decl, old_decl + "    std::array<float, SkeletonModel::PartCount> rollAngles{};\n", 1)
mt = mt.replace(old_pivot, "ModelPart bow = {{-4.0f, 14.5f, 0.0f}, {-0.5f, -8.0f, -8.0f}, {0.5f, 8.0f, 8.0f},", 1)
mt = mt.replace("// SKELETON_BOW\n", f"// SKELETON_BOW ({MARK}: bow pivot = Minecraft hand position)\n", 1)
if MARK not in mt:
    mt += f"\n// {MARK}\n"
for p, t in ((sk, st), (md, mt)):
    b = p.with_name(p.name + ".before_bow_mc")
    if not b.exists():
        b.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    p.write_text(t, encoding="utf-8")
print(f"{MARK}: done. Now: cbuild")
