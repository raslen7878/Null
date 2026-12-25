#!/usr/bin/env python3
"""apply_skeleton_pull.py - SKELETON_PULL: the bow shows its drawing frames while the skeleton aims.

Like Minecraft: the item model changes with how long the bow has been drawn:
 not drawing -> bow.png, then bow_pulling_0.png, from 13 ticks bow_pulling_1.png, from 18 ticks bow_pulling_2.png.
The draw lasts the last 20 AI ticks (1 s) before each shot. Put the three textures in
assets/textures/items/ (bow_pulling_0.png, bow_pulling_1.png, bow_pulling_2.png). A missing one falls back to bow.png.
Run after apply_skeleton_bow_mc.py. Idempotent, backups *.before_pull, --dry-run only checks. Then: cbuild
"""
import sys
from pathlib import Path

MARK = "SKELETON_PULL"
D = "src/entities/mobs/hostile/skeleton/"
root = next((c for c in (Path.cwd(), Path(__file__).resolve().parent) if (c / (D + "Skeleton.cpp")).exists()), None)
if root is None:
    sys.exit(f"{MARK}: Skeleton.cpp not found - run the skeleton scripts first, from the project root.")
files = {n: root / (D + n) for n in ("Skeleton.cpp", "Skeleton.hpp", "SkeletonModel.cpp", "SkeletonModel.hpp")}
text = {n: p.read_text(encoding="utf-8") for n, p in files.items()}
if all(MARK in t for t in text.values()):
    print(f"{MARK}: already applied.")
    sys.exit(0)

edits = [
 ("Skeleton.hpp", "    bool takeShot(Vec3& origin, Vec3& velocity);\n",
  "    bool takeShot(Vec3& origin, Vec3& velocity);\n"
  f"    int bowPullTicks{{0}};   // {MARK}: how long the bow has been drawn (the AI sets it)\n"),
 ("Skeleton.cpp", "        pathCooldown = 0;\n        seenTicks = 0;\n    }\n",
  f"        pathCooldown = 0;\n        seenTicks = 0;\n        mob.bowPullTicks = 0;   // {MARK}\n    }}\n"),
 ("Skeleton.cpp", "        mob.navigation.stop();\n        seenTicks = 0;\n    }\n",
  f"        mob.navigation.stop();\n        seenTicks = 0;\n        mob.bowPullTicks = 0;   // {MARK}\n    }}\n"),
 ("Skeleton.cpp", "            mob.shootAt(target);\n        }\n    }\n",
  "            mob.shootAt(target);\n        }\n"
  f"        // {MARK}: the bow is drawn during the last 20 ticks before the shot\n"
  "        mob.bowPullTicks = (sees && inRange && shotCooldown < 20) ? 20 - shotCooldown : 0;\n    }\n"),
 ("Skeleton.cpp", "    const SkinModel* model = SkeletonModel::get();\n    if (model == nullptr) return;\n",
  f"    // {MARK}: bow frame like Minecraft's (0 idle, then pulling_0, from 13 ticks pulling_1, from 18 pulling_2)\n"
  "    int bowFrame = 0;\n"
  "    if (isAggressive() && hasTarget() && bowPullTicks > 0) {\n"
  "        bowFrame = bowPullTicks >= 18 ? 3 : (bowPullTicks >= 13 ? 2 : 1);\n    }\n"
  "    const SkinModel* model = SkeletonModel::get(bowFrame);\n    if (model == nullptr) return;\n"),
 ("SkeletonModel.hpp", "const SkinModel* get();\n",
  "const SkinModel* get(int bowFrame = 0);   // 0 idle bow, 1..3 the drawing frames (SKELETON_PULL)\n"),
 ("SkeletonModel.cpp", "bool buildSkinWithBow(LoadedImage& out) {",
  "bool buildSkinWithBow(LoadedImage& out, const char* bowPath = BowPath) {"),
 ("SkeletonModel.cpp", "    if (!loadPngRgba(BowPath, icon) ||", "    if (!loadPngRgba(bowPath, icon) ||"),
 ("SkeletonModel.cpp", "std::unique_ptr<SkinModel> arrowModel;\n",
  f"std::unique_ptr<SkinModel> arrowModel;\n// {MARK}: the same skeleton with the three drawing frames of the bow\n"
  "std::unique_ptr<SkinModel> pullModels[3];\n"
  "constexpr const char* PullPaths[3] = {\"assets/textures/items/bow_pulling_0.png\",\n"
  "                                      \"assets/textures/items/bow_pulling_1.png\",\n"
  "                                      \"assets/textures/items/bow_pulling_2.png\"};\n"),
 ("SkeletonModel.cpp", "    const char* arrowPath = \"assets/textures/entity/arrow/arrow.png\";\n",
  f"    // {MARK}\n"
  "    if (skeletonModel && buildSkinWithBow(withBow)) {\n"
  "        for (int frame = 0; frame < 3; ++frame) {\n"
  "            LoadedImage image;\n"
  "            if (!buildSkinWithBow(image, PullPaths[frame])) continue;\n"
  "            pullModels[frame] = std::make_unique<SkinModel>(image, skeletonParts(true), PixelScale);\n"
  "            if (!pullModels[frame]->isValid()) pullModels[frame].reset();\n"
  "        }\n"
  "    }\n"
  "    const char* arrowPath = \"assets/textures/entity/arrow/arrow.png\";\n"),
 ("SkeletonModel.cpp", "    skeletonModel.reset();\n    arrowModel.reset();\n",
  "    skeletonModel.reset();\n    for (auto& model : pullModels) model.reset();\n    arrowModel.reset();\n"),
 ("SkeletonModel.cpp", "const SkinModel* get() { return skeletonModel.get(); }\n",
  "const SkinModel* get(int bowFrame) {\n"
  "    if (bowFrame >= 1 && bowFrame <= 3 && pullModels[bowFrame - 1]) return pullModels[bowFrame - 1].get();\n"
  "    return skeletonModel.get();\n}\n"),
]
bad = [f"{n}: {old.splitlines()[0].strip()[:50]}" for n, old, _ in edits if text[n].count(old) != 1]
if bad:
    sys.exit(f"{MARK}: nothing changed. Not found exactly once:\n  " + "\n  ".join(bad)
             + "\n(scripts applied in order? file edited?)")
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK.")
    sys.exit(0)
for n, old, new in edits:
    text[n] = text[n].replace(old, new, 1)
for n, p in files.items():
    b = p.with_name(p.name + ".before_pull")
    if not b.exists():
        b.write_text(p.read_text(encoding="utf-8"), encoding="utf-8")
    p.write_text(text[n], encoding="utf-8")
print(f"{MARK}: done. Textures: assets/textures/items/bow_pulling_0/1/2.png. Now: cbuild")
