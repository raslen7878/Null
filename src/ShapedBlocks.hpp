#pragma once
// SHAPED_BLOCKS: slabs, stairs and walls for a whole list of materials.
//
// This file is included by Chunk.hpp right after `enum class Block`, so it can only use the
// Block enum (no textures, no World). The geometry (boxes) lives in ShapedShape.hpp.
//
// How it works
//   * Every material is one row of ShapedFamilies below. Adding a material = adding one row.
//   * The original 40 rows own stable IDs before colored terracotta. Later rows use appended IDs.
//   * Each row owns 12 consecutive block ids:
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
    const char* name;  // "Stone"  ->  "Stone Slab", "Stone Stairs", "Stone Wall"
    Block source;      // gives hardness, tool, sound and (when woodType < 0) the textures
    int woodType;      // >= 0: the planks texture of that wood (same numbers as the fences)
    bool wall;         // does this material have a wall?
    bool stairs{true}; // does it have stairs? (cut sandstone only has a slab, like Minecraft)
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
    {"Cut Sandstone", Block::CutSandstone, -1, false, false},
    {"Smooth Sandstone", Block::SmoothSandstone, -1, false},
    {"Red Sandstone", Block::RedSandstone, -1, true},
    {"Cut Red Sandstone", Block::CutRedSandstone, -1, false, false},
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
    // PRISMARINE_SHAPES: these rows use the appended shape-state range.
    {"Prismarine", Block::Prismarine, -1, true},
    {"Prismarine Brick", Block::PrismarineBricks, -1, true},
    {"Dark Prismarine", Block::DarkPrismarine, -1, true},
    {"Waxed Oxidized Cut Copper", Block::WaxedOxidizedCutCopper, -1, false, false},
    {"Waxed Cut Copper", Block::WaxedCutCopper, -1, false},
};

inline constexpr int ShapedFamilyCount =
    static_cast<int>(sizeof(ShapedFamilies) / sizeof(ShapedFamilies[0]));
inline constexpr int ShapedStatesPerFamily = 12;
inline constexpr int ShapedFirstBlock = static_cast<int>(Block::LapisBlock) + 1;
inline constexpr int ShapedOriginalFamilyCount = ShapedFamilyCountForBlockIds;
inline constexpr int ShapedPrismarineFamilyCount = ShapedAppendedFamilyCountForBlockIds;
inline constexpr int ShapedExtraFamilyFirst =
    ShapedOriginalFamilyCount + ShapedPrismarineFamilyCount;
inline constexpr int ShapedOriginalBlockEnd =
    ShapedFirstBlock + ShapedOriginalFamilyCount * ShapedStatesPerFamily;

enum class ShapedKind : int { None, Slab, Stairs, Wall };
// Slab halves.
inline constexpr int ShapedBottom = 0;
inline constexpr int ShapedTop = 1;
inline constexpr int ShapedDouble = 2;

