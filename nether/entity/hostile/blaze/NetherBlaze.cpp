#include "NetherBlaze.hpp"

#include "../../../entities/NetherAI.hpp"
#include "../../../entities/NetherEntityPhysics.hpp"
#include "../../../entities/NetherPose.hpp"
#include "../../projectile_fwd.hpp"

#include <algorithm>
#include <cmath>
#include <memory>

namespace nether {
namespace {

constexpr float WanderSpeed = 2.6f;
constexpr float ChaseSpeed = 4.2f;
constexpr float TurnSpeed = 4.0f;          // radians per second
constexpr float VisionRange = 32.0f;
constexpr float ShootRange = 24.0f;
constexpr float MinFeetY = 36.0f;          // keeps it above the lava sea
constexpr float MaxFeetY = 110.0f;
constexpr float HoverAbove = 1.2f;         // blocks above the player's eyes
constexpr float FireballSpeed = 11.0f;
constexpr float FireballSize = 0.5f;       // NetherBlazeFireball::Size
constexpr float WindUpSeconds = 0.6f;      // it heats up before a burst
constexpr float FleeSeconds = 1.2f;        // it backs off after a hit

} // namespace

NetherBlaze::NetherBlaze(Vec3 feet) : NetherEntity(feet) {
    entityWidth = Width;
    entityHeight = Height;
    lastPosition = feet;
    heading = ai::randomRange(-ModelPi, ModelPi);
    yawDegrees = heading * 180.0f / ModelPi;
    idleTimer = ai::randomRange(3.0f, 8.0f);
    cooldown = ai::randomRange(1.0f, 3.0f);
}

Vec3 NetherBlaze::aimPoint(Vec3 from, Vec3 playerEye, Vec3 playerVelocity,
                           float projectileSpeed) {
    const float dx = playerEye.x - from.x;
    const float dy = playerEye.y - from.y;
    const float dz = playerEye.z - from.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const float flightTime = projectileSpeed > 0.0f ? distance / projectileSpeed : 0.0f;
    const float lead = std::min(0.8f, flightTime) * 0.8f;
    // Less up and down: jumping is hard to predict.
    return Vec3{playerEye.x + playerVelocity.x * lead,
                playerEye.y + playerVelocity.y * lead * 0.5f,
                playerEye.z + playerVelocity.z * lead};
}

void NetherBlaze::turnTowards(float targetHeading, float deltaTime) {
    const float difference = wrapAngle(targetHeading - heading);
    const float maxTurn = TurnSpeed * deltaTime;
    heading = wrapAngle(heading + std::clamp(difference, -maxTurn, maxTurn));
    yawDegrees = heading * 180.0f / ModelPi;
}

void NetherBlaze::update(float deltaTime, Vec3 playerPosition) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    lifeTime += deltaTime;
    spinTime += deltaTime;
    const float dx = playerPosition.x - feetPosition.x;
    const float dz = playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 0.0001f) turnTowards(std::atan2(dz, dx), deltaTime);
}

BlazePose NetherBlaze::pose() const {
    BlazePose p;
    p.position = feetPosition;
    p.heading = heading;
    p.time = lifeTime;
    p.spin = spinTime;
    p.hurtFlash = hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f;
    p.dying = isDying ? std::min(1.0f, deathTime / DeathDuration) : 0.0f;
    p.charge = heat;
    return p;
}

bool NetherBlaze::hurt(float damage, Vec3 impulse) {
    if (isDying || hurtTimer > 0.0f || !(damage > 0.0f)) return false;

    currentHealth = std::max(0.0f, currentHealth - damage);
    hurtTimer = HurtDuration;

    velocityVector.x += impulse.x * 0.5f;
    velocityVector.y += impulse.y * 0.3f;
    velocityVector.z += impulse.z * 0.5f;

    // A hit spoils the burst: it backs off, turning the other way round the player.
    windUp = 0.0f;
    burstShotsLeft = 0;
    cooldown = std::max(cooldown, 1.5f);
    fleeTimer = FleeSeconds;
    orbitDirection = -orbitDirection;

    if (currentHealth <= 0.0f) {
        isDying = true;
        deathTime = 0.0f;
        queueSound(MobSound::Death);
    } else {
        queueSound(MobSound::Hurt);
    }
    return true;
}

