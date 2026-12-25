#!/usr/bin/env python3
"""TADPOLE: adds frogspawn and tadpoles. Needs apply_slime_frog.py to be applied first.

New files : src/entities/mobs/passive/frog/{TadpoleModel,Tadpole,Frogspawn}.{hpp,cpp}
Patched   : Entity.hpp (MobType::Tadpole, Frogspawn), EntityManager.cpp (frogspawn hatches into
            2-6 tadpoles, a grown tadpole becomes a frog), main.cpp (model load/unload, keys,
            natural frogspawn on swamp water).
Textures  : looks for tadpole.png and frogspawn.png under assets/textures (any sub folder).
Behaviour : frogspawn floats on the water and hatches after 3-10 minutes into 2-6 tadpoles.
            A tadpole swims (6 health, flops on land) and after 20 minutes becomes a frog; the
            frog's variant follows the biome the tadpole lived in: cold (snowy / taiga / frozen),
            warm (desert, savanna, badlands, jungle) or temperate (the rest).
Keys      : I = tadpole in front of you (Shift = warm tadpole, fixed variant)
            Ctrl+I = frogspawn on the water in front of you (hatches after 5 s, for testing)
Spawn     : frogspawn appears now and then on swamp water, 20-40 blocks from you (up to 4).

Timings   : by default FAST for testing (hatches after 8-15 s, a tadpole grows after 30 s).
            Run with --normal to go back to the vanilla timings (3-10 min, 20 min), --fast again
            for the quick ones. The mode only rewrites the Frogspawn/Tadpole source files.

Idempotent (marker TADPOLE). Backups <file>.before_tadpole. Run from the project root,
then rebuild: cmake --build build   (re-run cmake so the new .cpp files are picked up).
"""
import sys
from pathlib import Path

MARK = "TADPOLE"
BACKUP = ".before_tadpole"