// ---- decoding ------------------------------------------------------------------------------
inline bool isShapedFamilyBlock(Block block) {
    const int id = static_cast<int>(block);
    return (id >= ShapedFirstBlock && id < ShapedOriginalBlockEnd) ||
           (id >= static_cast<int>(Block::PrismarineShapeState0) &&
            id <= static_cast<int>(Block::PrismarineShapeStateLast)) ||
           (id >= static_cast<int>(Block::WaxedOxidizedCutCopperShapeState0) &&
            id <= static_cast<int>(Block::WaxedOxidizedCutCopperShapeStateLast)) ||
           (id >= static_cast<int>(Block::WaxedCutCopperShapeState0) &&
            id <= static_cast<int>(Block::WaxedCutCopperShapeStateLast));
}
inline int shapedFamilyIndex(Block block) {
    const int id = static_cast<int>(block);
    if (id >= static_cast<int>(Block::WaxedCutCopperShapeState0))
        return ShapedExtraFamilyFirst + 1;
    if (id >= static_cast<int>(Block::WaxedOxidizedCutCopperShapeState0))
        return ShapedExtraFamilyFirst;
    if (id >= static_cast<int>(Block::PrismarineShapeState0)) {
        return ShapedOriginalFamilyCount +
               (id - static_cast<int>(Block::PrismarineShapeState0)) / ShapedStatesPerFamily;
    }
    return (id - ShapedFirstBlock) / ShapedStatesPerFamily;
}
inline int shapedLocalState(Block block) {
    const int id = static_cast<int>(block);
    if (id >= static_cast<int>(Block::WaxedCutCopperShapeState0))
        return id - static_cast<int>(Block::WaxedCutCopperShapeState0);
    if (id >= static_cast<int>(Block::WaxedOxidizedCutCopperShapeState0))
        return id - static_cast<int>(Block::WaxedOxidizedCutCopperShapeState0);
    return id >= static_cast<int>(Block::PrismarineShapeState0)
               ? (id - static_cast<int>(Block::PrismarineShapeState0)) % ShapedStatesPerFamily
               : (id - ShapedFirstBlock) % ShapedStatesPerFamily;
}
inline const ShapedFamily& shapedFamilyAt(int family) {
    return ShapedFamilies[family];
}
inline const ShapedFamily& shapedFamilyOf(Block block) {
    return ShapedFamilies[shapedFamilyIndex(block)];
}
inline ShapedKind shapedKindOf(Block block) {
    if (!isShapedFamilyBlock(block))
        return ShapedKind::None;
    const int local = shapedLocalState(block);
    return local < 3 ? ShapedKind::Slab : local < 11 ? ShapedKind::Stairs : ShapedKind::Wall;
}
inline bool isShapedSlab(Block block) {
    return shapedKindOf(block) == ShapedKind::Slab;
}
inline bool isShapedStairs(Block block) {
    return shapedKindOf(block) == ShapedKind::Stairs;
}
inline bool isShapedWall(Block block) {
    return shapedKindOf(block) == ShapedKind::Wall;
}
inline bool isShapedDoubleSlab(Block block) {
    return isShapedFamilyBlock(block) && shapedLocalState(block) == 2;
}
// A block that does not fill its cell: everything of the family except the double slab (that one
// is an ordinary full cube).
inline bool isShapedPartial(Block block) {
    return isShapedFamilyBlock(block) && shapedLocalState(block) != 2;
}
inline int shapedSlabHalf(Block block) {
    return shapedLocalState(block);
} // 0 / 1 / 2
inline int shapedStairsFacing(Block block) {
    return (shapedLocalState(block) - 3) % 4;
}
inline int shapedStairsHalf(Block block) {
    return (shapedLocalState(block) - 3) / 4;
} // 0 bottom

inline Block shapedBlockId(int family, int local) {
    if (family < ShapedOriginalFamilyCount)
        return static_cast<Block>(ShapedFirstBlock + family * ShapedStatesPerFamily + local);
    if (family < ShapedExtraFamilyFirst)
        return static_cast<Block>(static_cast<int>(Block::PrismarineShapeState0) +
                                  (family - ShapedOriginalFamilyCount) * ShapedStatesPerFamily +
                                  local);
    if (family == ShapedExtraFamilyFirst)
        return static_cast<Block>(static_cast<int>(Block::WaxedOxidizedCutCopperShapeState0) +
                                  local);
    return static_cast<Block>(static_cast<int>(Block::WaxedCutCopperShapeState0) + local);
}
inline Block shapedSlabBlock(int family, int half) {
    return shapedBlockId(family, half);
}
inline Block shapedStairsBlock(int family, int facing, int half) {
    return shapedBlockId(family, 3 + half * 4 + (facing & 3));
}
inline Block shapedWallBlock(int family) {
    return shapedBlockId(family, 11);
}

// What hardness, tool, sound and particles should look at.
inline Block shapedBaseBlock(Block block) {
    return isShapedFamilyBlock(block) ? shapedFamilyOf(block).source : block;
}

