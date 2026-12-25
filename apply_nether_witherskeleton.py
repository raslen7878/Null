#!/usr/bin/env python3
"""Nether Wither Skeleton: a tall skeleton that hunts you through the Nether Fortress.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_blaze.py (apply_nether_blaze_improve.py may be applied before or after):

    python3 apply_nether_witherskeleton.py            # apply
    python3 apply_nether_witherskeleton.py --restore  # undo, using the .before_nether_witherskeleton backups

THE MOB
  2.4 blocks tall (a skeleton at 1.2x size), 0.7 wide, 20 health. It wanders the fortress; when it
  sees you (16-18 blocks, line of sight) or hears you close by, it hunts you along an A* path
  (same brain as the Piglin: jumps up one block, never walks off a ledge, never into lava), raises
  its arms and chops at you: 8 damage per hit about every 1.2 s, within reach. A hit knocks it back
  and it turns on whoever hit it. The wither poison is not done (the player has no effects yet);
  like the Piglin and the Blaze, the damage is only reported until the player's health exists.
  The model is the classic skeleton (head, body, two arms, two legs) from wither_skeleton.png
  (64x32), with a walk cycle, raised arms while hunting, a chop animation, a head that follows you,
  and it falls over when it dies. No sword yet.

WHERE IT APPEARS
  Only in Nether Fortresses: every 4 s, if fewer than 6 are within 64 blocks, one appears on a brick
  floor 12-40 blocks from you (checked by the floor being Nether Bricks with 3 blocks of room above).
  Mobs far away are removed by the existing despawn code. Key H puts one in front of you.

SOUNDS (nether/assets/audio/entity/wither_skeleton)
  idle1-3 (idle and when it notices you), hurt1-4, death1-2, step1-4 (its footsteps).

NEW FILES
  nether/entity/hostile/witherskeleton/NetherWitherSkeleton.hpp/.cpp
  nether/entity/hostile/witherskeleton/NetherWitherSkeletonModel.hpp/.cpp
  tests/NetherWitherSkeletonTests.cpp
CHANGED FILES
  nether/entities/EntityType.hpp, nether/entities/NetherEntityRegistration.cpp, nether/NetherSound.cpp,
  nether/NetherGame.cpp, nether/CMakeLists.txt, tests/NetherSoundTests.cpp
TEXTURE
  nether/assets/textures/entity/wither_skeleton/wither_skeleton.png is converted from a palette PNG
  to RGBA (the game's loader may not read palette PNGs, as with blaze.png). The original is kept as
  wither_skeleton.png.before_nether_witherskeleton and restored by --restore.

Every changed file is first copied to <file>.before_nether_witherskeleton.
"""

import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_witherskeleton"
DIR = "nether/entity/hostile/witherskeleton/"
TEXTURE = ROOT / "nether" / "assets" / "textures" / "entity" / "wither_skeleton" / "wither_skeleton.png"
AUDIO = ROOT / "nether" / "assets" / "audio" / "entity" / "wither_skeleton"

NEW_FILES = {}

# ---------------------------------------------------------------------------------------
# The model
# ---------------------------------------------------------------------------------------

NEW_FILES[DIR + "NetherWitherSkeletonModel.hpp"] = r'''#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct WitherSkeletonPose {
    Vec3 position{};            // feet
    float heading{0.0f};        // looks along (cos, sin) in (x, z)
    float walkPhase{0.0f};      // radians: the stride
    float walkAmount{0.0f};     // 0 standing .. 1 striding
    float headYaw{0.0f};        // radians, relative to the body; positive = towards a larger heading
    float headPitch{0.0f};      // radians; positive = looking down
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float attackProgress{0.0f}; // 1 at the start of a swing .. 0 at its end
    float aggression{0.0f};     // 0 relaxed .. 1 arms raised, hunting
    float fall{0.0f};           // 0 standing .. 1 lying on its side (dead)
    float time{0.0f};
};

class NetherWitherSkeletonModel {
public:
    static constexpr float Scale = 1.2f;   // a skeleton at 1.2 times the size: 2.4 blocks

    // World-space vertices for the 64x32 skeleton skin: head, body, two arms, two legs.
    static std::vector<MobVertex> buildVertices(const WitherSkeletonPose& pose);
};

} // namespace nether
'''