NEW_FILES = {
    "entities/mobs/passive/frog/TadpoleModel.hpp": r'''#pragma once

#include "entities/render/SkinModel.hpp"

// TADPOLE: the tadpole (16 x 16 skin: a 3x2x3 body and a flat 0x2x7 tail, as in the vanilla model)
// and the flat frogspawn mat that floats on the water.
namespace TadpoleModel {

enum Part { Body, Tail, PartCount };

bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getSpawn();

}
''',
    "entities/mobs/passive/frog/TadpoleModel.cpp": r'''#include "entities/mobs/passive/frog/TadpoleModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::unique_ptr<SkinModel> tadpoleModel;
std::unique_ptr<SkinModel> spawnModel;

ModelPart make(Vec3 pivot, Vec3 boxMin, Vec3 boxMax, int u, int v) {
    return ModelPart{pivot, boxMin, boxMax, u, v};
}

// Vanilla: body pivot (0,22,-3) box (-1.5,-1,0)-(1.5,1,3), tail pivot (0,22,0) box
// (0,-1,0)-(0,1,7), both texOffs (0,0). Converted (y' = 24 - y, z' = -z): the head points to +z.
std::vector<ModelPart> tadpoleParts() {
    std::vector<ModelPart> parts(TadpoleModel::PartCount);
    parts[TadpoleModel::Body] = make({0.0f, 2.0f, 3.0f}, {-1.5f, -1.0f, -3.0f}, {1.5f, 1.0f, 0.0f}, 0, 0);
    parts[TadpoleModel::Tail] = make({0.0f, 2.0f, 0.0f}, {0.0f, -1.0f, -7.0f}, {0.0f, 1.0f, 0.0f}, 0, 0);
    return parts;
}

// A 16 x 16 mat lying on the water. The top face of a box reads its texture from (u + depth, v),
// so u = -16 puts the whole 16 x 16 texture on it. The box is a fifth of a pixel thick.
std::vector<ModelPart> spawnParts() {
    return {make({0.0f, 0.0f, 0.0f}, {-8.0f, 0.0f, -8.0f}, {8.0f, 0.2f, 8.0f}, -16, 0)};
}

}

namespace TadpoleModel {

bool initialize() {
    shutdown();
    const char* tadpolePath = "@@TADPOLE_PNG@@";
    const char* spawnPath = "@@SPAWN_PNG@@";
    tadpoleModel = std::make_unique<SkinModel>(tadpolePath, tadpoleParts(), PixelScale);
    if (!tadpoleModel->isValid()) {
        std::cerr << "Could not load tadpole skin '" << tadpolePath << "'\n";
        tadpoleModel.reset();
    }
    spawnModel = std::make_unique<SkinModel>(spawnPath, spawnParts(), PixelScale);
    if (!spawnModel->isValid()) {
        std::cerr << "Could not load frogspawn texture '" << spawnPath << "'\n";
        spawnModel.reset();
    }
    return tadpoleModel != nullptr || spawnModel != nullptr;
}

void shutdown() {
    tadpoleModel.reset();
    spawnModel.reset();
}

const SkinModel* get() { return tadpoleModel.get(); }
const SkinModel* getSpawn() { return spawnModel.get(); }

}
''',
    "entities/mobs/passive/frog/Tadpole.hpp": r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/frog/FrogModel.hpp"

// TADPOLE: a tadpole swims about in water (6 health, flops on land) and grows into a frog of its
// variant after GrowSeconds (vanilla: 20 minutes). EntityManager turns it into the frog when
// takeGrowth() says so.
class Tadpole : public Entity {
public:
    static constexpr float GrowSeconds = @@GROW@@f;

    // followClimate: the frog it becomes is chosen by the biome it lives in (cold / warm / temperate).
    Tadpole(Vec3 feetPosition, FrogModel::Variant variant, bool followClimate = true,
            float startAge = 0.0f);

    MobType mobType() const override { return MobType::Tadpole; }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    FrogModel::Variant variant() const { return frogVariant; }
    // True once when the tadpole is old enough; it then removes itself.
    bool takeGrowth();

private:
    FrogModel::Variant frogVariant;
    bool followClimate;
    float climateTimer{0.0f};
    float age;
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float flopTimer{0.0f};
    float fleeTimer{0.0f};
    float animationPhase{0.0f};
    bool inWater{true};
    bool grown{false};
};
''',
    "entities/mobs/passive/frog/Tadpole.cpp": r'''#include "entities/mobs/passive/frog/Tadpole.hpp"

#include "World.hpp"
#include "biomes/Biome.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/frog/TadpoleModel.hpp"

#include <GL/glew.h>

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, static_cast<int>(std::floor(position.y + 0.05f)), z, foot)
        && world.tryGetBlockAtWorld(x, static_cast<int>(std::floor(position.y + height * 0.8f)), z, head)
        && isWaterBlock(foot) && isWaterBlock(head);
}

}

Tadpole::Tadpole(Vec3 feetPosition, FrogModel::Variant variant, bool climate, float startAge)
    : Entity(feetPosition, 0.4f, 0.3f, 6.0f), frogVariant(variant), followClimate(climate),
      age(startAge),
      directionTimer(randomRange(0.5f, 2.0f)), flopTimer(randomRange(0.2f, 0.8f)) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Tadpole::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FrogDeath : MobSound::FrogHurt);
    if (!died) fleeTimer = 3.0f;   // panics for a moment
}

bool Tadpole::takeGrowth() {
    if (grown || age < GrowSeconds || dying || dead) return false;
    grown = true;
    dead = true;
    return true;
}

