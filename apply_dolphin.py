#!/usr/bin/env python3
"""apply_dolphin.py  (DOLPHIN)

Adds the dolphin: model (vanilla 64x64 skin), swimming + leaping behaviour, sounds,
natural spawning in oceans, and the K test key (replaces the two fox test keys K and L).

Run from the project root (the folder that holds src/ and assets/):
    python3 apply_dolphin.py

Every file that is changed first gets a copy named <file>.before_dolphin.
Nothing is written unless ALL the anchors are found (so a half-applied patch is impossible).
Running it twice is safe: patches that are already in place are skipped.

New sources land in src/entities/mobs/passive/dolphin/ and are picked up by the
GLOB_RECURSE (CONFIGURE_DEPENDS) in CMakeLists.txt.
"""
import os
import shutil
import sys

ROOT = os.getcwd()

# ----------------------------------------------------------------------------------------
# New files
# ----------------------------------------------------------------------------------------

DOLPHIN_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

// DOLPHIN: vanilla dolphin model (64x64 skin).
namespace DolphinModel {

// Order matters: a part's parent comes before it.
enum Part {
    Body, BackFin, LeftFin, RightFin, Tail, TailFin, Head, Nose,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(bool baby);

}
'''

DOLPHIN_MODEL_CPP = r'''#include "entities/mobs/passive/dolphin/DolphinModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Builds a part from Minecraft model coordinates (y down, model faces -Z), converted to
// this engine (y up, faces +Z): y' = 24 - y, z' = -z.
// (px, py, pz) is the ABSOLUTE pivot in Minecraft coordinates (the sum of the offsets of the
// part and of all its parents); (x, y, z, w, h, d) is the box relative to that pivot.
ModelPart mcPart(float px, float py, float pz, float x, float y, float z,
                 float w, float h, float d, int u, int v, int parent = -1) {
    ModelPart part{};
    part.pivot = Vec3{px, 24.0f - py, -pz};
    part.boxMin = Vec3{x, -(y + h), -(z + d)};
    part.boxMax = Vec3{x + w, -y, -z};
    part.u = u;
    part.v = v;
    part.parent = parent;
    return part;
}

std::vector<ModelPart> dolphinParts() {
    std::vector<ModelPart> parts(DolphinModel::PartCount);
    using namespace DolphinModel;
    // body: pivot (0, 22, -5)
    parts[Body] = mcPart(0, 22, -5, -4, -7, 0, 8, 7, 13, 22, 0);
    // fins: back fin has no offset (hinge = body pivot), side fins are body + (+-2,-2,4)
    parts[BackFin] = mcPart(0, 22, -5, -0.5f, 0, 8, 1, 4, 5, 51, 0, Body);
    parts[LeftFin] = mcPart(2, 20, -1, -0.5f, -4, 0, 1, 4, 7, 48, 20, Body);
    parts[RightFin] = mcPart(-2, 20, -1, -0.5f, -4, 0, 1, 4, 7, 48, 20, Body);
    // tail: body + (0,-2.5,11); tail fin: tail + (0,0,9)
    parts[Tail] = mcPart(0, 19.5f, 6, -2, -2.5f, 0, 4, 5, 11, 0, 19, Body);
    parts[TailFin] = mcPart(0, 19.5f, 15, -5, -0.5f, 0, 10, 1, 6, 19, 20, Tail);
    // head: body + (0,-4,-3); nose shares the head pivot
    parts[Head] = mcPart(0, 18, -8, -4, -3, -3, 8, 7, 6, 0, 0, Body);
    parts[Nose] = mcPart(0, 18, -8, -1, 2, -7, 2, 2, 4, 0, 13, Head);
    return parts;
}

}

namespace DolphinModel {

bool initialize() {
    shutdown();
    adultModel = std::make_unique<SkinModel>(
        "assets/textures/entity/dolphin/dolphin.png", dolphinParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load dolphin skin "
                     "'assets/textures/entity/dolphin/dolphin.png'\n";
        adultModel.reset();
    }
    babyModel = std::make_unique<SkinModel>(
        "assets/textures/entity/dolphin/dolphin_baby.png", dolphinParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby dolphin skin "
                     "'assets/textures/entity/dolphin/dolphin_baby.png'\n";
        babyModel.reset();
    }
    return adultModel != nullptr;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}

const SkinModel* get(bool baby) {
    if (baby && babyModel != nullptr) return babyModel.get();
    return adultModel.get();
}

}
'''

DOLPHIN_HPP = r'''#pragma once