NEW_FILES[DIR + "NetherWitherSkeletonModel.cpp"] = r'''#include "NetherWitherSkeletonModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

constexpr SkinSheet Sheet{64, 32};

// The classic skeleton, in texture pixels with y pointing down.
constexpr SkinBox HeadBox{-4, -8, -4, 8, 8, 8, 0, 0, false};
constexpr SkinBox BodyBox{-4, 0, -2, 8, 12, 4, 16, 16, false};
constexpr SkinBox RightArmBox{-1, -2, -1, 2, 12, 2, 40, 16, false};
constexpr SkinBox LeftArmBox{-1, -2, -1, 2, 12, 2, 40, 16, true};
constexpr SkinBox RightLegBox{-1, 0, -1, 2, 12, 2, 0, 16, false};
constexpr SkinBox LeftLegBox{-1, 0, -1, 2, 12, 2, 0, 16, true};

float lerp(float a, float b, float t) { return a + (b - a) * t; }

} // namespace

std::vector<MobVertex> NetherWitherSkeletonModel::buildVertices(const WitherSkeletonPose& p) {
    std::vector<MobVertex> out;
    out.reserve(6 * 36);

    const float s = Scale;
    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    const float flash = std::clamp(p.hurtFlash, 0.0f, 1.0f);
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    const float fall = std::clamp(p.fall, 0.0f, 1.0f);
    r *= 1.0f - 0.4f * fall;
    g *= 1.0f - 0.4f * fall;
    b *= 1.0f - 0.4f * fall;

    // It falls over sideways, turning about its feet, and is lifted by half the width of the
    // model (the arms at its sides, a little tilted) so that it lies on the ground and not in it.
    const Vec3 feet{p.position.x, p.position.y + (6.6f / 16.0f) * s * fall, p.position.z};
    const Pose root = entityPose(feet, p.heading, 0.0f, -fall * ModelPi * 0.5f)
        * Pose::translation(Vec3{0.0f, 1.5f * s, 0.0f})
        * Pose::rotationZ(ModelPi);   // the model's origin is 1.5 blocks up and y points down

    const auto part = [&](float x, float y, float z, float rx, float ry, float rz) {
        return root * Pose::part(Vec3{x * s, y * s, z * s}, rx, ry, rz);
    };

    // The stride: arms against legs, like the original.
    const float stride = std::cos(p.walkPhase) * std::clamp(p.walkAmount, 0.0f, 1.0f);
    const float aggression = std::clamp(p.aggression, 0.0f, 1.0f) * (1.0f - fall);
    float rightArm = -stride * (1.0f - 0.6f * aggression) - 1.15f * aggression;
    float leftArm = stride * (1.0f - 0.6f * aggression) - 1.15f * aggression;
    if (p.attackProgress > 0.0f && fall < 0.5f) {   // a chop: from over the head down in front
        const float phase = 1.0f - std::clamp(p.attackProgress, 0.0f, 1.0f);
        rightArm = lerp(-2.2f, -0.4f, phase);
        leftArm = rightArm * 0.7f;
    }
    // It breathes a little when it stands still.
    const float breathe = 0.03f * std::sin(p.time * 2.0f);

    appendSkinBox(out, HeadBox, part(0, 0, 0, p.headPitch, p.headYaw, 0.0f), Sheet, r, g, b, s);
    appendSkinBox(out, BodyBox, part(0, 0, 0, 0.0f, 0.0f, 0.0f), Sheet, r, g, b, s);
    appendSkinBox(out, RightArmBox, part(-5, 2, 0, rightArm, 0.0f, 0.05f + breathe), Sheet, r, g, b, s);
    appendSkinBox(out, LeftArmBox, part(5, 2, 0, leftArm, 0.0f, -0.05f - breathe), Sheet, r, g, b, s);
    appendSkinBox(out, RightLegBox, part(-2, 12, 0, stride * 1.4f, 0.0f, 0.0f), Sheet, r, g, b, s);
    appendSkinBox(out, LeftLegBox, part(2, 12, 0, -stride * 1.4f, 0.0f, 0.0f), Sheet, r, g, b, s);
    return out;
}

} // namespace nether
'''

# ---------------------------------------------------------------------------------------
# The mob
# ---------------------------------------------------------------------------------------

NEW_FILES[DIR + "NetherWitherSkeleton.hpp"] = r'''#pragma once

#include "NetherWitherSkeletonModel.hpp"
#include "../../../entities/NetherAI.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Wither Skeleton: a tall skeleton of the Nether Fortress. It wanders; when it
// notices the player it hunts them along a path, raises its arms and chops.
class NetherWitherSkeleton final : public NetherEntity {
public:
    static constexpr float MaxHealth = 20.0f;
    static constexpr float AttackDamage = 8.0f;
    static constexpr float Width = 0.7f;
    static constexpr float Height = 2.4f;

    explicit NetherWitherSkeleton(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::WitherSkeleton; }

    // World-less fallback: just looks at the player.
    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    float animationPhase() const override { return walkAngle; }

    float health() const { return currentHealth; }
    bool dying() const { return isDying; }
    bool hunting() const { return chaseActive; }
    WitherSkeletonPose pose() const;

private:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float AttackDuration = 0.5f;
    static constexpr float DeathDuration = 1.0f;

    void turnTowards(float targetHeading, float deltaTime);
    bool inReach(Vec3 playerFeet) const;

    ai::Wander wander;
    ai::Chase chase;

    float heading{0.0f};
    float currentHealth{MaxHealth};
    float lifeTime{0.0f};
    float hurtTimer{0.0f};
    float knockbackTimer{0.0f};
    float attackCooldown{0.0f};
    float attackTimer{0.0f};
    bool hitPending{false};
    bool alertPending{false};
    bool chaseActive{false};
    bool isDying{false};
    float deathTime{0.0f};

    Vec3 lastPosition{};
    float walkAngle{0.0f};
    float walkAmount{0.0f};
    int lastStepIndex{0};
    float blockedTime{0.0f};
    float idleTimer{3.0f};
    float aggression{0.0f};

    float headYaw{0.0f};
    float headPitch{0.0f};
};

} // namespace nether
'''

