#!/usr/bin/env python3
"""Nether Blaze mob + Blaze Spawner in the Nether Fortress.

Run from the project root (the folder that contains nether/ and tests/), AFTER
apply_nether_fossils.py, apply_nether_soulfire.py and apply_nether_soulfire_anim.py:

    python3 apply_nether_blaze.py            # apply
    python3 apply_nether_blaze.py --restore  # undo, using the .before_nether_blaze backups

NEW FILES
  nether/entity/hostile/blaze/NetherBlaze.hpp/.cpp        the mob
  nether/entity/hostile/blaze/NetherBlazeModel.hpp/.cpp   head + 12 orbiting rods (blaze.png, 64x32)
  nether/entity/projectile/fireball/NetherBlazeFireball.hpp/.cpp   the small fireball
  tests/NetherBlazeTests.cpp                              AI, fireball and model tests

CHANGED FILES
  tests/NetherWorldTests.cpp     also fixes "Basalt Deltas surfaces are basalt and blackstone", which
                                 already failed before this script: the start fortress's brick floors
                                 were counted as delta terrain (they no longer are)
  nether/NetherChunk.hpp         block BlazeSpawner (takes 2.5 s to mine)
  nether/NetherTextureAtlas.hpp  tile SpawnerCage (spawner.png)
  nether/generate_atlas.py       the spawner texture
  nether/NetherFortress.cpp      the tower next to the middle platform is always a "blaze tower";
                                 other towers get one with a 30 % chance. A blaze tower has a
                                 3x3 brick pedestal and the spawner on top of it, in the middle.
  nether/NetherSound.cpp         blaze sounds (breathe = idle, hit = hurt, death; the shot reuses
                                 the Ghast fireball sound); bone block / spawner / soul fire block
                                 sounds (they were missing from the switch)
  nether/entities/EntityType.hpp           Blaze, BlazeFireball
  nether/entities/NetherEntityRegistration.cpp   both registered with their textures
  nether/entities/NetherEntityManager.cpp  blast damage skips the new fireball
  nether/entity/projectile_fwd.hpp         makeBlazeFireball
  nether/entity/projectile/fireball/NetherFireballModel.hpp/.cpp   a size field (small sprite)
  nether/NetherGame.cpp          spawner logic, key B = blaze in front of you, and the mesher no
                                 longer hides the faces next to a spawner (its cage is see-through)
  nether/CMakeLists.txt          sources, atlas dependency, nether_blaze_tests

GAMEPLAY
  A spawner works while you are within 16 blocks: every 8-20 s it releases 1-3 blazes within 3
  blocks of it, as long as fewer than 6 blazes are near. A blaze drifts about; when it sees you it
  circles at 5-9 blocks and shoots bursts of 3 small fireballs. They set the ground on fire where
  they land (a flame entity) and do 5 damage to the player (the Nether game only prints the damage
  until the player's health exists). Blazes have 20 health: 5 hits.
  Key U teleports to the fortress middle platform: the blaze tower is the one 20 blocks east.

Every changed file is first copied to <file>.before_nether_blaze (new files are removed again by
--restore). The textures nether/assets/textures/entity/blaze/blaze.png and
nether/assets/textures/block/spawner.png must exist; palette PNGs are converted to RGBA when
Pillow is installed (a note is printed otherwise).
"""

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SUFFIX = ".before_nether_blaze"
BLAZE_TEXTURE = ROOT / "nether" / "assets" / "textures" / "entity" / "blaze" / "blaze.png"
SPAWNER_TEXTURE = ROOT / "nether" / "assets" / "textures" / "block" / "spawner.png"


# ---------------------------------------------------------------------------------------
# New files
# ---------------------------------------------------------------------------------------

NEW_FILES = {}

NEW_FILES["nether/entity/hostile/blaze/NetherBlazeModel.hpp"] = r'''#pragma once

#include "../../../entities/NetherMobRenderer.hpp"
#include "../../../NetherPlayer.hpp"

#include <vector>

namespace nether {

struct BlazePose {
    Vec3 position{};            // feet
    float heading{0.0f};        // looks along (cos, sin) in (x, z)
    float time{0.0f};           // seconds alive: the rods orbit
    float hurtFlash{0.0f};      // 1 right after a hit, fades to 0
    float dying{0.0f};          // 0 alive .. 1 dead
};

class NetherBlazeModel {
public:
    // World-space vertices for the 64x32 Blaze skin: a head and 12 rods in three rings.
    static std::vector<MobVertex> buildVertices(const BlazePose& pose);
};

} // namespace nether
'''

NEW_FILES["nether/entity/hostile/blaze/NetherBlazeModel.cpp"] = r'''#include "NetherBlazeModel.hpp"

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

    // The model's origin is 1.5 blocks above the feet and y points down.
    const Pose root = entityPose(p.position, p.heading, 0.0f, 0.0f)
        * Pose::translation(Vec3{0.0f, 1.5f, 0.0f})
        * Pose::rotationZ(ModelPi);

    appendSkinBox(out, HeadBox, root * Pose::part(Vec3{0.0f, 0.0f, 0.0f}, 0.0f, 0.0f, 0.0f),
                  Sheet, r, g, b);

    // Twelve rods orbit the head in three rings of four, like the original.
    const float ticks = p.time * 20.0f;
    const float quarter = ModelPi * 0.5f;
    const float spread = 1.0f + 1.5f * dead;   // they drift apart while it dies
    const auto addRod = [&](float x, float y, float z) {
        appendSkinBox(out, RodBox, root * Pose::part(Vec3{x * spread, y, z * spread}, 0.0f, 0.0f, 0.0f),
                      Sheet, r, g, b);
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
    return out;
}

} // namespace nether
'''

