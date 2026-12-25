#pragma once
// SHAPED_BLOCKS: the part that needs the block helpers of Chunk.hpp (isPlantBlock ...). Included
// by Chunk.hpp just before skyLightAfterBlock(), so the mesh can use it.
#include "ShapedBlocks.hpp"

// Does a wall join this neighbour? Another wall, or a whole solid block.
inline bool wallJoinsBlock(Block other) {
    if (isShapedWall(other))
        return true;
    if (isShapedPartial(other))
        return false;
    return other != Block::Air && other != Block::Glass && other != Block::IronBars &&
           other != Block::IronChain && other != Block::BrewingStand &&
           !(other >= Block::HopperState0 && other <= Block::HopperStateLast) // HOPPER_BLOCK
           && !isTurtleEgg(other)                                             // TURTLE_EGGS
           && other != Block::Stonecutter && other != Block::FlowerPot &&
           other != Block::SnowLayer && !isPlantBlock(other) && !isLeavesBlock(other) &&
           !isBedBlock(other) && !isAnyWater(other) && !isThinGroundCover(other) &&
           !isOakDoorBlock(other) && !isOakTrapdoorBlock(other) && !isFenceBlock(other) &&
           !isFenceGateBlock(other);
}

// The code of the wall whose neighbours are given by at(dx, dy, dz) (see wallArm()).
template <class At> inline int wallCodeAt(const At& at) {
    const int stepX[4] = {0, 1, 0, -1};
    const int stepZ[4] = {-1, 0, 1, 0};
    const Block above = at(0, 1, 0);
    const bool aboveWall = isShapedWall(above);
    int code = 0;
    int arms = 0;
    bool joined[4]{};
    for (int direction = 0; direction < 4; ++direction) {
        joined[direction] = wallJoinsBlock(at(stepX[direction], 0, stepZ[direction]));
        if (!joined[direction])
            continue;
        ++arms;
        // A tall arm: the wall goes on above it (or a solid block sits above the arm).
        bool tall = false;
        if (aboveWall) {
            tall = wallJoinsBlock(at(stepX[direction], 1, stepZ[direction]));
        } else if (above != Block::Air && wallJoinsBlock(above)) {
            tall = true;
        }
        code |= (tall ? 2 : 1) << (2 * direction);
    }
    const bool straight = arms == 2 && ((joined[0] && joined[2]) || (joined[1] && joined[3]));
    const bool somethingAbove = above != Block::Air && !isPlantBlock(above) && !isAnyWater(above) &&
                                !isThinGroundCover(above);
    if (!straight || somethingAbove)
        code |= WallPostBit;
    return code;
}