NEW_FILES[DIR + "NetherWitherSkeleton.cpp"] = r'''#include "NetherWitherSkeleton.hpp"

#include "../../../entities/NetherPose.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>

namespace nether {
namespace {

constexpr float WanderSpeed = 1.4f;
constexpr float ChaseSpeed = 4.8f;
constexpr float TurnSpeed = 9.0f;      // radians per second
constexpr float JumpSpeed = 8.5f;
constexpr float EyeHeight = 2.1f;
constexpr float VisionRange = 18.0f;
constexpr float AttackReach = 0.6f;    // gap between the two bodies
constexpr float AttackCooldown = 1.2f;

float hash01(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return static_cast<float>(value & 0x00ffffffU) / 16777216.0f;
}

} // namespace

NetherWitherSkeleton::NetherWitherSkeleton(Vec3 feet)
    : NetherEntity(feet), chase(VisionRange) {
    entityWidth = Width;
    entityHeight = Height;
    lastPosition = feet;

    // Every one starts looking a different way.
    const std::uint32_t seed =
        static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.x * 13.0f))) * 73856093U
        ^ static_cast<std::uint32_t>(static_cast<std::int32_t>(std::floor(feet.z * 13.0f))) * 19349663U;
    heading = hash01(seed) * 2.0f * ModelPi - ModelPi;
    idleTimer = 2.0f + hash01(seed + 7U) * 6.0f;
    yawDegrees = heading * 180.0f / ModelPi;
}

void NetherWitherSkeleton::turnTowards(float targetHeading, float deltaTime) {
    const float difference = wrapAngle(targetHeading - heading);
    const float maxTurn = TurnSpeed * deltaTime;
    heading = wrapAngle(heading + std::clamp(difference, -maxTurn, maxTurn));
    yawDegrees = heading * 180.0f / ModelPi;
}

bool NetherWitherSkeleton::inReach(Vec3 player) const {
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

void NetherWitherSkeleton::update(float deltaTime, Vec3 playerPosition) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    lifeTime += deltaTime;
    const float dx = playerPosition.x - feetPosition.x;
    const float dz = playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 0.0001f) turnTowards(std::atan2(dz, dx), deltaTime);
}

bool NetherWitherSkeleton::hurt(float damage, Vec3 impulse) {
    if (isDying || hurtTimer > 0.0f || !(damage > 0.0f)) return false;

    currentHealth = std::max(0.0f, currentHealth - damage);
    hurtTimer = HurtDuration;
    knockbackTimer = 0.25f;
    alertPending = true;
    attackTimer = 0.0f;
    hitPending = false;
    velocityVector.x = impulse.x;
    velocityVector.z = impulse.z;
    velocityVector.y = grounded ? std::max(impulse.y, 5.5f) : velocityVector.y;

    if (currentHealth <= 0.0f) {
        isDying = true;
        deathTime = 0.0f;
        queueSound(MobSound::Death);
    } else {
        queueSound(MobSound::Hurt);
        // Face whoever hit it and start hunting right away.
        if (impulse.x != 0.0f || impulse.z != 0.0f) {
            heading = wrapAngle(std::atan2(-impulse.z, -impulse.x));
            yawDegrees = heading * 180.0f / ModelPi;
        }
    }
    return true;
}

WitherSkeletonPose NetherWitherSkeleton::pose() const {
    WitherSkeletonPose p;
    p.position = feetPosition;
    p.heading = heading;
    p.walkPhase = walkAngle;
    p.walkAmount = walkAmount;
    p.headYaw = headYaw;
    p.headPitch = headPitch;
    p.hurtFlash = hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f;
    p.attackProgress = attackTimer > 0.0f ? attackTimer / AttackDuration : 0.0f;
    p.aggression = aggression;
    p.fall = isDying ? std::min(1.0f, deathTime / 0.6f) : 0.0f;
    p.time = lifeTime;
    return p;
}

void NetherWitherSkeleton::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);

    lifeTime += dt;
    hurtTimer = std::max(0.0f, hurtTimer - dt);
    attackCooldown = std::max(0.0f, attackCooldown - dt);

    // How far it really walked since the last frame drives the stride.
    const float moved = std::sqrt(
        (feetPosition.x - lastPosition.x) * (feetPosition.x - lastPosition.x)
        + (feetPosition.z - lastPosition.z) * (feetPosition.z - lastPosition.z));
    lastPosition = feetPosition;
    const float walked = moved < 1.5f ? moved : 0.0f;   // ignore teleports
    walkAngle += walked * 2.2f;
    walkAmount += (std::min(1.0f, walked / dt / 3.5f) - walkAmount)
        * std::min(1.0f, 8.0f * dt);

    const int stepIndex = static_cast<int>(walkAngle / ModelPi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && walkAmount > 0.2f) queueSound(MobSound::Step);
    }

    if (isDying) {
        deathTime += dt;
        Vec3 v = velocityVector;
        const float slow = std::max(0.0f, 1.0f - 6.0f * dt);
        v.x *= slow;
        v.z *= slow;
        velocityVector = v;
        aggression += (0.0f - aggression) * std::min(1.0f, 8.0f * dt);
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

    // --- hunt the player or wander --------------------------------------------------------
    Vec3 direction{0.0f, 0.0f, 0.0f};
    bool wantsJump = false;

    if (alertPending) {   // it was hit: it knows where the player is
        alertPending = false;
        chase.alert(context.playerPosition);
    }
    const bool hunting = chase.update(
        context.solidAt, liquid, feetPosition, EyeHeight,
        context.playerPosition, context.playerEye, dt, direction, wantsJump);
    if (hunting && !chaseActive) queueSound(MobSound::Idle);   // it noticed the player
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

    // Jump up a block when the path says so, or when a wall stops it.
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

    // --- body and head turn -------------------------------------------------------------------
    const float toPlayerX = context.playerPosition.x - feetPosition.x;
    const float toPlayerZ = context.playerPosition.z - feetPosition.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);

    if (moving) {
        turnTowards(std::atan2(direction.z, direction.x), dt);
    } else if (hunting && playerDistance > 0.01f) {
        turnTowards(std::atan2(toPlayerZ, toPlayerX), dt);
    }

    // The head follows the player when hunting, or when they are close enough to
    // notice and in plain sight; otherwise it settles straight ahead.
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
            std::atan2(-dy, std::max(0.5f, playerDistance)), -0.6f, 0.6f);
    }
    const float ease = std::min(1.0f, 8.0f * dt);
    headYaw += (wantedYaw - headYaw) * ease;
    headPitch += (wantedPitch - headPitch) * ease;
    aggression += ((hunting ? 1.0f : 0.0f) - aggression) * std::min(1.0f, 6.0f * dt);

    // --- attack ---------------------------------------------------------------------------------
    if (attackTimer > 0.0f) {
        attackTimer = std::max(0.0f, attackTimer - dt);
        // The blow lands in the middle of the swing.
        if (hitPending && attackTimer <= AttackDuration * 0.55f) {
            hitPending = false;
            if (inReach(context.playerPosition) && context.damagePlayer) {
                const float length = std::max(0.001f, playerDistance);
                context.damagePlayer(
                    AttackDamage, Vec3{toPlayerX / length, 0.0f, toPlayerZ / length});
            }
        }
    } else if (hunting && attackCooldown <= 0.0f && inReach(context.playerPosition)) {
        attackTimer = AttackDuration;
        attackCooldown = AttackCooldown;
        hitPending = true;
    }

    // Now and then it rattles.
    idleTimer -= dt;
    if (idleTimer <= 0.0f) {
        queueSound(MobSound::Idle);
        idleTimer = hunting ? 3.0f + 3.0f * hash01(static_cast<std::uint32_t>(lifeTime * 100.0f))
                            : 6.0f + 8.0f * hash01(static_cast<std::uint32_t>(lifeTime * 100.0f) + 3U);
    }
}

} // namespace nether
'''

