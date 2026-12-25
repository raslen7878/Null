#include "NetherEntityPhysics.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {
constexpr float Epsilon = 0.0001f;
constexpr float MaximumStep = 0.1f;
}

bool NetherEntityPhysics::collidesAt(
    Vec3 feet, float width, float height,
    const SolidBlockQuery& isSolid) {

    if (!isSolid || width <= 0.0f || height <= 0.0f)
        return true;

    const float half = width * 0.5f;
    const int minX = static_cast<int>(std::floor(feet.x - half + Epsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + half - Epsilon));
    const int minY = static_cast<int>(std::floor(feet.y + Epsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - Epsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - half + Epsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + half - Epsilon));

    for (int x = minX; x <= maxX; ++x)
        for (int y = minY; y <= maxY; ++y)
            for (int z = minZ; z <= maxZ; ++z)
                if (isSolid(x, y, z))
                    return true;

    return false;
}

bool NetherEntityPhysics::move(
    NetherEntity& entity, int axis, float distance,
    const SolidBlockQuery& isSolid) {

    if (axis < 0 || axis > 2 || !std::isfinite(distance)
        || !isSolid)
        return true;

    if (std::abs(distance) <= Epsilon)
        return false;

    const int steps = std::max(
        1, static_cast<int>(std::ceil(std::abs(distance) / MaximumStep)));
    const float step = distance / static_cast<float>(steps);

    for (int i = 0; i < steps; ++i) {
        Vec3 candidate = entity.position();
        if (axis == 0) candidate.x += step;
        else if (axis == 1) candidate.y += step;
        else candidate.z += step;

        if (collidesAt(candidate, entity.width(), entity.height(), isSolid))
            return true;

        entity.setPosition(candidate);
    }

    return false;
}

void NetherEntityPhysics::step(
    NetherEntity& entity, float deltaTime,
    const SolidBlockQuery& isSolid,
    float gravity, float terminalVelocity) {

    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f
        || !std::isfinite(gravity) || gravity < 0.0f
        || !std::isfinite(terminalVelocity) || terminalVelocity <= 0.0f
        || !isSolid)
        return;

    // Limit large frame spikes to avoid tunnelling through blocks.
    float remaining = std::min(deltaTime, 0.1f);
    constexpr float MaxSubstep = 1.0f / 120.0f;

    bool blockedAny = false;

    while (remaining > 0.0f) {
        const float dt = std::min(remaining, MaxSubstep);
        remaining -= dt;

        Vec3 v = entity.velocity();
        if (entity.affectedByGravity()) {
            v.y = std::max(v.y - gravity * dt, -terminalVelocity);
            entity.setVelocity(v);
        }

        const bool hitX = move(entity, 0, v.x * dt, isSolid);
        const bool hitZ = move(entity, 2, v.z * dt, isSolid);
        if (hitX || hitZ) {
            blockedAny = true;
            v = entity.velocity();
            if (hitX) v.x = 0.0f;
            if (hitZ) v.z = 0.0f;
            entity.setVelocity(v);
        }

        const bool hitY = move(entity, 1, v.y * dt, isSolid);
        if (hitY) {
            v = entity.velocity();
            v.y = 0.0f;
            entity.setVelocity(v);
        }

        // Check support below the entity to maintain grounded state.
        Vec3 below = entity.position();
        below.y -= 0.02f;
        entity.setGrounded(
            hitY && v.y <= 0.0f
            ? true
            : collidesAt(below, entity.width(), entity.height(), isSolid));

        if (entity.isGrounded() && entity.velocity().y < 0.0f) {
            v = entity.velocity();
            v.y = 0.0f;
            entity.setVelocity(v);
        }
    }

    entity.setBlocked(blockedAny);
}

} // namespace nether
