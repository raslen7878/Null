#pragma once
// SHAPED_BLOCKS: the boxes of slabs, stairs and walls, in block units (0..1 inside the cell; a
// wall's collision is 1.5 high, like a fence). The mesh (Chunk.cpp), the selection frame, the
// ray, the player collision and the item models all use these, so they agree.
//
// The shape does not depend on the material: only on the kind (slab / stairs / wall) and on a
// small "code" taken from the neighbours (stairs corner, wall arms). The texture comes from
// Chunk::textureForBlock, which asks the material of the family (see ShapedBlocks.hpp).
#include "FenceShape.hpp"
#include "ShapedNeighbours.hpp"
#include "TextureAtlasLayout.hpp"

enum class ShapedUse { Visual, Select, Collide };

// A box of a stair or slab seen from the way it faces: `right` runs from the left to the right
// of the stair (looking the way it climbs), `forward` from its back to its front (the high
// side). Both are 0..1.
inline BlockBox shapedLocalBox(int facing, float right0, float right1, float forward0,
                               float forward1, float y0, float y1) {
    float x0 = 0.0f, x1 = 0.0f, z0 = 0.0f, z1 = 0.0f;
    switch (facing & 3) {
    case 0:
        x0 = right0;
        x1 = right1;
        z0 = 1.0f - forward1;
        z1 = 1.0f - forward0;
        break;
    case 1:
        x0 = forward0;
        x1 = forward1;
        z0 = right0;
        z1 = right1;
        break;
    case 2:
        x0 = 1.0f - right1;
        x1 = 1.0f - right0;
        z0 = forward0;
        z1 = forward1;
        break;
    default:
        x0 = 1.0f - forward1;
        x1 = 1.0f - forward0;
        z0 = 1.0f - right1;
        z1 = 1.0f - right0;
        break;
    }
    return {x0, y0, z0, x1, y1, z1};
}

// Stairs: a half-height slab plus the high part. `shape` is a StairsShape.
inline int stairsBoxes(int facing, int half, int shape, BlockBox* out) {
    const bool top = half == ShapedTop;
    const float baseLow = top ? 0.5f : 0.0f;
    const float baseHigh = top ? 1.0f : 0.5f;
    const float stepLow = top ? 0.0f : 0.5f;
    const float stepHigh = top ? 0.5f : 1.0f;
    int count = 0;
    out[count++] = {0.0f, baseLow, 0.0f, 1.0f, baseHigh, 1.0f};
    switch (shape) {
    case StairsOuterLeft:
        out[count++] = shapedLocalBox(facing, 0.0f, 0.5f, 0.5f, 1.0f, stepLow, stepHigh);
        break;
    case StairsOuterRight:
        out[count++] = shapedLocalBox(facing, 0.5f, 1.0f, 0.5f, 1.0f, stepLow, stepHigh);
        break;
    case StairsInnerLeft:
        out[count++] = shapedLocalBox(facing, 0.0f, 1.0f, 0.5f, 1.0f, stepLow, stepHigh);
        out[count++] = shapedLocalBox(facing, 0.0f, 0.5f, 0.0f, 0.5f, stepLow, stepHigh);
        break;
    case StairsInnerRight:
        out[count++] = shapedLocalBox(facing, 0.0f, 1.0f, 0.5f, 1.0f, stepLow, stepHigh);
        out[count++] = shapedLocalBox(facing, 0.5f, 1.0f, 0.0f, 0.5f, stepLow, stepHigh);
        break;
    default:
        out[count++] = shapedLocalBox(facing, 0.0f, 1.0f, 0.5f, 1.0f, stepLow, stepHigh);
        break;
    }
    return count;
}