# ---------------------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------------------

NEW_FILES["tests/NetherWitherSkeletonTests.cpp"] = r'''#include "entity/hostile/witherskeleton/NetherWitherSkeleton.hpp"
#include "entity/hostile/witherskeleton/NetherWitherSkeletonModel.hpp"
#include "entities/NetherEntityPhysics.hpp"
#include "entities/NetherPose.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <vector>

using namespace nether;

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { std::printf("FAIL: %s\n", msg); ++failures; } else { std::printf("ok:   %s\n", msg); } } while (0)

namespace {

struct Hits {
    int count{0};
    float lastAmount{0.0f};
    Vec3 lastDirection{};
};

EntityContext makeContext(Vec3 player, BlockQuery solid, Hits* hits) {
    EntityContext context;
    context.playerPosition = player;
    context.playerEye = {player.x, player.y + Player::EyeHeight, player.z};
    context.solidAt = std::move(solid);
    context.liquidAt = [](int, int, int) { return false; };
    if (hits != nullptr) {
        context.damagePlayer = [hits](float amount, Vec3 direction) {
            ++hits->count;
            hits->lastAmount = amount;
            hits->lastDirection = direction;
        };
    }
    return context;
}

void stepEntity(NetherEntity& entity, const EntityContext& context, float dt) {
    entity.think(dt, context);
    if (context.solidAt && entity.usesPhysics()) {
        NetherEntityPhysics::step(entity, dt, context.solidAt);
    }
}

// Flat ground: everything below y = 60 is solid.
const auto flatGround = [](int, int y, int) { return y < 60; };

Vec3 average(const std::vector<MobVertex>& vertices, std::size_t from, std::size_t to) {
    Vec3 sum{};
    for (std::size_t i = from; i < to; ++i) {
        sum.x += vertices[i].x;
        sum.y += vertices[i].y;
        sum.z += vertices[i].z;
    }
    const float n = static_cast<float>(to - from);
    return Vec3{sum.x / n, sum.y / n, sum.z / n};
}

// The middle of the head's front face: the box is written face by face (east, west, down, up,
// north, south), 6 vertices each, and the front is "north".
Vec3 headFront(const std::vector<MobVertex>& vertices) {
    return average(vertices, 24, 30);
}

}

int main() {
    // --- it hunts the player along flat ground and hits them -------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        Hits hits;
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, flatGround, &hits);
        int steps = 0;
        for (int i = 0; i < 400; ++i) {   // 20 seconds
            stepEntity(skeleton, context, 0.05f);
            for (const MobSound sound : skeleton.takeSounds()) steps += sound == MobSound::Step;
        }
        std::printf("hits in 20 s: %d, now at x = %.1f, steps heard: %d\n", hits.count, skeleton.position().x, steps);
        CHECK(skeleton.isAlive() && skeleton.hunting(), "it hunts a player it can see");
        CHECK(skeleton.position().x > 8.0f && skeleton.position().x < 10.0f, "it walks up to the player and stops next to them");
        CHECK(hits.count >= 8 && hits.count <= 17, "it hits about every 1.2 seconds");
        CHECK(hits.lastAmount == NetherWitherSkeleton::AttackDamage && hits.lastDirection.x > 0.7f,
              "each blow does 8 damage and pushes the player away from it");
        CHECK(steps >= 4, "its footsteps are heard while it walks");
    }

    // --- a wall between them: it cannot get to the player --------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        Hits hits;
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f},
                                                  [](int x, int y, int) { return y < 60 || x == 5; }, &hits);
        for (int i = 0; i < 400; ++i) stepEntity(skeleton, context, 0.05f);
        CHECK(hits.count == 0 && skeleton.position().x < 5.0f, "behind a wall it cannot reach or hit the player");
    }

    // --- it never walks off a ledge while wandering ------------------------------------------------
    {
        bool stayed = true;
        for (int run = 0; run < 4; ++run) {
            NetherWitherSkeleton skeleton(Vec3{3.5f, 60.0f, 0.5f + static_cast<float>(run)});
            const EntityContext context = makeContext(Vec3{500.0f, 60.0f, 500.0f},
                                                      [](int x, int y, int) { return y < 60 && x < 5; }, nullptr);
            for (int i = 0; i < 800; ++i) {   // 40 seconds
                stepEntity(skeleton, context, 0.05f);
                if (skeleton.position().y < 59.9f) stayed = false;
            }
        }
        CHECK(stayed, "wandering, it turns back at the edge of the platform instead of falling");
    }

    // --- it jumps up one block while hunting --------------------------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        Hits hits;
        const EntityContext context = makeContext(Vec3{10.0f, 61.0f, 0.0f},
                                                  [](int x, int y, int) { return y < 60 || (x >= 4 && y < 61); }, &hits);
        for (int i = 0; i < 300; ++i) stepEntity(skeleton, context, 0.05f);
        CHECK(skeleton.position().y > 60.5f && hits.count >= 1, "it climbs a one block step to get to the player");
    }

    // --- hurt, knockback and death ------------------------------------------------------------------
    {
        NetherWitherSkeleton skeleton(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{30.0f, 60.0f, 0.0f}, flatGround, nullptr);
        for (int i = 0; i < 10; ++i) stepEntity(skeleton, context, 0.05f);   // lands on the ground
        CHECK(skeleton.hurt(8.0f, Vec3{4.0f, 0.0f, 0.0f}), "a hit lands");
        CHECK(!skeleton.hurt(8.0f, Vec3{}), "but not twice in the same instant");
        CHECK(skeleton.velocity().x == 4.0f, "and pushes it away");
        for (int hit = 0; hit < 2; ++hit) {
            for (int i = 0; i < 12; ++i) stepEntity(skeleton, context, 0.05f);
            skeleton.hurt(8.0f, Vec3{});
        }
        CHECK(skeleton.dying() && skeleton.isAlive(), "three hits of 8 start its death (20 health)");
        bool hurtSound = false;
        bool deathSound = false;
        for (const MobSound sound : skeleton.takeSounds()) {
            hurtSound = hurtSound || sound == MobSound::Hurt;
            deathSound = deathSound || sound == MobSound::Death;
        }
        CHECK(hurtSound && deathSound, "it cries out when hurt and when it dies");
        for (int i = 0; i < 30; ++i) stepEntity(skeleton, context, 0.05f);
        CHECK(!skeleton.isAlive(), "and it is gone after a moment");
    }

    // --- the model ------------------------------------------------------------------------------------
    {
        WitherSkeletonPose pose;
        pose.position = Vec3{3.0f, 60.0f, 4.0f};
        pose.heading = 0.7f;
        const std::vector<MobVertex> vertices = NetherWitherSkeletonModel::buildVertices(pose);
        CHECK(vertices.size() == 6u * 36u, "head, body, two arms and two legs: 6 boxes of 36 vertices");
        bool ok = true;
        float top = -1000.0f;
        float bottom = 1000.0f;
        float widest = 0.0f;
        for (const MobVertex& v : vertices) {
            ok = ok && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= 0.0f && v.u <= 1.0f && v.v >= 0.0f && v.v <= 1.0f;
            top = std::max(top, v.y);
            bottom = std::min(bottom, v.y);
            widest = std::max(widest, std::max(std::fabs(v.x - 3.0f), std::fabs(v.z - 4.0f)));
        }
        CHECK(ok, "every vertex is finite and its texture coordinates lie inside the skin");
        std::printf("model: feet %.3f, top %.3f (height %.3f), widest %.3f\n", bottom - 60.0f, top - 60.0f, top - bottom, widest);
        CHECK(std::fabs(bottom - 60.0f) < 0.02f && std::fabs(top - 60.0f - NetherWitherSkeleton::Height) < 0.02f,
              "it stands on its feet and is 2.4 blocks tall");
        CHECK(widest < NetherWitherSkeleton::Width * 0.5f + 0.2f, "and fits inside its body box (arms at its sides)");

        // The head turns: its face looks along heading + headYaw.
        const Vec3 neutralFront = headFront(vertices);
        const Vec3 headCentre = average(vertices, 0, 36);
        const float neutralAngle = std::atan2(neutralFront.z - headCentre.z, neutralFront.x - headCentre.x);
        CHECK(std::fabs(wrapAngle(neutralAngle - pose.heading)) < 0.05f, "the face looks along the heading");
        WitherSkeletonPose turned = pose;
        turned.headYaw = 0.6f;
        const std::vector<MobVertex> turnedVertices = NetherWitherSkeletonModel::buildVertices(turned);
        const Vec3 turnedFront = headFront(turnedVertices);
        const Vec3 turnedCentre = average(turnedVertices, 0, 36);
        const float turnedAngle = std::atan2(turnedFront.z - turnedCentre.z, turnedFront.x - turnedCentre.x);
        CHECK(std::fabs(wrapAngle(turnedAngle - (pose.heading + 0.6f))) < 0.05f,
              "headYaw turns the face towards the larger heading, as the AI expects");
        WitherSkeletonPose down = pose;
        down.headPitch = 0.5f;
        const std::vector<MobVertex> downVertices = NetherWitherSkeletonModel::buildVertices(down);
        CHECK(headFront(downVertices).y < average(downVertices, 0, 36).y - 0.01f, "a positive headPitch looks down");

        // The arms swing against the legs and rise while it hunts.
        WitherSkeletonPose striding = pose;
        striding.walkAmount = 1.0f;
        striding.walkPhase = 0.0f;
        const std::vector<MobVertex> a = NetherWitherSkeletonModel::buildVertices(striding);
        striding.walkPhase = 3.14159f;
        const std::vector<MobVertex> b = NetherWitherSkeletonModel::buildVertices(striding);
        const float legShift = std::fabs(average(a, 144, 180).x - average(b, 144, 180).x)
            + std::fabs(average(a, 144, 180).z - average(b, 144, 180).z);
        CHECK(legShift > 0.2f, "its legs swing as it walks");
        WitherSkeletonPose raised = pose;
        raised.aggression = 1.0f;
        const std::vector<MobVertex> r = NetherWitherSkeletonModel::buildVertices(raised);
        const float fx = std::cos(pose.heading);
        const float fz = std::sin(pose.heading);
        const Vec3 arm = average(r, 72, 108);
        const Vec3 armRest = average(vertices, 72, 108);
        const float forwardRaised = (arm.x - 3.0f) * fx + (arm.z - 4.0f) * fz;
        const float forwardRest = (armRest.x - 3.0f) * fx + (armRest.z - 4.0f) * fz;
        CHECK(forwardRaised > forwardRest + 0.25f, "a hunting skeleton holds its arms out in front of it");
        WitherSkeletonPose dead = pose;
        dead.fall = 1.0f;
        const std::vector<MobVertex> fallen = NetherWitherSkeletonModel::buildVertices(dead);
        float fallenTop = -1000.0f;
        float fallenBottom = 1000.0f;
        for (const MobVertex& v : fallen) {
            fallenTop = std::max(fallenTop, v.y);
            fallenBottom = std::min(fallenBottom, v.y);
        }
        CHECK(fallenTop - 60.0f < 1.1f && fallenBottom > 59.97f && fallenBottom < 60.05f, "a dead one lies on the ground, not sunk into it");
        CHECK(fallen[0].r < vertices[0].r, "and is dimmer");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
'''

