#pragma once
// DOOR_OUTLINE: where the board of an oak door / trapdoor sits inside its block (0..1 on each
// axis). The numbers are the same as in Chunk::addOakDoor / Chunk::addOakTrapdoor (Chunk.cpp).
#include "Chunk.hpp"

struct BlockBox {
    float minX, minY, minZ;
    float maxX, maxY, maxZ;
};

constexpr float DoorBoardThickness = 3.0f / 16.0f;

// facing: 0 = placed looking north (-z), 1 = east (+x), 2 = south (+z), 3 = west (-x).
// Closed: on the near edge. Open: swung 90 degrees round the left hinge.
inline BlockBox oakDoorBox(int facing, bool open) {
    const float T = DoorBoardThickness;
    BlockBox box{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
    if (!open) {
        switch (facing & 3) {
        case 0:
            box.minZ = 1.0f - T;
            break;
        case 1:
            box.maxX = T;
            break;
        case 2:
            box.maxZ = T;
            break;
        default:
            box.minX = 1.0f - T;
            break;
        }
    } else {
        switch (facing & 3) {
        case 0:
            box.maxX = T;
            break;
        case 1:
            box.maxZ = T;
            break;
        case 2:
            box.minX = 1.0f - T;
            break;
        default:
            box.minZ = 1.0f - T;
            break;
        }
    }
    return box;
}

// Closed: a flat board on the bottom of the block. Open: stands on the far edge.
inline BlockBox oakTrapdoorBox(int facing, bool open) {
    const float T = DoorBoardThickness;
    BlockBox box{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
    if (!open) {
        box.maxY = T;
        return box;
    }
    switch (facing & 3) {
    case 0:
        box.maxZ = T;
        break;
    case 1:
        box.minX = 1.0f - T;
        break;
    case 2:
        box.minZ = 1.0f - T;
        break;
    default:
        box.maxX = T;
        break;
    }
    return box;
}

// BARS_CHAIN_HITBOX: iron chain and iron bars are thin too.
// The chain is a 3/16 wide column in the middle of its cell.
constexpr float ChainHalfWidth = 1.5f / 16.0f;

inline BlockBox ironChainBox() {
    return {0.5f - ChainHalfWidth, 0.0f, 0.5f - ChainHalfWidth,
            0.5f + ChainHalfWidth, 1.0f, 0.5f + ChainHalfWidth};
}

// Does a bars block join this neighbour? Keep in sync with the barsJoin lambda in
// Chunk::buildMesh (Chunk.hpp): other bars, glass, or a solid block.
inline bool ironBarsJoin(Block other) {
    if (other == Block::IronBars || isGlassPaneBlock(other) || other == Block::Glass)
        return true;
    return Chunk::occludesAmbientLight(other) && !isThinGroundCover(other) &&
           other != Block::FlowerPot && !isOakDoorBlock(other) && !isOakTrapdoorBlock(other);
}

// blockAt(dx, dz) returns the block next to the bars: (0,-1) north, (1,0) east, (0,1) south,
// (-1,0) west. Result is a bit mask: 1 north, 2 east, 4 south, 8 west.
template <class BlockAt> inline int ironBarsConnections(BlockAt blockAt) {
    return (ironBarsJoin(blockAt(0, -1)) ? 1 : 0) | (ironBarsJoin(blockAt(1, 0)) ? 2 : 0) |
           (ironBarsJoin(blockAt(0, 1)) ? 4 : 0) | (ironBarsJoin(blockAt(-1, 0)) ? 8 : 0);
}

// The post (2/16 wide) plus one arm per connection. Returns how many boxes were written.
inline int ironBarsBoxes(int connections, BlockBox out[5]) {
    constexpr float lo = 7.0f / 16.0f;
    constexpr float hi = 9.0f / 16.0f;
    int count = 0;
    out[count++] = {lo, 0.0f, lo, hi, 1.0f, hi};
    if (connections & 1)
        out[count++] = {lo, 0.0f, 0.0f, hi, 1.0f, lo};
    if (connections & 2)
        out[count++] = {hi, 0.0f, lo, 1.0f, 1.0f, hi};
    if (connections & 4)
        out[count++] = {lo, 0.0f, hi, hi, 1.0f, 1.0f};
    if (connections & 8)
        out[count++] = {0.0f, 0.0f, lo, lo, 1.0f, hi};
    return count;
}

// True (and `box` filled in) for blocks that do not fill their whole cell.
// (Iron bars are not here: their shape depends on the neighbours, see ironBarsBoxes.)
inline bool partialBlockBox(Block block, BlockBox& box) {
    if (block == Block::IronChain) { // BARS_CHAIN_HITBOX
        box = ironChainBox();
        return true;
    }
    if (isOakDoorBlock(block)) {
        box = oakDoorBox(oakDoorFacing(block), isOakDoorOpen(block));
        return true;
    }
    if (isOakTrapdoorBlock(block)) {
        box = oakTrapdoorBox(oakTrapdoorFacing(block), isOakTrapdoorOpen(block));
        return true;
    }
    return false;
}
