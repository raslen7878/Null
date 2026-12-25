#!/usr/bin/env python3
"""SHAPED_BLOCKS: slabs, stairs and walls for a whole list of materials.

    python3 apply_shapes.py [project_dir]            apply (default: current directory)
    python3 apply_shapes.py [project_dir] --dry-run  check that every patch fits, write nothing
    python3 apply_shapes.py [project_dir] --undo     put everything back

What it does
  * adds three headers next to Chunk.hpp: ShapedBlocks.hpp (ids + the list of materials),
    ShapedNeighbours.hpp (wall arms) and ShapedShape.hpp (the boxes of the three shapes);
  * patches the game files so the new blocks are drawn, selected, collided with, placed, broken,
    dropped, shown in the inventory / hand, crafted and cut in the stonecutter.
  * every patched file is first copied to <file>.before_shapes; --undo restores those copies.

To add a material later: add one row to ShapedFamilies in ShapedBlocks.hpp (at the END of the
list: saved worlds store the ids) and rebuild.
"""
import os
import re
import sys

BACKUP = ".before_shapes"
NEW_FILES = ["ShapedBlocks.hpp", "ShapedNeighbours.hpp", "ShapedShape.hpp"]

HEADERS = {
    "ShapedBlocks.hpp": r'''#pragma once
// SHAPED_BLOCKS: slabs, stairs and walls for a whole list of materials.
//
// This file is included by Chunk.hpp right after `enum class Block`, so it can only use the
// Block enum (no textures, no World). The geometry (boxes) lives in ShapedShape.hpp.
//
// How it works
//   * Every material is one row of ShapedFamilies below. Adding a material = adding one row.
//   * Each row owns 12 consecutive block ids that come after Block::ChiseledTuffBricks:
//        +0 slab (bottom)  +1 slab (top)  +2 double slab (a normal full cube)
//        +3..+6 stairs, bottom half, facing north / east / south / west
//        +7..+10 stairs, top half (upside down), facing north / east / south / west
//        +11 wall   (its arms and its post come from the neighbours, nothing is stored)
//     The stairs corners (inner / outer) also come from the neighbours.
//   * The ids are numbers, not enum names, so 40 materials do not add 480 enumerators.
//   * NEVER reorder or delete a row of ShapedFamilies: saved worlds store these ids. Only append.
#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

struct ShapedFamily {
    const char* name;   // "Stone"  ->  "Stone Slab", "Stone Stairs", "Stone Wall"
    Block source;       // gives hardness, tool, sound and (when woodType < 0) the textures
    int woodType;       // >= 0: the planks texture of that wood (same numbers as the fences)
    bool wall;          // does this material have a wall?
};

// ---- the list of materials (append only) ---------------------------------------------------
// Wood: oak (0), spruce (1), birch (2), jungle (3), acacia (4), dark oak (5), mangrove (6),
// cherry (7), pale oak (8), bamboo (9), crimson (10), warped (11), poplar (12).
// Oak, jungle and acacia planks are not blocks in this project, so `source` is a stand-in that
// only supplies "wood" hardness and sound.
inline constexpr ShapedFamily ShapedFamilies[] = {
    {"Stone", Block::Stone, -1, false},
    {"Cobblestone", Block::Cobblestone, -1, true},
    {"Mossy Cobblestone", Block::MossyCobblestone, -1, true},
    {"Stone Brick", Block::StoneBricks, -1, true},
    {"Sandstone", Block::Sandstone, -1, true},
    {"Cut Sandstone", Block::CutSandstone, -1, false},
    {"Smooth Sandstone", Block::SmoothSandstone, -1, false},
    {"Red Sandstone", Block::RedSandstone, -1, true},
    {"Cut Red Sandstone", Block::CutRedSandstone, -1, false},
    {"Granite", Block::Granite, -1, true},
    {"Polished Granite", Block::PolishedGranite, -1, false},
    {"Diorite", Block::Diorite, -1, true},
    {"Polished Diorite", Block::PolishedDiorite, -1, false},
    {"Andesite", Block::Andesite, -1, true},
    {"Polished Andesite", Block::PolishedAndesite, -1, false},
    {"Cobbled Deepslate", Block::CobbledDeepslate, -1, true},
    {"Polished Deepslate", Block::PolishedDeepslate, -1, true},
    {"Deepslate Brick", Block::DeepslateBricks, -1, true},
    {"Deepslate Tile", Block::DeepslateTiles, -1, true},
    {"Tuff", Block::Tuff, -1, true},
    {"Polished Tuff", Block::PolishedTuff, -1, true},
    {"Tuff Brick", Block::TuffBricks, -1, true},
    {"Brick", Block::BrickBlock, -1, true},
    {"Cut Copper", Block::CutCopperBlock, -1, false},
    {"Exposed Cut Copper", Block::ExposedCutCopperBlock, -1, false},
    {"Weathered Cut Copper", Block::WeatheredCutCopperBlock, -1, false},
    {"Oxidized Cut Copper", Block::OxidizedCutCopperBlock, -1, false},
    {"Oak", Block::BirchPlanks, 0, false},
    {"Spruce", Block::SprucePlanks, 1, false},
    {"Birch", Block::BirchPlanks, 2, false},
    {"Jungle", Block::BirchPlanks, 3, false},
    {"Acacia", Block::BirchPlanks, 4, false},
    {"Dark Oak", Block::DarkOakPlanks, 5, false},
    {"Mangrove", Block::MangrovePlanks, 6, false},
    {"Cherry", Block::CherryPlanks, 7, false},
    {"Pale Oak", Block::PaleOakPlanks, 8, false},
    {"Bamboo", Block::BambooPlanks, 9, false},
    {"Crimson", Block::CrimsonPlanks, 10, false},
    {"Warped", Block::WarpedPlanks, 11, false},
    {"Poplar", Block::PoplarPlanks, 12, false},
};

inline constexpr int ShapedFamilyCount =
    static_cast<int>(sizeof(ShapedFamilies) / sizeof(ShapedFamilies[0]));
inline constexpr int ShapedStatesPerFamily = 12;
inline constexpr int ShapedFirstBlock = static_cast<int>(Block::ChiseledTuffBricks) + 1;
inline constexpr std::size_t ShapedBlockEnd = static_cast<std::size_t>(
    ShapedFirstBlock + ShapedFamilyCount * ShapedStatesPerFamily);

enum class ShapedKind : int { None, Slab, Stairs, Wall };
// Slab halves.
inline constexpr int ShapedBottom = 0;
inline constexpr int ShapedTop = 1;
inline constexpr int ShapedDouble = 2;

// ---- decoding ------------------------------------------------------------------------------
inline bool isShapedFamilyBlock(Block block) {
    const int id = static_cast<int>(block);
    return id >= ShapedFirstBlock && id < static_cast<int>(ShapedBlockEnd);
}
inline int shapedFamilyIndex(Block block) {
    return (static_cast<int>(block) - ShapedFirstBlock) / ShapedStatesPerFamily;
}
inline int shapedLocalState(Block block) {
    return (static_cast<int>(block) - ShapedFirstBlock) % ShapedStatesPerFamily;
}
inline const ShapedFamily& shapedFamilyAt(int family) { return ShapedFamilies[family]; }
inline const ShapedFamily& shapedFamilyOf(Block block) {
    return ShapedFamilies[shapedFamilyIndex(block)];
}
inline ShapedKind shapedKindOf(Block block) {
    if (!isShapedFamilyBlock(block)) return ShapedKind::None;
    const int local = shapedLocalState(block);
    return local < 3 ? ShapedKind::Slab : local < 11 ? ShapedKind::Stairs : ShapedKind::Wall;
}
inline bool isShapedSlab(Block block) { return shapedKindOf(block) == ShapedKind::Slab; }
inline bool isShapedStairs(Block block) { return shapedKindOf(block) == ShapedKind::Stairs; }
inline bool isShapedWall(Block block) { return shapedKindOf(block) == ShapedKind::Wall; }
inline bool isShapedDoubleSlab(Block block) {
    return isShapedFamilyBlock(block) && shapedLocalState(block) == 2;
}
// A block that does not fill its cell: everything of the family except the double slab (that one
// is an ordinary full cube).
inline bool isShapedPartial(Block block) {
    return isShapedFamilyBlock(block) && shapedLocalState(block) != 2;
}
inline int shapedSlabHalf(Block block) { return shapedLocalState(block); }          // 0 / 1 / 2
inline int shapedStairsFacing(Block block) { return (shapedLocalState(block) - 3) % 4; }
inline int shapedStairsHalf(Block block) { return (shapedLocalState(block) - 3) / 4; }   // 0 bottom

inline Block shapedBlockId(int family, int local) {
    return static_cast<Block>(ShapedFirstBlock + family * ShapedStatesPerFamily + local);
}
inline Block shapedSlabBlock(int family, int half) { return shapedBlockId(family, half); }
inline Block shapedStairsBlock(int family, int facing, int half) {
    return shapedBlockId(family, 3 + half * 4 + (facing & 3));
}
inline Block shapedWallBlock(int family) { return shapedBlockId(family, 11); }

// What hardness, tool, sound and particles should look at.
inline Block shapedBaseBlock(Block block) {
    return isShapedFamilyBlock(block) ? shapedFamilyOf(block).source : block;
}

// ---- items ---------------------------------------------------------------------------------
// The item in the inventory is always the same state: bottom slab, stairs facing north (bottom
// half), wall. Placing it picks the real state.
inline bool isShapedItemBlock(Block block) {
    if (!isShapedFamilyBlock(block)) return false;
    const int local = shapedLocalState(block);
    if (local == 0 || local == 3) return true;
    return local == 11 && shapedFamilyOf(block).wall;
}
// The item a broken block gives (a double slab gives two, see shapedDropCount).
inline Block shapedItemOf(Block block) {
    if (!isShapedFamilyBlock(block)) return block;
    const int family = shapedFamilyIndex(block);
    switch (shapedKindOf(block)) {
        case ShapedKind::Slab: return shapedSlabBlock(family, ShapedBottom);
        case ShapedKind::Stairs: return shapedStairsBlock(family, 0, ShapedBottom);
        default: return shapedWallBlock(family);
    }
}
inline int shapedDropCount(Block block) { return isShapedDoubleSlab(block) ? 2 : 1; }

// "Stone Slab", "Oak Stairs", "Cobblestone Wall". The returned pointer stays valid.
inline const char* shapedDisplayName(Block block) {
    static const std::vector<std::string> names = [] {
        std::vector<std::string> result;
        result.reserve(static_cast<std::size_t>(ShapedFamilyCount) * ShapedStatesPerFamily);
        for (int family = 0; family < ShapedFamilyCount; ++family) {
            const std::string base = ShapedFamilies[family].name;
            for (int local = 0; local < ShapedStatesPerFamily; ++local) {
                result.push_back(base + (local < 3 ? " Slab" : local < 11 ? " Stairs" : " Wall"));
            }
        }
        return result;
    }();
    if (!isShapedFamilyBlock(block)) return "";
    return names[static_cast<std::size_t>(shapedFamilyIndex(block)) * ShapedStatesPerFamily
                 + static_cast<std::size_t>(shapedLocalState(block))].c_str();
}

// ---- stonecutter -----------------------------------------------------------------------------
// A material that is a block (not wood) can be cut into its slab (x2), its stairs (x1) and its
// wall (x1). These recipes come after the ones the stonecutter already had for that block.
inline int shapedFamilyForSource(Block source) {
    for (int family = 0; family < ShapedFamilyCount; ++family) {
        if (ShapedFamilies[family].woodType < 0 && ShapedFamilies[family].source == source) {
            return family;
        }
    }
    return -1;
}
inline int shapedStonecutterCount(Block input) {
    const int family = shapedFamilyForSource(input);
    return family < 0 ? 0 : ShapedFamilies[family].wall ? 3 : 2;
}
inline Block shapedStonecutterResult(Block input, int recipe) {
    const int family = shapedFamilyForSource(input);
    if (family < 0 || recipe < 0 || recipe >= shapedStonecutterCount(input)) return Block::Air;
    return recipe == 0 ? shapedSlabBlock(family, ShapedBottom)
         : recipe == 1 ? shapedStairsBlock(family, 0, ShapedBottom)
         : shapedWallBlock(family);
}
inline int shapedStonecutterOutputCount(Block input, int recipe) {
    return shapedStonecutterResult(input, recipe) == Block::Air ? 0 : recipe == 0 ? 2 : 1;
}

// ---- neighbours -> shape code ----------------------------------------------------------------
// `at(dx, dy, dz)` returns the block next to the one being looked at (the mesh and the world
// give different lookups, so this is a template).
// facing: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x). "Left" is (facing + 3) % 4.
inline int shapedStepX(int facing) { return (facing & 3) == 1 ? 1 : (facing & 3) == 3 ? -1 : 0; }
inline int shapedStepZ(int facing) { return (facing & 3) == 0 ? -1 : (facing & 3) == 2 ? 1 : 0; }

enum StairsShape : int { StairsStraight = 0, StairsInnerLeft, StairsInnerRight,
                         StairsOuterLeft, StairsOuterRight };

// Same rules as Minecraft (StairBlock.getStairsShape).
template <class At>
inline int stairsShapeAt(Block self, const At& at) {
    const int facing = shapedStairsFacing(self);
    const int half = shapedStairsHalf(self);
    const int left = (facing + 3) & 3;
    const auto sameHalfStairs = [&](Block other) {
        return isShapedStairs(other) && shapedStairsHalf(other) == half;
    };
    const auto canTakeShape = [&](int direction) {
        const Block other = at(shapedStepX(direction), 0, shapedStepZ(direction));
        return !(isShapedStairs(other) && shapedStairsFacing(other) == facing
                 && shapedStairsHalf(other) == half);
    };
    const Block front = at(shapedStepX(facing), 0, shapedStepZ(facing));
    if (sameHalfStairs(front)) {
        const int frontFacing = shapedStairsFacing(front);
        if ((frontFacing & 1) != (facing & 1) && canTakeShape((frontFacing + 2) & 3)) {
            return frontFacing == left ? StairsOuterLeft : StairsOuterRight;
        }
    }
    const Block back = at(-shapedStepX(facing), 0, -shapedStepZ(facing));
    if (sameHalfStairs(back)) {
        const int backFacing = shapedStairsFacing(back);
        if ((backFacing & 1) != (facing & 1) && canTakeShape(backFacing)) {
            return backFacing == left ? StairsInnerLeft : StairsInnerRight;
        }
    }
    return StairsStraight;
}

// Wall code: 2 bits per arm (0 none, 1 low, 2 tall) for north, east, south, west (bits 0..7),
// and bit 8 = the post is drawn.
inline constexpr int WallPostBit = 1 << 8;
inline int wallArm(int code, int direction) { return (code >> (2 * (direction & 3))) & 3; }
''',
    "ShapedNeighbours.hpp": r'''#pragma once
// SHAPED_BLOCKS: the part that needs the block helpers of Chunk.hpp (isPlantBlock ...). Included
// by Chunk.hpp just before skyLightAfterBlock(), so the mesh can use it.
#include "ShapedBlocks.hpp"

// Does a wall join this neighbour? Another wall, or a whole solid block.
inline bool wallJoinsBlock(Block other) {
    if (isShapedWall(other)) return true;
    if (isShapedPartial(other)) return false;
    return other != Block::Air && other != Block::Glass && other != Block::IronBars
        && other != Block::IronChain && other != Block::BrewingStand
        && other != Block::Stonecutter && other != Block::FlowerPot
        && other != Block::SnowLayer
        && !isPlantBlock(other) && !isLeavesBlock(other) && !isBedBlock(other)
        && !isAnyWater(other) && !isThinGroundCover(other)
        && !isOakDoorBlock(other) && !isOakTrapdoorBlock(other)
        && !isFenceBlock(other) && !isFenceGateBlock(other);
}

// The code of the wall whose neighbours are given by at(dx, dy, dz) (see wallArm()).
template <class At>
inline int wallCodeAt(const At& at) {
    const int stepX[4] = {0, 1, 0, -1};
    const int stepZ[4] = {-1, 0, 1, 0};
    const Block above = at(0, 1, 0);
    const bool aboveWall = isShapedWall(above);
    int code = 0;
    int arms = 0;
    bool joined[4]{};
    for (int direction = 0; direction < 4; ++direction) {
        joined[direction] = wallJoinsBlock(at(stepX[direction], 0, stepZ[direction]));
        if (!joined[direction]) continue;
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
    const bool straight = arms == 2
        && ((joined[0] && joined[2]) || (joined[1] && joined[3]));
    const bool somethingAbove = above != Block::Air && !isPlantBlock(above)
        && !isAnyWater(above) && !isThinGroundCover(above);
    if (!straight || somethingAbove) code |= WallPostBit;
    return code;
}
''',
    "ShapedShape.hpp": r'''#pragma once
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
        case 0: x0 = right0;        x1 = right1;        z0 = 1.0f - forward1; z1 = 1.0f - forward0; break;
        case 1: x0 = forward0;      x1 = forward1;      z0 = right0;          z1 = right1;          break;
        case 2: x0 = 1.0f - right1; x1 = 1.0f - right0; z0 = forward0;        z1 = forward1;        break;
        default: x0 = 1.0f - forward1; x1 = 1.0f - forward0; z0 = 1.0f - right1; z1 = 1.0f - right0; break;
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
    if (code & WallPostBit) out[count++] = {4 * u, 0.0f, 4 * u, 12 * u, postHeight, 12 * u};
    for (int direction = 0; direction < 4; ++direction) {
        const int arm = wallArm(code, direction);
        if (arm == 0) continue;
        const float height = collide ? 1.5f : arm == 2 ? 1.0f : 14 * u;
        const float reach = through ? 11 * u : 8 * u;
        const float reachNear = through ? 5 * u : 8 * u;
        switch (direction) {
            case 0: out[count++] = {5 * u, 0.0f, 0.0f, 11 * u, height, reach}; break;
            case 1: out[count++] = {reachNear, 0.0f, 5 * u, 1.0f, height, 11 * u}; break;
            case 2: out[count++] = {5 * u, 0.0f, reachNear, 11 * u, height, 1.0f}; break;
            default: out[count++] = {0.0f, 0.0f, 5 * u, reach, height, 11 * u}; break;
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
            out[0] = half == ShapedTop ? BlockBox{0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f}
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
template <class Emit>
inline void emitShapedModel(Block block, Emit&& emit) {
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
                    p[axis] = Chunk::FaceCornerOffsets[face][corner][axis] > 0.5f
                        ? hi[axis] : lo[axis];
                }
                float tu = 0.0f;
                float tv = 0.0f;
                switch (face) {
                    case 0: tu = p[2];        tv = p[1];        break;
                    case 1: tu = 1.0f - p[2]; tv = p[1];        break;
                    case 2: tu = p[0];        tv = 1.0f - p[2]; break;
                    case 3: tu = p[0];        tv = p[2];        break;
                    case 4: tu = 1.0f - p[0]; tv = p[1];        break;
                    default: tu = p[0];       tv = p[1];        break;
                }
                emit(p[0] - 0.5f, p[1] - 0.5f, p[2] - 0.5f,
                     uv.u0 + (uv.u1 - uv.u0) * tu,
                     uv.vBottom + (uv.vTop - uv.vBottom) * tv, face);
            }
        }
    }
}
''',
}