# ---------------------------------------------------------------------------------------
# The spawner in NetherGame.cpp
# ---------------------------------------------------------------------------------------

SPAWNER_LOGIC = r'''
        // --- wither skeleton spawner begin --------------------------------------
        {
            // Wither Skeletons live in Nether Fortresses: while you are near one, a few
            // appear on the brick floors around you (never in the open, never close).
            constexpr float SpawnInterval = 4.0f;
            constexpr int MaxNearby = 6;
            constexpr float NearDistance = 64.0f;
            witherSkeletonTimer -= deltaTime;
            if (witherSkeletonTimer <= 0.0f) {
                witherSkeletonTimer = SpawnInterval;

                int skeletonsNearby = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::WitherSkeleton) continue;
                    const float dx = mob->position().x - feet.x;
                    const float dz = mob->position().z - feet.z;
                    if (std::sqrt(dx * dx + dz * dz) < NearDistance) ++skeletonsNearby;
                }

                const auto random01 = [&]() {
                    mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                    return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
                };

                if (skeletonsNearby < MaxNearby) {
                    for (int attempt = 0; attempt < 24; ++attempt) {
                        const float angle = random01() * 6.2831853f;
                        const float radius = 12.0f + random01() * 28.0f;
                        const int blockX = static_cast<int>(std::floor(feet.x + std::cos(angle) * radius));
                        const int blockZ = static_cast<int>(std::floor(feet.z + std::sin(angle) * radius));

                        // The lowest brick floor in this column with 3 blocks of room above it.
                        int feetY = -1;
                        for (int y = 2; y < nether::Chunk::Height - 4 && feetY < 0; ++y) {
                            if (blockAt(chunks, blockX, y - 1, blockZ) != nether::Block::NetherBricks) continue;
                            bool room = true;
                            for (int up = 0; up < 3 && room; ++up) {
                                const nether::Block above = blockAt(chunks, blockX, y + up, blockZ);
                                room = !nether::isSolidBlock(above) && !nether::isLiquid(above);
                            }
                            if (room) feetY = y;
                        }
                        if (feetY < 0) continue;

                        auto mob = entityRegistry.create(
                            nether::EntityType::WitherSkeleton,
                            nether::Vec3{static_cast<float>(blockX) + 0.5f,
                                         static_cast<float>(feetY) + 0.02f,
                                         static_cast<float>(blockZ) + 0.5f});
                        if (mob) {
                            entities.add(std::move(mob));
                            std::cout << "[Nether] a Wither Skeleton appeared in the fortress\n";
                        }
                        break;
                    }
                }
            }
        }
        // --- wither skeleton spawner end ----------------------------------------
'''

