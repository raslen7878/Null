#!/usr/bin/env python3
"""SLIME_FROG: adds the slime and the frog, with keys to spawn them for testing.

New files : src/entities/mobs/hostile/slime/{Slime,SlimeModel}.{hpp,cpp}
            src/entities/mobs/passive/frog/{Frog,FrogModel}.{hpp,cpp}
            (CMake globs src/entities/*.cpp by itself.)
Patched   : Entity.hpp (MobType::Slime, Frog), MobSound.hpp + SoundManager.cpp (10 sounds),
            EntityManager.cpp (slimes split when they die, frogs hunt small slimes),
            main.cpp (model load/unload, slime touch damage, spawn keys, natural spawn in swamps).

Keys      : Z = frog (Shift = warm frog, Ctrl = cold frog)
            X = large slime (Shift = medium, Ctrl = small)
            They appear 2.5 blocks in front of you.
Slime     : sizes 4 / 2 / 1, health = size * size, hops after you within 16 blocks, size 2 and 4
            hurt on touch (damage = size, 4 hearts max), size 1 is harmless. A dead 4 or 2 splits
            into 2-4 slimes of half its size. The shell is drawn semi transparent.
Frog      : 10 health, hops about, croaks, runs away when hurt, eats small slimes within 10 blocks.
            Variants temperate / warm / cold (the three skins).
Spawn     : swamps only. Slimes at night (up to 6, one every 25-40 s), frogs day or night (up to 6,
            one every 20-35 s), 20-40 blocks from you on swamp grass / dirt / mud.
No drops yet (slimeball and froglight come in the next script: look for SLIME_DROP_HOOK).

Idempotent (marker SLIME_FROG). Backups <file>.before_slime_frog. Run from the project root,
then rebuild: cmake --build build   (re-run cmake if the new .cpp files are not found).
"""
import sys
from pathlib import Path

MARK = "SLIME_FROG"
BACKUP = ".before_slime_frog"

NEW_FILES = {
    'entities/mobs/hostile/slime/SlimeModel.hpp': r'''#pragma once

#include "entities/render/SkinModel.hpp"

// SLIME_FROG: the slime skin (slime.png, 64 x 32) is drawn in two passes: the inner body with
// the eyes and mouth (opaque), then the outer 8 x 8 x 8 shell (semi transparent, alpha 180).
namespace SlimeModel {

bool initialize();
void shutdown();
const SkinModel* inner();   // body 6 x 6 x 6, eyes, mouth
const SkinModel* outer();   // translucent shell

}
''',
    'entities/mobs/hostile/slime/SlimeModel.cpp': r'''#include "entities/mobs/hostile/slime/SlimeModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::unique_ptr<SkinModel> innerModel;
std::unique_ptr<SkinModel> outerModel;

// y up, feet on y = 0, the face looks towards +z (the vanilla model with y' = 24 - y, z' = -z).
//   outer shell 8x8x8 at (0,0)      inner body 6x6x6 at (0,16)
//   eyes 2x2x2 at (32,0) and (32,4) mouth 1x1x1 at (32,8)
std::vector<ModelPart> innerParts() {
    const Vec3 origin{0.0f, 0.0f, 0.0f};
    std::vector<ModelPart> parts;
    parts.push_back({origin, {-3.0f, 1.0f, -3.0f}, {3.0f, 7.0f, 3.0f}, 0, 16});
    parts.push_back({origin, {-3.25f, 4.0f, 1.5f}, {-1.25f, 6.0f, 3.5f}, 32, 0});
    parts.push_back({origin, {1.25f, 4.0f, 1.5f}, {3.25f, 6.0f, 3.5f}, 32, 4});
    parts.push_back({origin, {0.0f, 2.0f, 2.5f}, {1.0f, 3.0f, 3.5f}, 32, 8});
    return parts;
}

std::vector<ModelPart> outerParts() {
    std::vector<ModelPart> parts;
    parts.push_back({{0.0f, 0.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0});
    return parts;
}

}

namespace SlimeModel {

bool initialize() {
    shutdown();
    const char* path = "assets/textures/entity/slime/slime.png";
    innerModel = std::make_unique<SkinModel>(path, innerParts(), PixelScale);
    outerModel = std::make_unique<SkinModel>(path, outerParts(), PixelScale);
    if (!innerModel->isValid() || !outerModel->isValid()) {
        std::cerr << "Could not load slime skin '" << path << "'\n";
        shutdown();
        return false;
    }
    return true;
}

void shutdown() {
    innerModel.reset();
    outerModel.reset();
}

const SkinModel* inner() { return innerModel.get(); }
const SkinModel* outer() { return outerModel.get(); }

}
''',
    'entities/mobs/hostile/slime/Slime.hpp': r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/hostile/slime/SlimeModel.hpp"

// SLIME_FROG: a slime hops around and, when the player is near, hops towards them. Size 4
// (large), 2 (medium) or 1 (small). Health = size * size. Medium and large slimes hurt on
// touch (damage = size); the small ones are harmless. A dead slime of size 2 or 4 splits into
// 2-4 slimes of half its size (EntityManager spawns them, see takeSplitCount).
class Slime : public Entity {
public:
    explicit Slime(Vec3 feetPosition, int size = 4);

    MobType mobType() const override { return MobType::Slime; }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    int size() const { return slimeSize; }
    float contactDamage() const { return slimeSize > 1 ? static_cast<float>(slimeSize) : 0.0f; }
    // True once when the slime touches the player (then main.cpp hurts the player).
    bool attackPlayer(Vec3 playerPosition);
    // How many smaller slimes this dead slime still has to spawn (returns it once, then 0).
    int takeSplitCount();

private:
    int slimeSize;
    float jumpTimer{1.0f};
    float attackCooldown{0.0f};
    float stretch{0.0f};         // > 0 stretched (in the air), < 0 squashed (just landed)
    float hopSpeed{2.5f};
    Vec3 hopDirection{0.0f, 0.0f, 1.0f};
    bool wasGrounded{false};
    int splitCount{0};
};
''',
    'entities/mobs/hostile/slime/Slime.cpp': r'''#include "entities/mobs/hostile/slime/Slime.hpp"

#include "entities/core/EntityPhysics.hpp"
#include "Player.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float HopVelocity = 8.0f;         // upward speed of a hop
constexpr float ChaseRange = 16.0f;         // the player this close is hunted
constexpr float DespawnDistance = 100.0f;
constexpr float AttackReach = 0.25f;        // gap between the two hit boxes
constexpr float AttackCooldownSeconds = 0.9f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

int clampSize(int size) { return size >= 4 ? 4 : (size >= 2 ? 2 : 1); }

}

