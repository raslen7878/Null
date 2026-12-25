#include "entities/ai/Vision.hpp"

#include "World.hpp"

#include <algorithm>
#include <cmath>

namespace Vision {

bool canSee(const World& world, Vec3 from, Vec3 to) {
    const Vec3 delta = to - from;
    const float distance = std::sqrt(dot(delta, delta));
    const int samples = std::max(1, static_cast<int>(distance / 0.25f));
    for (int index = 1; index < samples; ++index) {
        const float t = static_cast<float>(index) / static_cast<float>(samples);
        const Vec3 point = from + delta * t;
        if (world.isSolidAtBlock(static_cast<int>(std::floor(point.x)),
                                 static_cast<int>(std::floor(point.y)),
                                 static_cast<int>(std::floor(point.z)))) {
            return false;
        }
    }
    return true;
}

} // namespace Vision
