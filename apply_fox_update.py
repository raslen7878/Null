#!/usr/bin/env python3
"""apply_fox_update.py - baby fox model, daytime sleeping and hunting.

Run from the project root AFTER apply_fox.py:  python3 apply_fox_update.py

1. BABY FOX with its own model and skins (fox_baby.png / fox_snow_baby.png, 32x32).
   Layout read from the skin: head 6x5x5 (0,0), body 5x4x6 (0,10), tail 3x3x6 (0,20),
   nose 2x2x2 (18,20), legs 2x2x2 (22,0)/(22,4), ears 2x2x1 (22,8)/(22,11).
2. SLEEPING: foxes sleep in the day (eyes-closed skins fox_sleep*.png, lowered body,
   head tilted down, sleep sounds) and are awake at night. They wake up when the
   player comes close, when hurt, or when night falls.
3. HUNTING: adult foxes chase the nearest chicken or rabbit within 14 blocks and bite it
   (2 damage, 1 second between bites).
4. Sounds: FoxBite (bite1-3) and FoxSleep (sleep1-5).

Rewritten (backups *.before_fox_update): Fox.hpp, Fox.cpp, FoxModel.hpp, FoxModel.cpp
Patched   (backups *.before_fox_update): EntityManager.cpp, MobSound.hpp, SoundManager.cpp,
                                          main.cpp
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

FOX_MODEL_HPP = r'''#pragma once

#include "biomes/Biome.hpp"
#include "entities/render/SkinModel.hpp"

namespace FoxModel {

enum class Variant { Red, Snow, Count };

// Adult and baby models use the same part order.
enum Part {
    Head, EarA, EarB, Nose, Body,
    RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg,
    Tail,
    PartCount
};

bool initialize();
void shutdown();
// Adult model. `sleeping` picks the eyes-closed skin.
const SkinModel* get(Variant variant = Variant::Red, bool sleeping = false);
// Baby model (nullptr if its skin is missing: the caller falls back to the adult).
const SkinModel* getBaby(Variant variant = Variant::Red, bool sleeping = false);
Variant variantForBiome(BiomeType biome);

}
'''

FOX_MODEL_CPP = r'''#include "entities/mobs/passive/fox/FoxModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(FoxModel::Variant::Count);
using ModelSet = std::array<std::array<std::unique_ptr<SkinModel>, 2>, VariantCount>;
ModelSet adultModels;   // [variant][0 = awake, 1 = sleeping]
ModelSet babyModels;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's fox model (skin 48x32) converted to this project's coordinates
// (y up, z forward). The body and the tail are stored un-rotated (long axis on Y);
// Fox::draw rotates them by about 90 degrees.
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(FoxModel::PartCount);
    parts[FoxModel::Head] = {{-1.0f, 7.5f, 3.0f}, {-3.0f, -4.0f, -1.0f},
                             {5.0f, 2.0f, 5.0f}, 1, 5};
    parts[FoxModel::EarA] = {{-1.0f, 7.5f, 3.0f}, {-3.0f, 2.0f, 3.0f},
                             {-1.0f, 4.0f, 4.0f}, 8, 1};
    parts[FoxModel::EarB] = {{-1.0f, 7.5f, 3.0f}, {3.0f, 2.0f, 3.0f},
                             {5.0f, 4.0f, 4.0f}, 15, 1};
    parts[FoxModel::Nose] = {{-1.0f, 7.5f, 3.0f}, {-1.0f, -4.01f, 5.0f},
                             {3.0f, -2.01f, 8.0f}, 6, 18};
    parts[FoxModel::Body] = {{0.0f, 8.0f, 6.0f}, {-3.0f, -14.999f, -2.5f},
                             {3.0f, -3.999f, 3.5f}, 24, 15};
    parts[FoxModel::RightHindLeg] = {{-5.0f, 6.5f, -7.0f}, {2.0f, -6.5f, -1.0f},
                                     {4.0f, -0.5f, 1.0f}, 13, 24};
    parts[FoxModel::LeftHindLeg] = {{-1.0f, 6.5f, -7.0f}, {2.0f, -6.5f, -1.0f},
                                    {4.0f, -0.5f, 1.0f}, 4, 24};
    parts[FoxModel::RightFrontLeg] = {{-5.0f, 6.5f, 0.0f}, {2.0f, -6.5f, -1.0f},
                                      {4.0f, -0.5f, 1.0f}, 13, 24};
    parts[FoxModel::LeftFrontLeg] = {{-1.0f, 6.5f, 0.0f}, {2.0f, -6.5f, -1.0f},
                                     {4.0f, -0.5f, 1.0f}, 4, 24};
    parts[FoxModel::Tail] = {{-4.0f, 7.0f, -9.0f}, {2.0f, -9.0f, -4.0f},
                             {6.0f, 0.0f, 1.0f}, 30, 0, 0.001f};
    return parts;
}

// Baby fox (skin 32x32), read from fox_baby.png. Nothing is rotated: the body is
// 5 wide, 4 tall, 6 long; legs 2x2x2; head 6x5x5; tail 3x3x6; nose 2x2x2; ears 2x2x1.
// The ears and the nose share the head's pivot so they follow its tilt.
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(FoxModel::PartCount);
    parts[FoxModel::Head] = {{0.0f, 5.0f, 3.5f}, {-3.0f, -2.5f, -2.5f},
                             {3.0f, 2.5f, 2.5f}, 0, 0};
    parts[FoxModel::EarA] = {{0.0f, 5.0f, 3.5f}, {-3.0f, 2.5f, -1.0f},
                             {-1.0f, 4.5f, 0.0f}, 22, 8};
    parts[FoxModel::EarB] = {{0.0f, 5.0f, 3.5f}, {1.0f, 2.5f, -1.0f},
                             {3.0f, 4.5f, 0.0f}, 22, 11};
    parts[FoxModel::Nose] = {{0.0f, 5.0f, 3.5f}, {-1.0f, -2.0f, 2.5f},
                             {1.0f, 0.0f, 4.5f}, 18, 20};
    parts[FoxModel::Body] = {{0.0f, 4.0f, 0.0f}, {-2.5f, -2.0f, -3.0f},
                             {2.5f, 2.0f, 3.0f}, 0, 10};
    parts[FoxModel::RightHindLeg] = {{-1.5f, 2.0f, -2.0f}, {-1.0f, -2.0f, -1.0f},
                                     {1.0f, 0.0f, 1.0f}, 22, 0};
    parts[FoxModel::LeftHindLeg] = {{1.5f, 2.0f, -2.0f}, {-1.0f, -2.0f, -1.0f},
                                    {1.0f, 0.0f, 1.0f}, 22, 4};
    parts[FoxModel::RightFrontLeg] = {{-1.5f, 2.0f, 2.0f}, {-1.0f, -2.0f, -1.0f},
                                      {1.0f, 0.0f, 1.0f}, 22, 0};
    parts[FoxModel::LeftFrontLeg] = {{1.5f, 2.0f, 2.0f}, {-1.0f, -2.0f, -1.0f},
                                     {1.0f, 0.0f, 1.0f}, 22, 4};
    parts[FoxModel::Tail] = {{0.0f, 4.5f, -3.0f}, {-1.5f, -1.5f, -6.0f},
                             {1.5f, 1.5f, 0.0f}, 0, 20};
    return parts;
}

bool loadSet(ModelSet& set, const char* const (&paths)[VariantCount][2], bool baby,
             bool mandatory) {
    bool awakeLoaded = true;
    for (std::size_t v = 0; v < VariantCount; ++v) {
        for (std::size_t s = 0; s < 2; ++s) {
            set[v][s] = std::make_unique<SkinModel>(
                paths[v][s], baby ? babyParts() : adultParts(), PixelScale);
            if (!set[v][s]->isValid()) {
                std::cerr << "Could not load " << (baby ? "baby " : "")
                          << "fox skin '" << paths[v][s] << "'\n";
                set[v][s].reset();
                if (s == 0) awakeLoaded = false;
            }
        }
    }
    return mandatory ? awakeLoaded : true;
}

}

namespace FoxModel {

bool initialize() {
    shutdown();
    const char* const AdultPaths[VariantCount][2] = {
        {"assets/textures/entity/fox/fox.png",
         "assets/textures/entity/fox/fox_sleep.png"},
        {"assets/textures/entity/fox/fox_snow.png",
         "assets/textures/entity/fox/fox_snow_sleep.png"}};
    const char* const BabyPaths[VariantCount][2] = {
        {"assets/textures/entity/fox/fox_baby.png",
         "assets/textures/entity/fox/fox_sleep_baby.png"},
        {"assets/textures/entity/fox/fox_snow_baby.png",
         "assets/textures/entity/fox/fox_snow_sleep_baby.png"}};
    const bool adultOk = loadSet(adultModels, AdultPaths, false, true);
    loadSet(babyModels, BabyPaths, true, false);
    return adultOk;
}

void shutdown() {
    for (auto& row : adultModels) for (auto& model : row) model.reset();
    for (auto& row : babyModels) for (auto& model : row) model.reset();
}

const SkinModel* get(Variant variant, bool sleeping) {
    const std::size_t v = static_cast<std::size_t>(variant);
    const std::size_t s = sleeping ? 1 : 0;
    if (v < VariantCount) {
        if (adultModels[v][s] != nullptr) return adultModels[v][s].get();
        if (adultModels[v][0] != nullptr) return adultModels[v][0].get();
    }
    return adultModels[static_cast<std::size_t>(Variant::Red)][0].get();
}

const SkinModel* getBaby(Variant variant, bool sleeping) {
    const std::size_t v = static_cast<std::size_t>(variant);
    const std::size_t s = sleeping ? 1 : 0;
    if (v >= VariantCount) return nullptr;
    if (babyModels[v][s] != nullptr) return babyModels[v][s].get();
    return babyModels[v][0].get();
}

Variant variantForBiome(BiomeType biome) {
    return biome == BiomeType::SnowyTaiga ? Variant::Snow : Variant::Red;
}

}
'''

FOX_HPP = r'''#pragma once

#include "entities/ai/Flee.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/fox/FoxModel.hpp"

class Fox : public Entity {
public:
    explicit Fox(Vec3 feetPosition, bool baby = false,
                 FoxModel::Variant variant = FoxModel::Variant::Red);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Fox; }

    // main.cpp: foxes sleep during the day and are awake at night.
    void setNighttime(bool night) { nighttime = night; }
    // EntityManager (every frame): the nearest chicken or rabbit, or nullptr.
    // The pointer is only used during the next update().
    void setPrey(Entity* target) { prey = target; }
    bool isSleeping() const { return sleeping; }

private:
    FoxModel::Variant variant;
    Wander wander;
    Flee flee;
    Entity* prey{nullptr};
    bool nighttime{false};
    bool sleeping{false};
    float idleSeconds{0.0f};
    float attackCooldown{0.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float sleepBlend{0.0f};
    float sayTimer{8.0f};
    float sleepSoundTimer{10.0f};
};
'''

FOX_CPP = r'''#include "entities/mobs/passive/fox/Fox.hpp"

#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.4f;
constexpr float FleeSpeed = 5.5f;
constexpr float HuntSpeed = 3.4f;
constexpr float FleeSeconds = 4.0f;
constexpr float PlayerFearRange = 7.0f;
constexpr float SleepAfterIdleSeconds = 4.0f;
constexpr float AttackRange = 1.1f;
constexpr float AttackDamage = 2.0f;
constexpr float AttackCooldownSeconds = 1.0f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;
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

}

Fox::Fox(Vec3 feetPosition, bool baby, FoxModel::Variant skinVariant)
    : Entity(feetPosition, 0.6f, 0.7f, 10.0f), variant(skinVariant) {
    if (baby) startAsBaby();
    sayTimer = randomRange(5.0f, 15.0f);
    sleepSoundTimer = randomRange(6.0f, 15.0f);
    yaw = randomRange(-180.0f, 180.0f);
}

void Fox::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FoxDeath : MobSound::FoxHurt);
    sleeping = false;
    idleSeconds = 0.0f;
    if (died) return;   // a fox drops nothing
    flee.start(normalize({knockback.x, 0.0f, knockback.z}), FleeSeconds);
}

void Fox::update(World& world, Vec3 playerPosition, float deltaTime) {
    Entity* target = prey;   // valid for this frame only
    prey = nullptr;
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);

    // Foxes are skittish: they run away when the player gets close (this wakes them).
    const float dxToPlayer = position.x - playerPosition.x;
    const float dzToPlayer = position.z - playerPosition.z;
    if (!flee.active()
        && dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer
            < PlayerFearRange * PlayerFearRange) {
        flee.start(normalize({dxToPlayer, 0.0f, dzToPlayer}), FleeSeconds);
    }
    if (sleeping && (nighttime || flee.active() || hurtTimer > 0.0f)) {
        sleeping = false;
        idleSeconds = 0.0f;
    }

    Vec3 direction{0.0f, 0.0f, 0.0f};
    float speed = WanderSpeed;
    bool hunting = false;
    if (!sleeping) {
        if (flee.active()) {
            direction = flee.update(deltaTime);
            speed = FleeSpeed;
        } else if (target != nullptr && !target->dying && !target->dead) {
            hunting = true;
            speed = HuntSpeed;
            const float dx = target->position.x - position.x;
            const float dz = target->position.z - position.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (distance > 0.9f) {
                direction = {dx / distance, 0.0f, dz / distance};
            }
            if (distance < AttackRange && attackCooldown <= 0.0f) {
                const float nx = distance > 0.001f ? dx / distance : 0.0f;
                const float nz = distance > 0.001f ? dz / distance : 1.0f;
                target->hurt(AttackDamage, Vec3{nx * 3.0f, 4.0f, nz * 3.0f});
                attackCooldown = AttackCooldownSeconds;
                pendingSounds.push_back(MobSound::FoxBite);
            }
        } else {
            direction = wander.update(deltaTime);
        }
    }

    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;
    if (moving) {
        const float targetYaw = std::atan2(direction.x, direction.z) * RadToDeg;
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw),
                                           -maxTurn, maxTurn));
    }
    if (moving && grounded && collidedHorizontally) velocity.y = JumpSpeed;

    // By day a fox that has been standing around for a while goes to sleep.
    if (!sleeping) {
        idleSeconds = moving ? 0.0f : idleSeconds + deltaTime;
        if (!nighttime && !hunting && !flee.active()
            && idleSeconds >= SleepAfterIdleSeconds) {
            sleeping = true;
            sleepSoundTimer = randomRange(4.0f, 12.0f);
        }
    }

    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend)
        * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? speed : 0.0f) * deltaTime * 3.5f;
    sleepBlend += ((sleeping ? 1.0f : 0.0f) - sleepBlend)
        * std::min(1.0f, 6.0f * deltaTime);

    if (sleeping) {
        sleepSoundTimer -= deltaTime;
        if (sleepSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FoxSleep);
            sleepSoundTimer = randomRange(10.0f, 25.0f);
        }
    } else {
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FoxSay);
            sayTimer = randomRange(10.0f, 25.0f);
        }
    }
}

void Fox::draw(GLuint shaderProgram) const {
    const bool sleepSkin = sleepBlend > 0.5f;
    const SkinModel* babyModel = isBaby() ? FoxModel::getBaby(variant, sleepSkin) : nullptr;
    const SkinModel* model = babyModel != nullptr
        ? babyModel : FoxModel::get(variant, sleepSkin);
    if (model == nullptr) return;

    std::array<float, FoxModel::PartCount> angles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[FoxModel::RightFrontLeg] = swing;
    angles[FoxModel::LeftHindLeg] = swing;
    angles[FoxModel::LeftFrontLeg] = -swing;
    angles[FoxModel::RightHindLeg] = -swing;
    // Sleeping: the head tilts down (the ears and the nose follow it).
    const float headTilt = 20.0f * sleepBlend;
    angles[FoxModel::Head] = headTilt;
    angles[FoxModel::EarA] = headTilt;
    angles[FoxModel::EarB] = headTilt;
    angles[FoxModel::Nose] = headTilt;

    float scale = modelScale();
    float lowering = 0.18f;
    if (babyModel != nullptr) {
        // The baby model is already baby-sized. modelScale() runs 0.5 -> 1.0 while
        // growing, which maps to 1.0x -> 1.2x here (about the adult's size).
        angles[FoxModel::Tail] = std::sin(walkPhase) * 6.0f * blend;
        scale = 1.0f + (modelScale() - 0.5f) * 0.4f;
        lowering = 0.07f;
    } else {
        angles[FoxModel::Body] = 90.0f;
        angles[FoxModel::Tail] = 87.0f + std::sin(walkPhase) * 5.0f * blend;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, -lowering * sleepBlend * scale, 0.0f},
                Vec3{scale, scale, scale});
}
'''

HUNT_FN = r'''
// FOX_HUNT: adult foxes go after the nearest chicken or rabbit.
void updateFoxHunting(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HuntRange = 14.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Fox) continue;
        Fox* fox = static_cast<Fox*>(entity.get());
        Entity* best = nullptr;
        float bestDistance = HuntRange * HuntRange;
        if (!entity->dying && !entity->dead && !entity->isBaby()) {
            for (const auto& other : list) {
                const MobType type = other->mobType();
                if ((type != MobType::Chicken && type != MobType::Rabbit)
                    || other->dying || other->dead) {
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
        fox->setPrey(best);
    }
}
'''

NIGHT_LOOP = '''        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Fox) {
                static_cast<Fox*>(entity.get())->setNighttime(dayNight.isNight());
            }
        }
'''

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('sound_h', '    FoxDeath,\n', lambda a: a + '    FoxBite,\n    FoxSleep,\n'),
    ('sound_cpp', '    case MobSound::FoxDeath: return 1.0f;\n',
     lambda a: a + '    case MobSound::FoxBite: return 0.9f;\n'
                   '    case MobSound::FoxSleep: return 0.5f;\n'),
    ('sound_cpp',
     '        {MobSound::FoxDeath, "entities/fox", numberedNames("death", 2)},\n',
     lambda a: a + '        {MobSound::FoxBite, "entities/fox", numberedNames("bite", 3)},\n'
                   '        {MobSound::FoxSleep, "entities/fox", numberedNames("sleep", 5)},\n'),
    ('manager', '#include "entities/core/EntityManager.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/fox/Fox.hpp"   // FOX_HUNT\n'),
    ('manager', '}\n\nEntity* EntityManager::spawn(std::unique_ptr<Entity> entity) {\n',
     lambda a: HUNT_FN.lstrip('\n') + a),
    ('manager', '    updateHerdMates(list);   // HERD\n',
     lambda a: a + '    updateFoxHunting(list);   // FOX_HUNT\n'),
    ('main', '        entityManager.update(world, player.position(), deltaTime);\n',
     lambda a: NIGHT_LOOP + a),
]


def main():
    fox_cpps = [p for p in Path('.').rglob('entities/mobs/passive/fox/Fox.cpp')
                if not (set(p.parts) & SKIP_DIRS)]
    if len(fox_cpps) != 1:
        sys.exit('Fox.cpp not found - run apply_fox.py first (from the project root)')
    fox_dir = fox_cpps[0].parent

    paths = {
        'sound_h': find_one('MobSound.hpp', 'FoxDeath'),
        'sound_cpp': find_one('SoundManager.cpp', 'MobSound::FoxDeath'),
        'manager': find_one('EntityManager.cpp', 'updateHerdMates'),
        'main': find_one('main.cpp', 'FoxModel::initialize'),
    }
    rewrites = {
        fox_dir / 'FoxModel.hpp': FOX_MODEL_HPP,
        fox_dir / 'FoxModel.cpp': FOX_MODEL_CPP,
        fox_dir / 'Fox.hpp': FOX_HPP,
        fox_dir / 'Fox.cpp': FOX_CPP,
    }
    for path in rewrites:
        if not path.exists():
            sys.exit('%s not found - run apply_fox.py first' % path)

    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'FoxSleep' in texts['sound_h'] or 'updateFoxHunting' in texts['manager']:
        sys.exit('The fox update was already applied; nothing changed.')
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in list(paths.values()) + list(rewrites):
        shutil.copy2(path, str(path) + '.before_fox_update')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    for path, content in rewrites.items():
        path.write_text(content, encoding='utf-8')

    print('Patched:', *paths.values())
    print('Rewritten:', *rewrites)
    print('Rebuild:  cmake --build build -j')
    print('Test: K / L spawn a fox in front of you (Shift = baby). Foxes sleep by day '
          'after standing still for 4 s; at night they hunt chickens and rabbits.')


if __name__ == '__main__':
    main()