void Tadpole::update(World& world, Vec3 playerPosition, float deltaTime) {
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
    age += deltaTime;
    climateTimer -= deltaTime;
    if (followClimate && climateTimer <= 0.0f) {
        climateTimer = 2.0f;
        const int bx = static_cast<int>(std::floor(position.x));
        const int bz = static_cast<int>(std::floor(position.z));
        if (world.isChunkLoadedAt(bx, bz)) {
            switch (world.biomeAtWorld(bx, bz)) {
            case BiomeType::Desert: case BiomeType::Savanna: case BiomeType::Badlands:
            case BiomeType::Jungle:
                frogVariant = FrogModel::Variant::Warm; break;
            case BiomeType::SnowyPlains: case BiomeType::Taiga: case BiomeType::SnowyTaiga:
            case BiomeType::IceSpikes: case BiomeType::Grove: case BiomeType::SnowySlopes:
            case BiomeType::FrozenPeaks: case BiomeType::JaggedPeaks: case BiomeType::FrozenRiver:
                frogVariant = FrogModel::Variant::Cold; break;
            default:
                frogVariant = FrogModel::Variant::Temperate; break;
            }
        }
    }
    fleeTimer = std::max(0.0f, fleeTimer - deltaTime);

    if (!submergedAt(world, position, height)) {   // out of the water it only flops about
        inWater = false;
        velocity.x *= 0.94f;
        velocity.z *= 0.94f;
        flopTimer -= deltaTime;
        if (grounded && flopTimer <= 0.0f) {
            velocity.y = 3.0f;
            velocity.x = randomRange(-1.0f, 1.0f);
            velocity.z = randomRange(-1.0f, 1.0f);
            flopTimer = randomRange(0.55f, 1.0f);
        }
        EntityPhysics::step(world, *this, deltaTime);
        animationPhase += deltaTime * 6.0f * 1.5f;
        return;
    }
    inWater = true;

    directionTimer -= deltaTime;
    if (directionTimer <= 0.0f) {
        const float angle = randomRange(-Pi, Pi);
        swimDirection = {std::sin(angle), randomRange(-0.3f, 0.3f), std::cos(angle)};
        const float length = std::sqrt(swimDirection.x * swimDirection.x
            + swimDirection.y * swimDirection.y + swimDirection.z * swimDirection.z);
        swimDirection = {swimDirection.x / length, swimDirection.y / length, swimDirection.z / length};
        directionTimer = randomRange(1.0f, 3.0f);
    }
    const float speed = fleeTimer > 0.0f ? 1.6f : 0.7f;
    const float blend = std::min(1.0f, deltaTime * 2.5f);
    velocity.x += (swimDirection.x * speed - velocity.x) * blend;
    velocity.y += (swimDirection.y * speed - velocity.y) * blend;
    velocity.z += (swimDirection.z * speed - velocity.z) * blend;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {   // do not leave the water: turn round
        position = previous;
        swimDirection = {-swimDirection.x, -swimDirection.y, -swimDirection.z};
        velocity = {swimDirection.x * speed, swimDirection.y * speed, swimDirection.z * speed};
        directionTimer = 0.4f;
    }
    if (velocity.x * velocity.x + velocity.z * velocity.z > 0.0004f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f) difference -= 360.0f;
        while (difference < -180.0f) difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * 8.0f);
    }
    animationPhase += deltaTime * 6.0f;   // vanilla: sin(0.3 * ageInTicks)
}

