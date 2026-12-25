#pragma once

// Stalker behaviour for Veil creatures. No OpenGL; header-only.
// Cycle: Wander -> Stalk (behind the player) -> up to 5 attempts, the chosen
// one (random 1..5) is a Rush, the others are Feints (stand and stare).
// After a rush: Stare -> Retreat -> Stalk again with a new random attempt.
// The creature never damages the player.

#include "VeilCreatureAI.hpp"

#include <algorithm>
#include <cmath>

namespace veil_dim {

struct StalkerBrain {
    enum class Phase { Wander, Stalk, Feint, Rush, Stare, Retreat };

    Phase phase{Phase::Wander};
    float timer{0.0f};
    float attemptTimer{4.0f};
    int attempt{0};
    int chosenAttempt{3};
    float jumpCooldown{0.0f};
    float blockedTime{0.0f};
    float detourTimer{0.0f};
    float detourSign{1.0f};

    float stalkSpeed{4.5f};
    float rushSpeed{17.0f};
    float retreatSpeed{14.0f};
    float detectRange{45.0f};
    float loseRange{80.0f};
    float followDistance{9.0f};
    float stopDistance{4.0f};

    // Statistics (used by tests / debugging).
    int rushCount{0};
    int lastRushAttempt{0};
};

namespace detail {

constexpr float RadToDegrees = 57.29578f;

inline void startStalk(StalkerBrain& st, CreatureBrain& brain) {
    st.phase = StalkerBrain::Phase::Stalk;
    st.attempt = 0;
    st.chosenAttempt = std::clamp(1 + static_cast<int>(brain.random01() * 5.0f), 1, 5);
    st.attemptTimer = brain.range(3.0f, 6.0f);
}

// Turns toward (dirX, dirZ) and walks that way at `speed` (0 = just face it).
inline void steer(StalkerBrain& st, CreatureBody& body, float dirX, float dirZ,
                  float speed, float turnRate, float dt, const SolidQuery& solid) {
    const float length = std::sqrt(dirX * dirX + dirZ * dirZ);
    float desired = speed;
    if (length < 1.0e-4f) {
        desired = 0.0f;
    } else {
        const float target = std::atan2(dirX, dirZ) * RadToDegrees;
        const float difference = wrapDegrees(target - body.yawDegrees);
        const float maxTurn = turnRate * dt;
        body.yawDegrees = wrapDegrees(
            body.yawDegrees + std::clamp(difference, -maxTurn, maxTurn));
        if (std::fabs(difference) > 70.0f) desired *= 0.25f;
    }
    if (desired > 0.0f && !groundAhead(body, solid)) desired = 0.0f;

    if (body.grounded) {
        const float radians = body.yawDegrees * 3.14159265f / 180.0f;
        const float blend = std::min(1.0f, 10.0f * dt);
        body.vx += (std::sin(radians) * desired - body.vx) * blend;
        body.vz += (std::cos(radians) * desired - body.vz) * blend;
        if (body.blocked && desired > 0.0f && st.jumpCooldown <= 0.0f) {
            body.vy = 9.0f;  // hop over obstacles up to ~1.4 blocks
            body.grounded = false;
            st.jumpCooldown = 0.5f;
        }
    }
}

}  // namespace detail

inline void thinkStalker(StalkerBrain& st, CreatureBrain& brain, CreatureBody& body,
                         float dt, float playerX, float playerZ,
                         float playerForwardX, float playerForwardZ,
                         const SolidQuery& solid) {
    using Phase = StalkerBrain::Phase;
    dt = std::min(dt, 0.05f);
    st.jumpCooldown = std::max(0.0f, st.jumpCooldown - dt);
    st.detourTimer = std::max(0.0f, st.detourTimer - dt);

    const float toX = playerX - body.x;
    const float toZ = playerZ - body.z;
    const float dist = std::sqrt(toX * toX + toZ * toZ);

    if (st.phase == Phase::Wander) {
        thinkCreature(brain, body, dt, playerX, playerZ, solid);
        if (dist < st.detectRange) detail::startStalk(st, brain);
        return;
    }
    if (dist > st.loseRange) {
        st.phase = Phase::Wander;
        brain.state = CreatureBrain::State::Idle;
        brain.timer = 2.0f;
        return;
    }

    // Stuck against something for too long: sidestep for a moment.
    if (body.blocked) st.blockedTime += dt; else st.blockedTime = 0.0f;
    if (st.blockedTime > 0.6f && st.detourTimer <= 0.0f) {
        st.detourTimer = 1.0f;
        st.detourSign = brain.random01() < 0.5f ? -1.0f : 1.0f;
        st.blockedTime = 0.0f;
    }
    auto withDetour = [&](float& dx, float& dz) {
        if (st.detourTimer > 0.0f) {
            const float px = -dz * st.detourSign;
            const float pz = dx * st.detourSign;
            dx = px;
            dz = pz;
        }
    };

    st.timer -= dt;
    switch (st.phase) {
    case Phase::Stalk: {
        float forwardLength = std::sqrt(playerForwardX * playerForwardX
                                        + playerForwardZ * playerForwardZ);
        float fx = playerForwardX;
        float fz = playerForwardZ;
        if (forwardLength < 1.0e-3f) { fx = -toX; fz = -toZ; forwardLength = dist; }
        if (forwardLength > 1.0e-3f) { fx /= forwardLength; fz /= forwardLength; }
        // A point behind the player's back.
        float dx = (playerX - fx * st.followDistance) - body.x;
        float dz = (playerZ - fz * st.followDistance) - body.z;
        const float toSpot = std::sqrt(dx * dx + dz * dz);
        if (toSpot < 1.5f) {
            detail::steer(st, body, toX, toZ, 0.0f, 120.0f, dt, solid);  // stare
        } else {
            withDetour(dx, dz);
            const float speed = st.stalkSpeed * (dist > 25.0f ? 1.6f : 1.0f);
            detail::steer(st, body, dx, dz, speed, 140.0f, dt, solid);
        }
        st.attemptTimer -= dt;
        if (st.attemptTimer <= 0.0f) {
            ++st.attempt;
            if (st.attempt >= st.chosenAttempt) {
                st.phase = Phase::Rush;
                st.timer = 4.5f;
                ++st.rushCount;
                st.lastRushAttempt = st.attempt;
            } else {
                st.phase = Phase::Feint;
                st.timer = brain.range(1.5f, 3.0f);
                st.attemptTimer = brain.range(3.0f, 6.0f);
            }
        }
        break;
    }
    case Phase::Feint:
        detail::steer(st, body, toX, toZ, 0.0f, 120.0f, dt, solid);
        if (st.timer <= 0.0f) st.phase = Phase::Stalk;
        break;
    case Phase::Rush: {
        float dx = toX;
        float dz = toZ;
        withDetour(dx, dz);
        detail::steer(st, body, dx, dz, st.rushSpeed, 420.0f, dt, solid);
        if (dist <= st.stopDistance || st.timer <= 0.0f) {
            st.phase = Phase::Stare;
            st.timer = brain.range(2.0f, 4.0f);
        }
        break;
    }
    case Phase::Stare:
        detail::steer(st, body, toX, toZ, 0.0f, 150.0f, dt, solid);
        if (st.timer <= 0.0f) {
            st.phase = Phase::Retreat;
            st.timer = brain.range(3.0f, 5.0f);
        }
        break;
    case Phase::Retreat: {
        float dx = -toX;
        float dz = -toZ;
        withDetour(dx, dz);
        detail::steer(st, body, dx, dz, st.retreatSpeed, 300.0f, dt, solid);
        if (st.timer <= 0.0f) detail::startStalk(st, brain);
        break;
    }
    case Phase::Wander:
        break;
    }

    // Animation drivers (same as the wander brain).
    const float speed = std::sqrt(body.vx * body.vx + body.vz * body.vz);
    const float wanted = speed > 0.3f ? 1.0f : 0.0f;
    brain.moveBlend += (wanted - brain.moveBlend) * std::min(1.0f, 4.0f * dt);
    brain.walkPhase += speed * dt * 2.2f;
}

}  // namespace veil_dim
