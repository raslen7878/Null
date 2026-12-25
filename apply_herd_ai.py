#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_herd_ai.py  -  goal-based Horse, Donkey and Llama
(run apply_mob_ai.py and apply_passive_ai.py first)

The three herd animals now
  * stroll along A* paths, graze (3-6 s head down, standing still; every 8-20 s), and look at
    the player (the head with its ears / mane / muzzle really turns);
  * stay with their herd: EntityManager already tells each animal where the nearest one of its
    kind is; when it is more than 7 blocks away it walks back along a path (to within 4 blocks);
  * gallop away when hurt (horse 6.0, donkey 5.2, llama 4.6 blocks/s for 4 s) and raise the
    HERD_FLEE alarm: the animals of the same kind within 18 blocks run away too, each turned a
    little differently (EntityManager's existing code, unchanged);
  * swim up when they fall into water.
The llama keeps its spit: a grown-up llama that is hit answers 65 % of the time by spitting
at the player (takeSpit(), the LlamaSpit entity and the code in main.cpp are unchanged).
Kept: constructors, health (15-30), sounds (angry whinny 35 %), foal models and growth,
"removed when more than 100 blocks from the player".
Not touched: main.cpp, EntityManager, LlamaSpit, all model files.

New file : entities/core/HerdMob.hpp  (follow-the-herd + grazing goals, shared herd brain)
Replaced : entities/mobs/passive/{horse,donkey,llama}/<Name>.hpp and .cpp
Backups: <file>.herdai.bak            Undo: python3 apply_herd_ai.py --revert
Usage:   python3 apply_herd_ai.py [--src folder] [--dry-run] [--force]
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".herdai.bak"

NEW_FILES = {
    'entities/core/HerdMob.hpp': r'''// MOBAI-FRAMEWORK (herd animals)
#pragma once

#include "entities/core/PassiveMob.hpp"

#include <cmath>

// ---- FollowHerdGoal ---------------------------------------------------------------------
// EntityManager tells each horse / donkey / llama where the nearest animal of its kind is
// (Entity::hasHerdMate / herdMatePosition). When the animal has strayed more than 7 blocks
// from it, it walks back (along a path) until it is within 4 blocks.
class FollowHerdGoal : public Goal {
public:
    FollowHerdGoal(Mob& owner, float speed) : mob(owner), speedModifier(speed) {
        setFlags(Flag::Move);
    }
    bool canUse() override { return mob.hasHerdMate && distanceSqr() > 49.0f; }
    bool canContinueToUse() override {
        return mob.hasHerdMate && distanceSqr() > 16.0f && !mob.navigation.isDone();
    }
    void start() override {
        mob.navigation.moveTo(mob.herdMatePosition, 1, speedModifier);
        nextRepath = mob.aiTime() + 20 + AiMath::randomInt(10);
    }
    void tick() override {
        if (mob.aiTime() < nextRepath) return;
        nextRepath = mob.aiTime() + 20 + AiMath::randomInt(10);
        mob.navigation.moveTo(mob.herdMatePosition, 1, speedModifier);
    }
    void stop() override { mob.navigation.stop(); }

private:
    Mob& mob;
    float speedModifier;
    long nextRepath{0};

    float distanceSqr() const {
        return AiMath::horizontalDistanceSqr(mob.position, mob.herdMatePosition);
    }
};

// ---- TimedGrazeGoal ---------------------------------------------------------------------
// Graze (head down, standing still) for 3-6 s, then walk for 8-20 s. Plays `eatSound` when it
// starts. The animal owns the GrazeState (its cooldown is counted in PassiveMob::customAiStep).
class TimedGrazeGoal : public Goal {
public:
    TimedGrazeGoal(Mob& owner, GrazeState& graze, MobSound eat)
        : mob(owner), state(graze), eatSound(eat) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override { return state.cooldownTicks <= 0 && mob.grounded; }
    bool canContinueToUse() override { return state.remainingTicks > 0; }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override {
        state.grazing = true;
        state.remainingTicks = 60 + AiMath::randomInt(61);      // 3-6 s
        mob.navigation.stop();
        mob.pendingSounds.push_back(eatSound);
    }
    void tick() override { --state.remainingTicks; }
    void stop() override {
        state.grazing = false;
        state.remainingTicks = 0;
        state.cooldownTicks = 160 + AiMath::randomInt(241);     // 8-20 s
    }

private:
    Mob& mob;
    GrazeState& state;
    MobSound eatSound;
};

// Shared brain of horse, donkey and llama:
//   0 float   1 panic   5 graze   6 follow the herd / stroll   7 look at the player   8 look around
// plus the HERD_FLEE alarm: when one animal is hurt, EntityManager calls onHerdAlarm() on the
// animals of the same kind nearby and they run away too (each in a slightly different direction).
class HerdMob : public PassiveMob {
public:
    void onHerdAlarm(Vec3 direction) override {
        if (dying || (panicGoal != nullptr && panicGoal->isPanicking())) return;
        // Spread the herd a little: every animal turns a bit differently.
        const float turn = AiMath::randomRange(-0.45f, 0.45f);
        const float cosine = std::cos(turn);
        const float sine = std::sin(turn);
        graze.grazing = false;
        graze.cooldownTicks = 100 + AiMath::randomInt(81);   // no grazing for 5-9 s
        if (panicGoal != nullptr) {
            panicGoal->trigger(direction.x * cosine - direction.z * sine,
                               direction.x * sine + direction.z * cosine,
                               static_cast<int>(herdFleeSeconds * 0.8f * 20.0f));
        }
    }

protected:
    HerdMob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
        : PassiveMob(feetPosition, entityWidth, entityHeight, maxHealth) {}

    void addHerdGoals(float strollModifier, MobSound eatSound) {
        goalSelector.add<FloatGoal>(0, *this);
        panicGoal = goalSelector.add<PanicGoal>(1, *this, 1.0f);
        goalSelector.add<TimedGrazeGoal>(5, *this, graze, eatSound);
        goalSelector.add<FollowHerdGoal>(6, *this, strollModifier);   // before the stroll: it wins ties
        goalSelector.add<RandomStrollGoal>(6, *this, strollModifier);
        goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(8, *this);
        graze.cooldownTicks = 60 + AiMath::randomInt(141);        // first graze after 3-10 s
    }

    // Hurt: run away from the attacker, and tell the herd.
    void herdHurtReaction() {
        Vec3 away = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        if (away.x == 0.0f && away.z == 0.0f) {
            const float angle = AiMath::randomRange(0.0f, 6.28318530718f);
            away = {std::cos(angle), 0.0f, std::sin(angle)};
        }
        herdAlarm = true;
        herdAlarmDirection = away;
        graze.grazing = false;
        graze.cooldownTicks = 100 + AiMath::randomInt(81);        // no grazing for 5-9 s
        if (panicGoal != nullptr) {
            panicGoal->trigger(away.x, away.z, static_cast<int>(herdFleeSeconds * 20.0f));
        }
    }

    // Animals farther than this from the player are removed (the old rule).
    bool farFromPlayer() const {
        return AiMath::horizontalDistanceSqr(position, playerFeet()) > 100.0f * 100.0f;
    }

    float herdFleeSeconds{4.0f};
};
''',
}

ANIMAL_SOURCES = {
    'entities/mobs/passive/horse/Horse.hpp': r'''#pragma once

#include "entities/core/HerdMob.hpp"
#include "entities/mobs/passive/horse/HorseModel.hpp"

// Goal-based horse (MOBAI-FRAMEWORK): strolls along A* paths, grazes, stays with its herd,
// gallops away when hurt (and the herd with it), looks at the player.
class Horse : public HerdMob {
public:
    explicit Horse(Vec3 feetPosition, bool baby = false,
                   HorseModel::Variant variant = HorseModel::Variant::Brown);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Horse; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    void drawFoal(GLuint shaderProgram, const SkinModel& model) const;
    bool isGalloping() const { return panicGoal != nullptr && panicGoal->isPanicking(); }

    HorseModel::Variant skinVariant{HorseModel::Variant::Brown};
    float sayTimer{10.0f};
};
''',
    'entities/mobs/passive/horse/Horse.cpp': r'''#include "entities/mobs/passive/horse/Horse.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.4f;
constexpr float Height = 1.7f;
// Speeds in blocks/second. movementSpeed = the gallop speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.4f;
constexpr float FleeSpeed = 6.0f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.5f;
constexpr float TurnSpeed = 200.0f;
constexpr float AngryChance = 0.35f;    // share of non-fatal hits that sound angry
constexpr float JumpSpeed = 9.0f;       // enough to hop up a one-block step
constexpr float HeadTilt = 30.0f;       // vanilla resting pitch of the neck
constexpr float GrazeTilt = 80.0f;      // extra pitch while grazing
constexpr float TailTilt = 30.0f;       // vanilla resting pitch of the tail

// Foals use their own model. Set this to false to draw the adult model smaller instead.
constexpr bool UseFoalModel = true;
constexpr float FoalNeckTilt = 12.0f;
constexpr float FoalGrazeTilt = 65.0f;
constexpr float FoalTailTilt = -15.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

// Health units are vanilla hit points (Camel uses 32); a horse has 15 to 30.
Horse::Horse(Vec3 feetPosition, bool baby, HorseModel::Variant variant)
    : HerdMob(feetPosition, Width, Height, randomRange(15.0f, 30.0f)),
      skinVariant(variant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    herdFleeSeconds = FleeSeconds;
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(6.0f, 16.0f);
    registerGoals();
}

void Horse::registerGoals() { addHerdGoals(StrollModifier, MobSound::HorseEat); }

void Horse::onHurt(bool died) {
    if (died) {
        herdAlarm = true;
        herdAlarmDirection = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        pendingSounds.push_back(MobSound::HorseDeath);
        return;
    }
    // Now and then it whinnies angrily instead of the plain hurt sound.
    pendingSounds.push_back(randomRange(0.0f, 1.0f) < AngryChance ? MobSound::HorseAngry
                                                                 : MobSound::HorseHurt);
    herdHurtReaction();   // run away + HERD_FLEE: the rest of the herd runs too
}

void Horse::frameStart(World& world, float deltaTime) {
    (void)world;
    if (farFromPlayer()) dead = true;
    advanceGrowth(deltaTime);
}

void Horse::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 2.4f)) {
        pendingSounds.push_back(isGalloping() ? MobSound::HorseGallop : MobSound::HorseStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::HorseSay);
        sayTimer = randomRange(12.0f, 28.0f);
    }
}

void Horse::drawFoal(GLuint shaderProgram, const SkinModel& model) const {
    std::array<float, HorseModel::FoalPartCount> angles{};
    std::array<float, HorseModel::FoalPartCount> yawAngles{};
    const float amplitude = isGalloping() ? 46.0f : 30.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    angles[HorseModel::FoalLeftFrontLeg] = swing;
    angles[HorseModel::FoalRightHindLeg] = swing;
    angles[HorseModel::FoalRightFrontLeg] = -swing;
    angles[HorseModel::FoalLeftHindLeg] = -swing;

    // Neck, head and ears share one pivot and one angle: grazing pulls them down, otherwise
    // they follow what the animal looks at.
    const float neckAngle = FoalNeckTilt + headPitchAngle(FoalGrazeTilt)
        + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const HorseModel::FoalPart part : {HorseModel::FoalNeck, HorseModel::FoalHead,
                                            HorseModel::FoalLeftEar, HorseModel::FoalRightEar}) {
        angles[part] = neckAngle;
        yawAngles[part] = headYaw;
    }
    angles[HorseModel::FoalTail] = FoalTailTilt
        + std::sin(walkPhase * 0.6f) * 10.0f * walkBlend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The foal model is already a baby: grow it from 60% to 100% while it matures.
    const float scale = 0.6f + 0.8f * (modelScale() - 0.5f);
    model.draw(shaderProgram, position, yaw, angles.data(), angles.size(),
               flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}

void Horse::draw(GLuint shaderProgram) const {
    if (UseFoalModel && isBaby()) {
        if (const SkinModel* foal = HorseModel::getFoal(skinVariant)) {
            drawFoal(shaderProgram, *foal);
            return;
        }
    }
    const SkinModel* model = HorseModel::get(skinVariant);
    if (model == nullptr) return;

    std::array<float, HorseModel::PartCount> angles{};
    std::array<float, HorseModel::PartCount> yawAngles{};
    const float amplitude = isGalloping() ? 42.0f : 26.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    // Diagonal pairs move together, like a real trot.
    angles[HorseModel::LeftFrontLeg] = swing;
    angles[HorseModel::RightHindLeg] = swing;
    angles[HorseModel::RightFrontLeg] = -swing;
    angles[HorseModel::LeftHindLeg] = -swing;

    // The whole head group shares one pivot, one pitch and one yaw.
    const float headAngle = HeadTilt + headPitchAngle(GrazeTilt)
        + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const HorseModel::Part part : {HorseModel::Neck, HorseModel::Head, HorseModel::Mouth,
                                        HorseModel::Mane, HorseModel::LeftEar,
                                        HorseModel::RightEar}) {
        angles[part] = headAngle;
        yawAngles[part] = headYaw;
    }
    angles[HorseModel::Tail] = TailTilt + std::sin(walkPhase * 0.6f) * 8.0f * walkBlend;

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
    'entities/mobs/passive/donkey/Donkey.hpp': r'''#pragma once

#include "entities/core/HerdMob.hpp"
#include "entities/mobs/passive/donkey/DonkeyModel.hpp"

// Goal-based donkey (MOBAI-FRAMEWORK): same brain as the horse (strolls, grazes, stays with
// its herd, runs when hurt).
class Donkey : public HerdMob {
public:
    explicit Donkey(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Donkey; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    void drawFoal(GLuint shaderProgram, const SkinModel& model) const;
    bool isGalloping() const { return panicGoal != nullptr && panicGoal->isPanicking(); }

    float sayTimer{10.0f};
};
''',
    'entities/mobs/passive/donkey/Donkey.cpp': r'''#include "entities/mobs/passive/donkey/Donkey.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.2f;
constexpr float Height = 1.5f;
constexpr float ModelSize = 0.87f;      // a donkey is a bit smaller than a horse
// Speeds in blocks/second. movementSpeed = the gallop speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.3f;
constexpr float FleeSpeed = 5.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.3f;
constexpr float TurnSpeed = 200.0f;
constexpr float AngryChance = 0.35f;    // share of non-fatal hits that sound angry
constexpr float JumpSpeed = 9.0f;       // enough to hop up a one-block step
constexpr float HeadTilt = 30.0f;       // vanilla resting pitch of the neck
constexpr float GrazeTilt = 80.0f;      // extra pitch while grazing
constexpr float TailTilt = 30.0f;       // vanilla resting pitch of the tail

// Foals use their own model. Set this to false to draw the adult model smaller instead.
constexpr bool UseFoalModel = true;
constexpr float FoalNeckTilt = 12.0f;
constexpr float FoalGrazeTilt = 65.0f;
constexpr float FoalTailTilt = -15.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

// Health units are vanilla hit points; a donkey has 15 to 30.
Donkey::Donkey(Vec3 feetPosition, bool baby)
    : HerdMob(feetPosition, Width, Height, randomRange(15.0f, 30.0f)) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    herdFleeSeconds = FleeSeconds;
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(6.0f, 16.0f);
    registerGoals();
}

void Donkey::registerGoals() { addHerdGoals(StrollModifier, MobSound::HorseEat); }

void Donkey::onHurt(bool died) {
    if (died) {
        herdAlarm = true;
        herdAlarmDirection = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        pendingSounds.push_back(MobSound::DonkeyDeath);
        return;
    }
    // Now and then it whinnies angrily instead of the plain hurt sound.
    pendingSounds.push_back(randomRange(0.0f, 1.0f) < AngryChance ? MobSound::DonkeyAngry
                                                                 : MobSound::DonkeyHurt);
    herdHurtReaction();   // run away + HERD_FLEE: the rest of the herd runs too
}

void Donkey::frameStart(World& world, float deltaTime) {
    (void)world;
    if (farFromPlayer()) dead = true;
    advanceGrowth(deltaTime);
}

void Donkey::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 2.6f)) {
        // Donkeys share the horse's hoof sounds.
        pendingSounds.push_back(isGalloping() ? MobSound::HorseGallop : MobSound::HorseStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::DonkeySay);
        sayTimer = randomRange(12.0f, 28.0f);
    }
}