# ---------------------------------------------------------------------------------------------
# new C++ pieces
# ---------------------------------------------------------------------------------------------

ADD_SHAPED_CPP = r'''// SHAPED_BLOCKS: a slab, a stairs or a wall. `code` is stairsShapeAt() / wallCodeAt();
// `hiddenFaces` has bit `face` set when the neighbour on that side is a whole block, so the
// faces of the shape that lie on the border of the cell are not drawn. Faces that are inside
// the shape (a step on top of the base of a stair) are left out as well.
void Chunk::addShaped(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                      int code, float skyLight, unsigned hiddenFaces) {
    constexpr float offsets[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float epsilon = 0.0001f;
    BlockBox boxes[MaxShapeBoxes];
    const int count = shapedBoxes(block, code, ShapedUse::Visual, boxes);
    for (int index = 0; index < count; ++index) {
        const float lo[3] = {boxes[index].minX, boxes[index].minY, boxes[index].minZ};
        const float hi[3] = {boxes[index].maxX, boxes[index].maxY, boxes[index].maxZ};
        for (int face = 0; face < 6; ++face) {
            const int axis = face < 2 ? 0 : face < 4 ? 1 : 2;
            const bool positive = face == 1 || face == 2 || face == 5;
            const float plane = positive ? hi[axis] : lo[axis];
            if ((positive ? plane > 1.0f - epsilon : plane < epsilon)
                && (hiddenFaces & (1u << face)) != 0) {
                continue;
            }
            bool covered = false;
            for (int other = 0; other < count && !covered; ++other) {
                if (other == index) continue;
                const float otherLo[3] = {boxes[other].minX, boxes[other].minY, boxes[other].minZ};
                const float otherHi[3] = {boxes[other].maxX, boxes[other].maxY, boxes[other].maxZ};
                const float otherPlane = positive ? otherLo[axis] : otherHi[axis];
                const float gap = otherPlane - plane;
                if (gap > epsilon || gap < -epsilon) continue;
                const int a = (axis + 1) % 3;
                const int b = (axis + 2) % 3;
                covered = lo[a] >= otherLo[a] - epsilon && hi[a] <= otherHi[a] + epsilon
                       && lo[b] >= otherLo[b] - epsilon && hi[b] <= otherHi[b] + epsilon;
            }
            if (covered) continue;
            const AtlasUvRect uv =
                TextureAtlasLayout::blockTileUv(static_cast<int>(cachedTexture(block, face)));
            const float light = blockFaceLight(static_cast<BlockFace>(face), skyLight);
            for (int corner : order) {
                float p[3];
                for (int k = 0; k < 3; ++k) {
                    p[k] = offsets[face][corner][k] > 0.5f ? hi[k] : lo[k];
                }
                float tu = 0.0f;
                float tv = 0.0f;
                switch (face) {
                    case 0: tu = p[2];        tv = p[1];        break;
                    case 1: tu = 1.0f - p[2]; tv = p[1];        break;
                    case 2: tu = p[0];        tv = 1.0f - p[2]; break;
                    case 3: tu = p[0];        tv = p[2];        break;
                    case 4: tu = 1.0f - p[0]; tv = p[1];        break;
                    default: tu = p[0];       tv = p[1];        break;
                }
                vertices.insert(vertices.end(), {
                    static_cast<float>(worldX) + p[0],
                    static_cast<float>(y) + p[1],
                    static_cast<float>(worldZ) + p[2],
                    uv.u0 + (uv.u1 - uv.u0) * tu,
                    uv.vBottom + (uv.vTop - uv.vBottom) * tv,
                    light,
                    WhiteTint[corner][0], WhiteTint[corner][1],
                    WhiteTint[corner][2], WhiteTint[corner][3]
                });
            }
        }
    }
}

'''