bool NetherBlaze::pathClear(const EntityContext& context, Vec3 from, Vec3 to) const {
    const float dx = to.x - from.x;
    const float dy = to.y - from.y;
    const float dz = to.z - from.z;
    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
    const int steps = std::max(1, static_cast<int>(std::ceil(length)));
    for (int i = 1; i <= steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        const Vec3 at{from.x + dx * t, from.y + dy * t, from.z + dz * t};
        if (NetherEntityPhysics::collidesAt(at, Width, Height, context.solidAt)) return false;
        if (context.liquidAt) {
            const int x = static_cast<int>(std::floor(at.x));
            const int z = static_cast<int>(std::floor(at.z));
            if (context.liquidAt(x, static_cast<int>(std::floor(at.y)), z)
                || context.liquidAt(x, static_cast<int>(std::floor(at.y + 1.0f)), z)) {
                return false;
            }
        }
    }
    return true;
}

void NetherBlaze::pickTarget(const EntityContext& context) {
    hasTarget = false;
    targetTimer = ai::randomRange(2.0f, 5.0f);
    for (int attempt = 0; attempt < 14; ++attempt) {
        Vec3 candidate{feetPosition.x + ai::randomRange(-10.0f, 10.0f),
                       feetPosition.y + ai::randomRange(-4.0f, 4.0f),
                       feetPosition.z + ai::randomRange(-10.0f, 10.0f)};
        candidate.y = std::clamp(candidate.y, MinFeetY, MaxFeetY);
        if (pathClear(context, feetPosition, candidate)) {
            target = candidate;
            hasTarget = true;
            return;
        }
    }
}

