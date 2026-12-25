#pragma once
// BELL: one description of the bell's boxes, used by the mesh, the collision and the item.
#include "Chunk.hpp"
#include <array>
#include <vector>

enum class BellPart { Body, Post, Bar };
struct BellBox {
    float x0, y0, z0, x1, y1, z1; // pixels (0..16)
    BellPart part;
};

// facing 0..3 = north (-z), east, south, west. A wall bell looks away from its wall.
inline int bellBoxes(Block block, BellBox (&out)[5]) {
    int count = 0;
    const int attach = bellAttach(block);
    if (!isBellRinging(block)) { // while it rings, BellAnimation draws the body
        out[count++] = {5, 6, 5, 11, 13, 11, BellPart::Body};
        out[count++] = {4, 4, 4, 12, 6, 12, BellPart::Body};
    }
    if (attach == BellFloor) {
        out[count++] = {0, 0, 6, 2, 16, 10, BellPart::Post};
        out[count++] = {14, 0, 6, 16, 16, 10, BellPart::Post};
        out[count++] = {2, 13, 7, 14, 15, 9, BellPart::Bar};
    } else if (attach == BellWall) {
        out[count++] = {7, 13, 7, 9, 15, 16, BellPart::Bar};
    } else {
        out[count++] = {7, 13, 7, 9, 16, 9, BellPart::Bar};
    }
    const int facing = bellFacing(block);
    for (int i = 0; i < count; ++i) {
        const BellBox b = out[i];
        if (facing == 1)
            out[i] = {16 - b.z1, b.y0, b.x0, 16 - b.z0, b.y1, b.x1, b.part};
        else if (facing == 2)
            out[i] = {16 - b.x1, b.y0, 16 - b.z1, 16 - b.x0, b.y1, 16 - b.z0, b.part};
        else if (facing == 3)
            out[i] = {b.z0, b.y0, 16 - b.x1, b.z1, b.y1, 16 - b.x0, b.part};
    }
    return count;
}

inline TextureTile bellPartTile(BellPart part, int face) {
    if (part == BellPart::Post)
        return TextureTile::Stone;
    if (part == BellPart::Bar)
        return TextureTile::DarkOakPlanks;
    if (face == static_cast<int>(BlockFace::Top))
        return TextureTile::BellTop;
    if (face == static_cast<int>(BlockFace::Bottom))
        return TextureTile::BellBottom;
    return TextureTile::BellSide;
}

// Cells of bells that an arrow hit; main empties it every frame.
inline std::vector<std::array<int, 3>>& bellHitQueue() {
    static std::vector<std::array<int, 3>> queue;
    return queue;
}