Slime::Slime(Vec3 feetPosition, int size)
    : Entity(feetPosition, 0.52f * static_cast<float>(clampSize(size)),
             0.52f * static_cast<float>(clampSize(size)),
             static_cast<float>(clampSize(size) * clampSize(size))),
      slimeSize(clampSize(size)) {
    yaw = randomRange(-180.0f, 180.0f);
    jumpTimer = randomRange(0.3f, 1.6f);
}

void Slime::onHurt(bool died) {
    pendingSounds.push_back(slimeSize > 1 ? MobSound::SlimeBig : MobSound::SlimeSmall);
    if (died && slimeSize > 1) {
        splitCount = 2 + static_cast<int>(randomRange(0.0f, 2.999f));
    }
    // SLIME_DROP_HOOK
}

int Slime::takeSplitCount() {
    const int count = splitCount;
    splitCount = 0;
    return count;
}

bool Slime::attackPlayer(Vec3 playerPosition) {
    if (dying || dead || slimeSize <= 1 || attackCooldown > 0.0f) return false;
    const float dx = std::max(
        0.0f, std::abs(position.x - playerPosition.x) - (width + Player::Width) * 0.5f);
    const float dz = std::max(
        0.0f, std::abs(position.z - playerPosition.z) - (width + Player::Width) * 0.5f);
    const float verticalGap = std::max({
        0.0f,
        playerPosition.y - (position.y + height),
        position.y - (playerPosition.y + Player::Height)
    });
    if (dx * dx + dz * dz > AttackReach * AttackReach || verticalGap > 0.4f) return false;
    attackCooldown = AttackCooldownSeconds;
    return true;
}

void Slime::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float horizontalToPlayer = std::sqrt(dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer);
    if (horizontalToPlayer > DespawnDistance) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);
    const bool chasing = horizontalToPlayer < ChaseRange
        && std::abs(playerPosition.y - position.y) < 6.0f;

    if (grounded) {
        if (!wasGrounded) {   // just landed: squash
            stretch = -0.3f;
            jumpTimer = chasing ? randomRange(0.35f, 0.8f) : randomRange(0.7f, 2.0f);
        }
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        jumpTimer -= deltaTime;
        if (jumpTimer <= 0.0f) {
            bool hop = true;
            if (chasing && horizontalToPlayer > 0.05f) {
                hopDirection = {dxToPlayer / horizontalToPlayer, 0.0f,
                                dzToPlayer / horizontalToPlayer};
            } else if (randomRange(0.0f, 1.0f) < 0.75f) {
                const float angle = randomRange(-Pi, Pi);
                hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
            } else {
                hop = false;   // rest a little longer
                jumpTimer = randomRange(0.6f, 1.6f);
            }
            if (hop) {
                hopSpeed = 2.0f + 0.35f * static_cast<float>(slimeSize);
                velocity.x = hopDirection.x * hopSpeed;
                velocity.z = hopDirection.z * hopSpeed;
                velocity.y = HopVelocity;
                stretch = 0.25f;
                pendingSounds.push_back(slimeSize > 1 ? MobSound::SlimeBig : MobSound::SlimeSmall);
            }
        }
    } else {
        velocity.x = hopDirection.x * hopSpeed;
        velocity.z = hopDirection.z * hopSpeed;
    }
    if (hopDirection.x != 0.0f || hopDirection.z != 0.0f) {
        const float target = std::atan2(hopDirection.x, hopDirection.z) * 57.29577951f;
        const float maxTurn = 360.0f * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(target - yaw), -maxTurn, maxTurn));
    }

    EntityPhysics::step(world, *this, deltaTime);
    wasGrounded = grounded;
    const float target = grounded ? 0.0f : 0.2f;
    stretch += (target - stretch) * std::min(1.0f, 12.0f * deltaTime);
}

