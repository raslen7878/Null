#!/usr/bin/env python3
"""apply_nautilus.py - adds the nautilus (ocean mob) with swimming, dash attack,
bubbles, sounds and natural spawning. FIRST VERSION: the model is provisional.

Run from the project root:  python3 apply_nautilus.py

New files (in .../entities/mobs/passive/nautilus/):
    Nautilus.hpp, Nautilus.cpp, NautilusModel.hpp, NautilusModel.cpp
Patched (backups *.before_nautilus are written first):
    Entity.hpp       - MobType::Nautilus
    MobSound.hpp     - Nautilus sounds (water and *_land versions)
    SoundManager.cpp - gains + files of assets/audio/entities/nautilus
    main.cpp         - include, model init / shutdown, the dash hit on the player
                       (3 damage + knockback, shield blocks it), bubbles (AmbientParticles),
                       natural spawn in every ocean biome (groups of 2-3, up to 6),
                       debug key:  V = nautilus in front of you (Left Shift = baby)

Behaviour:
  * swims slowly in pulses, changing direction every few seconds; leaves the water ->
    it flops and dies after 10 seconds;
  * peaceful until hurt. Then for 12 seconds it chases the player: when close it stops
    (dash-ready sound), then dashes at them (dash sound, burst of bubbles). A dash that
    touches the player hurts (3) and pushes them; then it rests and tries again;
  * bubbles: a burst while it dashes and now and then when it swims.

The skin is assets/textures/entity/nautilus/nautilus.png (128x128).
The model (first version) uses the parts I could read with confidence: the striped
shell (14x10x16 at 0,0), the red skirt (20x2x6 at 1,46) and the two eye plates
(4x7x1 at 3,68 and 25,68). The baby uses the adult skin at half size for now.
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

MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace NautilusModel {

enum Part { Shell, Skirt, EyeL, EyeR, PartCount };

bool initialize();
void shutdown();
const SkinModel* get();

}
'''

MODEL_CPP = r'''#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// FIRST VERSION (skin 128x128). Only the parts whose layout I could read with confidence:
//   shell 14x10x16 at (0,0), skirt 20x2x6 at (1,46), eye plates 4x7x1 at (3,68) / (25,68).
// y is up, z forward, pivots are relative to the feet (the hitbox is 14 px wide, 15 tall).
std::vector<ModelPart> nautilusParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::Shell] = {{0.0f, 0.0f, 0.0f}, {-7.0f, 5.0f, -10.0f},
                                   {7.0f, 15.0f, 6.0f}, 0, 0};
    parts[NautilusModel::Skirt] = {{0.0f, 4.0f, 5.0f}, {-10.0f, -1.0f, 0.0f},
                                   {10.0f, 1.0f, 6.0f}, 1, 46};
    parts[NautilusModel::EyeL] = {{0.0f, 9.0f, 6.0f}, {3.0f, -3.5f, 0.0f},
                                  {7.0f, 3.5f, 1.0f}, 25, 68};
    parts[NautilusModel::EyeR] = {{0.0f, 9.0f, 6.0f}, {-7.0f, -3.5f, 0.0f},
                                  {-3.0f, 3.5f, 1.0f}, 3, 68};
    return parts;
}

}

namespace NautilusModel {

bool initialize() {
    shutdown();
    constexpr const char* SkinPath = "assets/textures/entity/nautilus/nautilus.png";
    model = std::make_unique<SkinModel>(SkinPath, nautilusParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load nautilus skin '" << SkinPath << "'\n";
        model.reset();
        return false;
    }
    return true;
}

void shutdown() { model.reset(); }

const SkinModel* get() { return model.get(); }

}
'''

NAUTILUS_HPP = r'''#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

class Nautilus : public Entity {
public:
    explicit Nautilus(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Nautilus; }

    // main.cpp calls this every frame: true once, on the frame a dashing nautilus
    // touches the player (then main hurts the player and applies the knockback).
    bool attackPlayer(Vec3 playerPosition);
    Vec3 attackDirection() const { return dashDirection; }

    // main.cpp: bubbles to spawn this frame (a burst while dashing, a few while swimming).
    int takeBubbles() {
        const int count = pendingBubbles;
        pendingBubbles = 0;
        return count;
    }
    Vec3 bubbleOrigin() const {
        return Vec3{position.x, position.y + height * 0.5f, position.z};
    }

private:
    enum class State { Swim, Ready, Dash, Rest };

    State state{State::Swim};
    float stateTimer{0.0f};
    float angerSeconds{0.0f};
    bool hitThisDash{false};
    bool inWater{true};
    float outOfWaterTimer{0.0f};

    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    Vec3 dashDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float pulseTimer{0.0f};
    float thrust{0.0f};
    float soundTimer{0.0f};
    float landSoundTimer{0.0f};
    float bubbleAccumulator{0.0f};
    int pendingBubbles{0};
    float bodyPitch{0.0f};
    float finPhase{0.0f};
};
'''

NAUTILUS_CPP = r'''#include "entities/mobs/passive/nautilus/Nautilus.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float SwimSpeed = 1.6f;        // blocks per second at the top of a pulse
constexpr float ChaseSpeed = 2.6f;
constexpr float DashSpeed = 9.0f;
constexpr float AngerSeconds = 12.0f;
constexpr float DashStartRange = 6.0f;   // how close it must be to get ready to dash
constexpr float ReadySeconds = 0.8f;
constexpr float DashSeconds = 0.7f;
constexpr float RestSeconds = 1.6f;
constexpr float HitRange = 1.4f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool chance(float probability) {
    static std::mt19937 generator{std::random_device{}()};
    return std::bernoulli_distribution(probability)(generator);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int footY = static_cast<int>(std::floor(position.y + 0.08f));
    const int headY = static_cast<int>(std::floor(position.y + height * 0.85f));
    Block foot = Block::Air;
    Block head = Block::Air;
    return world.tryGetBlockAtWorld(x, footY, z, foot)
        && world.tryGetBlockAtWorld(x, headY, z, head)
        && isWaterBlock(foot) && isWaterBlock(head);
}

Vec3 normalized(Vec3 v) {
    const float length = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
    if (length < 0.0001f) return Vec3{0.0f, 0.0f, 1.0f};
    return Vec3{v.x / length, v.y / length, v.z / length};
}

}

Nautilus::Nautilus(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 0.875f, 0.95f, 15.0f) {
    if (baby) startAsBaby();
    yaw = randomRange(-180.0f, 180.0f);
    directionTimer = randomRange(0.5f, 2.0f);
    pulseTimer = randomRange(0.2f, 2.0f);
    soundTimer = randomRange(4.0f, 10.0f);
    landSoundTimer = randomRange(1.0f, 3.0f);
}

void Nautilus::onHurt(bool died) {
    if (died) {
        pendingSounds.push_back(inWater ? MobSound::NautilusDeath : MobSound::NautilusDeathLand);
        return;   // the nautilus shell would drop here (not added yet)
    }
    pendingSounds.push_back(inWater ? MobSound::NautilusHurt : MobSound::NautilusHurtLand);
    angerSeconds = AngerSeconds;   // provoked: it will chase and dash at the player
    state = State::Swim;
}

bool Nautilus::attackPlayer(Vec3 playerPosition) {
    if (dying || state != State::Dash || hitThisDash) return false;
    const float dx = playerPosition.x - position.x;
    const float dz = playerPosition.z - position.z;
    const float dy = playerPosition.y - (position.y + height * 0.5f);
    if (dx * dx + dz * dz > HitRange * HitRange || std::abs(dy) > 2.5f) return false;
    hitThisDash = true;
    state = State::Rest;
    stateTimer = RestSeconds;
    return true;
}

void Nautilus::update(World& world, Vec3 playerPosition, float deltaTime) {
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
    advanceGrowth(deltaTime);

    inWater = submergedAt(world, position, height);
    if (!inWater) {
        // Out of the water it flops around and cannot breathe for long.
        outOfWaterTimer += deltaTime;
        velocity.x *= 0.9f;
        velocity.z *= 0.9f;
        state = State::Swim;
        thrust = 0.0f;
        landSoundTimer -= deltaTime;
        if (landSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::NautilusAmbientLand);
            landSoundTimer = randomRange(2.0f, 5.0f);
        }
        EntityPhysics::step(world, *this, deltaTime);
        if (outOfWaterTimer > 10.0f) dead = true;
        return;
    }
    outOfWaterTimer = 0.0f;

    angerSeconds = std::max(0.0f, angerSeconds - deltaTime);
    stateTimer -= deltaTime;

    const Vec3 toPlayer{playerPosition.x - position.x,
                        playerPosition.y + 0.9f - (position.y + height * 0.5f),
                        playerPosition.z - position.z};
    const float distanceToPlayer = std::sqrt(toPlayer.x * toPlayer.x
        + toPlayer.y * toPlayer.y + toPlayer.z * toPlayer.z);

    Vec3 moveDirection = swimDirection;
    float speed = 0.0f;

    switch (state) {
    case State::Swim: {
        directionTimer -= deltaTime;
        if (angerSeconds > 0.0f) {
            // Provoked: swim towards the player; when close, get ready to dash.
            moveDirection = normalized(toPlayer);
            thrust = std::max(thrust, 0.5f);
            speed = ChaseSpeed * thrust;
            if (distanceToPlayer < DashStartRange) {
                state = State::Ready;
                stateTimer = ReadySeconds;
                pendingSounds.push_back(MobSound::NautilusDashReady);
                pendingBubbles += 2;
            }
        } else {
            if (directionTimer <= 0.0f) {
                const float angle = randomRange(-Pi, Pi);
                swimDirection = normalized(Vec3{std::sin(angle),
                                                randomRange(-0.25f, 0.25f),
                                                std::cos(angle)});
                directionTimer = randomRange(3.0f, 7.0f);
            }
            pulseTimer -= deltaTime;
            if (pulseTimer <= 0.0f) {
                // One gentle pulse of the siphon.
                thrust = 1.0f;
                pulseTimer = randomRange(2.0f, 3.5f);
                if (chance(0.5f)) pendingSounds.push_back(MobSound::NautilusSwim);
                if (chance(0.45f)) pendingBubbles += 1 + static_cast<int>(randomRange(0.0f, 2.5f));
            }
            thrust *= std::pow(0.93f, deltaTime * 20.0f);
            speed = SwimSpeed * thrust;
            moveDirection = swimDirection;
        }
        break;
    }
    case State::Ready:
        // Hold still and face the player.
        moveDirection = normalized(toPlayer);
        speed = 0.0f;
        if (stateTimer <= 0.0f) {
            dashDirection = normalized(toPlayer);
            state = State::Dash;
            stateTimer = DashSeconds;
            hitThisDash = false;
            pendingSounds.push_back(MobSound::NautilusDash);
            pendingBubbles += 8;
        }
        break;
    case State::Dash:
        moveDirection = dashDirection;
        speed = DashSpeed;
        // A stream of bubbles behind it.
        bubbleAccumulator += deltaTime * 30.0f;
        while (bubbleAccumulator >= 1.0f) {
            bubbleAccumulator -= 1.0f;
            ++pendingBubbles;
        }
        if (stateTimer <= 0.0f) {
            state = State::Rest;
            stateTimer = RestSeconds;
        }
        break;
    case State::Rest:
        moveDirection = swimDirection;
        speed = SwimSpeed * 0.3f;
        if (stateTimer <= 0.0f) state = State::Swim;
        break;
    }

    velocity.x = moveDirection.x * speed;
    velocity.y = moveDirection.y * speed;
    velocity.z = moveDirection.z * speed;

    const Vec3 previous = position;
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    EntityPhysics::moveAxis(world, position, 0, velocity.x * dt, width, height);
    EntityPhysics::moveAxis(world, position, 1, velocity.y * dt, width, height);
    EntityPhysics::moveAxis(world, position, 2, velocity.z * dt, width, height);
    if (!submergedAt(world, position, height)) {
        // Do not leave the water: turn back.
        position = previous;
        swimDirection = Vec3{-swimDirection.x, -swimDirection.y, -swimDirection.z};
        directionTimer = randomRange(1.0f, 3.0f);
        if (state == State::Dash) {
            state = State::Rest;
            stateTimer = RestSeconds;
        }
    }

    // Face the way it moves and tilt up or down with the vertical part of the move.
    const float horizontal = std::sqrt(moveDirection.x * moveDirection.x
                                       + moveDirection.z * moveDirection.z);
    if (horizontal > 0.05f) {
        const float targetYaw = std::atan2(moveDirection.x, moveDirection.z) * RadToDeg;
        float difference = targetYaw - yaw;
        while (difference > 180.0f) difference -= 360.0f;
        while (difference < -180.0f) difference += 360.0f;
        yaw += difference * std::min(1.0f, deltaTime * (state == State::Dash ? 10.0f : 3.0f));
    }
    const float targetPitch = -std::clamp(moveDirection.y, -1.0f, 1.0f) * 30.0f
        * std::clamp(speed / SwimSpeed, 0.0f, 1.0f);
    bodyPitch += (targetPitch - bodyPitch) * std::min(1.0f, deltaTime * 4.0f);
    finPhase += deltaTime * (state == State::Dash ? 22.0f : 4.0f + thrust * 4.0f);

    soundTimer -= deltaTime;
    if (soundTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::NautilusAmbient);
        soundTimer = randomRange(6.0f, 16.0f);
    }
}

void Nautilus::draw(GLuint shaderProgram) const {
    const SkinModel* model = NautilusModel::get();
    if (model == nullptr) return;

    std::array<float, NautilusModel::PartCount> angles{};
    // The skirt ripples while it swims.
    angles[NautilusModel::Skirt] = std::sin(finPhase) * (state == State::Dash ? 14.0f : 6.0f);

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // The baby uses the adult skin at half size for now.
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                nullptr, nullptr, bodyPitch, Vec3{0.0f, 0.45f * scale, 0.0f},
                Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

# ------------------------------------------------------------ patch fragments

SOUND_ENUM = '''    NautilusAmbient,
    NautilusAmbientLand,
    NautilusSwim,
    NautilusDash,
    NautilusDashLand,
    NautilusDashReady,
    NautilusDashReadyLand,
    NautilusHurt,
    NautilusHurtLand,
    NautilusDeath,
    NautilusDeathLand,
'''

SOUND_GAIN = '''    case MobSound::NautilusAmbient: return 0.7f;
    case MobSound::NautilusAmbientLand: return 0.7f;
    case MobSound::NautilusSwim: return 0.6f;
    case MobSound::NautilusDash: return 0.9f;
    case MobSound::NautilusDashLand: return 0.9f;
    case MobSound::NautilusDashReady: return 0.8f;
    case MobSound::NautilusDashReadyLand: return 0.8f;
    case MobSound::NautilusHurt: return 1.0f;
    case MobSound::NautilusHurtLand: return 1.0f;
    case MobSound::NautilusDeath: return 1.0f;
    case MobSound::NautilusDeathLand: return 1.0f;
'''

SOUND_SOURCES = '''        {MobSound::NautilusAmbient, "entities/nautilus", numberedNames("ambient", 8)},
        {MobSound::NautilusAmbientLand, "entities/nautilus", numberedNames("ambient_land", 7)},
        {MobSound::NautilusSwim, "entities/nautilus", numberedNames("swim", 9)},
        {MobSound::NautilusDash, "entities/nautilus", numberedNames("dash", 4)},
        {MobSound::NautilusDashLand, "entities/nautilus", numberedNames("dash_land", 4)},
        {MobSound::NautilusDashReady, "entities/nautilus", numberedNames("dash_ready", 3)},
        {MobSound::NautilusDashReadyLand, "entities/nautilus", numberedNames("dash_ready_land", 4)},
        {MobSound::NautilusHurt, "entities/nautilus", numberedNames("hurt", 4)},
        {MobSound::NautilusHurtLand, "entities/nautilus", numberedNames("hurt_land", 4)},
        {MobSound::NautilusDeath, "entities/nautilus", {"death.ogg"}},
        {MobSound::NautilusDeathLand, "entities/nautilus", {"death_land.ogg"}},
'''

DASH_HIT = r'''        // NAUTILUS: a dashing nautilus that touches the player hurts (3) and pushes them.
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() == MobType::Nautilus
                && static_cast<Nautilus*>(entity.get())->attackPlayer(player.position())) {
                const Vec3 dash = static_cast<Nautilus*>(entity.get())->attackDirection();
                player.addImpulse(Vec3{dash.x * 4.0f, 0.0f, dash.z * 4.0f});
                if (shieldBlocks(entity->position)) {
                    soundManager.playGlobalSound(MobSound::ShieldBlock);
                } else if (survival.damage(3.0f, inventory)) {
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
                    survival.addExhaustion(0.1f);
                }
            }
        }
'''

BUBBLES = r'''            // NAUTILUS: bubbles while it dashes and now and then while it swims.
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() != MobType::Nautilus) continue;
                Nautilus* nautilus = static_cast<Nautilus*>(entity.get());
                const int bubbles = nautilus->takeBubbles();
                const Vec3 origin = nautilus->bubbleOrigin();
                for (int i = 0; i < bubbles; ++i) {
                    ambientParticles.spawn(AmbientParticleKind::Bubble,
                        Vec3{origin.x + (unit() - 0.5f) * 0.6f,
                             origin.y + (unit() - 0.5f) * 0.5f,
                             origin.z + (unit() - 0.5f) * 0.6f},
                        Vec3{(unit() - 0.5f) * 0.3f, 0.5f + unit() * 0.5f,
                             (unit() - 0.5f) * 0.3f},
                        1.0f, 1.0f, 1.0f, 0.06f + unit() * 0.07f, 1.5f + unit() * 1.5f);
                }
            }
'''

DEBUG_KEY = r'''        static bool spawnNautilusKeyWasDown = false;
        const bool spawnNautilusKeyDown = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS;
        if (spawnNautilusKeyDown && !spawnNautilusKeyWasDown
            && !inventoryOpen && !craftingOpen) {
            // The nautilus appears 2.5 blocks in front of the player (it needs water).
            const Vec3 f = camera.forward();
            const float length = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = length > 0.001f ? f.x / length : 1.0f;
            const float fz = length > 0.001f ? f.z / length : 0.0f;
            const Vec3 feet = player.position();
            const bool babyNautilus = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
            entityManager.spawn(std::make_unique<Nautilus>(
                Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyNautilus));
        }
        spawnNautilusKeyWasDown = spawnNautilusKeyDown;
'''

SPAWN_BLOCK = r'''        nautilusSpawnTimer -= deltaTime;
        if (nautilusSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextNautilusSpawnDelay(20.0f, 30.0f);
            nautilusSpawnTimer = nextNautilusSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalNautiluses = 6;
            int nautilusCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Nautilus) ++nautilusCount;
            }
            const auto isOceanBiome = [](BiomeType biome) {
                return biome == BiomeType::Ocean || biome == BiomeType::ColdOcean
                    || biome == BiomeType::LukewarmOcean || biome == BiomeType::WarmOcean
                    || biome == BiomeType::DeepOcean || biome == BiomeType::DeepColdOcean
                    || biome == BiomeType::DeepLukewarmOcean || biome == BiomeType::FrozenOcean
                    || biome == BiomeType::DeepFrozenOcean;
            };
            if (nautilusCount < MaximumNaturalNautiluses) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 36.0f);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 3);
                std::uniform_int_distribution<int> depthDistribution(3, 12);
                const Vec3 playerPosition = player.position();

                for (int attempt = 0; attempt < 28 && nautilusCount < MaximumNaturalNautiluses;
                     ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ)) continue;
                    if (!isOceanBiome(world.biomeAtWorld(centerX, centerZ))) continue;

                    const int groupSize = std::min(
                        groupSizeDistribution(naturalMobSpawnRandom),
                        MaximumNaturalNautiluses - nautilusCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        for (int memberAttempt = 0; memberAttempt < 4; ++memberAttempt) {
                            const int x = centerX
                                + groupOffsetDistribution(naturalMobSpawnRandom);
                            const int z = centerZ
                                + groupOffsetDistribution(naturalMobSpawnRandom);
                            if (!world.isChunkLoadedAt(x, z)) continue;
                            if (!isOceanBiome(world.biomeAtWorld(x, z))) continue;
                            const int surface = world.terrainHeightAt(x, z);
                            const int y = surface + depthDistribution(naturalMobSpawnRandom);

                            bool filledWithWater = true;
                            for (int blockY = y; blockY < y + 2; ++blockY) {
                                Block block = Block::Air;
                                if (!world.tryGetBlockAtWorld(x, blockY, z, block)
                                    || !isWaterBlock(block)) {
                                    filledWithWater = false;
                                    break;
                                }
                            }
                            if (!filledWithWater) continue;

                            const bool baby = std::bernoulli_distribution(0.10)(
                                naturalMobSpawnRandom);
                            entityManager.spawn(std::make_unique<Nautilus>(
                                Vec3{static_cast<float>(x) + 0.5f,
                                     static_cast<float>(y) + 0.1f,
                                     static_cast<float>(z) + 0.5f}, baby));
                            ++nautilusCount;
                            ++spawnedGroup;
                            break;
                        }
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

RABBIT_INIT = r'    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\n";' + '\n'
NAUTILUS_INIT = (r'    if (!NautilusModel::initialize()) std::cerr << "Nautilus model unavailable\n";'
                 + '\n')

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('entity', '    Unknown\n};\n', lambda a: '    Nautilus,\n' + a),
    ('sound_h', '    Count\n};\n', lambda a: SOUND_ENUM + a),
    ('sound_cpp', '    case MobSound::RabbitStep: return 0.25f;\n', lambda a: a + SOUND_GAIN),
    ('sound_cpp',
     '        {MobSound::RabbitStep, "entities/rabbit", numberedNames("hop", 4)},\n',
     lambda a: a + SOUND_SOURCES),
    ('main', '#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/nautilus/Nautilus.hpp"\n'
                   '#include "entities/mobs/passive/nautilus/NautilusModel.hpp"\n'),
    ('main', RABBIT_INIT, lambda a: a + NAUTILUS_INIT),
    ('main', '    float squidSpawnTimer = 14.0f;\n',
     lambda a: a + '    float nautilusSpawnTimer = 20.0f;\n'),
    ('main', '        squidSpawnTimer -= deltaTime;\n', lambda a: SPAWN_BLOCK + a),
    ('main',
     '        // LLAMA_SPIT: hurt llamas spit at the player; a spit that reaches the player hurts.\n',
     lambda a: DASH_HIT + a),
    ('main', '            ambientParticles.update(deltaTime, isWaterAt, isSolidAt);\n',
     lambda a: BUBBLES + a),
    ('main', '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n',
     lambda a: a + DEBUG_KEY),
    ('main', '    RabbitModel::shutdown();\n', lambda a: a + '    NautilusModel::shutdown();\n'),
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
    nautilus_dir = pig_matches[0].parent.parent / 'nautilus'

    new_files = {
        nautilus_dir / 'Nautilus.hpp': NAUTILUS_HPP,
        nautilus_dir / 'Nautilus.cpp': NAUTILUS_CPP,
        nautilus_dir / 'NautilusModel.hpp': MODEL_HPP,
        nautilus_dir / 'NautilusModel.cpp': MODEL_CPP,
    }
    for path in new_files:
        if path.exists():
            sys.exit('%s already exists; nothing changed.' % path)

    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    for key in ('sound_h', 'main'):
        if 'MobSound::NautilusAmbient' in texts[key] or 'NautilusModel' in texts[key]:
            sys.exit('%s already mentions the nautilus; nothing changed.' % paths[key])
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')
    nautilus_dir.mkdir(parents=True, exist_ok=True)
    for path, content in new_files.items():
        path.write_text(content, encoding='utf-8')

    print('Patched:', *paths.values())
    print('Created:', *new_files)
    print('Re-run CMake so the new files are picked up, then build:')
    print('    cmake -S . -B build && cmake --build build -j')
    print('In game: stand in water and press V for a nautilus in front of you '
          '(Left Shift = baby). Hit it and it will dash at you.')


if __name__ == '__main__':
    main()
