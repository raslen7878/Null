#!/usr/bin/env python3
"""SLIME_BALL_MODEL: the dropped slime ball gets its 3D model from items/slime_ball.png.

Dropped items are built from the ui_atlas.png FILE on disk, which does not contain the slime ball
(its icon is added to the atlas only on the GPU at run time), so the dropped ball showed a flat
purple square. Now the model is built straight from assets/textures/items/slime_ball.png, like the
tools and armor. Patches src/DroppedItems.cpp (backup .before_slime_ball_model).
    python3 apply_slime_ball_model.py [--dry-run]     then  cmake --build build
"""
import sys
from pathlib import Path

MARK = "SLIME_BALL_MODEL"
path = Path("src/DroppedItems.cpp")
if not path.exists():
    sys.exit("src/DroppedItems.cpp not found - run from the project root")
text = path.read_text(encoding="utf-8")
if MARK in text:
    sys.exit("Already applied.")
if "CraftItem::SlimeBall" not in text:
    sys.exit(f"{MARK}: nothing changed. Run apply_slime_loot.py first.")
anchor = ("        std::cerr << \"Voxel items: ui atlas not readable, materials keep the flat model\\n\";\n"
          "    }\n")
if text.count(anchor) != 1:
    sys.exit(f"{MARK}: nothing changed. anchor found {text.count(anchor)} times (expected 1). "
             "The file was edited? Send it to me.")
code = (f"    // {MARK}: the slime ball is not in the ui_atlas.png file, so build its model from its own png\n"
        "    {\n"
        "        VoxelModel& slimeBall = craftVoxels[static_cast<std::size_t>(CraftItem::SlimeBall)];\n"
        "        if (slimeBall.vbo != 0) glDeleteBuffers(1, &slimeBall.vbo);\n"
        "        if (slimeBall.vao != 0) glDeleteVertexArrays(1, &slimeBall.vao);\n"
        "        if (slimeBall.texture != 0) glDeleteTextures(1, &slimeBall.texture);\n"
        "        slimeBall = VoxelModel{};\n"
        "        fromFiles(slimeBall, {\"slime_ball\"});\n"
        "    }\n")
if "--dry-run" in sys.argv:
    sys.exit("Dry run OK.")
backup = path.with_name(path.name + ".before_slime_ball_model")
if not backup.exists():
    backup.write_text(text, encoding="utf-8")
path.write_text(text.replace(anchor, anchor + code, 1), encoding="utf-8")
print("Done. Rebuild: cmake --build build")
