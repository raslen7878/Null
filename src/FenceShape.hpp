#pragma once
// WOOD_FENCES: the boxes of fences and fence gates, in block units (0..1 inside the cell; a box
// may be taller than 1: the collision of a fence reaches 1.5). The mesh (Chunk.cpp), the
// selection frame, the ray and the player collision all use these, so they agree.
#include "DoorShape.hpp"

constexpr float FenceUnit = 1.0f / 16.0f;
constexpr int MaxShapeBoxes = 12;

// joins: bit mask 1 north (-z), 2 east (+x), 4 south (+z), 8 west (-x).
// Drawn: a 4/16 post and two 2/16 rails towards every neighbour it joins.
inline int fenceVisualBoxes(int joins, BlockBox* out) {
    const float u = FenceUnit;
    int count = 0;
    out[count++] = {6 * u, 0.0f, 6 * u, 10 * u, 1.0f, 10 * u};
    const float railLow[2] = {6 * u, 12 * u};
    const float railHigh[2] = {9 * u, 15 * u};
    for (int rail = 0; rail < 2; ++rail) {
        const float y0 = railLow[rail];
        const float y1 = railHigh[rail];
        if (joins & 1)
            out[count++] = {7 * u, y0, 0.0f, 9 * u, y1, 6 * u};
        if (joins & 2)
            out[count++] = {10 * u, y0, 7 * u, 1.0f, y1, 9 * u};
        if (joins & 4)
            out[count++] = {7 * u, y0, 10 * u, 9 * u, y1, 1.0f};
        if (joins & 8)
            out[count++] = {0.0f, y0, 7 * u, 6 * u, y1, 9 * u};
    }
    return count;
}

// Selection frame: the post and one box per arm.
inline int fenceSelectBoxes(int joins, BlockBox* out) {
    const float u = FenceUnit;
    int count = 0;
    out[count++] = {6 * u, 0.0f, 6 * u, 10 * u, 1.0f, 10 * u};
    if (joins & 1)
        out[count++] = {7 * u, 6 * u, 0.0f, 9 * u, 15 * u, 6 * u};
    if (joins & 2)
        out[count++] = {10 * u, 6 * u, 7 * u, 1.0f, 15 * u, 9 * u};
    if (joins & 4)
        out[count++] = {7 * u, 6 * u, 10 * u, 9 * u, 15 * u, 1.0f};
    if (joins & 8)
        out[count++] = {0.0f, 6 * u, 7 * u, 6 * u, 15 * u, 9 * u};
    return count;
}

// Collision: 1.5 blocks high, so nobody jumps over a fence.
inline int fenceCollisionBoxes(int joins, BlockBox* out) {
    const float u = FenceUnit;
    constexpr float top = 1.5f;
    int count = 0;
    out[count++] = {6 * u, 0.0f, 6 * u, 10 * u, top, 10 * u};
    if (joins & 1)
        out[count++] = {7 * u, 0.0f, 0.0f, 9 * u, top, 6 * u};
    if (joins & 2)
        out[count++] = {10 * u, 0.0f, 7 * u, 1.0f, top, 9 * u};
    if (joins & 4)
        out[count++] = {7 * u, 0.0f, 10 * u, 9 * u, top, 1.0f};
    if (joins & 8)
        out[count++] = {0.0f, 0.0f, 7 * u, 6 * u, top, 9 * u};
    return count;
}

// A gate is described along its own rails: lx runs along the rails, lz across them and the gate
// swings towards -lz. facing 0 (north) and 2 (south) have the rails along x, 1 and 3 along z.
inline BlockBox gateBox(int facing, float lx0, float y0, float lz0, float lx1, float y1,
                        float lz1) {
    float x0 = 0.0f, x1 = 0.0f, z0 = 0.0f, z1 = 0.0f;
    switch (facing & 3) {
    case 0:
        x0 = lx0;
        x1 = lx1;
        z0 = lz0;
        z1 = lz1;
        break;
    case 2:
        x0 = 1.0f - lx1;
        x1 = 1.0f - lx0;
        z0 = 1.0f - lz1;
        z1 = 1.0f - lz0;
        break;
    case 1:
        x0 = 1.0f - lz1;
        x1 = 1.0f - lz0;
        z0 = lx0;
        z1 = lx1;
        break;
    default:
        x0 = lz0;
        x1 = lz1;
        z0 = 1.0f - lx1;
        z1 = 1.0f - lx0;
        break;
    }
    return {x0, y0, z0, x1, y1, z1};
}

// Drawn: two posts and, closed, two rails and a middle piece; open, the rails fold out of the
// posts towards the way the gate was placed.
inline int gateVisualBoxes(int facing, bool open, BlockBox* out) {
    const float u = FenceUnit;
    int count = 0;
    out[count++] = gateBox(facing, 0.0f, 5 * u, 7 * u, 2 * u, 1.0f, 9 * u);
    out[count++] = gateBox(facing, 14 * u, 5 * u, 7 * u, 1.0f, 1.0f, 9 * u);
    if (!open) {
        out[count++] = gateBox(facing, 2 * u, 6 * u, 7 * u, 14 * u, 9 * u, 9 * u);
        out[count++] = gateBox(facing, 2 * u, 12 * u, 7 * u, 14 * u, 15 * u, 9 * u);
        out[count++] = gateBox(facing, 6 * u, 9 * u, 7 * u, 10 * u, 12 * u, 9 * u);
    } else {
        for (int side = 0; side < 2; ++side) {
            const float x0 = side == 0 ? 0.0f : 14 * u;
            const float x1 = side == 0 ? 2 * u : 1.0f;
            out[count++] = gateBox(facing, x0, 6 * u, 1 * u, x1, 9 * u, 7 * u);
            out[count++] = gateBox(facing, x0, 12 * u, 1 * u, x1, 15 * u, 7 * u);
            out[count++] = gateBox(facing, x0, 9 * u, 1 * u, x1, 12 * u, 3 * u);
        }
    }
    return count;
}

inline int gateSelectBoxes(int facing, bool open, BlockBox* out) {
    const float u = FenceUnit;
    if (!open) {
        out[0] = gateBox(facing, 0.0f, 5 * u, 6 * u, 1.0f, 1.0f, 10 * u);
        return 1;
    }
    out[0] = gateBox(facing, 0.0f, 5 * u, 1 * u, 2 * u, 1.0f, 9 * u);
    out[1] = gateBox(facing, 14 * u, 5 * u, 1 * u, 1.0f, 1.0f, 9 * u);
    return 2;
}

// An open gate has no collision; a closed one is 1.5 blocks high like a fence.
inline int gateCollisionBoxes(int facing, bool open, BlockBox* out) {
    if (open)
        return 0;
    out[0] = gateBox(facing, 0.0f, 0.0f, 6 * FenceUnit, 1.0f, 1.5f, 10 * FenceUnit);
    return 1;
}