#include "entities/core/Entity.hpp"

// DOLPHIN: swims around (sometimes towards the player), leaps out of the water now and then,
// panics when hurt and slowly dies out of the water. Like Fish and Squid it is a plain Entity
// that moves itself (the Mob framework has no real swimming).
class Dolphin : public Entity {
public:
    explicit Dolphin(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Dolphin; }

    // Right click with raw cod / salmon: it eats the fish (heals, calms down). Returns true
    // when the item was accepted (the caller then uses one up).
    bool tryFeed(CraftItem item);
    // Called by main every frame: true on the frame a ram lands on the player.
    bool attackPlayer(Vec3 playerPosition);
    Vec3 attackDirection() const { return lungeDirection; }

private:
    void chooseDirection(Vec3 playerPosition);
    bool tryLeap(const World& world);
    void updateLeap(World& world, float deltaTime);
    void turnTowardsVelocity(float deltaTime, float rate);

    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float swimSoundTimer{0.0f};
    float jumpTimer{0.0f};
    int jumpAttempts{0};
    float panicTimer{0.0f};
    unsigned lastHurtStamp{0};   // last value of hurtByPlayerStamp we reacted to
    float angryTimer{0.0f};      // > 0: hunting the player after being hit by them
    float attackCooldown{0.0f};
    Vec3 lungeDirection{0.0f, 0.0f, 1.0f};
    float outOfWaterTimer{0.0f};
    float damageTimer{0.0f};
    float leapTime{0.0f};
    float animationPhase{0.0f};
    float pitchDegrees{0.0f};   // + = nose down
    bool leaping{false};
    bool moving{false};
};
'''

DOLPHIN_CPP = r'''#include "entities/mobs/passive/dolphin/Dolphin.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/dolphin/DolphinModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Gravity = 24.0f;       // same as EntityPhysics
constexpr float SwimSpeed = 2.4f;      // blocks per second
constexpr float PanicSpeed = 4.5f;
constexpr float ChaseSpeed = 5.5f;     // an angry dolphin
constexpr float AngrySeconds = 20.0f;
constexpr float BiteCooldown = 1.0f;
constexpr float MaxHealth = 10.0f;     // keep equal to the Entity constructor argument
constexpr float FishHeal = 4.0f;
constexpr float DryOutSeconds = 120.0f;   // vanilla: 2400 ticks of moisture
// Minecraft's model space is y-down / faces -Z, this engine is y-up / faces +Z, so a Z roll
// flips sign (an X pitch does not, like the pig body). If the side fins point INTO the body
// instead of drooping outwards, change this to +1.0f.
constexpr float FinRollSign = -1.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot)
        && world.tryGetBlockAtWorld(x, headY, z, head)
        && isWaterBlock(foot) && isWaterBlock(head);
}

void normalise(Vec3& v) {
    const float length = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
    if (length < 1.0e-5f) {
        v = Vec3{0.0f, 0.0f, 1.0f};
        return;
    }
    v.x /= length;
    v.y /= length;
    v.z /= length;
}

}

Dolphin::Dolphin(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.9f, 0.6f, 10.0f),
      directionTimer(randomRange(0.5f, 2.0f)),
      soundTimer(randomRange(4.0f, 9.0f)),
      swimSoundTimer(randomRange(5.0f, 10.0f)),
      jumpTimer(randomRange(6.0f, 16.0f)) {
    if (baby) startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    const float angle = yaw / RadToDeg;
    swimDirection = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Dolphin::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::DolphinDeath : MobSound::DolphinHurt);
    if (died) {   // vanilla: 0-1 raw cod (adults only here, like the squid's ink)
        if (!isBaby() && randomRange(0.0f, 1.0f) < 0.5f) {
            ItemStack drop;
            drop.craftItem = CraftItem::RawCod;
            drop.count = 1;
            pendingDrops.push_back(drop);
        }
        return;
    }
    panicTimer = 4.0f;
    directionTimer = 4.0f;
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length > 0.001f) {   // swim away from the attacker
        swimDirection = Vec3{knockback.x / length, -0.1f, knockback.z / length};
        normalise(swimDirection);
    }
}