// ---- items ---------------------------------------------------------------------------------
// The item in the inventory is always the same state: bottom slab, stairs facing north (bottom
// half), wall. Placing it picks the real state.
inline bool isShapedItemBlock(Block block) {
    if (!isShapedFamilyBlock(block))
        return false;
    const int local = shapedLocalState(block);
    if (local == 0 || local == 3)
        return true;
    return local == 11 && shapedFamilyOf(block).wall;
}
// The item a broken block gives (a double slab gives two, see shapedDropCount).
inline Block shapedItemOf(Block block) {
    if (!isShapedFamilyBlock(block))
        return block;
    const int family = shapedFamilyIndex(block);
    switch (shapedKindOf(block)) {
    case ShapedKind::Slab:
        return shapedSlabBlock(family, ShapedBottom);
    case ShapedKind::Stairs:
        return shapedStairsBlock(family, 0, ShapedBottom);
    default:
        return shapedWallBlock(family);
    }
}
inline int shapedDropCount(Block block) {
    return isShapedDoubleSlab(block) ? 2 : 1;
}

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
    if (!isShapedFamilyBlock(block))
        return "";
    return names[static_cast<std::size_t>(shapedFamilyIndex(block)) * ShapedStatesPerFamily +
                 static_cast<std::size_t>(shapedLocalState(block))]
        .c_str();
}

// ---- stonecutter -----------------------------------------------------------------------------
// Like Minecraft. For the block in the stonecutter:
//  1. whole blocks of ShapedBlockCuttings (polished deepslate -> bricks, tiles ...),
//  2. the slab (x2), stairs (x1) and wall (x1) of its own family AND of the families made from it
//     (stone -> stone brick, granite -> polished granite, cobbled deepslate -> polished / bricks /
//     tiles, tuff -> polished / bricks ...). From a copper block the cut copper pieces come
//     x4 (slab x8, stairs x4).
// These recipes come after the ones the stonecutter already had for that block.
struct ShapedBlockCutting {
    Block input;
    Block result; // a whole block, x1
};
inline constexpr ShapedBlockCutting ShapedBlockCuttings[] = {
    {Block::StoneBricks, Block::ChiseledStoneBricks},
    {Block::PolishedDeepslate, Block::DeepslateBricks},
    {Block::PolishedDeepslate, Block::DeepslateTiles},
    {Block::DeepslateBricks, Block::DeepslateTiles},
    {Block::PolishedTuff, Block::TuffBricks},
    {Block::PolishedTuff, Block::ChiseledTuffBricks},
    {Block::TuffBricks, Block::ChiseledTuffBricks},
};

struct ShapedCutting {
    Block input;  // the block in the stonecutter ...
    Block family; // ... can also be cut into the pieces of the family with this source
    int multiplier{1};
};
inline constexpr ShapedCutting ShapedCuttings[] = {
    {Block::Stone, Block::StoneBricks},
    {Block::Sandstone, Block::CutSandstone},
    {Block::RedSandstone, Block::CutRedSandstone},
    {Block::Granite, Block::PolishedGranite},
    {Block::Diorite, Block::PolishedDiorite},
    {Block::Andesite, Block::PolishedAndesite},
    {Block::CobbledDeepslate, Block::PolishedDeepslate},
    {Block::CobbledDeepslate, Block::DeepslateBricks},
    {Block::CobbledDeepslate, Block::DeepslateTiles},
    {Block::PolishedDeepslate, Block::DeepslateBricks},
    {Block::PolishedDeepslate, Block::DeepslateTiles},
    {Block::DeepslateBricks, Block::DeepslateTiles},
    {Block::Tuff, Block::PolishedTuff},
    {Block::Tuff, Block::TuffBricks},
    {Block::PolishedTuff, Block::TuffBricks},
    {Block::CopperBlock, Block::CutCopperBlock, 4},
    {Block::ExposedCopperBlock, Block::ExposedCutCopperBlock, 4},
    {Block::WeatheredCopperBlock, Block::WeatheredCutCopperBlock, 4},
    {Block::OxidizedCopperBlock, Block::OxidizedCutCopperBlock, 4},
};

// 0 when `input` cannot be cut into the pieces of this family, else how many times the usual
// count (1, or 4 from a copper block).
inline int shapedCutMultiplier(int family, Block input) {
    const ShapedFamily& entry = ShapedFamilies[family];
    if (entry.woodType >= 0)
        return 0; // wood is not cut in a stonecutter
    if (entry.source == input)
        return 1;
    for (const ShapedCutting& cutting : ShapedCuttings) {
        if (cutting.input == input && cutting.family == entry.source)
            return cutting.multiplier;
    }
    return 0;
}
inline bool shapedCutsFrom(int family, Block input) {
    return shapedCutMultiplier(family, input) > 0;
}