MESH_BRANCH = r'''                    if (isShapedPartial(block)) {   // SHAPED_BLOCKS
                        const auto shapedAt = [&](int dx, int dy, int dz) {
                            return blockAt(worldX + dx, y + dy, worldZ + dz);
                        };
                        const int shapedCode = isShapedStairs(block) ? stairsShapeAt(block, shapedAt)
                                             : isShapedWall(block) ? wallCodeAt(shapedAt) : 0;
                        unsigned shapedHidden = 0;
                        for (int shapedFace = 0; shapedFace < 6; ++shapedFace) {
                            const Block shapedNeighbour = blockAt(
                                worldX + directions[shapedFace][0], y + directions[shapedFace][1],
                                worldZ + directions[shapedFace][2]);
                            if (hidesFaces[static_cast<std::size_t>(
                                    static_cast<std::uint16_t>(shapedNeighbour))]) {
                                shapedHidden |= 1u << shapedFace;
                            }
                        }
                        addShaped(vertices, worldX, y, worldZ, block, shapedCode,
                                  columnSkyLight[static_cast<std::size_t>(y)], shapedHidden);
                        continue;
                    }
'''

STONECUTTER_WRAPPERS = r'''// SHAPED_BLOCKS: after the recipes above, every block that has a slab / stairs / wall can also be
// cut into them (see ShapedBlocks.hpp).
inline int stonecutterRecipeCount(Block input) {
    return stonecutterBaseRecipeCount(input) + shapedStonecutterCount(input);
}

inline Block stonecutterRecipeResult(Block input, int recipe) {
    const int baseCount = stonecutterBaseRecipeCount(input);
    return recipe < baseCount ? stonecutterBaseRecipeResult(input, recipe)
                              : shapedStonecutterResult(input, recipe - baseCount);
}

inline int stonecutterRecipeOutputCount(Block input, int recipe) {
    const int baseCount = stonecutterBaseRecipeCount(input);
    return recipe < baseCount ? stonecutterBaseRecipeOutputCount(input, recipe)
                              : shapedStonecutterOutputCount(input, recipe - baseCount);
}

'''