// Wall: a post (4..12 wide) and arms 6 wide. The drawn arm stops at the post; the selection and
// the collision arms go through it (like Minecraft). Heights: low arm 14/16, tall arm and post
// 16/16, collision 24/16.
inline int wallBoxes(int code, ShapedUse use, BlockBox* out) {
    const float u = 1.0f / 16.0f;
    const bool collide = use == ShapedUse::Collide;
    const bool through = use != ShapedUse::Visual;
    const float postHeight = collide ? 1.5f : 1.0f;
    int count = 0;
    if (code & WallPostBit)
        out[count++] = {4 * u, 0.0f, 4 * u, 12 * u, postHeight, 12 * u};
    for (int direction = 0; direction < 4; ++direction) {
        const int arm = wallArm(code, direction);
        if (arm == 0)
            continue;
        const float height = collide ? 1.5f : arm == 2 ? 1.0f : 14 * u;
        const float reach = through ? 11 * u : 8 * u;
        const float reachNear = through ? 5 * u : 8 * u;
        switch (direction) {
        case 0:
            out[count++] = {5 * u, 0.0f, 0.0f, 11 * u, height, reach};
            break;
        case 1:
            out[count++] = {reachNear, 0.0f, 5 * u, 1.0f, height, 11 * u};
            break;
        case 2:
            out[count++] = {5 * u, 0.0f, reachNear, 11 * u, height, 1.0f};
            break;
        default:
            out[count++] = {0.0f, 0.0f, 5 * u, reach, height, 11 * u};
            break;
        }
    }
    return count;
}

// The boxes of a shaped block. `code` is stairsShapeAt() for stairs, wallCodeAt() for walls
// (ignored for slabs). Returns 0 for a block that is not in a family.
inline int shapedBoxes(Block block, int code, ShapedUse use, BlockBox* out) {
    switch (shapedKindOf(block)) {
    case ShapedKind::Slab: {
        const int half = shapedSlabHalf(block);
        out[0] = half == ShapedTop      ? BlockBox{0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f}
                 : half == ShapedBottom ? BlockBox{0.0f, 0.0f, 0.0f, 1.0f, 0.5f, 1.0f}
                                        : BlockBox{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
        return 1;
    }
    case ShapedKind::Stairs:
        return stairsBoxes(shapedStairsFacing(block), shapedStairsHalf(block), code, out);
    case ShapedKind::Wall:
        return wallBoxes(code, use, out);
    default:
        return 0;
    }
}

// The shape in the inventory, in the hand and as a dropped item (no neighbours).
inline int shapedItemBoxes(Block block, BlockBox* out) {
    const int code = isShapedWall(block) ? WallPostBit : StairsStraight;
    return shapedBoxes(block, code, ShapedUse::Visual, out);
}

// ---- a model for items -----------------------------------------------------------------------
// Calls emit(x, y, z, u, v, face) for every vertex (triangles, 6 per face) of the item shape,
// centred on the origin like the dropped-item and held-item models (-0.5 .. 0.5). The texture
// is mapped by position, so a slab shows the half of the tile that fits.
template <class Emit> inline void emitShapedModel(Block block, Emit&& emit) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = shapedItemBoxes(block, boxes);
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        const float lo[3] = {b.minX, b.minY, b.minZ};
        const float hi[3] = {b.maxX, b.maxY, b.maxZ};
        for (int face = 0; face < 6; ++face) {
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(Chunk::textureForBlock(block, face)));
            for (int corner : order) {
                float p[3];
                for (int axis = 0; axis < 3; ++axis) {
                    p[axis] =
                        Chunk::FaceCornerOffsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
                }
                float tu = 0.0f;
                float tv = 0.0f;
                switch (face) {
                case 0:
                    tu = p[2];
                    tv = p[1];
                    break;
                case 1:
                    tu = 1.0f - p[2];
                    tv = p[1];
                    break;
                case 2:
                    tu = p[0];
                    tv = 1.0f - p[2];
                    break;
                case 3:
                    tu = p[0];
                    tv = p[2];
                    break;
                case 4:
                    tu = 1.0f - p[0];
                    tv = p[1];
                    break;
                default:
                    tu = p[0];
                    tv = p[1];
                    break;
                }
                emit(p[0] - 0.5f, p[1] - 0.5f, p[2] - 0.5f, uv.u0 + (uv.u1 - uv.u0) * tu,
                     uv.vBottom + (uv.vTop - uv.vBottom) * tv, face);
            }
        }
    }
}