void Donkey::drawFoal(GLuint shaderProgram, const SkinModel& model) const {
    std::array<float, DonkeyModel::FoalPartCount> angles{};
    std::array<float, DonkeyModel::FoalPartCount> yawAngles{};
    const float amplitude = isGalloping() ? 46.0f : 30.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    angles[DonkeyModel::FoalLeftFrontLeg] = swing;
    angles[DonkeyModel::FoalRightHindLeg] = swing;
    angles[DonkeyModel::FoalRightFrontLeg] = -swing;
    angles[DonkeyModel::FoalLeftHindLeg] = -swing;

    // Neck, head and ears share one pivot and one angle.
    const float neckAngle = FoalNeckTilt + headPitchAngle(FoalGrazeTilt)
        + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const DonkeyModel::FoalPart part : {DonkeyModel::FoalNeck, DonkeyModel::FoalHead,
                                             DonkeyModel::FoalLeftEar,
                                             DonkeyModel::FoalRightEar}) {
        angles[part] = neckAngle;
        yawAngles[part] = headYaw;
    }
    angles[DonkeyModel::FoalTail] = FoalTailTilt
        + std::sin(walkPhase * 0.6f) * 10.0f * walkBlend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The foal model is already a baby: grow it from 60% to 100% while it matures.
    const float scale = 0.6f + 0.8f * (modelScale() - 0.5f);
    model.draw(shaderProgram, position, yaw, angles.data(), angles.size(),
               flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}