BLAZE_SPAWNER_END = "        // --- blaze spawner end --------------------------------------------------\n"

# ---------------------------------------------------------------------------------------
# Patches
# ---------------------------------------------------------------------------------------

def build_patches(entity_type_anchor):
    return {
        'nether/entities/EntityType.hpp': [
            (entity_type_anchor,
             entity_type_anchor.replace("    Count\n};", "    WitherSkeleton,\n    Count\n};")),
        ],
        'nether/entities/NetherEntityRegistration.cpp': [
            (r'''#include "../entity/projectile/fireball/NetherFireballModel.hpp"
''',
             r'''#include "../entity/projectile/fireball/NetherFireballModel.hpp"
#include "../entity/hostile/witherskeleton/NetherWitherSkeleton.hpp"
#include "../entity/hostile/witherskeleton/NetherWitherSkeletonModel.hpp"
'''),
            (r'''}

} // namespace nether
''',
             r'''
    entityRegistry.registerType(
        EntityType::WitherSkeleton,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherWitherSkeleton>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::WitherSkeleton,
        EntityRenderDefinition{
            entityTexture("wither_skeleton", "wither_skeleton.png"),
            [](const NetherEntity& entity) {
                return NetherWitherSkeletonModel::buildVertices(
                    static_cast<const NetherWitherSkeleton&>(entity).pose());
            },
            {}
        }
    );
}

} // namespace nether
'''),
        ],
        'nether/NetherSound.cpp': [
            (r'''        {EntityType::Blaze, MobSound::Attack, "ghast", "fireball"},
    };''',
             r'''        {EntityType::Blaze, MobSound::Attack, "ghast", "fireball"},
        // Wither Skeleton: idle1-3, hurt1-4, death1-2, step1-4 in <nether audio>/entity/wither_skeleton.
        {EntityType::WitherSkeleton, MobSound::Idle, "wither_skeleton", "idle"},
        {EntityType::WitherSkeleton, MobSound::Hurt, "wither_skeleton", "hurt"},
        {EntityType::WitherSkeleton, MobSound::Death, "wither_skeleton", "death"},
        {EntityType::WitherSkeleton, MobSound::Step, "wither_skeleton", "step"},
    };'''),
        ],
        'nether/NetherGame.cpp': [
            (r'''    float ghastSpawnTimer = 6.0f;
''',
             r'''    float ghastSpawnTimer = 6.0f;
    float witherSkeletonTimer = 3.0f;
    bool previousSpawnWitherKey = false;
'''),
            (BLAZE_SPAWNER_END,
             BLAZE_SPAWNER_END + SPAWNER_LOGIC),
            (r'''            const bool spawnBlazeKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
''',
             r'''            const bool spawnBlazeKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
            const bool spawnWitherKey = glfwGetKey(window, GLFW_KEY_H) == GLFW_PRESS;
'''),
            (r'''            if (spawnBlazeKey && !previousSpawnBlazeKey) {
                spawnInFront(nether::EntityType::Blaze, 0.6f, 5.0f);
            }
''',
             r'''            if (spawnBlazeKey && !previousSpawnBlazeKey) {
                spawnInFront(nether::EntityType::Blaze, 0.6f, 5.0f);
            }
            if (spawnWitherKey && !previousSpawnWitherKey) {
                spawnInFront(nether::EntityType::WitherSkeleton, 0.7f, 4.0f);
            }
'''),
            (r'''            previousSpawnBlazeKey = spawnBlazeKey;
''',
             r'''            previousSpawnBlazeKey = spawnBlazeKey;
            previousSpawnWitherKey = spawnWitherKey;
'''),
        ],
        'nether/CMakeLists.txt': [
            (r'''    entity/hostile/ghast/NetherGhast.cpp
''',
             r'''    entity/hostile/ghast/NetherGhast.cpp
    entity/hostile/witherskeleton/NetherWitherSkeleton.cpp
'''),
            (r'''    entity/hostile/ghast/NetherGhastModel.cpp
''',
             r'''    entity/hostile/ghast/NetherGhastModel.cpp
    entity/hostile/witherskeleton/NetherWitherSkeletonModel.cpp
'''),
            (r'''add_test(NAME nether_sound_assets COMMAND nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio")''',
             r'''add_test(NAME nether_sound_assets COMMAND nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio")

# Wither Skeleton: AI and model (no OpenGL calls: only the vertex struct is used).
add_executable(nether_witherskeleton_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherWitherSkeletonTests.cpp"
    entities/NetherEntityPhysics.cpp
    entity/hostile/witherskeleton/NetherWitherSkeleton.cpp
    entity/hostile/witherskeleton/NetherWitherSkeletonModel.cpp
)
target_include_directories(nether_witherskeleton_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(nether_witherskeleton_tests PRIVATE nether_world PkgConfig::GLEW)
target_compile_options(nether_witherskeleton_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_witherskeleton_tests COMMAND nether_witherskeleton_tests)'''),
        ],
        'tests/NetherSoundTests.cpp': [
            (r'''        passed &= expect(player.mobVariantCount(EntityType::Blaze, MobSound::Attack) >= 1,
                         "the blaze shot uses the ghast fireball sound");
''',
             r'''        passed &= expect(player.mobVariantCount(EntityType::Blaze, MobSound::Attack) >= 1,
                         "the blaze shot uses the ghast fireball sound");
        passed &= expect(player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Idle) >= 1
                         && player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Hurt) >= 1
                         && player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Death) >= 1
                         && player.mobVariantCount(EntityType::WitherSkeleton, MobSound::Step) >= 1,
                         "the wither skeleton loads its idle, hurt, death and step sounds");
'''),
        ],
    }


