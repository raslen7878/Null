#include "EndPlayer.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

constexpr float Gravity = 24.0f;
constexpr float JumpSpeed = 8.5f;
constexpr float WalkSpeed = 4.5f;
constexpr float SprintMultiplier = 1.5f;
constexpr float CollisionEpsilon = 0.0001f;
constexpr float MaximumStep = 0.1f;
constexpr float MaximumStepUp = 0.6f;
constexpr float ClimbSpeed = 3.0f;   // up a ladder, blocks per second
constexpr float SlideSpeed = 3.0f;   // the most you fall on a ladder

// Does the player's box (feet position) overlap a box inside the cell (cellX, cellY, cellZ)?
bool overlapsBox(Vec3 feet, int cellX, int cellY, int cellZ, const CellBox& box) {
    const float halfWidth = Player::Width * 0.5f;
    const float x = static_cast<float>(cellX);
    const float y = static_cast<float>(cellY);
    const float z = static_cast<float>(cellZ);
    return feet.x - halfWidth + CollisionEpsilon < x + box.x1
        && feet.x + halfWidth - CollisionEpsilon > x + box.x0
        && feet.y + CollisionEpsilon < y + box.y1
        && feet.y + Player::Height - CollisionEpsilon > y + box.y0
        && feet.z - halfWidth + CollisionEpsilon < z + box.z1
        && feet.z + halfWidth - CollisionEpsilon > z + box.z0;
}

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

    const bool pushedX = moveAxis(0, wishX * speed * dt, isSolid);
    const bool pushedZ = moveAxis(2, wishZ * speed * dt, isSolid);

    if (inLiquid) {
        // Wading through lava: sink slowly, hold jump to swim up.
        movementVelocity.y = input.jump
            ? 4.8f : std::max(movementVelocity.y - 8.0f * dt, -2.5f);
        isGrounded = false;
    } else if (touchesLadder()) {
        // On a ladder: jump, or walk into the wall, to climb; otherwise slide down slowly.
        const bool climb = input.jump || ((pushedX || pushedZ) && wishLength > 0.1f);
        movementVelocity.y = climb
            ? ClimbSpeed : std::max(movementVelocity.y - Gravity * dt, -SlideSpeed);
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

// Is any cell the player's box overlaps a ladder?
bool Player::touchesLadder() const {
    if (!ladderCells) return false;
    const float halfWidth = Width * 0.5f;
    const int minX = static_cast<int>(std::floor(feetPosition.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feetPosition.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feetPosition.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feetPosition.y + Height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feetPosition.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feetPosition.z + halfWidth - CollisionEpsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                if (ladderCells(x, y, z)) return true;
            }
        }
    }
    return false;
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
                if (!cellBoxes) continue;
                CellBox boxes[4];
                const int count = cellBoxes(x, y, z, boxes);
                for (int i = 0; i < count; ++i) {
                    if (overlapsBox(feet, x, y, z, boxes[i])) return true;
                }
            }
        }
    }
    return false;
}

// Walking into a step of at most MaximumStepUp (a slab, one stair): raise the player onto it.
bool Player::tryStepUp(Vec3& candidate, const SolidBlockQuery& isSolid) const {
    for (int k = 1; k <= 12; ++k) {
        Vec3 raised = candidate;
        raised.y += 0.05f * static_cast<float>(k);
        if (!collidesAt(raised, isSolid)) {
            candidate = raised;
            return true;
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
            // Into a step of at most half a block: climb it, no jump needed.
            if (axis != 1 && isGrounded && tryStepUp(candidate, isSolid)) {
                feetPosition = candidate;
                continue;
            }
            collided = true;
            break;
        }
        feetPosition = candidate;
    }
    return collided;
}

}