void Donkey::draw(GLuint shaderProgram) const {
    if (UseFoalModel && isBaby()) {
        if (const SkinModel* foal = DonkeyModel::getFoal()) {
            drawFoal(shaderProgram, *foal);
            return;
        }
    }
    const SkinModel* model = DonkeyModel::get();
    if (model == nullptr) return;

    std::array<float, DonkeyModel::PartCount> angles{};
    std::array<float, DonkeyModel::PartCount> yawAngles{};
    const float amplitude = isGalloping() ? 42.0f : 26.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    // Diagonal pairs move together, like a real trot.
    angles[DonkeyModel::LeftFrontLeg] = swing;
    angles[DonkeyModel::RightHindLeg] = swing;
    angles[DonkeyModel::RightFrontLeg] = -swing;
    angles[DonkeyModel::LeftHindLeg] = -swing;

    // The whole head group shares one pivot, one pitch and one yaw.
    const float headAngle = HeadTilt + headPitchAngle(GrazeTilt)
        + std::sin(walkPhase * 0.5f) * 4.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const DonkeyModel::Part part : {DonkeyModel::Neck, DonkeyModel::Head,
                                         DonkeyModel::Mouth, DonkeyModel::LeftEar,
                                         DonkeyModel::RightEar}) {
        angles[part] = headAngle;
        yawAngles[part] = headYaw;
    }
    angles[DonkeyModel::Tail] = TailTilt + std::sin(walkPhase * 0.6f) * 8.0f * walkBlend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale() * ModelSize;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
