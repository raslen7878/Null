#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_more_animals_ai.py  -  goal-based Rabbit, Camel and Armadillo
(run apply_mob_ai.py and apply_passive_ai.py first)

RABBIT     strolls in hops along A* paths; runs away (hopping faster, 5 blocks/s) when the
           player comes within 6 blocks or when it is hurt; looks around; the head turns.
CAMEL      strolls along A* paths; sits down for 5-10 s and stands for 4-9 s (legs fold and
           the body lowers as before, it does not walk while sitting); runs away when hurt.
ARMADILLO  strolls along A* paths; the roll-up / peek / unroll cycle is the same state machine
           as before (scared by a player within 2.5 blocks, or moving within 5; hurt = 6 s;
           brush() and isRolledUp() unchanged), but now a goal holds it still while rolled up.
All three also swim up when they fall into water. Kept: constructors, drops, sounds,
growth, and the "removed when more than 80 blocks from the player" rule of rabbit/armadillo.
Not changed: main.cpp, the model files, EntityManager (the fox still hunts rabbits).
The camel's sit animation is the same leg-folding pose as before (to get the exact vanilla
pose I would need the vanilla camel model/animation files).

Replaced: entities/mobs/passive/{rabbit,camel,armadillo}/<Name>.hpp and .cpp
Backups: <file>.animalsai.bak         Undo: python3 apply_more_animals_ai.py --revert
Usage:   python3 apply_more_animals_ai.py [--src folder] [--dry-run] [--force]
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".animalsai.bak"