void NetherBlaze::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);

    lifeTime += dt;
    hurtTimer = std::max(0.0f, hurtTimer - dt);
    fleeTimer = std::max(0.0f, fleeTimer - dt);
    flipCooldown = std::max(0.0f, flipCooldown - dt);

    // The rods orbit faster while it is hot, and keep their phase doing so.
    spinTime += dt * (1.0f + 2.5f * heat);
    const float heatTarget = (windUp > 0.0f || burstShotsLeft > 0) ? 1.0f : 0.0f;
    heat += std::clamp(heatTarget - heat, -1.5f * dt, 2.5f * dt);

    if (isDying) {   // it sinks, its rods drifting apart, and fades away
        deathTime += dt;
        const float slow = std::max(0.0f, 1.0f - 3.0f * dt);
        velocityVector = Vec3{velocityVector.x * slow, -1.8f, velocityVector.z * slow};
        if (deathTime >= DeathDuration) kill();
        return;
    }

    if (!context.solidAt) {
        update(dt, context.playerPosition);
        return;
    }

    // --- how the player moves (to aim ahead of them) --------------------------------------
    if (havePlayerSample) {
        const Vec3 raw{(context.playerPosition.x - lastPlayerPosition.x) / rawDelta,
                       (context.playerPosition.y - lastPlayerPosition.y) / rawDelta,
                       (context.playerPosition.z - lastPlayerPosition.z) / rawDelta};
        playerVelocity.x += (raw.x - playerVelocity.x) * 0.25f;
        playerVelocity.y += (raw.y - playerVelocity.y) * 0.25f;
        playerVelocity.z += (raw.z - playerVelocity.z) * 0.25f;
        const float known = std::sqrt(playerVelocity.x * playerVelocity.x
                                      + playerVelocity.y * playerVelocity.y
                                      + playerVelocity.z * playerVelocity.z);
        if (known > 10.0f) {   // a teleport or a fall: do not trust it
            playerVelocity.x *= 10.0f / known;
            playerVelocity.y *= 10.0f / known;
            playerVelocity.z *= 10.0f / known;
        }
    }
    lastPlayerPosition = context.playerPosition;
    havePlayerSample = true;

    // --- the player ---------------------------------------------------------------------
    const Vec3 mouth = center();
    const float toPlayerX = context.playerEye.x - mouth.x;
    const float toPlayerY = context.playerEye.y - mouth.y;
    const float toPlayerZ = context.playerEye.z - mouth.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerY * toPlayerY
                                           + toPlayerZ * toPlayerZ);
    const bool sees = playerDistance < VisionRange
        && ai::canSee(context.solidAt, mouth, context.playerEye);

    Vec3 goal = feetPosition;
    bool hasGoal = false;
    float speed = WanderSpeed;
    const bool angry = enraged();

    if (sees) {
        if (!sawPlayer) {
            // Start circling from where it is now, seen from the player.
            orbitAngle = std::atan2(-toPlayerZ, -toPlayerX);
            orbitDirection = ai::randomRange(0.0f, 1.0f) < 0.5f ? -1.0f : 1.0f;
            orbitSpeed = ai::randomRange(0.35f, 0.7f);
            orbitRadius = ai::randomRange(5.5f, 8.5f);
            orbitTimer = ai::randomRange(3.0f, 6.0f);
        }
        turnTowards(std::atan2(toPlayerZ, toPlayerX), dt);

        // A steady orbit; now and then it changes direction, speed and distance.
        orbitTimer -= dt;
        if (orbitTimer <= 0.0f) {
            orbitTimer = ai::randomRange(3.0f, 6.0f);
            if (ai::randomRange(0.0f, 1.0f) < 0.5f) orbitDirection = -orbitDirection;
            orbitSpeed = ai::randomRange(0.35f, 0.7f);
            orbitRadius = ai::randomRange(5.5f, 8.5f);
        }
        orbitAngle = wrapAngle(orbitAngle + orbitDirection * orbitSpeed * (angry ? 1.4f : 1.0f) * dt);

        const bool fleeing = fleeTimer > 0.0f;
        const float radius = orbitRadius + (fleeing ? 4.0f : 0.0f);
        const float height = std::clamp(
            context.playerEye.y + HoverAbove + (fleeing ? 2.0f : 0.0f) + 0.6f * std::sin(lifeTime * 1.3f),
            MinFeetY, MaxFeetY);
        // A free spot on the circle, a little ahead or behind the ideal one.
        const float offsets[5] = {0.0f, 0.5f, -0.5f, 1.0f, -1.0f};
        for (const float offset : offsets) {
            const Vec3 candidate{context.playerPosition.x + std::cos(orbitAngle + offset) * radius,
                                 height,
                                 context.playerPosition.z + std::sin(orbitAngle + offset) * radius};
            if (pathClear(context, feetPosition, candidate)) {
                goal = candidate;
                hasGoal = true;
                break;
            }
        }
        if (!hasGoal) {
            // Boxed in: climb a little and circle the other way round.
            const Vec3 up{feetPosition.x, feetPosition.y + 2.0f, feetPosition.z};
            if (feetPosition.y + 2.0f <= MaxFeetY && pathClear(context, feetPosition, up)) {
                goal = up;
                hasGoal = true;
            }
            if (flipCooldown <= 0.0f) {
                orbitDirection = -orbitDirection;
                flipCooldown = 1.0f;
            }
        }
        speed = (fleeing ? ChaseSpeed * 1.4f : ChaseSpeed) * (angry ? 1.15f : 1.0f);
        hasTarget = false;

        // --- heat up, then a burst of fireballs aimed ahead of the player ----------------
        const int shots = angry ? 5 : 3;
        const float interval = angry ? 0.25f : 0.35f;
        if (burstShotsLeft > 0) {
            shotTimer -= dt;
            if (shotTimer <= 0.0f) {
                shotTimer = interval;
                --burstShotsLeft;
                if (burstShotsLeft == 0) {
                    cooldown = angry ? ai::randomRange(2.2f, 3.5f) : ai::randomRange(3.5f, 5.5f);
                }
                if (context.spawn && playerDistance > 0.01f) {
                    // Where the player will be when the ball gets there.
                    const Vec3 aim = aimPoint(mouth, context.playerEye, playerVelocity, FireballSpeed);
                    float dx = aim.x - mouth.x + ai::randomRange(-0.3f, 0.3f);
                    float dy = aim.y - mouth.y + ai::randomRange(-0.3f, 0.3f);
                    float dz = aim.z - mouth.z + ai::randomRange(-0.3f, 0.3f);
                    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
                    if (length > 0.01f) {
                        dx /= length;
                        dy /= length;
                        dz /= length;
                        // Starts just in front of the body; feet = bottom of the small ball.
                        const Vec3 start{mouth.x + dx * 0.9f,
                                         mouth.y + dy * 0.9f - FireballSize * 0.5f,
                                         mouth.z + dz * 0.9f};
                        context.spawn(makeBlazeFireball(
                            start, Vec3{dx * FireballSpeed, dy * FireballSpeed, dz * FireballSpeed}));
                        queueSound(MobSound::Attack);
                    }
                }
            }
        } else if (windUp > 0.0f) {
            windUp -= dt;
            if (windUp <= 0.0f) {
                windUp = 0.0f;
                burstShotsLeft = shots;
                shotTimer = 0.0f;
            }
        } else {
            cooldown -= dt;
            if (cooldown <= 0.0f && playerDistance < ShootRange && !fleeing) {
                windUp = WindUpSeconds;
            }
        }
    } else {
        // Drift about the fortress.
        windUp = 0.0f;
        burstShotsLeft = 0;
        cooldown = std::max(cooldown, 1.0f);

        targetTimer -= dt;
        const float moved = std::sqrt((feetPosition.x - lastPosition.x) * (feetPosition.x - lastPosition.x)
                                      + (feetPosition.y - lastPosition.y) * (feetPosition.y - lastPosition.y)
                                      + (feetPosition.z - lastPosition.z) * (feetPosition.z - lastPosition.z));
        lastPosition = feetPosition;
        stuckTimer = (hasTarget && moved < 0.2f * dt) ? stuckTimer + dt : 0.0f;

        float distanceToTarget = 0.0f;
        if (hasTarget) {
            const float tx = target.x - feetPosition.x;
            const float ty = target.y - feetPosition.y;
            const float tz = target.z - feetPosition.z;
            distanceToTarget = std::sqrt(tx * tx + ty * ty + tz * tz);
        }
        if (!hasTarget || targetTimer <= 0.0f || distanceToTarget < 1.0f || stuckTimer > 1.0f) {
            stuckTimer = 0.0f;
            pickTarget(context);
        }
        if (hasTarget) {
            goal = target;
            hasGoal = true;
        }
        const float flat = std::sqrt(velocityVector.x * velocityVector.x
                                     + velocityVector.z * velocityVector.z);
        if (flat > 0.3f) turnTowards(std::atan2(velocityVector.z, velocityVector.x), dt);
    }
    sawPlayer = sees;

    // --- fly --------------------------------------------------------------------------------
    Vec3 wanted{0.0f, 0.0f, 0.0f};
    if (hasGoal) {
        const float gx = goal.x - feetPosition.x;
        const float gy = goal.y - feetPosition.y;
        const float gz = goal.z - feetPosition.z;
        const float distance = std::sqrt(gx * gx + gy * gy + gz * gz);
        if (distance > 0.01f) {
            // Far behind a running player: it hurries (up to twice as fast).
            if (sees) speed *= 1.0f + std::clamp((distance - 4.0f) / 8.0f, 0.0f, 1.0f);
            const float eased = speed * std::min(1.0f, distance / 2.0f);
            wanted = Vec3{gx / distance * eased, gy / distance * eased, gz / distance * eased};
        }
    }
    const float follow = std::min(1.0f, 2.5f * dt);
    velocityVector.x += (wanted.x - velocityVector.x) * follow;
    velocityVector.y += (wanted.y - velocityVector.y) * follow;
    velocityVector.z += (wanted.z - velocityVector.z) * follow;

    // --- now and then it breathes -------------------------------------------------------------
    idleTimer -= dt;
    if (idleTimer <= 0.0f) {
        queueSound(MobSound::Idle);
        idleTimer = ai::randomRange(5.0f, 12.0f);
    }
}

} // namespace nether
