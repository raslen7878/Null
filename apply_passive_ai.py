#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_passive_ai.py  -  goal-based Cow, Sheep, Pig and Chicken  (run apply_mob_ai.py first)

After this the farm animals
  * stroll to random spots along A* paths (no more bumping into walls),
  * PANIC when hurt: they run away from the attacker for a few seconds (cow 4 s, pig 4.5 s,
    sheep 5 s, chicken 3.5 s, same speeds as before),
  * cows and sheep graze (head down, standing still) now and then; a shorn sheep regrows its
    wool 6x faster while grazing (as before),
  * look at the player when he is within 6 blocks and look around now and then; the head
    (with horns / snout / beak) really turns,
  * swim up when they fall into water.
Everything else is kept: the constructors, shear() / dye() / woolColor() / isSheared() of
the sheep, drops, sounds, eggs, baby growth, mooshroom mushrooms, chicken gliding.
main.cpp and the model files are NOT touched.

Files
  new      entities/ai/goal/PassiveGoals.hpp   (PanicGoal, GrazeGoal)
           entities/core/PassiveMob.hpp        (shared brain + animation of the 4 animals)
  replaced entities/mobs/passive/{cow,sheep,pig,chicken}/<Name>.hpp and .cpp
Backups: <file>.passiveai.bak            Undo: python3 apply_passive_ai.py --revert
Usage:   python3 apply_passive_ai.py [--src folder] [--dry-run] [--force]
"""
import argparse
import hashlib
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".passiveai.bak"

NEW_FILES = {
    'entities/ai/goal/PassiveGoals.hpp': r'''// MOBAI-FRAMEWORK (passive animals)
#pragma once

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"
#include "World.hpp"

#include <cmath>

// ---- PanicGoal ------------------------------------------------------------------------
// Run away when hurt. The animal calls trigger() from onHurt(): it then runs along paths
// leading away from the attacker (with a little wobble) until the panic time is over.
class PanicGoal : public Goal {
public:
    PanicGoal(Mob& owner, float speed) : mob(owner), speedModifier(speed) {
        setFlags(Flag::Move);
    }

    // awayX/awayZ: direction to run in (0, 0 = a random direction); ticks = AI ticks (20/s).
    void trigger(float awayX, float awayZ, int ticks) {
        baseAngle = (awayX != 0.0f || awayZ != 0.0f) ? std::atan2(awayX, awayZ)
                                                     : AiMath::randomRange(0.0f, 6.2831853f);
        remaining = ticks;
        repickIn = 0;
    }
    bool isPanicking() const { return remaining > 0; }

    bool canUse() override { return remaining > 0; }
    bool canContinueToUse() override { return remaining > 0; }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override { repickIn = 0; }
    void stop() override { mob.navigation.stop(); }

    void tick() override {
        if (--remaining <= 0) return;
        if (--repickIn <= 0 || mob.navigation.isDone()) {
            repickIn = 10;
            runSomewhere();
        }
    }

private:
    Mob& mob;
    float speedModifier;
    float baseAngle{0.0f};
    int remaining{0};
    int repickIn{0};

    void runSomewhere() {
        const World& world = mob.world();
        const int baseY = static_cast<int>(std::floor(mob.position.y + 0.1f));
        for (int attempt = 0; attempt < 8; ++attempt) {
            const float angle = baseAngle + AiMath::randomRange(-0.7f, 0.7f);
            const float distance = AiMath::randomRange(5.0f, 9.0f);
            const int x = static_cast<int>(std::floor(mob.position.x + std::sin(angle) * distance));
            const int z = static_cast<int>(std::floor(mob.position.z + std::cos(angle) * distance));
            if (!world.isChunkLoadedAt(x, z)) continue;
            for (int y = baseY + 3; y >= baseY - 7; --y) {
                if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z)
                    || !world.isSolidAtBlock(x, y - 1, z)) {
                    continue;
                }
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block)) break;
                const Vec3 spot{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                static_cast<float>(z) + 0.5f};
                if (mob.navigation.moveTo(spot, 0, speedModifier)) return;
                break;
            }
        }
        // No path (in the air, boxed in ...): just run straight away from the attacker.
        mob.moveControl.setWantedPosition(mob.position.x + std::sin(baseAngle) * 3.0f,
                                          mob.position.y,
                                          mob.position.z + std::cos(baseAngle) * 3.0f,
                                          speedModifier);
    }
};

// ---- GrazeGoal ------------------------------------------------------------------------
// Stand still with the head down for 2-4 s, then wait 6-16 s before the next time.
// The animal owns the GrazeState (its cooldown is counted down in PassiveMob::customAiStep).
struct GrazeState {
    int cooldownTicks{100};
    int remainingTicks{0};
    bool grazing{false};
};

class GrazeGoal : public Goal {
public:
    GrazeGoal(Mob& owner, GrazeState& graze) : mob(owner), state(graze) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override { return state.cooldownTicks <= 0 && mob.grounded; }
    bool canContinueToUse() override { return state.remainingTicks > 0; }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override {
        state.grazing = true;
        state.remainingTicks = 40 + AiMath::randomInt(41);
        mob.navigation.stop();
    }
    void tick() override { --state.remainingTicks; }
    void stop() override {
        state.grazing = false;
        state.remainingTicks = 0;
        state.cooldownTicks = 120 + AiMath::randomInt(201);
    }

private:
    Mob& mob;
    GrazeState& state;
};
''',
    'entities/core/PassiveMob.hpp': r'''// MOBAI-FRAMEWORK (passive animals)
#pragma once

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/PassiveGoals.hpp"
#include "entities/core/Mob.hpp"

#include <algorithm>
#include <cmath>

// Shared brain and animation state of the farm animals (cow, sheep, pig, chicken):
//   0 float   1 panic when hurt   5 graze (cow, sheep)   6 stroll   7 look at player   8 look around
class PassiveMob : public Mob {
protected:
    PassiveMob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
        : Mob(feetPosition, entityWidth, entityHeight, maxHealth) {}

    // Call from registerGoals(). strollModifier = walking speed as a fraction of movementSpeed
    // (movementSpeed is the PANIC speed).
    void addPassiveGoals(float strollModifier, bool grazes) {
        goalSelector.add<FloatGoal>(0, *this);
        panicGoal = goalSelector.add<PanicGoal>(1, *this, 1.0f);
        if (grazes) {
            goalSelector.add<GrazeGoal>(5, *this, graze);
            graze.cooldownTicks = 80 + AiMath::randomInt(161);   // first graze after 4-12 s
        }
        goalSelector.add<RandomStrollGoal>(6, *this, strollModifier);
        goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(8, *this);
    }

    // Run away from the attacker (Entity::hurt stored the knockback pointing away from him).
    void startPanic(float seconds) {
        graze.grazing = false;
        const Vec3 away = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        if (panicGoal != nullptr) panicGoal->trigger(away.x, away.z, static_cast<int>(seconds * 20.0f));
    }

    void customAiStep() override {
        Mob::customAiStep();
        if (!graze.grazing && graze.cooldownTicks > 0) --graze.cooldownTicks;
    }

    // Walk cycle + head-down blend. Returns true when a footstep should sound.
    bool animate(float deltaTime, float phaseRate) {
        constexpr float Pi = 3.14159265f;
        const bool moving = isMoving();
        animTime += deltaTime;
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
        headBlend += ((graze.grazing ? 1.0f : 0.0f) - headBlend) * std::min(1.0f, 6.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * phaseRate;
        const int stepIndex = static_cast<int>(walkPhase / Pi);
        bool stepped = false;
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            stepped = grounded && moving;
        }
        return stepped;
    }

    // Head pitch/yaw for the model: grazing pulls the head down, otherwise it follows the
    // LookControl (looking at the player).
    float headPitchAngle(float grazeDegrees) const {
        return headBlend * grazeDegrees + (1.0f - headBlend) * (dying ? 0.0f : modelHeadPitch());
    }
    float headYawAngle() const { return dying ? 0.0f : (1.0f - headBlend) * relativeHeadYaw(); }

    PanicGoal* panicGoal{nullptr};
    GrazeState graze;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
    float headBlend{0.0f};  // 0 = head up, 1 = head down (grazing)
    int lastStepIndex{0};
};
''',
}

ANIMAL_SOURCES = {
    'entities/mobs/passive/cow/Cow.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/cow/CowModel.hpp"

// Goal-based cow (MOBAI-FRAMEWORK): strolls along A* paths, grazes, looks at the player and
// runs away when hurt.
class Cow : public PassiveMob {
public:
    explicit Cow(Vec3 feetPosition,
                 CowModel::Variant variant = CowModel::Variant::Temperate,
                 bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Cow; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    CowModel::Variant variant;
    float sayTimer{5.0f};
};
''',
    'entities/mobs/passive/cow/Cow.cpp': r'''#include "entities/mobs/passive/cow/Cow.hpp"

#include "entities/mobs/passive/cow/CowModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; strolling is a fraction of it.
constexpr float WanderSpeed = 0.9f;
constexpr float FleeSpeed = 3.6f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float EyeHeight = 1.2f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 220.0f;  // degrees per second

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Cow::Cow(Vec3 feetPosition, CowModel::Variant cowVariant, bool baby)
    : PassiveMob(feetPosition, 0.9f, 1.4f, 10.0f), variant(cowVariant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Cow::registerGoals() { addPassiveGoals(StrollModifier, true); }

void Cow::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CowDeath : MobSound::CowHurt);
    if (died) {
        if (isBaby()) return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(1, 3)(lootRandom);
        pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RawBeef});
        const int leather = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (leather > 0) {
            pendingDrops.push_back(
                {Block::Air, leather, ToolType::None, 0, CraftItem::Leather});
        }
        return;
    }
    startPanic(FleeSeconds);
}

void Cow::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Cow::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 4.0f)) pendingSounds.push_back(MobSound::CowStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::CowSay);
        sayTimer = randomRange(8.0f, 20.0f);
    }
}

void Cow::draw(GLuint shaderProgram) const {
    const SkinModel* model = CowModel::get(variant, isBaby());
    if (model == nullptr) return;

    std::array<float, CowModel::PartCount> angles{};
    std::array<float, CowModel::PartCount> yawAngles{};
    angles[CowModel::Body] = 90.0f;   // lays the body box along the animal's length
    angles[CowModel::Udder] = 90.0f;  // the udder is attached to the body

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[CowModel::RightFrontLeg] = swing;  // diagonal pairs move together
    angles[CowModel::LeftHindLeg] = swing;
    angles[CowModel::LeftFrontLeg] = -swing;
    angles[CowModel::RightHindLeg] = -swing;

    // Head and horns move as one piece (they share a pivot): grazing = head down with a
    // chewing wobble, otherwise it turns toward what the animal looks at.
    const float headPitch = headPitchAngle(45.0f + std::sin(animTime * 7.0f) * 4.0f);
    const float headYaw = headYawAngle();
    for (const CowModel::Part part : {CowModel::Head, CowModel::HornRight, CowModel::HornLeft,
                                      CowModel::Snout}) {
        angles[part] = headPitch;
        yawAngles[part] = headYaw;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;

    const Vec3 scale{modelScale(), modelScale(), modelScale()};
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, scale);
    // MOO_PLANTS: Mooshrooms carry mushroom plants on their back (not the babies). Drawn
    // with the cow's own transform, so they follow it and fall over with the roll.
    if (!isBaby()) {
        if (const SkinModel* mushrooms = CowModel::mushrooms(variant)) {
            const std::array<float, CowModel::MushroomPartCount> mushroomAngles{};   // all 0
            mushrooms->draw(shaderProgram, position, yaw, mushroomAngles.data(),
                            mushroomAngles.size(), flash, roll, nullptr, nullptr, 0.0f,
                            Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, scale);
        }
    }
}
''',
    'entities/mobs/passive/sheep/Sheep.hpp': r'''#pragma once

#include "DyeColor.hpp"   // DYES
#include "entities/core/PassiveMob.hpp"

// Goal-based sheep (MOBAI-FRAMEWORK): strolls, grazes (the wool grows back faster while the
// head is down), looks at the player, runs away when hurt.
class Sheep : public PassiveMob {
public:
    explicit Sheep(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // Returns true (and queues 1-3 wool drops) when the sheep was shorn.
    bool shear();
    bool isSheared() const { return sheared; }
    // DYES
    DyeColor woolColor() const { return color; }
    // Dyes the wool. Returns false (and changes nothing) when the sheep is shorn,
    // dying, or already that color, so the caller keeps the dye item.
    bool dye(DyeColor newColor);
    MobType mobType() const override { return MobType::Sheep; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    float sayTimer{5.0f};
    bool sheared{false};
    float woolRegrowTimer{0.0f};
    DyeColor color{DyeColor::White};   // DYES
};
''',
    'entities/mobs/passive/sheep/Sheep.cpp': r'''#include "entities/mobs/passive/sheep/Sheep.hpp"

#include "entities/mobs/passive/sheep/SheepModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 4.2f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 5.0f;
constexpr float EyeHeight = 1.1f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 270.0f;  // degrees per second

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Sheep::Sheep(Vec3 feetPosition, bool baby) : PassiveMob(feetPosition, 0.9f, 1.3f, 8.0f) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Sheep::registerGoals() { addPassiveGoals(StrollModifier, true); }

void Sheep::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SheepDeath : MobSound::SheepHurt);
    if (died) {
        if (!isBaby()) {
            static std::mt19937 lootRandom{std::random_device{}()};
            const int count = std::uniform_int_distribution<int>(1, 2)(lootRandom);
            pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::RawMutton});
            if (!sheared) {
                pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Wool});
            }
        }
        return;
    }
    startPanic(FleeSeconds);
}

bool Sheep::shear() {
    if (dying || isBaby() || sheared) return false;
    static std::mt19937 shearRandom{std::random_device{}()};
    sheared = true;
    woolRegrowTimer = randomRange(150.0f, 240.0f);
    const int count = std::uniform_int_distribution<int>(1, 3)(shearRandom);
    pendingDrops.push_back({Block::Air, count, ToolType::None, 0, CraftItem::Wool});
    pendingSounds.push_back(MobSound::SheepSay);
    return true;
}

// DYES
bool Sheep::dye(DyeColor newColor) {
    if (dying || sheared || color == newColor) return false;
    color = newColor;
    return true;
}

void Sheep::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
    if (sheared) {
        // Grazing (head down) makes the wool grow back much faster.
        woolRegrowTimer -= deltaTime * (graze.grazing ? 6.0f : 1.0f);
        if (woolRegrowTimer <= 0.0f) sheared = false;
    }
}

void Sheep::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 4.0f)) pendingSounds.push_back(MobSound::SheepStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SheepSay);
        sayTimer = randomRange(8.0f, 20.0f);
    }
}

void Sheep::draw(GLuint shaderProgram) const {
    const bool baby = isBaby();
    const SkinModel* skin = SheepModel::skin(baby);
    if (skin == nullptr) return;
    const SkinModel* wool = SheepModel::wool(baby, color);   // DYES
    const SkinModel* undercoat = baby ? nullptr : SheepModel::undercoat(color);

    std::array<float, SheepModel::PartCount> angles{};
    std::array<float, SheepModel::PartCount> yawAngles{};
    angles[SheepModel::Body] = 90.0f;  // lays the 8x16x6 box along the animal's length

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[SheepModel::RightFrontLeg] = swing;  // diagonal pairs move together
    angles[SheepModel::LeftHindLeg] = swing;
    angles[SheepModel::LeftFrontLeg] = -swing;
    angles[SheepModel::RightHindLeg] = -swing;

    // Positive angle tips the head forward and down. Chewing wobble while grazing, otherwise
    // the head follows the LookControl. (the skin and both wool layers use the same angles)
    angles[SheepModel::Head] = headPitchAngle(50.0f + std::sin(animTime * 8.0f) * 5.0f);
    yawAngles[SheepModel::Head] = headYawAngle();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;

    const float scale = modelScale();
    const Vec3 bodyScale{scale, scale, scale};
    skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
               flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
               Vec3{0.0f, 0.0f, 0.0f}, bodyScale);
    if (undercoat != nullptr && !sheared) {
        undercoat->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                        flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                        Vec3{0.0f, 0.0f, 0.0f}, bodyScale);
    }
    if (wool != nullptr && !sheared) {
        wool->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                   flash, roll, yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                   Vec3{0.0f, 0.0f, 0.0f}, bodyScale);
    }
}
''',
    'entities/mobs/passive/pig/Pig.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/pig/PigModel.hpp"

// Goal-based pig (MOBAI-FRAMEWORK).
class Pig : public PassiveMob {
public:
    explicit Pig(Vec3 feetPosition,
                 PigModel::Variant variant = PigModel::Variant::Temperate,
                 bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Pig; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    PigModel::Variant variant;
    float sayTimer{5.0f};
};
''',
    'entities/mobs/passive/pig/Pig.cpp': r'''#include "entities/mobs/passive/pig/Pig.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 4.0f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.5f;
constexpr float EyeHeight = 0.75f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 250.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Pig::Pig(Vec3 feetPosition, PigModel::Variant pigVariant, bool baby)
    : PassiveMob(feetPosition, 0.9f, 0.9f, 10.0f), variant(pigVariant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Pig::registerGoals() { addPassiveGoals(StrollModifier, false); }

void Pig::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::PigDeath : MobSound::PigHurt);
    if (died) {
        if (isBaby()) return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(1, 3)(lootRandom);
        pendingDrops.push_back(
            {Block::Air, count, ToolType::None, 0, CraftItem::RawPorkchop});
        return;
    }
    startPanic(FleeSeconds);
}

void Pig::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

void Pig::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 4.0f)) pendingSounds.push_back(MobSound::PigStep);
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::PigSay);
        sayTimer = randomRange(8.0f, 20.0f);
    }
}

void Pig::draw(GLuint shaderProgram) const {
    const SkinModel* model = PigModel::get(variant, isBaby());
    if (model == nullptr) return;

    std::array<float, PigModel::PartCount> angles{};
    std::array<float, PigModel::PartCount> yawAngles{};
    angles[PigModel::Body] = 90.0f;
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[PigModel::RightFrontLeg] = swing;
    angles[PigModel::LeftHindLeg] = swing;
    angles[PigModel::LeftFrontLeg] = -swing;
    angles[PigModel::RightHindLeg] = -swing;

    // Head and snout share a pivot: they turn together.
    for (const PigModel::Part part : {PigModel::Head, PigModel::Snout}) {
        angles[part] = headPitchAngle(0.0f);
        yawAngles[part] = headYawAngle();
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
''',
    'entities/mobs/passive/chicken/Chicken.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/chicken/ChickenModel.hpp"

// Goal-based chicken (MOBAI-FRAMEWORK): strolls, flaps and glides when falling, lays eggs,
// runs away when hurt.
class Chicken : public PassiveMob {
public:
    explicit Chicken(Vec3 feetPosition, bool baby = false,
                     ChickenModel::Variant variant = ChickenModel::Variant::Temperate);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Chicken; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    float sayTimer{5.0f};
    float flapPhase{0.0f};
    float flapAmount{0.0f};
    float eggTimer{300.0f};
    ChickenModel::Variant skinVariant{ChickenModel::Variant::Temperate};
};
''',
    'entities/mobs/passive/chicken/Chicken.cpp': r'''#include "entities/mobs/passive/chicken/Chicken.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 3.5f;
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float FleeSeconds = 3.5f;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;
constexpr float RadToDeg = 57.29577951f;
// If the wings flap INWARD instead of outward, change this to -1.0f.
constexpr float WingFlapSign = 1.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Chicken::Chicken(Vec3 feetPosition, bool baby, ChickenModel::Variant variant)
    : PassiveMob(feetPosition, 0.5f, 0.8f, 4.0f), skinVariant(variant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
    eggTimer = randomRange(300.0f, 600.0f);
    registerGoals();
}

void Chicken::registerGoals() { addPassiveGoals(StrollModifier, false); }

void Chicken::onHurt(bool died) {
    const bool young = isBaby();
    if (died) {
        pendingSounds.push_back(young ? MobSound::ChickenBabyDeath : MobSound::ChickenDeath);
        if (young) return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int feathers = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (feathers > 0) {
            pendingDrops.push_back(
                {Block::Air, feathers, ToolType::None, 0, CraftItem::Feather});
        }
        pendingDrops.push_back(
            {Block::Air, 1, ToolType::None, 0, CraftItem::RawChicken});
        return;
    }
    pendingSounds.push_back(young ? MobSound::ChickenBabyHurt : MobSound::ChickenHurt);
    startPanic(FleeSeconds);
}

void Chicken::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

// Chickens flap their wings and glide down slowly.
void Chicken::beforePhysics(float deltaTime) {
    if (!grounded && velocity.y < 0.0f) {
        velocity.y *= std::pow(0.6f, deltaTime * 20.0f);
    }
}

void Chicken::afterPhysics(float deltaTime) {
    if (animate(deltaTime, 6.0f)) {
        pendingSounds.push_back(isBaby() ? MobSound::ChickenBabyStep : MobSound::ChickenStep);
    }
    flapAmount += ((grounded ? 0.0f : 1.0f) - flapAmount) * std::min(1.0f, 8.0f * deltaTime);
    flapPhase += deltaTime * 28.0f;

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(isBaby() ? MobSound::ChickenBabySay : MobSound::ChickenSay);
        sayTimer = randomRange(6.0f, 16.0f);
    }

    if (!isBaby()) {
        // Vanilla: an egg every 5 to 10 minutes (6000-12000 ticks).
        eggTimer -= deltaTime;
        if (eggTimer <= 0.0f) {
            eggTimer = randomRange(300.0f, 600.0f);
            pendingSounds.push_back(MobSound::ChickenPlop);
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Egg});
        }
    }
}

void Chicken::draw(GLuint shaderProgram) const {
    if (isBaby()) {
        const SkinModel* babyModel = ChickenModel::get(skinVariant, true);
        if (babyModel != nullptr) {
            std::array<float, ChickenModel::BabyPartCount> babyAngles{};
            const float babyBlend = dying ? 0.0f : walkBlend;
            const float babySwing = std::sin(walkPhase) * 45.0f * babyBlend;
            babyAngles[ChickenModel::BabyRightLeg] = babySwing;
            babyAngles[ChickenModel::BabyLeftLeg] = -babySwing;
            const float babyProgress = deathProgress();
            const float babyFall = std::sqrt(std::min(1.0f, babyProgress * 1.6f));
            const float babyFlash = dying ? 0.3f + 0.7f * (1.0f - babyProgress)
                                          : hurtTimer / Entity::HurtDuration;
            // modelScale() runs 0.5 -> 1.0 while growing; the baby model is already
            // chick-sized, so it is drawn at 1x at birth and 2x just before adulthood.
            const float babyScale = modelScale() * 2.0f;
            babyModel->draw(shaderProgram, position, yaw, babyAngles.data(),
                            babyAngles.size(), babyFlash, -90.0f * babyFall,
                            nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                            Vec3{0.0f, 0.0f, 0.0f}, Vec3{babyScale, babyScale, babyScale});
            return;
        }
    }
    const SkinModel* model = ChickenModel::get(skinVariant, isBaby());
    if (model == nullptr) return;

    std::array<float, ChickenModel::PartCount> angles{};
    std::array<float, ChickenModel::PartCount> yawAngles{};
    std::array<float, ChickenModel::PartCount> rolls{};
    angles[ChickenModel::Body] = 90.0f;
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[ChickenModel::RightLeg] = swing;
    angles[ChickenModel::LeftLeg] = -swing;

    // Head, beak and wattle share a pivot: they turn together toward what it looks at.
    for (const ChickenModel::Part part : {ChickenModel::Head, ChickenModel::Beak,
                                          ChickenModel::Wattle}) {
        angles[part] = headPitchAngle(0.0f);
        yawAngles[part] = headYawAngle();
    }

    const float flap = dying ? 0.0f
        : (std::sin(flapPhase) + 1.0f) * flapAmount * RadToDeg * 0.9f;
    rolls[ChickenModel::RightWing] = -flap * WingFlapSign;
    rolls[ChickenModel::LeftWing] = flap * WingFlapSign;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), rolls.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
''',
}

KNOWN_ORIGINALS = {
    'entities/mobs/passive/cow/Cow.hpp': '60f41bad2fab98a05a1043764f362e5346219b4ca0770906429330436d589757',
    'entities/mobs/passive/cow/Cow.cpp': '71ffe83a5071ac2a7a6b6a87090149b887070b285864ffe6cc6dff9ca85d033d',
    'entities/mobs/passive/sheep/Sheep.hpp': 'cccf58a8e312eee1e763ccfd7f2c91ea185cdfb93228256ff9e560865646044c',
    'entities/mobs/passive/sheep/Sheep.cpp': '5102289531389b10ba16b90d861a1d65d99e78495fb46b306343f1b891a26ac9',
    'entities/mobs/passive/pig/Pig.hpp': '2b4a4182d3ecd06ab63a22259c706b5d08264153688f25fab3dd181771183769',
    'entities/mobs/passive/pig/Pig.cpp': '9b3637b71d49ea0174ba0f3188f6d28c2052f8f95c98a6f472328ad064bd5796',
    'entities/mobs/passive/chicken/Chicken.hpp': '3ce76597dc87de19e5dea93e3ce5e0bfd34e2504a721e1d0c915cf2e3976bc0f',
    'entities/mobs/passive/chicken/Chicken.cpp': '7156b833c9b24aabf28a09234728e87e4a83acfc640703beb76cd334a975ca25',
}

MOB_HPP = "entities/core/Mob.hpp"
COMMON_GOALS = "entities/ai/goal/CommonGoals.hpp"
ANIMALS = {
    "Cow": "entities/mobs/passive/cow/",
    "Sheep": "entities/mobs/passive/sheep/",
    "Pig": "entities/mobs/passive/pig/",
    "Chicken": "entities/mobs/passive/chicken/",
}
FRAMEWORK_FILES = ["entities/ai/goal/PassiveGoals.hpp", "entities/core/PassiveMob.hpp"]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_text(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="")


def backup(path: Path):
    bak = path.with_name(path.name + BACKUP_SUFFIX)
    if not bak.exists():
        shutil.copy2(path, bak)


def find_src_root(explicit):
    marker = Path("entities/mobs/passive/cow/Cow.cpp")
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


def animal_files(name):
    return [f"{ANIMALS[name]}{name}.hpp", f"{ANIMALS[name]}{name}.cpp"]


def do_revert(root: Path, dry: bool):
    for name in ANIMALS:
        for rel in animal_files(name):
            path = root / rel
            bak = path.with_name(path.name + BACKUP_SUFFIX)
            if bak.exists():
                print(f"  restore  {rel}")
                if not dry:
                    shutil.copy2(bak, path)
                    bak.unlink()
    for rel in FRAMEWORK_FILES:
        path = root / rel
        if path.exists():
            print(f"  delete   {rel}")
            if not dry:
                path.unlink()
    print("Reverted.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = find_src_root(args.src)
    if root is None:
        print("ERROR: could not find entities/mobs/passive/cow/Cow.cpp. "
              "Run from your project or pass --src <folder containing entities/>.")
        return 2
    print(f"source root : {root}")

    if args.revert:
        do_revert(root, args.dry_run)
        return 0

    if not (root / MOB_HPP).exists() or not (root / COMMON_GOALS).exists():
        print("ERROR: the mob framework is missing (entities/core/Mob.hpp). Run apply_mob_ai.py first.")
        return 2

    # ---- check the files that will be replaced (before writing anything)
    mismatched = []
    todo = []
    for name in ANIMALS:
        hpp = root / animal_files(name)[0]
        if not hpp.exists():
            print(f"WARNING: {animal_files(name)[0]} not found: {name} is skipped")
            continue
        already = f"class {name} : public PassiveMob" in hpp.read_text(encoding="utf-8", errors="ignore")
        if not already:
            for rel in animal_files(name):
                current = sha256((root / rel).read_bytes().replace(b"\r\n", b"\n"))
                if KNOWN_ORIGINALS.get(rel) and current != KNOWN_ORIGINALS[rel]:
                    mismatched.append(rel)
        todo.append((name, already))
    if mismatched and not args.force:
        print("STOP: these files will be REPLACED but differ from the versions I analysed "
              "(you changed them since):\n  " + "\n  ".join(mismatched)
              + "\nRe-run with --force to replace them anyway (a .passiveai.bak backup is made), "
                "or send me the new versions.")
        return 3

    dry = args.dry_run
    prefix = "[dry-run] " if dry else ""
    for rel in FRAMEWORK_FILES:
        print(f"{prefix}write    {rel}")
        if not dry:
            write_text(root / rel, NEW_FILES[rel])
    for name, already in todo:
        for rel in animal_files(name):
            print(f"{prefix}{'refresh ' if already else 'replace '} {rel}   (backup: {Path(rel).name}{BACKUP_SUFFIX})")
            if not dry:
                backup(root / rel)
                write_text(root / rel, ANIMAL_SOURCES[rel])
    print("\nDone." + (" (dry run: nothing written)" if dry else ""))
    print("Everything new is header-only: no CMake change. Undo: python3 apply_passive_ai.py --revert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
