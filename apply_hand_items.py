#!/usr/bin/env python3
"""DOOR_ITEMS (hand): the door and the trapdoor look right in the hand.

  - Oak door: held as the flat item (like Minecraft), no longer as a full cube
  - Oak trapdoor: held as a thin slab, no longer as a full cube

Run from the project root:  python3 apply_hand_items.py
Backup: src/HandRenderer.hpp.before_hand_items
"""
import shutil
import sys

PATH = "src/HandRenderer.hpp"

with open(PATH, encoding="utf-8") as f:
    text = f.read()
if "DOOR_ITEMS" in text:
    sys.exit("Already applied")

# 1) the door item is a flat sprite in the hand
DOOR_LINE = "            if (stack.craftItem == CraftItem::OakDoor) return Block::OakDoorBottomNorthClosed;\n"
if text.count(DOOR_LINE) != 1:
    sys.exit("Door line not found exactly once - nothing changed")
text = text.replace(DOOR_LINE,
    "            // DOOR_ITEMS: the oak door is held as the flat item (no block here).\n")

# 2) a held trapdoor is a slab
start = text.find("    static void appendHeldBlock(std::vector<float>& out, Block block) {")
end = text.find("    static void appendHeldWoolBlock(", start)
if start < 0 or end < 0:
    sys.exit("appendHeldBlock not found - nothing changed")
body = text[start:end]

OLD_FACE = "        for (int face = 0; face < 6; ++face) {\n            const AtlasUvRect uv"
NEW_FACE = ("        // DOOR_ITEMS: a held trapdoor is a thin slab (3/16 of a block), not a cube.\n"
            "        const bool slab = isOakTrapdoorBlock(block);\n"
            "        const float height = slab ? 0.1875f : 1.0f;\n"
            "        for (int face = 0; face < 6; ++face) {\n"
            "            // Side faces change height between their first two corners; top and bottom do not.\n"
            "            const bool sideFace = Chunk::FaceCornerOffsets[face][0][1]\n"
            "                != Chunk::FaceCornerOffsets[face][1][1];\n"
            "            const AtlasUvRect uv")
OLD_LOOP = '''            for (int index : order) {
                const float position[3] = {
                    Chunk::FaceCornerOffsets[face][index][0] - 0.5f,
                    Chunk::FaceCornerOffsets[face][index][1] - 0.5f,
                    Chunk::FaceCornerOffsets[face][index][2] - 0.5f};
                pushVertex(out, position, uvCorners[index][0] == 0.0f ? uv.u0 : uv.u1,
                           uvCorners[index][1] == 0.0f ? uv.vBottom : uv.vTop, tint,
                           faceShade[face]);
            }
'''
NEW_LOOP = '''            for (int index : order) {
                const float position[3] = {
                    Chunk::FaceCornerOffsets[face][index][0] - 0.5f,
                    (Chunk::FaceCornerOffsets[face][index][1] - 0.5f) * height,
                    Chunk::FaceCornerOffsets[face][index][2] - 0.5f};
                float v = uvCorners[index][1] == 0.0f ? uv.vBottom : uv.vTop;
                if (slab && sideFace && uvCorners[index][1] != 0.0f) {
                    v = uv.vBottom + (uv.vTop - uv.vBottom) * height;   // thin strip of the tile
                }
                pushVertex(out, position, uvCorners[index][0] == 0.0f ? uv.u0 : uv.u1,
                           v, tint, faceShade[face]);
            }
'''
if body.count(OLD_FACE) != 1 or body.count(OLD_LOOP) != 1:
    sys.exit("appendHeldBlock does not look as expected - nothing changed")
body = body.replace(OLD_FACE, NEW_FACE).replace(OLD_LOOP, NEW_LOOP)
text = text[:start] + body + text[end:]

shutil.copyfile(PATH, PATH + ".before_hand_items")
with open(PATH, "w", encoding="utf-8") as f:
    f.write(text)
print("Done. Backup: " + PATH + ".before_hand_items")