# ---------------------------------------------------------------------------------------
# Palette PNG -> RGBA (pure Python, no Pillow needed)
# ---------------------------------------------------------------------------------------

def png_chunks(data):
    position = 8
    while position < len(data):
        length, kind = struct.unpack(">I4s", data[position:position + 8])
        yield kind, data[position + 8:position + 8 + length]
        position += 12 + length


def png_info(path):
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        fail(f"{path.relative_to(ROOT)} is not a PNG file")
    width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", data[16:29])
    return data, width, height, depth, color, interlace


def palette_to_rgba(data, width, height, depth, interlace):
    """Decodes a non-interlaced palette PNG and returns the bytes of an RGBA 8-bit PNG."""
    if interlace != 0:
        raise ValueError("interlaced palette PNGs are not supported")
    palette = b""
    alpha = b""
    idat = b""
    for kind, body in png_chunks(data):
        if kind == b"PLTE":
            palette = body
        elif kind == b"tRNS":
            alpha = body
        elif kind == b"IDAT":
            idat += body
    raw = zlib.decompress(idat)
    stride = (width * depth + 7) // 8
    rows = []
    previous = bytearray(stride)
    position = 0
    for _ in range(height):
        filter_type = raw[position]
        line = bytearray(raw[position + 1:position + 1 + stride])
        position += 1 + stride
        for i in range(stride):
            left = line[i - 1] if i >= 1 else 0
            up = previous[i]
            up_left = previous[i - 1] if i >= 1 else 0
            if filter_type == 1:
                line[i] = (line[i] + left) & 255
            elif filter_type == 2:
                line[i] = (line[i] + up) & 255
            elif filter_type == 3:
                line[i] = (line[i] + (left + up) // 2) & 255
            elif filter_type == 4:
                p = left + up - up_left
                pa, pb, pc = abs(p - left), abs(p - up), abs(p - up_left)
                predictor = left if pa <= pb and pa <= pc else (up if pb <= pc else up_left)
                line[i] = (line[i] + predictor) & 255
        rows.append(line)
        previous = line
    mask = (1 << depth) - 1
    out = bytearray()
    for line in rows:
        out.append(0)   # filter: none
        for x in range(width):
            byte = line[(x * depth) // 8]
            index = (byte >> (8 - depth - (x * depth) % 8)) & mask
            out += palette[index * 3:index * 3 + 3]
            out.append(alpha[index] if index < len(alpha) else 255)

    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(bytes(out), 9))
            + chunk(b"IEND", b""))


