#include "EndermanBrain.hpp"

#include "Pose.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

constexpr float WalkSpeed = 1.6f;
constexpr float ChaseSpeed = 6.0f;
constexpr float StareTime = 0.6f;
constexpr float HeadHeight = 2.55f;

}

EndermanBrain::EndermanBrain(std::uint64_t seed)
    : random(static_cast<std::uint32_t>(seed ^ (seed >> 32U))) {
    heading = uniform(0.0f, 2.0f * Pi);
    wanderTimer = uniform(0.5f, 3.0f);
    idleTimer = uniform(4.0f, 12.0f);
}

float EndermanBrain::uniform(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(random);
}

void EndermanBrain::enter(EndermanState state) {
    currentState = state;
    stateTime = 0.0f;
}

bool EndermanBrain::takeTeleport(Vec3& from, Vec3& to) {
    if (!teleportEvent) return false;
    teleportEvent = false;
    from = teleportFrom;
    to = teleportTo;
    return true;
}

bool EndermanBrain::isStaredAt(Vec3 eye, Vec3 look, Vec3 head, const SolidQuery& isSolid) {
    const float dx = head.x - eye.x;
    const float dy = head.y - eye.y;
    const float dz = head.z - eye.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (distance < 0.5f || distance > 64.0f) return false;
    const float lookLength = std::sqrt(look.x * look.x + look.y * look.y + look.z * look.z);
    if (lookLength < 0.0001f) return false;
    const float alignment = (look.x * dx + look.y * dy + look.z * dz) / (lookLength * distance);
    if (alignment <= 1.0f - 0.025f / distance) return false;
    // Line of sight: no solid block between the eyes and the head.
    if (!isSolid) return true;
    const int steps = std::max(1, static_cast<int>(distance / 0.5f));
    for (int i = 1; i < steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        if (isSolid(static_cast<int>(std::floor(eye.x + dx * t)),
                    static_cast<int>(std::floor(eye.y + dy * t)),
                    static_cast<int>(std::floor(eye.z + dz * t)))) {
            return false;
        }
    }
    return true;
}

bool EndermanBrain::groundAhead(const WalkBody& body, float dirX, float dirZ,
                                const SolidQuery& isSolid) const {
    const int x = static_cast<int>(std::floor(body.position.x + dirX * 0.9f));
    const int z = static_cast<int>(std::floor(body.position.z + dirZ * 0.9f));
    const int y = static_cast<int>(std::floor(body.position.y + 0.01f));
    // Something to stand on one or two blocks down, or a one-block step up.
    return isSolid(x, y - 1, z) || isSolid(x, y - 2, z) || isSolid(x, y, z);
}

void EndermanBrain::face(WalkBody& body, float targetYaw, float rate, float deltaTime) const {
    const float difference = wrapAngle(targetYaw - body.yaw);
    body.yaw = wrapAngle(body.yaw + std::clamp(difference, -rate * deltaTime, rate * deltaTime));
}

bool EndermanBrain::teleportNear(WalkBody& body, Vec3 around, float minRadius, float maxRadius,
                                 const EntityContext& context) {
    if (!context.isSolid) return false;
    for (int attempt = 0; attempt < 16; ++attempt) {
        const float angle = uniform(0.0f, 2.0f * Pi);
        const float radius = uniform(minRadius, maxRadius);
        const int x = static_cast<int>(std::floor(around.x + std::cos(angle) * radius));
        const int z = static_cast<int>(std::floor(around.z + std::sin(angle) * radius));
        const int top = std::min(115, static_cast<int>(around.y) + 12);
        const int bottom = std::max(2, static_cast<int>(around.y) - 14);
        const float y = findStandingY(x, z, top, bottom, body.width, body.height, context.isSolid);
        if (y < 0.0f) continue;
        teleportFrom = body.position;
        body.position = Vec3{static_cast<float>(x) + 0.5f, y, static_cast<float>(z) + 0.5f};
        body.verticalVelocity = 0.0f;
        teleportTo = body.position;
        teleportEvent = true;
        return true;
    }
    return false;
}

