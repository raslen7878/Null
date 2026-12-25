#!/usr/bin/env python3
"""apply_axolotl.py  (AXOLOTL, phase 1: the mob)

Run from the project root (after apply_dolphin.py / apply_turtle.py, which you already ran):
    python3 apply_axolotl.py

Adds the axolotl:
  * model  : vanilla axolotl (64x64 skin, 5 variants: lucy, wild, gold, cyan, blue)
             assets/textures/entity/axolotl/axolotl_<variant>.png
             (a baby is the adult model scaled to 0.5 with the adult skin: the baby skins have a
              different layout and are not used yet)
  * mob    : slow swimmer, walks to the water when it is on land, dries out after 5 minutes,
             hunts cod / salmon / squid within 10 blocks (2 damage per bite, like vanilla),
             plays dead for 10 seconds (and heals) when it is hurt (1 in 3).
  * sounds : idle, idle on land, hurt, death, attack (assets/audio/entities/axolotl)
  * spawn  : 1-3 in water over clay (like the lush cave pools), blue is very rare
  * test key: ' (apostrophe) puts an axolotl 2.5 blocks in front of you.
              Every press picks the next variant (lucy, wild, gold, cyan, blue); Left Shift = baby.

NOT in this part (next step): the axolotl bucket, breeding with tropical fish buckets.

Every changed file first gets a copy named <file>.before_axolotl. Nothing is written unless ALL
the anchors are found. Running it twice is safe.
"""
import os
import shutil
import sys

ROOT = os.getcwd()

AX_DIR = "src/entities/mobs/passive/axolotl/"

AXOLOTL_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

// AXOLOTL: vanilla axolotl model (64x64 skin).
namespace AxolotlModel {

// Order matters: a part's parent comes before it.
enum Part {
    Body, DorsalFin, Tail, Head, TopGills, LeftGills, RightGills,
    RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg,
    PartCount
};

enum class Variant { Lucy, Wild, Gold, Cyan, Blue };
constexpr int VariantCount = 5;

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(Variant variant);

}
'''

AXOLOTL_MODEL_CPP = r'''#include "entities/mobs/passive/axolotl/AxolotlModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

namespace {

std::array<std::unique_ptr<SkinModel>, AxolotlModel::VariantCount> models;
constexpr float PixelScale = 1.0f / 16.0f;

constexpr const char* SkinPaths[AxolotlModel::VariantCount] = {
    "assets/textures/entity/axolotl/axolotl_lucy.png",
    "assets/textures/entity/axolotl/axolotl_wild.png",
    "assets/textures/entity/axolotl/axolotl_gold.png",
    "assets/textures/entity/axolotl/axolotl_cyan.png",
    "assets/textures/entity/axolotl/axolotl_blue.png",
};

// Builds a part from Minecraft model coordinates (y down, model faces -Z), converted to
// this engine (y up, faces +Z): y' = 24 - y, z' = -z.
// (px, py, pz) is the ABSOLUTE pivot in Minecraft coordinates (the sum of the offsets of the
// part and of all its parents); (x, y, z, w, h, d) is the box relative to that pivot.
// Several boxes are flat (0 thick): both sides are drawn (no face culling) and the empty half of
// the skin region is cut away by the alpha test.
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

std::vector<ModelPart> axolotlParts() {
    std::vector<ModelPart> parts(AxolotlModel::PartCount);
    using namespace AxolotlModel;
    // body (0,20,5): 8x4x10 box + a flat dorsal fin on top
    parts[Body] = mcPart(0, 20, 5, -4, -2, -9, 8, 4, 10, 0, 11);
    parts[DorsalFin] = mcPart(0, 20, 5, 0, -3, -8, 0, 5, 9, 2, 17, Body);
    // tail: body + (0,0,1), flat 5 high x 12 long
    parts[Tail] = mcPart(0, 20, 6, 0, -3, 0, 0, 5, 12, 2, 19, Body);
    // head: body + (0,0,-9)
    parts[Head] = mcPart(0, 20, -4, -4, -3, -5, 8, 5, 5, 0, 1, Body);
    // gills: head + offsets (flat planes). "Left" / "right" are Mojang's names.
    parts[TopGills] = mcPart(0, 17, -5, -4, -3, 0, 8, 3, 0, 3, 37, Head);
    parts[LeftGills] = mcPart(-4, 20, -5, -3, -5, 0, 3, 7, 0, 0, 40, Head);
    parts[RightGills] = mcPart(4, 20, -5, 0, -5, 0, 3, 7, 0, 11, 40, Head);
    // legs: flat 3 wide x 5 long, body + (+-3.5, 1, -1) hind and (+-3.5, 1, -8) front
    parts[RightHindLeg] = mcPart(-3.5f, 21, 4, -1, 0, 0, 3, 5, 0, 2, 13, Body);
    parts[LeftHindLeg] = mcPart(3.5f, 21, 4, -2, 0, 0, 3, 5, 0, 2, 13, Body);
    parts[RightFrontLeg] = mcPart(-3.5f, 21, -3, -1, 0, 0, 3, 5, 0, 2, 13, Body);
    parts[LeftFrontLeg] = mcPart(3.5f, 21, -3, -2, 0, 0, 3, 5, 0, 2, 13, Body);
    return parts;
}

}

