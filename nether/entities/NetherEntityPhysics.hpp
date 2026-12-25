#pragma once

#include "NetherEntity.hpp"
#include <functional>

namespace nether {

class NetherEntityPhysics {
public:
    using SolidBlockQuery = std::function<bool(int, int, int)>;

    static void step(
        NetherEntity& entity,
        float deltaTime,
        const SolidBlockQuery& isSolid,
        float gravity = 24.0f,
        float terminalVelocity = 40.0f);

    static bool move(
        NetherEntity& entity,
        int axis,
        float distance,
        const SolidBlockQuery& isSolid);

    static bool collidesAt(
        Vec3 feet,
        float width,
        float height,
        const SolidBlockQuery& isSolid);
};

} // namespace nether