void Tadpole::draw(GLuint shaderProgram) const {
    const SkinModel* model = TadpoleModel::get();
    if (model == nullptr) return;
    std::array<float, TadpoleModel::PartCount> angles{};
    std::array<float, TadpoleModel::PartCount> partYaw{};
    std::array<float, TadpoleModel::PartCount> partRoll{};
    const float amplitude = inWater ? 1.0f : 1.5f;
    partYaw[TadpoleModel::Tail] = -amplitude * 0.25f * RadToDeg * std::sin(animationPhase)
        * (dying ? 0.0f : 1.0f);
    const float pitch = std::clamp(-velocity.y * 12.0f, -25.0f, 25.0f);
    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), pitch, Vec3{0.0f, 0.1f, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f});
}
''',
    "entities/mobs/passive/frog/Frogspawn.hpp": r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/frog/FrogModel.hpp"

// TADPOLE: frogspawn floating on the water. After 3-10 minutes (vanilla: 3600-12000 ticks) it
// hatches into 2-6 tadpoles of its variant (EntityManager spawns them when takeHatchCount() > 0).
class Frogspawn : public Entity {
public:
    explicit Frogspawn(Vec3 surfacePosition, FrogModel::Variant variant = FrogModel::Variant::Temperate,
                       float hatchSeconds = -1.0f);

    MobType mobType() const override { return MobType::Frogspawn; }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    FrogModel::Variant variant() const { return frogVariant; }
    // 0 until it hatches, then the number of tadpoles (once); the spawn then removes itself.
    int takeHatchCount();

private:
    FrogModel::Variant frogVariant;
    float hatchTimer;
    bool hatched{false};
};
''',
    "entities/mobs/passive/frog/Frogspawn.cpp": r'''#include "entities/mobs/passive/frog/Frogspawn.hpp"

#include "World.hpp"
#include "entities/mobs/passive/frog/TadpoleModel.hpp"

#include <GL/glew.h>

#include <array>
#include <random>

namespace {

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Frogspawn::Frogspawn(Vec3 surfacePosition, FrogModel::Variant variant, float hatchSeconds)
    : Entity(surfacePosition, 0.9f, 0.15f, 1.0f), frogVariant(variant),
      hatchTimer(hatchSeconds > 0.0f ? hatchSeconds : randomRange(@@HATCH_MIN@@f, @@HATCH_MAX@@f)) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Frogspawn::onHurt(bool /*died*/) {}

int Frogspawn::takeHatchCount() {
    if (hatched || hatchTimer > 0.0f || dying || dead) return 0;
    hatched = true;
    dead = true;
    return 2 + static_cast<int>(randomRange(0.0f, 4.999f));
}

void Frogspawn::update(World& world, Vec3 playerPosition, float deltaTime) {
    (void)world;
    const float dx = position.x - playerPosition.x;
    const float dz = position.z - playerPosition.z;
    if (dx * dx + dz * dz > 100.0f * 100.0f) {
        dead = true;
        return;
    }
    if (dying) return;
    hatchTimer -= deltaTime;   // it floats: no gravity, no movement
}

void Frogspawn::draw(GLuint shaderProgram) const {
    const SkinModel* model = TadpoleModel::getSpawn();
    if (model == nullptr || (dying && deathProgress() > 0.3f)) return;
    std::array<float, 1> angles{};
    const float flash = dying ? 0.5f : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, 0.0f,
                nullptr, nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{1.0f, 1.0f, 1.0f});
}
'''
}

MAIN_KEYS = """        // TADPOLE: I = tadpole (Shift: warm), Ctrl+I = frogspawn that hatches after 5 s.
        static bool spawnTadpoleKeyWasDown = false;
        const bool spawnTadpoleKeyDown = glfwGetKey(window, GLFW_KEY_I) == GLFW_PRESS;
        if (spawnTadpoleKeyDown && !spawnTadpoleKeyWasDown && !inventoryOpen && !craftingOpen) {
            const Vec3 f = camera.forward();
            const float fl = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = fl > 0.001f ? f.x / fl : 1.0f;
            const float fz = fl > 0.001f ? f.z / fl : 0.0f;
            const Vec3 feet = player.position();
            const float tx = feet.x + fx * 2.5f;
            const float tz = feet.z + fz * 2.5f;
            if (glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS) {
                int waterY = static_cast<int>(std::floor(feet.y)) + 2;
                for (int dy = 0; dy < 8; ++dy) {   // lowest water cell with air above it
                    Block here = Block::Air;
                    Block above = Block::Air;
                    const int y = static_cast<int>(std::floor(feet.y)) + 2 - dy;
                    if (world.tryGetBlockAtWorld(static_cast<int>(std::floor(tx)), y,
                                                 static_cast<int>(std::floor(tz)), here)
                        && isWaterBlock(here)
                        && world.tryGetBlockAtWorld(static_cast<int>(std::floor(tx)), y + 1,
                                                    static_cast<int>(std::floor(tz)), above)
                        && !isWaterBlock(above)) {
                        waterY = y;
                        break;
                    }
                }
                entityManager.spawn(std::make_unique<Frogspawn>(
                    Vec3{tx, static_cast<float>(waterY) + 14.0f / 16.0f, tz},
                    FrogModel::Variant::Temperate, 5.0f));
            } else {
                const bool warm = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                entityManager.spawn(std::make_unique<Tadpole>(
                    Vec3{tx, feet.y + 0.5f, tz},
                    warm ? FrogModel::Variant::Warm : FrogModel::Variant::Temperate, !warm));
            }
        }
        spawnTadpoleKeyWasDown = spawnTadpoleKeyDown;
"""

