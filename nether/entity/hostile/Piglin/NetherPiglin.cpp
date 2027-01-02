#include "NetherPiglin.hpp"

#include "../../../entities/NetherPose.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace nether {
namespace {

constexpr float WanderSpeed = 1.4f;
constexpr float ChaseSpeed = 4.4f;
constexpr float TurnSpeed = 9.0f;      // radians per second
constexpr float JumpSpeed = 8.5f;
constexpr float EyeHeight = 1.7f;
constexpr float VisionRange = 16.0f;
constexpr float AttackReach = 0.55f;   // gap between the two bodies
constexpr float AngerSeconds = 30.0f;

float hash01(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return static_cast<float>(value & 0x00ffffffU) / 16777216.0f;
}

} // namespace

NetherPiglin::NetherPiglin(Vec3 feet)
    : NetherEntity(feet), chase(VisionRange) {
    entityWidth = 0.6f;
    entityHeight = 1.95f;
    lastPosition = feet;

    // Every Piglin starts looking a different way.
    const std::uint32_t seed =
        static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.x * 13.0f))) * 73856093U
        ^ static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.z * 13.0f))) * 19349663U;
    heading = hash01(seed) * 2.0f * ModelPi - ModelPi;
    idleTimer = 2.0f + hash01(seed + 7U) * 6.0f;
    yawDegrees = heading * 180.0f / ModelPi;
}

void NetherPiglin::turnTowards(float targetHeading, float deltaTime) {
    const float difference = wrapAngle(targetHeading - heading);
    const float maxTurn = TurnSpeed * deltaTime;
    heading = wrapAngle(heading + std::clamp(difference, -maxTurn, maxTurn));
    yawDegrees = heading * 180.0f / ModelPi;
}

bool NetherPiglin::inReach(Vec3 player) const {
    const float gapX = std::max(
        0.0f, std::abs(feetPosition.x - player.x) - (entityWidth + Player::Width) * 0.5f);
    const float gapZ = std::max(
        0.0f, std::abs(feetPosition.z - player.z) - (entityWidth + Player::Width) * 0.5f);
    const float gapY = std::max({
        0.0f,
        player.y - (feetPosition.y + entityHeight),
        feetPosition.y - (player.y + Player::Height)});
    return gapX * gapX + gapZ * gapZ <= AttackReach * AttackReach && gapY <= 0.3f;
}

void NetherPiglin::update(float deltaTime, Vec3 playerPosition) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    lifeTime += deltaTime;
    const float dx = playerPosition.x - feetPosition.x;
    const float dz = playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 0.0001f) turnTowards(std::atan2(dz, dx), deltaTime);
}

bool NetherPiglin::hurt(float damage, Vec3 impulse) {
    if (isDying || hurtTimer > 0.0f || !(damage > 0.0f)) return false;

    currentHealth = std::max(0.0f, currentHealth - damage);
    hurtTimer = HurtDuration;
    knockbackTimer = 0.25f;
    angerTimer = AngerSeconds;
    admireTimer = 0.0f; // PIGLIN_BARTER: a hit ends the deal
    alertPending = true;
    attackTimer = 0.0f;
    hitPending = false;
    velocityVector.x = impulse.x;
    velocityVector.z = impulse.z;
    velocityVector.y = grounded ? std::max(impulse.y, 5.5f) : velocityVector.y;

    if (currentHealth <= 0.0f) {
        isDying = true;
        deathTime = 0.0f;
        events.hurt = true;
        events.death = true;
        queueSound(MobSound::Death);
    } else {
        events.hurt = true;
        queueSound(MobSound::Hurt);
        // Face whoever hit us and start hunting right away.
        if (impulse.x != 0.0f || impulse.z != 0.0f) {
            heading = wrapAngle(std::atan2(-impulse.z, -impulse.x));
            yawDegrees = heading * 180.0f / ModelPi;
        }
    }
    return true;
}

