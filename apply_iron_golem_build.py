#!/usr/bin/env python3
"""apply_iron_golem_build.py - build an iron golem from blocks (run AFTER apply_iron_golem.py).

Usage: python3 apply_iron_golem_build.py [project_root]

The pattern (side view, a T of four iron blocks with a pumpkin on top; the row of three can run
along X or along Z; the cells marked . must be empty):

        . P .         P = pumpkin or carved pumpkin
        I I I         I = iron block
        . I .

When you place the last of the five blocks the blocks vanish and a golem appears. Creates
src/entities/mobs/passive/irongolem/IronGolemBuilder.hpp (header-only) and patches main.cpp
(backup main.cpp.bak_iron_golem_build). Works with or without apply_snowman_build.py.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
DIR = os.path.join(ROOT, "src", "entities", "mobs", "passive", "irongolem")
BUILDER = os.path.join(DIR, "IronGolemBuilder.hpp")
if not os.path.exists(os.path.join(DIR, "IronGolem.hpp")):
    sys.exit("ERROR: IronGolem.hpp not found - run apply_iron_golem.py first.")
if os.path.exists(BUILDER) or os.path.exists(MAIN + ".bak_iron_golem_build"):
    sys.exit("Already applied. Nothing changed.")

BUILDER_HPP = r'''#pragma once

// IRON_GOLEM_BUILD: four iron blocks in a T with a pumpkin on top turn into an iron golem.
// Call trySpawnIronGolemFromBlocks() with the cell of the block that was just placed.

#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/mobs/passive/irongolem/IronGolem.hpp"

#include <array>
#include <memory>

namespace IronGolemBuilder {

inline bool isHead(Block block) {
    return block == Block::Pumpkin || block == Block::CarvedPumpkin;
}

inline bool is(World& world, int x, int y, int z, bool (*test)(Block)) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && test(block);
}
inline bool isIron(Block block) {
    return block == Block::IronBlock;
}
inline bool isAir(Block block) {
    return block == Block::Air;
}

// The pumpkin is at (hx, hy, hz); the row of three runs along (dx, dz).
inline bool matches(World& world, int hx, int hy, int hz, int dx, int dz) {
    const int row = hy - 1;
    const int base = hy - 2;
    return is(world, hx, hy, hz, isHead) && is(world, hx, row, hz, isIron) &&
           is(world, hx - dx, row, hz - dz, isIron) && is(world, hx + dx, row, hz + dz, isIron) &&
           is(world, hx, base, hz, isIron) &&
           // the four corner cells must be empty
           is(world, hx - dx, hy, hz - dz, isAir) && is(world, hx + dx, hy, hz + dz, isAir) &&
           is(world, hx - dx, base, hz - dz, isAir) && is(world, hx + dx, base, hz + dz, isAir);
}

} // namespace IronGolemBuilder

inline bool trySpawnIronGolemFromBlocks(World& world, EntityManager& entityManager, int x, int y,
                                        int z) {
    Block placed = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, placed) ||
        (placed != Block::IronBlock && !IronGolemBuilder::isHead(placed)))
        return false;
    // Where can the pumpkin be, if the new block is one of the five?
    constexpr std::array<std::array<int, 3>, 7> HeadOffsets{{{0, 0, 0},  {0, 1, 0},  {-1, 1, 0},
                                                              {1, 1, 0}, {0, 1, -1}, {0, 1, 1},
                                                              {0, 2, 0}}};
    for (const auto& offset : HeadOffsets) {
        const int hx = x + offset[0];
        const int hy = y + offset[1];
        const int hz = z + offset[2];
        for (const std::array<int, 2>& axis : {std::array<int, 2>{1, 0}, std::array<int, 2>{0, 1}}) {
            if (!IronGolemBuilder::matches(world, hx, hy, hz, axis[0], axis[1]))
                continue;
            world.setBlockAtWorld(hx, hy, hz, Block::Air);
            world.setBlockAtWorld(hx, hy - 1, hz, Block::Air);
            world.setBlockAtWorld(hx - axis[0], hy - 1, hz - axis[1], Block::Air);
            world.setBlockAtWorld(hx + axis[0], hy - 1, hz + axis[1], Block::Air);
            world.setBlockAtWorld(hx, hy - 2, hz, Block::Air);
            entityManager.spawn(std::make_unique<IronGolem>(
                Vec3{static_cast<float>(hx) + 0.5f, static_cast<float>(hy - 2),
                     static_cast<float>(hz) + 0.5f}));
            return true;
        }
    }
    return false;
}
'''

CALL = ("                            // IRON_GOLEM_BUILD: 4 iron blocks in a T + a pumpkin make an iron golem\n"
        "                            trySpawnIronGolemFromBlocks(world, entityManager, target.placement.x,\n"
        "                                                        target.placement.y, target.placement.z);\n")
SNOW_ANCHOR = "                                                      target.placement.y, target.placement.z);\n"
ORIGINAL = ("                        if (placeSelectedBlock(world, inventory, target, intersects)) {\n"
            "                            soundManager.playPlace(placedBlock);\n")

text = open(MAIN, encoding="utf-8").read()
pairs = [('#include "entities/mobs/passive/irongolem/IronGolem.hpp"      // IRON_GOLEM\n',
          '#include "entities/mobs/passive/irongolem/IronGolem.hpp"      // IRON_GOLEM\n'
          '#include "entities/mobs/passive/irongolem/IronGolemBuilder.hpp" // IRON_GOLEM_BUILD\n')]
if text.count(SNOW_ANCHOR) == 1:
    pairs.append((SNOW_ANCHOR, SNOW_ANCHOR + CALL))
else:
    pairs.append((ORIGINAL, ORIGINAL + CALL))
for old, new in pairs:
    if text.count(old) != 1:
        sys.exit(f"ERROR in main.cpp: expected 1 match, found {text.count(old)} for:\n{old}\n"
                 "Nothing was changed.")
    text = text.replace(old, new)
shutil.copy2(MAIN, MAIN + ".bak_iron_golem_build")
open(MAIN, "w", encoding="utf-8", newline="\n").write(text)
open(BUILDER, "w", encoding="utf-8", newline="\n").write(BUILDER_HPP)
print("patched", MAIN)
print("created", BUILDER)
print("\nDone. Build the T of 4 iron blocks and put a pumpkin on the middle top. Rebuild the project.")
