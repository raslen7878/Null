#pragma once

#include "Pose.hpp"

#include <vector>

namespace end_dim {

// A corner of a death ray: position, colour and how opaque it is (additive).
struct RayVertex {
    float x;
    float y;
    float z;
    float r;
    float g;
    float b;
    float alpha;
};

// The beams of light that burst out of the dying dragon, as in the original
// game: progress 0..1 over the death animation. More and longer rays appear
// as it goes on, and in the last fifth they fade out while growing.
// Each ray is a thin three-sided spike, white and opaque at the centre and
// purple and transparent at the tip. The result is the same every frame for
// the same progress, so the rays stay put and slowly spin as it advances.
void buildDragonDeathRays(Vec3 centre, float progress, std::vector<RayVertex>& out);

// How many rays are visible at this point of the animation.
int dragonDeathRayCount(float progress);

}