MAIN_SPAWN = """        // TADPOLE: frogspawn now and then floats on swamp water.
        frogspawnSpawnTimer -= deltaTime;
        if (frogspawnSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextDelay(30.0f, 60.0f);
            frogspawnSpawnTimer = nextDelay(naturalMobSpawnRandom);
            int spawnCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Frogspawn) ++spawnCount;
            }
            if (spawnCount < 4) {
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
                    const int seabed = world.terrainHeightAt(x, z);
                    Block water = Block::Air;
                    Block above = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, seabed + 1, z, water) || !isWaterBlock(water)) {
                        continue;
                    }
                    int surface = seabed + 1;   // top water cell of the column
                    while (surface < seabed + 12
                           && world.tryGetBlockAtWorld(x, surface + 1, z, above)
                           && isWaterBlock(above)) {
                        ++surface;
                    }
                    if (!world.tryGetBlockAtWorld(x, surface + 1, z, above) || above != Block::Air) {
                        continue;
                    }
                    entityManager.spawn(std::make_unique<Frogspawn>(
                        Vec3{static_cast<float>(x) + 0.5f,
                             static_cast<float>(surface) + 14.0f / 16.0f,
                             static_cast<float>(z) + 0.5f},
                        FrogModel::Variant::Temperate));
                    break;
                }
            }
        }
"""

MANAGER_FNS = """// TADPOLE: frogspawn hatches into tadpoles, a grown tadpole becomes a frog.
void spawnTadpoleLife(std::vector<std::unique_ptr<Entity>>& list) {
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        if (entity->mobType() == MobType::Frogspawn) {
            const int count = static_cast<Frogspawn*>(entity.get())->takeHatchCount();
            for (int index = 0; index < count; ++index) {
                const float angle = 6.28318530718f * (static_cast<float>(index) + 0.5f)
                    / static_cast<float>(count);
                born.push_back(std::make_unique<Tadpole>(
                    Vec3{entity->position.x + std::cos(angle) * 0.3f, entity->position.y - 0.5f,
                         entity->position.z + std::sin(angle) * 0.3f},
                    static_cast<Frogspawn*>(entity.get())->variant()));
            }
        } else if (entity->mobType() == MobType::Tadpole) {
            Tadpole* tadpole = static_cast<Tadpole*>(entity.get());
            if (tadpole->takeGrowth()) {
                auto frog = std::make_unique<Frog>(
                    Vec3{entity->position.x, entity->position.y + 0.2f, entity->position.z},
                    tadpole->variant());
                frog->yaw = entity->yaw;
                born.push_back(std::move(frog));
            }
        }
    }
    for (auto& child : born) list.push_back(std::move(child));
}

"""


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
    hits = [h for h in (root / "src").rglob(name) if "build" not in h.parts]
    if len(hits) == 1:
        return hits[0]
    sys.exit(f"{name}: cannot find it ({len(hits)} candidates) - nothing changed.")


def find_texture(root, names):
    base = root / "assets" / "textures"
    for name in names:
        hits = sorted(h for h in base.rglob(name)) if base.exists() else []
        if hits:
            return hits[0].relative_to(root).as_posix()
    return None