NEW_FILES["nether/entity/hostile/blaze/NetherBlaze.hpp"] = r'''#pragma once

#include "NetherBlazeModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Blaze: a flying fire spirit of the Nether Fortress. It drifts about; when it
// sees you it circles around you and shoots bursts of three small fireballs.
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
    // True while it is in the middle of a burst of fireballs.
    bool shooting() const { return burstShotsLeft > 0; }
    BlazePose pose() const;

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
    float hurtTimer{0.0f};
    bool isDying{false};
    float deathTime{0.0f};

    Vec3 target{};
    bool hasTarget{false};
    float targetTimer{0.0f};
    float stuckTimer{0.0f};
    Vec3 lastPosition{};

    bool sawPlayer{false};
    float circleAngle{0.0f};
    float circleRadius{7.0f};
    float circleTimer{0.0f};
    int burstShotsLeft{0};
    float shotTimer{0.0f};
    float cooldown{2.0f};
    float idleTimer{6.0f};
};

} // namespace nether
'''

NEW_FILES["nether/entity/hostile/blaze/NetherBlaze.cpp"] = r'''#include "NetherBlaze.hpp"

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
constexpr float ShotInterval = 0.35f;
constexpr int BurstShots = 3;
constexpr float FireballSize = 0.5f;       // NetherBlazeFireball::Size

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

void NetherBlaze::turnTowards(float targetHeading, float deltaTime) {
    const float difference = wrapAngle(targetHeading - heading);
    const float maxTurn = TurnSpeed * deltaTime;
    heading = wrapAngle(heading + std::clamp(difference, -maxTurn, maxTurn));
    yawDegrees = heading * 180.0f / ModelPi;
}

void NetherBlaze::update(float deltaTime, Vec3 playerPosition) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f) return;
    lifeTime += deltaTime;
    const float dx = playerPosition.x - feetPosition.x;
    const float dz = playerPosition.z - feetPosition.z;
    if (dx * dx + dz * dz > 0.0001f) turnTowards(std::atan2(dz, dx), deltaTime);
}

BlazePose NetherBlaze::pose() const {
    BlazePose p;
    p.position = feetPosition;
    p.heading = heading;
    p.time = lifeTime;
    p.hurtFlash = hurtTimer > 0.0f ? hurtTimer / HurtDuration : 0.0f;
    p.dying = isDying ? std::min(1.0f, deathTime / DeathDuration) : 0.0f;
    return p;
}

bool NetherBlaze::hurt(float damage, Vec3 impulse) {
    if (isDying || hurtTimer > 0.0f || !(damage > 0.0f)) return false;

    currentHealth = std::max(0.0f, currentHealth - damage);
    hurtTimer = HurtDuration;

    velocityVector.x += impulse.x * 0.5f;
    velocityVector.y += impulse.y * 0.3f;
    velocityVector.z += impulse.z * 0.5f;

    if (currentHealth <= 0.0f) {
        isDying = true;
        deathTime = 0.0f;
        burstShotsLeft = 0;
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

    if (sees) {
        // Circle around the player, hovering a little above their head.
        if (!sawPlayer) {
            circleAngle = std::atan2(-toPlayerZ, -toPlayerX);
            circleTimer = 0.0f;
        }
        turnTowards(std::atan2(toPlayerZ, toPlayerX), dt);

        circleTimer -= dt;
        if (circleTimer <= 0.0f) {
            circleTimer = ai::randomRange(1.5f, 3.5f);
            circleAngle += ai::randomRange(-1.3f, 1.3f);
            circleRadius = ai::randomRange(5.0f, 9.0f);
        }
        goal = Vec3{context.playerPosition.x + std::cos(circleAngle) * circleRadius,
                    std::clamp(context.playerEye.y + HoverAbove + 0.6f * std::sin(lifeTime * 1.3f),
                               MinFeetY, MaxFeetY),
                    context.playerPosition.z + std::sin(circleAngle) * circleRadius};
        if (pathClear(context, feetPosition, goal)) {
            hasGoal = true;
            speed = ChaseSpeed;
        } else {
            circleTimer = 0.0f;   // that spot is blocked: pick another next frame
        }
        hasTarget = false;

        // --- bursts of three fireballs ----------------------------------------------------
        if (burstShotsLeft > 0) {
            shotTimer -= dt;
            if (shotTimer <= 0.0f) {
                shotTimer = ShotInterval;
                --burstShotsLeft;
                if (burstShotsLeft == 0) cooldown = ai::randomRange(3.5f, 5.5f);
                if (context.spawn && playerDistance > 0.01f) {
                    float dx = toPlayerX / playerDistance + ai::randomRange(-0.04f, 0.04f);
                    float dy = toPlayerY / playerDistance + ai::randomRange(-0.04f, 0.04f);
                    float dz = toPlayerZ / playerDistance + ai::randomRange(-0.04f, 0.04f);
                    const float length = std::sqrt(dx * dx + dy * dy + dz * dz);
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
        } else {
            cooldown -= dt;
            if (cooldown <= 0.0f && playerDistance < ShootRange) {
                burstShotsLeft = BurstShots;
                shotTimer = 0.4f;
            }
        }
    } else {
        // Drift about the fortress.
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

NEW_FILES["nether/entity/projectile/fireball/NetherBlazeFireball.hpp"] = r'''#pragma once

#include "NetherFireballModel.hpp"
#include "../../../entities/NetherEntity.hpp"

