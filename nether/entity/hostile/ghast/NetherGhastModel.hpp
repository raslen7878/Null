#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct GhastPose {
    Vec3 position{};            // bottom of its 4x4 body box
    float heading{0.0f};        // looks along (cos, sin) in (x, z)
    float time{0.0f};           // seconds alive: tentacles sway
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float dying{0.0f};          // 0 alive .. 1 dead
};

class NetherGhastModel {
public:
    // World-space vertices for the 64x32 Ghast skin (4.5x vanilla scale, like the original).
    static std::vector<MobVertex> buildVertices(const GhastPose& pose);
};

} // namespace nether