PLACE_SHAPED = r'''// SHAPED_BLOCKS: places the slab, stairs or wall in the selected slot, like Minecraft:
//  * slab: bottom half when the top face of a block is clicked, top half for the bottom face,
//    and for a side face the half that was clicked; a slab clicked on its free half becomes a
//    double slab;
//  * stairs: facing the way the player looks, upside down like the slab rule;
//  * wall: its arms come from the neighbours.
bool placeShapedBlock(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 origin,
                      Vec3 lookDirection,
                      const std::function<bool(int, int, int)>& blockedByPlayer) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack stack = inventory.slot(slot);
    if (stack.isCraftItem() || stack.isTool() || stack.isArmor() || stack.count <= 0
        || !isShapedItemBlock(stack.type)) {
        return false;
    }
    const int family = shapedFamilyIndex(stack.type);
    const ShapedKind kind = shapedKindOf(stack.type);

    // Height (0 .. 1) at which the ray touched the block it hit.
    const Vec3 direction = normalize(lookDirection);
    const float hitY = origin.y + direction.y * hit.distance - static_cast<float>(hit.block.y);
    const bool sideFace = hit.face != BlockFace::Top && hit.face != BlockFace::Bottom;

    if (kind == ShapedKind::Slab && isShapedSlab(hit.blockType)
        && !isShapedDoubleSlab(hit.blockType) && shapedFamilyIndex(hit.blockType) == family) {
        const int half = shapedSlabHalf(hit.blockType);
        const bool merges = half == ShapedBottom
            ? (hit.face == BlockFace::Top || (sideFace && hitY > 0.5f))
            : (hit.face == BlockFace::Bottom || (sideFace && hitY < 0.5f));
        if (merges) {
            if (blockedByPlayer && blockedByPlayer(hit.block.x, hit.block.y, hit.block.z)) {
                return false;
            }
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                       shapedSlabBlock(family, ShapedDouble))) {
                return false;
            }
            if (!inventory.remove(slot, 1)) {
                world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, hit.blockType);
                return false;
            }
            return true;
        }
    }

    // Plants and snow layers are built over: the block goes into their own cell.
    const bool replaceHit = (isPlantBlock(hit.blockType) && !isPointedDripstone(hit.blockType))
        || hit.blockType == Block::SnowLayer;
    const BlockPosition at = replaceHit ? hit.block : hit.placement;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination)
        || (destination != Block::Air && !isPlantBlock(destination)
            && destination != Block::SnowLayer && !isAnyWater(destination))
        || isPointedDripstone(destination)
        || (blockedByPlayer && blockedByPlayer(at.x, at.y, at.z))) {
        return false;
    }

    int half = ShapedBottom;
    if (!replaceHit) {
        half = hit.face == BlockFace::Top ? ShapedBottom
             : hit.face == BlockFace::Bottom ? ShapedTop
             : (hitY > 0.5f ? ShapedTop : ShapedBottom);
    }
    const int facing = std::abs(direction.x) > std::abs(direction.z)
        ? (direction.x > 0.0f ? 1 : 3) : (direction.z > 0.0f ? 2 : 0);
    const Block placed = kind == ShapedKind::Slab ? shapedSlabBlock(family, half)
        : kind == ShapedKind::Stairs ? shapedStairsBlock(family, facing, half)
        : shapedWallBlock(family);

    clearPlantCell(world, at.x, at.y, at.z);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, placed)) return false;
    if (!inventory.remove(slot, 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, destination);
        return false;
    }
    return true;
}

'''

BREAK_SHAPED = r'''    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)
        && isShapedFamilyBlock(actual)) {   // SHAPED_BLOCKS
        // Gives its item (a double slab gives two); stone-like materials need a pickaxe.
        const ItemStack& usedItem = inventory.slot(toolSlot);
        const Block material = shapedBaseBlock(actual);
        const bool gives = blockCategory(material) != BlockCategory::Stone
            || (usedItem.isTool() && toolCanHarvestBlock(usedItem.tool, material));
        const int drops = gives ? shapedDropCount(actual) : 0;
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.65f,
                            static_cast<float>(hit.block.z) + 0.5f};
        for (int index = 0; index < drops; ++index) {
            if (!droppedItems.spawn(shapedItemOf(actual), position)) {
                while (index-- > 0) droppedItems.removeLast();
                return false;
            }
        }
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            for (int index = 0; index < drops; ++index) droppedItems.removeLast();
            return false;
        }
        particles.spawnBurst(actual, {static_cast<float>(hit.block.x),
                                      static_cast<float>(hit.block.y),
                                      static_cast<float>(hit.block.z)});
        if (usedItem.isTool() && toolCanMine(usedItem.tool, material)
            && blockHardness(material) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
'''