bool Dolphin::tryFeed(CraftItem item) {
    if (dying || dead) return false;
    if (item != CraftItem::RawCod && item != CraftItem::RawSalmon) return false;
    pendingSounds.push_back(MobSound::DolphinEat);
    health = std::min(MaxHealth, health + FishHeal);
    angryTimer = 0.0f;   // a fed dolphin calms down
    panicTimer = 0.0f;
    return true;
}

bool Dolphin::attackPlayer(Vec3 playerPosition) {
    if (dying || dead || angryTimer <= 0.0f || attackCooldown > 0.0f) return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = (playerPosition.y + 0.9f) - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > 1.5f * 1.5f || std::abs(dy) > 1.5f) return false;
    attackCooldown = BiteCooldown;
    const float length = std::sqrt(dx * dx + dz * dz);
    lungeDirection = length > 0.001f ? Vec3{dx / length, 0.0f, dz / length}
                                     : Vec3{0.0f, 0.0f, 1.0f};
    pendingSounds.push_back(MobSound::DolphinAttack);
    return true;
}

void Dolphin::chooseDirection(Vec3 playerPosition) {
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float distanceSquared = dx * dx + dz * dz;
    const bool curious = panicTimer <= 0.0f && distanceSquared < 16.0f * 16.0f
        && distanceSquared > 4.0f * 4.0f && randomRange(0.0f, 1.0f) < 0.4f;
    if (curious) {   // swim over to the player
        const float dy = std::clamp(playerPosition.y + 0.5f - position.y, -3.0f, 3.0f);
        swimDirection = Vec3{dx, dy * 0.3f, dz};
        normalise(swimDirection);
        directionTimer = randomRange(2.0f, 4.0f);
        if (randomRange(0.0f, 1.0f) < 0.25f) pendingSounds.push_back(MobSound::DolphinPlay);
        return;
    }
    const float angle = randomRange(-Pi, Pi);
    swimDirection = Vec3{std::sin(angle), randomRange(-0.3f, 0.3f), std::cos(angle)};
    normalise(swimDirection);
    directionTimer = randomRange(3.0f, 8.0f);
}

// Leaps when the water surface is within 3 blocks above; otherwise it swims upwards a bit and
// tries again a second later.
bool Dolphin::tryLeap(const World& world) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int startY = static_cast<int>(std::floor(position.y + height));
    int surfaceDistance = -1;
    for (int d = 0; d <= 3; ++d) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, startY + d, z, block)) break;
        if (isWaterBlock(block)) continue;
        Block above = Block::Air;
        if (block == Block::Air && world.tryGetBlockAtWorld(x, startY + d + 1, z, above)
            && above == Block::Air) {
            surfaceDistance = d;
        }
        break;
    }
    if (surfaceDistance < 0) {
        ++jumpAttempts;
        if (jumpAttempts > 8) {   // could not reach the surface: forget it for a while
            jumpAttempts = 0;
            jumpTimer = randomRange(10.0f, 20.0f);
        } else {
            swimDirection.y = 0.6f;
            normalise(swimDirection);
            directionTimer = 1.5f;
            jumpTimer = 1.0f;
        }
        return false;
    }

    const float surfaceY = static_cast<float>(startY + surfaceDistance);
    const float rise = (surfaceY - position.y) + 1.2f;   // feet end up ~1.2 blocks above the water
    const float upSpeed = std::clamp(std::sqrt(2.0f * Gravity * rise), 7.0f, 12.0f);
    float hx = swimDirection.x;
    float hz = swimDirection.z;
    const float hl = std::sqrt(hx * hx + hz * hz);
    if (hl < 0.01f) {
        hx = std::sin(yaw / RadToDeg);
        hz = std::cos(yaw / RadToDeg);
    } else {
        hx /= hl;
        hz /= hl;
    }
    velocity = Vec3{hx * 3.2f, upSpeed, hz * 3.2f};
    grounded = false;
    leaping = true;
    leapTime = 0.0f;
    jumpAttempts = 0;
    jumpTimer = randomRange(12.0f, 28.0f);
    pendingSounds.push_back(MobSound::DolphinJump);
    if (randomRange(0.0f, 1.0f) < 0.5f) pendingSounds.push_back(MobSound::DolphinBlowhole);
    return true;
}