def patches():
    return [
        ("Entity.hpp", ["src/entities/core/Entity.hpp"], [
            ("    Unknown\n};", "    Tadpole,   // TADPOLE\n    Frogspawn,\n    Unknown\n};")]),
        ("EntityManager.cpp", ["src/entities/core/EntityManager.cpp"], [
            ('#include "entities/mobs/passive/frog/Frog.hpp"\n',
             '#include "entities/mobs/passive/frog/Frog.hpp"\n'
             '#include "entities/mobs/passive/frog/Frogspawn.hpp"   // TADPOLE\n'
             '#include "entities/mobs/passive/frog/Tadpole.hpp"\n'),
            ("// FOX_HUNT: adult foxes go after the nearest chicken or rabbit.\n",
             MANAGER_FNS + "// FOX_HUNT: adult foxes go after the nearest chicken or rabbit.\n"),
            ("    spawnSlimeSplits(list);   // SLIME_FROG\n",
             "    spawnSlimeSplits(list);   // SLIME_FROG\n    spawnTadpoleLife(list);   // TADPOLE\n")]),
        ("main.cpp", ["src/main.cpp"], [
            ('#include "entities/mobs/passive/frog/Frog.hpp"\n',
             '#include "entities/mobs/passive/frog/Frog.hpp"\n'
             '#include "entities/mobs/passive/frog/Frogspawn.hpp"   // TADPOLE\n'
             '#include "entities/mobs/passive/frog/Tadpole.hpp"\n'
             '#include "entities/mobs/passive/frog/TadpoleModel.hpp"\n'),
            ('    if (!FrogModel::initialize()) std::cerr << "Frog model unavailable\\n";\n',
             '    if (!FrogModel::initialize()) std::cerr << "Frog model unavailable\\n";\n'
             '    if (!TadpoleModel::initialize()) std::cerr << "Tadpole model unavailable\\n";   // TADPOLE\n'),
            ("    SlimeModel::shutdown();   // SLIME_FROG\n    FrogModel::shutdown();\n",
             "    SlimeModel::shutdown();   // SLIME_FROG\n    FrogModel::shutdown();\n"
             "    TadpoleModel::shutdown();   // TADPOLE\n"),
            ("        static bool spawnGoatKeyWasDown = false;\n",
             MAIN_KEYS + "        static bool spawnGoatKeyWasDown = false;\n"),
            ("    float slimeSpawnTimer = 25.0f;   // SLIME_FROG\n",
             "    float slimeSpawnTimer = 25.0f;   // SLIME_FROG\n    float frogspawnSpawnTimer = 20.0f;   // TADPOLE\n"),
            ("        // POLAR_BEAR: bears (sometimes with a cub) wander the snowy biomes.\n",
             MAIN_SPAWN + "        // POLAR_BEAR: bears (sometimes with a cub) wander the snowy biomes.\n")]),
    ]


def main():
    root = find_root()
    dry = "--dry-run" in sys.argv
    normal = "--normal" in sys.argv
    hatch_min, hatch_max, grow = ("180.0", "600.0", "1200.0") if normal else ("8.0", "15.0", "30.0")
    if not (root / "src/entities/mobs/passive/frog/Frog.hpp").exists():
        sys.exit(f"{MARK}: nothing changed. Frog.hpp is missing - apply apply_slime_frog.py first.")
    tadpole_png = find_texture(root, ["tadpole.png"])
    spawn_png = find_texture(root, ["frogspawn.png", "frog_spawn.png"])
    if tadpole_png is None or spawn_png is None:
        sys.exit(f"{MARK}: nothing changed. Missing texture(s) under assets/textures: "
                 f"{'tadpole.png ' if tadpole_png is None else ''}"
                 f"{'frogspawn.png' if spawn_png is None else ''}\n"
                 "Put them there (tadpole 16x16 entity skin, frogspawn 16x16 block texture) and run again.")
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
    if dry:
        print(f"{MARK}: dry run OK - {len(plan)} file(s) would be patched, {len(NEW_FILES)} new "
              f"file(s). Textures: {tadpole_png}, {spawn_png}")
        return
    for rel, content in NEW_FILES.items():
        content = content.replace("@@TADPOLE_PNG@@", tadpole_png).replace("@@SPAWN_PNG@@", spawn_png)
        content = content.replace("@@HATCH_MIN@@f", hatch_min + "f").replace(
            "@@HATCH_MAX@@f", hatch_max + "f").replace("@@GROW@@f", grow + "f")
        target = root / "src" / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            current = target.read_text(encoding="utf-8")
            if current == content:
                print(f"  src/{rel}: up to date")
                continue
            bak = target.with_name(target.name + BACKUP)
            if not bak.exists():
                bak.write_text(current, encoding="utf-8")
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
