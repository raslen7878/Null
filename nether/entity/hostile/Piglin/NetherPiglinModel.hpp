#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

// Everything the model needs to pose a Piglin. Angles are radians.
struct PiglinPose {
    Vec3 position{};            // feet
    float heading{0.0f};        // body looks along (cos, sin) in (x, z)
    float walkPhase{0.0f};      // advances with the distance walked
    float walkAmount{0.0f};     // 0 standing .. 1 full stride
    float headYaw{0.0f};        // head turn relative to the body
    float headPitch{0.0f};      // > 0 looks up
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float attackProgress{0.0f}; // 1 at the start of a swing, 0 when done
    float fall{0.0f};           // 0 standing .. 1 lying on its side
    float time{0.0f};           // seconds alive (ear wiggle)
    bool dying{false};
};

class NetherPiglinModel {
public:
    // World-space vertices for the 64x64 Piglin skin.
    static std::vector<MobVertex> buildVertices(const PiglinPose& pose);

    // Old entry point: still works, standing or walking in place.
    static std::vector<MobVertex> buildVertices(
        Vec3 feetPosition,
        float yawDegrees,
        float walkPhase = 0.0f
    );
};

} // namespace nether
