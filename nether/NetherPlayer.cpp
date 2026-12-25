#include "NetherPlayer.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

constexpr float Gravity = 24.0f;
constexpr float JumpSpeed = 8.5f;
constexpr float WalkSpeed = 4.5f;
constexpr float SprintMultiplier = 1.5f;
constexpr float CollisionEpsilon = 0.0001f;
constexpr float MaximumStep = 0.1f;

}

Player::Player(Vec3 initialFeetPosition) : feetPosition(initialFeetPosition) {}

void Player::update(const PlayerInput& input, float deltaTime, float yawDegrees,
                    const SolidBlockQuery& isSolid, bool inLiquid) {
    if (!isSolid || !std::isfinite(deltaTime) || deltaTime <= 0.0f
        || !std::isfinite(yawDegrees)) {
        return;
    }
    const float dt = std::min(deltaTime, 0.05f);
    constexpr float RadiansPerDegree = 0.01745329251994329577f;
    const float yaw = yawDegrees * RadiansPerDegree;
    const float forwardX = std::cos(yaw);
    const float forwardZ = std::sin(yaw);
    const float rightX = -forwardZ;
    const float rightZ = forwardX;
    float wishX = forwardX * input.forward + rightX * input.sideways;
    float wishZ = forwardZ * input.forward + rightZ * input.sideways;
    const float wishLength = std::sqrt(wishX * wishX + wishZ * wishZ);
    if (wishLength > 1.0f) {
        wishX /= wishLength;
        wishZ /= wishLength;
    }
    const float speed = WalkSpeed * (input.sprint ? SprintMultiplier : 1.0f)
        * (inLiquid ? 0.45f : 1.0f);

    moveAxis(0, wishX * speed * dt, isSolid);
    moveAxis(2, wishZ * speed * dt, isSolid);

    if (inLiquid) {
        // Wading through lava: sink slowly, hold jump to swim up.
        movementVelocity.y = input.jump
            ? 4.8f : std::max(movementVelocity.y - 8.0f * dt, -2.5f);
        isGrounded = false;
    } else {
        if (input.jump && isGrounded) {
            movementVelocity.y = JumpSpeed;
            isGrounded = false;
        }
        movementVelocity.y = std::max(movementVelocity.y - Gravity * dt, -40.0f);
    }
    const bool verticalCollision =
        moveAxis(1, movementVelocity.y * dt, isSolid);
    if (verticalCollision) {
        isGrounded = movementVelocity.y < 0.0f;
        movementVelocity.y = 0.0f;
    } else {
        isGrounded = false;
    }
}

bool Player::collidesAt(Vec3 feet, const SolidBlockQuery& isSolid) const {
    const float halfWidth = Width * 0.5f;
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + Height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth - CollisionEpsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                if (isSolid(x, y, z)) return true;
            }
        }
    }
    return false;
}

bool Player::moveAxis(int axis, float distance, const SolidBlockQuery& isSolid) {
    if (std::abs(distance) <= CollisionEpsilon) return false;
    const int steps = std::max(
        1, static_cast<int>(std::ceil(std::abs(distance) / MaximumStep)));
    const float step = distance / static_cast<float>(steps);
    bool collided = false;
    for (int i = 0; i < steps; ++i) {
        Vec3 candidate = feetPosition;
        if (axis == 0) candidate.x += step;
        else if (axis == 1) candidate.y += step;
        else candidate.z += step;
        if (collidesAt(candidate, isSolid)) {
            collided = true;
            break;
        }
        feetPosition = candidate;
    }
    return collided;
}

}