namespace nether {

// A Blaze's small fireball. It flies straight, sets the ground on fire where it
// lands, and hurts the player or a mob it hits. Hitting it sends it back.
class NetherBlazeFireball final : public NetherEntity {
public:
    static constexpr float Size = 0.5f;
    static constexpr float ReflectedSpeed = 14.0f;
    static constexpr float Damage = 5.0f;

    // feet = bottom of the ball; velocity in blocks per second.
    NetherBlazeFireball(Vec3 feet, Vec3 velocity);

    EntityType type() const override { return EntityType::BlazeFireball; }

    void update(float deltaTime, Vec3 playerPosition) override;
    void think(float deltaTime, const EntityContext& context) override;
    bool hurt(float damage, Vec3 impulse) override;

    bool affectedByGravity() const override { return false; }
    bool usesPhysics() const override { return false; }

    bool reflected() const { return wasReflected; }
    FireballPose pose() const;

private:
    // Sets the ground on fire at the last free cell the ball passed through.
    void land(const EntityContext& context);

    float lifeLeft{6.0f};
    float spinTime{0.0f};
    bool wasReflected{false};
};

} // namespace nether
'''

NEW_FILES["nether/entity/projectile/fireball/NetherBlazeFireball.cpp"] = r'''#include "NetherBlazeFireball.hpp"

#include "../../projectile_fwd.hpp"

#include <algorithm>
#include <cmath>

namespace nether {

std::unique_ptr<NetherEntity> makeBlazeFireball(Vec3 feet, Vec3 velocity) {
    return std::make_unique<NetherBlazeFireball>(feet, velocity);
}

NetherBlazeFireball::NetherBlazeFireball(Vec3 feet, Vec3 velocity) : NetherEntity(feet) {
    entityWidth = Size;
    entityHeight = Size;
    velocityVector = velocity;
}

void NetherBlazeFireball::update(float deltaTime, Vec3 playerPosition) {
    (void)playerPosition;
    if (std::isfinite(deltaTime) && deltaTime > 0.0f) spinTime += deltaTime;
}

bool NetherBlazeFireball::hurt(float damage, Vec3 impulse) {
    (void)damage;
    const float length = std::sqrt(impulse.x * impulse.x + impulse.y * impulse.y
                                   + impulse.z * impulse.z);
    if (length < 0.1f) return false;

    // Knocked back along the blow, faster than it came.
    velocityVector = Vec3{impulse.x / length * ReflectedSpeed,
                          impulse.y / length * ReflectedSpeed,
                          impulse.z / length * ReflectedSpeed};
    wasReflected = true;
    lifeLeft = 6.0f;
    return true;
}

FireballPose NetherBlazeFireball::pose() const {
    FireballPose p;
    p.center = Vec3{feetPosition.x, feetPosition.y + Size * 0.5f, feetPosition.z};
    p.spin = spinTime * 7.0f;
    p.scale = 0.4f;   // a small sprite next to the Ghast's fireball
    return p;
}

void NetherBlazeFireball::land(const EntityContext& context) {
    if (!context.spawn || !context.solidAt) return;
    const int x = static_cast<int>(std::floor(feetPosition.x));
    const int z = static_cast<int>(std::floor(feetPosition.z));
    const int y = static_cast<int>(std::floor(feetPosition.y + Size * 0.5f));
    for (int drop = 0; drop <= 1; ++drop) {
        const int cellY = y - drop;
        if (context.solidAt(x, cellY, z) || !context.solidAt(x, cellY - 1, z)) continue;
        if (context.liquidAt && context.liquidAt(x, cellY, z)) continue;
        context.spawn(makeFlame(Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(cellY),
                                     static_cast<float>(z) + 0.5f}));
        return;
    }
}

void NetherBlazeFireball::think(float rawDelta, const EntityContext& context) {
    if (!std::isfinite(rawDelta) || rawDelta <= 0.0f) return;
    const float dt = std::min(rawDelta, 0.05f);
    spinTime += dt;

    lifeLeft -= dt;
    if (lifeLeft <= 0.0f) {
        kill();
        return;
    }

    // Fly in small steps so nothing is skipped over.
    const float speed = std::sqrt(velocityVector.x * velocityVector.x
                                  + velocityVector.y * velocityVector.y
                                  + velocityVector.z * velocityVector.z);
    const int steps = std::max(1, static_cast<int>(std::ceil(speed * dt / 0.25f)));
    const float stepTime = dt / static_cast<float>(steps);

    for (int i = 0; i < steps; ++i) {
        Vec3 next = feetPosition;
        next.x += velocityVector.x * stepTime;
        next.y += velocityVector.y * stepTime;
        next.z += velocityVector.z * stepTime;
        const Vec3 center{next.x, next.y + Size * 0.5f, next.z};

        // A block stops it: it burns where it was.
        if (context.solidAt
            && context.solidAt(static_cast<int>(std::floor(center.x)),
                               static_cast<int>(std::floor(center.y)),
                               static_cast<int>(std::floor(center.z)))) {
            land(context);
            kill();
            return;
        }

        const float reach = Size * 0.5f;

        // The player (a reflected ball passes through them).
        if (!wasReflected) {
            const float halfPlayer = Player::Width * 0.5f;
            const float nearestX = std::clamp(center.x, context.playerPosition.x - halfPlayer,
                                              context.playerPosition.x + halfPlayer);
            const float nearestY = std::clamp(center.y, context.playerPosition.y,
                                              context.playerPosition.y + Player::Height);
            const float nearestZ = std::clamp(center.z, context.playerPosition.z - halfPlayer,
                                              context.playerPosition.z + halfPlayer);
            const float px = center.x - nearestX;
            const float py = center.y - nearestY;
            const float pz = center.z - nearestZ;
            if (px * px + py * py + pz * pz <= reach * reach) {
                if (context.damagePlayer) {
                    const float flat = std::sqrt(velocityVector.x * velocityVector.x
                                                 + velocityVector.z * velocityVector.z);
                    const Vec3 away = flat > 0.001f
                        ? Vec3{velocityVector.x / flat, 0.0f, velocityVector.z / flat} : Vec3{};
                    context.damagePlayer(Damage, away);
                }
                feetPosition = next;
                kill();
                return;
            }
        }

        // Mobs: a Blaze's ball spares Blazes; a reflected one hits anything and
        // a Blaze it hits dies at once.
        if (context.damageMobsNear) {
            const int hit = wasReflected
                ? context.damageMobsNear(center, reach, 1000.0f, -1)
                : context.damageMobsNear(center, reach, Damage, static_cast<int>(EntityType::Blaze));
            if (hit > 0) {
                feetPosition = next;
                kill();
                return;
            }
        }

        feetPosition = next;
    }
}

} // namespace nether
'''

NEW_FILES["tests/NetherBlazeTests.cpp"] = r'''#include "entity/hostile/blaze/NetherBlaze.hpp"
#include "entity/hostile/blaze/NetherBlazeModel.hpp"
#include "entity/projectile/fireball/NetherBlazeFireball.hpp"
#include "entity/projectile_fwd.hpp"
#include "entities/NetherEntityPhysics.hpp"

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

}