''',
    'entities/mobs/passive/llama/Llama.hpp': r'''#pragma once

#include "entities/core/HerdMob.hpp"
#include "entities/mobs/passive/llama/LlamaModel.hpp"

// Goal-based llama (MOBAI-FRAMEWORK): the same herd brain as the horse, plus the spit: a
// grown-up llama that is hit answers (65 %) by spitting at the player. main.cpp collects the
// spit with takeSpit() and spawns a LlamaSpit (that code is unchanged).
class Llama : public HerdMob {
public:
    explicit Llama(Vec3 feetPosition, bool baby = false,
                   LlamaModel::Variant variant = LlamaModel::Variant::White);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Llama; }

    // LLAMA_SPIT: true once when the llama wants to spit; main.cpp then spawns a LlamaSpit.
    bool takeSpit(Vec3& origin, Vec3& velocity);

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    void drawFoal(GLuint shaderProgram, const SkinModel& model) const;
    void prepareSpit();
    bool isRunning() const { return panicGoal != nullptr && panicGoal->isPanicking(); }

    LlamaModel::Variant skinVariant{LlamaModel::Variant::White};
    float sayTimer{10.0f};
    float spitDelay{-1.0f};          // >= 0: counting down to a spit after being hurt
    float spitCooldown{0.0f};
    bool spitReady{false};
    Vec3 spitOrigin{0.0f, 0.0f, 0.0f};
    Vec3 spitVelocity{0.0f, 0.0f, 0.0f};
};
''',
    'entities/mobs/passive/llama/Llama.cpp': r'''#include "entities/mobs/passive/llama/Llama.hpp"