void Slime::draw(GLuint shaderProgram) const {
    const SkinModel* inner = SlimeModel::inner();
    const SkinModel* outer = SlimeModel::outer();
    if (inner == nullptr || outer == nullptr) return;
    const float progress = deathProgress();
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float size = static_cast<float>(slimeSize);
    const float shrink = 1.0f - 0.85f * progress;
    const float scaleY = size * (1.0f + stretch) * shrink;
    const float scaleXZ = size / (1.0f + stretch * 0.5f) * shrink;
    const Vec3 scale{scaleXZ, scaleY, scaleXZ};
    inner->draw(shaderProgram, position, yaw, nullptr, 0, flash, 0.0f, nullptr, nullptr,
                0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);
    // The outer shell is semi transparent (alpha 180 in the skin).
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    outer->draw(shaderProgram, position, yaw, nullptr, 0, flash, 0.0f, nullptr, nullptr,
                0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);
    glDisable(GL_BLEND);
}
''',
    'entities/mobs/passive/frog/FrogModel.hpp': r'''#pragma once

#include "entities/render/SkinModel.hpp"

// SLIME_FROG: the frog (48 x 48 skins frog_temperate / frog_warm / frog_cold), built from the
// vanilla FrogModel: a body box and a head box of the same size (the head is 2 pixels higher
// and carries the eyes), two arms, two hind legs under the back, and the flat hand / foot
// pads. The body carries the head, eyes and arms (tilts in a jump); the legs are separate.
namespace FrogModel {

enum class Variant { Temperate, Warm, Cold };

enum Part {
    Body,
    Head,
    RightEye,
    LeftEye,
    RightArm,
    LeftArm,
    RightHand,
    LeftHand,
    RightLeg,
    LeftLeg,
    RightFoot,
    LeftFoot,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(Variant variant);

}
''',
    'entities/mobs/passive/frog/FrogModel.cpp': r'''#include "entities/mobs/passive/frog/FrogModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::array<std::unique_ptr<SkinModel>, 3> models;

ModelPart make(Vec3 pivot, Vec3 boxMin, Vec3 boxMax, int u, int v, int parent = -1,
               float inflate = 0.0f) {
    ModelPart part{pivot, boxMin, boxMax, u, v};
    part.parent = parent;
    part.inflate = inflate;
    return part;
}

// Converted from the vanilla model (y' = 24 - y, z' = 0.5 - z, x unchanged): y up, feet on
// y = 0, the face looks towards +z, the body is centred on the entity position.
//   body 7x3x9 (3,1)   head 7x3x9 (0,13)   eyes 3x2x3 (0,0) (0,5)
//   arms 2x3x3 (0,38) (0,32)   legs 3x3x4 (0,25) (14,25)
//   hand / foot pads 8x0x8: (2,40) (18,40) / (18,32) (2,32)
std::vector<ModelPart> makeParts() {
    using namespace FrogModel;
    constexpr float Pad = 0.02f;   // the flat pads sit just above the ground
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = make({0.0f, 2.0f, -3.5f}, {-3.5f, -1.0f, -1.0f}, {3.5f, 2.0f, 8.0f}, 3, 1);
    parts[Head] = make({0.0f, 4.0f, -2.5f}, {-3.5f, -1.0f, -2.0f}, {3.5f, 2.0f, 7.0f}, 0, 13,
                       Body, 0.05f);
    parts[RightEye] = make({0.0f, 4.0f, -2.5f}, {-3.5f, 2.0f, 3.0f}, {-0.5f, 4.0f, 6.0f}, 0, 0,
                           Head);
    parts[LeftEye] = make({0.0f, 4.0f, -2.5f}, {0.5f, 2.0f, 3.0f}, {3.5f, 4.0f, 6.0f}, 0, 5,
                          Head);
    parts[RightArm] = make({-4.0f, 3.0f, 3.0f}, {-1.0f, -3.0f, -2.0f}, {1.0f, 0.0f, 1.0f}, 0, 38,
                           Body);
    parts[LeftArm] = make({4.0f, 3.0f, 3.0f}, {-1.0f, -3.0f, -2.0f}, {1.0f, 0.0f, 1.0f}, 0, 32,
                          Body);
    parts[RightHand] = make({-4.0f, 0.0f, 3.0f}, {-4.0f, Pad, -3.0f}, {4.0f, Pad, 5.0f}, 2, 40,
                            RightArm);
    parts[LeftHand] = make({4.0f, 0.0f, 4.0f}, {-4.0f, Pad, -4.0f}, {4.0f, Pad, 4.0f}, 18, 40,
                           LeftArm);
    parts[RightLeg] = make({-3.5f, 3.0f, -3.5f}, {-2.0f, -3.0f, -2.0f}, {1.0f, 0.0f, 2.0f}, 0, 25);
    parts[LeftLeg] = make({3.5f, 3.0f, -3.5f}, {-1.0f, -3.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 14, 25);
    parts[RightFoot] = make({-5.5f, 0.0f, -3.5f}, {-4.0f, Pad, -4.0f}, {4.0f, Pad, 4.0f}, 18, 32,
                            RightLeg);
    parts[LeftFoot] = make({5.5f, 0.0f, -3.5f}, {-4.0f, Pad, -4.0f}, {4.0f, Pad, 4.0f}, 2, 32,
                           LeftLeg);
    return parts;
}

}

namespace FrogModel {

bool initialize() {
    shutdown();
    const char* paths[3] = {
        "assets/textures/entity/frog/frog_temperate.png",
        "assets/textures/entity/frog/frog_warm.png",
        "assets/textures/entity/frog/frog_cold.png",
    };
    bool any = false;
    for (std::size_t index = 0; index < models.size(); ++index) {
        models[index] = std::make_unique<SkinModel>(paths[index], makeParts(), PixelScale);
        if (!models[index]->isValid()) {
            std::cerr << "Could not load frog skin '" << paths[index] << "'\n";
            models[index].reset();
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
    return model != nullptr ? model : models[0].get();
}

}
''',
    'entities/mobs/passive/frog/Frog.hpp': r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/frog/FrogModel.hpp"

// SLIME_FROG: a peaceful frog (vanilla: 10 health, long jumps every 5-7 s with small steps in
// between, panics when hurt, and eats small slimes within 10 blocks: when closer than 1.75
// blocks it shoots its tongue, pulls the slime in and 0.3 s later eats it). EntityManager hands
// it the nearest small slime with setPrey every frame.
class Frog : public Entity {
public:
    explicit Frog(Vec3 feetPosition, FrogModel::Variant variant = FrogModel::Variant::Temperate);

    MobType mobType() const override { return MobType::Frog; }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    void setPrey(Entity* target) { prey = target; }
    FrogModel::Variant variant() const { return frogVariant; }

private:
    FrogModel::Variant frogVariant;
    Entity* prey{nullptr};
    float jumpTimer{1.0f};
    float longJumpTimer{5.0f};
    float sayTimer{8.0f};
    float eatCooldown{0.0f};
    float tongueTimer{0.0f};     // > 0 while the tongue is out
    float fleeTimer{0.0f};
    float airBlend{0.0f};
    float jumpAmount{1.0f};      // 1 = long jump pose, smaller for a little step
    float hopSpeed{2.0f};
    Vec3 hopDirection{0.0f, 0.0f, 1.0f};
    bool wasGrounded{false};
};
''',
    'entities/mobs/passive/frog/Frog.cpp': r'''#include "entities/mobs/passive/frog/Frog.hpp"

#include "entities/core/EntityPhysics.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float LongJumpVelocity = 7.5f;
constexpr float LongJumpSpeed = 5.0f;
constexpr float StepVelocity = 4.5f;
constexpr float StepSpeed = 1.6f;
constexpr float HuntVelocity = 5.0f;
constexpr float HuntSpeed = 2.6f;
constexpr float FleeVelocity = 7.0f;
constexpr float FleeSpeed = 4.2f;
constexpr float TongueReach = 1.75f;      // ShootTongue.EATING_DISTANCE
constexpr float TongueDuration = 0.3f;    // 6 ticks between the tongue and the bite
constexpr float DespawnDistance = 100.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

}

Frog::Frog(Vec3 feetPosition, FrogModel::Variant variant)
    : Entity(feetPosition, 0.5f, 0.5f, 10.0f), frogVariant(variant) {
    yaw = randomRange(-180.0f, 180.0f);
    jumpTimer = randomRange(0.5f, 2.5f);
    longJumpTimer = randomRange(3.0f, 7.0f);   // TIME_BETWEEN_LONG_JUMPS 100-140 ticks
    sayTimer = randomRange(6.0f, 16.0f);
}

void Frog::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FrogDeath : MobSound::FrogHurt);
    if (!died) {   // AnimalPanic: run away
        const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
        if (length > 0.01f) {
            hopDirection = {knockback.x / length, 0.0f, knockback.z / length};
        } else {
            const float angle = randomRange(-Pi, Pi);
            hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
        }
        fleeTimer = 3.0f;
        jumpTimer = 0.0f;
        tongueTimer = 0.0f;
    }
}

void Frog::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    if (dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer > DespawnDistance * DespawnDistance) {
        dead = true;
        return;
    }
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    eatCooldown = std::max(0.0f, eatCooldown - deltaTime);
    fleeTimer = std::max(0.0f, fleeTimer - deltaTime);
    longJumpTimer -= deltaTime;

    const bool preyValid = prey != nullptr && !prey->dying && !prey->dead && fleeTimer <= 0.0f;
    float preyDx = 0.0f;
    float preyDz = 0.0f;
    float preyDistance = 0.0f;
    if (preyValid) {
        preyDx = prey->position.x - position.x;
        preyDz = prey->position.z - position.z;
        preyDistance = std::sqrt(preyDx * preyDx + preyDz * preyDz);
    }

    if (tongueTimer > 0.0f) {
        // The tongue is out: the frog stays still, the slime is pulled in, then eaten.
        tongueTimer -= deltaTime;
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        if (preyValid && preyDistance > 0.05f) {
            prey->knockback = Vec3{-preyDx / preyDistance * 6.0f, 0.0f,
                                   -preyDz / preyDistance * 6.0f};
            yaw = wrapDegrees(std::atan2(preyDx, preyDz) * 57.29577951f);
        }
        if (tongueTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FrogEat);
            if (preyValid && preyDistance < TongueReach + 0.6f) {
                prey->hurt(10.0f, Vec3{0.0f, 0.0f, 0.0f});
            }
            eatCooldown = 1.0f;
            prey = nullptr;
        }
    } else if (grounded) {
        if (!wasGrounded) {   // landed
            pendingSounds.push_back(MobSound::FrogStep);
            jumpTimer = (preyValid ? randomRange(0.15f, 0.4f) : randomRange(0.8f, 2.6f));
        }
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        if (preyValid && preyDistance < TongueReach && eatCooldown <= 0.0f) {
            pendingSounds.push_back(MobSound::FrogTongue);
            tongueTimer = TongueDuration;
        } else {
            jumpTimer -= deltaTime;
            if (jumpTimer <= 0.0f) {
                bool hop = true;
                float jumpVelocity = StepVelocity;
                if (fleeTimer > 0.0f) {
                    hopSpeed = FleeSpeed;   // direction was set when it got hurt
                    jumpVelocity = FleeVelocity;
                    jumpAmount = 1.0f;
                } else if (preyValid && preyDistance > 0.05f) {
                    hopDirection = {preyDx / preyDistance, 0.0f, preyDz / preyDistance};
                    hopSpeed = HuntSpeed;
                    jumpVelocity = HuntVelocity;
                    jumpAmount = 0.6f;
                } else if (longJumpTimer <= 0.0f) {
                    const float angle = randomRange(-Pi, Pi);
                    hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
                    hopSpeed = LongJumpSpeed;
                    jumpVelocity = LongJumpVelocity;
                    jumpAmount = 1.0f;
                    longJumpTimer = randomRange(5.0f, 7.0f);
                    pendingSounds.push_back(MobSound::FrogJump);
                } else if (randomRange(0.0f, 1.0f) < 0.5f) {
                    const float angle = randomRange(-Pi, Pi);
                    hopDirection = {std::sin(angle), 0.0f, std::cos(angle)};
                    hopSpeed = StepSpeed;
                    jumpAmount = 0.4f;
                } else {
                    hop = false;
                    jumpTimer = randomRange(0.8f, 2.5f);
                }
                if (hop) {
                    velocity.x = hopDirection.x * hopSpeed;
                    velocity.z = hopDirection.z * hopSpeed;
                    velocity.y = jumpVelocity;
                    yaw = wrapDegrees(std::atan2(hopDirection.x, hopDirection.z) * 57.29577951f);
                }
            }
        }
    } else {
        velocity.x = hopDirection.x * hopSpeed;
        velocity.z = hopDirection.z * hopSpeed;
    }

    EntityPhysics::step(world, *this, deltaTime);
    wasGrounded = grounded;
    airBlend += ((grounded ? 0.0f : 1.0f) - airBlend) * std::min(1.0f, 16.0f * deltaTime);

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::FrogSay);
        sayTimer = randomRange(8.0f, 22.0f);
    }
}

void Frog::draw(GLuint shaderProgram) const {
    const SkinModel* model = FrogModel::get(frogVariant);
    if (model == nullptr) return;
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // FROG_JUMP pose of the vanilla animation: the body (with head and arms) tilts back 22.5
    // degrees, the arms reach forwards 56 degrees and the legs kick back 45 degrees.
    const float pose = airBlend * jumpAmount;
    std::array<float, FrogModel::PartCount> angles{};
    angles[FrogModel::Body] = -22.5f * pose;
    angles[FrogModel::RightArm] = -56.14f * pose;
    angles[FrogModel::LeftArm] = -56.14f * pose;
    angles[FrogModel::RightLeg] = 45.0f * pose;
    angles[FrogModel::LeftLeg] = 45.0f * pose;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{1.0f, 1.0f, 1.0f});
}
''',
}


def find_root():
    here = Path(__file__).resolve().parent
    for c in (Path.cwd(), here, here.parent):
        if (c / "src" / "main.cpp").exists():
            return c
    sys.exit("src/main.cpp not found - run this from the project root.")


def locate(root, name, preferred):
    for rel in preferred:
        if (root / rel).exists():
            return root / rel
    hits = [h for h in (root / "src").rglob(name)
            if "build" not in h.parts and not h.name.endswith(".cpp") == (name.endswith(".hpp"))]
    hits = [h for h in (root / "src").rglob(name) if "build" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


SOUND_GAINS = """    case MobSound::SlimeBig: return 0.8f;   // SLIME_FROG
    case MobSound::SlimeSmall: return 0.8f;
    case MobSound::SlimeAttack: return 0.9f;
    case MobSound::FrogSay: return 0.8f;
    case MobSound::FrogHurt: return 0.9f;
    case MobSound::FrogDeath: return 0.9f;
    case MobSound::FrogStep: return 0.5f;
    case MobSound::FrogJump: return 0.7f;
    case MobSound::FrogEat: return 0.9f;
    case MobSound::FrogTongue: return 0.8f;
"""

SOUND_SOURCES = """        {MobSound::SlimeBig, "entities/slime", numberedNames("big", 4)},   // SLIME_FROG
        {MobSound::SlimeSmall, "entities/slime", numberedNames("small", 5)},
        {MobSound::SlimeAttack, "entities/slime", numberedNames("attack", 2)},
        {MobSound::FrogSay, "entities/frog", numberedNames("idle", 3)},
        {MobSound::FrogHurt, "entities/frog", numberedNames("hurt", 2)},
        {MobSound::FrogDeath, "entities/frog", numberedNames("death", 1)},
        {MobSound::FrogStep, "entities/frog", numberedNames("step", 2)},
        {MobSound::FrogJump, "entities/frog", numberedNames("long_jump", 2)},
        {MobSound::FrogEat, "entities/frog", numberedNames("eat", 2)},
        {MobSound::FrogTongue, "entities/frog", numberedNames("tongue", 2)},
"""

MANAGER_FNS = """// SLIME_FROG: a frog goes after the nearest small slime.
void updateFrogHunting(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HuntRange = 10.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Frog) continue;
        Entity* best = nullptr;
        float bestDistance = HuntRange * HuntRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                if (other->mobType() != MobType::Slime || other->dying || other->dead
                    || static_cast<Slime*>(other.get())->size() != 1) {
                    continue;
                }
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < bestDistance) {
                    bestDistance = distance;
                    best = other.get();
                }
            }
        }
        static_cast<Frog*>(entity.get())->setPrey(best);
    }
}

// SLIME_FROG: a slime that just died splits into 2-4 slimes of half its size.
void spawnSlimeSplits(std::vector<std::unique_ptr<Entity>>& list) {
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Slime) continue;
        Slime* slime = static_cast<Slime*>(entity.get());
        const int count = slime->takeSplitCount();
        for (int index = 0; index < count; ++index) {
            const float angle = 6.28318530718f * (static_cast<float>(index) + 0.5f)
                / static_cast<float>(count);
            const float offset = 0.22f * static_cast<float>(slime->size());
            const float cosine = std::cos(angle);
            const float sine = std::sin(angle);
            auto child = std::make_unique<Slime>(
                Vec3{entity->position.x + cosine * offset, entity->position.y + 0.1f,
                     entity->position.z + sine * offset},
                slime->size() / 2);
            child->knockback = Vec3{cosine * 3.0f, 0.0f, sine * 3.0f};
            born.push_back(std::move(child));
        }
    }
    for (auto& child : born) list.push_back(std::move(child));
}
"""

MAIN_ATTACK = """        // SLIME_FROG: a medium or large slime that touches the player hurts (damage = its size).
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Slime
                && static_cast<Slime*>(entity.get())->attackPlayer(player.position())) {
                if (shieldBlocks(entity->position)) {
                    soundManager.playGlobalSound(MobSound::ShieldBlock);
                } else if (survival.damage(static_cast<Slime*>(entity.get())->contactDamage(),
                                           inventory)) {
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
                    survival.addExhaustion(0.1f);
                }
            }
        }
"""

MAIN_KEYS = """        // SLIME_FROG: quick previews, the mob appears 2.5 blocks in front of the player.
        // Z = frog (Shift warm, Ctrl cold)   X = large slime (Shift medium, Ctrl small)
        static bool spawnFrogKeyWasDown = false;
        static bool spawnSlimeKeyWasDown = false;
        const bool frogSlimeShift = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
        const bool frogSlimeControl = glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS;
        const auto frogSlimeSpot = [&]() {
            const Vec3 f = camera.forward();
            const float length = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = length > 0.001f ? f.x / length : 1.0f;
            const float fz = length > 0.001f ? f.z / length : 0.0f;
            const Vec3 feet = player.position();
            return Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f};
        };
        const bool spawnFrogKeyDown = glfwGetKey(window, GLFW_KEY_Z) == GLFW_PRESS;
        if (spawnFrogKeyDown && !spawnFrogKeyWasDown && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Frog>(
                frogSlimeSpot(),
                frogSlimeShift ? FrogModel::Variant::Warm
                : frogSlimeControl ? FrogModel::Variant::Cold
                                   : FrogModel::Variant::Temperate));
        }
        spawnFrogKeyWasDown = spawnFrogKeyDown;
        const bool spawnSlimeKeyDown = glfwGetKey(window, GLFW_KEY_X) == GLFW_PRESS;
        if (spawnSlimeKeyDown && !spawnSlimeKeyWasDown && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Slime>(
                frogSlimeSpot(), frogSlimeShift ? 2 : (frogSlimeControl ? 1 : 4)));
        }
        spawnSlimeKeyWasDown = spawnSlimeKeyDown;
"""

MAIN_SPAWN = """        // SLIME_FROG: swamps have frogs (any time) and slimes (at night).
        slimeSpawnTimer -= deltaTime;
        frogSpawnTimer -= deltaTime;
        if (slimeSpawnTimer <= 0.0f || frogSpawnTimer <= 0.0f) {
            const bool slimeTurn = slimeSpawnTimer <= 0.0f;
            if (slimeTurn) {
                std::uniform_real_distribution<float> nextDelay(25.0f, 40.0f);
                slimeSpawnTimer = nextDelay(naturalMobSpawnRandom);
            } else {
                std::uniform_real_distribution<float> nextDelay(20.0f, 35.0f);
                frogSpawnTimer = nextDelay(naturalMobSpawnRandom);
            }
            int slimeCount = 0;
            int frogCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Slime) ++slimeCount;
                if (entity->mobType() == MobType::Frog) ++frogCount;
            }
            if (slimeTurn ? (slimeCount < 6 && dayNight.isNight()) : frogCount < 6) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int z = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z)
                        || world.biomeAtWorld(x, z) != BiomeType::Swamp) {
                        continue;
                    }
                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lower = Block::Air;
                    Block upper = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                        || (ground != Block::Grass && ground != Block::Dirt
                            && ground != Block::CoarseDirt && ground != Block::MudBlock)
                        || !world.tryGetBlockAtWorld(x, surface + 1, z, lower)
                        || lower != Block::Air
                        || !world.tryGetBlockAtWorld(x, surface + 2, z, upper)
                        || upper != Block::Air) {
                        continue;
                    }
                    const Vec3 spot{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                    static_cast<float>(z) + 0.5f};
                    if (slimeTurn) {
                        entityManager.spawn(std::make_unique<Slime>(
                            spot, 1 << static_cast<int>(naturalMobSpawnRandom() % 3U)));
                    } else {
                        entityManager.spawn(std::make_unique<Frog>(
                            spot, FrogModel::Variant::Temperate));
                    }
                    break;
                }
            }
        }
"""


def patches():
    return [
        ("Entity.hpp", ["src/entities/core/Entity.hpp"], [
            ("    Unknown\n};", "    Slime,   // SLIME_FROG\n    Frog,\n    Unknown\n};")]),
        ("MobSound.hpp", ["src/MobSound.hpp"], [
            ("    Count\n};",
             "    SlimeBig,   // SLIME_FROG\n    SlimeSmall,\n    SlimeAttack,\n    FrogSay,\n"
             "    FrogHurt,\n    FrogDeath,\n    FrogStep,\n    FrogJump,\n    FrogEat,\n"
             "    FrogTongue,\n    Count\n};")]),
        ("SoundManager.cpp", ["src/SoundManager.cpp"], [
            ("    case MobSound::Count: break;\n",
             SOUND_GAINS + "    case MobSound::Count: break;\n"),
            ("    };\n    for (const Source& source : sources) {\n",
             SOUND_SOURCES + "    };\n    for (const Source& source : sources) {\n")]),
        ("EntityManager.cpp", ["src/entities/core/EntityManager.cpp"], [
            ('#include "entities/core/EntityManager.hpp"\n',
             '#include "entities/core/EntityManager.hpp"\n'
             '#include "entities/mobs/hostile/slime/Slime.hpp"   // SLIME_FROG\n'
             '#include "entities/mobs/passive/frog/Frog.hpp"\n'),
            ("// FOX_HUNT: adult foxes go after the nearest chicken or rabbit.\n",
             MANAGER_FNS + "// FOX_HUNT: adult foxes go after the nearest chicken or rabbit.\n"),
            ("    updatePolarBearFamily(list, playerPosition);   // POLAR_BEAR\n",
             "    updatePolarBearFamily(list, playerPosition);   // POLAR_BEAR\n"
             "    updateFrogHunting(list);   // SLIME_FROG\n"),
            ("    list.erase(std::remove_if(list.begin(), list.end(),\n",
             "    spawnSlimeSplits(list);   // SLIME_FROG\n"
             "    list.erase(std::remove_if(list.begin(), list.end(),\n")]),
        ("main.cpp", ["src/main.cpp"], [
            ('#include "entities/mobs/passive/polarbear/PolarBear.hpp"   // POLAR_BEAR\n',
             '#include "entities/mobs/passive/polarbear/PolarBear.hpp"   // POLAR_BEAR\n'
             '#include "entities/mobs/hostile/slime/Slime.hpp"   // SLIME_FROG\n'
             '#include "entities/mobs/passive/frog/Frog.hpp"\n'),
            ('    if (!PolarBearModel::initialize()) std::cerr << "Polar bear model unavailable\\n";   // POLAR_BEAR\n',
             '    if (!PolarBearModel::initialize()) std::cerr << "Polar bear model unavailable\\n";   // POLAR_BEAR\n'
             '    if (!SlimeModel::initialize()) std::cerr << "Slime model unavailable\\n";   // SLIME_FROG\n'
             '    if (!FrogModel::initialize()) std::cerr << "Frog model unavailable\\n";\n'),
            ("    PolarBearModel::shutdown();   // POLAR_BEAR\n",
             "    PolarBearModel::shutdown();   // POLAR_BEAR\n"
             "    SlimeModel::shutdown();   // SLIME_FROG\n    FrogModel::shutdown();\n"),
            ("        // POLAR_BEAR: an angry adult bear that reaches the player bites (6 damage).\n",
             MAIN_ATTACK + "        // POLAR_BEAR: an angry adult bear that reaches the player bites (6 damage).\n"),
            ("        static bool spawnGoatKeyWasDown = false;\n",
             MAIN_KEYS + "        static bool spawnGoatKeyWasDown = false;\n"),
            ("    float polarBearSpawnTimer = 30.0f;   // POLAR_BEAR\n",
             "    float polarBearSpawnTimer = 30.0f;   // POLAR_BEAR\n"
             "    float slimeSpawnTimer = 25.0f;   // SLIME_FROG\n    float frogSpawnTimer = 15.0f;\n"),
            ("        // POLAR_BEAR: bears (sometimes with a cub) wander the snowy biomes.\n",
             MAIN_SPAWN + "        // POLAR_BEAR: bears (sometimes with a cub) wander the snowy biomes.\n")]),
    ]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    plan = []
    for name, pref, edits in patches():
        path = locate(root, name, pref)
        text = path.read_text(encoding="utf-8")
        if MARK in text:
            print(f"  {path.relative_to(root)}: already patched")
            continue
        for anchor, _ in edits:
            n = text.count(anchor)
            if n != 1:
                sys.exit(f"{MARK}: nothing changed. {path.relative_to(root)}: anchor found {n} times "
                         f"(expected 1):\n{anchor[:160]!r}\nThe file was edited? Send it to me.")
        new = text
        for anchor, repl in edits:
            new = new.replace(anchor, repl, 1)
        plan.append((path, text, new))
    for rel in NEW_FILES:
        if not (root / "src" / "entities" / "mobs" / "passive" / "polarbear").exists() and False:
            pass
    assets = ["assets/textures/entity/slime/slime.png", "assets/textures/entity/frog/frog_temperate.png"]
    missing = [a for a in assets if not (root / a).exists()]
    if missing:
        sys.exit(f"{MARK}: nothing changed. Missing: {missing}")
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched, "
              f"{len(NEW_FILES)} new file(s).")
        return
    for rel, content in NEW_FILES.items():
        target = root / "src" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            current = target.read_text(encoding="utf-8")
            if current == content:
                print(f"  src/{rel}: up to date")
            elif "SLIME_LOOT" in current:   # already extended by apply_slime_loot.py
                print(f"  src/{rel}: kept (has the SLIME_LOOT additions)")
            else:
                bak = target.with_name(target.name + BACKUP)
                if not bak.exists():
                    bak.write_text(current, encoding="utf-8")
                target.write_text(content, encoding="utf-8")
                print(f"  src/{rel}: updated (backup {bak.name})")
        else:
            target.write_text(content, encoding="utf-8")
            print(f"  src/{rel}: written")
    for path, old, new in plan:
        backup = path.with_name(path.name + BACKUP)
        if not backup.exists():
            backup.write_text(old, encoding="utf-8")
        path.write_text(new, encoding="utf-8")
        print(f"  {path.relative_to(root)}: patched")
    print(f"{MARK}: done. Rebuild: cmake --build build   (re-run cmake if the new files are not picked up)")


main()
