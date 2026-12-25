#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct WitherSkeletonPose {
    Vec3 position{};            // feet
    float heading{0.0f};        // looks along (cos, sin) in (x, z)
    float walkPhase{0.0f};      // radians: the stride
    float walkAmount{0.0f};     // 0 standing .. 1 striding
    float headYaw{0.0f};        // radians, relative to the body; positive = towards a larger heading
    float headPitch{0.0f};      // radians; positive = looking down
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float attackProgress{0.0f}; // 1 at the start of a swing .. 0 at its end
    float aggression{0.0f};     // 0 relaxed .. 1 arms raised, hunting
    float fall{0.0f};           // 0 standing .. 1 lying on its side (dead)
    float time{0.0f};
};

class NetherWitherSkeletonModel {
public:
    static constexpr float Scale = 1.2f;   // a skeleton at 1.2 times the size: 2.4 blocks

    // World-space vertices for the 64x32 skeleton skin: head, body, two arms, two legs.
    static std::vector<MobVertex> buildVertices(const WitherSkeletonPose& pose);
};

} // namespace nether