void Dolphin::turnTowardsVelocity(float deltaTime, float rate) {
    const float horizontalSquared = velocity.x * velocity.x + velocity.z * velocity.z;
    moving = horizontalSquared > 0.09f;
    if (horizontalSquared > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f) difference -= 360.0f;
        while (difference < -180.0f) difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * rate);
    }
    const float horizontal = std::max(std::sqrt(horizontalSquared), 0.3f);
    const float targetPitch = std::clamp(std::atan2(-velocity.y, horizontal) * RadToDeg,
                                         -60.0f, 60.0f);
    pitchDegrees += (targetPitch - pitchDegrees) * std::min(1.0f, deltaTime * 5.0f);
}

void Dolphin::updateLeap(World& world, float deltaTime) {
    EntityPhysics::step(world, *this, deltaTime);   // gravity + collisions
    leapTime += deltaTime;
    animationPhase += deltaTime * 6.0f;
    turnTowardsVelocity(deltaTime, 8.0f);
    if (velocity.y < 0.0f && submergedAt(world, position, height)) {   // splash down
        leaping = false;
        pendingSounds.push_back(MobSound::DolphinSplash);
        const float hl = std::max(std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z),
                                  0.001f);
        swimDirection = Vec3{velocity.x / hl, -0.3f, velocity.z / hl};
        normalise(swimDirection);
        directionTimer = 1.5f;
        velocity.x *= 0.5f;
        velocity.y *= 0.25f;
        velocity.z *= 0.5f;
    } else if (grounded || leapTime > 6.0f) {   // landed on the shore
        leaping = false;
    }
}

void Dolphin::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

    // Hit by the player: an adult fights back (neutral mob), a baby just flees (panic).
    if (hurtByPlayerStamp != lastHurtStamp) {
        lastHurtStamp = hurtByPlayerStamp;
        if (!isBaby()) {
            angryTimer = AngrySeconds;
            panicTimer = 0.0f;
        }
    }
    angryTimer = std::max(0.0f, angryTimer - deltaTime);
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);

    if (leaping) {
        updateLeap(world, deltaTime);
        return;
    }

    if (!submergedAt(world, position, height)) {
        // Out of the water: it slides, groans, and slowly dries out.
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        EntityPhysics::step(world, *this, deltaTime);
        moving = false;
        pitchDegrees += (0.0f - pitchDegrees) * std::min(1.0f, deltaTime * 4.0f);
        soundTimer -= deltaTime;
        if (soundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::DolphinIdle);
            soundTimer = randomRange(3.0f, 6.0f);
        }
        if (outOfWaterTimer > DryOutSeconds) {
            damageTimer -= deltaTime;
            if (damageTimer <= 0.0f) {
                damageTimer = 1.5f;
                hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f});
            }
        }
        return;
    }
    outOfWaterTimer = 0.0f;
    damageTimer = 0.0f;

    panicTimer = std::max(0.0f, panicTimer - deltaTime);
    directionTimer -= deltaTime;
    if (directionTimer <= 0.0f) chooseDirection(playerPosition);
    if (angryTimer > 0.0f) {   // swim straight at the player (chest height)
        swimDirection = Vec3{playerPosition.x - position.x,
                             playerPosition.y + 0.9f - (position.y + height * 0.5f),
                             playerPosition.z - position.z};
        normalise(swimDirection);
        directionTimer = 0.3f;
    }
    jumpTimer -= deltaTime;
    if (jumpTimer <= 0.0f && panicTimer <= 0.0f && angryTimer <= 0.0f) {
        tryLeap(world);
        if (leaping) return;   // next frame updateLeap() takes over
    }

    const float speed = angryTimer > 0.0f ? ChaseSpeed
                      : (panicTimer > 0.0f ? PanicSpeed : SwimSpeed);
    const float blend = std::min(1.0f, deltaTime * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, (velocity.x + knockback.x) * dt, width, height);
    const bool hitVertical =
        EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, (velocity.z + knockback.z) * dt, width, height);
    const float decay = std::exp(-6.0f * dt);
    knockback.x *= decay;
    knockback.z *= decay;
    if (hitVertical) {   // touched the sea floor: go the other way
        swimDirection.y = -swimDirection.y;
        velocity.y = 0.0f;
    }
    if (!submergedAt(world, position, height)) {   // about to leave the water: turn back
        position = previous;
        swimDirection = Vec3{-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity = Vec3{swimDirection.x * speed, swimDirection.y * speed,
                        swimDirection.z * speed};
        directionTimer = 0.6f;
    }

    turnTowardsVelocity(deltaTime, 5.0f);
    // Minecraft: cos(0.3 * ageInTicks) with 20 ticks per second = 6 rad/s.
    animationPhase += deltaTime * 6.0f;

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::DolphinIdleWater);
        soundTimer = randomRange(5.0f, 12.0f);
    }
    swimSoundTimer -= deltaTime;
    if (swimSoundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::DolphinSwim);
        swimSoundTimer = randomRange(7.0f, 14.0f);
    }
}

