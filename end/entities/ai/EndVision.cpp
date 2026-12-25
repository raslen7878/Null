#include "EndVision.hpp"

#include "EndEntityWorld.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace Vision {

bool canSee(const EntityWorldView& world, Vec3 from, Vec3 to) {
    const Vec3 delta{to.x - from.x, to.y - from.y, to.z - from.z};
    const float distance = std::sqrt(delta.x * delta.x + delta.y * delta.y
                                     + delta.z * delta.z);
    const int samples = std::max(1, static_cast<int>(distance / 0.25f));
    for (int index = 1; index < samples; ++index) {
        const float t = static_cast<float>(index) / static_cast<float>(samples);
        const int x = static_cast<int>(std::floor(from.x + delta.x * t));
        const int y = static_cast<int>(std::floor(from.y + delta.y * t));
        const int z = static_cast<int>(std::floor(from.z + delta.z * t));
        if (world.isSolidAtBlock(x, y, z)) return false;
    }
    return true;
}

}
}