PiglinEvents NetherPiglin::takeEvents() {
    const PiglinEvents result = events;
    events = PiglinEvents{};
    return result;
}

PiglinPose NetherPiglin::pose() const {
    PiglinPose p;
    p.position = feetPosition;
    p.heading = heading;
    p.walkPhase = walkAngle;
    p.walkAmount = walkAmount;
    p.headYaw = headYaw;
    p.headPitch = headPitch;
    p.hurtFlash = hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f;
    p.attackProgress = attackTimer > 0.0f ? attackTimer / AttackDuration : 0.0f;
    p.fall = isDying ? std::min(1.0f, deathTime / 0.6f) : 0.0f;
    p.time = lifeTime;
    p.dying = isDying;
    return p;
}

void NetherPiglin::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);

    lifeTime += dt;
    hurtTimer = std::max(0.0f, hurtTimer - dt);
    attackCooldown = std::max(0.0f, attackCooldown - dt);
    angerTimer = std::max(0.0f, angerTimer - dt);

    // How far it really walked since the last frame drives the stride.
    const float moved = std::sqrt(
        (feetPosition.x - lastPosition.x) * (feetPosition.x - lastPosition.x)
        + (feetPosition.z - lastPosition.z) * (feetPosition.z - lastPosition.z));
    lastPosition = feetPosition;
    const float walked = moved < 1.5f ? moved : 0.0f;   // ignore teleports
    walkAngle += walked * 2.6f;
    walkAmount += (std::min(1.0f, walked / dt / 3.5f) - walkAmount)
        * std::min(1.0f, 8.0f * dt);

    const int stepIndex = static_cast<int>(walkAngle / ModelPi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && walkAmount > 0.2f) {
            events.step = true;
            queueSound(MobSound::Step);
        }
    }

    if (isDying) {
        deathTime += dt;
        Vec3 v = velocityVector;
        const float slow = std::max(0.0f, 1.0f - 6.0f * dt);
        v.x *= slow;
        v.z *= slow;
        velocityVector = v;
        headYaw += (0.0f - headYaw) * std::min(1.0f, 8.0f * dt);
        if (deathTime >= DeathDuration) kill();
        return;
    }

    // Knocked back: let the push play out, no steering.
    if (knockbackTimer > 0.0f) {
        knockbackTimer -= dt;
        Vec3 v = velocityVector;
        const float slow = std::max(0.0f, 1.0f - 5.0f * dt);
        v.x *= slow;
        v.z *= slow;
        velocityVector = v;
        return;
    }

    if (!context.solidAt) {   // no world: nothing to steer by
        update(dt, context.playerPosition);
        return;
    }
    const BlockQuery* liquid = context.liquidAt ? &context.liquidAt : nullptr;
    static const BlockQuery NoLiquid;
    const BlockQuery& liquidRef = liquid ? *liquid : NoLiquid;

    if (admireTimer > 0.0f) { // PIGLIN_BARTER: stand still and look at the ingot
        admireTimer -= dt;
        if (admireTimer <= 0.0f) rewardDue = true;
        velocityVector.x = 0.0f;
        velocityVector.z = 0.0f;
        const float ease = std::min(1.0f, 8.0f * dt);
        headYaw += (0.0f - headYaw) * ease;
        headPitch += (-0.55f - headPitch) * ease;
        attackTimer = 0.0f;
        hitPending = false;
        return;
    }

    // --- decide: hunt the player or wander --------------------------------
    const bool hostile = angerTimer > 0.0f || !context.playerWearsGold;
    Vec3 direction{0.0f, 0.0f, 0.0f};
    bool wantsJump = false;
    bool hunting = false;

    if (alertPending) {   // it was hit: it knows where the player is
        alertPending = false;
        chase.alert(context.playerPosition);
    }
    if (hostile || (chaseActive && keepsHunting())) {
        hunting = chase.update(
            context.solidAt, liquid, feetPosition, EyeHeight,
            context.playerPosition, context.playerEye, dt, direction, wantsJump);
    } else {
        chase.forget();
    }
    if (hunting && !chaseActive) {   // just noticed the player
        events.angry = true;
        queueSound(MobSound::Angry);
    }
    chaseActive = hunting;

    float speed = WanderSpeed;
    if (hunting) {
        speed = ChaseSpeed;
    } else {
        direction = wander.update(dt);
        if (direction.x != 0.0f || direction.z != 0.0f) {
            if (!ai::safeToWalk(context.solidAt, liquidRef, feetPosition, direction, 1.3f)) {
                wander.turnAround();
                direction = {0.0f, 0.0f, 0.0f};
            }
        }
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    Vec3 v = velocityVector;
    v.x = direction.x * speed;
    v.z = direction.z * speed;

    // Jump up a block when the path says so, or when a wall stops us.
    if (moving && grounded && (wantsJump || blockedHorizontally)) {
        v.y = JumpSpeed;
    }
    if (moving && blockedHorizontally && !wantsJump && !hunting) {
        blockedTime += dt;
        if (blockedTime > 0.6f) {
            wander.turnAround();
            blockedTime = 0.0f;
        }
    } else {
        blockedTime = 0.0f;
    }
    velocityVector = v;

    // --- body and head turn ---------------------------------------------------
    const float toPlayerX = context.playerPosition.x - feetPosition.x;
    const float toPlayerZ = context.playerPosition.z - feetPosition.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);

    if (moving) {
        turnTowards(std::atan2(direction.z, direction.x), dt);
    } else if (hunting && playerDistance > 0.01f) {
        turnTowards(std::atan2(toPlayerZ, toPlayerX), dt);
    }

    // The head follows the player when hunting, or when they are close enough
    // to notice and in plain sight; otherwise it settles straight ahead.
    float wantedYaw = 0.0f;
    float wantedPitch = 0.0f;
    const bool watching = hunting
        || (playerDistance < 8.0f
            && ai::canSee(context.solidAt,
                          {feetPosition.x, feetPosition.y + EyeHeight, feetPosition.z},
                          context.playerEye));
    if (watching && playerDistance > 0.01f) {
        wantedYaw = std::clamp(
            wrapAngle(std::atan2(toPlayerZ, toPlayerX) - heading), -1.0f, 1.0f);
        const float dy = context.playerEye.y - (feetPosition.y + EyeHeight);
        wantedPitch = std::clamp(
            std::atan2(dy, std::max(0.5f, playerDistance)), -0.6f, 0.6f);
    }
    const float ease = std::min(1.0f, 8.0f * dt);
    headYaw += (wantedYaw - headYaw) * ease;
    headPitch += (wantedPitch - headPitch) * ease;

    // --- attack -------------------------------------------------------------------
    if (attackTimer > 0.0f) {
        attackTimer = std::max(0.0f, attackTimer - dt);
        // The blow lands in the middle of the swing.
        if (hitPending && attackTimer <= AttackDuration * 0.55f) {
            hitPending = false;
            if (inReach(context.playerPosition) && context.damagePlayer) {
                const float length = std::max(0.001f, playerDistance);
                context.damagePlayer(
                    attackDamage(), Vec3{toPlayerX / length, 0.0f, toPlayerZ / length});
            }
        }
    } else if (hunting && attackCooldown <= 0.0f && inReach(context.playerPosition)) {
        attackTimer = AttackDuration;
        attackCooldown = 1.0f;
        hitPending = true;
        events.angry = true;
        queueSound(MobSound::Angry);
    }

    // Now and then it grunts.
    idleTimer -= dt;
    if (idleTimer <= 0.0f) {
        events.idle = true;
        queueSound(hunting ? MobSound::Angry : MobSound::Idle);
        idleTimer = hunting ? 3.0f + 3.0f * hash01(static_cast<std::uint32_t>(lifeTime * 100.0f))
                            : 6.0f + 8.0f * hash01(static_cast<std::uint32_t>(lifeTime * 100.0f) + 3U);
    }
}

} // namespace nether
