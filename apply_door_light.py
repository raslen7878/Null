#!/usr/bin/env python3
"""DOOR_LIGHT: doors and open trapdoors let the sky light pass.

Why the lower half of a door was dark: skyLightAfterBlock() treated every block that is not
air / plant / bed / leaves / glass / water as fully opaque. So the TOP half of a door blocked the
sky light and the BOTTOM half got light 0 (the dark "cave" shading), while the top half got 1.0.
A door is only a thin board (3/16), so light goes straight past it, like in Minecraft.
A closed (flat) trapdoor still blocks the light, like in Minecraft.

Run from the project root:  python3 apply_door_light.py
Backup: src/Chunk.hpp.before_door_light
"""
import shutil
import sys

PATH = "src/Chunk.hpp"
OLD = '''inline float skyLightAfterBlock(Block block, float incomingLight) {
    if (block == Block::Air || isPlantBlock(block) || isThinGroundCover(block)
        || isBedBlock(block)) {
        return incomingLight;
    }
'''
NEW = '''inline float skyLightAfterBlock(Block block, float incomingLight) {
    if (block == Block::Air || isPlantBlock(block) || isThinGroundCover(block)
        || isBedBlock(block)) {
        return incomingLight;
    }
    // DOOR_LIGHT: a door (or an open trapdoor) is a thin board; the light goes past it.
    if (isOakDoorBlock(block) || (isOakTrapdoorBlock(block) && isOakTrapdoorOpen(block))) {
        return incomingLight;
    }
'''
with open(PATH, encoding="utf-8") as f:
    text = f.read()
if "DOOR_LIGHT" in text:
    sys.exit("Already applied")
if text.count(OLD) != 1:
    sys.exit("skyLightAfterBlock not found exactly once - nothing changed")
shutil.copyfile(PATH, PATH + ".before_door_light")
with open(PATH, "w", encoding="utf-8") as f:
    f.write(text.replace(OLD, NEW))
print("Done. Backup: " + PATH + ".before_door_light")
