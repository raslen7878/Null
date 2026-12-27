#pragma once
// WOOD_FENCES: every block that does not fill its whole cell, asked in one place.
// Doors and trapdoors: one box (DoorShape.hpp). Fences and fence gates: FenceShape.hpp.
#include "FenceShape.hpp"
#include "BellShape.hpp"
#include "BannerShape.hpp"
#include "ShapedShape.hpp" // SHAPED_BLOCKS
#include "SignShape.hpp"   // WOOD_SIGNS
#include "World.hpp"

enum class ShapeUse { Select, Collide };

// Blocks whose shape is a set of boxes (they are never a whole-cell obstacle).
inline bool isShapedBlock(Block block) {
    if (isSignBlock(block))
        return true; // WOOD_SIGNS
    return isOakDoorBlock(block) || isOakTrapdoorBlock(block) || isFenceBlock(block) ||
           isFenceGateBlock(block) || block == Block::Stonecutter ||
           isBellBlock(block) || isBannerBlock(block) || isCauldron(block) || isShapedPartial(block); // SHAPED_BLOCKS
}

// The arms of the fence at x, y, z (bit mask: 1 north, 2 east, 4 south, 8 west).
inline int fenceJoinsAt(const World& world, int woodType, int x, int y, int z) {
    const auto joins = [&](int dx, int dz, int direction) {
        Block other = Block::Air;
        return world.tryGetBlockAtWorld(x + dx, y, z + dz, other) &&
               fenceJoins(woodType, other, direction);
    };
    return (joins(0, -1, 0) ? 1 : 0) | (joins(1, 0, 1) ? 2 : 0) | (joins(0, 1, 2) ? 4 : 0) |
           (joins(-1, 0, 3) ? 8 : 0);
}

// Fills `out` (room for MaxShapeBoxes) with the boxes of `block` in the cell x, y, z, in block
// units inside the cell; returns how many. 0 for a block that is not shaped, or has no collision.
inline int blockShapeBoxes(const World& world, Block block, int x, int y, int z, ShapeUse use,
                           BlockBox* out) {
    if (isSignBlock(block)) { // WOOD_SIGNS: no collision, only the selection frame
        return use == ShapeUse::Select
                   ? signSelectBoxes(isStandingSignBlock(block), signRotation(block), out)
                   : 0;
    }
    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) {
        return partialBlockBox(block, out[0]) ? 1 : 0;
    }
    if (isFenceBlock(block)) {
        const int joins = fenceJoinsAt(world, fenceWoodType(block), x, y, z);
        return use == ShapeUse::Select ? fenceSelectBoxes(joins, out)
                                       : fenceCollisionBoxes(joins, out);
    }
    if (isFenceGateBlock(block)) {
        const int facing = fenceGateFacing(block);
        const bool open = isFenceGateOpen(block);
        return use == ShapeUse::Select ? gateSelectBoxes(facing, open, out)
                                       : gateCollisionBoxes(facing, open, out);
    }
    if (isBannerBlock(block)) // BANNER: no collision
        return use == ShapeUse::Select ? bannerSelectBoxes(block, out) : 0;
    if (isCauldron(block)) { // CAULDRON_SHAPE: picked as a block, walked into as a tub
        if (use == ShapeUse::Select) {
            out[0] = {0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
            return 1;
        }
        const float u = 1.0f / 16.0f;
        out[0] = {0.0f, 3 * u, 0.0f, 1.0f, 4 * u, 1.0f};
        out[1] = {0.0f, 4 * u, 0.0f, 2 * u, 1.0f, 1.0f};
        out[2] = {14 * u, 4 * u, 0.0f, 1.0f, 1.0f, 1.0f};
        out[3] = {2 * u, 4 * u, 0.0f, 14 * u, 1.0f, 2 * u};
        out[4] = {2 * u, 4 * u, 14 * u, 14 * u, 1.0f, 1.0f};
        return 5;
    }
    if (isBellBlock(block)) { // BELL: the same boxes ringing or not
        BellBox bell[5];
        const int count = bellBoxes(bellWithRinging(block, false), bell);
        for (int i = 0; i < count; ++i)
            out[i] = {bell[i].x0 / 16.0f, bell[i].y0 / 16.0f, bell[i].z0 / 16.0f,
                      bell[i].x1 / 16.0f, bell[i].y1 / 16.0f, bell[i].z1 / 16.0f};
        return count;
    }
    if (block == Block::Stonecutter) {
        out[0] = {0.0f, 0.0f, 0.0f, 1.0f, 0.65f, 1.0f};
        return 1;
    }
    if (isShapedPartial(block)) { // SHAPED_BLOCKS: slabs, stairs, walls
        const auto at = [&](int dx, int dy, int dz) {
            Block other = Block::Air;
            return world.tryGetBlockAtWorld(x + dx, y + dy, z + dz, other) ? other : Block::Air;
        };
        const int code = isShapedStairs(block) ? stairsShapeAt(block, at)
                         : isShapedWall(block) ? wallCodeAt(at)
                                               : 0;
        return shapedBoxes(block, code,
                           use == ShapeUse::Select ? ShapedUse::Select : ShapedUse::Collide, out);
    }
    return 0;
}
