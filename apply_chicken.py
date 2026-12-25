#!/usr/bin/env python3
"""apply_chicken.py - adds the chicken (adult + baby) with sounds and a debug spawn key.

Run from the project root:  python3 apply_chicken.py

New files (in .../entities/mobs/passive/chicken/):
    Chicken.hpp, Chicken.cpp, ChickenModel.hpp, ChickenModel.cpp
Patched (backups *.before_chicken are written first):
    Entity.hpp      - MobType::Chicken
    MobSound.hpp    - Chicken sounds (adult + baby)
    SoundManager.cpp- gains + files of assets/audio/entities/chicken
    main.cpp        - include, model init / shutdown, debug keys:
                        H = spawn an adult chicken, J = spawn a baby chicken
                      (the chicken appears at the block you are aiming at,
                       same as the zombie keys F6/F7/F8)
Nothing is written unless every edit can be applied.

Assets used (already in your project):
    assets/textures/entity/chicken/chicken_temperate.png   (64x32)
    assets/audio/entities/chicken/{say1-3,hurt1-2,step1-2}.ogg
    assets/audio/entities/chicken/baby_chicken/{ambient1-2,hurt1-4,death,step}.ogg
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

CHICKEN_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace ChickenModel {

enum Part {
    Head, Beak, Wattle, Body,
    RightLeg, LeftLeg, RightWing, LeftWing,
    PartCount
};

bool initialize();
void shutdown();
// The baby uses the adult skin (scaled down by Entity::modelScale()).
const SkinModel* get(bool baby = false);

}
'''

CHICKEN_MODEL_CPP = r'''#include "entities/mobs/passive/chicken/ChickenModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's chicken model converted to this project's coordinates (y up, z forward).
// The body box is stored un-rotated (long axis on Y); Chicken::draw rotates Body by 90.
std::vector<ModelPart> chickenParts() {
    std::vector<ModelPart> parts(ChickenModel::PartCount);
    parts[ChickenModel::Head] = {{0.0f, 9.0f, 4.0f}, {-2.0f, 0.0f, -1.0f},
                                 {2.0f, 6.0f, 2.0f}, 0, 0};
    parts[ChickenModel::Beak] = {{0.0f, 9.0f, 4.0f}, {-2.0f, 2.0f, 2.0f},
                                 {2.0f, 4.0f, 4.0f}, 14, 0};
    parts[ChickenModel::Wattle] = {{0.0f, 9.0f, 4.0f}, {-1.0f, 0.0f, 1.0f},
                                   {1.0f, 2.0f, 3.0f}, 14, 4};
    parts[ChickenModel::Body] = {{0.0f, 8.0f, 0.0f}, {-3.0f, -4.0f, -3.0f},
                                 {3.0f, 4.0f, 3.0f}, 0, 9};
    parts[ChickenModel::RightLeg] = {{-2.0f, 5.0f, -1.0f}, {-1.0f, -5.0f, 0.0f},
                                     {2.0f, 0.0f, 3.0f}, 26, 0};
    parts[ChickenModel::LeftLeg] = {{1.0f, 5.0f, -1.0f}, {-1.0f, -5.0f, 0.0f},
                                    {2.0f, 0.0f, 3.0f}, 26, 0};
    parts[ChickenModel::RightWing] = {{-4.0f, 11.0f, 0.0f}, {0.0f, -4.0f, -3.0f},
                                      {1.0f, 0.0f, 3.0f}, 24, 13};
    parts[ChickenModel::LeftWing] = {{4.0f, 11.0f, 0.0f}, {-1.0f, -4.0f, -3.0f},
                                     {0.0f, 0.0f, 3.0f}, 24, 13};
    return parts;
}

}

namespace ChickenModel {

bool initialize() {
    shutdown();
    constexpr const char* SkinPath = "assets/textures/entity/chicken/chicken_temperate.png";
    model = std::make_unique<SkinModel>(SkinPath, chickenParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load chicken skin '" << SkinPath << "'\n";
        model.reset();
        return false;
    }
    return true;
}

void shutdown() { model.reset(); }

const SkinModel* get(bool baby) {
    (void)baby;
    return model.get();
}

}
'''

CHICKEN_HPP = r'''#pragma once

#include "entities/ai/Flee.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/chicken/ChickenModel.hpp"

class Chicken : public Entity {
public:
    explicit Chicken(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Chicken; }

private:
    Wander wander;
    Flee flee;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float sayTimer{5.0f};
    int lastStepIndex{0};
    float flapPhase{0.0f};
    float flapAmount{0.0f};
};
'''

CHICKEN_CPP = r'''#include "entities/mobs/passive/chicken/Chicken.hpp"

#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float FleeSpeed = 3.5f;
constexpr float FleeSeconds = 3.5f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;
constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
// If the wings flap INWARD instead of outward, change this to -1.0f.
constexpr float WingFlapSign = 1.0f;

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

Chicken::Chicken(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.5f, 0.8f, 4.0f) {
    if (baby) startAsBaby();
    sayTimer = randomRange(3.0f, 10.0f);
    yaw = randomRange(-180.0f, 180.0f);
}

void Chicken::onHurt(bool died) {
    const bool young = isBaby();
    if (died) {
        pendingSounds.push_back(young ? MobSound::ChickenBabyDeath : MobSound::ChickenDeath);
        return;   // drops (feather, raw chicken) come later
    }
    pendingSounds.push_back(young ? MobSound::ChickenBabyHurt : MobSound::ChickenHurt);
    flee.start(normalize({knockback.x, 0.0f, knockback.z}), FleeSeconds);
}

void Chicken::update(World& world, Vec3, float deltaTime) {
    if (dying) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    advanceGrowth(deltaTime);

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

    // Chickens flap their wings and glide down slowly.
    if (!grounded && velocity.y < 0.0f) {
        velocity.y *= std::pow(0.6f, deltaTime * 20.0f);
    }

    EntityPhysics::step(world, *this, deltaTime);
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend)
        * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? speed : 0.0f) * deltaTime * 6.0f;
    flapAmount += ((grounded ? 0.0f : 1.0f) - flapAmount)
        * std::min(1.0f, 8.0f * deltaTime);
    flapPhase += deltaTime * 28.0f;

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving) {
            pendingSounds.push_back(isBaby() ? MobSound::ChickenBabyStep
                                             : MobSound::ChickenStep);
        }
    }

    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(isBaby() ? MobSound::ChickenBabySay
                                         : MobSound::ChickenSay);
        sayTimer = randomRange(6.0f, 16.0f);
    }
}

void Chicken::draw(GLuint shaderProgram) const {
    const SkinModel* model = ChickenModel::get(isBaby());
    if (model == nullptr) return;

    std::array<float, ChickenModel::PartCount> angles{};
    std::array<float, ChickenModel::PartCount> rolls{};
    angles[ChickenModel::Body] = 90.0f;
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[ChickenModel::RightLeg] = swing;
    angles[ChickenModel::LeftLeg] = -swing;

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
                nullptr, rolls.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

# ------------------------------------------------------------ patch fragments

SOUND_ENUM = '''    ChickenSay,
    ChickenHurt,
    ChickenDeath,
    ChickenStep,
    ChickenBabySay,
    ChickenBabyHurt,
    ChickenBabyDeath,
    ChickenBabyStep,
'''

SOUND_GAIN = '''    case MobSound::ChickenSay: return 0.8f;
    case MobSound::ChickenHurt: return 0.9f;
    case MobSound::ChickenDeath: return 0.9f;
    case MobSound::ChickenStep: return 0.3f;
    case MobSound::ChickenBabySay: return 0.7f;
    case MobSound::ChickenBabyHurt: return 0.8f;
    case MobSound::ChickenBabyDeath: return 0.8f;
    case MobSound::ChickenBabyStep: return 0.25f;
'''

SOUND_SOURCES = '''        {MobSound::ChickenSay, "entities/chicken", numberedNames("say", 3)},
        {MobSound::ChickenHurt, "entities/chicken", numberedNames("hurt", 2)},
        {MobSound::ChickenDeath, "entities/chicken", numberedNames("hurt", 2)},
        {MobSound::ChickenStep, "entities/chicken", numberedNames("step", 2)},
        {MobSound::ChickenBabySay, "entities/chicken/baby_chicken", numberedNames("ambient", 2)},
        {MobSound::ChickenBabyHurt, "entities/chicken/baby_chicken", numberedNames("hurt", 4)},
        {MobSound::ChickenBabyDeath, "entities/chicken/baby_chicken", {"death.ogg"}},
        {MobSound::ChickenBabyStep, "entities/chicken/baby_chicken", {"step.ogg"}},
'''

DEBUG_KEYS = r'''        static bool spawnChickenKeyWasDown = false;
        static bool spawnBabyChickenKeyWasDown = false;
        const bool spawnChickenKeyDown = glfwGetKey(window, GLFW_KEY_H) == GLFW_PRESS;
        if (spawnChickenKeyDown && !spawnChickenKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Chicken>(spawnPoint(), false));
        }
        spawnChickenKeyWasDown = spawnChickenKeyDown;
        const bool spawnBabyChickenKeyDown = glfwGetKey(window, GLFW_KEY_J) == GLFW_PRESS;
        if (spawnBabyChickenKeyDown && !spawnBabyChickenKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Chicken>(spawnPoint(), true));
        }
        spawnBabyChickenKeyWasDown = spawnBabyChickenKeyDown;
'''

RABBIT_INIT = r'    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\n";' + '\n'
CHICKEN_INIT = (r'    if (!ChickenModel::initialize()) std::cerr << "Chicken model unavailable\n";'
                + '\n')

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('entity', '    Unknown\n};\n', lambda a: '    Chicken,\n' + a),
    ('sound_h', '    RabbitStep,\n', lambda a: a + SOUND_ENUM),
    ('sound_cpp', '    case MobSound::RabbitStep: return 0.25f;\n', lambda a: a + SOUND_GAIN),
    ('sound_cpp',
     '        {MobSound::RabbitStep, "entities/rabbit", numberedNames("hop", 4)},\n',
     lambda a: a + SOUND_SOURCES),
    ('main', '#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/chicken/Chicken.hpp"\n'
                   '#include "entities/mobs/passive/chicken/ChickenModel.hpp"\n'),
    ('main', RABBIT_INIT, lambda a: a + CHICKEN_INIT),
    ('main', '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n',
     lambda a: a + DEBUG_KEYS),
    ('main', '    RabbitModel::shutdown();\n', lambda a: a + '    ChickenModel::shutdown();\n'),
]


def main():
    paths = {
        'entity': find_one('Entity.hpp', 'enum class MobType'),
        'sound_h': find_one('MobSound.hpp', 'enum class MobSound'),
        'sound_cpp': find_one('SoundManager.cpp', 'MobSound::RabbitStep'),
        'main': find_one('main.cpp', 'RabbitModel::initialize'),
    }
    pig_matches = list(Path('.').rglob('entities/mobs/passive/pig/Pig.cpp'))
    pig_matches = [p for p in pig_matches if not (set(p.parts) & SKIP_DIRS)]
    if len(pig_matches) != 1:
        sys.exit('Could not locate entities/mobs/passive/pig/ - run from the project root')
    chicken_dir = pig_matches[0].parent.parent / 'chicken'

    new_files = {
        chicken_dir / 'Chicken.hpp': CHICKEN_HPP,
        chicken_dir / 'Chicken.cpp': CHICKEN_CPP,
        chicken_dir / 'ChickenModel.hpp': CHICKEN_MODEL_HPP,
        chicken_dir / 'ChickenModel.cpp': CHICKEN_MODEL_CPP,
    }
    for path in new_files:
        if path.exists():
            sys.exit('%s already exists; nothing changed.' % path)

    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    for key, path in paths.items():
        if 'Chicken' in texts[key]:
            sys.exit('%s already mentions Chicken; nothing changed.' % path)
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_chicken')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    chicken_dir.mkdir(parents=True, exist_ok=True)
    for path, content in new_files.items():
        path.write_text(content, encoding='utf-8')

    print('Patched:', *paths.values())
    print('Created:', *new_files)
    print('Re-run CMake so the new files are picked up, then build:')
    print('    cmake -S . -B build && cmake --build build -j')
    print('In game: aim at a block and press H (adult chicken) or J (baby chicken).')


if __name__ == '__main__':
    main()
