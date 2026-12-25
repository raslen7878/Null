#pragma once

// Wander / watch behaviour for Veil creatures. No OpenGL; header-only.
// Heading convention: yaw 0 faces +Z, yaw 90 faces +X (dx = sin, dz = cos).

#include "VeilCreaturePhysics.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace veil_dim {

struct CreatureBrain {
    enum class State { Idle, Walk };

    State state{State::Idle};
    float timer{1.5f};
    float targetYaw{0.0f};
    float turnCooldown{0.0f};
    float walkSpeed{1.8f};
    float watchRange{20.0f};  // idle creature turns to face the player within this range
    float moveBlend{0.0f};    // 0 = standing, 1 = walking (smoothed, for animation)
    float walkPhase{0.0f};    // grows with distance walked (for animation)
    std::uint64_t rng{0x2545F4914F6CDD1DULL};

    void seed(std::uint64_t value) {
        rng = value != 0 ? value : 0x2545F4914F6CDD1DULL;
    }

    float random01() {
        rng ^= rng >> 12;
        rng ^= rng << 25;
        rng ^= rng >> 27;
        const std::uint64_t mixed = rng * 0x2545F4914F6CDD1DULL;
        return static_cast<float>(mixed >> 40) / 16777216.0f;
    }

    float range(float low, float high) { return low + (high - low) * random01(); }
};

inline float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle <= -180.0f) angle += 360.0f;
    return angle;
}

// True if there is ground within 3 blocks below the spot just ahead.
inline bool groundAhead(const CreatureBody& body, const SolidQuery& solid) {
    const float radians = body.yawDegrees * 3.14159265f / 180.0f;
    const float reach = body.width * 0.5f + 0.8f;
    const int bx = static_cast<int>(std::floor(body.x + std::sin(radians) * reach));
    const int bz = static_cast<int>(std::floor(body.z + std::cos(radians) * reach));
    const int by = static_cast<int>(std::floor(body.y));
    for (int drop = 0; drop <= 3; ++drop) {
        if (solid(bx, by - 1 - drop, bz)) return true;
    }
    return false;
}

inline void thinkCreature(CreatureBrain& brain, CreatureBody& body, float dt,
                          float playerX, float playerZ, const SolidQuery& solid) {
    constexpr float RadToDeg = 57.29578f;
    dt = std::min(dt, 0.05f);
    brain.timer -= dt;
    brain.turnCooldown = std::max(0.0f, brain.turnCooldown - dt);

    const float toPlayerX = playerX - body.x;
    const float toPlayerZ = playerZ - body.z;
    const float playerDistance =
        std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);

    float turnRate = 160.0f;
    if (brain.state == CreatureBrain::State::Idle) {
        turnRate = 70.0f;  // slow, deliberate turn
        if (playerDistance < brain.watchRange && playerDistance > 0.5f) {
            brain.targetYaw = std::atan2(toPlayerX, toPlayerZ) * RadToDeg;
        }
        if (brain.timer <= 0.0f) {
            brain.state = CreatureBrain::State::Walk;
            brain.targetYaw = brain.range(-180.0f, 180.0f);
            brain.timer = brain.range(3.0f, 7.0f);
        }
    } else {
        if (brain.turnCooldown <= 0.0f && (body.blocked || !groundAhead(body, solid))) {
            brain.targetYaw = wrapDegrees(body.yawDegrees + brain.range(100.0f, 230.0f));
            brain.turnCooldown = 0.7f;
        }
        if (brain.timer <= 0.0f) {
            brain.state = CreatureBrain::State::Idle;
            brain.timer = brain.range(1.5f, 4.0f);
        }
    }

    // Turn smoothly toward the target heading.
    const float difference = wrapDegrees(brain.targetYaw - body.yawDegrees);
    const float maxTurn = turnRate * dt;
    body.yawDegrees = wrapDegrees(
        body.yawDegrees + std::clamp(difference, -maxTurn, maxTurn));

    // Walk only when roughly facing the way it wants to go.
    const bool walking = brain.state == CreatureBrain::State::Walk
        && std::fabs(difference) < 40.0f && brain.turnCooldown < 0.5f;
    if (body.grounded) {
        const float radians = body.yawDegrees * 3.14159265f / 180.0f;
        const float speed = walking ? brain.walkSpeed : 0.0f;
        const float blend = std::min(1.0f, 8.0f * dt);
        body.vx += (std::sin(radians) * speed - body.vx) * blend;
        body.vz += (std::cos(radians) * speed - body.vz) * blend;
    }

    const float horizontalSpeed = std::sqrt(body.vx * body.vx + body.vz * body.vz);
    const float wanted = horizontalSpeed > 0.3f ? 1.0f : 0.0f;
    brain.moveBlend += (wanted - brain.moveBlend) * std::min(1.0f, 4.0f * dt);
    brain.walkPhase += horizontalSpeed * dt * 2.2f;
}

}  // namespace veil_dim
