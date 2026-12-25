#pragma once

#include "Math.hpp"

// One cuboid of a mob, in skin pixels. Box coordinates are relative to `pivot`;
// pivot is relative to the entity's feet. The model faces +Z, its right side is -X.
struct ModelPart {
    Vec3 pivot;
    Vec3 boxMin;
    Vec3 boxMax;
    int u; // top-left corner of this part's region in the skin
    int v;
    float inflate = 0.0f; // grows the box in every direction without changing the UV size
    bool flipTopBottomV = false;
    float uvScale = 1.0f;
    int parent = -1; // index of a part this one follows (must come earlier in the list)
    bool visible = true;
};