void EndermanBrain::update(WalkBody& body, float deltaTime, const EntityContext& context) {
    if (currentState == EndermanState::Dying || !std::isfinite(deltaTime) || deltaTime <= 0.0f) {
        return;
    }
    const float dt = std::min(deltaTime, 0.05f);
    stateTime += dt;
    const SolidQuery& solid = context.isSolid;

    const float toPlayerX = context.playerPosition.x - body.position.x;
    const float toPlayerZ = context.playerPosition.z - body.position.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);
    const float playerYaw = std::atan2(toPlayerZ, toPlayerX);

    // Fell off the island: back onto it.
    if (body.position.y < -10.0f) {
        teleportNear(body, context.islandCentre, 4.0f, 30.0f, context);
        if (body.position.y < -10.0f) return;
    }

    if (hurtPending) {
        hurtPending = false;
        if (currentState != EndermanState::Angry) {
            enter(EndermanState::Angry);
            screamTimer = 0.0f;
            teleportTimer = uniform(3.0f, 6.0f);
        }
        if (uniform(0.0f, 1.0f) < 0.5f) {
            teleportNear(body, body.position, 6.0f, 16.0f, context);
        }
    }

    switch (currentState) {
    case EndermanState::Wandering: {
        idleTimer -= dt;
        if (idleTimer <= 0.0f) {
            idleTimer = uniform(8.0f, 18.0f);
            idleEvent = true;
        }
        wanderTimer -= dt;
        if (wanderTimer <= 0.0f) {
            wanderTimer = uniform(3.0f, 7.0f);
            walking = uniform(0.0f, 1.0f) < 0.65f;
            heading = uniform(0.0f, 2.0f * Pi);
        }
        float dx = 0.0f;
        float dz = 0.0f;
        if (walking) {
            face(body, heading, 3.0f, dt);
            const float stepX = std::cos(body.yaw);
            const float stepZ = std::sin(body.yaw);
            if (solid && !groundAhead(body, stepX, stepZ, solid)) {
                heading = wrapAngle(body.yaw + Pi);   // the island ends there: turn round
            } else {
                dx = stepX * WalkSpeed * dt;
                dz = stepZ * WalkSpeed * dt;
            }
        }
        walkAndFall(body, dx, dz, dt, solid);
        const Vec3 head{body.position.x, body.position.y + HeadHeight, body.position.z};
        if (solid && isStaredAt(context.playerEye, context.playerLook, head, solid)) {
            stareEvent = true;
            enter(EndermanState::Staring);
        }
        break;
    }
    case EndermanState::Staring: {
        face(body, playerYaw, 8.0f, dt);
        walkAndFall(body, 0.0f, 0.0f, dt, solid);
        if (stateTime >= StareTime) {
            enter(EndermanState::Angry);
            screamTimer = 0.0f;
            teleportTimer = uniform(3.0f, 6.0f);
            stuckTime = 0.0f;
            farTime = 0.0f;
        }
        break;
    }
    case EndermanState::Angry: {
        face(body, playerYaw, 6.0f, dt);
        screamTimer -= dt;
        if (screamTimer <= 0.0f) {
            screamTimer = uniform(3.0f, 5.0f);
            screamEvent = true;
        }
        float dx = 0.0f;
        float dz = 0.0f;
        if (playerDistance > 2.0f) {
            dx = std::cos(body.yaw) * ChaseSpeed * dt;
            dz = std::sin(body.yaw) * ChaseSpeed * dt;
            if (solid && !groundAhead(body, std::cos(body.yaw), std::sin(body.yaw), solid)) {
                dx = 0.0f;
                dz = 0.0f;
            }
        }
        const float wanted = std::sqrt(dx * dx + dz * dz);
        const float walked = walkAndFall(body, dx, dz, dt, solid);
        // Blocked for a while: jump to the player's side instead.
        if (wanted > 0.0f || playerDistance > 3.0f) {
            stuckTime = walked < wanted * 0.3f ? stuckTime + dt : 0.0f;
        }
        teleportTimer -= dt;
        if (teleportTimer <= 0.0f || stuckTime > 1.2f) {
            teleportTimer = uniform(3.0f, 6.0f);
            if (playerDistance > 4.0f && teleportNear(body, context.playerPosition, 4.0f, 8.0f, context)) {
                stuckTime = 0.0f;
            }
        }
        farTime = playerDistance > 80.0f ? farTime + dt : 0.0f;
        if (farTime > 8.0f) enter(EndermanState::Wandering);
        break;
    }
    case EndermanState::Dying:
        break;
    }
}

}