namespace AxolotlModel {

bool initialize() {
    shutdown();
    bool any = false;
    for (int index = 0; index < VariantCount; ++index) {
        models[static_cast<std::size_t>(index)] =
            std::make_unique<SkinModel>(SkinPaths[index], axolotlParts(), PixelScale);
        if (!models[static_cast<std::size_t>(index)]->isValid()) {
            std::cerr << "Could not load axolotl skin '" << SkinPaths[index] << "'\n";
            models[static_cast<std::size_t>(index)].reset();
        } else {
            any = true;
        }
    }
    return any;
}

void shutdown() {
    for (auto& model : models) model.reset();
}

const SkinModel* get(Variant variant) {
    const SkinModel* model = models[static_cast<std::size_t>(variant)].get();
    if (model != nullptr) return model;
    for (const auto& other : models) {   // a missing skin falls back to any loaded one
        if (other != nullptr) return other.get();
    }
    return nullptr;
}

}
'''

AXOLOTL_HPP = r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/axolotl/AxolotlModel.hpp"

// AXOLOTL: a slow swimmer that walks to the water when it is on land, hunts small sea animals
// and plays dead when it is hurt. Like Fish, Squid and Dolphin it is a plain Entity that moves
// itself (the Mob framework has no real swimming).
class Axolotl : public Entity {
public:
    explicit Axolotl(Vec3 feetPosition,
                     AxolotlModel::Variant variant = AxolotlModel::Variant::Lucy,
                     bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Axolotl; }

    AxolotlModel::Variant variant() const { return skin; }

    // main tells every axolotl each frame where the nearest prey (cod, salmon, squid) is.
    void setPrey(Vec3 bodyCentre);
    // True on the frame the axolotl bites its prey: the caller then hurts the prey (2 damage).
    bool tryBite(Vec3 preyBodyCentre);

private:
    void chooseDirection();
    void chooseLandHeading(const World& world);
    bool findWaterDirection(const World& world, Vec3& direction) const;
    void turnTowardsVelocity(float deltaTime, float rate);

    AxolotlModel::Variant skin;
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    Vec3 landHeading{0.0f, 0.0f, 1.0f};
    Vec3 preyPosition{0.0f, 0.0f, 0.0f};
    float preyTimer{0.0f};        // > 0: preyPosition is fresh
    float directionTimer{0.0f};
    float landTimer{0.0f};
    float soundTimer{0.0f};
    float panicTimer{0.0f};
    float playDeadTimer{0.0f};
    float playDeadBlend{0.0f};    // 0..1, how far it has rolled onto its side
    float biteCooldown{0.0f};
    float outOfWaterTimer{0.0f};
    float damageTimer{0.0f};
    float animationPhase{0.0f};
    float limbAmount{0.0f};
    float pitchDegrees{0.0f};     // + = nose down
    bool inWater{false};
    bool moving{false};
    bool wantsToWalk{false};
};
'''

