#!/usr/bin/env python3
"""DOOR_COLLISION: the player bumps into the real board of a door / trapdoor, not the whole block.

Before: a closed door filled its whole cell for the player (you hit an invisible wall next to the
thin door) and an open door could be walked straight through. Now the player collides with the
board only (src/DoorShape.hpp), the same way pointed dripstone already works in Player.cpp:
  - closed door: the board on the near edge; open door: the board on the hinge edge
  - closed trapdoor: a flat board 3/16 high (you land on it); open trapdoor: a standing board
  - standing inside a board (a door closed on you) you can still walk out of it

Mobs (EntityPhysics) are not changed: they still treat a closed door cell as a full block.
Needs src/DoorShape.hpp (made by apply_door_outline.py).
Run from the project root:  python3 apply_door_collision.py
Backup: src/Player.cpp.before_door_collision
"""
import os
import shutil
import sys

PATH = "src/Player.cpp"

if not os.path.exists("src/DoorShape.hpp"):
    sys.exit("src/DoorShape.hpp is missing - run apply_door_outline.py first")
with open(PATH, encoding="utf-8") as f:
    text = f.read()
if "DOOR_COLLISION" in text:
    sys.exit("Already applied")

# (old, new) pairs; every `old` must be found exactly once
EDITS = []

EDITS.append(('#include "World.hpp"\n',
              '#include "World.hpp"\n#include "DoorShape.hpp"   // DOOR_COLLISION\n'))

HELPERS = '''// DOOR_COLLISION: a door or a trapdoor fills only its board (see DoorShape.hpp), not the whole
// cell. A board stays inside its cell, so only the cells the player's box covers are looked at.
bool boardBoxAt(const World& world, int x, int y, int z, SolidBox& box) {
    Block block = Block::Air;
    BlockBox local{};
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !partialBlockBox(block, local)) return false;
    box = {static_cast<float>(x) + local.minX, static_cast<float>(x) + local.maxX,
           static_cast<float>(y) + local.minY, static_cast<float>(y) + local.maxY,
           static_cast<float>(z) + local.minZ, static_cast<float>(z) + local.maxZ};
    return true;
}

// A whole-cell obstacle. Doors and trapdoors are left out: their boards are boxes (above).
bool isFullSolid(const World& world, int x, int y, int z) {
    if (!world.isSolidAtBlock(x, y, z)) return false;
    SolidBox ignored{};
    return !boardBoxAt(world, x, y, z, ignored);
}

bool boxOverlapsPlayer(const SolidBox& box, Vec3 feet, float halfWidth, float height) {
    return feet.x + halfWidth - CollisionEpsilon > box.minX
        && feet.x - halfWidth + CollisionEpsilon < box.maxX
        && feet.y + height - CollisionEpsilon > box.minY
        && feet.y + CollisionEpsilon < box.maxY
        && feet.z + halfWidth - CollisionEpsilon > box.minZ
        && feet.z - halfWidth + CollisionEpsilon < box.maxZ;
}

bool touchesDoorBoard(const World& world, Vec3 feet, float halfWidth, float height) {
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth - CollisionEpsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            for (int y = minY; y <= maxY; ++y) {
                SolidBox box{};
                if (boardBoxAt(world, x, y, z, box)
                    && boxOverlapsPlayer(box, feet, halfWidth, height)) {
                    return true;
                }
            }
        }
    }
    return false;
}

'''
ANCHOR_HELPERS = "// Where the player comes to rest after a vertical move into something solid:"
EDITS.append((ANCHOR_HELPERS, HELPERS + ANCHOR_HELPERS))

# vertical rest: whole cells exclude doors; boards add their own top / bottom
EDITS.append(("            if (world.isSolidAtBlock(x, cellY, z)) {\n",
              "            if (isFullSolid(world, x, cellY, z)) {\n"))
BOARD_REST = '''    // DOOR_COLLISION: rest on the top (falling) or under the bottom (rising) of a door board.
    // Every board that the player's box covers counts, not only the ones in the cell of `probe`.
    if (withPointed) {
        const int boardMinY = static_cast<int>(std::floor(candidate.y + CollisionEpsilon));
        const int boardMaxY = static_cast<int>(std::floor(candidate.y + height - CollisionEpsilon));
        for (int x = minX; x <= maxX; ++x) {
            for (int z = minZ; z <= maxZ; ++z) {
                for (int y = boardMinY; y <= boardMaxY; ++y) {
                    SolidBox box{};
                    if (!boardBoxAt(world, x, y, z, box)
                        || !boxOverlapsPlayer(box, candidate, halfWidth, height)) {
                        continue;
                    }
                    const float edge = falling ? box.maxY : box.minY - height;
                    best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                    found = true;
                }
            }
        }
    }
'''
EDITS.append(("    return best;\n}\n", BOARD_REST + "    return best;\n}\n"))

# collision test
EDITS.append(("                if (world.isSolidAtBlock(x, y, z)) return true;\n",
              "                if (isFullSolid(world, x, y, z)) return true;   // DOOR_COLLISION\n"))
EDITS.append(("    if (withPointed && touchesPointedDripstone(world, feet, halfWidth, Height)) return true;\n",
              "    if (withPointed && (touchesPointedDripstone(world, feet, halfWidth, Height)\n"
              "                        || touchesDoorBoard(world, feet, halfWidth, Height))) {\n"
              "        return true;\n"
              "    }\n"))

# already inside a box: let the player walk out of it
EDITS.append((
    "    const bool withPointed = !(touchesPointedDripstone(world, feetPosition, halfWidth, Height)\n"
    "                               && !collidesAt(world, feetPosition, false, false));\n",
    "    const bool insideBox = touchesPointedDripstone(world, feetPosition, halfWidth, Height)\n"
    "                           || touchesDoorBoard(world, feetPosition, halfWidth, Height);\n"
    "    const bool withPointed = !(insideBox && !collidesAt(world, feetPosition, false, false));\n"))

for old, _ in EDITS:
    if text.count(old) != 1:
        sys.exit("Player.cpp does not look as expected (%r found %d times) - nothing changed"
                 % (old[:50], text.count(old)))
for old, new in EDITS:
    text = text.replace(old, new)
shutil.copyfile(PATH, PATH + ".before_door_collision")
with open(PATH, "w", encoding="utf-8") as f:
    f.write(text)
print("Done. Backup: " + PATH + ".before_door_collision")