void Dolphin::draw(GLuint shaderProgram) const {
    const SkinModel* model = DolphinModel::get(isBaby());
    if (model == nullptr) return;

    std::array<float, DolphinModel::PartCount> angles{};
    std::array<float, DolphinModel::PartCount> partYaw{};
    std::array<float, DolphinModel::PartCount> partRoll{};

    // Minecraft (DolphinModel.setupAnim): while it moves the body, tail and tail fin wave.
    const float wave = dying || !moving ? 0.0f : std::cos(animationPhase);
    angles[DolphinModel::Body] = pitchDegrees
        + (dying || !moving ? 0.0f : (-0.05f - 0.05f * wave) * RadToDeg);
    angles[DolphinModel::Tail] = moving && !dying ? -0.1f * wave * RadToDeg : -6.0f;
    angles[DolphinModel::TailFin] = -0.2f * wave * RadToDeg;
    // Fixed poses from the model definition (PI/3 = 60 deg, 2.0944 rad = 120 deg).
    angles[DolphinModel::BackFin] = 60.0f;
    angles[DolphinModel::LeftFin] = 60.0f;
    angles[DolphinModel::RightFin] = 60.0f;
    partRoll[DolphinModel::LeftFin] = 120.0f * FinRollSign;
    partRoll[DolphinModel::RightFin] = -120.0f * FinRollSign;

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

NEW_FILES = {
    "src/entities/mobs/passive/dolphin/DolphinModel.hpp": DOLPHIN_MODEL_HPP,
    "src/entities/mobs/passive/dolphin/DolphinModel.cpp": DOLPHIN_MODEL_CPP,
    "src/entities/mobs/passive/dolphin/Dolphin.hpp": DOLPHIN_HPP,
    "src/entities/mobs/passive/dolphin/Dolphin.cpp": DOLPHIN_CPP,
}

# ----------------------------------------------------------------------------------------
# Patches of existing files: (path, anchor that must appear exactly once, replacement)
# ----------------------------------------------------------------------------------------

MAIN_SPAWN_BLOCK = r'''        // DOLPHIN: pods of 1-2 dolphins swim in the open (not frozen) oceans.
        dolphinSpawnTimer -= deltaTime;
        if (dolphinSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextDolphinSpawnDelay(20.0f, 32.0f);
            dolphinSpawnTimer = nextDolphinSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalDolphins = 4;
            int dolphinCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Dolphin) ++dolphinCount;
            }
            const auto isDolphinBiome = [](BiomeType biome) {
                return biome == BiomeType::Ocean || biome == BiomeType::DeepOcean
                    || biome == BiomeType::ColdOcean || biome == BiomeType::DeepColdOcean
                    || biome == BiomeType::LukewarmOcean || biome == BiomeType::DeepLukewarmOcean
                    || biome == BiomeType::WarmOcean;
            };
            if (dolphinCount < MaximumNaturalDolphins) {
                std::uniform_real_distribution<float> dolphinAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> dolphinDistance(16.0f, 36.0f);
                std::uniform_int_distribution<int> dolphinOffset(-3, 3);
                std::uniform_int_distribution<int> dolphinGroupSize(1, 2);
                std::uniform_int_distribution<int> dolphinDepth(3, 9);
                const Vec3 dolphinPlayer = player.position();
                for (int attempt = 0; attempt < 28 && dolphinCount < MaximumNaturalDolphins;
                     ++attempt) {
                    const float angle = dolphinAngle(naturalMobSpawnRandom);
                    const float distance = dolphinDistance(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        dolphinPlayer.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        dolphinPlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ)) continue;
                    if (!isDolphinBiome(world.biomeAtWorld(centerX, centerZ))) continue;

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->mobType() != MobType::Dolphin) continue;
                        const float cx = entity->position.x - (static_cast<float>(centerX) + 0.5f);
                        const float cz = entity->position.z - (static_cast<float>(centerZ) + 0.5f);
                        if (cx * cx + cz * cz < 36.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded) continue;

                    const int groupSize = std::min(dolphinGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalDolphins - dolphinCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX + dolphinOffset(naturalMobSpawnRandom);
                            const int z = centerZ + dolphinOffset(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z)) continue;
                            if (!isDolphinBiome(world.biomeAtWorld(x, z))) continue;
                            const int surface = world.terrainHeightAt(x, z);
                            const int y = surface + dolphinDepth(naturalMobSpawnRandom);
                            bool filledWithWater = true;
                            for (int blockY = y; blockY < y + 2; ++blockY) {
                                Block block = Block::Air;
                                if (!world.tryGetBlockAtWorld(x, blockY, z, block)
                                    || !isWaterBlock(block)) {
                                    filledWithWater = false;
                                    break;
                                }
                            }
                            if (!filledWithWater) continue;
                            const bool baby = std::bernoulli_distribution(0.10)(
                                naturalMobSpawnRandom);
                            entityManager.spawn(std::make_unique<Dolphin>(
                                Vec3{static_cast<float>(x) + 0.5f,
                                     static_cast<float>(y) + 0.1f,
                                     static_cast<float>(z) + 0.5f}, baby));
                            ++dolphinCount;
                            ++spawnedGroup;
                            break;
                        }
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

MAIN_KEY_BLOCK = r'''        // DOLPHIN: K puts a dolphin 2.5 blocks in front of the player (Left Shift: baby). It needs water.
        static bool spawnDolphinKeyWasDown = false;
        const bool spawnDolphinKeyDown = glfwGetKey(window, GLFW_KEY_K) == GLFW_PRESS;
        if (spawnDolphinKeyDown && !spawnDolphinKeyWasDown && !inventoryOpen && !craftingOpen) {
            const Vec3 f = camera.forward();
            const float length = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = length > 0.001f ? f.x / length : 1.0f;
            const float fz = length > 0.001f ? f.z / length : 0.0f;
            const Vec3 feet = player.position();
            const bool babyDolphin = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
            entityManager.spawn(std::make_unique<Dolphin>(
                Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyDolphin));
        }
        spawnDolphinKeyWasDown = spawnDolphinKeyDown;
'''

LLAMA_ANCHOR = ('        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the '
                'player hurts.\n')
BREEDING_ANCHOR = ('        // BREEDING: the right food on an animal puts an adult in love '
                   '(a baby grows faster).\n')

DOLPHIN_ATTACK_BLOCK = r'''        // DOLPHIN: a dolphin that was hit rams the player (3 damage) and pushes them back.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Dolphin
                && static_cast<Dolphin*>(entity.get())->attackPlayer(player.position())) {
                const Vec3 ram = static_cast<Dolphin*>(entity.get())->attackDirection();
                player.addImpulse(Vec3{ram.x * 4.0f, 0.0f, ram.z * 4.0f});
                hurtPlayerFrom(entity->position, 3.0f, 0.0f);
            }
        }
