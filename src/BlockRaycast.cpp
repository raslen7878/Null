#include "BlockRaycast.hpp"

#include "BlockShapes.hpp" // WOOD_FENCES
#include "DoorShape.hpp"   // DOOR_RAYCAST
#include "World.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace {

int sign(float value) {
    return value > 0.0f ? 1 : value < 0.0f ? -1 : 0;
}

// Does the ray touch a thin ground-cover layer between the
// distances `entry` and `exit` (where it is inside the cell)?
bool hitsThinLayer(Vec3 origin, Vec3 direction, int voxelY, float height, float entry, float exit,
                   BlockFace entryFace, float& hitDistance, BlockFace& hitFace) {
    const float bottom = static_cast<float>(voxelY);
    const float top = bottom + height;
    float enter = entry;
    float leave = exit;
    BlockFace face = entryFace;
    if (direction.y == 0.0f) {
        if (origin.y < bottom || origin.y > top)
            return false;
    } else {
        const float atBottom = (bottom - origin.y) / direction.y;
        const float atTop = (top - origin.y) / direction.y;
        const float nearT = std::min(atBottom, atTop);
        const float farT = std::max(atBottom, atTop);
        if (nearT > enter) {
            enter = nearT;
            face = direction.y > 0.0f ? BlockFace::Bottom : BlockFace::Top;
        }
        leave = std::min(leave, farT);
    }
    if (enter > leave)
        return false;
    hitDistance = std::max(enter, 0.0f);
    hitFace = face;
    return true;
}

// DOOR_RAYCAST: where does the ray first touch `box` (a box inside the cell voxelX/Y/Z)?
// False when it misses, starts inside the box or the hit is further than maxDistance.
bool hitsBox(Vec3 origin, Vec3 direction, int voxelX, int voxelY, int voxelZ, const BlockBox& box,
             float maxDistance, float& hitDistance, BlockFace& hitFace) {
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
            if (start[axis] < low[axis] || start[axis] > high[axis])
                return false;
            continue;
        }
        float t0 = (low[axis] - start[axis]) / way[axis];
        float t1 = (high[axis] - start[axis]) / way[axis];
        if (t0 > t1)
            std::swap(t0, t1);
        if (t0 > nearT) {
            nearT = t0;
            nearAxis = axis;
        }
        farT = std::min(farT, t1);
        if (nearT > farT)
            return false;
    }
    if (nearT < 0.0f || nearT > maxDistance)
        return false;
    hitDistance = nearT;
    // Same names as the grid walk below: moving +x enters a Left face, and so on.
    if (nearAxis == 0)
        hitFace = way[0] > 0.0f ? BlockFace::Left : BlockFace::Right;
    else if (nearAxis == 1)
        hitFace = way[1] > 0.0f ? BlockFace::Bottom : BlockFace::Top;
    else
        hitFace = way[2] > 0.0f ? BlockFace::Back : BlockFace::Front;
    return true;
}

// The cell on the outside of `face` of the cell x / y / z.
BlockPosition neighbourOutside(int x, int y, int z, BlockFace face) {
    switch (face) {
    case BlockFace::Left:
        return {x - 1, y, z};
    case BlockFace::Right:
        return {x + 1, y, z};
    case BlockFace::Bottom:
        return {x, y - 1, z};
    case BlockFace::Top:
        return {x, y + 1, z};
    case BlockFace::Back:
        return {x, y, z - 1};
    default:
        return {x, y, z + 1};
    }
}

} // namespace

