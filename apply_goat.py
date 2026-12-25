#!/usr/bin/env python3
"""apply_goat.py - adds the goat (adult and baby, plus the rare screaming goat).

Run from the project root:  python3 apply_goat.py

New files (in .../entities/mobs/passive/goat/):
    Goat.hpp, Goat.cpp, GoatModel.hpp, GoatModel.cpp
Patched (backups *.before_goat are written first):
    Entity.hpp       - MobType::Goat
    MobSound.hpp     - Goat sounds
    SoundManager.cpp - gains + files of assets/audio/entities/goat
    main.cpp         - include, model init / shutdown, the ram hit on the player
                       (2 damage + knockback, shield blocks it), natural spawn in the
                       mountain biomes (groups of 1-3, up to 6) and a debug key:
                         U = goat in front of you (hold Left Shift for a baby)

Behaviour:
  * wanders and keeps hopping (random jumps), flees when hurt;
  * adult goats: when the player stands still within 10 blocks for a second, the goat
    stops, lowers its head (pre-ram sound), then charges straight at the player and
    rams them; after a ram (or a wall) it rests, then waits 8-15 seconds before the next;
  * baby goats never ram; 2% of goats are screaming goats (the scream sounds).

The adult uses goat.png (64x64) and the baby goat_baby.png (64x64) with their own models,
read from the skins.
Nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}


def find_one(name, marker):
    hits = []
    for p in Path(".").rglob(name):
        if set(p.parts[:-1]) & SKIP_DIRS:
            continue
        if any(part.startswith("build") for part in p.parts[:-1]):
            continue
        try:
            if marker in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(p)
        except OSError:
            pass
    if len(hits) != 1:
        sys.exit("Expected exactly one %s containing '%s', found %d: %s"
                 % (name, marker, len(hits), [str(h) for h in hits]))
    return hits[0]


# ---------------------------------------------------------------- new sources

GOAT_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace GoatModel {

enum Part {
    Body, Chest, Head, HornL, HornR, EarL, EarR, Goatee,
    RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg,
    PartCount
};

enum BabyPart {
    BabyBody, BabyHead, BabyHornL, BabyHornR, BabyBeard,
    BabyRightHindLeg, BabyLeftHindLeg, BabyRightFrontLeg, BabyLeftFrontLeg,
    BabyPartCount
};

bool initialize();
void shutdown();
const SkinModel* get();
// nullptr if the baby skin is missing (the baby then uses the adult model, scaled down).
const SkinModel* getBaby();

}
'''

GOAT_MODEL_CPP = r'''#include "entities/mobs/passive/goat/GoatModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Adult goat (skin 64x64), boxes as in Minecraft's goat model (y up, z forward).
// The head hangs from the top front of the chest: Head is tilted 55 degrees by
// Goat::draw; the horns, ears and goatee share its pivot so they follow its pitch.
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(GoatModel::PartCount);
    parts[GoatModel::Body] = {{0.0f, 0.0f, 0.0f}, {-4.5f, 6.0f, -9.0f},
                              {4.5f, 17.0f, 7.0f}, 1, 1};
    parts[GoatModel::Chest] = {{0.0f, 0.0f, 0.0f}, {-5.5f, 4.0f, -3.0f},
                               {5.5f, 18.0f, 8.0f}, 0, 28};
    parts[GoatModel::Head] = {{0.0f, 16.0f, 7.0f}, {-2.5f, -3.5f, 0.0f},
                              {2.5f, 3.5f, 10.0f}, 34, 46};
    parts[GoatModel::HornL] = {{0.0f, 16.0f, 7.0f}, {0.5f, 2.0f, 0.0f},
                               {2.5f, 9.0f, 2.0f}, 12, 55};
    parts[GoatModel::HornR] = {{0.0f, 16.0f, 7.0f}, {-2.5f, 2.0f, 0.0f},
                               {-0.5f, 9.0f, 2.0f}, 12, 55};
    parts[GoatModel::EarL] = {{0.0f, 16.0f, 7.0f}, {2.5f, 0.5f, 0.5f},
                              {5.5f, 2.5f, 1.5f}, 2, 61};
    parts[GoatModel::EarR] = {{0.0f, 16.0f, 7.0f}, {-5.5f, 0.5f, 0.5f},
                              {-2.5f, 2.5f, 1.5f}, 2, 61};
    parts[GoatModel::Goatee] = {{0.0f, 16.0f, 7.0f}, {0.0f, -10.0f, 3.0f},
                                {0.0f, -3.0f, 8.0f}, 23, 52};
    parts[GoatModel::RightHindLeg] = {{-4.5f, 10.0f, -4.0f}, {0.0f, -10.0f, -3.0f},
                                      {3.0f, -4.0f, 0.0f}, 49, 29};
    parts[GoatModel::LeftHindLeg] = {{1.5f, 10.0f, -4.0f}, {0.0f, -10.0f, -3.0f},
                                     {3.0f, -4.0f, 0.0f}, 36, 29};
    parts[GoatModel::RightFrontLeg] = {{-4.5f, 10.0f, 6.0f}, {0.0f, -10.0f, -3.0f},
                                       {3.0f, 0.0f, 0.0f}, 35, 2};
    parts[GoatModel::LeftFrontLeg] = {{1.5f, 10.0f, 6.0f}, {0.0f, -10.0f, -3.0f},
                                      {3.0f, 0.0f, 0.0f}, 49, 2};
    return parts;
}

// Baby goat (skin 64x64), read from goat_baby.png: body 6x5x9 (0,10), head 4x4x6 (0,0),
// horns 1x2x1 (20,0)/(24,0), beard 0x4x3 (0,7), legs 2x5x2 at (21,5) (29,5) (21,12) (29,12).
// Nothing is rotated at rest.
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(GoatModel::BabyPartCount);
    parts[GoatModel::BabyBody] = {{0.0f, 4.5f, 0.0f}, {-3.0f, -0.5f, -4.5f},
                                  {3.0f, 4.5f, 4.5f}, 0, 10};
    parts[GoatModel::BabyHead] = {{0.0f, 8.0f, 4.0f}, {-2.0f, -2.0f, -1.5f},
                                  {2.0f, 2.0f, 4.5f}, 0, 0};
    parts[GoatModel::BabyHornL] = {{0.0f, 8.0f, 4.0f}, {0.5f, 2.0f, -0.5f},
                                   {1.5f, 4.0f, 0.5f}, 20, 0};
    parts[GoatModel::BabyHornR] = {{0.0f, 8.0f, 4.0f}, {-1.5f, 2.0f, -0.5f},
                                   {-0.5f, 4.0f, 0.5f}, 24, 0};
    parts[GoatModel::BabyBeard] = {{0.0f, 8.0f, 4.0f}, {0.0f, -6.0f, 1.5f},
                                   {0.0f, -2.0f, 4.5f}, 0, 7};
    parts[GoatModel::BabyRightHindLeg] = {{-2.0f, 5.0f, -3.0f}, {-1.0f, -5.0f, -1.0f},
                                          {1.0f, 0.0f, 1.0f}, 21, 5};
    parts[GoatModel::BabyLeftHindLeg] = {{2.0f, 5.0f, -3.0f}, {-1.0f, -5.0f, -1.0f},
                                         {1.0f, 0.0f, 1.0f}, 29, 5};
    parts[GoatModel::BabyRightFrontLeg] = {{-2.0f, 5.0f, 3.0f}, {-1.0f, -5.0f, -1.0f},
                                           {1.0f, 0.0f, 1.0f}, 21, 12};
    parts[GoatModel::BabyLeftFrontLeg] = {{2.0f, 5.0f, 3.0f}, {-1.0f, -5.0f, -1.0f},
                                          {1.0f, 0.0f, 1.0f}, 29, 12};
    return parts;
}

}

namespace GoatModel {

bool initialize() {
    shutdown();
    constexpr const char* AdultPath = "assets/textures/entity/goat/goat.png";
    constexpr const char* BabyPath = "assets/textures/entity/goat/goat_baby.png";
    bool ok = true;
    adultModel = std::make_unique<SkinModel>(AdultPath, adultParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load goat skin '" << AdultPath << "'\n";
        adultModel.reset();
        ok = false;
    }
    babyModel = std::make_unique<SkinModel>(BabyPath, babyParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby goat skin '" << BabyPath << "'\n";
        babyModel.reset();
    }
    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}

const SkinModel* get() { return adultModel.get(); }

const SkinModel* getBaby() { return babyModel.get(); }

}
'''

GOAT_HPP = r'''#pragma once

#include "entities/ai/Flee.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/goat/GoatModel.hpp"

class Goat : public Entity {
public:
    // Screaming goats are rare (2%): same model, different sounds.
    explicit Goat(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Goat; }

    // main.cpp calls this every frame: true once, on the frame a charging goat reaches
    // the player (then main hurts the player and applies the knockback).
    bool attackPlayer(Vec3 playerPosition);
    // Direction (x/z) of the charge, for the knockback.
    Vec3 ramDirection() const { return ramDir; }

private:
    enum class State { Roam, PreRam, Charge, Recover };

    bool screaming{false};
    Wander wander;
    Flee flee;
    State state{State::Roam};
    float stateTimer{0.0f};
    float ramCooldown{0.0f};
    float blockedSeconds{0.0f};
    bool hitThisRam{false};
    Vec3 ramDir{0.0f, 0.0f, 1.0f};
    // The player's movement, to know when they are standing still.
    Vec3 lastPlayerPosition{0.0f, 0.0f, 0.0f};
    bool hasLastPlayer{false};
    float standingSeconds{0.0f};
    float jumpTimer{3.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float headPitch{0.0f};   // extra degrees the head is lowered (ram)
    float sayTimer{8.0f};
    int lastStepIndex{0};
};
'''

GOAT_CPP = r'''#include "entities/mobs/passive/goat/Goat.hpp"

#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.2f;
constexpr float FleeSpeed = 4.5f;
constexpr float FleeSeconds = 4.0f;
constexpr float RamSpeed = 7.5f;
constexpr float HopSpeed = 9.5f;      // the random jumps
constexpr float StepUpSpeed = 8.5f;   // jumping onto a block while walking
constexpr float TurnSpeed = 280.0f;
constexpr float SeeRange = 10.0f;     // how far a goat notices a standing player
constexpr float MinRamDistance = 2.5f;
constexpr float StandStillSeconds = 1.0f;
constexpr float StillSpeed = 0.6f;    // blocks per second: slower than this = standing
constexpr float PreRamSeconds = 1.0f;
constexpr float ChargeSeconds = 1.6f;
constexpr float RecoverSeconds = 1.5f;
constexpr float HitRange = 1.4f;
constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool chance(float probability) {
    static std::mt19937 generator{std::random_device{}()};
    return std::bernoulli_distribution(probability)(generator);
}

}

Goat::Goat(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.9f, 1.3f, 10.0f), screaming(chance(0.02f)) {
    if (baby) startAsBaby();
    sayTimer = randomRange(4.0f, 12.0f);
    jumpTimer = randomRange(1.0f, 4.0f);
    ramCooldown = randomRange(2.0f, 8.0f);
    yaw = randomRange(-180.0f, 180.0f);
}

void Goat::onHurt(bool died) {
    if (died) {
        pendingSounds.push_back(screaming ? MobSound::GoatScreamDeath : MobSound::GoatDeath);
        return;   // goats drop nothing for now
    }
    pendingSounds.push_back(screaming ? MobSound::GoatScreamHurt : MobSound::GoatHurt);
    state = State::Roam;
    flee.start(normalize({knockback.x, 0.0f, knockback.z}), FleeSeconds);
}

bool Goat::attackPlayer(Vec3 playerPosition) {
    if (dying || state != State::Charge || hitThisRam) return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = playerPosition.y - position.y;
    if (dx * dx + dz * dz > HitRange * HitRange || std::abs(dy) > 3.0f) return false;
    hitThisRam = true;
    state = State::Recover;
    stateTimer = RecoverSeconds;
    ramCooldown = randomRange(8.0f, 15.0f);
    pendingSounds.push_back(MobSound::GoatImpact);
    return true;
}

void Goat::update(World& world, Vec3 playerPosition, float deltaTime) {
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

    // Is the player standing still?
    if (hasLastPlayer && deltaTime > 0.0f) {
        const float mx = playerPosition.x - lastPlayerPosition.x;
        const float mz = playerPosition.z - lastPlayerPosition.z;
        const float playerSpeed = std::sqrt(mx * mx + mz * mz) / deltaTime;
        standingSeconds = playerSpeed < StillSpeed ? standingSeconds + deltaTime : 0.0f;
    }
    lastPlayerPosition = playerPosition;
    hasLastPlayer = true;

    const float dxToPlayer = playerPosition.x - position.x;
    const float dzToPlayer = playerPosition.z - position.z;
    const float distanceToPlayer = std::sqrt(dxToPlayer * dxToPlayer
                                             + dzToPlayer * dzToPlayer);
    ramCooldown = std::max(0.0f, ramCooldown - deltaTime);
    stateTimer -= deltaTime;

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = WanderSpeed;
    float faceYaw = yaw;
    bool facing = false;   // true: turn towards faceYaw even without moving

    switch (state) {
    case State::Roam:
        if (flee.active()) {
            direction = flee.update(deltaTime);
            speed = FleeSpeed;
        } else {
            direction = wander.update(deltaTime);
            if (!isBaby() && ramCooldown <= 0.0f && standingSeconds >= StandStillSeconds
                && distanceToPlayer < SeeRange && distanceToPlayer > MinRamDistance) {
                state = State::PreRam;
                stateTimer = PreRamSeconds;
                hitThisRam = false;
                pendingSounds.push_back(screaming ? MobSound::GoatScreamPreRam
                                                  : MobSound::GoatPreRam);
                direction = {0.0f, 0.0f, 0.0f};
            }
        }
        break;
    case State::PreRam:
        faceYaw = std::atan2(dxToPlayer, dzToPlayer) * RadToDeg;
        facing = true;
        if (stateTimer <= 0.0f) {
            // Aim at where the player stands now and charge in a straight line.
            const float length = std::max(0.001f, distanceToPlayer);
            ramDir = {dxToPlayer / length, 0.0f, dzToPlayer / length};
            state = State::Charge;
            stateTimer = ChargeSeconds;
            blockedSeconds = 0.0f;
        }
        break;
    case State::Charge:
        direction = ramDir;
        speed = RamSpeed;
        blockedSeconds = collidedHorizontally ? blockedSeconds + deltaTime : 0.0f;
        if (stateTimer <= 0.0f || blockedSeconds > 0.6f) {
            state = State::Recover;
            stateTimer = RecoverSeconds;
            ramCooldown = randomRange(8.0f, 15.0f);
        }
        break;
    case State::Recover:
        if (stateTimer <= 0.0f) state = State::Roam;
        break;
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving) {
        faceYaw = std::atan2(direction.x, direction.z) * RadToDeg;
        facing = true;
    }
    if (facing) {
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(faceYaw - yaw), -maxTurn, maxTurn));
    }
    if (moving && grounded && collidedHorizontally) velocity.y = StepUpSpeed;

    // Goats keep hopping around.
    if (state == State::Roam && !flee.active()) {
        jumpTimer -= deltaTime;
        if (jumpTimer <= 0.0f && grounded) {
            velocity.y = HopSpeed;
            jumpTimer = isBaby() ? randomRange(1.0f, 3.5f) : randomRange(2.0f, 6.0f);
            pendingSounds.push_back(MobSound::GoatJump);
        }
    }

    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend)
        * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? speed : 0.0f) * deltaTime * 3.0f;

    const float pitchTarget = state == State::PreRam ? 25.0f
        : state == State::Charge ? 35.0f : state == State::Recover ? 8.0f : 0.0f;
    headPitch += (pitchTarget - headPitch) * std::min(1.0f, 8.0f * deltaTime);

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving) pendingSounds.push_back(MobSound::GoatStep);
    }

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(screaming ? MobSound::GoatScream : MobSound::GoatSay);
        sayTimer = screaming ? randomRange(3.0f, 9.0f) : randomRange(8.0f, 20.0f);
    }
}

void Goat::draw(GLuint shaderProgram) const {
    const SkinModel* babyModel = isBaby() ? GoatModel::getBaby() : nullptr;
    const SkinModel* model = babyModel != nullptr ? babyModel : GoatModel::get();
    if (model == nullptr) return;

    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 35.0f * blend;
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;

    if (babyModel != nullptr) {
        std::array<float, GoatModel::BabyPartCount> angles{};
        angles[GoatModel::BabyRightFrontLeg] = swing;
        angles[GoatModel::BabyLeftHindLeg] = swing;
        angles[GoatModel::BabyLeftFrontLeg] = -swing;
        angles[GoatModel::BabyRightHindLeg] = -swing;
        angles[GoatModel::BabyHead] = headPitch;
        angles[GoatModel::BabyHornL] = headPitch;
        angles[GoatModel::BabyHornR] = headPitch;
        angles[GoatModel::BabyBeard] = headPitch;
        // The baby model is half the adult's size: 1x at birth, 2x when grown.
        const float scale = modelScale() * 2.0f;
        model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                    nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                    Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
        return;
    }

    std::array<float, GoatModel::PartCount> angles{};
    angles[GoatModel::RightFrontLeg] = swing;
    angles[GoatModel::LeftHindLeg] = swing;
    angles[GoatModel::LeftFrontLeg] = -swing;
    angles[GoatModel::RightHindLeg] = -swing;
    // The head hangs 55 degrees down; lowering it more is the ram pose.
    angles[GoatModel::Head] = 55.0f + headPitch;
    angles[GoatModel::HornL] = headPitch;
    angles[GoatModel::HornR] = headPitch;
    angles[GoatModel::EarL] = headPitch;
    angles[GoatModel::EarR] = headPitch;
    angles[GoatModel::Goatee] = headPitch;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

# ------------------------------------------------------------ patch fragments

SOUND_ENUM = '''    GoatSay,
    GoatHurt,
    GoatDeath,
    GoatStep,
    GoatJump,
    GoatPreRam,
    GoatImpact,
    GoatScream,
    GoatScreamHurt,
    GoatScreamDeath,
    GoatScreamPreRam,
'''

SOUND_GAIN = '''    case MobSound::GoatSay: return 0.8f;
    case MobSound::GoatHurt: return 1.0f;
    case MobSound::GoatDeath: return 1.0f;
    case MobSound::GoatStep: return 0.4f;
    case MobSound::GoatJump: return 0.6f;
    case MobSound::GoatPreRam: return 0.9f;
    case MobSound::GoatImpact: return 1.0f;
    case MobSound::GoatScream: return 0.9f;
    case MobSound::GoatScreamHurt: return 1.0f;
    case MobSound::GoatScreamDeath: return 1.0f;
    case MobSound::GoatScreamPreRam: return 0.9f;
'''

SOUND_SOURCES = '''        {MobSound::GoatSay, "entities/goat", numberedNames("idle", 8)},
        {MobSound::GoatHurt, "entities/goat", numberedNames("hurt", 4)},
        {MobSound::GoatDeath, "entities/goat", numberedNames("death", 5)},
        {MobSound::GoatStep, "entities/goat", numberedNames("step", 6)},
        {MobSound::GoatJump, "entities/goat", numberedNames("jump", 2)},
        {MobSound::GoatPreRam, "entities/goat", numberedNames("pre_ram", 4)},
        {MobSound::GoatImpact, "entities/goat", numberedNames("impact", 3)},
        {MobSound::GoatScream, "entities/goat", numberedNames("scream", 9)},
        {MobSound::GoatScreamHurt, "entities/goat", numberedNames("screaming_hurt", 3)},
        {MobSound::GoatScreamDeath, "entities/goat", numberedNames("screaming_death", 3)},
        {MobSound::GoatScreamPreRam, "entities/goat", numberedNames("screaming_pre_ram", 5)},
'''

RAM_HIT = r'''        // GOAT: a goat that rams into the player hurts (2 damage) and pushes them back.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Goat
                && static_cast<Goat*>(entity.get())->attackPlayer(player.position())) {
                const Vec3 ram = static_cast<Goat*>(entity.get())->ramDirection();
                player.addImpulse(Vec3{ram.x * 5.0f, 0.0f, ram.z * 5.0f});
                if (shieldBlocks(entity->position)) {
                    soundManager.playGlobalSound(MobSound::ShieldBlock);
                } else if (survival.damage(2.0f, inventory)) {
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
                    survival.addExhaustion(0.1f);
                }
            }
        }
'''

DEBUG_KEY = r'''        static bool spawnGoatKeyWasDown = false;
        const bool spawnGoatKeyDown = glfwGetKey(window, GLFW_KEY_U) == GLFW_PRESS;
        if (spawnGoatKeyDown && !spawnGoatKeyWasDown
            && !inventoryOpen && !craftingOpen) {
            // The goat appears 2.5 blocks in front of the player.
            const Vec3 f = camera.forward();
            const float length = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = length > 0.001f ? f.x / length : 1.0f;
            const float fz = length > 0.001f ? f.z / length : 0.0f;
            const Vec3 feet = player.position();
            const bool babyGoat = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
            entityManager.spawn(std::make_unique<Goat>(
                Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyGoat));
        }
        spawnGoatKeyWasDown = spawnGoatKeyDown;
'''

SPAWN_BLOCK = r'''        goatSpawnTimer -= deltaTime;
        if (goatSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextGoatSpawnDelay(30.0f, 45.0f);
            goatSpawnTimer = nextGoatSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalGoats = 6;
            int goatCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Goat) ++goatCount;
            }
            const auto isGoatBiome = [](BiomeType biome) {
                return biome == BiomeType::Meadow || biome == BiomeType::Grove
                    || biome == BiomeType::SnowySlopes || biome == BiomeType::JaggedPeaks
                    || biome == BiomeType::FrozenPeaks || biome == BiomeType::Mountains;
            };
            const auto isGoatGround = [](Block block) {
                return block == Block::Grass || block == Block::SnowyGrass
                    || block == Block::Stone || block == Block::Gravel
                    || block == Block::Snow || block == Block::Dirt;
            };
            if (goatCount < MaximumNaturalGoats) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 36.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(1, 3);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ)) continue;
                    if (!isGoatBiome(world.biomeAtWorld(centerX, centerZ))) continue;
                    const int groupSize = std::min(
                        groupSizeDistribution(naturalMobSpawnRandom),
                        MaximumNaturalGoats - goatCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z)) continue;
                        if (!isGoatBiome(world.biomeAtWorld(x, z))) continue;
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                            || !isGoatGround(ground)
                            || !world.tryGetBlockAtWorld(x, surface + 1, z, lower)
                            || (lower != Block::Air && lower != Block::SnowLayer)
                            || !world.tryGetBlockAtWorld(x, surface + 2, z, upper)
                            || upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x
                                - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z
                                - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded) continue;
                        const bool baby = std::bernoulli_distribution(0.1)(
                            naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Goat>(
                            Vec3{static_cast<float>(x) + 0.5f,
                                 static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f}, baby));
                        ++goatCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

RABBIT_INIT = r'    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\n";' + '\n'
GOAT_INIT = r'    if (!GoatModel::initialize()) std::cerr << "Goat model unavailable\n";' + '\n'

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('entity', '    Unknown\n};\n', lambda a: '    Goat,\n' + a),
    ('sound_h', '    Count\n};\n', lambda a: SOUND_ENUM + a),
    ('sound_cpp', '    case MobSound::RabbitStep: return 0.25f;\n', lambda a: a + SOUND_GAIN),
    ('sound_cpp',
     '        {MobSound::RabbitStep, "entities/rabbit", numberedNames("hop", 4)},\n',
     lambda a: a + SOUND_SOURCES),
    ('main', '#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/goat/Goat.hpp"\n'
                   '#include "entities/mobs/passive/goat/GoatModel.hpp"\n'),
    ('main', RABBIT_INIT, lambda a: a + GOAT_INIT),
    ('main', '    float passiveAnimalSpawnTimer = 4.0f;\n',
     lambda a: a + '    float goatSpawnTimer = 25.0f;\n'),
    ('main', '        passiveAnimalSpawnTimer -= deltaTime;\n', lambda a: SPAWN_BLOCK + a),
    ('main',
     '        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the player hurts.\n',
     lambda a: RAM_HIT + a),
    ('main', '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n',
     lambda a: a + DEBUG_KEY),
    ('main', '    RabbitModel::shutdown();\n', lambda a: a + '    GoatModel::shutdown();\n'),
]


def main():
    paths = {
        'entity': find_one('Entity.hpp', 'enum class MobType'),
        'sound_h': find_one('MobSound.hpp', 'enum class MobSound'),
        'sound_cpp': find_one('SoundManager.cpp', 'MobSound::RabbitStep'),
        'main': find_one('main.cpp', 'RabbitModel::initialize'),
    }
    pig_matches = [p for p in Path('.').rglob('entities/mobs/passive/pig/Pig.cpp')
                   if not (set(p.parts) & SKIP_DIRS)]
    if len(pig_matches) != 1:
        sys.exit('Could not locate entities/mobs/passive/pig/ - run from the project root')
    goat_dir = pig_matches[0].parent.parent / 'goat'

    new_files = {
        goat_dir / 'Goat.hpp': GOAT_HPP,
        goat_dir / 'Goat.cpp': GOAT_CPP,
        goat_dir / 'GoatModel.hpp': GOAT_MODEL_HPP,
        goat_dir / 'GoatModel.cpp': GOAT_MODEL_CPP,
    }
    for path in new_files:
        if path.exists():
            sys.exit('%s already exists; nothing changed.' % path)

    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    for key in ('sound_h', 'main'):
        if 'MobSound::GoatSay' in texts[key] or 'GoatModel' in texts[key]:
            sys.exit('%s already mentions the goat; nothing changed.' % paths[key])
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_goat')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    goat_dir.mkdir(parents=True, exist_ok=True)
    for path, content in new_files.items():
        path.write_text(content, encoding='utf-8')

    print('Patched:', *paths.values())
    print('Created:', *new_files)
    print('Re-run CMake so the new files are picked up, then build:')
    print('    cmake -S . -B build && cmake --build build -j')
    print('In game: press U for a goat in front of you (Left Shift = baby). Stand still '
          'within 10 blocks and it will charge you.')


if __name__ == '__main__':
    main()
