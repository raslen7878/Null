#!/usr/bin/env python3
"""apply_snowman_build.py - build a snowman from blocks: 2 snow blocks stacked + a pumpkin on top.

Usage: python3 apply_snowman_build.py [project_root]       (run AFTER apply_snowman.py)

When you place the last block of the pattern (snow block, snow block, pumpkin or carved pumpkin,
stacked in a column, in any order), the three blocks vanish and a snowman appears where the lowest
one was. Creates src/entities/mobs/passive/snowman/SnowmanBuilder.hpp (header-only) and patches
main.cpp (backup main.cpp.bak_snowman_build). Nothing is written unless every patch matches.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
DIR = os.path.join(ROOT, "src", "entities", "mobs", "passive", "snowman")
BUILDER = os.path.join(DIR, "SnowmanBuilder.hpp")
if not os.path.exists(os.path.join(DIR, "Snowman.hpp")):
    sys.exit("ERROR: Snowman.hpp not found - run apply_snowman.py first.")
if os.path.exists(BUILDER) or os.path.exists(MAIN + ".bak_snowman_build"):
    sys.exit("Already applied. Nothing changed.")

BUILDER_HPP = r'''#pragma once

// SNOWMAN_BUILD: two snow blocks with a pumpkin on top (a column, placed in any order) turn into a
// snowman. Call trySpawnSnowmanFromBlocks() with the cell of the block that was just placed.

#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/mobs/passive/snowman/Snowman.hpp"

#include <memory>

inline bool isSnowmanHeadBlock(Block block) {
    return block == Block::Pumpkin || block == Block::CarvedPumpkin;
}

inline bool trySpawnSnowmanFromBlocks(World& world, EntityManager& entityManager, int x, int y,
                                      int z) {
    Block placed = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, placed) ||
        (placed != Block::Snow && !isSnowmanHeadBlock(placed)))
        return false;
    // The new block is the head or one of the two snow blocks below it.
    for (int headY = y; headY <= y + 2; ++headY) {
        Block head = Block::Air;
        Block body = Block::Air;
        Block base = Block::Air;
        if (!world.tryGetBlockAtWorld(x, headY, z, head) || !isSnowmanHeadBlock(head) ||
            !world.tryGetBlockAtWorld(x, headY - 1, z, body) || body != Block::Snow ||
            !world.tryGetBlockAtWorld(x, headY - 2, z, base) || base != Block::Snow)
            continue;
        world.setBlockAtWorld(x, headY, z, Block::Air);
        world.setBlockAtWorld(x, headY - 1, z, Block::Air);
        world.setBlockAtWorld(x, headY - 2, z, Block::Air);
        entityManager.spawn(std::make_unique<Snowman>(
            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(headY - 2),
                 static_cast<float>(z) + 0.5f}));
        return true;
    }
    return false;
}
'''

PATCHES = [
    ('#include "entities/mobs/passive/snowman/Snowman.hpp"      // SNOWMAN\n',
     '#include "entities/mobs/passive/snowman/Snowman.hpp"      // SNOWMAN\n'
     '#include "entities/mobs/passive/snowman/SnowmanBuilder.hpp" // SNOWMAN_BUILD\n'),
    ("                        if (placeSelectedBlock(world, inventory, target, intersects)) {\n"
     "                            soundManager.playPlace(placedBlock);\n                        }\n",
     "                        if (placeSelectedBlock(world, inventory, target, intersects)) {\n"
     "                            soundManager.playPlace(placedBlock);\n"
     "                            // SNOWMAN_BUILD: 2 snow blocks + a pumpkin make a snowman\n"
     "                            trySpawnSnowmanFromBlocks(world, entityManager, target.placement.x,\n"
     "                                                      target.placement.y, target.placement.z);\n"
     "                        }\n"),
]
text = open(MAIN, encoding="utf-8").read()
for old, new in PATCHES:
    if text.count(old) != 1:
        sys.exit(f"ERROR in main.cpp: expected 1 match, found {text.count(old)} for:\n{old}\n"
                 "Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(MAIN, MAIN + ".bak_snowman_build")
open(MAIN, "w", encoding="utf-8", newline="\n").write(text)
open(BUILDER, "w", encoding="utf-8", newline="\n").write(BUILDER_HPP)
print("patched", MAIN)
print("created", BUILDER)
print("\nDone. Stack 2 snow blocks and put a pumpkin on top. Rebuild the project.")
