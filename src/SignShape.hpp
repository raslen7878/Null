#pragma once
// WOOD_SIGNS: the boxes of the signs, in block units 0..1 inside the cell.
// A sign is described looking towards +z (south). `steps` turns it by 22.5 degrees each (0..15):
// 0 looks +z (south), 4 looks +x (east), 8 looks -z (north), 12 looks -x (west).
#include "DoorShape.hpp"

#include <cmath>

inline constexpr int SignRotations = 16;

inline void signSinCos(int steps, float& sine, float& cosine) {
    const float angle = static_cast<float>(steps & 15) * (3.14159265358979f / 8.0f);
    sine = std::sin(angle);
    cosine = std::cos(angle);
    // the quarter turns must be exact, or the faces of the sign leave a hairline gap
    if (std::fabs(sine) < 1e-6f)
        sine = 0.0f;
    if (std::fabs(cosine) < 1e-6f)
        cosine = 0.0f;
    if (std::fabs(std::fabs(sine) - 1.0f) < 1e-6f)
        sine = sine < 0.0f ? -1.0f : 1.0f;
    if (std::fabs(std::fabs(cosine) - 1.0f) < 1e-6f)
        cosine = cosine < 0.0f ? -1.0f : 1.0f;
}

// Turns the point (x, z) of the cell round the middle of the cell.
inline void signRotatePoint(int steps, float x, float z, float& outX, float& outZ) {
    float s = 0.0f;
    float c = 1.0f;
    signSinCos(steps, s, c);
    const float dx = x - 0.5f;
    const float dz = z - 0.5f;
    outX = 0.5f + dx * c + dz * s;
    outZ = 0.5f - dx * s + dz * c;
}

// What is drawn, for a sign looking +z. Standing: a 2/16 post and a board 16 wide, 8 high and
// 2/16 deep on top of it. Wall: only the board, against the wall behind (z = 0).
inline int signLocalBoxes(bool standing, BlockBox* out) {
    const float u = 1.0f / 16.0f;
    if (standing) {
        out[0] = {7 * u, 0.0f, 7 * u, 9 * u, 9 * u, 9 * u};
        out[1] = {0.0f, 8 * u, 7 * u, 1.0f, 16 * u, 9 * u};
        return 2;
    }
    out[0] = {0.0f, 4 * u, 0.0f, 1.0f, 12 * u, 2 * u};
    return 1;
}

// The board is the last box of signLocalBoxes: its front face is the plane z = maxZ.
inline BlockBox signBoardLocalBox(bool standing) {
    BlockBox boxes[2];
    const int count = signLocalBoxes(standing, boxes);
    return boxes[count - 1];
}

// The selection frame: the boxes turned, each one as the box that surrounds it.
inline int signSelectBoxes(bool standing, int steps, BlockBox* out) {
    BlockBox local[2];
    const int count = signLocalBoxes(standing, local);
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = local[index];
        const float cornersX[4] = {b.minX, b.maxX, b.minX, b.maxX};
        const float cornersZ[4] = {b.minZ, b.minZ, b.maxZ, b.maxZ};
        float lowX = 2.0f, highX = -1.0f, lowZ = 2.0f, highZ = -1.0f;
        for (int corner = 0; corner < 4; ++corner) {
            float x = 0.0f;
            float z = 0.0f;
            signRotatePoint(steps, cornersX[corner], cornersZ[corner], x, z);
            lowX = std::fmin(lowX, x);
            highX = std::fmax(highX, x);
            lowZ = std::fmin(lowZ, z);
            highZ = std::fmax(highZ, z);
        }
        out[index] = {lowX, b.minY, lowZ, highX, b.maxY, highZ};
    }
    return count;
}

// The way a sign placed by a player who looks along (lookX, lookZ) turns: its front faces the
// player. Returns 0..15.
inline int signRotationFromLook(float lookX, float lookZ) {
    if (lookX == 0.0f && lookZ == 0.0f)
        return 0;
    const float angle = std::atan2(-lookX, -lookZ); // 0 when the player looks towards -z
    int steps = static_cast<int>(std::lround(angle / (3.14159265358979f / 8.0f)));
    steps %= SignRotations;
    return steps < 0 ? steps + SignRotations : steps;
}