int main() {
    // --- a Blaze that sees the player circles and shoots bursts of fireballs ----------------
    {
        Spawned spawned;
        NetherBlaze blaze(Vec3{0.0f, 60.0f, 0.0f});
        const EntityContext context = makeContext(Vec3{10.0f, 60.0f, 0.0f}, spawned,
                                                  [](int, int, int) { return false; });
        float lowest = 1000.0f;
        float highest = -1000.0f;
        for (int i = 0; i < 400; ++i) {   // 20 seconds
            stepEntity(blaze, context, 0.05f);
            lowest = std::min(lowest, blaze.position().y);
            highest = std::max(highest, blaze.position().y);
        }
        const int shots = count(spawned, EntityType::BlazeFireball);
        std::printf("fireballs in 20 s: %d\n", shots);
        CHECK(blaze.isAlive() && finite(blaze.position()), "the blaze stays alive and its position stays finite");
        CHECK(shots >= 3, "it shoots at a player it can see");
        CHECK(shots <= 24, "it does not spam fireballs: bursts of three with pauses in between");
        CHECK(!blaze.takeSounds().empty(), "it makes noises (breathing, shooting)");
        CHECK(lowest >= 36.0f - 0.5f && highest <= 110.0f + 0.5f, "it stays inside its flying band");
        bool speedsOk = true;
        for (const auto& entity : spawned) {
            if (entity->type() != EntityType::BlazeFireball) continue;
            const Vec3 v = entity->velocity();
            const float speed = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
            if (speed < 10.0f || speed > 12.0f) speedsOk = false;
        }
        CHECK(speedsOk, "its fireballs fly at about 11 blocks per second");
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
        const EntityContext context = makeContext(Vec3{30.0f, 60.0f, 0.0f}, spawned,
                                                  [](int, int, int) { return false; });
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
        BlazePose dead = pose;
        dead.dying = 1.0f;
        CHECK(NetherBlazeModel::buildVertices(dead)[0].r < vertices[0].r, "a dying blaze is dimmer");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
'''


# ---------------------------------------------------------------------------------------
# Patches of existing files: (old, new) pairs, each old must match exactly once
# ---------------------------------------------------------------------------------------

SPAWNER_LOGIC = r'''        // --- blaze spawner begin ------------------------------------------------
        {
            // Blaze spawner blocks (in the towers of the Nether Fortress) release blazes
            // while the player is within 16 blocks. The spawners near the player are
            // looked for once a second; each one keeps its own timer.
            constexpr int ScanRange = 16;
            constexpr int MaxBlazesNear = 6;
            const auto random01 = [&]() {
                mobSpawnRandom = mobSpawnRandom * 1664525u + 1013904223u;
                return static_cast<float>(mobSpawnRandom >> 8) / 16777216.0f;
            };
            blazeScanTimer -= deltaTime;
            if (blazeScanTimer <= 0.0f) {
                blazeScanTimer = 1.0f;
                std::vector<BlazeSpawnerState> found;
                const int centerX = static_cast<int>(std::floor(feet.x));
                const int centerY = static_cast<int>(std::floor(feet.y));
                const int centerZ = static_cast<int>(std::floor(feet.z));
                for (int x = centerX - ScanRange; x <= centerX + ScanRange; ++x) {
                    for (int z = centerZ - ScanRange; z <= centerZ + ScanRange; ++z) {
                        for (int y = std::max(1, centerY - ScanRange);
                             y <= std::min(nether::Chunk::Height - 2, centerY + ScanRange); ++y) {
                            if (blockAt(chunks, x, y, z) != nether::Block::BlazeSpawner) continue;
                            const float dx = static_cast<float>(x) + 0.5f - feet.x;
                            const float dy = static_cast<float>(y) + 0.5f - feet.y;
                            const float dz = static_cast<float>(z) + 0.5f - feet.z;
                            if (dx * dx + dy * dy + dz * dz > static_cast<float>(ScanRange * ScanRange)) continue;
                            float timer = 1.5f;   // a spawner that has just woken up
                            for (const BlazeSpawnerState& known : blazeSpawners) {
                                if (known.x == x && known.y == y && known.z == z) timer = known.timer;
                            }
                            found.push_back({x, y, z, timer});
                        }
                    }
                }
                blazeSpawners.swap(found);
            }
            for (BlazeSpawnerState& spawner : blazeSpawners) {
                spawner.timer -= deltaTime;
                if (spawner.timer > 0.0f) continue;
                spawner.timer = 8.0f + random01() * 12.0f;

                int blazesNear = 0;
                for (std::size_t i = 0; i < entities.size(); ++i) {
                    auto* mob = entities.at(i);
                    if (mob == nullptr || !mob->isAlive()
                        || mob->type() != nether::EntityType::Blaze) continue;
                    const float dx = mob->position().x - (static_cast<float>(spawner.x) + 0.5f);
                    const float dy = mob->position().y - static_cast<float>(spawner.y);
                    const float dz = mob->position().z - (static_cast<float>(spawner.z) + 0.5f);
                    if (std::abs(dx) < 10.0f && std::abs(dz) < 10.0f && std::abs(dy) < 6.0f) ++blazesNear;
                }
                const int wanted = std::min(1 + static_cast<int>(random01() * 3.0f),
                                            MaxBlazesNear - blazesNear);
                int released = 0;
                for (int attempt = 0; attempt < 24 && released < wanted; ++attempt) {
                    const int x = spawner.x - 3 + static_cast<int>(random01() * 7.0f);
                    const int z = spawner.z - 3 + static_cast<int>(random01() * 7.0f);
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
                    std::cout << "[Nether] a blaze spawner released " << released << " blaze(s)\n";
                }
            }
        }
        // --- blaze spawner end --------------------------------------------------
'''

PATCHES = {
    'nether/NetherChunk.hpp': [
        (r'''    SoulFire     // blue flame standing on soul sand / soul soil
};''',
         r'''    SoulFire,    // blue flame standing on soul sand / soul soil
    BlazeSpawner // iron cage on a pedestal in the towers of the Nether Fortress
};'''),
        (r'''    if (block == Block::AncientDebris) return 3.5f;
