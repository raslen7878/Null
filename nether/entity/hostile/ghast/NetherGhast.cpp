#include "NetherGhast.hpp"

#include "../../../entities/NetherAI.hpp"
#include "../../../entities/NetherEntityPhysics.hpp"
#include "../../../entities/NetherPose.hpp"
#include "../../projectile_fwd.hpp"

#include <algorithm>
#include <cmath>
#include <memory>

namespace nether {
namespace {

constexpr float FlySpeed = 2.6f;
constexpr float TurnSpeed = 2.5f;          // radians per second
constexpr float VisionRange = 64.0f;
constexpr float MinFeetY = 38.0f;          // keeps the body above the lava sea
constexpr float MaxFeetY = 110.0f;
constexpr float FireballSpeed = 9.0f;
constexpr float ChargeSeconds = 1.0f;
constexpr float CooldownSeconds = 2.0f;

} // namespace

NetherGhast::NetherGhast(Vec3 feet) : NetherEntity(feet) {
    entityWidth = Size;
    entityHeight = Size;
    lastPosition = feet;
    heading = ai::randomRange(-ModelPi, ModelPi);
    yawDegrees = heading * 180.0f / ModelPi;
    idleTimer = ai::randomRange(3.0f, 10.0f);
    cooldown = ai::randomRange(1.0f, 3.0f);
}

void NetherGhast::turnTowards(float targetHeading, float deltaTime) {
    const float difference = wrapAngle(targetHeading - heading);
    const float maxTurn = TurnSpeed * deltaTime;
    heading = wrapAngle(heading + std::clamp(difference, -maxTurn, maxTurn));
    yawDegrees = heading * 180.0f / ModelPi;
}

void NetherGhast::update(float deltaTime, Vec3 playerPosition) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    lifeTime += deltaTime;
    const float dx = playerPosition.x - feetPosition.x;
    const float dz = playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 0.0001f) turnTowards(std::atan2(dz, dx), deltaTime);
}

GhastPose NetherGhast::pose() const {
    GhastPose p;
    p.position = feetPosition;
    p.heading = heading;
    p.time = lifeTime;
    p.hurtFlash = hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f;
    p.dying = isDying ? std::min(1.0f, deathTime / DeathDuration) : 0.0f;
    return p;
}

bool NetherGhast::hurt(float damage, Vec3 impulse) {
    if (isDying || hurtTimer > 0.0f || !(damage > 0.0f)) return false;

    currentHealth = std::max(0.0f, currentHealth - damage);
    hurtTimer = HurtDuration;
    chargeTime = 0.0f;                 // a hit spoils the throw
    chargeSoundPlayed = false;
    cooldown = std::max(cooldown, 1.0f);

    // It is big and floaty: it is only nudged.
    velocityVector.x += impulse.x * 0.25f;
    velocityVector.y += impulse.y * 0.1f;
    velocityVector.z += impulse.z * 0.25f;

    if (currentHealth <= 0.0f) {
        isDying = true;
        deathTime = 0.0f;
        queueSound(MobSound::Death);
    } else {
        queueSound(MobSound::Hurt);
    }
    return true;
}

bool NetherGhast::pathClear(const EntityContext& context, Vec3 from, Vec3 to) const {
    const float dx = to.x - from.x;
    const float dy = to.y - from.y;
    const float dz = to.z - from.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    const int steps = std::max(1, static_cast<int>(std::ceil(length)));
    for (int i = 1; i <= steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        const Vec3 at{from.x + dx * t, from.y + dy * t, from.z + dz * t};
        if (NetherEntityPhysics::collidesAt(at, Size, Size, context.solidAt)) return false;
        if (context.liquidAt
            && context.liquidAt(static_cast<int>(std::floor(at.x)),
                                static_cast<int>(std::floor(at.y)),
                                static_cast<int>(std::floor(at.z)))) {
            return false;
        }
    }
    return true;
}

void NetherGhast::pickTarget(const EntityContext& context) {
    hasTarget = false;
    targetTimer = ai::randomRange(3.0f, 7.0f);
    for (int attempt = 0; attempt < 14; ++attempt) {
        Vec3 candidate{feetPosition.x + ai::randomRange(-14.0f, 14.0f),
                       feetPosition.y + ai::randomRange(-5.0f, 5.0f),
                       feetPosition.z + ai::randomRange(-14.0f, 14.0f)};
        candidate.y = std::clamp(candidate.y, MinFeetY, MaxFeetY);
        if (pathClear(context, feetPosition, candidate)) {
            target = candidate;
            hasTarget = true;
            return;
        }
    }
}