AXOLOTL_CPP = r'''#include "entities/mobs/passive/axolotl/Axolotl.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Width = 0.75f;
constexpr float Height = 0.42f;
constexpr float MaxHealth = 14.0f;
constexpr float SwimSpeed = 1.1f;          // blocks per second
constexpr float PanicSpeed = 2.2f;
constexpr float HuntSpeed = 2.6f;
constexpr float LandSpeed = 0.6f;
constexpr float LandPanicSpeed = 1.3f;
constexpr float BiteCooldownSeconds = 1.2f;
constexpr float BiteReach = 1.1f;          // blocks (horizontal, between body centres)
constexpr float PlayDeadSeconds = 10.0f;   // vanilla: 200 ticks
constexpr float PlayDeadChance = 0.34f;    // vanilla: 1 in 3
constexpr float PlayDeadHealPerSecond = 1.0f;
constexpr float DryOutSeconds = 300.0f;    // vanilla: 6000 ticks of air out of the water
constexpr float BabyGrowthSeconds = 1200.0f;
constexpr float BabyScale = 0.5f;
// Minecraft's model space is y-down / faces -Z, this engine is y-up / faces +Z, so a Z roll
// flips sign (an X pitch does not, like the pig body). If the legs / gills point INTO the body
// instead of out to the sides, flip these two to +1.0f.
constexpr float LegRollSign = -1.0f;
constexpr float GillYawSign = 1.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool waterAt(const World& world, int x, int y, int z) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    return waterAt(world, x, static_cast<int>(std::floor(position.y + 0.08f)), z)
        && waterAt(world, x, static_cast<int>(std::floor(position.y + height * 0.85f)), z);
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

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

}

Axolotl::Axolotl(Vec3 feetPosition, AxolotlModel::Variant variant, bool baby)
    : Entity(feetPosition, Width, Height, MaxHealth),
      skin(variant),
      directionTimer(randomRange(0.5f, 3.0f)),
      landTimer(randomRange(0.5f, 2.0f)),
      soundTimer(randomRange(6.0f, 14.0f)) {
    if (baby) startAsBaby(BabyGrowthSeconds, BabyScale);
    yaw = randomRange(-180.0f, 180.0f);
    const float angle = yaw / RadToDeg;
    swimDirection = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
    landHeading = swimDirection;
}

void Axolotl::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::AxolotlDeath : MobSound::AxolotlHurt);
    if (died) return;   // vanilla: no drops
    panicTimer = 5.0f;
    directionTimer = 5.0f;
    landTimer = 5.0f;
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length > 0.001f) {   // swim / walk away from the attacker
        swimDirection = Vec3{knockback.x / length, -0.1f, knockback.z / length};
        normalise(swimDirection);
        landHeading = Vec3{knockback.x / length, 0.0f, knockback.z / length};
    }
    if (playDeadTimer <= 0.0f && randomRange(0.0f, 1.0f) < PlayDeadChance) {
        playDeadTimer = PlayDeadSeconds;   // lies on its side and slowly heals
    }
}

void Axolotl::setPrey(Vec3 bodyCentre) {
    preyPosition = bodyCentre;
    preyTimer = 0.3f;
}

bool Axolotl::tryBite(Vec3 preyBodyCentre) {
    if (dying || dead || playDeadTimer > 0.0f || biteCooldown > 0.0f || !inWater) return false;
    const float dx = preyBodyCentre.x - position.x;
    const float dz = preyBodyCentre.z - position.z;
    const float dy = preyBodyCentre.y - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > BiteReach * BiteReach || std::abs(dy) > 1.0f) return false;
    biteCooldown = BiteCooldownSeconds;
    pendingSounds.push_back(MobSound::AxolotlAttack);
    return true;
}

void Axolotl::chooseDirection() {
    const float angle = randomRange(-Pi, Pi);
    swimDirection = Vec3{std::sin(angle), randomRange(-0.3f, 0.25f), std::cos(angle)};
    normalise(swimDirection);
    directionTimer = randomRange(3.0f, 8.0f);
}

// Looks for water within 10 blocks (16 directions, 4 distances).
bool Axolotl::findWaterDirection(const World& world, Vec3& direction) const {
    const int footY = static_cast<int>(std::floor(position.y + 0.1f));
    const int firstDirection = static_cast<int>(randomRange(0.0f, 16.0f));
    for (const float radius : {2.0f, 4.0f, 7.0f, 10.0f}) {
        for (int k = 0; k < 16; ++k) {
            const float angle = static_cast<float>((k + firstDirection) % 16) * (Pi / 8.0f);
            const float sx = std::sin(angle);
            const float sz = std::cos(angle);
            const int x = static_cast<int>(std::floor(position.x + sx * radius));
            const int z = static_cast<int>(std::floor(position.z + sz * radius));
            for (int y = footY + 1; y >= footY - 3; --y) {
                if (waterAt(world, x, y, z)) {
                    direction = Vec3{sx, 0.0f, sz};
                    return true;
                }
            }
        }
    }
    return false;
}

void Axolotl::chooseLandHeading(const World& world) {
    landTimer = randomRange(2.0f, 5.0f);
    Vec3 towardsWater{0.0f, 0.0f, 1.0f};
    if (findWaterDirection(world, towardsWater)) {   // it wants back into the water
        landHeading = towardsWater;
        wantsToWalk = true;
        return;
    }
    if (randomRange(0.0f, 1.0f) < 0.3f) {
        wantsToWalk = false;
        return;
    }
    wantsToWalk = true;
    const float angle = randomRange(-Pi, Pi);
    landHeading = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Axolotl::turnTowardsVelocity(float deltaTime, float rate) {
    const float horizontalSquared = velocity.x * velocity.x + velocity.z * velocity.z;
    moving = horizontalSquared > 0.04f;
    if (horizontalSquared > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        yaw = wrapDegrees(yaw + wrapDegrees(targetYaw - yaw) * std::min(1.0f, deltaTime * rate));
    }
    const float horizontal = std::max(std::sqrt(horizontalSquared), 0.3f);
    const float targetPitch = inWater
        ? std::clamp(std::atan2(-velocity.y, horizontal) * RadToDeg, -45.0f, 45.0f) : 0.0f;
    pitchDegrees += (targetPitch - pitchDegrees) * std::min(1.0f, deltaTime * 4.0f);
}

void Axolotl::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float farX = position.x - playerPosition.x;
    const float farZ = position.z - playerPosition.z;
    if (farX * farX + farZ * farZ > 80.0f * 80.0f) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    const float dt = std::min(deltaTime, 0.1f);
    advanceGrowth(dt);
    biteCooldown = std::max(0.0f, biteCooldown - dt);
    preyTimer = std::max(0.0f, preyTimer - dt);
    panicTimer = std::max(0.0f, panicTimer - dt);
    inWater = submergedAt(world, position, height);

    // Playing dead: lies on its side, does not move and heals.
    const bool playingDead = playDeadTimer > 0.0f;
    playDeadBlend += ((playingDead ? 1.0f : 0.0f) - playDeadBlend) * std::min(1.0f, dt * 6.0f);
    if (playingDead) {
        playDeadTimer = std::max(0.0f, playDeadTimer - dt);
        health = std::min(MaxHealth, health + PlayDeadHealPerSecond * dt);
        velocity.x *= 0.8f;
        velocity.z *= 0.8f;
        EntityPhysics::step(world, *this, deltaTime);
        moving = false;
        limbAmount += (0.0f - limbAmount) * std::min(1.0f, dt * 8.0f);
        return;
    }

    if (!inWater) {
        // On land: it walks (slowly) towards the nearest water and dries out after 5 minutes.
        outOfWaterTimer += dt;
        landTimer -= dt;
        if (landTimer <= 0.0f) chooseLandHeading(world);
        const bool fleeing = panicTimer > 0.0f;
        const float speed = (wantsToWalk || fleeing) ? (fleeing ? LandPanicSpeed : LandSpeed) : 0.0f;
        const float blend = std::min(1.0f, dt * 6.0f);
        velocity.x += (landHeading.x * speed - velocity.x) * blend;
        velocity.z += (landHeading.z * speed - velocity.z) * blend;
        if (collidedHorizontally && grounded && speed > 0.0f) velocity.y = 6.0f;   // up a step
        EntityPhysics::step(world, *this, deltaTime);
        turnTowardsVelocity(dt, 6.0f);
        const float horizontalSpeed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
        limbAmount += (std::min(1.0f, horizontalSpeed / LandSpeed) - limbAmount)
            * std::min(1.0f, dt * 8.0f);
        animationPhase += horizontalSpeed * 9.0f * dt;
        soundTimer -= dt;
        if (soundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::AxolotlIdleAir);
            soundTimer = randomRange(4.0f, 9.0f);
        }
        if (outOfWaterTimer > DryOutSeconds) {
            damageTimer -= dt;
            if (damageTimer <= 0.0f) {
                damageTimer = 1.5f;
                hurt(1.0f, Vec3{0.0f, 0.0f, 0.0f});
            }
        }
        return;
    }
    outOfWaterTimer = 0.0f;
    damageTimer = 0.0f;
    landTimer = 0.5f;

    directionTimer -= dt;
    if (directionTimer <= 0.0f) chooseDirection();
    const bool hunting = preyTimer > 0.0f && panicTimer <= 0.0f;
    if (hunting) {   // swim straight at the prey
        swimDirection = Vec3{preyPosition.x - position.x,
                             preyPosition.y - (position.y + height * 0.5f),
                             preyPosition.z - position.z};
        normalise(swimDirection);
        directionTimer = 0.3f;
    }
    const float speed = hunting ? HuntSpeed : (panicTimer > 0.0f ? PanicSpeed : SwimSpeed);
    const float blend = std::min(1.0f, dt * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float step = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, (velocity.x + knockback.x) * step, width, height);
    const bool hitVertical =
        EntityPhysics::moveAxis(world, position, 1, velocity.y * step, width, height);
    EntityPhysics::moveAxis(world, position, 2, (velocity.z + knockback.z) * step, width, height);
    const float decay = std::exp(-6.0f * step);
    knockback.x *= decay;
    knockback.z *= decay;
    if (hitVertical) {   // touched the floor or the ceiling: go the other way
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

    turnTowardsVelocity(dt, 5.0f);
    limbAmount += ((moving ? 1.0f : 0.3f) - limbAmount) * std::min(1.0f, dt * 6.0f);
    animationPhase += dt * (moving ? 6.0f : 2.0f);

    soundTimer -= dt;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::AxolotlIdle);
        soundTimer = randomRange(8.0f, 20.0f);
    }
}

void Axolotl::draw(GLuint shaderProgram) const {
    const SkinModel* model = AxolotlModel::get(skin);
    if (model == nullptr) return;

    std::array<float, AxolotlModel::PartCount> angles{};
    std::array<float, AxolotlModel::PartCount> partYaw{};
    std::array<float, AxolotlModel::PartCount> partRoll{};
    using namespace AxolotlModel;

    const float amount = dying ? 0.0f : limbAmount;
    const float wave = std::sin(animationPhase);
    const float counterWave = std::sin(animationPhase + Pi);
    angles[Body] = dying ? 0.0f : pitchDegrees;
    partYaw[Tail] = wave * 22.0f * (0.4f + 0.6f * amount);       // the tail sways side to side
    partYaw[Head] = -wave * 6.0f * amount;
    // The gills flutter a little all the time (Minecraft: they follow the breathing).
    const float flutter = std::sin(animationPhase * 1.7f) * 10.0f;
    partYaw[LeftGills] = GillYawSign * (-25.0f + flutter);
    partYaw[RightGills] = GillYawSign * (25.0f - flutter);
    angles[TopGills] = 12.0f + flutter * 0.5f;
    if (inWater) {   // legs stick out to the sides and paddle
        partRoll[RightHindLeg] = LegRollSign * 45.0f;
        partRoll[LeftHindLeg] = -LegRollSign * 45.0f;
        partRoll[RightFrontLeg] = LegRollSign * 45.0f;
        partRoll[LeftFrontLeg] = -LegRollSign * 45.0f;
        angles[RightHindLeg] = wave * 20.0f * amount;
        angles[LeftHindLeg] = counterWave * 20.0f * amount;
        angles[RightFrontLeg] = counterWave * 20.0f * amount;
        angles[LeftFrontLeg] = wave * 20.0f * amount;
    } else {         // walking on land: legs swing back and forth
        partRoll[RightHindLeg] = LegRollSign * 15.0f;
        partRoll[LeftHindLeg] = -LegRollSign * 15.0f;
        partRoll[RightFrontLeg] = LegRollSign * 15.0f;
        partRoll[LeftFrontLeg] = -LegRollSign * 15.0f;
        angles[RightHindLeg] = wave * 35.0f * amount;
        angles[LeftHindLeg] = counterWave * 35.0f * amount;
        angles[RightFrontLeg] = counterWave * 35.0f * amount;
        angles[LeftFrontLeg] = wave * 35.0f * amount;
    }

    const float progress = deathProgress();
    const float roll = dying ? -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f))
                             : -90.0f * playDeadBlend;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

MAIN_SPAWN_BLOCK = r'''        // AXOLOTL: 1-3 axolotls in water over clay (like the pools of the lush caves).
        axolotlSpawnTimer -= deltaTime;
        if (axolotlSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextAxolotlSpawnDelay(22.0f, 34.0f);
            axolotlSpawnTimer = nextAxolotlSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalAxolotls = 6;
            int axolotlCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Axolotl) ++axolotlCount;
            }
            if (axolotlCount < MaximumNaturalAxolotls) {
                std::uniform_real_distribution<float> axolotlAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> axolotlDistance(14.0f, 36.0f);
                std::uniform_int_distribution<int> axolotlOffset(-3, 3);
                std::uniform_int_distribution<int> axolotlGroupSize(1, 3);
                std::uniform_real_distribution<float> axolotlVariantRoll(0.0f, 1.0f);
                const Vec3 axolotlPlayer = player.position();
                // The first clay block with at least 2 blocks of water above it in this column.
                const auto findClayPool = [&](int x, int z, int& poolY) {
                    if (!world.isChunkLoadedAt(x, z)) return false;
                    const int surface = world.terrainHeightAt(x, z);
                    for (int y = surface + 3; y >= surface - 3; --y) {
                        Block ground = Block::Air;
                        Block water1 = Block::Air;
                        Block water2 = Block::Air;
                        if (world.tryGetBlockAtWorld(x, y, z, ground) && ground == Block::Clay
                            && world.tryGetBlockAtWorld(x, y + 1, z, water1)
                            && world.tryGetBlockAtWorld(x, y + 2, z, water2)
                            && isWaterBlock(water1) && isWaterBlock(water2)) {
                            poolY = y + 1;
                            return true;
                        }
                    }
                    return false;
                };
                for (int attempt = 0; attempt < 40 && axolotlCount < MaximumNaturalAxolotls;
                     ++attempt) {
                    const float angle = axolotlAngle(naturalMobSpawnRandom);
                    const float distance = axolotlDistance(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        axolotlPlayer.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        axolotlPlayer.z + std::sin(angle) * distance));
                    int centerY = 0;
                    if (!findClayPool(centerX, centerZ, centerY)) continue;

                    const int groupSize = std::min(axolotlGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalAxolotls - axolotlCount);
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + axolotlOffset(naturalMobSpawnRandom);
                        const int z = centerZ + axolotlOffset(naturalMobSpawnRandom);
                        int y = 0;
                        if (!findClayPool(x, z, y)) continue;
                        // Vanilla: lucy, wild, gold and cyan are equally common, blue is 1 in 1200.
                        const float pick = axolotlVariantRoll(naturalMobSpawnRandom);
                        const AxolotlModel::Variant variant =
                            pick < 0.0008f ? AxolotlModel::Variant::Blue
                            : pick < 0.25f ? AxolotlModel::Variant::Lucy
                            : pick < 0.50f ? AxolotlModel::Variant::Wild
                            : pick < 0.75f ? AxolotlModel::Variant::Gold
                                           : AxolotlModel::Variant::Cyan;
                        entityManager.spawn(std::make_unique<Axolotl>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.05f,
                                 static_cast<float>(z) + 0.5f}, variant,
                            std::bernoulli_distribution(0.05)(naturalMobSpawnRandom)));
                        ++axolotlCount;
                    }
                    break;
                }
            }
        }