#include "entities/mobs/passive/llama/LlamaSpit.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Width = 1.0f;
constexpr float Height = 1.9f;
// Speeds in blocks/second. movementSpeed = the running speed; strolling is a fraction of it.
constexpr float WanderSpeed = 1.2f;
constexpr float FleeSpeed = 4.6f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.6f;
constexpr float TurnSpeed = 180.0f;
constexpr float JumpSpeed = 9.0f;       // enough to hop up a one-block step
constexpr float AngryChance = 0.35f;    // share of non-fatal hits that sound angry
constexpr float SpitChance = 0.65f;     // share of non-fatal hits answered with a spit
constexpr float SpitRange = 18.0f;      // blocks
constexpr float SpitCooldownSeconds = 2.5f;
constexpr float HeadTilt = 5.0f;        // resting pitch of the neck
constexpr float GrazeTilt = 55.0f;      // extra pitch while grazing

// Foals use their own model. Set this to false to draw the adult model smaller instead.
constexpr bool UseFoalModel = true;
constexpr float FoalNeckTilt = 8.0f;
constexpr float FoalGrazeTilt = 60.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

// Health units are vanilla hit points; a llama has 15 to 30.
Llama::Llama(Vec3 feetPosition, bool baby, LlamaModel::Variant variant)
    : HerdMob(feetPosition, Width, Height, randomRange(15.0f, 30.0f)),
      skinVariant(variant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    herdFleeSeconds = FleeSeconds;
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(6.0f, 16.0f);
    registerGoals();
}