def check_texture():
    """Returns (note, new_png_bytes_or_None)."""
    if not TEXTURE.is_file():
        fail(f"missing texture: {TEXTURE.relative_to(ROOT)}")
    data, width, height, depth, color, interlace = png_info(TEXTURE)
    if (width, height) != (64, 32):
        fail(f"{TEXTURE.relative_to(ROOT)} is {width}x{height}: the model needs the 64x32 skeleton skin")
    if color != 3:
        return None, None
    try:
        return "converted wither_skeleton.png from a palette PNG to RGBA", palette_to_rgba(
            data, width, height, depth, interlace)
    except (ValueError, zlib.error, IndexError) as error:
        fail(f"could not convert {TEXTURE.relative_to(ROOT)} to RGBA ({error}); convert it by hand "
             "(for example with ImageMagick: convert in.png PNG32:out.png) and run this again")


def check_audio():
    if not AUDIO.is_dir():
        return "no sounds folder nether/assets/audio/entity/wither_skeleton: the mob will be silent"
    missing = [prefix for prefix in ("idle", "hurt", "death", "step")
               if not any(AUDIO.glob(prefix + "*.ogg"))]
    if missing:
        return "no sounds for: " + ", ".join(missing)
    return None


# ---------------------------------------------------------------------------------------

def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


PATCHED_FILES = ['nether/entities/EntityType.hpp', 'nether/entities/NetherEntityRegistration.cpp',
                 'nether/NetherSound.cpp', 'nether/NetherGame.cpp', 'nether/CMakeLists.txt',
                 'tests/NetherSoundTests.cpp']


def restore():
    restored = 0
    for relative in PATCHED_FILES + [TEXTURE.relative_to(ROOT).as_posix()]:
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        if backup.is_file():
            path.write_bytes(backup.read_bytes())
            backup.unlink()
            restored += 1
            print(f"restored {relative}")
    for relative in NEW_FILES:
        path = ROOT / relative
        if path.is_file():
            path.unlink()
            print(f"removed {relative}")
    directory = ROOT / DIR
    if directory.is_dir() and not any(directory.iterdir()):
        directory.rmdir()
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    entity_type = ROOT / "nether" / "entities" / "EntityType.hpp"
    if not entity_type.is_file():
        fail("missing nether/entities/EntityType.hpp")
    entity_text = entity_type.read_text()
    if "BlazeFireball" not in entity_text:
        fail("apply_nether_blaze.py must be applied first")
    if "WitherSkeleton" in entity_text:
        fail("this looks applied already. Use --restore first to redo it.")
    anchor = ("    SpawnerBlaze,\n    Count\n};" if "SpawnerBlaze" in entity_text
              else "    BlazeFireball,\n    Count\n};")

    existing = [r for r in PATCHED_FILES + [TEXTURE.relative_to(ROOT).as_posix()]
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    existing += [r for r in NEW_FILES if (ROOT / r).exists()]
    if existing:
        fail("files already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

    results = {}
    for relative, replacements in build_patches(anchor).items():
        path = ROOT / relative
        if not path.is_file():
            fail(f"missing file: {relative}")
        text = path.read_text()
        for index, (old, new) in enumerate(replacements, 1):
            count = text.count(old)
            if count != 1:
                fail(f"{relative}: patch {index} matched {count} times (expected 1). "
                     "The file differs from what this script expects; send it to me.\n"
                     "--- looking for:\n" + old[:300])
            text = text.replace(old, new)
        results[relative] = text

    texture_note, texture_bytes = check_texture()
    audio_note = check_audio()

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    for relative, content in NEW_FILES.items():
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        print(f"wrote {relative}")
    if texture_bytes is not None:
        backup = TEXTURE.with_name(TEXTURE.name + SUFFIX)
        backup.write_bytes(TEXTURE.read_bytes())
        TEXTURE.write_bytes(texture_bytes)
        print(f"{texture_note} (backup: {backup.name})")
    if audio_note:
        print("\nNOTE: " + audio_note)

    print("\nDone. Re-run cmake (new source files): cmake -S nether -B build_nether, then rebuild.")
    print("In the game: U (fortress) and walk about: Wither Skeletons appear on the brick floors; H puts one in front of you.")
    print("To undo: python3 apply_nether_witherskeleton.py --restore")


if __name__ == "__main__":
    main()