'''

MAIN_KEY_BLOCK = r'''        // AXOLOTL: ' (apostrophe) puts an axolotl 2.5 blocks in front of the player. Every press
        // picks the next variant (lucy, wild, gold, cyan, blue); Left Shift: baby. It needs water.
        {
            static bool spawnAxolotlKeyWasDown = false;
            static int nextAxolotlVariant = 0;
            const bool spawnAxolotlKeyDown =
                glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;
            if (spawnAxolotlKeyDown && !spawnAxolotlKeyWasDown && !inventoryOpen
                && !craftingOpen) {
                const Vec3 f = camera.forward();
                const float length = std::sqrt(f.x * f.x + f.z * f.z);
                const float fx = length > 0.001f ? f.x / length : 1.0f;
                const float fz = length > 0.001f ? f.z / length : 0.0f;
                const Vec3 feet = player.position();
                const bool babyAxolotl = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                entityManager.spawn(std::make_unique<Axolotl>(
                    Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f},
                    static_cast<AxolotlModel::Variant>(nextAxolotlVariant), babyAxolotl));
                nextAxolotlVariant = (nextAxolotlVariant + 1) % AxolotlModel::VariantCount;
            }
            spawnAxolotlKeyWasDown = spawnAxolotlKeyDown;
        }
'''

MAIN_HUNT_BLOCK = r'''        // AXOLOTL: axolotls hunt cod, salmon and squid within 10 blocks (2 damage per bite).
        for (const auto& hunter : entityManager.entities()) {
            if (hunter->mobType() != MobType::Axolotl || hunter->dying || hunter->dead) continue;
            Axolotl* axolotl = static_cast<Axolotl*>(hunter.get());
            Entity* prey = nullptr;
            float nearest = 10.0f * 10.0f;
            for (const auto& other : entityManager.entities()) {
                if ((other->mobType() != MobType::Fish && other->mobType() != MobType::Squid)
                    || other->dying || other->dead) {
                    continue;
                }
                const float dx = other->position.x - hunter->position.x;
                const float dy = other->position.y - hunter->position.y;
                const float dz = other->position.z - hunter->position.z;
                const float distanceSquared = dx * dx + dy * dy + dz * dz;
                if (distanceSquared < nearest) {
                    nearest = distanceSquared;
                    prey = other.get();
                }
            }
            if (prey == nullptr) continue;
            const Vec3 preyCentre{prey->position.x, prey->position.y + prey->height * 0.5f,
                                  prey->position.z};
            axolotl->setPrey(preyCentre);
            if (axolotl->tryBite(preyCentre)) {
                const float dx = preyCentre.x - hunter->position.x;
                const float dz = preyCentre.z - hunter->position.z;
                const float length = std::max(std::sqrt(dx * dx + dz * dz), 0.001f);
                prey->hurt(2.0f, Vec3{dx / length * 2.0f, 0.0f, dz / length * 2.0f});
            }
        }
