#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

// Everything the model needs to pose a Hoglin. Angles are radians.
struct HoglinPose {
    Vec3 position{};            // feet
    float heading{0.0f};        // body looks along (cos, sin) in (x, z)
    float walkPhase{0.0f};
    float walkAmount{0.0f};     // 0 standing .. 1 full stride
    float headYaw{0.0f};        // head turn relative to the body
    float headPitch{0.0f};      // > 0 looks up
    float hurtFlash{0.0f};
    float attackProgress{0.0f}; // 1 at the start of a toss, 0 when done
    float fall{0.0f};           // 0 standing .. 1 lying on its side
    float time{0.0f};
    bool dying{false};
};

class NetherHoglinModel {
public:
    // World-space vertices for the 128x64 Hoglin skin.
    static std::vector<MobVertex> buildVertices(const HoglinPose& pose);
};

} // namespace nether