void Llama::registerGoals() { addHerdGoals(StrollModifier, MobSound::LlamaEat); }

void Llama::onHurt(bool died) {
    if (died) {
        herdAlarm = true;
        herdAlarmDirection = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        pendingSounds.push_back(MobSound::LlamaDeath);
        return;
    }
    // Now and then it makes an angry sound instead of the plain hurt sound.
    pendingSounds.push_back(randomRange(0.0f, 1.0f) < AngryChance ? MobSound::LlamaAngry
                                                                 : MobSound::LlamaHurt);
    herdHurtReaction();   // run away + HERD_FLEE: the rest of the herd runs too
    // LLAMA_SPIT: a grown-up llama answers a hit by spitting at the player.
    if (!isBaby() && randomRange(0.0f, 1.0f) < SpitChance) {
        spitDelay = randomRange(0.25f, 0.6f);
    }
}

void Llama::prepareSpit() {
    const Vec3 player = playerFeet();
    const float dx = player.x - position.x;
    const float dz = player.z - position.z;
    const float horizontal = std::sqrt(dx * dx + dz * dz);
    if (spitCooldown > 0.0f || horizontal < 1.0f || horizontal > SpitRange) return;
    const float forwardX = dx / horizontal;
    const float forwardZ = dz / horizontal;
    // The spit leaves from the head, towards the player.
    spitOrigin = {position.x + forwardX * 0.7f, position.y + 1.7f * modelScale(),
                  position.z + forwardZ * 0.7f};
    const float dy = player.y + 1.0f - spitOrigin.y;
    const float distance = std::sqrt(horizontal * horizontal + dy * dy);
    const float time = distance / LlamaSpitPhysics::Speed;
    // Aim with the arc: the vertical speed makes up for gravity over the flight time.
    spitVelocity = {forwardX * horizontal / time,
                    dy / time + 0.5f * LlamaSpitPhysics::Gravity * time,
                    forwardZ * horizontal / time};
    spitReady = true;
    spitCooldown = SpitCooldownSeconds;
    pendingSounds.push_back(MobSound::LlamaSpit);
}