ANIMAL_SOURCES = {
    'entities/mobs/passive/rabbit/Rabbit.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/rabbit/RabbitModel.hpp"

// Goal-based rabbit (MOBAI-FRAMEWORK): strolls along A* paths in hops, runs away (hopping
// faster) when the player comes within 6 blocks or when it is hurt, looks around.
class Rabbit : public PassiveMob {
public:
    explicit Rabbit(Vec3 feetPosition, bool baby = false,
                    RabbitModel::Variant variant = RabbitModel::Variant::Brown);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Rabbit; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    bool isFleeing() const { return panicGoal != nullptr && panicGoal->isPanicking(); }

    RabbitModel::Variant skinVariant{RabbitModel::Variant::Brown};
    float hopTimer{0.0f};
    float hopPhase{0.0f};
    float soundTimer{0.0f};
};
''',
    'entities/mobs/passive/rabbit/Rabbit.cpp': r'''#include "entities/mobs/passive/rabbit/Rabbit.hpp"

#include "entities/mobs/passive/rabbit/RabbitModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.3f;
constexpr float FleeSpeed = 5.0f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 3.0f;
constexpr float PlayerFearRange = 6.0f;
constexpr float HopSpeed = 10.2f;        // upward speed of a normal hop
constexpr float FleeHopSpeed = 11.0f;
constexpr float EyeHeight = 0.7f;
constexpr float TurnSpeed = 300.0f;
constexpr float DespawnDistance = 80.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Rabbit::Rabbit(Vec3 feetPosition, bool baby, RabbitModel::Variant variant)
    : PassiveMob(feetPosition, 0.65f, 1.0f, 6.0f), skinVariant(variant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = HopSpeed;
    turnSpeed = TurnSpeed;
    hopTimer = randomRange(0.3f, 1.5f);
    soundTimer = randomRange(3.0f, 7.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Rabbit::registerGoals() { addPassiveGoals(StrollModifier, false); }

void Rabbit::onHurt(bool died) {
    if (!died) {
        pendingSounds.push_back(MobSound::RabbitHurt);
        startPanic(FleeSeconds);
        return;
    }
    pendingSounds.push_back(MobSound::RabbitDeath);
    if (!isBaby()) {
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(1, 2)(lootRandom);
        pendingDrops.push_back(
            {Block::Air, count, ToolType::None, 0, CraftItem::RawRabbit});
        if (std::bernoulli_distribution(0.10)(lootRandom)) {
            pendingDrops.push_back(
                {Block::Air, 1, ToolType::None, 0, CraftItem::RabbitFoot});
        }
    }
}

void Rabbit::frameStart(World& world, float deltaTime) {
    (void)world;
    // (the same removal rule as before: a rabbit far from the player disappears)
    if (AiMath::horizontalDistanceSqr(position, playerFeet())
        > DespawnDistance * DespawnDistance) {
        dead = true;
    }
    advanceGrowth(deltaTime);
    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::RabbitSay);
        soundTimer = randomRange(3.0f, 7.0f);
    }
}

// Skittish: when the player comes within 6 blocks the rabbit runs away from him.
void Rabbit::customAiStep() {
    PassiveMob::customAiStep();
    const Vec3 player = playerFeet();
    const float dx = position.x - player.x;
    const float dz = position.z - player.z;
    if (panicGoal != nullptr && !panicGoal->isPanicking()
        && dx * dx + dz * dz < PlayerFearRange * PlayerFearRange) {
        const Vec3 away = normalize(Vec3{dx, 0.0f, dz});
        panicGoal->trigger(away.x, away.z, static_cast<int>(FleeSeconds * 20.0f));
    }
}

// Rabbits move in hops: while walking, jump now and then (faster when fleeing).
void Rabbit::beforePhysics(float deltaTime) {
    hopTimer -= deltaTime;
    if (isMoving() && grounded && hopTimer <= 0.0f) {
        const bool fleeing = isFleeing();
        velocity.y = fleeing ? FleeHopSpeed : HopSpeed;
        grounded = false;
        hopTimer = fleeing ? 0.45f : randomRange(0.8f, 1.8f);
        pendingSounds.push_back(MobSound::RabbitStep);
    }
}

void Rabbit::afterPhysics(float deltaTime) {
    animate(deltaTime, 0.0f);   // walkBlend only: the hop cycle has its own phase
    hopPhase += deltaTime * (isMoving() ? (isFleeing() ? 15.0f : 9.0f) : 2.0f);
}

void Rabbit::draw(GLuint shaderProgram) const {
    const SkinModel* model = RabbitModel::get(skinVariant, isBaby());
    if (model == nullptr) return;

    std::array<float, RabbitModel::PartCount> angles{};
    std::array<float, RabbitModel::PartCount> yawAngles{};
    const float swing = std::sin(hopPhase) * 26.0f * walkBlend;
    const float airborne = std::clamp(std::abs(velocity.y) / 5.0f, 0.0f, 1.0f);
    const float tuck = airborne * 42.0f;
    angles[RabbitModel::Body] = std::clamp(-velocity.y * 1.8f, -18.0f, 18.0f);
    angles[RabbitModel::Head] = -angles[RabbitModel::Body] * 0.45f
        + (dying ? 0.0f : modelHeadPitch());
    angles[RabbitModel::LeftHindLeg] = -swing - tuck;
    angles[RabbitModel::RightHindLeg] = swing - tuck;
    angles[RabbitModel::LeftFrontLeg] = swing + tuck * 0.55f;
    angles[RabbitModel::RightFrontLeg] = -swing + tuck * 0.55f;
    const float earFlop = std::sin(hopPhase * 0.5f) * (8.0f * walkBlend + 3.0f)
        + airborne * 10.0f;
    angles[RabbitModel::LeftEar] = earFlop;
    angles[RabbitModel::RightEar] = -earFlop;
    // The head turns toward what the rabbit looks at; the ears sit next to it and turn too.
    const float headYaw = dying ? 0.0f : relativeHeadYaw();
    yawAngles[RabbitModel::Head] = headYaw;
    yawAngles[RabbitModel::LeftEar] = headYaw;
    yawAngles[RabbitModel::RightEar] = headYaw;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
''',
    'entities/mobs/passive/camel/Camel.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"

// Goal-based camel (MOBAI-FRAMEWORK): strolls along A* paths, sits down now and then (the
// legs fold and the body lowers as before), runs away when hurt.
class Camel : public PassiveMob {
public:
    explicit Camel(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Camel; }

    // ---- used by the sit goal (Camel.cpp) ----
    bool isSitting() const { return sitting; }
    void setSitting(bool value) { sitting = value; }
    int sitCooldown() const { return sitCooldownTicks; }
    void setSitCooldown(int ticks) { sitCooldownTicks = ticks; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    float sitBlend{0.0f};
    float jumpTimer{0.0f};
    float sayTimer{6.0f};
    int sitCooldownTicks{60};
    bool sitting{false};
};
''',
    'entities/mobs/passive/camel/Camel.cpp': r'''#include "entities/mobs/passive/camel/Camel.hpp"

#include "entities/mobs/passive/camel/CamelModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 0.8f;
constexpr float FleeSpeed = 3.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 2.3f;
constexpr float JumpSpeed = 7.5f;
constexpr float TurnSpeed = 180.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// Sit for 5-10 s, then stay up for 4-9 s (the same rhythm as before).
class CamelSitGoal : public Goal {
public:
    explicit CamelSitGoal(Camel& owner) : camel(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override { return camel.sitCooldown() <= 0 && camel.grounded; }
    bool canContinueToUse() override { return remaining > 0; }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override {
        camel.setSitting(true);
        camel.navigation.stop();
        remaining = 100 + AiMath::randomInt(101);
        camel.pendingSounds.push_back(MobSound::CamelSit);
    }
    void tick() override { --remaining; }
    void stop() override {
        camel.setSitting(false);
        remaining = 0;
        camel.setSitCooldown(80 + AiMath::randomInt(101));
        camel.pendingSounds.push_back(MobSound::CamelStand);
    }

private:
    Camel& camel;
    int remaining{0};
};

}

Camel::Camel(Vec3 feetPosition, bool baby) : PassiveMob(feetPosition, 1.7f, 2.9f, 32.0f) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    sitCooldownTicks = 40 + AiMath::randomInt(81);   // first sit after 2-6 s
    jumpTimer = randomRange(1.5f, 3.5f);
    sayTimer = randomRange(5.0f, 10.0f);
    registerGoals();
}

// 0 float, 1 panic, 5 sit, 6 stroll, 7 look at the player, 8 look around.
void Camel::registerGoals() {
    addPassiveGoals(StrollModifier, false);
    goalSelector.add<CamelSitGoal>(5, *this);
}

void Camel::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CamelDeath : MobSound::CamelHurt);
    if (died) return;
    sitCooldownTicks = 100 + AiMath::randomInt(81);   // stays up for 5-9 s after being hurt
    startPanic(FleeSeconds);
}

void Camel::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Camel::customAiStep() {
    PassiveMob::customAiStep();
    if (!sitting && sitCooldownTicks > 0) --sitCooldownTicks;
}

// The camel hops over obstacles now and then while it walks (as it always did).
void Camel::beforePhysics(float deltaTime) {
    jumpTimer -= deltaTime;
    if (isMoving() && grounded && jumpTimer <= 0.0f) {
        velocity.y = JumpSpeed;
        grounded = false;
        jumpTimer = randomRange(2.0f, 4.0f);
    }
}

void Camel::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 3.0f)) pendingSounds.push_back(MobSound::CamelStep);
    sitBlend += ((sitting ? 1.0f : 0.0f) - sitBlend) * std::min(1.0f, 2.5f * deltaTime);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::CamelSay);
        sayTimer = randomRange(10.0f, 22.0f);
    }
}

void Camel::draw(GLuint shaderProgram) const {
    const float scale = modelScale();
    const SkinModel* model = CamelModel::get(isBaby());
    if (model == nullptr) return;

    std::array<float, CamelModel::PartCount> angles{};
    const float walkSwing = std::sin(walkPhase) * 28.0f * walkBlend;
    angles[CamelModel::RightFrontLeg] = walkSwing
        + 62.0f * sitBlend;
    angles[CamelModel::LeftFrontLeg] = -walkSwing
        + 62.0f * sitBlend;
    angles[CamelModel::RightHindLeg] = -walkSwing
        - 62.0f * sitBlend;
    angles[CamelModel::LeftHindLeg] = walkSwing
        - 62.0f * sitBlend;
    angles[CamelModel::Neck] = -5.0f * sitBlend
        + std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;
    angles[CamelModel::Head] = -4.0f * sitBlend
        + std::sin(walkPhase * 0.5f) * 2.0f * walkBlend;
    angles[CamelModel::LeftEar] = std::sin(walkPhase * 0.5f) * walkBlend * 3.0f;
    angles[CamelModel::RightEar] = -angles[CamelModel::LeftEar];
    angles[CamelModel::Tail] = std::sin(walkPhase * 0.6f) * walkBlend * 10.0f;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    Vec3 drawPosition = position;
    drawPosition.y -= 0.45f * sitBlend * scale;
    model->draw(shaderProgram, drawPosition, yaw, angles.data(), angles.size(),
                flash, roll, nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
''',
    'entities/mobs/passive/armadillo/Armadillo.hpp': r'''#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/armadillo/ArmadilloModel.hpp"

// Goal-based armadillo (MOBAI-FRAMEWORK). It strolls along A* paths; the roll-up / peek /
// unroll cycle (scared by a close or moving player, or by being hurt) is the same state
// machine as before, now running on the 20 Hz AI clock. While rolled up a goal holds its
// movement, so it stands still.
class Armadillo : public Mob {
public:
    explicit Armadillo(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Armadillo; }

    bool isRolledUp() const { return rolled; }
    // BRUSH: true when the armadillo lets itself be brushed; it then drops a scute.
    bool brush();

protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    void rollUp(float seconds);
    void unroll();
    void updateCurlState(float deltaTime);

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    bool rolled{false};
    float rollHoldTimer{0.0f};   // seconds left before it may unroll
    float settleTimer{0.0f};     // squash animation after rolling / unrolling
    bool unrolling{false};       // opening up, can be cancelled if it gets scared again
    bool unrollStartPlayed{false};
    float brushCooldown{0.0f};
    float unrollDelay{0.0f};
    float sayTimer{8.0f};
    int lastStepIndex{0};
    Vec3 lastPlayerPosition{0.0f, 0.0f, 0.0f};
    bool hasLastPlayerPosition{false};
    bool wasGroundedBeforePhysics{false};
    float fallSpeedBeforePhysics{0.0f};
};
''',
    'entities/mobs/passive/armadillo/Armadillo.cpp': r'''#include "entities/mobs/passive/armadillo/Armadillo.hpp"

#include "entities/ai/goal/CommonGoals.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 0.75f;
constexpr float Height = 0.7f;
// Vanilla armadillo has 12 HP. Rabbit passes 6.0f for 3 HP in vanilla, so if
// the engine counts double, change this to 24.0f (compare with Pig.cpp).
constexpr float MaxHealth = 12.0f;
constexpr float WanderSpeed = 1.0f;
constexpr float TurnSpeed = 180.0f;
constexpr float EyeHeight = 0.5f;
constexpr float TailTilt = 29.0f;     // flip the sign if the tail points down
constexpr float HeadTilt = -22.5f;    // the head hangs down, a negative pitch pushes the snout forward

// Roll-up behaviour
constexpr float MovingScareDistance = 5.0f;   // a moving player this close scares it
constexpr float CloseScareDistance = 2.5f;    // anyone this close scares it
constexpr float CalmDistance = 7.0f;          // stays rolled while the player is this close
constexpr float PlayerMovingSpeed = 0.8f;     // blocks per second
constexpr float MinimumRollSeconds = 3.0f;
constexpr float HurtRollSeconds = 6.0f;
constexpr float SettleDuration = 0.25f;
constexpr float UnrollSeconds = 0.5f;         // between unroll_start and unroll_finish
constexpr float PeekSeconds = 0.8f;           // it peeks out before it starts to unroll
constexpr float LandingSpeed = 6.0f;          // downward speed that makes a landing sound
constexpr float BrushCooldownSeconds = 1.0f;  // pause between two brushings
constexpr float DespawnDistance = 80.0f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// While rolled up the armadillo does not walk, look around or jump: this goal holds all of
// that (priority 1, above strolling and looking).
class RolledUpGoal : public Goal {
public:
    explicit RolledUpGoal(Armadillo& owner) : armadillo(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override { return armadillo.isRolledUp(); }
    bool canContinueToUse() override { return armadillo.isRolledUp(); }
    void start() override { armadillo.navigation.stop(); }

private:
    Armadillo& armadillo;
};

}

Armadillo::Armadillo(Vec3 feetPosition, bool baby)
    : Mob(feetPosition, Width, Height, MaxHealth) {
    if (baby) startAsBaby();
    movementSpeed = WanderSpeed;
    eyeHeight = EyeHeight;
    turnSpeed = TurnSpeed;
    autoJumpOnCollision = false;   // it never hopped at walls
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(5.0f, 12.0f);
    registerGoals();
}

// 0 float, 1 rolled up (holds everything), 6 stroll, 7 look at the player, 8 look around.
void Armadillo::registerGoals() {
    goalSelector.add<FloatGoal>(0, *this);
    goalSelector.add<RolledUpGoal>(1, *this);
    goalSelector.add<RandomStrollGoal>(6, *this, 1.0f);
    goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);
}

void Armadillo::rollUp(float seconds) {
    unrolling = false;   // being scared again cancels an unroll in progress
    if (!rolled) {
        rolled = true;
        settleTimer = SettleDuration;
        walkBlend = 0.0f;
        navigation.stop();
        moveControl.setWait();
        pendingSounds.push_back(MobSound::ArmadilloRoll);
    }
    rollHoldTimer = std::max(rollHoldTimer, seconds);
}

void Armadillo::unroll() {
    pendingSounds.push_back(MobSound::ArmadilloUnrollFinish);
    rolled = false;
    unrolling = false;
    sayTimer = std::max(sayTimer, 2.0f);
    settleTimer = SettleDuration;
    rollHoldTimer = 0.0f;
}

bool Armadillo::brush() {
    // Only a calm, grown-up armadillo that is not curled up lets itself be brushed.
    if (dying || isBaby() || rolled || unrolling || brushCooldown > 0.0f) return false;
    brushCooldown = BrushCooldownSeconds;
    pendingSounds.push_back(MobSound::ArmadilloBrush);
    pendingSounds.push_back(MobSound::ArmadilloScuteDrop);
    pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::ArmadilloScute});
    return true;
}

void Armadillo::onHurt(bool died) {
    // Vanilla armadillos drop nothing when killed.
    if (died) {
        pendingSounds.push_back(MobSound::ArmadilloDeath);
        return;
    }
    // A rolled-up armadillo makes a duller "reduced" hurt sound.
    pendingSounds.push_back(rolled ? MobSound::ArmadilloHurtReduced
                                   : MobSound::ArmadilloHurt);
    rollUp(HurtRollSeconds);
}

// Per frame: squash and brush timers (smooth), and the old "far from the player" removal.
void Armadillo::frameStart(World& world, float deltaTime) {
    (void)world;
    if (AiMath::horizontalDistanceSqr(position, playerFeet()) > DespawnDistance * DespawnDistance) {
        dead = true;
    }
    advanceGrowth(deltaTime);
    settleTimer = std::max(0.0f, settleTimer - deltaTime);
    brushCooldown = std::max(0.0f, brushCooldown - deltaTime);
}

void Armadillo::customAiStep() {
    Mob::customAiStep();
    updateCurlState(AiTickSeconds);
}

// The roll-up state machine (unchanged), now stepped once per AI tick.
void Armadillo::updateCurlState(float deltaTime) {
    const Vec3 playerPosition = playerFeet();
    const float dxToPlayer = position.x - playerPosition.x;
    const float dzToPlayer = position.z - playerPosition.z;
    const float playerDistanceSquared = dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer;

    // How fast is the player moving (horizontally)?
    float playerSpeed = 0.0f;
    if (hasLastPlayerPosition && deltaTime > 0.0f) {
        const float mx = playerPosition.x - lastPlayerPosition.x;
        const float mz = playerPosition.z - lastPlayerPosition.z;
        playerSpeed = std::sqrt(mx * mx + mz * mz) / deltaTime;
    }
    lastPlayerPosition = playerPosition;
    hasLastPlayerPosition = true;

    const bool scared =
        playerDistanceSquared < CloseScareDistance * CloseScareDistance
        || (playerDistanceSquared < MovingScareDistance * MovingScareDistance
            && playerSpeed > PlayerMovingSpeed);

    if (!rolled) {
        if (scared) rollUp(MinimumRollSeconds);
    } else {
        if (unrolling) {
            if (scared) {
                rollUp(MinimumRollSeconds);   // cancels the unroll
            } else {
                unrollDelay -= deltaTime;
                if (!unrollStartPlayed && unrollDelay <= UnrollSeconds) {
                    unrollStartPlayed = true;
                    pendingSounds.push_back(MobSound::ArmadilloUnrollStart);
                }
                if (unrollDelay <= 0.0f) unroll();
            }
        } else {
            // Keep the ball closed while the player hangs around.
            if (playerDistanceSquared < CalmDistance * CalmDistance) {
                rollHoldTimer = std::max(rollHoldTimer, scared ? MinimumRollSeconds : 1.0f);
            }
            rollHoldTimer -= deltaTime;
            if (rollHoldTimer <= 0.0f) {
                unrolling = true;
                unrollStartPlayed = false;
                unrollDelay = PeekSeconds + UnrollSeconds;
                pendingSounds.push_back(MobSound::ArmadilloPeek);
            }
        }
    }
}

void Armadillo::beforePhysics(float deltaTime) {
    (void)deltaTime;
    wasGroundedBeforePhysics = grounded;
    fallSpeedBeforePhysics = velocity.y;
}

void Armadillo::afterPhysics(float deltaTime) {
    if (!wasGroundedBeforePhysics && grounded && fallSpeedBeforePhysics < -LandingSpeed) {
        pendingSounds.push_back(MobSound::ArmadilloLand);
    }
    const bool moving = isMoving() && !rolled;
    walkPhase += deltaTime * (moving ? 7.0f : 1.5f);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving) pendingSounds.push_back(MobSound::ArmadilloStep);
    }

    if (!rolled) {
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::ArmadilloSay);
            sayTimer = randomRange(10.0f, 24.0f);
        }
    }
}

void Armadillo::draw(GLuint shaderProgram) const {
    const SkinModel* model = rolled ? ArmadilloModel::getBall() : ArmadilloModel::get();
    if (model == nullptr) model = ArmadilloModel::get();
    if (model == nullptr) return;

    std::array<float, ArmadilloModel::PartCount> angles{};
    std::array<float, ArmadilloModel::PartCount> yawAngles{};
    if (!rolled) {
        const float swing = std::sin(walkPhase) * 32.0f * walkBlend;
        angles[ArmadilloModel::LeftHindLeg] = swing;
        angles[ArmadilloModel::RightHindLeg] = -swing;
        angles[ArmadilloModel::LeftFrontLeg] = -swing;
        angles[ArmadilloModel::RightFrontLeg] = swing;
        angles[ArmadilloModel::Head] = HeadTilt + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend
            + (dying ? 0.0f : modelHeadPitch());
        angles[ArmadilloModel::Tail] =
            TailTilt + std::sin(walkPhase) * 6.0f * walkBlend;
        // The head turns toward what the armadillo looks at; the ears sit next to it.
        const float headYaw = dying ? 0.0f : relativeHeadYaw();
        yawAngles[ArmadilloModel::Head] = headYaw;
        yawAngles[ArmadilloModel::LeftEar] = headYaw;
        yawAngles[ArmadilloModel::RightEar] = headYaw;
    }
    // The ball model has only one part, so only the first angle is read.
    const std::size_t angleCount = rolled && model == ArmadilloModel::getBall()
        ? static_cast<std::size_t>(ArmadilloModel::BallPartCount)
        : angles.size();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // Small squash when it rolls up or unrolls.
    const float squash = settleTimer / SettleDuration;
    const float scale = modelScale();
    const float scaleY = scale * (1.0f - 0.25f * squash);
    const float scaleXZ = scale * (1.0f + 0.08f * squash);
    model->draw(shaderProgram, position, yaw, angles.data(), angleCount,
                flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scaleXZ, scaleY, scaleXZ});
}
''',
}

KNOWN_ORIGINALS = {
    'entities/mobs/passive/rabbit/Rabbit.hpp': '7861af080d5c65c11bd4da9021f8cbb38e18cffb12ea67cacb96a6bfdc9fa446',
    'entities/mobs/passive/rabbit/Rabbit.cpp': '3f98a0cf0d9ef622f54765406beddd705ed70a896c936a5b6c7b647317beab0d',
    'entities/mobs/passive/camel/Camel.hpp': '05068c96ab201feba2ab68b2352f5ba9c8c7a12190ee5b4d3d9370fab6b70b4d',
    'entities/mobs/passive/camel/Camel.cpp': 'f38b04e90fa5e4957af10130a65fd3d2fb0f9402c1bddfbf014e163e5a26d8ea',
    'entities/mobs/passive/armadillo/Armadillo.hpp': '4b8fee0ce53f74a6149d19e8b1f6b6bc49adfea9b1a7da8e8592ebaf6eb4e7fb',
    'entities/mobs/passive/armadillo/Armadillo.cpp': '5999649883e5e24be7cb9d4146a95b534b7de29434c94ff23c6f3a0d1298a8e3',
}

MOB_HPP = "entities/core/Mob.hpp"
PASSIVE_MOB = "entities/core/PassiveMob.hpp"
ANIMALS = {
    "Rabbit": ("entities/mobs/passive/rabbit/", "class Rabbit : public PassiveMob"),
    "Camel": ("entities/mobs/passive/camel/", "class Camel : public PassiveMob"),
    "Armadillo": ("entities/mobs/passive/armadillo/", "class Armadillo : public Mob"),
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def animal_files(name):
    return [f"{ANIMALS[name][0]}{name}.hpp", f"{ANIMALS[name][0]}{name}.cpp"]


def find_src_root(explicit):
    marker = Path("entities/mobs/passive/rabbit/Rabbit.cpp")
    cands = []
    if explicit:
        cands.append(Path(explicit))
    cwd = Path.cwd()
    cands += [cwd, *cwd.parents]
    for base in [cwd, *cwd.parents[:2]]:
        try:
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith("."):
                    cands.append(child)
                    try:
                        cands += [c for c in child.iterdir() if c.is_dir()]
                    except OSError:
                        pass
        except OSError:
            pass
    for c in cands:
        if (c / marker).exists():
            return c.resolve()
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = find_src_root(args.src)
    if root is None:
        print("ERROR: could not find entities/mobs/passive/rabbit/Rabbit.cpp. "
              "Run from your project or pass --src <folder containing entities/>.")
        return 2
    print(f"source root : {root}")

    if args.revert:
        for name in ANIMALS:
            for rel in animal_files(name):
                path = root / rel
                bak = path.with_name(path.name + BACKUP_SUFFIX)
                if bak.exists():
                    print(f"  restore  {rel}")
                    if not args.dry_run:
                        shutil.copy2(bak, path)
                        bak.unlink()
        print("Reverted.")
        return 0

    missing = [r for r in (MOB_HPP, PASSIVE_MOB) if not (root / r).exists()]
    if missing:
        print("ERROR: missing " + ", ".join(missing) +
              ".\nRun apply_mob_ai.py and apply_passive_ai.py first (in that order).")
        return 2

    mismatched, todo = [], []
    for name in ANIMALS:
        hpp = root / animal_files(name)[0]
        if not hpp.exists():
            print(f"WARNING: {animal_files(name)[0]} not found: {name} is skipped")
            continue
        already = ANIMALS[name][1] in hpp.read_text(encoding="utf-8", errors="ignore")
        if not already:
            for rel in animal_files(name):
                current = sha256((root / rel).read_bytes().replace(b"\r\n", b"\n"))
                if KNOWN_ORIGINALS.get(rel) and current != KNOWN_ORIGINALS[rel]:
                    mismatched.append(rel)
        todo.append((name, already))
    if mismatched and not args.force:
        print("STOP: these files will be REPLACED but differ from the versions I analysed "
              "(you changed them since):\n  " + "\n  ".join(mismatched)
              + "\nRe-run with --force to replace them anyway (a .animalsai.bak backup is made), "
                "or send me the new versions.")
        return 3

    dry = args.dry_run
    prefix = "[dry-run] " if dry else ""
    for name, already in todo:
        for rel in animal_files(name):
            print(f"{prefix}{'refresh ' if already else 'replace '} {rel}   (backup: {Path(rel).name}{BACKUP_SUFFIX})")
            if not dry:
                path = root / rel
                bak = path.with_name(path.name + BACKUP_SUFFIX)
                if not bak.exists():
                    shutil.copy2(path, bak)
                path.write_text(ANIMAL_SOURCES[rel], encoding="utf-8", newline="")
    print("\nDone." + (" (dry run: nothing written)" if dry else ""))
    print("Header-only framework: no CMake change. Undo: python3 apply_more_animals_ai.py --revert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
