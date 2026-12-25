#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct FlamePose {
    Vec3 position{};        // the bottom middle of the flame
    float time{0.0f};       // seconds alive (picks the animation frame)
    float size{1.0f};       // 1 = full, shrinks towards 0 when it dies down
    int variant{0};         // 0 = fire_0, 1 = fire_1 (like the original: by the block's position)
};

class NetherFlameModel {
public:
    // fire_sheet.png is fire_0.png (left) and fire_1.png (right) side by side:
    // 32 pixels wide, each half a vertical strip of 16x16 frames.
    static constexpr int FrameCount = 32;

    // Four upright sprites in a '#' that lean slightly outward, 1.4 blocks tall.
    static std::vector<MobVertex> buildVertices(const FlamePose& pose);
};

} // namespace nether
