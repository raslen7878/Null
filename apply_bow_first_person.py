#!/usr/bin/env python3
# BOW_FIRST_PERSON: while you draw the bow, the first-person bow is posed like Minecraft's
# ItemInHandRenderer does it: raised next to the crosshair, turned to point forward, and
# stretched a little by the pull. (Before, a drawn bow was held like any other item: big, low
# and diagonal at the bottom right.) The idle bow is unchanged.
# Run from the project root:  python3 apply_bow_first_person.py
# Backup: HandRenderer.hpp.bak_bow_first_person
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}

CALL_OLD = (
    "            call.model = call.model * handScale(0.92f, 0.92f, 0.92f);\n"
    "        }\n"
    "        return call;\n"
)
CALL_NEW = (
    "            call.model = call.model * handScale(0.92f, 0.92f, 0.92f);\n"
    "        }\n"
    "        if (call.kind == Kind::Sprite && held.isCraftItem() &&\n"
    "            held.craftItem == CraftItem::Bow && bowHandFrame != 0) {\n"
    "            call.model = minecraftBowDrawModel(lift, bowHandFrame); // BOW_FIRST_PERSON\n"
    "        }\n"
    "        return call;\n"
)
FUNC_ANCHOR = "    // Minecraft's applyEatTransform. `elapsed` is the eaten fraction 0..1 of 32 ticks.\n"
FUNC_NEW = '''    // BOW_FIRST_PERSON: ItemInHandRenderer's pose while a bow is drawn (right hand). The bow
    // comes up beside the crosshair and points forward; pulling stretches it a little.
    // stage = bowHandFrame (1..3): the draw power is about 0.27 / 0.71 / 1.0 of Minecraft's
    // (t * t + 2 * t) / 3.
    static Mat4 minecraftBowDrawModel(float lift, int stage) {
        const float pull = stage >= 3 ? 1.0f : (stage == 2 ? 0.71f : 0.27f);
        const Mat4 display = translationMatrix({1.13f / 16.0f, 3.2f / 16.0f, 1.13f / 16.0f}) *
                             handRotationY(-90.0f) * handRotationZ(25.0f) *
                             handScale(0.68f, 0.68f, 0.68f);
        return translationMatrix({0.56f, -0.52f + lift, -0.72f}) *
               translationMatrix({-0.2785682f, 0.18344387f, 0.15731531f}) *
               handRotationX(-13.935f) * handRotationY(35.3f) * handRotationZ(-9.785f) *
               translationMatrix({0.0f, 0.0f, pull * 0.04f}) *
               handScale(1.0f, 1.0f, 1.0f + pull * 0.2f) * handRotationY(-45.0f) * display;
    }

'''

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
if "minecraftBowDrawModel" in text:
    print("already patched:", path)
    sys.exit(0)
if text.count(CALL_OLD) != 1 or text.count(FUNC_ANCHOR) != 1:
    print("ERROR: anchors not found exactly once in", path, "- nothing changed.")
    sys.exit(1)
shutil.copy2(path, path + ".bak_bow_first_person")
text = text.replace(CALL_OLD, CALL_NEW).replace(FUNC_ANCHOR, FUNC_NEW + FUNC_ANCHOR)
open(path, "w", encoding="utf-8", newline="\n").write(text)
print("patched", path)
print("Rebuild, hold a bow with arrows in first person and draw it with the right mouse button.")
