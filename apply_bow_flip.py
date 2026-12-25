#!/usr/bin/env python3
# BOW_FLIP: turns the first-person bow around (180 degrees around its own vertical axis).
# The game builds the held-item sprites mirrored compared to the maths of the pose, which is
# fine for swords and tools but makes the bow's belly and arrow point up and back at you instead of
# forward at the crosshair. With this the bow stands upright and the arrow points forward, both
# while drawing and while idle. Only the bow changes.
# Run from the project root (after apply_bow_first_person.py):
#   python3 apply_bow_flip.py
# Backup: HandRenderer.hpp.bak_bow_flip
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}

EDITS = [
    ("draw pose",
     "               handScale(1.0f, 1.0f, 1.0f + pull * 0.2f) * handRotationY(-45.0f) * display;\n",
     "               handScale(1.0f, 1.0f, 1.0f + pull * 0.2f) * handRotationY(-45.0f) * display *\n"
     "               handRotationY(180.0f); // BOW_FLIP: turn the bow around its vertical axis\n"),
    ("call site",
     "        if (call.kind == Kind::Sprite && held.isCraftItem() &&\n"
     "            held.craftItem == CraftItem::Bow && bowHandFrame != 0) {\n"
     "            call.model = minecraftBowDrawModel(lift, bowHandFrame); // BOW_FIRST_PERSON\n"
     "        }\n",
     "        if (call.kind == Kind::Sprite && held.isCraftItem() && held.craftItem == CraftItem::Bow) {\n"
     "            if (bowHandFrame != 0)\n"
     "                call.model = minecraftBowDrawModel(lift, bowHandFrame); // BOW_FIRST_PERSON\n"
     "            else\n"
     "                call.model = call.model * handRotationY(180.0f); // BOW_FLIP: idle bow\n"
     "        }\n"),
]

hits = []
for folder, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
    if "HandRenderer.hpp" in files:
        hits.append(os.path.join(folder, "HandRenderer.hpp"))
if len(hits) != 1:
    print("ERROR: expected exactly one HandRenderer.hpp, found", hits)
    sys.exit(1)
path = hits[0]
text = open(path, encoding="utf-8").read()
if "BOW_FLIP" in text:
    print("already patched:", path)
    sys.exit(0)
if "minecraftBowDrawModel" not in text:
    print("ERROR: run apply_bow_first_person.py first.")
    sys.exit(1)
for label, old, new in EDITS:
    if text.count(old) != 1:
        print("ERROR: anchor '%s' not found exactly once. Nothing was changed." % label)
        sys.exit(1)
    text = text.replace(old, new)
shutil.copy2(path, path + ".bak_bow_flip")
open(path, "w", encoding="utf-8", newline="\n").write(text)
print("patched", path)
print("Rebuild, hold the bow in first person: idle and while drawing.")