void NetherGhast::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);

    lifeTime += dt;
    hurtTimer = std::max(0.0f, hurtTimer - dt);

    if (isDying) {   // it sinks, tentacles flailing, and fades away
        deathTime += dt;
        velocityVector = Vec3{velocityVector.x * std::max(0.0f, 1.0f - 3.0f * dt), -1.5f,
                              velocityVector.z * std::max(0.0f, 1.0f - 3.0f * dt)};
        if (deathTime >= DeathDuration) kill();
        return;
    }

    if (!context.solidAt) {
        update(dt, context.playerPosition);
        return;
    }

    // --- where to drift -----------------------------------------------------------
    targetTimer -= dt;
    const float moved = std::sqrt((feetPosition.x - lastPosition.x) * (feetPosition.x - lastPosition.x)
                                  + (feetPosition.y - lastPosition.y) * (feetPosition.y - lastPosition.y)
                                  + (feetPosition.z - lastPosition.z) * (feetPosition.z - lastPosition.z));
    lastPosition = feetPosition;
    stuckTimer = (hasTarget && moved < 0.2f * dt) ? stuckTimer + dt : 0.0f;

    float toTargetX = 0.0f;
    float toTargetY = 0.0f;
    float toTargetZ = 0.0f;
    float toTarget = 0.0f;
    if (hasTarget) {
        toTargetX = target.x - feetPosition.x;
        toTargetY = target.y - feetPosition.y;
        toTargetZ = target.z - feetPosition.z;
        toTarget = std::sqrt(toTargetX * toTargetX + toTargetY * toTargetY + toTargetZ * toTargetZ);
    }
    if (!hasTarget || targetTimer <= 0.0f || toTarget < 1.5f || stuckTimer > 1.0f) {
        stuckTimer = 0.0f;
        pickTarget(context);
        if (hasTarget) {
            toTargetX = target.x - feetPosition.x;
            toTargetY = target.y - feetPosition.y;
            toTargetZ = target.z - feetPosition.z;
            toTarget = std::sqrt(toTargetX * toTargetX + toTargetY * toTargetY + toTargetZ * toTargetZ);
        }
    }

    Vec3 wanted{0.0f, 0.0f, 0.0f};
    if (hasTarget && toTarget > 0.01f) {
        const float speed = FlySpeed * std::min(1.0f, toTarget / 3.0f);   // eases in
        wanted = Vec3{toTargetX / toTarget * speed, toTargetY / toTarget * speed,
                      toTargetZ / toTarget * speed};
    }
    const float follow = std::min(1.0f, 1.5f * dt);
    velocityVector.x += (wanted.x - velocityVector.x) * follow;
    velocityVector.y += (wanted.y - velocityVector.y) * follow;
    velocityVector.z += (wanted.z - velocityVector.z) * follow;

    // --- the player: look, charge, throw ----------------------------------------------
    const Vec3 mouth = center();
    const float toPlayerX = context.playerEye.x - mouth.x;
    const float toPlayerY = context.playerEye.y - mouth.y;
    const float toPlayerZ = context.playerEye.z - mouth.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerY * toPlayerY
                                           + toPlayerZ * toPlayerZ);
    const bool sees = playerDistance < VisionRange
        && ai::canSee(context.solidAt, mouth, context.playerEye);

    if (sees) {
        turnTowards(std::atan2(toPlayerZ, toPlayerX), dt);
        if (!sawPlayer) queueSound(MobSound::Angry);

        if (cooldown > 0.0f) {
            cooldown -= dt;
        } else {
            chargeTime += dt;
            if (!chargeSoundPlayed && chargeTime >= 0.5f) {
                chargeSoundPlayed = true;
                queueSound(MobSound::Charge);
            }
            if (chargeTime >= ChargeSeconds) {
                chargeTime = 0.0f;
                chargeSoundPlayed = false;
                cooldown = CooldownSeconds;
                if (context.spawn && playerDistance > 0.01f) {
                    const float dx = toPlayerX / playerDistance;
                    const float dy = toPlayerY / playerDistance;
                    const float dz = toPlayerZ / playerDistance;
                    // Starts just outside the body, in front of it.
                    const Vec3 start{mouth.x + dx * 3.2f, mouth.y + dy * 3.2f - 0.5f,
                                     mouth.z + dz * 3.2f};
                    context.spawn(makeGhastFireball(
                        start, Vec3{dx * FireballSpeed, dy * FireballSpeed, dz * FireballSpeed}));
                    queueSound(MobSound::Attack);
                }
            }
        }
    } else {
        chargeTime = std::max(0.0f, chargeTime - 2.0f * dt);
        if (chargeTime <= 0.0f) chargeSoundPlayed = false;
        const float flat = std::sqrt(velocityVector.x * velocityVector.x
                                     + velocityVector.z * velocityVector.z);
        if (flat > 0.3f) turnTowards(std::atan2(velocityVector.z, velocityVector.x), dt);
    }
    sawPlayer = sees;

    // --- now and then it moans ---------------------------------------------------------
    idleTimer -= dt;
    if (idleTimer <= 0.0f) {
        queueSound(MobSound::Idle);
        idleTimer = ai::randomRange(8.0f, 16.0f);
    }
}

} // namespace nether
