#include "ShulkerBullet.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

Vec3 normalised(Vec3 v, Vec3 fallback) {
    const float length = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
    if (!(length > 1e-5f)) return fallback;
    return Vec3{v.x / length, v.y / length, v.z / length};
}

}

ShulkerBullet::ShulkerBullet(Vec3 start, Vec3 target) {
    pos = start;
    direction = normalised(Vec3{target.x - start.x, target.y - start.y, target.z - start.z},
                           Vec3{0.0f, 1.0f, 0.0f});
}

bool ShulkerBullet::raycast(Vec3 origin, Vec3 direction, float maxDistance, float& hitDistance) const {
    if (finished) return false;
    constexpr float Radius = 0.3f;
    const float cx = pos.x - origin.x;
    const float cy = pos.y - origin.y;
    const float cz = pos.z - origin.z;
    const float along = cx * direction.x + cy * direction.y + cz * direction.z;
    if (along < 0.0f || along > maxDistance) return false;
    const float missSquared = cx * cx + cy * cy + cz * cz - along * along;
    if (missSquared > Radius * Radius) return false;
    hitDistance = std::max(0.0f, along - std::sqrt(Radius * Radius - missSquared));
    return true;
}

void ShulkerBullet::update(float deltaTime, const EntityContext& context) {
    if (finished || !std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    const float dt = std::min(deltaTime, 0.05f);
    ageSeconds += dt;
    if (ageSeconds >= Lifetime) {
        finished = true;
        return;
    }

    // It homes in a little: it turns towards the player, but only slowly.
    const Vec3 wanted = normalised(Vec3{context.playerPosition.x - pos.x,
                                        context.playerPosition.y - pos.y,
                                        context.playerPosition.z - pos.z}, direction);
    const float turn = std::min(1.0f, 1.6f * dt);
    direction = normalised(Vec3{direction.x + (wanted.x - direction.x) * turn,
                                direction.y + (wanted.y - direction.y) * turn,
                                direction.z + (wanted.z - direction.z) * turn}, direction);
    pos.x += direction.x * Speed * dt;
    pos.y += direction.y * Speed * dt;
    pos.z += direction.z * Speed * dt;

    if (ageSeconds > 0.15f && context.isSolid
        && context.isSolid(static_cast<int>(std::floor(pos.x)), static_cast<int>(std::floor(pos.y)),
                           static_cast<int>(std::floor(pos.z)))) {
        finished = true;
        return;
    }
    const float dx = pos.x - context.playerPosition.x;
    const float dy = pos.y - context.playerPosition.y;
    const float dz = pos.z - context.playerPosition.z;
    if (std::fabs(dx) < 0.55f && std::fabs(dz) < 0.55f && std::fabs(dy) < 1.0f) {
        hitPending = true;
        finished = true;
    }
}

}
