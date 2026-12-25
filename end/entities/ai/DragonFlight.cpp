#include "DragonFlight.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

float approachValue(float value, float target, float maxStep) {
    if (value < target) return std::min(value + maxStep, target);
    return std::max(value - maxStep, target);
}

float distance2D(Vec3 a, Vec3 b) {
    return std::sqrt((a.x - b.x) * (a.x - b.x) + (a.z - b.z) * (a.z - b.z));
}

float distance3D(Vec3 a, Vec3 b) {
    return std::sqrt((a.x - b.x) * (a.x - b.x) + (a.y - b.y) * (a.y - b.y)
                     + (a.z - b.z) * (a.z - b.z));
}

constexpr float RingRadiusMean = 50.0f;
constexpr float RingAltitudeMean = 92.0f;

}

DragonFlight::DragonFlight(std::uint64_t seed)
    : random(static_cast<std::uint32_t>(seed ^ (seed >> 32U))) {
    chargeTimer = uniform(14.0f, 24.0f);
}

float DragonFlight::uniform(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(random);
}

void DragonFlight::enter(DragonPhase phase) {
    currentPhase = phase;
    phaseTime = 0.0f;
    passedTarget = false;
    fired = false;
}

void DragonFlight::requestLanding() {
    if (currentPhase == DragonPhase::Dying) return;
    landingCooldown = 0.0f;
    enter(DragonPhase::Landing);
}

void DragonFlight::beginDying() {
    if (currentPhase == DragonPhase::Dying) return;
    enter(DragonPhase::Dying);
    dyingElapsed = 0.0f;
    animating = false;
}

// Turn towards the target at a limited rate, hold a speed, climb or dive.
void DragonFlight::steer(DragonBody& body, Vec3 target, float deltaTime, float targetSpeed,
                         float turnRate, float climbRate) const {
    const float dx = target.x - body.position.x;
    const float dz = target.z - body.position.z;
    float turn = 0.0f;
    if (dx * dx + dz * dz > 0.01f) {
        const float difference = wrapAngle(std::atan2(dz, dx) - body.yaw);
        turn = std::clamp(difference, -turnRate * deltaTime, turnRate * deltaTime);
        body.yaw = wrapAngle(body.yaw + turn);
    }
    const float rollTarget = std::clamp(-turn / std::max(deltaTime, 0.0001f) * 0.35f, -0.6f, 0.6f);
    body.roll += (rollTarget - body.roll) * std::min(1.0f, 3.0f * deltaTime);

    body.speed = approachValue(body.speed, targetSpeed, 8.0f * deltaTime);
    body.position.x += std::cos(body.yaw) * body.speed * deltaTime;
    body.position.z += std::sin(body.yaw) * body.speed * deltaTime;

    const float wantedClimb = std::clamp((target.y - body.position.y) * 0.9f, -climbRate, climbRate);
    body.verticalSpeed += (wantedClimb - body.verticalSpeed) * std::min(1.0f, 2.5f * deltaTime);
    body.position.y += body.verticalSpeed * deltaTime;
    const float wantedPitch = std::atan2(body.verticalSpeed, std::max(body.speed, 1.0f));
    body.pitch += (wantedPitch - body.pitch) * std::min(1.0f, 4.0f * deltaTime);
}