inline int shapedBlockCutCount(Block input) {
    int count = 0;
    for (const ShapedBlockCutting& cutting : ShapedBlockCuttings) {
        if (cutting.input == input)
            ++count;
    }
    return count;
}

// The recipe-th piece recipe of `input` (after the whole-block ones): its family and kind
// (0 slab, 1 stairs, 2 wall).
inline bool shapedStonecutterPiece(Block input, int piece, int& familyOut, int& kindOut) {
    if (piece < 0)
        return false;
    int index = 0;
    for (int family = 0; family < ShapedFamilyCount; ++family) {
        if (!shapedCutsFrom(family, input))
            continue;
        for (int kind = 0; kind < 3; ++kind) {
            if ((kind == 1 && !ShapedFamilies[family].stairs) ||
                (kind == 2 && !ShapedFamilies[family].wall)) {
                continue;
            }
            if (index++ == piece) {
                familyOut = family;
                kindOut = kind;
                return true;
            }
        }
    }
    return false;
}
inline int shapedStonecutterCount(Block input) {
    int count = shapedBlockCutCount(input);
    for (int family = 0; family < ShapedFamilyCount; ++family) {
        if (!shapedCutsFrom(family, input))
            continue;
        count +=
            1 + (ShapedFamilies[family].stairs ? 1 : 0) + (ShapedFamilies[family].wall ? 1 : 0);
    }
    return count;
}
inline Block shapedStonecutterResult(Block input, int recipe) {
    if (recipe < 0)
        return Block::Air;
    const int blocks = shapedBlockCutCount(input);
    if (recipe < blocks) {
        int index = 0;
        for (const ShapedBlockCutting& cutting : ShapedBlockCuttings) {
            if (cutting.input == input && index++ == recipe)
                return cutting.result;
        }
        return Block::Air;
    }
    int family = 0;
    int kind = 0;
    if (!shapedStonecutterPiece(input, recipe - blocks, family, kind))
        return Block::Air;
    return kind == 0   ? shapedSlabBlock(family, ShapedBottom)
           : kind == 1 ? shapedStairsBlock(family, 0, ShapedBottom)
                       : shapedWallBlock(family);
}
inline int shapedStonecutterOutputCount(Block input, int recipe) {
    if (recipe < 0)
        return 0;
    const int blocks = shapedBlockCutCount(input);
    if (recipe < blocks)
        return 1;
    int family = 0;
    int kind = 0;
    if (!shapedStonecutterPiece(input, recipe - blocks, family, kind))
        return 0;
    return (kind == 0 ? 2 : 1) * shapedCutMultiplier(family, input);
}

// ---- neighbours -> shape code ----------------------------------------------------------------
// `at(dx, dy, dz)` returns the block next to the one being looked at (the mesh and the world
// give different lookups, so this is a template).
// facing: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x). "Left" is (facing + 3) % 4.
inline int shapedStepX(int facing) {
    return (facing & 3) == 1 ? 1 : (facing & 3) == 3 ? -1 : 0;
}
inline int shapedStepZ(int facing) {
    return (facing & 3) == 0 ? -1 : (facing & 3) == 2 ? 1 : 0;
}

enum StairsShape : int {
    StairsStraight = 0,
    StairsInnerLeft,
    StairsInnerRight,
    StairsOuterLeft,
    StairsOuterRight
};

// Same rules as Minecraft (StairBlock.getStairsShape).
template <class At> inline int stairsShapeAt(Block self, const At& at) {
    const int facing = shapedStairsFacing(self);
    const int half = shapedStairsHalf(self);
    const int left = (facing + 3) & 3;
    const auto sameHalfStairs = [&](Block other) {
        return isShapedStairs(other) && shapedStairsHalf(other) == half;
    };
    const auto canTakeShape = [&](int direction) {
        const Block other = at(shapedStepX(direction), 0, shapedStepZ(direction));
        return !(isShapedStairs(other) && shapedStairsFacing(other) == facing &&
                 shapedStairsHalf(other) == half);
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
inline int wallArm(int code, int direction) {
    return (code >> (2 * (direction & 3))) & 3;
}
