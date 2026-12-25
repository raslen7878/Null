#include "entities/core/EntityPhysics.hpp"

#include "World.hpp"
#include "entities/core/Entity.hpp"

#include <algorithm>
#include <cmath>

namespace {

constexpr float Gravity = 24.0f;
constexpr float MaximumFallSpeed = 45.0f;
constexpr float MaximumSubstep = 0.2f;
constexpr float CollisionEpsilon = 0.0001f;

// SLIME_BLOCK: is there a slime block under a box whose feet are at `feet`?
bool slimeBlockUnder(const World& world, Vec3 feet, float halfWidth) {
    const int y = static_cast<int>(std::floor(feet.y - 0.05f));
    const float offsets[3] = {-halfWidth * 0.9f, 0.0f, halfWidth * 0.9f};
    for (const float dx : offsets) {
        for (const float dz : offsets) {
            Block block = Block::Air;
            if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(feet.x + dx)), y,
                                         static_cast<int>(std::floor(feet.z + dz)), block) &&
                block == Block::SlimeBlock) {
                return true;
            }
        }
    }
    return false;
}

} // namespace

namespace EntityPhysics {

bool collidesAt(const World& world, Vec3 feet, float width, float height,
                bool blockOnUnloadedHorizontal) {
    const float halfWidth = width * 0.5f;
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth - CollisionEpsilon));

    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            if (blockOnUnloadedHorizontal && !world.isChunkLoadedAt(x, z))
                return true;
            for (int y = minY; y <= maxY; ++y) {
                if (world.isSolidAtBlock(x, y, z))
                    return true;
            }
        }
    }
    return false;
}

bool moveAxis(const World& world, Vec3& feet, int axis, float distance, float width, float height) {
    if (std::abs(distance) < CollisionEpsilon)
        return false;

    const int steps = std::max(1, static_cast<int>(std::ceil(std::abs(distance) / MaximumSubstep)));
    const float stepSize = distance / static_cast<float>(steps);
    for (int index = 0; index < steps; ++index) {
        Vec3 candidate = feet;
        if (axis == 0)
            candidate.x += stepSize;
        else if (axis == 1)
            candidate.y += stepSize;
        else
            candidate.z += stepSize;

        const bool horizontalAxis = axis != 1;
        if (!collidesAt(world, candidate, width, height, horizontalAxis)) {
            feet = candidate;
            continue;
        }

        if (axis == 1) {
            if (stepSize < 0.0f)
                feet.y = std::floor(candidate.y) + 1.0f;
            else
                feet.y = std::floor(candidate.y + height) - height;
        }
        return true;
    }
    return false;
}

void step(const World& world, Entity& entity, float deltaTime) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    // Freeze entities standing in chunks that are not loaded.
    if (!world.isChunkLoadedAt(static_cast<int>(std::floor(entity.position.x)),
                               static_cast<int>(std::floor(entity.position.z)))) {
        return;
    }

    Vec3 feet = entity.position;
    const bool hitX = moveAxis(world, feet, 0, (entity.velocity.x + entity.knockback.x) * dt,
                               entity.width, entity.height);
    const bool hitZ = moveAxis(world, feet, 2, (entity.velocity.z + entity.knockback.z) * dt,
                               entity.width, entity.height);
    const float decay = std::exp(-6.0f * dt);
    entity.knockback.x *= decay;
    entity.knockback.z *= decay;
    entity.collidedHorizontally = hitX || hitZ;

    entity.velocity.y = std::max(entity.velocity.y - Gravity * dt, -MaximumFallSpeed);
    const float verticalMove = entity.velocity.y * dt;
    const bool verticalCollision =
        moveAxis(world, feet, 1, verticalMove, entity.width, entity.height);
    if (verticalCollision) {
        const float impactSpeed = -entity.velocity.y;
        if (verticalMove < 0.0f && impactSpeed > 5.0f &&
            slimeBlockUnder(world, feet, entity.width * 0.5f)) { // SLIME_BLOCK
            entity.velocity.y = impactSpeed * 0.7f;
            entity.grounded = false;
        } else {
            entity.velocity.y = 0.0f;
            entity.grounded = verticalMove < 0.0f;
        }
    } else {
        entity.grounded = false;
    }

    if (!entity.grounded && entity.velocity.y <= 0.0f &&
        collidesAt(world, {feet.x, feet.y - 0.03f, feet.z}, entity.width, entity.height, false)) {
        entity.grounded = true;
        entity.velocity.y = 0.0f;
    }

    entity.position = feet;
}

} // namespace EntityPhysics