''',
         r'''    if (block == Block::AncientDebris) return 3.5f;
    if (block == Block::BlazeSpawner) return 2.5f;
'''),
    ],
    'nether/NetherTextureAtlas.hpp': [
        (r'''    BoneBlockTop,
    DestroyStage0,''',
         r'''    BoneBlockTop,
    SpawnerCage,
    DestroyStage0,'''),
        (r'''    case Block::SoulFire: return TextureTile::SoulFire;
''',
         r'''    case Block::SoulFire: return TextureTile::SoulFire;
    case Block::BlazeSpawner: return TextureTile::SpawnerCage;
'''),
    ],
    'nether/generate_atlas.py': [
        (r'''    ("block/bone_block_top.png", "Bone block top (axis end)"),
''',
         r'''    ("block/bone_block_top.png", "Bone block top (axis end)"),
    ("block/spawner.png", "Blaze spawner cage"),
'''),
    ],
    'nether/NetherFortress.cpp': [
        (r'''bool nodeIsTower(const Fortress& f, int gx, int gz) {
    if (gx == 0 && gz == 0) return false;   // the middle is an open platform to land on
    return hash(f.id, gx, gz, 0x3aU) % 100U < 45U;
}
''',
         r'''bool nodeIsTower(const Fortress& f, int gx, int gz) {
    if (gx == 0 && gz == 0) return false;   // the middle is an open platform to land on
    if (gx == 1 && gz == 0) return true;    // the blaze tower next to the middle, on the spine
    return hash(f.id, gx, gz, 0x3aU) % 100U < 45U;
}