STEP_UP = r'''        // SHAPED_BLOCKS: a step of up to 9/16 of a block (a slab, a stair) is walked up without
        // jumping, like Minecraft.
        if (axis != 1 && grounded && !flying) {
            bool steppedUp = false;
            for (int lift = 1; lift <= 9 && !steppedUp; ++lift) {
                Vec3 raised = candidate;
                raised.y += static_cast<float>(lift) * 0.0625f;
                if (!collidesAt(world, raised, true, withPointed)) {
                    feetPosition = raised;
                    steppedUp = true;
                }
            }
            if (steppedUp) continue;
        }
'''

ICON_HELPER = r'''// SHAPED_BLOCKS: a slab, a stair or a wall in the inventory: the boxes of the item shape drawn
// back to front in the same isometric view as a cube. The texture is mapped by position.
static void appendShapedIcon(std::vector<float>& out, const IsoGeometry& g, Block block,
                             float alpha) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = shapedItemBoxes(block, boxes);
    std::sort(boxes, boxes + count, [](const BlockBox& a, const BlockBox& b) {
        if (a.minY != b.minY) return a.minY < b.minY;
        return a.minX + a.minZ < b.minX + b.minZ;
    });
    const auto at = [&](float x, float y, float z) {
        return Pt{g.t.x + x * (g.r.x - g.t.x) + z * (g.l.x - g.t.x),
                  g.t.y + x * (g.r.y - g.t.y) + z * (g.l.y - g.t.y) + (1.0f - y) * g.h};
    };
    const auto tile = [&](int face) {
        return TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(block, face)));
    };
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        {   // top
            const AtlasUvRect r = tile(2);
            const float du = r.u1 - r.u0;
            const float dv = r.vBottom - r.vTop;
            const Pt p[4] = {at(b.minX, b.maxY, b.minZ), at(b.maxX, b.maxY, b.minZ),
                             at(b.maxX, b.maxY, b.maxZ), at(b.minX, b.maxY, b.maxZ)};
            const Uv uv{r.u0 + du * b.minX, r.vTop + dv * b.minZ,
                        r.u0 + du * b.maxX, r.vTop + dv * b.maxZ};
            appendPoly(out, p, uv, TopShade, TopShade, TopShade, alpha, true);
        }
        {   // front (+z), the left side of the icon
            const AtlasUvRect r = tile(5);
            const float du = r.u1 - r.u0;
            const float dv = r.vBottom - r.vTop;
            const Pt p[4] = {at(b.minX, b.maxY, b.maxZ), at(b.maxX, b.maxY, b.maxZ),
                             at(b.maxX, b.minY, b.maxZ), at(b.minX, b.minY, b.maxZ)};
            const Uv uv{r.u0 + du * b.minX, r.vTop + dv * (1.0f - b.maxY),
                        r.u0 + du * b.maxX, r.vTop + dv * (1.0f - b.minY)};
            appendPoly(out, p, uv, LeftShade, LeftShade, LeftShade, alpha, true);
        }
        {   // right (+x), the right side of the icon
            const AtlasUvRect r = tile(1);
            const float du = r.u1 - r.u0;
            const float dv = r.vBottom - r.vTop;
            const Pt p[4] = {at(b.maxX, b.maxY, b.maxZ), at(b.maxX, b.maxY, b.minZ),
                             at(b.maxX, b.minY, b.minZ), at(b.maxX, b.minY, b.maxZ)};
            const Uv uv{r.u0 + du * (1.0f - b.maxZ), r.vTop + dv * (1.0f - b.maxY),
                        r.u0 + du * (1.0f - b.minZ), r.vTop + dv * (1.0f - b.minY)};
            appendPoly(out, p, uv, RightShade, RightShade, RightShade, alpha, true);
        }
    }
}

'''

RECIPE_TABLE = r'''// SHAPED_BLOCKS: the crafting recipes of every slab, stairs and wall (ids after Count). They are
// built once from ShapedFamilies, so a new material needs no recipe of its own.
struct ShapedRecipeTable {
    std::vector<CraftRecipe> recipes;
    std::vector<CraftPattern> patterns;
    std::vector<std::string> names;
};

const ShapedRecipeTable& shapedRecipeTable() {
    static const ShapedRecipeTable table = [] {
        ShapedRecipeTable result;
        // Planks item of every wood type (the numbers of ShapedFamily::woodType).
        constexpr std::array<CraftItem, 13> planksOf{{
            CraftItem::WoodenPlanks, CraftItem::SprucePlanks, CraftItem::BirchPlanks,
            CraftItem::JunglePlanks, CraftItem::AcaciaPlanks, CraftItem::DarkOakPlanks,
            CraftItem::MangrovePlanks, CraftItem::CherryPlanks, CraftItem::PaleOakPlanks,
            CraftItem::BambooPlanks, CraftItem::CrimsonPlanks, CraftItem::WarpedPlanks,
            CraftItem::PoplarPlanks}};
        result.names.reserve(static_cast<std::size_t>(ShapedFamilyCount) * 3);
        const auto add = [&](const std::string& name, const RecipeIngredient& unit,
                             int quantity, int width, int height,
                             const std::array<int, 9>& cells, Block output, int outputQuantity) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            CraftRecipe recipe{static_cast<CraftRecipeId>(id), "", unit, {}, CraftItem::None,
                               ToolType::None, outputQuantity, ArmorType::None, {}, output};
            recipe.first.quantity = quantity;
            result.recipes.push_back(recipe);
            CraftPattern pattern;
            pattern.width = width;
            pattern.height = height;
            pattern.shapeless = false;
            pattern.mirrorable = true;
            for (std::size_t cell = 0; cell < 9; ++cell) {
                if (cells[cell] != 0) pattern.cells[cell] = unit;
            }
            result.patterns.push_back(pattern);
        };
        for (int family = 0; family < ShapedFamilyCount; ++family) {
            const ShapedFamily& entry = ShapedFamilies[family];
            RecipeIngredient unit{entry.source, CraftItem::None, 1};
            if (entry.woodType >= 0) {
                const std::size_t type = static_cast<std::size_t>(entry.woodType);
                unit = RecipeIngredient{Block::Air, planksOf[type], 1, type == 0};
            }
            const std::string name = entry.name;
            // slab: three in a row -> 6; stairs: a staircase of 6 -> 4; wall: 2 rows of 3 -> 6
            add(name + " Slab", unit, 3, 3, 1, {1, 1, 1, 0, 0, 0, 0, 0, 0},
                shapedSlabBlock(family, ShapedBottom), 6);
            add(name + " Stairs", unit, 6, 3, 3, {1, 0, 0, 1, 1, 0, 1, 1, 1},
                shapedStairsBlock(family, 0, ShapedBottom), 4);
            if (entry.wall) {
                add(name + " Wall", unit, 6, 3, 2, {1, 1, 1, 1, 1, 1, 0, 0, 0},
                    shapedWallBlock(family), 6);
            }
        }
        for (std::size_t index = 0; index < result.recipes.size(); ++index) {
            result.recipes[index].displayName = result.names[index].c_str();
        }
        return result;
    }();
    return table;
}

'''

