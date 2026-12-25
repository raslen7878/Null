#pragma once

#include "Entity.hpp"

#include <algorithm>

namespace end_dim {

// One puff of purple breath. Its sprite follows its age: generic_7 (biggest)
// first, down to generic_0 (almost gone) as it fades.
struct Puff {
    Vec3 position;
    Vec3 velocity;
    float age;
    float life;
    float size;     // blocks
};

constexpr int BreathFrames = 8;

// Which of the 8 frames to draw: 7, 6, ... 0 as the puff gets older.
inline int breathFrame(const Puff& puff) {
    const float fraction = puff.life > 0.0f ? puff.age / puff.life : 1.0f;
    const int step = std::clamp(static_cast<int>(fraction * BreathFrames), 0, BreathFrames - 1);
    return BreathFrames - 1 - step;
}

}