'''

DOLPHIN_FEED_BLOCK = r'''        // DOLPHIN: raw cod / raw salmon on a dolphin: it eats it (heals, calms down).
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Dolphin && !meleeTarget->dying
            && !fedWolf) {
            const std::size_t dolphinSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& dolphinHeld = inventory.slot(dolphinSlot);
            if (dolphinHeld.isCraftItem() && dolphinHeld.count > 0
                && static_cast<Dolphin*>(meleeTarget)->tryFeed(dolphinHeld.craftItem)
                && inventory.remove(dolphinSlot, 1)) {
                fedWolf = true;   // the click is used up (no eating the fish, no placing)
                shearedSheep = true;
            }
        }
'''

SQUID_INCLUDE = '#include "entities/mobs/passive/squid/SquidModel.hpp"'
SQUID_INIT = '    if (!SquidModel::initialize()) std::cerr << "Squid model unavailable\\n";'
SQUID_SHUTDOWN = '    SquidModel::shutdown();'
SQUID_TIMER = '    float squidSpawnTimer = 14.0f;'
CAMEL_ANCHOR = '        camelSpawnTimer -= deltaTime;'
FOX_KEYS = '        static bool spawnRedFoxKeyWasDown = false;\n        static bool spawnSnowFoxKeyWasDown = false;\n        const bool spawnBabyFox =\n            glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;\n        const bool spawnRedFoxKeyDown = glfwGetKey(window, GLFW_KEY_K) == GLFW_PRESS;\n        if (spawnRedFoxKeyDown && !spawnRedFoxKeyWasDown && hasTarget\n            && !inventoryOpen && !craftingOpen) {\n            entityManager.spawn(std::make_unique<Fox>(\n                spawnPoint(), spawnBabyFox, FoxModel::Variant::Red));\n        }\n        spawnRedFoxKeyWasDown = spawnRedFoxKeyDown;\n        const bool spawnSnowFoxKeyDown = glfwGetKey(window, GLFW_KEY_L) == GLFW_PRESS;\n        if (spawnSnowFoxKeyDown && !spawnSnowFoxKeyWasDown && hasTarget\n            && !inventoryOpen && !craftingOpen) {\n            entityManager.spawn(std::make_unique<Fox>(\n                spawnPoint(), spawnBabyFox, FoxModel::Variant::Snow));\n        }\n        spawnSnowFoxKeyWasDown = spawnSnowFoxKeyDown;\n'

PATCHES = [
    ("src/entities/core/Entity.hpp",
     "    Arrow,",
     "    Arrow,\n    Dolphin,   // DOLPHIN"),

    ("src/MobSound.hpp",
     "    BowHit,",
     "    BowHit,\n"
     "    DolphinIdle,   // DOLPHIN\n"
     "    DolphinIdleWater,\n"
     "    DolphinHurt,\n"
     "    DolphinDeath,\n"
     "    DolphinSwim,\n"
     "    DolphinJump,\n"
     "    DolphinSplash,\n"
     "    DolphinPlay,\n"
     "    DolphinEat,\n"
     "    DolphinAttack,\n"
     "    DolphinBlowhole,"),

    ("src/SoundManager.cpp",
     "    case MobSound::BowHit: return 0.8f;",
     "    case MobSound::BowHit: return 0.8f;\n"
     "    case MobSound::DolphinIdle: return 0.7f;   // DOLPHIN\n"
     "    case MobSound::DolphinIdleWater: return 0.7f;\n"
     "    case MobSound::DolphinHurt: return 0.9f;\n"
     "    case MobSound::DolphinDeath: return 0.9f;\n"
     "    case MobSound::DolphinSwim: return 0.4f;\n"
     "    case MobSound::DolphinJump: return 0.7f;\n"
     "    case MobSound::DolphinSplash: return 0.8f;\n"
     "    case MobSound::DolphinPlay: return 0.7f;\n"
     "    case MobSound::DolphinEat: return 0.7f;\n"
     "    case MobSound::DolphinAttack: return 0.8f;\n"
     "    case MobSound::DolphinBlowhole: return 0.6f;"),

    ("src/SoundManager.cpp",
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},',
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},\n'
     '        {MobSound::DolphinIdle, "entities/dolphin", numberedNames("idle", 6)},   // DOLPHIN\n'
     '        {MobSound::DolphinIdleWater, "entities/dolphin", numberedNames("idle_water", 10)},\n'
     '        {MobSound::DolphinHurt, "entities/dolphin", numberedNames("hurt", 3)},\n'
     '        {MobSound::DolphinDeath, "entities/dolphin", numberedNames("death", 2)},\n'
     '        {MobSound::DolphinSwim, "entities/dolphin", numberedNames("swim", 4)},\n'
     '        {MobSound::DolphinJump, "entities/dolphin", numberedNames("jump", 3)},\n'
     '        {MobSound::DolphinSplash, "entities/dolphin", numberedNames("splash", 3)},\n'
     '        {MobSound::DolphinPlay, "entities/dolphin", numberedNames("play", 2)},\n'
     '        {MobSound::DolphinEat, "entities/dolphin", numberedNames("eat", 3)},\n'
     '        {MobSound::DolphinAttack, "entities/dolphin", numberedNames("attack", 3)},\n'
     '        {MobSound::DolphinBlowhole, "entities/dolphin", numberedNames("blowhole", 2)},'),

    ("src/main.cpp",
     SQUID_INCLUDE,
     SQUID_INCLUDE + '\n'
     '#include "entities/mobs/passive/dolphin/Dolphin.hpp"   // DOLPHIN\n'
     '#include "entities/mobs/passive/dolphin/DolphinModel.hpp"'),

    ("src/main.cpp",
     SQUID_INIT,
     SQUID_INIT + '\n'
     '    if (!DolphinModel::initialize()) std::cerr << "Dolphin model unavailable\\n";   // DOLPHIN'),

    ("src/main.cpp",
     SQUID_SHUTDOWN,
     SQUID_SHUTDOWN + '\n    DolphinModel::shutdown();   // DOLPHIN'),

    ("src/main.cpp",
     SQUID_TIMER,
     SQUID_TIMER + '\n    float dolphinSpawnTimer = 18.0f;   // DOLPHIN'),

    ("src/main.cpp",
     CAMEL_ANCHOR,
     MAIN_SPAWN_BLOCK + CAMEL_ANCHOR),

    # Dolphin rams the player once it has been hit (like the nautilus dash).
    ("src/main.cpp",
     LLAMA_ANCHOR,
     DOLPHIN_ATTACK_BLOCK + LLAMA_ANCHOR),

    # Raw cod / salmon on a dolphin: eat sound + heal.
    ("src/main.cpp",
     BREEDING_ANCHOR,
     DOLPHIN_FEED_BLOCK + BREEDING_ANCHOR),

    # The two fox test keys (K, L) are removed; K now spawns the dolphin.
    ("src/main.cpp",
     FOX_KEYS,
     MAIN_KEY_BLOCK),
]

# ----------------------------------------------------------------------------------------


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1

    # Assets: only a warning, the game still runs without them.
    for asset in ("assets/textures/entity/dolphin/dolphin.png",
                  "assets/textures/entity/dolphin/dolphin_baby.png",
                  "assets/audio/entities/dolphin/idle1.ogg"):
        if not os.path.exists(os.path.join(ROOT, asset)):
            print("warning: missing asset " + asset)

    # 1. Validate every patch before touching anything.
    texts = {}
    errors = []
    for path, old, new in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text:
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    # 2. Backups + writes.
    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_dolphin"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    for path, content in NEW_FILES.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if os.path.exists(full) and read(full) != content:
            backup = full + ".before_dolphin"
            if not os.path.exists(backup):
                shutil.copy2(full, backup)
        write(full, content)
        changed.append(path)

    print("Dolphin applied. Files written:")
    for path in changed:
        print("  " + path)
    print("\nNext: build (CMake re-globs src/entities on its own), then press K while "
          "looking at water (Shift+K = baby).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