# ---------------------------------------------------------------------------------------------
# the edits: file name -> list of (old, new[, count])
# ---------------------------------------------------------------------------------------------


BLOCKCOUNT_RE = re.compile(r"inline constexpr std::size_t BlockCount\s*=[^;]*;[^\n]*\n")

EDITS = {
    "Chunk.hpp": [
        (BLOCKCOUNT_RE,
         '#include "ShapedBlocks.hpp"   // SHAPED_BLOCKS: ids after the last block of the enum\n'
         "inline constexpr std::size_t BlockCount = ShapedBlockEnd;\n"),
        ("inline int stonecutterRecipeCount(Block input) {\n    if (input == Block::Tuff) return 4;",
         "inline int stonecutterBaseRecipeCount(Block input) {\n    if (input == Block::Tuff) return 4;"),
        ("inline Block stonecutterRecipeResult(Block input, int recipe) {\n    if (input == Block::Tuff) {",
         "inline Block stonecutterBaseRecipeResult(Block input, int recipe) {\n    if (input == Block::Tuff) {"),
        ("inline int stonecutterRecipeOutputCount(Block input, int recipe) {\n"
         "    if (stonecutterRecipeResult(input, recipe) == Block::Air) return 0;",
         "inline int stonecutterBaseRecipeOutputCount(Block input, int recipe) {\n"
         "    if (stonecutterBaseRecipeResult(input, recipe) == Block::Air) return 0;"),
        ("    return 4;\n}\n\n// WOOD_DOORS / METAL_DOORS: door \"types\" 0 Oak",
         "    return 4;\n}\n\n" + STONECUTTER_WRAPPERS + "// WOOD_DOORS / METAL_DOORS: door \"types\" 0 Oak"),
        ("inline float skyLightAfterBlock(Block block, float incomingLight) {",
         '#include "ShapedNeighbours.hpp"   // SHAPED_BLOCKS: wall arms\n\n'
         "inline float skyLightAfterBlock(Block block, float incomingLight) {"),
        ("                    || isBedBlock(other)\n"
         "                    || isFenceBlock(other) || isFenceGateBlock(other));   // WOOD_FENCES\n",
         "                    || isBedBlock(other)\n"
         "                    || isFenceBlock(other) || isFenceGateBlock(other)   // WOOD_FENCES\n"
         "                    || isShapedPartial(other));   // SHAPED_BLOCKS: they do not hide the faces next to them\n"),
        ("                    if (isFenceGateBlock(block)) {   // WOOD_FENCES\n"
         "                        addFenceGate(vertices, worldX, y, worldZ, cachedTexture(block, 0),\n"
         "                                     blockFaceLight(BlockFace::Top, columnSkyLight[y]),\n"
         "                                     fenceGateFacing(block), isFenceGateOpen(block));\n"
         "                        continue;\n"
         "                    }\n",
         "                    if (isFenceGateBlock(block)) {   // WOOD_FENCES\n"
         "                        addFenceGate(vertices, worldX, y, worldZ, cachedTexture(block, 0),\n"
         "                                     blockFaceLight(BlockFace::Top, columnSkyLight[y]),\n"
         "                                     fenceGateFacing(block), isFenceGateOpen(block));\n"
         "                        continue;\n"
         "                    }\n" + MESH_BRANCH),
        ("                                || isFenceBlock(other) || isFenceGateBlock(other);   // WOOD_FENCES\n"
         "                        };",
         "                                || isFenceBlock(other) || isFenceGateBlock(other)   // WOOD_FENCES\n"
         "                                || isShapedPartial(other);   // SHAPED_BLOCKS\n"
         "                        };"),
        ("                            || isFenceBlock(neighbor) || isFenceGateBlock(neighbor)   // WOOD_FENCES\n",
         "                            || isFenceBlock(neighbor) || isFenceGateBlock(neighbor)   // WOOD_FENCES\n"
         "                            || isShapedPartial(neighbor)   // SHAPED_BLOCKS\n"),
        ("    static void addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
         "                             TextureTile tile, float light, int facing, bool open);\n",
         "    static void addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
         "                             TextureTile tile, float light, int facing, bool open);\n"
         "    // SHAPED_BLOCKS: code = stairsShapeAt() / wallCodeAt(); hiddenFaces: bit per face.\n"
         "    static void addShaped(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
         "                          Block block, int code, float skyLight, unsigned hiddenFaces);\n"),
    ],
    "Chunk.cpp": [
        ('#include "FenceShape.hpp"   // WOOD_FENCES\n',
         '#include "FenceShape.hpp"   // WOOD_FENCES\n#include "ShapedShape.hpp"   // SHAPED_BLOCKS\n'),
        ("TextureTile Chunk::textureForBlock(Block block, int face) {\n",
         "TextureTile Chunk::textureForBlock(Block block, int face) {\n"
         "    if (isShapedFamilyBlock(block)) {   // SHAPED_BLOCKS: the texture of the material\n"
         "        const ShapedFamily& family = shapedFamilyOf(block);\n"
         "        return family.woodType >= 0 ? woodPlanksTile(family.woodType)\n"
         "                                    : textureForBlock(family.source, face);\n"
         "    }\n"),
        ("void Chunk::addFence(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
         "                     TextureTile tile, float light, int joins) {\n",
         ADD_SHAPED_CPP +
         "void Chunk::addFence(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
         "                     TextureTile tile, float light, int joins) {\n"),
    ],
    "BlockShapes.hpp": [
        ('#include "FenceShape.hpp"\n#include "World.hpp"\n',
         '#include "FenceShape.hpp"\n#include "ShapedShape.hpp"   // SHAPED_BLOCKS\n#include "World.hpp"\n'),
        ("        || block == Block::Stonecutter;\n}",
         "        || block == Block::Stonecutter\n        || isShapedPartial(block);   // SHAPED_BLOCKS\n}"),
        ("    if (block == Block::Stonecutter) {\n"
         "        out[0] = {0.0f, 0.0f, 0.0f, 1.0f, 0.65f, 1.0f};\n"
         "        return 1;\n"
         "    }\n"
         "    return 0;\n}",
         "    if (block == Block::Stonecutter) {\n"
         "        out[0] = {0.0f, 0.0f, 0.0f, 1.0f, 0.65f, 1.0f};\n"
         "        return 1;\n"
         "    }\n"
         "    if (isShapedPartial(block)) {   // SHAPED_BLOCKS: slabs, stairs, walls\n"
         "        const auto at = [&](int dx, int dy, int dz) {\n"
         "            Block other = Block::Air;\n"
         "            return world.tryGetBlockAtWorld(x + dx, y + dy, z + dz, other) ? other : Block::Air;\n"
         "        };\n"
         "        const int code = isShapedStairs(block) ? stairsShapeAt(block, at)\n"
         "                       : isShapedWall(block) ? wallCodeAt(at) : 0;\n"
         "        return shapedBoxes(block, code,\n"
         "                           use == ShapeUse::Select ? ShapedUse::Select : ShapedUse::Collide, out);\n"
         "    }\n"
         "    return 0;\n}"),
    ],
    "BlockInteraction.hpp": [
        ("bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
         "                    Vec3 lookDirection,\n"
         "                    const std::function<bool(int, int, int)>& blockedByPlayer);\n",
         "bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
         "                    Vec3 lookDirection,\n"
         "                    const std::function<bool(int, int, int)>& blockedByPlayer);\n"
         "// SHAPED_BLOCKS: places the slab / stairs / wall in the selected slot. `origin` and\n"
         "// `lookDirection` are the camera position and direction (they give the half that was\n"
         "// clicked and the way stairs face).\n"
         "bool placeShapedBlock(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
         "                      Vec3 origin, Vec3 lookDirection,\n"
         "                      const std::function<bool(int, int, int)>& blockedByPlayer);\n"),
    ],
    "BlockInteraction.cpp": [
        ("bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {\n",
         PLACE_SHAPED + "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {\n"),
        ("    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
         "        && isBedBlock(actual)) {\n",
         BREAK_SHAPED +
         "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
         "        && isBedBlock(actual)) {\n"),
    ],
    "main.cpp": [
        ("                    (isFenceBlock(target.blockType) || isFenceGateBlock(target.blockType))\n",
         "                    (isFenceBlock(target.blockType) || isFenceGateBlock(target.blockType)\n"
         "                     || isShapedPartial(target.blockType))   // SHAPED_BLOCKS\n"),
        ("                } else if (!inventory.selectedStack().isCraftItem()\n"
         "                           && isFenceGateItemBlock(inventory.selectedStack().type)) {   // WOOD_FENCES\n",
         "                } else if (!inventory.selectedStack().isCraftItem()\n"
         "                           && isShapedItemBlock(inventory.selectedStack().type)) {   // SHAPED_BLOCKS\n"
         "                    const Block shapedItem = inventory.selectedStack().type;\n"
         "                    if (placeShapedBlock(world, inventory, target, camera.position,\n"
         "                                         camera.forward(),\n"
         "                                         [&](int blockX, int blockY, int blockZ) {\n"
         "                                             return player.intersectsBlock(blockX, blockY, blockZ);\n"
         "                                         })) {\n"
         "                        soundManager.playPlace(shapedItem);\n"
         "                    }\n"
         "                } else if (!inventory.selectedStack().isCraftItem()\n"
         "                           && isFenceGateItemBlock(inventory.selectedStack().type)) {   // WOOD_FENCES\n"),
    ],
    "Inventory.cpp": [
        ("    if (type == Block::PointedDripstoneUpTip) return true;   // DRIPSTONE_ITEM\n",
         "    if (type == Block::PointedDripstoneUpTip) return true;   // DRIPSTONE_ITEM\n"
         "    if (isShapedItemBlock(type)) return true;   // SHAPED_BLOCKS\n"),
        ("    if (isFenceBlock(block)) return WoodFenceNames[fenceWoodType(block)];   // WOOD_FENCES\n",
         "    if (isShapedFamilyBlock(block)) return shapedDisplayName(block);   // SHAPED_BLOCKS\n"
         "    if (isFenceBlock(block)) return WoodFenceNames[fenceWoodType(block)];   // WOOD_FENCES\n"),
    ],
    "Tools.cpp": [
        ("BlockCategory blockCategory(Block block) {\n",
         "BlockCategory blockCategory(Block block) {\n    block = shapedBaseBlock(block);   // SHAPED_BLOCKS: a slab is as hard as its material\n"),
        ("float blockHardness(Block block) {\n",
         "float blockHardness(Block block) {\n    block = shapedBaseBlock(block);   // SHAPED_BLOCKS\n"),
        ("bool toolCanHarvestBlock(ToolType tool, Block block) {\n",
         "bool toolCanHarvestBlock(ToolType tool, Block block) {\n    block = shapedBaseBlock(block);   // SHAPED_BLOCKS\n"),
    ],
    "SoundManager.cpp": [
        ("bool soundCategoryForBlock(Block block, SoundCategory& category) {\n",
         "bool soundCategoryForBlock(Block block, SoundCategory& category) {\n    block = shapedBaseBlock(block);   // SHAPED_BLOCKS: sounds of the material\n"),
    ],
    "DroppedItems.cpp": [
        ('#include "Chunk.hpp"\n',
         '#include "Chunk.hpp"\n#include "ShapedShape.hpp"   // SHAPED_BLOCKS\n'),
        ("        for (int face = 0; face < (block == Block::IronChain ? 0 : 6); ++face) {\n",
         "        const bool shapedModel = isShapedFamilyBlock(block);   // SHAPED_BLOCKS\n"
         "        if (shapedModel) {\n"
         "            emitShapedModel(block, [&](float x, float y, float z, float u, float v, int) {\n"
         "                vertices.insert(vertices.end(), {x, y, z, u, v});\n"
         "            });\n"
         "        }\n"
         "        for (int face = 0; face < ((block == Block::IronChain || shapedModel) ? 0 : 6); ++face) {\n"),
    ],
    "HandRenderer.hpp": [
        ('#include "Chunk.hpp"\n',
         '#include "Chunk.hpp"\n#include "ShapedShape.hpp"   // SHAPED_BLOCKS\n'),
        ("        // DOOR_ITEMS: a held trapdoor is a thin slab (3/16 of a block), not a cube.\n"
         "        const bool slab = isOakTrapdoorBlock(block);\n",
         "        if (isShapedFamilyBlock(block)) {   // SHAPED_BLOCKS: slab, stairs, wall in the hand\n"
         "            const float plainTint[4] = {1.0f, 1.0f, 1.0f, 0.0f};\n"
         "            emitShapedModel(block, [&](float x, float y, float z, float u, float v, int face) {\n"
         "                const float position[3] = {x, y, z};\n"
         "                pushVertex(out, position, u, v, plainTint, faceShade[face]);\n"
         "            });\n"
         "            return;\n"
         "        }\n"
         "        // DOOR_ITEMS: a held trapdoor is a thin slab (3/16 of a block), not a cube.\n"
         "        const bool slab = isOakTrapdoorBlock(block);\n"),
    ],
    "InventoryUI.cpp": [
        ('#include "FenceIcons.hpp"   // WOOD_FENCE_ITEMS\n',
         '#include "FenceIcons.hpp"   // WOOD_FENCE_ITEMS\n#include "ShapedShape.hpp"   // SHAPED_BLOCKS\n'),
        ("void InventoryUI::addQuad(float x, float y, float width, float height,\n"
         "                          float red, float green, float blue, float alpha,\n"
         "                          bool textured, float u0, float v0, float u1, float v1) {\n",
         ICON_HELPER +
         "void InventoryUI::addQuad(float x, float y, float width, float height,\n"
         "                          float red, float green, float blue, float alpha,\n"
         "                          bool textured, float u0, float v0, float u1, float v1) {\n"),
        ("    if (!Inventory::isValidBlock(block)) return;\n"
         "    const IsoGeometry g = IsoGeometry::make(x, y, size);\n",
         "    if (!Inventory::isValidBlock(block)) return;\n"
         "    const IsoGeometry g = IsoGeometry::make(x, y, size);\n"
         "    if (isShapedFamilyBlock(block)) {   // SHAPED_BLOCKS\n"
         "        appendShapedIcon(blockVertices, g, block, iconAlpha);\n"
         "        return;\n"
         "    }\n"),
    ],
    "Player.cpp": [
        ("        const bool horizontalAxis = axis != 1;\n"
         "        if (!collidesAt(world, candidate, horizontalAxis, withPointed)) {\n"
         "            feetPosition = candidate;\n"
         "            continue;\n"
         "        }\n",
         "        const bool horizontalAxis = axis != 1;\n"
         "        if (!collidesAt(world, candidate, horizontalAxis, withPointed)) {\n"
         "            feetPosition = candidate;\n"
         "            continue;\n"
         "        }\n" + STEP_UP),
    ],
    "Crafting.cpp": [
        ("#include <array>\n#include <algorithm>\n",
         "#include <array>\n#include <algorithm>\n#include <string>\n#include <vector>\n"),
        ("} // namespace\n\nconst CraftRecipe& craftRecipeDefinition(CraftRecipeId id) {\n",
         RECIPE_TABLE + "} // namespace\n\nconst CraftRecipe& craftRecipeDefinition(CraftRecipeId id) {\n"),
        ("    return index < Recipes.size() ? Recipes[index] : InvalidRecipe;\n",
         "    if (index < Recipes.size()) return Recipes[index];\n"
         "    const ShapedRecipeTable& shaped = shapedRecipeTable();   // SHAPED_BLOCKS\n"
         "    const std::size_t extra = index - Recipes.size();\n"
         "    return extra < shaped.recipes.size() ? shaped.recipes[extra] : InvalidRecipe;\n"),
        ("    return index < Patterns.size() ? Patterns[index] : InvalidPattern;\n",
         "    if (index < Patterns.size()) return Patterns[index];\n"
         "    const ShapedRecipeTable& shaped = shapedRecipeTable();   // SHAPED_BLOCKS\n"
         "    const std::size_t extra = index - Patterns.size();\n"
         "    return extra < shaped.patterns.size() ? shaped.patterns[extra] : InvalidPattern;\n"),
        ("    if (static_cast<std::size_t>(id) >= Patterns.size()) return false;\n",
         "    if (static_cast<std::size_t>(id) >= craftRecipeCount()) return false;   // SHAPED_BLOCKS\n", 2),
        ("std::size_t craftRecipeCount() {\n    return Recipes.size();\n}",
         "std::size_t craftRecipeCount() {\n    return Recipes.size() + shapedRecipeTable().recipes.size();   // SHAPED_BLOCKS\n}"),
        ("    if (index >= Recipes.size()) return false;\n\n    const CraftRecipe& recipe = Recipes[index];\n",
         "    if (index >= craftRecipeCount()) return false;   // SHAPED_BLOCKS\n\n"
         "    const CraftRecipe& recipe = craftRecipeDefinition(id);\n", 2),
    ],
    "RecipeBook.cpp": [
        ("RecipeTab recipeTabOf(CraftRecipeId id) {\n",
         "RecipeTab recipeTabOf(CraftRecipeId id) {\n"
         "    if (id >= CraftRecipeId::Count) return RecipeTab::Building;   // SHAPED_BLOCKS\n"),
    ],
}