void DragonFlight::update(DragonBody& body, float deltaTime, const EntityContext& context) {
    totalTime += deltaTime;
    phaseTime += deltaTime;
    landingCooldown = std::max(0.0f, landingCooldown - deltaTime);

    switch (currentPhase) {
    case DragonPhase::Circling: {
        const Vec3 centre = context.islandCentre;
        const float angle = std::atan2(body.position.z - centre.z, body.position.x - centre.x);
        const float radius = RingRadiusMean + 10.0f * std::sin(totalTime * 0.15f);
        const float altitude = RingAltitudeMean + 10.0f * std::sin(totalTime * 0.23f);
        const Vec3 target{centre.x + radius * std::cos(angle + 0.6f), altitude,
                          centre.z + radius * std::sin(angle + 0.6f)};
        steer(body, target, deltaTime, 16.0f, 1.1f, 6.0f);
        chargeTimer -= deltaTime;
        if (context.crystalPositions.empty() && landingCooldown <= 0.0f && phaseTime > 8.0f) {
            enter(DragonPhase::Landing);
        } else if (chargeTimer <= 0.0f && distance2D(context.playerPosition, centre) < 140.0f) {
            // Half the attacks are dives, half are fireball runs.
            enter(uniform(0.0f, 1.0f) < 0.5f ? DragonPhase::Charging : DragonPhase::Strafing);
        }
        break;
    }
    case DragonPhase::Charging: {
        const Vec3 target{context.playerPosition.x, context.playerPosition.y + 0.5f,
                          context.playerPosition.z};
        steer(body, target, deltaTime, 26.0f, 2.6f, 16.0f);
        const float distance = distance3D(body.position, target);
        if (distance < 8.0f) passedTarget = true;
        if ((passedTarget && distance > 20.0f) || phaseTime > 9.0f) {
            chargeTimer = uniform(14.0f, 24.0f);
            enter(DragonPhase::Circling);
        }
        break;
    }
    case DragonPhase::Strafing: {
        // Fly at the player high up and shoot once while facing them.
        const Vec3 target{context.playerPosition.x, 88.0f, context.playerPosition.z};
        steer(body, target, deltaTime, 20.0f, 1.8f, 8.0f);
        const float distance = distance2D(body.position, target);
        const float bearing = wrapAngle(std::atan2(context.playerPosition.z - body.position.z,
                                                   context.playerPosition.x - body.position.x)
                                        - body.yaw);
        if (!fired && phaseTime > 1.0f && distance < 75.0f && distance > 25.0f
            && std::fabs(bearing) < 0.5f) {
            fired = true;
            fireRequested = true;
        }
        if (distance < 12.0f) passedTarget = true;
        if ((fired && passedTarget) || phaseTime > 12.0f) {
            chargeTimer = uniform(14.0f, 24.0f);
            enter(DragonPhase::Circling);
        }
        break;
    }
    case DragonPhase::Landing: {
        const Vec3 perch = context.perchPoint;
        const float horizontal = distance2D(body.position, perch);
        const Vec3 target{perch.x, perch.y + 0.3f * horizontal, perch.z};
        steer(body, target, deltaTime, std::clamp(horizontal * 0.8f, 3.0f, 14.0f), 1.8f, 8.0f);
        if (horizontal < 3.0f && std::fabs(body.position.y - perch.y) < 2.0f) {
            enter(DragonPhase::Perched);
        } else if (phaseTime > 45.0f) {
            landingCooldown = 20.0f;
            enter(DragonPhase::TakingOff);
        }
        break;
    }
    case DragonPhase::Perched: {
        const Vec3 perch = context.perchPoint;
        body.speed = approachValue(body.speed, 0.0f, 6.0f * deltaTime);
        body.verticalSpeed = 0.0f;
        body.position.y = approachValue(body.position.y, perch.y, 2.0f * deltaTime);
        const float difference = wrapAngle(
            std::atan2(context.playerPosition.z - body.position.z,
                       context.playerPosition.x - body.position.x) - body.yaw);
        body.yaw = wrapAngle(body.yaw + std::clamp(difference, -0.8f * deltaTime, 0.8f * deltaTime));
        body.pitch += (0.0f - body.pitch) * std::min(1.0f, 4.0f * deltaTime);
        body.roll += (0.0f - body.roll) * std::min(1.0f, 4.0f * deltaTime);
        if (phaseTime > 14.0f) {
            landingCooldown = 35.0f;
            enter(DragonPhase::TakingOff);
        }
        break;
    }
    case DragonPhase::TakingOff: {
        const Vec3 target{body.position.x + std::cos(body.yaw) * 40.0f, 96.0f,
                          body.position.z + std::sin(body.yaw) * 40.0f};
        steer(body, target, deltaTime, 14.0f, 1.0f, 10.0f);
        if (body.position.y > 85.0f) {
            chargeTimer = uniform(14.0f, 24.0f);
            enter(DragonPhase::Circling);
        }
        break;
    }
    case DragonPhase::Dying: {
        // It stays exactly where it died while it breaks apart: no flying, no
        // rising, no spinning (only the dissolve and the light rays play).
        animating = true;
        dyingElapsed += deltaTime;
        body.speed = 0.0f;
        body.verticalSpeed = 0.0f;
        break;
    }
    }
}

}
