#pragma once

#include <cstddef>
#include <vector>

namespace end_dim {

enum class Block : unsigned char {
    Air = 0,
    EndStone,
    Obsidian,
    Bedrock,
    EndGateway,    // the portal block of a gateway: you walk into it
    ChorusPlant,   // a stem of a chorus plant (a thin core with arms to its neighbours)
    ChorusFlower,  // a living flower (not generated yet; kept for growth later)
    ChorusFlowerDead,  // the grown flower at the tip of a stem
    PurpurBlock,       // End City walls
    PurpurPillar,      // End City corner pillars (own top texture)
    EndStoneBricks,    // End City floors, foundations and bridges
    MagentaGlass,      // End City windows (translucent)
    EndRod,            // End City lamps (a thin stick)
    PurpurSlab,        // half blocks (the lower half of the cell)
    EndStoneBrickSlab,
    PurpurSlabTop,     // the upper half
    PurpurPillarX,     // purpur pillars lying along x and along z (PurpurPillar stands up)
    PurpurPillarZ,
    EndRodDown,        // end rods pointing down, north (-z), south (+z), east (+x), west (-x); EndRod points up
    EndRodNorth,
    EndRodSouth,
    EndRodEast,
    EndRodWest,
    PurpurStairsFirst, // the first of 80 consecutive stairs blocks: see stairsOf()
    Chest = 103,       // rendered as a simple model; chest texture is not bundled yet
    LadderFirst = 104  // four consecutive ladders: see ladderOf()
};

inline bool isChorus(Block block) {
    return block == Block::ChorusPlant || block == Block::ChorusFlower
        || block == Block::ChorusFlowerDead;
}

// ---- ladders ----------------------------------------------------------------------------------
// Four consecutive blocks starting at LadderFirst, one for every facing: the side the ladder
// looks to (0 +x, 1 -x, 2 +z, 3 -z); it hangs on the wall on the opposite side.
inline Block ladderOf(int facing) {
    return static_cast<Block>(static_cast<int>(Block::LadderFirst) + (facing & 3));
}
inline bool isLadder(Block block) {
    return static_cast<int>(block) >= static_cast<int>(Block::LadderFirst)
        && static_cast<int>(block) < static_cast<int>(Block::LadderFirst) + 4;
}
inline int ladderFacing(Block block) { return static_cast<int>(block) - static_cast<int>(Block::LadderFirst); }

// ---- partial blocks: slabs, stairs and end rods ------------------------------------------
// Slabs: the lower or the upper half of a cell.
inline bool isSlab(Block block) {
    return block == Block::PurpurSlab || block == Block::EndStoneBrickSlab || block == Block::PurpurSlabTop;
}
inline bool isTopSlab(Block block) { return block == Block::PurpurSlabTop; }

// Stairs: 80 consecutive blocks starting at PurpurStairsFirst, one for every combination of
// material (purpur / end stone bricks), shape, half and facing.
// facing: 0 = rises towards +x, 1 = -x, 2 = +z, 3 = -z.
// shape: 0 straight, 1 inner_left, 2 inner_right, 3 outer_left, 4 outer_right (seen facing the way they rise).
constexpr int StairsVariants = 80;
constexpr Block stairsOf(bool brick, int facing, bool top = false, int shape = 0) {
    return static_cast<Block>(static_cast<int>(Block::PurpurStairsFirst)
        + (((brick ? 1 : 0) * 5 + shape) * 2 + (top ? 1 : 0)) * 4 + (facing & 3));
}
inline int stairsIndex(Block block) { return static_cast<int>(block) - static_cast<int>(Block::PurpurStairsFirst); }
inline bool isStairs(Block block) { return stairsIndex(block) >= 0 && stairsIndex(block) < StairsVariants; }
inline int stairsFacing(Block block) { return stairsIndex(block) % 4; }
inline bool stairsTop(Block block) { return (stairsIndex(block) / 4) % 2 == 1; }
inline int stairsShape(Block block) { return (stairsIndex(block) / 8) % 5; }
inline bool isBrickStairs(Block block) { return isStairs(block) && stairsIndex(block) >= 40; }
// The facing of stairs that rise towards the direction (dx, dz).
inline int stairFacingOf(int dx, int dz) {
    if (dx > 0) return 0;
    if (dx < 0) return 1;
    return dz > 0 ? 2 : 3;
}

// End rods: EndRod points up, the others down / north (-z) / south (+z) / east (+x) / west (-x).
inline bool isRod(Block block) {
    return block == Block::EndRod || (block >= Block::EndRodDown && block <= Block::EndRodWest);
}
// 0 up, 1 down, 2 north, 3 south, 4 east, 5 west.
inline int rodFacing(Block block) {
    return block == Block::EndRod ? 0 : static_cast<int>(block) - static_cast<int>(Block::EndRodDown) + 1;
}
inline Block rodOf(int facing) {
    return facing <= 0 ? Block::EndRod : static_cast<Block>(static_cast<int>(Block::EndRodDown) + facing - 1);
}

// Blocks that fill only part of their cell.
inline bool isPartialBlock(Block block) { return isSlab(block) || isStairs(block) || isRod(block); }

// A box inside a cell, in cell units (0..1).
struct CellBox {
    float x0;
    float y0;
    float z0;
    float x1;
    float y1;
    float z1;
};

// Stairs: the slab, then the step (a half), and for an inner corner a quarter more.
inline int stairBoxes(Block block, CellBox* out) {
    const int facing = stairsFacing(block);
    const bool top = stairsTop(block);
    const int shape = stairsShape(block);
    out[0] = top ? CellBox{0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f} : CellBox{0.0f, 0.0f, 0.0f, 1.0f, 0.5f, 1.0f};
    const float y0 = top ? 0.0f : 0.5f;
    const float y1 = y0 + 0.5f;
    const int fx = facing == 0 ? 1 : (facing == 1 ? -1 : 0);   // the way they rise
    const int fz = facing == 2 ? 1 : (facing == 3 ? -1 : 0);
    const int rx = -fz;                                         // right: clockwise seen from above
    const int rz = fx;
    out[1] = CellBox{fx > 0 ? 0.5f : 0.0f, y0, fz > 0 ? 0.5f : 0.0f,
                     fx < 0 ? 0.5f : 1.0f, y1, fz < 0 ? 0.5f : 1.0f};
    if (shape == 0) return 2;
    // A quarter of the cell: fSign +1 in front / -1 behind, rSign +1 on the right / -1 on the left.
    const auto quarter = [&](int fSign, int rSign) {
        const int sx = fx != 0 ? fSign * fx : rSign * rx;
        const int sz = fz != 0 ? fSign * fz : rSign * rz;
        return CellBox{sx > 0 ? 0.5f : 0.0f, y0, sz > 0 ? 0.5f : 0.0f,
                       sx > 0 ? 1.0f : 0.5f, y1, sz > 0 ? 1.0f : 0.5f};
    };
    if (shape >= 3) {   // outer corner: just the quarter in front, on the right or on the left
        out[1] = quarter(1, shape == 4 ? 1 : -1);
        return 2;
    }
    out[2] = quarter(-1, shape == 2 ? 1 : -1);   // inner corner: the half in front and a quarter behind
    return 3;
}

// An end rod: the stick (first) and its base plate on the side away from where it points.
inline int rodBoxes(Block block, CellBox* out) {
    switch (rodFacing(block)) {
    case 0:
        out[0] = CellBox{0.375f, 0.0625f, 0.375f, 0.625f, 1.0f, 0.625f};
        out[1] = CellBox{0.3125f, 0.0f, 0.3125f, 0.6875f, 0.0625f, 0.6875f};
        break;
    case 1:
        out[0] = CellBox{0.375f, 0.0f, 0.375f, 0.625f, 0.9375f, 0.625f};
        out[1] = CellBox{0.3125f, 0.9375f, 0.3125f, 0.6875f, 1.0f, 0.6875f};
        break;
    case 2:
        out[0] = CellBox{0.375f, 0.375f, 0.0f, 0.625f, 0.625f, 0.9375f};
        out[1] = CellBox{0.3125f, 0.3125f, 0.9375f, 0.6875f, 0.6875f, 1.0f};
        break;
    case 3:
        out[0] = CellBox{0.375f, 0.375f, 0.0625f, 0.625f, 0.625f, 1.0f};
        out[1] = CellBox{0.3125f, 0.3125f, 0.0f, 0.6875f, 0.6875f, 0.0625f};
        break;
    case 4:
        out[0] = CellBox{0.0625f, 0.375f, 0.375f, 1.0f, 0.625f, 0.625f};
        out[1] = CellBox{0.0f, 0.3125f, 0.3125f, 0.0625f, 0.6875f, 0.6875f};
        break;
    default:
        out[0] = CellBox{0.0f, 0.375f, 0.375f, 0.9375f, 0.625f, 0.625f};
        out[1] = CellBox{0.9375f, 0.3125f, 0.3125f, 1.0f, 0.6875f, 0.6875f};
        break;
    }
    return 2;
}

// The collision boxes of a slab, of stairs (up to 3) or of an end rod (2). `out` has room for 4.
// Returns how many were written (0 for any other block).
inline int partialBoxes(Block block, CellBox* out) {
    if (isSlab(block)) {
        out[0] = isTopSlab(block) ? CellBox{0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f}
                                  : CellBox{0.0f, 0.0f, 0.0f, 1.0f, 0.5f, 1.0f};
        return 1;
    }
    if (isStairs(block)) return stairBoxes(block, out);
    if (isRod(block)) return rodBoxes(block, out);
    return 0;
}

// The flat box of a ladder (to aim at it): 3/16 deep against its wall.
inline CellBox ladderBox(Block block) {
    constexpr float depth = 0.1875f;
    switch (ladderFacing(block)) {
    case 0: return CellBox{0.0f, 0.0f, 0.0f, depth, 1.0f, 1.0f};
    case 1: return CellBox{1.0f - depth, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
    case 2: return CellBox{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, depth};
    default: return CellBox{0.0f, 0.0f, 1.0f - depth, 1.0f, 1.0f, 1.0f};
    }
}

inline bool isLiquid(Block) { return false; }
inline bool isPlant(Block) { return false; }
// Full blocks that collide with the player and hide the faces next to them.
inline bool isSolidBlock(Block block) {
    return block != Block::Air && block != Block::EndGateway && !isLadder(block);
}
// Anything the player can aim at and mine.
inline bool isTargetable(Block block) { return block != Block::Air && block != Block::EndGateway; }
inline bool emitsLight(Block) { return false; }
// Blocks that fill their whole cell, so the faces touching them cannot be seen.
// (Chorus blocks are thinner than a cell: the ground next to them stays visible.)
inline bool hidesFaces(Block block) {
    return isSolidBlock(block) && !isChorus(block)
        && block != Block::MagentaGlass && block != Block::EndRod && !isPartialBlock(block);
}

class Chunk {
public:
    static constexpr int Size = 16;
    static constexpr int Height = 128;

    Chunk(int chunkX, int chunkZ);

    int chunkX() const { return x; }
    int chunkZ() const { return z; }

    Block get(int localX, int y, int localZ) const;
    bool set(int localX, int y, int localZ, Block block);

private:
    int x;
    int z;
    std::vector<Block> blocks;

    static bool inBounds(int localX, int y, int localZ);
    static std::size_t index(int localX, int y, int localZ);
};

}