bool Llama::takeSpit(Vec3& origin, Vec3& velocity) {
    if (!spitReady) return false;
    spitReady = false;
    origin = spitOrigin;
    velocity = spitVelocity;
    return true;
}

void Llama::frameStart(World& world, float deltaTime) {
    (void)world;
    if (farFromPlayer()) dead = true;
    advanceGrowth(deltaTime);

    // LLAMA_SPIT: spit once the delay after a hit is over.
    spitCooldown = std::max(0.0f, spitCooldown - deltaTime);
    if (spitDelay >= 0.0f) {
        spitDelay -= deltaTime;
        if (spitDelay < 0.0f) prepareSpit();
    }
}

void Llama::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 2.6f)) pendingSounds.push_back(MobSound::LlamaStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::LlamaSay);
        sayTimer = randomRange(12.0f, 28.0f);
    }
}

void Llama::drawFoal(GLuint shaderProgram, const SkinModel& model) const {
    std::array<float, LlamaModel::FoalPartCount> angles{};
    std::array<float, LlamaModel::FoalPartCount> yawAngles{};
    const float amplitude = isRunning() ? 44.0f : 28.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    angles[LlamaModel::FoalLeftFrontLeg] = swing;
    angles[LlamaModel::FoalRightHindLeg] = swing;
    angles[LlamaModel::FoalRightFrontLeg] = -swing;
    angles[LlamaModel::FoalLeftHindLeg] = -swing;

    // Neck, muzzle and ears share one pivot and one angle.
    const float neckAngle = FoalNeckTilt + headPitchAngle(FoalGrazeTilt)
        + std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const LlamaModel::FoalPart part : {LlamaModel::FoalNeck, LlamaModel::FoalMuzzle,
                                            LlamaModel::FoalLeftEar, LlamaModel::FoalRightEar}) {
        angles[part] = neckAngle;
        yawAngles[part] = headYaw;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The foal model is already a baby: grow it from 85% to 100% while it matures.
    const float scale = 0.85f + 0.3f * (modelScale() - 0.5f);
    model.draw(shaderProgram, position, yaw, angles.data(), angles.size(),
               flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}

void Llama::draw(GLuint shaderProgram) const {
    if (UseFoalModel && isBaby()) {
        if (const SkinModel* foal = LlamaModel::getFoal(skinVariant)) {
            drawFoal(shaderProgram, *foal);
            return;
        }
    }
    const SkinModel* model = LlamaModel::get(skinVariant);
    if (model == nullptr) return;

    std::array<float, LlamaModel::PartCount> angles{};
    std::array<float, LlamaModel::PartCount> yawAngles{};
    angles[LlamaModel::Body] = LlamaModel::BodyRotation;   // the body box is turned 90 degrees
    const float amplitude = isRunning() ? 40.0f : 26.0f;
    const float swing = std::sin(walkPhase) * amplitude * walkBlend;
    // Diagonal pairs move together, like a real trot.
    angles[LlamaModel::LeftFrontLeg] = swing;
    angles[LlamaModel::RightHindLeg] = swing;
    angles[LlamaModel::RightFrontLeg] = -swing;
    angles[LlamaModel::LeftHindLeg] = -swing;

    // Neck, muzzle and ears share one pivot, one pitch and one yaw.
    const float headAngle = HeadTilt + headPitchAngle(GrazeTilt)
        + std::sin(walkPhase * 0.5f) * 3.0f * walkBlend;
    const float headYaw = headYawAngle();
    for (const LlamaModel::Part part : {LlamaModel::Neck, LlamaModel::Muzzle,
                                        LlamaModel::LeftEar, LlamaModel::RightEar}) {
        angles[part] = headAngle;
        yawAngles[part] = headYaw;
    }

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
}

KNOWN_ORIGINALS = {
    'entities/mobs/passive/horse/Horse.hpp': '502b626e2deda592b2fbc272bbc69a0a6c570aeaf2af3da2e11b12ef7ab3ad4b',
    'entities/mobs/passive/horse/Horse.cpp': 'e72794ffa71cf58cc6d5287c12ab19bbc563970822d809ee24b9a520a896fe26',
    'entities/mobs/passive/donkey/Donkey.hpp': 'e56121f57a82c112cd82096db50af11561bb0d44014c513b9c3284c8e596eee2',
    'entities/mobs/passive/donkey/Donkey.cpp': 'd0202a763f79d581572a75d2054c96d54e54030a5faf35c815286d7d5de95030',
    'entities/mobs/passive/llama/Llama.hpp': 'b6f3d315f630ae2f8caba9638ac7b588c48f90a2aad4a77325f791fd3d6a0232',
    'entities/mobs/passive/llama/Llama.cpp': '400792d42152c49216d77a14a31e1ad9f81a2a3a4470f9268ccda9d3919d10ba',
}

MOB_HPP = "entities/core/Mob.hpp"
PASSIVE_MOB = "entities/core/PassiveMob.hpp"
HERD_MOB = "entities/core/HerdMob.hpp"
ANIMALS = {
    "Horse": ("entities/mobs/passive/horse/", "class Horse : public HerdMob"),
    "Donkey": ("entities/mobs/passive/donkey/", "class Donkey : public HerdMob"),
    "Llama": ("entities/mobs/passive/llama/", "class Llama : public HerdMob"),
}


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def animal_files(name):
    return [f"{ANIMALS[name][0]}{name}.hpp", f"{ANIMALS[name][0]}{name}.cpp"]


def find_src_root(explicit):
    marker = Path("entities/mobs/passive/horse/Horse.cpp")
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
        print("ERROR: could not find entities/mobs/passive/horse/Horse.cpp. "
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
        herd = root / HERD_MOB
        if herd.exists():
            print(f"  delete   {HERD_MOB}")
            if not args.dry_run:
                herd.unlink()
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
              + "\nRe-run with --force to replace them anyway (a .herdai.bak backup is made), "
                "or send me the new versions.")
        return 3

    dry = args.dry_run
    prefix = "[dry-run] " if dry else ""
    print(f"{prefix}write    {HERD_MOB}")
    if not dry:
        (root / HERD_MOB).write_text(NEW_FILES[HERD_MOB], encoding="utf-8", newline="")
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
    print("Header-only framework: no CMake change. Undo: python3 apply_herd_ai.py --revert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
