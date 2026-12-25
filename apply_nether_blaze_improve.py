#!/usr/bin/env python3
"""Nether Blaze improvements: look, behaviour and the spawner.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_blaze.py:

    python3 apply_nether_blaze_improve.py            # apply
    python3 apply_nether_blaze_improve.py --restore  # undo, using the .before_nether_blaze_improve backups

LOOK
  * The blaze glows: no face shading any more, a slow flicker, like the original (full bright).
  * It heats up before it shoots: about 0.6 s of wind-up in which the rods spin faster and the
    body turns red-orange, and during the burst. The rods keep their phase while they speed up.
  * Every spawner cage has a small blaze (30 % size) spinning inside it, drawn through the bars
    of the cage. The cage block itself emits light. The little blaze belongs to the spawner: it
    appears when you come within 16 blocks, and disappears when you go away or break the spawner.

BEHAVIOUR
  * It circles you smoothly (a steady orbit, clockwise or the other way, with its own speed and
    radius) instead of jumping to a new spot; it tries 5 spots on the circle before giving up,
    and when boxed in it climbs and turns round.
  * It leads its target: the fireballs are aimed where you will be, from your measured velocity.
  * Hurt: it flinches, cancels the burst, turns the other way and retreats for a moment
    (further out, higher, faster).
  * Below half health it is enraged: bursts of 5 instead of 3, shorter pauses (2.2-3.5 s instead
    of 3.5-5.5 s), faster circling.

SPAWNER
  * All its numbers are in one settings block at the top of the spawner code in NetherGame.cpp
    (activation range, delays, blazes per release, spawn radius, limits).
  * New limit: at most 12 blazes alive in the whole world (all spawners together).
  * Key V switches the blaze spawners on/off (and prints how many are in range), key J makes
    the spawners in range release blazes right now. Both are for testing.

NEW FILES
  nether/entity/hostile/blaze/NetherSpawnerBlaze.hpp/.cpp   the little blaze in the cage
REPLACED FILES (the old version is kept as <file>.before_nether_blaze_improve)
  nether/entity/hostile/blaze/NetherBlaze.hpp/.cpp, NetherBlazeModel.hpp/.cpp
  tests/NetherBlazeTests.cpp (the old tests, plus wind-up, enraged bursts, aim lead, the model)
CHANGED FILES
  nether/NetherChunk.hpp (the cage emits light), nether/entities/EntityType.hpp,
  nether/entities/NetherEntityRegistration.cpp, nether/NetherGame.cpp, nether/CMakeLists.txt,
  tests/NetherWorldTests.cpp
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_blaze_improve"
BLAZE_DIR = "nether/entity/hostile/blaze/"

NEW_FILES = {}
REPLACED_FILES = {}

# ---------------------------------------------------------------------------------------
# The model: glow, heat, scale, spin phase
# ---------------------------------------------------------------------------------------

REPLACED_FILES[BLAZE_DIR + "NetherBlazeModel.hpp"] = r'''#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct BlazePose {
    Vec3 position{};            // feet
    float heading{0.0f};        // looks along (cos, sin) in (x, z)
    float time{0.0f};           // seconds alive: the glow flickers
    float spin{0.0f};           // seconds of rod orbit (runs faster while it is hot)
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float dying{0.0f};          // 0 alive .. 1 dead
    float charge{0.0f};         // 0 calm .. 1 glowing hot (before and while it shoots)
    float scale{1.0f};          // 1 = the mob, 0.3 = the little blaze in a spawner cage
};

class NetherBlazeModel {
public:
    // World-space vertices for the 64x32 Blaze skin: a head and 12 rods in three rings.
    // The Blaze is self-lit: every vertex has the same colour (no face shading).
    static std::vector<MobVertex> buildVertices(const BlazePose& pose);
};

} // namespace nether
'''

REPLACED_FILES[BLAZE_DIR + "NetherBlazeModel.cpp"] = r'''#include "NetherBlazeModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

constexpr SkinSheet Sheet{64, 32};

constexpr SkinBox HeadBox{-4, -4, -4, 8, 8, 8, 0, 0, false};
constexpr SkinBox RodBox{0, 0, 0, 2, 8, 2, 0, 16, false};

} // namespace

std::vector<MobVertex> NetherBlazeModel::buildVertices(const BlazePose& p) {
    std::vector<MobVertex> out;
    out.reserve(13 * 36);

    const float s = p.scale > 0.0f ? p.scale : 1.0f;

    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    const float flash = std::clamp(p.hurtFlash, 0.0f, 1.0f);
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    const float dead = std::clamp(p.dying, 0.0f, 1.0f);
    r *= 1.0f - 0.5f * dead;
    g *= 1.0f - 0.5f * dead;
    b *= 1.0f - 0.5f * dead;
    // Heating up turns it red-orange.
    const float charge = std::clamp(p.charge, 0.0f, 1.0f);
    g *= 1.0f - 0.25f * charge;
    b *= 1.0f - 0.5f * charge;
    // A slow flicker: it glows.
    const float glow = 0.94f + 0.06f * std::sin(p.time * 11.0f);
    r *= glow;
    g *= glow;
    b *= glow;

    // The model's origin is 1.5 blocks above the feet and y points down.
    const Pose root = entityPose(p.position, p.heading, 0.0f, 0.0f)
        * Pose::translation(Vec3{0.0f, 1.5f * s, 0.0f})
        * Pose::rotationZ(ModelPi);

    appendSkinBox(out, HeadBox, root * Pose::part(Vec3{0.0f, 0.0f, 0.0f}, 0.0f, 0.0f, 0.0f),
                  Sheet, r, g, b, s);

    // Twelve rods orbit the head in three rings of four, like the original.
    const float ticks = p.spin * 20.0f;
    const float quarter = ModelPi * 0.5f;
    const float spread = 1.0f + 1.5f * dead;   // they drift apart while it dies
    const auto addRod = [&](float x, float y, float z) {
        appendSkinBox(out, RodBox,
                      root * Pose::part(Vec3{x * spread * s, y * s, z * spread * s}, 0.0f, 0.0f, 0.0f),
                      Sheet, r, g, b, s);
    };
    for (int i = 0; i < 4; ++i) {
        const float angle = ticks * ModelPi * -0.1f + static_cast<float>(i) * quarter;
        addRod(std::cos(angle) * 9.0f,
               -2.0f + std::cos(static_cast<float>(i * 2) + ticks * 0.25f),
               std::sin(angle) * 9.0f);
    }
    for (int j = 4; j < 8; ++j) {
        const float angle = ModelPi * 0.25f + ticks * ModelPi * 0.03f
            + static_cast<float>(j - 4) * quarter;
        addRod(std::cos(angle) * 7.0f,
               2.0f + std::cos(static_cast<float>(j * 2) + ticks * 0.25f),
               std::sin(angle) * 7.0f);
    }
    for (int k = 8; k < 12; ++k) {
        const float angle = 0.47123894f + ticks * ModelPi * -0.05f
            + static_cast<float>(k - 8) * quarter;
        addRod(std::cos(angle) * 5.0f,
               11.0f + std::cos(static_cast<float>(k) * 1.5f + ticks * 0.5f),
               std::sin(angle) * 5.0f);
    }

    // Self-lit: the same colour everywhere, no shading by face direction.
    for (MobVertex& vertex : out) {
        vertex.r = r;
        vertex.g = g;
        vertex.b = b;
    }
    return out;
}

} // namespace nether
'''

# ---------------------------------------------------------------------------------------
# The mob
# ---------------------------------------------------------------------------------------

REPLACED_FILES[BLAZE_DIR + "NetherBlaze.hpp"] = r'''#pragma once

#include "NetherBlazeModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Blaze: a flying fire spirit of the Nether Fortress. It drifts about; when it
// sees you it circles around you, heats up and shoots bursts of small fireballs
// aimed where you are going. Below half health it is enraged.
class NetherBlaze final : public NetherEntity {
public:
    static constexpr float MaxHealth = 20.0f;
    static constexpr float Width = 0.6f;
    static constexpr float Height = 1.8f;

    explicit NetherBlaze(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::Blaze; }

    // World-less fallback: just looks at the player.
    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    bool affectedByGravity() const override { return false; }

    float health() const { return currentHealth; }
    bool dying() const { return isDying; }
    // Below half health: bursts of 5, shorter pauses, faster circling.
    bool enraged() const { return currentHealth <= MaxHealth * 0.5f; }
    // From the start of the wind-up to the last fireball of the burst.
    bool shooting() const { return windUp > 0.0f || burstShotsLeft > 0; }
    // 0 calm .. 1 glowing hot.
    float charge() const { return heat; }
    BlazePose pose() const;

    // Where to aim a fireball so it meets a player who keeps moving: their eye plus
    // their velocity times (a bit less than) the time the fireball needs to get there.
    static Vec3 aimPoint(Vec3 from, Vec3 playerEye, Vec3 playerVelocity, float projectileSpeed);

private:
    static constexpr float HurtDuration = 0.4f;
    static constexpr float DeathDuration = 1.0f;

    void pickTarget(const EntityContext& context);
    bool pathClear(const EntityContext& context, Vec3 from, Vec3 to) const;
    void turnTowards(float targetHeading, float deltaTime);
    Vec3 center() const { return {feetPosition.x, feetPosition.y + Height * 0.5f, feetPosition.z}; }

    float heading{0.0f};
    float currentHealth{MaxHealth};
    float lifeTime{0.0f};
    float spinTime{0.0f};
    float hurtTimer{0.0f};
    bool isDying{false};
    float deathTime{0.0f};

    // Wandering.
    Vec3 target{};
    bool hasTarget{false};
    float targetTimer{0.0f};
    float stuckTimer{0.0f};
    Vec3 lastPosition{};

    // The player: what it has seen of their movement.
    bool sawPlayer{false};
    bool havePlayerSample{false};
    Vec3 lastPlayerPosition{};
    Vec3 playerVelocity{};

    // Circling.
    float orbitAngle{0.0f};
    float orbitDirection{1.0f};
    float orbitSpeed{0.5f};
    float orbitRadius{7.0f};
    float orbitTimer{0.0f};
    float flipCooldown{0.0f};
    float fleeTimer{0.0f};

    // Shooting.
    float windUp{0.0f};
    int burstShotsLeft{0};
    float shotTimer{0.0f};
    float cooldown{2.0f};
    float heat{0.0f};

    float idleTimer{6.0f};
};

} // namespace nether
'''

REPLACED_FILES[BLAZE_DIR + "NetherBlaze.cpp"] = r'''#include "NetherBlaze.hpp"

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
'''

# ---------------------------------------------------------------------------------------
# The little blaze in the cage
# ---------------------------------------------------------------------------------------

NEW_FILES[BLAZE_DIR + "NetherSpawnerBlaze.hpp"] = r'''#pragma once

#include "NetherBlazeModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// The little blaze that spins inside a blaze spawner's cage. It is only for show:
// it cannot be hit and does not move. The game creates one for every spawner near
// the player and removes it when the spawner is broken or far away.
class NetherSpawnerBlaze final : public NetherEntity {
public:
    static constexpr float Scale = 0.3f;
    // Feet are this far above the floor of the spawner's cell, so its head is in the middle of it.
    static constexpr float FeetAboveCell = 0.5f - 1.5f * Scale;

    explicit NetherSpawnerBlaze(Vec3 feetPosition = {});

    EntityType type() const override { return EntityType::SpawnerBlaze; }

    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;

    bool canBeHit() const override { return false; }
    bool affectedByGravity() const override { return false; }
    bool usesPhysics() const override { return false; }

    BlazePose pose() const;

private:
    float lifeTime{0.0f};
};

} // namespace nether
'''

NEW_FILES[BLAZE_DIR + "NetherSpawnerBlaze.cpp"] = r'''#include "NetherSpawnerBlaze.hpp"

#include <cmath>

namespace nether {

NetherSpawnerBlaze::NetherSpawnerBlaze(Vec3 feet) : NetherEntity(feet) {
    entityWidth = 0.5f;
    entityHeight = 0.5f;
}

void NetherSpawnerBlaze::update(float deltaTime, Vec3 playerPosition) {
    (void)playerPosition;
    if (std::isfinite(deltaTime) && deltaTime > 0.0f) lifeTime += deltaTime;
}

void NetherSpawnerBlaze::think(float deltaTime, const EntityContext& context) {
    update(deltaTime, context.playerPosition);
    // Safety net: the game removes it with its spawner, but never leave one behind.
    const float dx = context.playerPosition.x - feetPosition.x;
    const float dz = context.playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 48.0f * 48.0f) kill();
}

BlazePose NetherSpawnerBlaze::pose() const {
    BlazePose p;
    p.position = feetPosition;
    p.heading = lifeTime * 1.2f;     // it turns slowly
    p.time = lifeTime;
    p.spin = lifeTime * 0.9f;        // its rods orbit
    p.charge = 0.35f;                // always a little hot
    p.scale = Scale;
    return p;
}

} // namespace nether
'''

# ---------------------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------------------

REPLACED_FILES["tests/NetherBlazeTests.cpp"] = r'''#include "entity/hostile/blaze/NetherBlaze.hpp"
#include "entity/hostile/blaze/NetherBlazeModel.hpp"
#include "entity/hostile/blaze/NetherSpawnerBlaze.hpp"
#include "entity/projectile/fireball/NetherBlazeFireball.hpp"
#include "entity/projectile_fwd.hpp"
#include "entities/NetherEntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <memory>
#include <vector>

using namespace nether;

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { std::printf("FAIL: %s\n", msg); ++failures; } else { std::printf("ok:   %s\n", msg); } } while (0)

namespace nether {

// The test does not link the flame entity: a stand-in that only exists.
class TestFlame final : public NetherEntity {
public:
    explicit TestFlame(Vec3 feet) : NetherEntity(feet) {}
    EntityType type() const override { return EntityType::Flame; }
    void update(float, Vec3) override {}
};

std::unique_ptr<NetherEntity> makeFlame(Vec3 feet) {
    return std::make_unique<TestFlame>(feet);
}

} // namespace nether

namespace {

using Spawned = std::vector<std::unique_ptr<NetherEntity>>;

EntityContext makeContext(Vec3 player, Spawned& spawned, BlockQuery solid) {
    EntityContext context;
    context.playerPosition = player;
    context.playerEye = {player.x, player.y + Player::EyeHeight, player.z};
    context.solidAt = std::move(solid);
    context.liquidAt = [](int, int, int) { return false; };
    context.spawn = [&spawned](std::unique_ptr<NetherEntity> entity) {
        spawned.push_back(std::move(entity));
    };
    context.damageMobsNear = [](Vec3, float, float, int) { return 0; };
    return context;
}

// What the entity manager does for a frame: think, then physics.
void stepEntity(NetherEntity& entity, const EntityContext& context, float dt) {
    entity.think(dt, context);
    if (context.solidAt && entity.usesPhysics()) {
        NetherEntityPhysics::step(entity, dt, context.solidAt);
    }
}

int count(const Spawned& spawned, EntityType type) {
    int total = 0;
    for (const auto& entity : spawned) total += entity->type() == type;
    return total;
}

bool finite(Vec3 v) { return std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z); }

const auto openAir = [](int, int, int) { return false; };

// Sizes of the bursts of fireballs: frames of each fireball, grouped by gaps of more than 1 s.
std::vector<int> burstSizes(const std::vector<int>& frames) {
    std::vector<int> sizes;
    int last = -1000;
    for (const int frame : frames) {
        if (frame - last > 20) sizes.push_back(0);
        ++sizes.back();
        last = frame;
    }
    return sizes;
}

}

int main() {
    // --- a Blaze that sees the player circles and shoots bursts of fireballs ----------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        float lowest = 1000.0f;
        float highest = -1000.0f;
        float closest = 1000.0f;
        float farthest = 0.0f;
        std::vector<int> shotFrames;
        for (int i = 0; i < 400; ++i) {   // 20 seconds
            stepEntity(blaze, context, 0.05f);
            lowest = std::min(lowest, blaze.position().y);
            highest = std::max(highest, blaze.position().y);
            if (i > 100) {   // after it has settled onto its circle
                const float dx = blaze.position().x - 10.0f;
                const float dz = blaze.position().z;
                const float flat = std::sqrt(dx * dx + dz * dz);
                closest = std::min(closest, flat);
                farthest = std::max(farthest, flat);
            }
            while (shotFrames.size() < static_cast<std::size_t>(count(spawned, EntityType::BlazeFireball))) {
                shotFrames.push_back(i);
            }
        }
        const int shots = count(spawned, EntityType::BlazeFireball);
        std::printf("fireballs in 20 s: %d, distance to the player %.1f .. %.1f\n", shots, closest, farthest);
        CHECK(blaze.isAlive() && finite(blaze.position()), "the blaze stays alive and its position stays finite");
        CHECK(shots >= 3, "it shoots at a player it can see");
        CHECK(shots <= 24, "it does not spam fireballs: bursts with pauses in between");
        CHECK(!blaze.takeSounds().empty(), "it makes noises (breathing, shooting)");
        CHECK(lowest >= 36.0f - 0.5f && highest <= 110.0f + 0.5f, "it stays inside its flying band");
        CHECK(closest > 3.0f && farthest < 14.0f, "it circles the player at a sensible distance");
        const std::vector<int> sizes = burstSizes(shotFrames);
        bool allThree = sizes.size() >= 2;
        for (std::size_t i = 0; i + 1 < sizes.size(); ++i) allThree = allThree && sizes[i] == 3;
        CHECK(allThree, "a healthy blaze shoots bursts of 3");
        bool speedsOk = true;
        for (const auto& entity : spawned) {
            if (entity->type() != EntityType::BlazeFireball) continue;
            const Vec3 v = entity->velocity();
            const float speed = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
            if (speed < 10.0f || speed > 12.0f) speedsOk = false;
        }
        CHECK(speedsOk, "its fireballs fly at about 11 blocks per second");
    }

    // --- it heats up before the first shot ---------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        float hottest = 0.0f;
        bool shootingBeforeFirstShot = false;
        for (int i = 0; i < 400 && count(spawned, EntityType::BlazeFireball) == 0; ++i) {
            stepEntity(blaze, context, 0.05f);
            hottest = std::max(hottest, blaze.charge());
            shootingBeforeFirstShot = shootingBeforeFirstShot || blaze.shooting();
        }
        CHECK(count(spawned, EntityType::BlazeFireball) > 0, "it did shoot");
        CHECK(shootingBeforeFirstShot && hottest > 0.5f, "it glows hot during the wind-up before the first fireball");
        for (int i = 0; i < 200; ++i) {
            // out of its range: it cools down again
            const EntityContext far = makeContext(Vec3{500.0f, 60.0f, 500.0f}, spawned, openAir);
            stepEntity(blaze, far, 0.05f);
        }
        CHECK(blaze.charge() < 0.05f && !blaze.shooting(), "and cools down when it loses the player");
    }

    // --- a hit spoils the burst ----------------------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        for (int i = 0; i < 400 && !blaze.shooting(); ++i) stepEntity(blaze, context, 0.05f);
        CHECK(blaze.shooting(), "it starts to shoot");
        CHECK(blaze.hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f}) && !blaze.shooting(), "a hit cancels the burst");
        const int before = count(spawned, EntityType::BlazeFireball);
        for (int i = 0; i < 20; ++i) stepEntity(blaze, context, 0.05f);   // 1 second
        CHECK(count(spawned, EntityType::BlazeFireball) == before, "and it does not shoot while it backs off");
    }

    // --- enraged below half health: bursts of 5 -------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned, openAir);
        CHECK(!blaze.enraged(), "a healthy blaze is not enraged");
        for (int hit = 0; hit < 3; ++hit) {
            blaze.hurt(4.0f, Vec3{});
            for (int i = 0; i < 10; ++i) stepEntity(blaze, context, 0.05f);   // the hurt pause ends
        }
        CHECK(blaze.enraged() && !blaze.dying(), "at 8 of 20 health it is enraged");
        const std::size_t first = spawned.size();
        std::vector<int> shotFrames;
        for (int i = 0; i < 500; ++i) {   // 25 seconds
            stepEntity(blaze, context, 0.05f);
            while (shotFrames.size() + first < spawned.size()) shotFrames.push_back(i);
        }
        const std::vector<int> sizes = burstSizes(shotFrames);
        bool allFive = sizes.size() >= 2;
        for (std::size_t i = 0; i + 1 < sizes.size(); ++i) allFive = allFive && sizes[i] == 5;
        CHECK(allFive, "an enraged blaze shoots bursts of 5");
    }

    // --- it aims ahead of a moving player ---------------------------------------------------------
    {
        const Vec3 from{0.0f, 61.0f, 0.0f};
        const Vec3 eye{10.0f, 61.55f, 0.0f};
        const Vec3 still = NetherBlaze::aimPoint(from, eye, Vec3{0.0f, 0.0f, 0.0f}, 11.0f);
        CHECK(still.x == eye.x && still.y == eye.y && still.z == eye.z, "it aims straight at a player who stands still");
        const Vec3 running = NetherBlaze::aimPoint(from, eye, Vec3{0.0f, 0.0f, 5.0f}, 11.0f);
        std::printf("aim point for a player running at 5 blocks per second across its line of fire: z = %.2f\n", running.z);
        CHECK(running.z > 2.0f && running.z < 4.0f && running.x == eye.x, "it aims ahead of a player running across its line of fire");
        const Vec3 far = NetherBlaze::aimPoint(from, Vec3{100.0f, 61.55f, 0.0f}, Vec3{0.0f, 0.0f, 5.0f}, 11.0f);
        CHECK(far.z <= 5.0f * 0.64f + 0.001f, "the lead never grows beyond 0.64 s of the player's movement");
        const Vec3 jumping = NetherBlaze::aimPoint(from, eye, Vec3{0.0f, 8.0f, 0.0f}, 11.0f);
        CHECK(jumping.y - eye.y < 8.0f * 0.8f * 0.5f + 0.001f && jumping.y > eye.y, "it leads only half as much up and down");
    }

    // --- it keeps up with a player who runs away ----------------------------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        float distance = 0.0f;
        for (int i = 0; i < 360; ++i) {   // the player runs along +z at 5 blocks per second
            const Vec3 player{10.0f, 60.0f, -22.0f + 0.25f * static_cast<float>(i)};
            const EntityContext context = makeContext(player, spawned, openAir);
            stepEntity(blaze, context, 0.05f);
            const float dx = blaze.position().x - player.x;
            const float dz = blaze.position().z - player.z;
            distance = std::sqrt(dx * dx + dz * dz);
        }
        std::printf("distance to a player who has run 90 blocks: %.1f\n", distance);
        CHECK(distance < 16.0f, "it keeps up with a player who runs away (it hurries when it falls behind)");
        CHECK(count(spawned, EntityType::BlazeFireball) >= 3, "and shoots at them while they run");
    }

    // --- a wall between them: no line of sight, no shooting -----------------------------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{12.0f, 60.0f, 0.0f}, spawned,
                                                  [](int x, int, int) { return x == 6; });
        for (int i = 0; i < 400; ++i) stepEntity(blaze, context, 0.05f);
        CHECK(count(spawned, EntityType::BlazeFireball) == 0, "behind a wall it does not shoot");
        CHECK(blaze.position().x < 6.0f, "and it cannot fly through the wall");
    }

    // --- hurt and death -------------------------------------------------------------------------
    {
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        CHECK(blaze.hurt(4.0f, Vec3{1.0f, 0.0f, 0.0f}), "a hit lands");
        CHECK(!blaze.hurt(4.0f, Vec3{}), "but not twice in the same instant");
        Spawned spawned;
        const EntityContext context = makeContext(Vec3{30.0f, 60.0f, 0.0f}, spawned, openAir);
        for (int hit = 0; hit < 4; ++hit) {
            for (int i = 0; i < 10; ++i) stepEntity(blaze, context, 0.05f);   // the hurt pause ends
            blaze.hurt(4.0f, Vec3{});
        }
        CHECK(blaze.dying() && blaze.isAlive(), "five hits of 4 start its death (20 health)");
        const std::vector<MobSound> sounds = blaze.takeSounds();
        bool hurtSound = false;
        bool deathSound = false;
        for (const MobSound sound : sounds) {
            hurtSound = hurtSound || sound == MobSound::Hurt;
            deathSound = deathSound || sound == MobSound::Death;
        }
        CHECK(hurtSound && deathSound, "it cries out when hurt and when it dies");
        for (int i = 0; i < 40; ++i) stepEntity(blaze, context, 0.05f);
        CHECK(!blaze.isAlive(), "and it is gone after a moment");
    }

    // --- the small fireball -----------------------------------------------------------------------
    {
        // Ground below y = 60, a wall from x = 5 on: the ball burns the ground in front of it.
        Spawned spawned;
        const EntityContext context = makeContext(Vec3{50.0f, 60.0f, 50.0f}, spawned,
                                                  [](int x, int y, int) { return x >= 5 || y < 60; });
        NetherBlazeFireball ball(Vec3{0.0f, 60.0f, 0.5f}, Vec3{11.0f, 0.0f, 0.0f});
        for (int i = 0; i < 40 && ball.isAlive(); ++i) ball.think(0.05f, context);
        CHECK(!ball.isAlive(), "a fireball that hits a wall is gone");
        CHECK(count(spawned, EntityType::Flame) == 1, "and it sets the ground on fire");
        if (!spawned.empty()) {
            const Vec3 at = spawned[0]->position();
            CHECK(at.x > 3.0f && at.x < 5.0f && at.y >= 59.5f && at.y <= 60.5f, "the flame burns right in front of the wall");
        }
    }
    {
        Spawned spawned;
        float damage = 0.0f;
        EntityContext context = makeContext(Vec3{5.0f, 60.0f, 0.0f}, spawned,
                                            [](int, int y, int) { return y < 60; });
        context.damagePlayer = [&damage](float amount, Vec3) { damage += amount; };
        NetherBlazeFireball ball(Vec3{0.0f, 60.6f, 0.0f}, Vec3{11.0f, 0.0f, 0.0f});
        for (int i = 0; i < 40 && ball.isAlive(); ++i) ball.think(0.05f, context);
        CHECK(!ball.isAlive() && damage == NetherBlazeFireball::Damage, "a fireball that hits the player hurts them once");
        CHECK(count(spawned, EntityType::Flame) == 0, "and does not start a fire");
    }
    {
        NetherBlazeFireball ball(Vec3{0.0f, 60.0f, 0.0f}, Vec3{11.0f, 0.0f, 0.0f});
        CHECK(ball.hurt(1.0f, Vec3{-1.0f, 0.0f, 0.0f}) && ball.reflected(), "a hit sends the fireball back");
        const Vec3 v = ball.velocity();
        CHECK(std::fabs(v.x + NetherBlazeFireball::ReflectedSpeed) < 0.01f, "faster than it came");
        CHECK(!ball.hurt(1.0f, Vec3{}), "a blow with no direction does nothing");
    }

    // --- the model ---------------------------------------------------------------------------------
    {
        BlazePose pose;
        pose.position = Vec3{3.0f, 60.0f, 4.0f};
        pose.heading = 1.0f;
        pose.time = 2.5f;
        pose.spin = 2.5f;
        const std::vector<MobVertex> vertices = NetherBlazeModel::buildVertices(pose);
        CHECK(vertices.size() == 13u * 36u, "a head and twelve rods: 13 boxes of 36 vertices");
        bool ok = true;
        for (const MobVertex& v : vertices) {
            ok = ok && std::isfinite(v.x) && std::isfinite(v.y) && std::isfinite(v.z)
                && v.u >= 0.0f && v.u <= 1.0f && v.v >= 0.0f && v.v <= 1.0f;
        }
        CHECK(ok, "every vertex is finite and its texture coordinates lie inside the skin");
        float top = -1000.0f;
        float bottom = 1000.0f;
        for (const MobVertex& v : vertices) {
            top = std::max(top, v.y);
            bottom = std::min(bottom, v.y);
        }
        CHECK(bottom > 60.0f && top < 60.0f + NetherBlaze::Height + 0.1f, "the whole model stands inside its 1.8 block body");
        bool sameColour = true;
        for (const MobVertex& v : vertices) {
            sameColour = sameColour && v.r == vertices[0].r && v.g == vertices[0].g && v.b == vertices[0].b;
        }
        CHECK(sameColour, "it glows: every face has the same brightness (no shading)");
        BlazePose dead = pose;
        dead.dying = 1.0f;
        CHECK(NetherBlazeModel::buildVertices(dead)[0].r < vertices[0].r, "a dying blaze is dimmer");
        BlazePose hot = pose;
        hot.charge = 1.0f;
        const MobVertex hotVertex = NetherBlazeModel::buildVertices(hot)[0];
        CHECK(hotVertex.g < vertices[0].g && hotVertex.b < hotVertex.g, "a hot blaze is red-orange");
        CHECK(vertices[0].r <= 1.0f && hotVertex.r <= 1.0f, "colours stay at or below 1 (the shader treats more as a plant marker)");
        BlazePose faster = pose;
        faster.spin = 3.0f;
        const std::vector<MobVertex> moved = NetherBlazeModel::buildVertices(faster);
        bool rodsMoved = false;
        for (std::size_t i = 36; i < vertices.size(); ++i) {
            rodsMoved = rodsMoved || std::fabs(moved[i].x - vertices[i].x) > 0.001f;
        }
        CHECK(rodsMoved && moved[0].x == vertices[0].x, "the spin moves the rods and not the head");
    }

    // --- the little blaze in a cage ----------------------------------------------------------------
    {
        const float cellX = 5.0f;
        const float cellY = 10.0f;
        const float cellZ = 7.0f;
        NetherSpawnerBlaze cage(Vec3{cellX + 0.5f, cellY + NetherSpawnerBlaze::FeetAboveCell, cellZ + 0.5f});
        CHECK(cage.type() == EntityType::SpawnerBlaze, "the cage blaze has its own entity type");
        CHECK(!cage.canBeHit() && !cage.usesPhysics() && !cage.affectedByGravity(),
              "it cannot be hit and does not move: a click goes to the spawner block");
        cage.update(1.7f, Vec3{});
        const std::vector<MobVertex> vertices = NetherBlazeModel::buildVertices(cage.pose());
        bool inside = true;
        for (const MobVertex& v : vertices) {
            inside = inside && v.x > cellX && v.x < cellX + 1.0f && v.z > cellZ && v.z < cellZ + 1.0f
                && v.y > cellY && v.y < cellY + 1.0f;
        }
        CHECK(inside, "the little blaze fits inside the cage, which is one block");
        const std::vector<MobVertex> later = [&] { cage.update(0.3f, Vec3{}); return NetherBlazeModel::buildVertices(cage.pose()); }();
        CHECK(later[40].x != vertices[40].x || later[40].z != vertices[40].z, "and it spins");
        Spawned spawned;
        const EntityContext near = makeContext(Vec3{cellX, cellY, cellZ}, spawned, openAir);
        cage.think(0.05f, near);
        CHECK(cage.isAlive(), "it stays while the player is near");
        const EntityContext far = makeContext(Vec3{cellX + 100.0f, cellY, cellZ}, spawned, openAir);
        cage.think(0.05f, far);
        CHECK(!cage.isAlive(), "and it goes away when the player is far (safety net)");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
'''

# ---------------------------------------------------------------------------------------
# The spawner logic in NetherGame.cpp (replaces the block of apply_nether_blaze.py)
# ---------------------------------------------------------------------------------------

SPAWNER_BEGIN = "        // --- blaze spawner begin ------------------------------------------------"
SPAWNER_END = "        // --- blaze spawner end --------------------------------------------------"

SPAWNER_LOGIC = r'''        // --- blaze spawner begin ------------------------------------------------
        {
            // Blaze spawner blocks (in the towers of the Nether Fortress) release blazes
            // while the player is close. All the numbers are here.
            struct BlazeSpawnerSettings {
                int activationRange = 16;    // blocks: a spawner works while you are this close
                float firstDelay = 1.5f;     // seconds after it wakes up
                float minDelay = 8.0f;       // seconds between two releases
                float maxDelay = 20.0f;
                int minCount = 1;            // blazes per release
                int maxCount = 3;
                int spawnRadius = 3;         // blocks around the spawner, horizontally
                int maxNearSpawner = 6;      // blazes within 10 blocks of one spawner
                int maxInWorld = 12;         // blazes alive anywhere, all spawners together
            };
            constexpr BlazeSpawnerSettings settings{};

            const auto random01 = [&]() {
                mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
            };
            const auto isEntity = [](nether::NetherEntity* mob, nether::EntityType type) {
                return mob != nullptr && mob->isAlive() && mob->type() == type;
            };

            // The spawners near the player are looked for once a second; each one keeps its
            // own timer. A little blaze spins inside the cage of every spawner in range.
            blazeScanTimer -= deltaTime;
            if (blazeScanTimer <= 0.0f) {
                blazeScanTimer = 1.0f;
                std::vector<BlazeSpawnerState> found;
                if (blazeSpawnersEnabled) {
                    const int range = settings.activationRange;
                    const int centerX = static_cast<int>(std::floor(feet.x));
                    const int centerY = static_cast<int>(std::floor(feet.y));
                    const int centerZ = static_cast<int>(std::floor(feet.z));
                    for (int x = centerX - range; x <= centerX + range; ++x) {
                        for (int z = centerZ - range; z <= centerZ + range; ++z) {
                            for (int y = std::max(1, centerY - range);
                                 y <= std::min(nether::Chunk::Height - 2, centerY + range); ++y) {
                                if (blockAt(chunks, x, y, z) != nether::Block::BlazeSpawner) continue;
                                const float dx = static_cast<float>(x) + 0.5f - feet.x;
                                const float dy = static_cast<float>(y) + 0.5f - feet.y;
                                const float dz = static_cast<float>(z) + 0.5f - feet.z;
                                if (dx * dx + dy * dy + dz * dz > static_cast<float>(range * range)) continue;
                                float timer = settings.firstDelay;   // a spawner that has just woken up
                                for (const BlazeSpawnerState& known : blazeSpawners) {
                                    if (known.x == x && known.y == y && known.z == z) timer = known.timer;
                                }
                                found.push_back({x, y, z, timer});
                            }
                        }
                    }
                }
                blazeSpawners.swap(found);

                // The little blazes: one per spawner in range, none without a spawner.
                const auto sitsIn = [](const nether::NetherEntity* mob, const BlazeSpawnerState& spawner) {
                    return std::abs(mob->position().x - (static_cast<float>(spawner.x) + 0.5f)) < 0.6f
                        && std::abs(mob->position().z - (static_cast<float>(spawner.z) + 0.5f)) < 0.6f
                        && std::abs(mob->position().y - (static_cast<float>(spawner.y) + 0.05f)) < 0.6f;
                };
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (!isEntity(mob, nether::EntityType::SpawnerBlaze)) continue;
                    bool stillThere = false;
                    for (const BlazeSpawnerState& spawner : blazeSpawners) {
                        stillThere = stillThere || sitsIn(mob, spawner);
                    }
                    if (!stillThere) mob->kill();
                }
                for (const BlazeSpawnerState& spawner : blazeSpawners) {
                    bool hasCageBlaze = false;
                    for (std::size_t i = 0; i < entities.size() && !hasCageBlaze; ++i) {
                        auto* mob = entities.at(i);
                        hasCageBlaze = isEntity(mob, nether::EntityType::SpawnerBlaze) && sitsIn(mob, spawner);
                    }
                    if (hasCageBlaze) continue;
                    auto cageBlaze = entityRegistry.create(
                        nether::EntityType::SpawnerBlaze,
                        nether::Vec3{static_cast<float>(spawner.x) + 0.5f,
                                     static_cast<float>(spawner.y) + 0.05f,
                                     static_cast<float>(spawner.z) + 0.5f});
                    if (cageBlaze) entities.add(std::move(cageBlaze));
                }
            }

            if (blazeSpawnersEnabled) {
                for (BlazeSpawnerState& spawner : blazeSpawners) {
                    spawner.timer -= deltaTime;
                    if (spawner.timer > 0.0f) continue;
                    spawner.timer = settings.minDelay + random01() * (settings.maxDelay - settings.minDelay);

                    int blazesNear = 0;
                    int blazesInWorld = 0;
                    for (std::size_t i = 0; i < entities.size(); ++i) {
                        auto* mob = entities.at(i);
                        if (!isEntity(mob, nether::EntityType::Blaze)) continue;
                        ++blazesInWorld;
                        const float dx = mob->position().x - (static_cast<float>(spawner.x) + 0.5f);
                        const float dy = mob->position().y - static_cast<float>(spawner.y);
                        const float dz = mob->position().z - (static_cast<float>(spawner.z) + 0.5f);
                        if (std::abs(dx) < 10.0f && std::abs(dz) < 10.0f && std::abs(dy) < 6.0f) ++blazesNear;
                    }
                    const int room = std::min(settings.maxNearSpawner - blazesNear,
                                              settings.maxInWorld - blazesInWorld);
                    if (room <= 0) continue;
                    const int wanted = std::min(
                        settings.minCount + static_cast<int>(
                            random01() * static_cast<float>(settings.maxCount - settings.minCount + 1)),
                        room);
                    const int side = 2 * settings.spawnRadius + 1;
                    int released = 0;
                    for (int attempt = 0; attempt < 24 && released < wanted; ++attempt) {
                        const int x = spawner.x - settings.spawnRadius
                            + static_cast<int>(random01() * static_cast<float>(side));
                        const int z = spawner.z - settings.spawnRadius
                            + static_cast<int>(random01() * static_cast<float>(side));
                        const int y = spawner.y - 1 + static_cast<int>(random01() * 4.0f);
                        if (solidAt(x, y, z) || solidAt(x, y + 1, z)
                            || nether::isLiquid(blockAt(chunks, x, y, z))
                            || nether::isLiquid(blockAt(chunks, x, y + 1, z))) continue;
                        auto blaze = entityRegistry.create(
                            nether::EntityType::Blaze,
                            nether::Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.05f,
                                         static_cast<float>(z) + 0.5f});
                        if (blaze) {
                            entities.add(std::move(blaze));
                            ++released;
                        }
                    }
                    if (released > 0) {
                        std::cout << "[Nether] a blaze spawner released " << released << " blaze(s) ("
                                  << blazesInWorld + released << " in the world)\n";
                    }
                }
            }
        }
        // --- blaze spawner end --------------------------------------------------
'''

# ---------------------------------------------------------------------------------------
# Patches of existing files
# ---------------------------------------------------------------------------------------

PATCHES = {
    'nether/NetherChunk.hpp': [
        (r'''        || block == Block::SoulFire;''',
         r'''        || block == Block::SoulFire || block == Block::BlazeSpawner;'''),
    ],
    'nether/entities/EntityType.hpp': [
        (r'''    BlazeFireball,
    Count
};''',
         r'''    BlazeFireball,
    SpawnerBlaze,
    Count
};'''),
    ],
    'nether/entities/NetherEntityRegistration.cpp': [
        (r'''#include "../entity/projectile/fireball/NetherBlazeFireball.hpp"
''',
         r'''#include "../entity/projectile/fireball/NetherBlazeFireball.hpp"
#include "../entity/hostile/blaze/NetherSpawnerBlaze.hpp"
'''),
        (r'''                return NetherFireballModel::buildVertices(
                    static_cast<const NetherBlazeFireball&>(entity).pose());
            },
            {}
        }
    );
''',
         r'''                return NetherFireballModel::buildVertices(
                    static_cast<const NetherBlazeFireball&>(entity).pose());
            },
            {}
        }
    );

    // The little blaze spinning inside a blaze spawner's cage.
    entityRegistry.registerType(
        EntityType::SpawnerBlaze,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherSpawnerBlaze>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::SpawnerBlaze,
        EntityRenderDefinition{
            entityTexture("blaze", "blaze.png"),
            [](const NetherEntity& entity) {
                return NetherBlazeModel::buildVertices(
                    static_cast<const NetherSpawnerBlaze&>(entity).pose());
            },
            {}
        }
    );
'''),
    ],
    'nether/CMakeLists.txt': [
        (r'''    entity/hostile/blaze/NetherBlaze.cpp
    entity/projectile/fireball/NetherFireball.cpp
''',
         r'''    entity/hostile/blaze/NetherBlaze.cpp
    entity/hostile/blaze/NetherSpawnerBlaze.cpp
    entity/projectile/fireball/NetherFireball.cpp
'''),
        (r'''    entity/hostile/blaze/NetherBlazeModel.cpp
    entity/projectile/fireball/NetherBlazeFireball.cpp
)''',
         r'''    entity/hostile/blaze/NetherBlazeModel.cpp
    entity/hostile/blaze/NetherSpawnerBlaze.cpp
    entity/projectile/fireball/NetherBlazeFireball.cpp
)'''),
    ],
    'tests/NetherWorldTests.cpp': [
        (r'''                     "the blaze spawner is a solid block with the cage texture");
''',
         r'''                     "the blaze spawner is a solid block with the cage texture");
    passed &= expect(nether::emitsLight(nether::Block::BlazeSpawner),
                     "the blaze spawner cage emits light");
'''),
    ],
    'nether/NetherGame.cpp': [
        (r'''    float blazeScanTimer = 0.0f;
''',
         r'''    float blazeScanTimer = 0.0f;
    bool blazeSpawnersEnabled = true;
    bool previousToggleSpawnersKey = false;
    bool previousForceSpawnKey = false;
'''),
        (r'''            const bool spawnBlazeKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
''',
         r'''            const bool spawnBlazeKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
            const bool toggleSpawnersKey = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS;
            const bool forceSpawnKey = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;
'''),
        (r'''            if (spawnBlazeKey && !previousSpawnBlazeKey) {
                spawnInFront(nether::EntityType::Blaze, 0.6f, 5.0f);
            }
''',
         r'''            if (spawnBlazeKey && !previousSpawnBlazeKey) {
                spawnInFront(nether::EntityType::Blaze, 0.6f, 5.0f);
            }
            // V: blaze spawners on/off. J: the spawners in range release blazes now.
            if (toggleSpawnersKey && !previousToggleSpawnersKey) {
                blazeSpawnersEnabled = !blazeSpawnersEnabled;
                blazeScanTimer = 0.0f;   // apply at once
                std::cout << "[Nether] blaze spawners " << (blazeSpawnersEnabled ? "ON" : "OFF")
                          << " (" << blazeSpawners.size() << " in range)\n";
            }
            if (forceSpawnKey && !previousForceSpawnKey) {
                for (BlazeSpawnerState& spawner : blazeSpawners) spawner.timer = 0.0f;
                std::cout << "[Nether] " << blazeSpawners.size()
                          << " blaze spawner(s) in range release blazes now\n";
            }
'''),
        (r'''            previousSpawnBlazeKey = spawnBlazeKey;
''',
         r'''            previousSpawnBlazeKey = spawnBlazeKey;
            previousToggleSpawnersKey = toggleSpawnersKey;
            previousForceSpawnKey = forceSpawnKey;
'''),
    ],
}


# ---------------------------------------------------------------------------------------

def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def all_backed_up():
    return sorted(set(PATCHES) | set(REPLACED_FILES))


def restore():
    restored = 0
    for relative in all_backed_up():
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
    print(f"Done: {restored} file(s) restored.")


def replace_between(text, begin, end, new_block):
    """Replaces the lines from the begin marker to the end marker (both included)."""
    if text.count(begin) != 1 or text.count(end) != 1:
        return None
    start = text.index(begin)
    stop = text.index(end) + len(end)
    if stop <= start:
        return None
    if text[stop:stop + 1] == "\n":
        stop += 1
    return text[:start] + new_block + text[stop:]


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    blaze_cpp = ROOT / BLAZE_DIR / "NetherBlaze.cpp"
    if not blaze_cpp.is_file() or "BlazeSpawner" not in (ROOT / "nether" / "NetherChunk.hpp").read_text():
        fail("apply_nether_blaze.py must be applied first")
    if "orbitDirection" in blaze_cpp.read_text():
        fail("this looks applied already. Use --restore first to redo it.")
    existing = [r for r in all_backed_up() if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    existing += [r for r in NEW_FILES if (ROOT / r).exists()]
    if existing:
        fail("files already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")
    for relative in REPLACED_FILES:
        if not (ROOT / relative).is_file():
            fail(f"missing file: {relative}")

    results = {}
    for relative, replacements in PATCHES.items():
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

    game = results["nether/NetherGame.cpp"]
    replaced = replace_between(game, SPAWNER_BEGIN, SPAWNER_END, SPAWNER_LOGIC)
    if replaced is None:
        fail("nether/NetherGame.cpp: the blaze spawner block (between its begin and end comment "
             "lines) was not found exactly once. Did you edit it? Send me the file.")
    results["nether/NetherGame.cpp"] = replaced

    for relative, content in results.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"updated {relative}")
    for relative, content in REPLACED_FILES.items():
        path = ROOT / relative
        backup = path.with_name(path.name + SUFFIX)
        backup.write_bytes(path.read_bytes())
        path.write_text(content)
        print(f"replaced {relative}")
    for relative, content in NEW_FILES.items():
        path = ROOT / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
        print(f"wrote {relative}")

    print("\nDone. Re-run cmake (new source file): cmake -S nether -B build_nether, then rebuild.")
    print("In the game: U (fortress), the tower 20 blocks east has the spawner; V = spawners on/off,")
    print("J = release blazes now, B = a blaze in front of you.")
    print("To undo: python3 apply_nether_blaze_improve.py --restore")


if __name__ == "__main__":
    main()
