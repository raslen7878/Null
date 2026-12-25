#pragma once

#include "Pose.hpp"

#include <vector>

namespace end_dim {

// Same layout as the game's vertex: position, uv, colour tint.
struct SkinVertex {
    float x;
    float y;
    float z;
    float u;
    float v;
    float r;
    float g;
    float b;
};

struct SkinSheet {
    int width;
    int height;
};

// One textured box of a model, in texture pixels: x/y/z is the minimum
// corner, w/h/d the size, u/v the texture origin (the classic "texOffs").
// The model is built with y pointing down, like the original entity models.
struct SkinBox {
    float x;
    float y;
    float z;
    float w;
    float h;
    float d;
    int u;
    int v;
    bool mirror;
    float inflate{0.0f};   // grows (or, if negative, shrinks) the box without changing its texture
};

// Adds the 6 faces of `box` (12 triangles). `pose` carries the part's
// transform all the way to the world.
void appendSkinBox(std::vector<SkinVertex>& out, const SkinBox& box, const Pose& pose,
                   SkinSheet sheet, float r, float g, float b);

}