bool raycastBlocks(const World& world, Vec3 origin, Vec3 direction, float maxDistance,
                   BlockRayHit& hit) {
    direction = normalize(direction);
    if (dot(direction, direction) == 0.0f || maxDistance < 0.0f)
        return false;

    int voxelX = static_cast<int>(std::floor(origin.x));
    int voxelY = static_cast<int>(std::floor(origin.y));
    int voxelZ = static_cast<int>(std::floor(origin.z));
    const int stepX = sign(direction.x);
    const int stepY = sign(direction.y);
    const int stepZ = sign(direction.z);
    const float infinity = std::numeric_limits<float>::infinity();

    const float deltaX = stepX == 0 ? infinity : std::abs(1.0f / direction.x);
    const float deltaY = stepY == 0 ? infinity : std::abs(1.0f / direction.y);
    const float deltaZ = stepZ == 0 ? infinity : std::abs(1.0f / direction.z);
    float nextX = stepX > 0   ? (static_cast<float>(voxelX + 1) - origin.x) * deltaX
                  : stepX < 0 ? (origin.x - static_cast<float>(voxelX)) * deltaX
                              : infinity;
    float nextY = stepY > 0   ? (static_cast<float>(voxelY + 1) - origin.y) * deltaY
                  : stepY < 0 ? (origin.y - static_cast<float>(voxelY)) * deltaY
                              : infinity;
    float nextZ = stepZ > 0   ? (static_cast<float>(voxelZ + 1) - origin.z) * deltaZ
                  : stepZ < 0 ? (origin.z - static_cast<float>(voxelZ)) * deltaZ
                              : infinity;

    BlockFace enteredFace = BlockFace::Left;
    BlockPosition previous{voxelX, voxelY, voxelZ};
    float distance = 0.0f;
    bool enteredVoxel = false;
    BlockBox shapeBoxes[MaxShapeBoxes]; // DOOR_RAYCAST / WOOD_FENCES
    int shapeCount = 0;
    while (distance <= maxDistance) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(voxelX, voxelY, voxelZ, block)) {
            return false;
        }
        if (isThinGroundCover(block)) {
            // Only the thin slab can be hit; the air above it is see-through.
            float layerDistance = 0.0f;
            BlockFace layerFace = enteredFace;
            const float exitDistance = std::min({nextX, nextY, nextZ});
            if (enteredVoxel &&
                hitsThinLayer(origin, direction, voxelY,
                              block == Block::SnowLayer ? 2.0f / 16.0f : 1.0f / 16.0f, distance,
                              exitDistance, enteredFace, layerDistance, layerFace)) {
                hit = {{voxelX, voxelY, voxelZ}, previous, layerFace, block, layerDistance};
                return true;
            }
        } else if ((shapeCount = blockShapeBoxes(world, block, voxelX, voxelY, voxelZ,
                                                 ShapeUse::Select, shapeBoxes)) > 0) {
            // DOOR_RAYCAST / WOOD_FENCES: a door, trapdoor, fence or gate fills only part of its
            // cell: the ray goes on if it misses every box, and the nearest box is the hit.
            float bestDistance = infinity;
            BlockFace bestFace = enteredFace;
            for (int index = 0; index < shapeCount; ++index) {
                float boxDistance = 0.0f;
                BlockFace boxFace = enteredFace;
                if (hitsBox(origin, direction, voxelX, voxelY, voxelZ, shapeBoxes[index],
                            maxDistance, boxDistance, boxFace) &&
                    boxDistance < bestDistance) {
                    bestDistance = boxDistance;
                    bestFace = boxFace;
                }
            }
            if (bestDistance < infinity) {
                hit = {{voxelX, voxelY, voxelZ},
                       neighbourOutside(voxelX, voxelY, voxelZ, bestFace),
                       bestFace,
                       block,
                       bestDistance};
                return true;
            }
        } else if (block != Block::Air && !isAnyWater(block)) { // WATER_GEN
            if (!enteredVoxel)
                return false;
            hit = {{voxelX, voxelY, voxelZ}, previous, enteredFace, block, distance};
            return true;
        }

        // floor() gives the correct containing voxel on both sides of world coordinate zero.
        previous = {voxelX, voxelY, voxelZ};
        if (nextX <= nextY && nextX <= nextZ) {
            distance = nextX;
            if (distance > maxDistance)
                break;
            voxelX += stepX;
            nextX += deltaX;
            enteredFace = stepX > 0 ? BlockFace::Left : BlockFace::Right;
        } else if (nextY <= nextZ) {
            distance = nextY;
            if (distance > maxDistance)
                break;
            voxelY += stepY;
            nextY += deltaY;
            enteredFace = stepY > 0 ? BlockFace::Bottom : BlockFace::Top;
        } else {
            distance = nextZ;
            if (distance > maxDistance)
                break;
            voxelZ += stepZ;
            nextZ += deltaZ;
            enteredFace = stepZ > 0 ? BlockFace::Back : BlockFace::Front;
        }
        enteredVoxel = true;
    }
    return false;
}
