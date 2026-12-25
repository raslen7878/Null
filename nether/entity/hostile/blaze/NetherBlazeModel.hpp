#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct BlazePose {
    Vec3 position{};            // feet
    float heading{0.0f};        // looks along (cos, sin) in (x, z)
    float time{0.0f};           // seconds alive: the glow flickers
    float spin{0.0f};           // seconds of rod orbit (runs faster while it is hot)
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float dying{0.0f};          // 0 alive .. 1 dead
    float charge{0.0f};         // 0 calm .. 1 glowing hot (before and while it shoots)
    float scale{1.0f};          // 1 = the mob, 0.3 = the little blaze in a spawner cage
};

class NetherBlazeModel {
public:
    // World-space vertices for the 64x32 Blaze skin: a head and 12 rods in three rings.
    // The Blaze is self-lit: every vertex has the same colour (no face shading).
    static std::vector<MobVertex> buildVertices(const BlazePose& pose);
};

} // namespace nether