# ---------------------------------------------------------------------------------------------
# machinery
# ---------------------------------------------------------------------------------------------

def find_file(root, name):
    hits = []
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("build", "cmake-build-debug", "cmake-build-release", "worlds", "assets")]
        if name in files:
            hits.append(os.path.join(folder, name))
    if not hits:
        return None
    hits.sort(key=lambda p: (0 if os.sep + "src" + os.sep in p else 1, len(p)))
    return hits[0]


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    flags = [a for a in sys.argv[1:] if a.startswith("--")]
    root = args[0] if args else "."
    undo = "--undo" in flags
    dry = "--dry-run" in flags

    chunk_hpp = find_file(root, "Chunk.hpp")
    if chunk_hpp is None:
        sys.exit("Chunk.hpp not found under " + os.path.abspath(root))
    src_dir = os.path.dirname(chunk_hpp)

    if undo:
        restored = 0
        for name in EDITS:
            path = find_file(root, name)
            if path and os.path.exists(path + BACKUP):
                with open(path + BACKUP, "rb") as saved:
                    data = saved.read()
                with open(path, "wb") as target:
                    target.write(data)
                os.remove(path + BACKUP)
                restored += 1
                print("restored", path)
        for name in NEW_FILES:
            path = os.path.join(src_dir, name)
            if os.path.exists(path):
                os.remove(path)
                print("removed ", path)
        print("done: %d files restored" % restored)
        return

    with open(chunk_hpp, "r", encoding="utf-8", newline="") as source:
        chunk_text = source.read()
    count_match = BLOCKCOUNT_RE.search(chunk_text)
    last_block = None
    if count_match:
        names = re.findall(r"Block::(\w+)", count_match.group(0))
        last_block = names[0] if names else None
    if last_block is None and "SHAPED_BLOCKS" not in chunk_text:
        print("Could not read the BlockCount line of Chunk.hpp. Lines with BlockCount:")
        for number, line in enumerate(chunk_text.splitlines(), 1):
            if "BlockCount" in line and "=" in line:
                print("  %d: %s" % (number, line.strip()))
        sys.exit(1)
    if last_block:
        HEADERS["ShapedBlocks.hpp"] = HEADERS["ShapedBlocks.hpp"].replace(
            "static_cast<int>(Block::ChiseledTuffBricks) + 1;",
            "static_cast<int>(Block::%s) + 1;" % last_block)

    # 1. work out every new text in memory; nothing is written if one patch does not fit
    results = {}
    problems = []
    for name, edits in EDITS.items():
        path = find_file(root, name)
        if path is None:
            problems.append("%s: file not found" % name)
            continue
        with open(path, "r", encoding="utf-8", newline="") as source:
            text = source.read()
        crlf = "\r\n" in text
        if crlf:
            text = text.replace("\r\n", "\n")
        if "SHAPED_BLOCKS" in text:
            problems.append("%s: already patched (run --undo first)" % name)
            continue
        failed = False
        for index, edit in enumerate(edits):
            old, new = edit[0], edit[1]
            expected = edit[2] if len(edit) > 2 else 1
            if isinstance(old, re.Pattern):
                found = len(old.findall(text))
                if found == expected:
                    text = old.sub(new if callable(new) else (lambda m, n=new: n), text)
                    continue
                label = old.pattern[:70]
            else:
                found = text.count(old)
                if found == expected:
                    text = text.replace(old, new)
                    continue
                label = old[:70]
            problems.append("%s: patch %d matched %d times (expected %d): %r"
                            % (name, index + 1, found, expected, label))
            failed = True
        if not failed:
            results[path] = (text.replace("\n", "\r\n") if crlf else text)
    if problems:
        print("Nothing was changed. These patches do not fit your files:")
        for problem in problems:
            print("  -", problem)
        sys.exit(1)

    if dry:
        print("dry run: all %d files can be patched" % len(results))
        return

    # 2. backups, then writes
    for path, text in results.items():
        if not os.path.exists(path + BACKUP):
            with open(path, "rb") as source, open(path + BACKUP, "wb") as backup:
                backup.write(source.read())
        with open(path, "w", encoding="utf-8", newline="") as target:
            target.write(text)
        print("patched ", path)
    for name, content in HEADERS.items():
        path = os.path.join(src_dir, name)
        with open(path, "w", encoding="utf-8", newline="\n") as target:
            target.write(content)
        print("created ", path)
    print("\nDone. Rebuild (cmake --build). Undo with: python3 apply_shapes.py --undo")


if __name__ == "__main__":
    main()