// A blaze spawner stands in the middle of the tower next to the middle platform, and in
// about one other tower in three.
bool nodeHasSpawner(const Fortress& f, int gx, int gz) {
    if (!nodeIsTower(f, gx, gz)) return false;
    if (gx == 1 && gz == 0) return true;
    return hash(f.id, gx, gz, 0xb1a2eU) % 100U < 30U;
}
'''),
        (r'''    bool tower{false};
    // Edge:''',
         r'''    bool tower{false};
    bool spawner{false};   // a blaze spawner stands in the middle of this tower
    // Edge:'''),
        (r'''        column.tower = nodeIsTower(f, gx, gz);
''',
         r'''        column.tower = nodeIsTower(f, gx, gz);
        column.spawner = nodeHasSpawner(f, gx, gz);
'''),
        (r'''            } else {
                carve(chunk, localX, floor + 1, floor + 6, localZ);
            }
            put(chunk, localX, floor + 7, localZ, bricks);''',
         r'''            } else {
                carve(chunk, localX, floor + 1, floor + 6, localZ);
                if (c.spawner && std::max(std::abs(ox), std::abs(oz)) <= 1) {
                    // A blaze spawner on a small brick pedestal in the middle of the tower.
                    put(chunk, localX, floor + 1, localZ, bricks);
                    if (ox == 0 && oz == 0) put(chunk, localX, floor + 2, localZ, Block::BlazeSpawner);
                }
            }
            put(chunk, localX, floor + 7, localZ, bricks);'''),
    ],
    'nether/NetherSound.cpp': [
        (r'''    case Block::NetherBricks:
        material = SoundMaterial::Stone;
''',
         r'''    case Block::NetherBricks:
    case Block::BoneBlock:
    case Block::BoneBlockX:
    case Block::BoneBlockZ:
    case Block::BlazeSpawner:
        material = SoundMaterial::Stone;
'''),
        (r'''    case Block::Air:
    case Block::Lava:
        return false;
''',
         r'''    case Block::Air:
    case Block::Lava:
    case Block::SoulFire:
        return false;
'''),
        (r'''        {EntityType::Ghast, MobSound::Charge, "ghast", "charge"},
    };''',
         r'''        {EntityType::Ghast, MobSound::Charge, "ghast", "charge"},
        // Blaze: breathe1-4, hit1-4, death in <nether audio>/entity/blaze; the shot
        // reuses the Ghast's fireball sound (the first folder that has it wins).
        {EntityType::Blaze, MobSound::Idle, "blaze", "breathe"},
        {EntityType::Blaze, MobSound::Hurt, "blaze", "hit"},
        {EntityType::Blaze, MobSound::Death, "blaze", "death"},
        {EntityType::Blaze, MobSound::Attack, "gast", "fireball"},
        {EntityType::Blaze, MobSound::Attack, "ghast", "fireball"},
    };'''),
    ],
    'nether/entities/EntityType.hpp': [
        (r'''    Flame,
    Count
};''',
         r'''    Flame,
    Blaze,
    BlazeFireball,
    Count
};'''),
    ],
    'nether/entities/NetherEntityRegistration.cpp': [
        (r'''#include "../entity/projectile/fireball/NetherFireballModel.hpp"
''',
         r'''#include "../entity/projectile/fireball/NetherFireballModel.hpp"
#include "../entity/hostile/blaze/NetherBlaze.hpp"
#include "../entity/hostile/blaze/NetherBlazeModel.hpp"
#include "../entity/projectile/fireball/NetherBlazeFireball.hpp"
'''),
        (r'''            entityTexture("flame", "fire_sheet.png"),
            [](const NetherEntity& entity) {
                return NetherFlameModel::buildVertices(
                    static_cast<const NetherFlame&>(entity).pose());
            },
            {}
        }
    );
''',
         r'''            entityTexture("flame", "fire_sheet.png"),
            [](const NetherEntity& entity) {
                return NetherFlameModel::buildVertices(
                    static_cast<const NetherFlame&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::Blaze,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherBlaze>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::Blaze,
        EntityRenderDefinition{
            entityTexture("blaze", "blaze.png"),
            [](const NetherEntity& entity) {
                return NetherBlazeModel::buildVertices(
                    static_cast<const NetherBlaze&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::BlazeFireball,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherBlazeFireball>(position, Vec3{});
        }
    );

    // The small fireball uses the Ghast fireball's sprite, drawn smaller.
    renderRegistry.registerRenderer(
        EntityType::BlazeFireball,
        EntityRenderDefinition{
            entityTexture("fireball", "fireball.png"),
            [](const NetherEntity& entity) {
                return NetherFireballModel::buildVertices(
                    static_cast<const NetherBlazeFireball&>(entity).pose());
            },
            {}
        }
    );
'''),
    ],
    'nether/entities/NetherEntityManager.cpp': [
        (r'''        if (type == EntityType::Fireball || static_cast<int>(type) == skipType) continue;''',
         r'''        if (type == EntityType::Fireball || type == EntityType::BlazeFireball
            || static_cast<int>(type) == skipType) continue;'''),
    ],
    'nether/entity/projectile_fwd.hpp': [
        (r'''std::unique_ptr<NetherEntity> makeGhastFireball(Vec3 feet, Vec3 velocity);
''',
         r'''std::unique_ptr<NetherEntity> makeGhastFireball(Vec3 feet, Vec3 velocity);
// A Blaze's small fireball (feet = bottom of the ball).
std::unique_ptr<NetherEntity> makeBlazeFireball(Vec3 feet, Vec3 velocity);
'''),
    ],
    'nether/entity/projectile/fireball/NetherFireballModel.hpp': [
        (r'''    bool exploding{false};
};''',
         r'''    bool exploding{false};
    float scale{1.0f};          // 1 = the Ghast's fireball, less = a smaller sprite
};'''),
    ],
    'nether/entity/projectile/fireball/NetherFireballModel.cpp': [
        (r'''    float half = SpriteSize * 0.5f;
    float r = 1.0f;''',
         r'''    float half = SpriteSize * 0.5f * p.scale;
    float r = 1.0f;'''),
    ],
    'nether/NetherGame.cpp': [
        (r'''    float ghastSpawnTimer = 6.0f;
''',
         r'''    float ghastSpawnTimer = 6.0f;
    bool previousSpawnBlazeKey = false;
    float blazeScanTimer = 0.0f;
    struct BlazeSpawnerState { int x; int y; int z; float timer; };
    std::vector<BlazeSpawnerState> blazeSpawners;
'''),
        (r'''                    if (nether::isSolidBlock(neighbour)
                        || (nether::isLiquid(neighbour)''',
         r'''                    // A blaze spawner's cage is see-through: the faces next to it stay.
                    if ((nether::isSolidBlock(neighbour)
                         && neighbour != nether::Block::BlazeSpawner)
                        || (nether::isLiquid(neighbour)'''),
        (r'''        // --- ghast spawner end --------------------------------------------------
''',
         r'''        // --- ghast spawner end --------------------------------------------------

''' + SPAWNER_LOGIC),
        (r'''            const bool spawnGhastKey = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;
''',
         r'''            const bool spawnGhastKey = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;
            const bool spawnBlazeKey = glfwGetKey(window, GLFW_KEY_B) == GLFW_PRESS;
'''),
        (r'''            if (clearMobsKey && !previousClearMobsKey) {
                entities.clear();''',
         r'''            if (spawnBlazeKey && !previousSpawnBlazeKey) {
                spawnInFront(nether::EntityType::Blaze, 0.6f, 5.0f);
            }
            if (clearMobsKey && !previousClearMobsKey) {
                entities.clear();'''),
        (r'''            previousSpawnGhastKey = spawnGhastKey;
''',
         r'''            previousSpawnGhastKey = spawnGhastKey;
            previousSpawnBlazeKey = spawnBlazeKey;
'''),
    ],
    'nether/CMakeLists.txt': [
        (r'''    entity/hostile/ghast/NetherGhast.cpp
    entity/projectile/fireball/NetherFireball.cpp
''',
         r'''    entity/hostile/ghast/NetherGhast.cpp
    entity/hostile/blaze/NetherBlaze.cpp
    entity/projectile/fireball/NetherFireball.cpp
    entity/projectile/fireball/NetherBlazeFireball.cpp
'''),
        (r'''    entity/hostile/ghast/NetherGhastModel.cpp
''',
         r'''    entity/hostile/ghast/NetherGhastModel.cpp
    entity/hostile/blaze/NetherBlazeModel.cpp
'''),
        (r'''add_test(NAME nether_sound_assets COMMAND nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio")''',
         r'''add_test(NAME nether_sound_assets COMMAND nether_sound_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/assets/audio"
    "${CMAKE_CURRENT_SOURCE_DIR}/../assets/audio")

# Blaze: AI, fireball and model (no OpenGL calls: only the vertex struct is used).
add_executable(nether_blaze_tests
    "${CMAKE_CURRENT_SOURCE_DIR}/../tests/NetherBlazeTests.cpp"
    entities/NetherEntityPhysics.cpp
    entity/hostile/blaze/NetherBlaze.cpp
    entity/hostile/blaze/NetherBlazeModel.cpp
    entity/projectile/fireball/NetherBlazeFireball.cpp
)
target_include_directories(nether_blaze_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(nether_blaze_tests PRIVATE nether_world PkgConfig::GLEW)
target_compile_options(nether_blaze_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME nether_blaze_tests COMMAND nether_blaze_tests)'''),
    ],
    'tests/NetherWorldTests.cpp': [
        # This test already failed before: the start fortress stands in Basalt Deltas columns
        # and its brick floors were counted as terrain. Fortress bricks are not terrain.
        (r'''                            && block != nether::Block::Bedrock
                            && sample.get(x, y + 1, z) == nether::Block::Air) {
                            ++deltaSurfaces;''',
         r'''                            && block != nether::Block::Bedrock
                            && block != nether::Block::NetherBricks   // fortress floors are not terrain
                            && sample.get(x, y + 1, z) == nether::Block::Air) {
                            ++deltaSurfaces;'''),
        (r'''    return passed ? 0 : 1;
}
''',
         r'''    passed &= expect(nether::isSolidBlock(nether::Block::BlazeSpawner)
                     && nether::isTargetable(nether::Block::BlazeSpawner)
                     && nether::breakDurationFor(nether::Block::BlazeSpawner) > 0.9f
                     && nether::textureForBlock(nether::Block::BlazeSpawner)
                         == nether::TextureTile::SpawnerCage
                     && nether::textureForBlockFace(nether::Block::BlazeSpawner, 2)
                         == nether::TextureTile::SpawnerCage,
                     "the blaze spawner is a solid block with the cage texture");
    return passed ? 0 : 1;
}
'''),
    ],
    'tests/NetherFortressTests.cpp': [
        (r'''    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");''',
         r'''    // Blaze spawners: a pedestal in the middle of a tower; the tower next to the middle platform has one.
    {
        int spawners = 0;
        bool onPedestal = true;
        for (const auto& [key, chunk] : world.chunks) {
            for (int y = 1; y < Chunk::Height - 3; ++y) for (int lz = 0; lz < 16; ++lz) for (int lx = 0; lx < 16; ++lx) {
                if (chunk.get(lx, y, lz) != Block::BlazeSpawner) continue;
                ++spawners;
                const int x = key.first * 16 + lx, z = key.second * 16 + lz;
                for (int dz = -1; dz <= 1; ++dz) for (int dx = -1; dx <= 1; ++dx)
                    if (world.at(x + dx, y - 1, z + dz) != Block::NetherBricks) onPedestal = false;
                if (world.at(x, y + 1, z) != Block::Air || world.at(x, y + 2, z) != Block::Air) onPedestal = false;
            }
        }
        std::printf("blaze spawners: %d\n", spawners);
        CHECK(spawners >= 1, "the fortress has blaze spawners");
        CHECK(onPedestal, "every spawner stands on a 3x3 brick pedestal with room above it");
        CHECK(world.at(site.centerX + 20, fy + 2, site.centerZ) == Block::BlazeSpawner,
              "the tower next to the middle platform always has one");
        CHECK(world.at(site.centerX + 20, fy + 1, site.centerZ) == Block::NetherBricks, "on top of a brick pedestal");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");'''),
    ],
    'tests/NetherSoundTests.cpp': [
        (r'''    passed &= expect(!nether::soundMaterialForBlock(Block::Air, material)
                     && !nether::soundMaterialForBlock(Block::Lava, material),
                     "air and lava are silent");
''',
         r'''    passed &= expect(!nether::soundMaterialForBlock(Block::Air, material)
                     && !nether::soundMaterialForBlock(Block::Lava, material)
                     && !nether::soundMaterialForBlock(Block::SoulFire, material),
                     "air, lava and soul fire are silent");
    for (Block hard : {Block::BoneBlock, Block::BoneBlockX, Block::BoneBlockZ,
                       Block::BlazeSpawner}) {
        passed &= expect(nether::soundMaterialForBlock(hard, material)
                             && material == SoundMaterial::Stone,
                         "bone blocks and the blaze spawner use the stone sounds");
    }
'''),
        (r'''        if (player.isAvailable()) {
            player.playBreak(Block::SoulSand);''',
         r'''        using nether::EntityType;
        using nether::MobSound;
        passed &= expect(player.mobVariantCount(EntityType::Blaze, MobSound::Idle) >= 1
                         && player.mobVariantCount(EntityType::Blaze, MobSound::Hurt) >= 1
                         && player.mobVariantCount(EntityType::Blaze, MobSound::Death) >= 1,
                         "the blaze loads its breathing, hurt and death sounds");
        passed &= expect(player.mobVariantCount(EntityType::Blaze, MobSound::Attack) >= 1,
                         "the blaze shot uses the ghast fireball sound");
        if (player.isAvailable()) {
            player.playBreak(Block::SoulSand);'''),
    ],
}

