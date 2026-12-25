#!/usr/bin/env python3
"""apply_fox.py - adds the fox (red and snow) with sounds, taiga spawning and debug keys.

Run from the project root:  python3 apply_fox.py

New files (in .../entities/mobs/passive/fox/):
    Fox.hpp, Fox.cpp, FoxModel.hpp, FoxModel.cpp
Patched (backups *.before_fox are written first):
    Entity.hpp       - MobType::Fox
    MobSound.hpp     - FoxSay / FoxHurt / FoxDeath
    SoundManager.cpp - gains + files of assets/audio/entities/fox (idle1-6, hurt1-4, death1-2)
    main.cpp         - include, model init / shutdown, natural spawn in packs of 2-4 in the
                       taiga biomes (red fox; snow fox in the snowy taiga), debug keys:
                         K = red fox, L = snow fox  (hold Left Shift for a baby)
                       The fox appears at the block you are aiming at (like F6/F7/F8).
Nothing is written unless every edit can be applied.

Behaviour in this first step: wanders, runs away from the player (vanilla foxes are
skittish) and when hurt. Not yet: sleeping (fox_sleep skins), hunting chickens/rabbits,
the baby skin (the baby uses the adult skin scaled down for now).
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

enum Part {
    Head, EarA, EarB, Nose, Body,
    RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg,
    Tail,
    PartCount
};

bool initialize();
void shutdown();
// The baby uses the adult skin (scaled down by Entity::modelScale()) for now.
const SkinModel* get(Variant variant = Variant::Red, bool baby = false);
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
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's fox model (skin 48x32) converted to this project's coordinates
// (y up, z forward). The body and the tail are stored un-rotated (long axis on Y);
// Fox::draw rotates them by about 90 degrees.
std::vector<ModelPart> foxParts() {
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

}

namespace FoxModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{{
        "assets/textures/entity/fox/fox.png",
        "assets/textures/entity/fox/fox_snow.png"
    }};
    bool allLoaded = true;
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], foxParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load fox skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
            allLoaded = false;
        }
    }
    return allLoaded;
}

void shutdown() {
    for (auto& model : models) model.reset();
}

const SkinModel* get(Variant variant, bool baby) {
    (void)baby;
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < models.size() && models[index] != nullptr) return models[index].get();
    return models[static_cast<std::size_t>(Variant::Red)].get();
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

private:
    FoxModel::Variant variant;
    Wander wander;
    Flee flee;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float sayTimer{8.0f};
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
constexpr float FleeSeconds = 4.0f;
constexpr float PlayerFearRange = 7.0f;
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
    yaw = randomRange(-180.0f, 180.0f);
}

void Fox::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FoxDeath : MobSound::FoxHurt);
    if (died) return;   // a fox drops nothing
    flee.start(normalize({knockback.x, 0.0f, knockback.z}), FleeSeconds);
}

void Fox::update(World& world, Vec3 playerPosition, float deltaTime) {
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

    // Foxes are skittish: they run away when the player gets close.
    const float dxToPlayer = position.x - playerPosition.x;
    const float dzToPlayer = position.z - playerPosition.z;
    if (!flee.active()
        && dxToPlayer * dxToPlayer + dzToPlayer * dzToPlayer
            < PlayerFearRange * PlayerFearRange) {
        flee.start(normalize({dxToPlayer, 0.0f, dzToPlayer}), FleeSeconds);
    }

    const Vec3 direction = flee.active() ? flee.update(deltaTime)
                                         : wander.update(deltaTime);
    const float speed = flee.active() ? FleeSpeed : WanderSpeed;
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

    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend)
        * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? speed : 0.0f) * deltaTime * 3.5f;

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::FoxSay);
        sayTimer = randomRange(10.0f, 25.0f);
    }
}

void Fox::draw(GLuint shaderProgram) const {
    const SkinModel* model = FoxModel::get(variant, isBaby());
    if (model == nullptr) return;

    std::array<float, FoxModel::PartCount> angles{};
    angles[FoxModel::Body] = 90.0f;
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[FoxModel::RightFrontLeg] = swing;
    angles[FoxModel::LeftHindLeg] = swing;
    angles[FoxModel::LeftFrontLeg] = -swing;
    angles[FoxModel::RightHindLeg] = -swing;
    angles[FoxModel::Tail] = 87.0f + std::sin(walkPhase) * 5.0f * blend;

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

# ------------------------------------------------------------ patch fragments

SOUND_ENUM = '''    FoxSay,
    FoxHurt,
    FoxDeath,
'''

SOUND_GAIN = '''    case MobSound::FoxSay: return 0.8f;
    case MobSound::FoxHurt: return 1.0f;
    case MobSound::FoxDeath: return 1.0f;
'''

SOUND_SOURCES = '''        {MobSound::FoxSay, "entities/fox", numberedNames("idle", 6)},
        {MobSound::FoxHurt, "entities/fox", numberedNames("hurt", 4)},
        {MobSound::FoxDeath, "entities/fox", numberedNames("death", 2)},
'''

DEBUG_KEYS = r'''        static bool spawnRedFoxKeyWasDown = false;
        static bool spawnSnowFoxKeyWasDown = false;
        const bool spawnBabyFox =
            glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
        const bool spawnRedFoxKeyDown = glfwGetKey(window, GLFW_KEY_K) == GLFW_PRESS;
        if (spawnRedFoxKeyDown && !spawnRedFoxKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Fox>(
                spawnPoint(), spawnBabyFox, FoxModel::Variant::Red));
        }
        spawnRedFoxKeyWasDown = spawnRedFoxKeyDown;
        const bool spawnSnowFoxKeyDown = glfwGetKey(window, GLFW_KEY_L) == GLFW_PRESS;
        if (spawnSnowFoxKeyDown && !spawnSnowFoxKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Fox>(
                spawnPoint(), spawnBabyFox, FoxModel::Variant::Snow));
        }
        spawnSnowFoxKeyWasDown = spawnSnowFoxKeyDown;
'''

SPAWN_BLOCK = r'''        foxSpawnTimer -= deltaTime;
        if (foxSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextFoxSpawnDelay(30.0f, 45.0f);
            foxSpawnTimer = nextFoxSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalFoxes = 4;
            int foxCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Fox) ++foxCount;
            }
            const auto isFoxBiome = [](BiomeType biome) {
                return biome == BiomeType::Taiga || biome == BiomeType::OldGrowthTaiga
                    || biome == BiomeType::SnowyTaiga;
            };
            if (foxCount < MaximumNaturalFoxes) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 36.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 4);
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
                    if (!isFoxBiome(world.biomeAtWorld(centerX, centerZ))) continue;
                    const int groupSize = std::min(
                        groupSizeDistribution(naturalMobSpawnRandom),
                        MaximumNaturalFoxes - foxCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z)) continue;
                        const BiomeType memberBiome = world.biomeAtWorld(x, z);
                        if (!isFoxBiome(memberBiome)) continue;
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                            || (ground != Block::Grass && ground != Block::SnowyGrass
                                && ground != Block::Podzol)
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
                        entityManager.spawn(std::make_unique<Fox>(
                            Vec3{static_cast<float>(x) + 0.5f,
                                 static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f},
                            baby, FoxModel::variantForBiome(memberBiome)));
                        ++foxCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

RABBIT_INIT = r'    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\n";' + '\n'
FOX_INIT = r'    if (!FoxModel::initialize()) std::cerr << "Fox model unavailable\n";' + '\n'

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('entity', '    Unknown\n};\n', lambda a: '    Fox,\n' + a),
    ('sound_h', '    Count\n};\n', lambda a: SOUND_ENUM + a),
    ('sound_cpp', '    case MobSound::RabbitStep: return 0.25f;\n', lambda a: a + SOUND_GAIN),
    ('sound_cpp',
     '        {MobSound::RabbitStep, "entities/rabbit", numberedNames("hop", 4)},\n',
     lambda a: a + SOUND_SOURCES),
    ('main', '#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/fox/Fox.hpp"\n'
                   '#include "entities/mobs/passive/fox/FoxModel.hpp"\n'),
    ('main', RABBIT_INIT, lambda a: a + FOX_INIT),
    ('main', '    float passiveAnimalSpawnTimer = 4.0f;\n',
     lambda a: a + '    float foxSpawnTimer = 20.0f;\n'),
    ('main', '        passiveAnimalSpawnTimer -= deltaTime;\n', lambda a: SPAWN_BLOCK + a),
    ('main', '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n',
     lambda a: a + DEBUG_KEYS),
    ('main', '    RabbitModel::shutdown();\n', lambda a: a + '    FoxModel::shutdown();\n'),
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
    fox_dir = pig_matches[0].parent.parent / 'fox'

    new_files = {
        fox_dir / 'Fox.hpp': FOX_HPP,
        fox_dir / 'Fox.cpp': FOX_CPP,
        fox_dir / 'FoxModel.hpp': FOX_MODEL_HPP,
        fox_dir / 'FoxModel.cpp': FOX_MODEL_CPP,
    }
    for path in new_files:
        if path.exists():
            sys.exit('%s already exists; nothing changed.' % path)

    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    for key in ('sound_h', 'main'):
        if 'MobSound::FoxSay' in texts[key] or 'FoxModel' in texts[key]:
            sys.exit('%s already mentions the fox; nothing changed.' % paths[key])
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_fox')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    fox_dir.mkdir(parents=True, exist_ok=True)
    for path, content in new_files.items():
        path.write_text(content, encoding='utf-8')

    print('Patched:', *paths.values())
    print('Created:', *new_files)
    print('Re-run CMake so the new files are picked up, then build:')
    print('    cmake -S . -B build && cmake --build build -j')
    print('In game: aim at a block and press K (red fox) or L (snow fox); '
          'hold Left Shift for a baby.')


if __name__ == '__main__':
    main()
