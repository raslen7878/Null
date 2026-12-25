#!/usr/bin/env python3
"""DOOR_RAYCAST: you can only target a door / trapdoor where its board really is.

Before, the ray stopped in the first cell that held a door, even if it went through the empty part
of the cell. Now the ray is tested against the real board (src/DoorShape.hpp); if it misses the
board it goes on, so you can aim at what is behind or next to a door, like in Minecraft.
The `previous` cell (where a block is placed) is the neighbour of the face you hit.

Needs src/DoorShape.hpp (made by apply_door_outline.py).
Run from the project root:  python3 apply_door_raycast.py
Backup: src/BlockRaycast.cpp.before_door_raycast
"""
import os
import shutil
import sys

PATH = "src/BlockRaycast.cpp"

if not os.path.exists("src/DoorShape.hpp"):
    sys.exit("src/DoorShape.hpp is missing - run apply_door_outline.py first")
with open(PATH, encoding="utf-8") as f:
    text = f.read()
if "DOOR_RAYCAST" in text:
    sys.exit("Already applied")

INCLUDE_OLD = '#include "World.hpp"\n'
INCLUDE_NEW = '#include "World.hpp"\n#include "DoorShape.hpp"   // DOOR_RAYCAST\n'

FUNC_ANCHOR = "}\n\nbool raycastBlocks(const World& world, Vec3 origin, Vec3 direction,"
FUNC_NEW = '''// DOOR_RAYCAST: where does the ray first touch `box` (a box inside the cell voxelX/Y/Z)?
// False when it misses, starts inside the box or the hit is further than maxDistance.
bool hitsBox(Vec3 origin, Vec3 direction, int voxelX, int voxelY, int voxelZ,
             const BlockBox& box, float maxDistance, float& hitDistance,
             BlockFace& hitFace) {
    const float low[3] = {static_cast<float>(voxelX) + box.minX,
                          static_cast<float>(voxelY) + box.minY,
                          static_cast<float>(voxelZ) + box.minZ};
    const float high[3] = {static_cast<float>(voxelX) + box.maxX,
                           static_cast<float>(voxelY) + box.maxY,
                           static_cast<float>(voxelZ) + box.maxZ};
    const float start[3] = {origin.x, origin.y, origin.z};
    const float way[3] = {direction.x, direction.y, direction.z};
    float nearT = -std::numeric_limits<float>::infinity();
    float farT = std::numeric_limits<float>::infinity();
    int nearAxis = 0;
    for (int axis = 0; axis < 3; ++axis) {
        if (way[axis] == 0.0f) {
            if (start[axis] < low[axis] || start[axis] > high[axis]) return false;
            continue;
        }
        float t0 = (low[axis] - start[axis]) / way[axis];
        float t1 = (high[axis] - start[axis]) / way[axis];
        if (t0 > t1) std::swap(t0, t1);
        if (t0 > nearT) {
            nearT = t0;
            nearAxis = axis;
        }
        farT = std::min(farT, t1);
        if (nearT > farT) return false;
    }
    if (nearT < 0.0f || nearT > maxDistance) return false;
    hitDistance = nearT;
    // Same names as the grid walk below: moving +x enters a Left face, and so on.
    if (nearAxis == 0) hitFace = way[0] > 0.0f ? BlockFace::Left : BlockFace::Right;
    else if (nearAxis == 1) hitFace = way[1] > 0.0f ? BlockFace::Bottom : BlockFace::Top;
    else hitFace = way[2] > 0.0f ? BlockFace::Back : BlockFace::Front;
    return true;
}

// The cell on the outside of `face` of the cell x / y / z.
BlockPosition neighbourOutside(int x, int y, int z, BlockFace face) {
    switch (face) {
        case BlockFace::Left: return {x - 1, y, z};
        case BlockFace::Right: return {x + 1, y, z};
        case BlockFace::Bottom: return {x, y - 1, z};
        case BlockFace::Top: return {x, y + 1, z};
        case BlockFace::Back: return {x, y, z - 1};
        default: return {x, y, z + 1};
    }
}

}

bool raycastBlocks(const World& world, Vec3 origin, Vec3 direction,'''

VAR_OLD = "    bool enteredVoxel = false;\n"
VAR_NEW = "    bool enteredVoxel = false;\n    BlockBox partialBox{};   // DOOR_RAYCAST\n"

CHAIN_OLD = "        } else if (block != Block::Air && !isAnyWater(block)) {   // WATER_GEN\n"
CHAIN_NEW = '''        } else if (partialBlockBox(block, partialBox)) {   // DOOR_RAYCAST
            // A door / trapdoor fills only part of its cell: the ray goes on if it misses the board.
            float boxDistance = 0.0f;
            BlockFace boxFace = enteredFace;
            if (hitsBox(origin, direction, voxelX, voxelY, voxelZ, partialBox, maxDistance,
                        boxDistance, boxFace)) {
                hit = {{voxelX, voxelY, voxelZ},
                       neighbourOutside(voxelX, voxelY, voxelZ, boxFace),
                       boxFace, block, boxDistance};
                return true;
            }
''' + CHAIN_OLD

for anchor in (INCLUDE_OLD, FUNC_ANCHOR, VAR_OLD, CHAIN_OLD):
    if text.count(anchor) != 1:
        sys.exit("BlockRaycast.cpp does not look as expected (%r) - nothing changed" % anchor[:40])

text = (text.replace(INCLUDE_OLD, INCLUDE_NEW)
            .replace(FUNC_ANCHOR, FUNC_NEW)
            .replace(VAR_OLD, VAR_NEW)
            .replace(CHAIN_OLD, CHAIN_NEW))
shutil.copyfile(PATH, PATH + ".before_door_raycast")
with open(PATH, "w", encoding="utf-8") as f:
    f.write(text)
print("Done. Backup: " + PATH + ".before_door_raycast")