CMAKE_ATLAS_PATCH = (
    'nether/CMakeLists.txt',
    r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_fire_0.png"
''',
    r'''        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/soul_fire_0.png"
        "${CMAKE_CURRENT_SOURCE_DIR}/assets/textures/block/spawner.png"
''',
)


# ---------------------------------------------------------------------------------------

def fail(message):
    print(f"ERROR: {message}")
    sys.exit(1)


def png_color_type(path):
    header = path.read_bytes()[:26]
    if header[:8] != b"\x89PNG\r\n\x1a\n" or header[12:16] != b"IHDR":
        fail(f"{path.relative_to(ROOT)} is not a PNG file")
    width, height = struct.unpack(">II", header[16:24])
    return header[25], width, height


def check_textures():
    notes = []
    for path in (BLAZE_TEXTURE, SPAWNER_TEXTURE):
        if not path.is_file():
            fail(f"missing texture: {path.relative_to(ROOT)}")
        color_type, width, height = png_color_type(path)
        relative = path.relative_to(ROOT)
        if path == BLAZE_TEXTURE and (width, height) != (64, 32):
            fail(f"{relative} is {width}x{height}: the Blaze model needs the 64x32 skin")
        if path == SPAWNER_TEXTURE and (width != 16 or height != 16):
            notes.append(f"{relative} is {width}x{height}: the atlas resizes it to 16x16")
        if color_type == 3:   # palette
            try:
                from PIL import Image
            except ImportError:
                notes.append(f"{relative} is a palette PNG. If the game or the atlas generator "
                             "cannot read it, convert it to RGBA, for example with "
                             f"'convert {relative} PNG32:{relative}' (ImageMagick) or Pillow.")
                continue
            backup = path.with_name(path.name + SUFFIX)
            backup.write_bytes(path.read_bytes())
            Image.open(path).convert("RGBA").save(path)
            notes.append(f"converted {relative} from a palette PNG to RGBA (backup: {backup.name})")
    return notes


def all_names():
    return sorted(set(PATCHES) | {CMAKE_ATLAS_PATCH[0]} | {
        p.relative_to(ROOT).as_posix() for p in (BLAZE_TEXTURE, SPAWNER_TEXTURE)})


def restore():
    restored = 0
    for relative in all_names():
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
    for folder in ("nether/entity/hostile/blaze",):
        directory = ROOT / folder
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()
    print(f"Done: {restored} file(s) restored.")


def main():
    if "--restore" in sys.argv:
        restore()
        return
    if not (ROOT / "nether").is_dir() or not (ROOT / "tests").is_dir():
        fail("run this script from the project root (the folder with nether/ and tests/)")
    chunk_header = ROOT / "nether" / "NetherChunk.hpp"
    atlas_header = ROOT / "nether" / "NetherTextureAtlas.hpp"
    for path in (chunk_header, atlas_header):
        if not path.is_file():
            fail(f"missing {path.relative_to(ROOT)}")
    if "SoulFireFrame0" not in atlas_header.read_text():
        fail("apply_nether_fossils.py, apply_nether_soulfire.py and apply_nether_soulfire_anim.py "
             "must be applied first")
    if "BlazeSpawner" in chunk_header.read_text():
        fail("this looks applied already (BlazeSpawner exists). Use --restore first to redo it.")
    existing = [r for r in all_names()
                if (ROOT / r).with_name(Path(r).name + SUFFIX).exists()]
    existing += [r for r in NEW_FILES if (ROOT / r).exists()]
    if existing:
        fail("files already exist (" + ", ".join(existing)
             + "): this was probably applied already. Use --restore first to redo it.")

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

    atlas_note = None
    cmake_relative, cmake_old, cmake_new = CMAKE_ATLAS_PATCH
    cmake_text = results[cmake_relative]
    if cmake_text.count(cmake_old) == 1:
        results[cmake_relative] = cmake_text.replace(cmake_old, cmake_new)
    else:
        atlas_note = ("nether/CMakeLists.txt: the atlas texture list differs from what this script "
                      "expects. Add this line to it so the atlas rebuilds when the texture changes:\n"
                      + cmake_new.splitlines()[-1])

    notes = check_textures()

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
    for note in notes + ([atlas_note] if atlas_note else []):
        print("\nNOTE: " + note)

    print("\nDone. Re-run cmake (new source files), rebuild and test: nether_blaze_tests,")
    print("nether_fortress_tests, nether_world_tests, nether_sound_tests. In the game press U")
    print("(fortress), walk to the tower 20 blocks east of the middle platform, or B for a blaze.")
    print("To undo: python3 apply_nether_blaze.py --restore")


if __name__ == "__main__":
    main()