'''

LLAMA_ANCHOR = ('        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the '
                'player hurts.\n')
SLIME_FROG_ANCHOR = ('        // SLIME_FROG: quick previews, the mob appears 2.5 blocks in front of '
                     'the player.\n')
SQUID_INCLUDE = '#include "entities/mobs/passive/squid/SquidModel.hpp"'
SQUID_INIT = '    if (!SquidModel::initialize()) std::cerr << "Squid model unavailable\\n";'
SQUID_SHUTDOWN = '    SquidModel::shutdown();'
SQUID_TIMER = '    float squidSpawnTimer = 14.0f;'
CAMEL_ANCHOR = '        camelSpawnTimer -= deltaTime;'

# Everything is inserted BEFORE the anchor line, so the dolphin / turtle scripts (which insert
# after / before the same anchors) keep working and stay idempotent.
PATCHES = [
    ("src/entities/core/Entity.hpp",
     "    Arrow,",
     "    Axolotl,   // AXOLOTL\n    Arrow,",
     "    Axolotl,"),

    ("src/MobSound.hpp",
     "    BowHit,",
     "    AxolotlIdle,   // AXOLOTL\n"
     "    AxolotlIdleAir,\n"
     "    AxolotlHurt,\n"
     "    AxolotlDeath,\n"
     "    AxolotlAttack,\n"
     "    BowHit,",
     "    AxolotlIdle,"),

    ("src/SoundManager.cpp",
     "    case MobSound::BowHit: return 0.8f;",
     "    case MobSound::AxolotlIdle: return 0.7f;   // AXOLOTL\n"
     "    case MobSound::AxolotlIdleAir: return 0.7f;\n"
     "    case MobSound::AxolotlHurt: return 0.9f;\n"
     "    case MobSound::AxolotlDeath: return 0.9f;\n"
     "    case MobSound::AxolotlAttack: return 0.8f;\n"
     "    case MobSound::BowHit: return 0.8f;",
     "    case MobSound::AxolotlIdle:"),

    ("src/SoundManager.cpp",
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},',
     '        {MobSound::AxolotlIdle, "entities/axolotl", numberedNames("idle", 5)},   // AXOLOTL\n'
     '        {MobSound::AxolotlIdleAir, "entities/axolotl", numberedNames("idle_air", 5)},\n'
     '        {MobSound::AxolotlHurt, "entities/axolotl", numberedNames("hurt", 4)},\n'
     '        {MobSound::AxolotlDeath, "entities/axolotl", numberedNames("death", 2)},\n'
     '        {MobSound::AxolotlAttack, "entities/axolotl", numberedNames("attack", 4)},\n'
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},',
     "{MobSound::AxolotlIdle,"),

    ("src/main.cpp",
     SQUID_INCLUDE,
     '#include "entities/mobs/passive/axolotl/Axolotl.hpp"   // AXOLOTL\n'
     '#include "entities/mobs/passive/axolotl/AxolotlModel.hpp"\n' + SQUID_INCLUDE,
     '#include "entities/mobs/passive/axolotl/Axolotl.hpp"'),

    ("src/main.cpp",
     SQUID_INIT,
     '    if (!AxolotlModel::initialize()) std::cerr << "Axolotl model unavailable\\n";   // AXOLOTL\n'
     + SQUID_INIT,
     "AxolotlModel::initialize()"),

    ("src/main.cpp",
     SQUID_SHUTDOWN,
     '    AxolotlModel::shutdown();   // AXOLOTL\n' + SQUID_SHUTDOWN,
     "AxolotlModel::shutdown()"),

    ("src/main.cpp",
     SQUID_TIMER,
     '    float axolotlSpawnTimer = 20.0f;   // AXOLOTL\n' + SQUID_TIMER,
     "float axolotlSpawnTimer"),

    ("src/main.cpp",
     CAMEL_ANCHOR,
     MAIN_SPAWN_BLOCK + CAMEL_ANCHOR,
     "// AXOLOTL: 1-3 axolotls in water over clay"),

    ("src/main.cpp",
     LLAMA_ANCHOR,
     MAIN_HUNT_BLOCK + LLAMA_ANCHOR,
     "// AXOLOTL: axolotls hunt cod"),

    ("src/main.cpp",
     SLIME_FROG_ANCHOR,
     MAIN_KEY_BLOCK + SLIME_FROG_ANCHOR,
     "// AXOLOTL: ' (apostrophe)"),
]

NEW_FILES = {
    AX_DIR + "AxolotlModel.hpp": AXOLOTL_MODEL_HPP,
    AX_DIR + "AxolotlModel.cpp": AXOLOTL_MODEL_CPP,
    AX_DIR + "Axolotl.hpp": AXOLOTL_HPP,
    AX_DIR + "Axolotl.cpp": AXOLOTL_CPP,
}

ASSETS = (
    "assets/textures/entity/axolotl/axolotl_lucy.png",
    "assets/textures/entity/axolotl/axolotl_wild.png",
    "assets/textures/entity/axolotl/axolotl_gold.png",
    "assets/textures/entity/axolotl/axolotl_cyan.png",
    "assets/textures/entity/axolotl/axolotl_blue.png",
    "assets/audio/entities/axolotl/idle1.ogg",
    "assets/audio/entities/axolotl/idle_air1.ogg",
    "assets/audio/entities/axolotl/hurt1.ogg",
    "assets/audio/entities/axolotl/death1.ogg",
    "assets/audio/entities/axolotl/attack1.ogg",
)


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
    for asset in ASSETS:
        if not os.path.exists(os.path.join(ROOT, asset)):
            print("warning: missing asset " + asset)

    texts = {}
    errors = []
    for path, old, new, marker in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if marker in text:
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

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_axolotl"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)
    for path, text in NEW_FILES.items():
        full = os.path.join(ROOT, path)
        if os.path.exists(full) and read(full) == text:
            continue
        os.makedirs(os.path.dirname(full), exist_ok=True)
        write(full, text)
        changed.append(path + " (new)")

    print("Axolotl applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    if changed:
        print("Rebuild: if CMake does not glob sources, re-run cmake so the new .cpp files compile.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
