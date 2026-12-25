#!/usr/bin/env python3
"""apply_turtle.py  (TURTLE)

Adds the sea turtle (phase 1; the eggs come later):
  * vanilla model (128x64 skin) with the land "shamble" and the swimming flipper animation
  * walks slowly on the beach, swims in the sea, hops up 1-block steps, flees when hurt
  * follows a player who holds seagrass; seagrass on a baby makes it grow up 10% faster
  * sounds idle / hurt / death / walk, 0-2 seagrass drop (adults), natural spawning on sand
    beaches (groups of 2-5, 5% babies) and the 0 test key (Left Shift: baby)

Run from the project root (the folder that holds src/ and assets/):
    python3 apply_turtle.py

Every file that is changed first gets a copy named <file>.before_turtle.
Nothing is written unless ALL the anchors are found. Running it twice is safe.
Works with or without apply_dolphin.py applied before it.

NOT done yet (needs files from the project, see the notes in Turtle.cpp):
  * the turtle scute that a baby drops when it grows up (CraftItem::TurtleScute does not exist)
  * baby model/texture: the baby uses the adult model scaled to 0.3 (turtle_baby.png is 16x16
    and belongs to a different model), sounds of the swim/ baby/ egg/ sub folders
"""
import os
import shutil
import sys

ROOT = os.getcwd()

# ----------------------------------------------------------------------------------------
# New files
# ----------------------------------------------------------------------------------------

TURTLE_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

// TURTLE: vanilla sea turtle model (128x64 skin).
namespace TurtleModel {

enum Part {
    Head, Shell, Belly, RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();

}
'''

TURTLE_MODEL_CPP = r'''#include "entities/mobs/passive/turtle/TurtleModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft model coordinates (y down, faces -Z) -> this engine (y up, faces +Z):
// y' = 24 - y, z' = -z. (px, py, pz) is the ABSOLUTE pivot, the box is relative to it.
// An X rotation keeps its sign (same as the pig body).
ModelPart mcPart(float px, float py, float pz, float x, float y, float z,
                 float w, float h, float d, int u, int v, int parent = -1) {
    ModelPart part{};
    part.pivot = Vec3{px, 24.0f - py, -pz};
    part.boxMin = Vec3{x, -(y + h), -(z + d)};
    part.boxMax = Vec3{x + w, -y, -z};
    part.u = u;
    part.v = v;
    part.parent = parent;
    return part;
}

std::vector<ModelPart> turtleParts() {
    std::vector<ModelPart> parts(TurtleModel::PartCount);
    using namespace TurtleModel;
    parts[Head] = mcPart(0, 19, -10, -3, -1, -3, 6, 5, 6, 3, 0);
    // The shell and the belly are two boxes of the same "body" part (pivot (0,11,-10),
    // rotated 90 degrees around X by the draw code).
    parts[Shell] = mcPart(0, 11, -10, -9.5f, 3, -10, 19, 20, 6, 7, 37);
    parts[Belly] = mcPart(0, 11, -10, -5.5f, 3, -13, 11, 18, 3, 31, 1);
    parts[RightHindLeg] = mcPart(-3.5f, 22, 11, -2, 0, 0, 4, 1, 10, 1, 23);
    parts[LeftHindLeg] = mcPart(3.5f, 22, 11, -2, 0, 0, 4, 1, 10, 1, 12);
    parts[RightFrontLeg] = mcPart(-5, 21, -4, -13, 0, -2, 13, 1, 5, 27, 30);
    parts[LeftFrontLeg] = mcPart(5, 21, -4, 0, 0, -2, 13, 1, 5, 27, 24);
    return parts;
}

}

namespace TurtleModel {

bool initialize() {
    shutdown();
    model = std::make_unique<SkinModel>(
        "assets/textures/entity/turtle/turtle.png", turtleParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load turtle skin 'assets/textures/entity/turtle/turtle.png'\n";
        model.reset();
    }
    return model != nullptr;
}

void shutdown() { model.reset(); }

const SkinModel* get() { return model.get(); }

}
'''

TURTLE_HPP = r'''#pragma once

#include "entities/core/Entity.hpp"

// TURTLE: slow on the beach, fast in the sea. Like Fish, Squid and Dolphin it is a plain Entity
// that moves itself (the Mob framework only walks on dry ground).
class Turtle : public Entity {
public:
    explicit Turtle(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Turtle; }

    // main tells every turtle each frame whether the player holds seagrass (they follow it).
    void setPlayerHoldsSeagrass(bool holds) { playerHoldsSeagrass = holds; }
    // Seagrass on a baby: it grows up faster. Returns true when it was accepted.
    bool tryFeedSeagrass();

private:
    void chooseHeading(const World& world);
    bool findWaterDirection(const World& world, Vec3& direction) const;
    void onGrownUp();

    Vec3 heading{0.0f, 0.0f, 1.0f};   // wanted direction (unit vector)
    bool wantsToMove{false};
    bool inWater{false};
    bool playerHoldsSeagrass{false};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float stepTimer{0.0f};
    float panicTimer{0.0f};
    float hopTimer{0.0f};
    float limbPhase{0.0f};
    float limbAmount{0.0f};
    float pitchDegrees{0.0f};   // + = nose down
};
'''

TURTLE_CPP = r'''#include "entities/mobs/passive/turtle/Turtle.hpp"

#include "World.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/passive/turtle/TurtleModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

// TURTLE_SCUTE: a baby that grows up drops one turtle scute in vanilla. The item itself
// (CraftItem::TurtleScute with assets/textures/items/turtle_scute.png) is not registered in
// the project yet. After adding it, set this to 1.
#define TURTLE_SCUTE_ITEM 0

namespace {

constexpr float Pi = 3.14159265f;
constexpr float RadToDeg = 57.29577951f;
constexpr float Gravity = 24.0f;             // same as EntityPhysics
constexpr float LandSpeed = 0.7f;            // blocks per second on the beach (slow)
constexpr float SwimSpeed = 1.6f;            // blocks per second in the sea (fast)
constexpr float FleeLandSpeed = 1.6f;
constexpr float FleeSwimSpeed = 3.0f;
constexpr float SinkSpeed = 0.3f;            // turtles are not buoyant
constexpr float HopSpeed = 7.5f;             // up a 1-block step
constexpr float MaxHealth = 30.0f;
constexpr float BabyGrowthSeconds = 1200.0f; // vanilla: one Minecraft day
constexpr float BabyScale = 0.3f;            // vanilla baby hitbox 0.36 x 0.12
constexpr float SeagrassGrowthBoost = 120.0f;   // 10% of the growth time

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool waterAt(const World& world, int x, int y, int z) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block);
}

bool submergedAt(const World& world, Vec3 position, float height) {
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    return waterAt(world, x, static_cast<int>(std::floor(position.y + 0.08f)), z)
        && waterAt(world, x, static_cast<int>(std::floor(position.y + height * 0.85f)), z);
}

void normalise(Vec3& v) {
    const float length = std::sqrt(v.x * v.x + v.y * v.y + v.z * v.z);
    if (length < 1.0e-5f) {
        v = Vec3{0.0f, 0.0f, 1.0f};
        return;
    }
    v.x /= length;
    v.y /= length;
    v.z /= length;
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

}

Turtle::Turtle(Vec3 feetPosition, bool baby)
    : Entity(feetPosition, 1.2f, 0.4f, MaxHealth),
      directionTimer(randomRange(0.5f, 3.0f)),
      soundTimer(randomRange(6.0f, 16.0f)) {
    if (baby) startAsBaby(BabyGrowthSeconds, BabyScale);
    yaw = randomRange(-180.0f, 180.0f);
    const float angle = yaw / RadToDeg;
    heading = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Turtle::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::TurtleDeath : MobSound::TurtleHurt);
    if (died) {
        // Vanilla: 0-2 seagrass (adults only, a baby drops nothing).
        if (!isBaby()) {
            const int count = static_cast<int>(randomRange(0.0f, 3.0f));
            if (count > 0) {
                pendingDrops.push_back({Block::Seagrass, std::min(count, 2), ToolType::None, 0,
                                        CraftItem::None});
            }
        }
        return;
    }
    panicTimer = 6.0f;
    directionTimer = 6.0f;
    wantsToMove = true;
    const float length = std::sqrt(knockback.x * knockback.x + knockback.z * knockback.z);
    if (length > 0.001f) {   // run away from the attacker
        heading = Vec3{knockback.x / length, inWater ? -0.1f : 0.0f, knockback.z / length};
        normalise(heading);
    }
}

bool Turtle::tryFeedSeagrass() {
    if (!isBaby() || dying || dead) return false;
    advanceGrowth(SeagrassGrowthBoost);
    heartBurst = 3;
    return true;
}

void Turtle::onGrownUp() {
#if TURTLE_SCUTE_ITEM
    pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::TurtleScute});
#endif
}

// Looks for water within 12 blocks (16 directions, 4 distances). Used so that a turtle on the
// beach sometimes heads back to the sea.
bool Turtle::findWaterDirection(const World& world, Vec3& direction) const {
    const int footY = static_cast<int>(std::floor(position.y + 0.1f));
    const int firstDirection = static_cast<int>(randomRange(0.0f, 16.0f));
    for (const float radius : {3.0f, 6.0f, 9.0f, 12.0f}) {
        for (int k = 0; k < 16; ++k) {
            const float angle = static_cast<float>((k + firstDirection) % 16) * (Pi / 8.0f);
            const float sx = std::sin(angle);
            const float sz = std::cos(angle);
            const int x = static_cast<int>(std::floor(position.x + sx * radius));
            const int z = static_cast<int>(std::floor(position.z + sz * radius));
            for (int y = footY; y >= footY - 2; --y) {
                if (waterAt(world, x, y, z)) {
                    direction = Vec3{sx, 0.0f, sz};
                    return true;
                }
            }
        }
    }
    return false;
}

void Turtle::chooseHeading(const World& world) {
    directionTimer = randomRange(3.0f, 8.0f);
    if (inWater) {
        const float angle = randomRange(-Pi, Pi);
        heading = Vec3{std::sin(angle), randomRange(-0.25f, 0.1f), std::cos(angle)};
        normalise(heading);
        wantsToMove = randomRange(0.0f, 1.0f) < 0.85f;
        return;
    }
    if (randomRange(0.0f, 1.0f) < 0.3f) {   // stand still for a while
        wantsToMove = false;
        directionTimer = randomRange(2.0f, 6.0f);
        return;
    }
    wantsToMove = true;
    Vec3 towardsWater{0.0f, 0.0f, 1.0f};
    if (randomRange(0.0f, 1.0f) < 0.45f && findWaterDirection(world, towardsWater)) {
        heading = towardsWater;
        return;
    }
    const float angle = randomRange(-Pi, Pi);
    heading = Vec3{std::sin(angle), 0.0f, std::cos(angle)};
}

void Turtle::update(World& world, Vec3 playerPosition, float deltaTime) {
    const float dt = std::min(deltaTime, 0.1f);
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

    const bool wasBaby = isBaby();
    advanceGrowth(dt);
    if (wasBaby && !isBaby()) onGrownUp();

    inWater = submergedAt(world, position, height);
    panicTimer = std::max(0.0f, panicTimer - dt);
    hopTimer = std::max(0.0f, hopTimer - dt);
    directionTimer -= dt;

    // Following a player with seagrass (not while fleeing).
    const float toPlayerX = playerPosition.x - position.x;
    const float toPlayerZ = playerPosition.z - position.z;
    const float playerDistanceSquared = toPlayerX * toPlayerX + toPlayerZ * toPlayerZ;
    if (panicTimer <= 0.0f && playerHoldsSeagrass && playerDistanceSquared < 12.0f * 12.0f) {
        if (playerDistanceSquared > 2.0f * 2.0f) {
            const float dy = inWater
                ? std::clamp(playerPosition.y + 0.3f - position.y, -2.0f, 2.0f) * 0.4f : 0.0f;
            heading = Vec3{toPlayerX, dy, toPlayerZ};
            normalise(heading);
            wantsToMove = true;
        } else {
            wantsToMove = false;
        }
        directionTimer = 0.0f;   // choose a new heading as soon as the seagrass is gone
    } else if (directionTimer <= 0.0f) {
        chooseHeading(world);
    }

    const bool fleeing = panicTimer > 0.0f;
    if (inWater) {
        const float speed = wantsToMove ? (fleeing ? FleeSwimSpeed : SwimSpeed) : 0.0f;
        Vec3 want = heading;
        // Do not breach the surface: the turtle only swims up while there is water above it.
        const int x = static_cast<int>(std::floor(position.x));
        const int z = static_cast<int>(std::floor(position.z));
        if (!waterAt(world, x, static_cast<int>(std::floor(position.y + height + 0.2f)), z)) {
            want.y = std::min(want.y, -0.05f);
        }
        const float blend = std::min(1.0f, dt * 3.0f);
        velocity.x += (want.x * speed - velocity.x) * blend;
        velocity.z += (want.z * speed - velocity.z) * blend;
        if (hopTimer <= 0.0f) {
            // EntityPhysics adds gravity every frame: cancel it so the turtle sinks slowly
            // and at the same speed whatever the frame rate.
            velocity.y = want.y * speed - SinkSpeed + Gravity * deltaTime;
        }
        if (collidedHorizontally && grounded && wantsToMove && hopTimer <= 0.0f) {
            velocity.y = HopSpeed;   // up the slope of the beach
            hopTimer = 0.4f;
        }
    } else {
        const float speed = wantsToMove ? (fleeing ? FleeLandSpeed : LandSpeed) : 0.0f;
        const float blend = std::min(1.0f, dt * 6.0f);
        velocity.x += (heading.x * speed - velocity.x) * blend;
        velocity.z += (heading.z * speed - velocity.z) * blend;
        if (collidedHorizontally && grounded && wantsToMove) velocity.y = HopSpeed;
    }
    EntityPhysics::step(world, *this, deltaTime);

    const float horizontalSpeed = std::sqrt(velocity.x * velocity.x + velocity.z * velocity.z);
    if (horizontalSpeed > 0.05f) {
        const float targetYaw = std::atan2(velocity.x, velocity.z) * RadToDeg;
        const float rate = (inWater ? 140.0f : 90.0f) * dt;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw), -rate, rate));
    }
    const float targetPitch = inWater ? std::clamp(-velocity.y * 14.0f, -35.0f, 35.0f) : 0.0f;
    pitchDegrees += (targetPitch - pitchDegrees) * std::min(1.0f, dt * 5.0f);

    const float targetAmount = inWater ? (wantsToMove ? 1.0f : 0.25f)
                                       : std::min(1.0f, horizontalSpeed / LandSpeed);
    limbAmount += (targetAmount - limbAmount) * std::min(1.0f, dt * 8.0f);
    limbPhase += (inWater ? 5.0f : horizontalSpeed * 7.0f) * dt;

    if (!inWater && grounded && horizontalSpeed > 0.15f) {
        stepTimer -= dt;
        if (stepTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::TurtleWalk);
            stepTimer = isBaby() ? 0.35f : 0.55f;
        }
    }
    soundTimer -= dt;
    if (soundTimer <= 0.0f) {
        if (!inWater && !isBaby()) pendingSounds.push_back(MobSound::TurtleIdle);
        soundTimer = randomRange(10.0f, 25.0f);
    }
}

void Turtle::draw(GLuint shaderProgram) const {
    const SkinModel* model = TurtleModel::get();
    if (model == nullptr) return;

    std::array<float, TurtleModel::PartCount> angles{};
    std::array<float, TurtleModel::PartCount> partYaw{};
    std::array<float, TurtleModel::PartCount> partRoll{};
    angles[TurtleModel::Shell] = 90.0f;
    angles[TurtleModel::Belly] = 90.0f;

    // Minecraft TurtleModel.setupAnim (angles converted to degrees). In the water the hind
    // legs paddle and the front flippers flap; on land the legs sweep sideways instead.
    const float amount = dying ? 0.0f : limbAmount;
    const float a = std::cos(limbPhase);
    const float b = std::cos(limbPhase + Pi);
    if (inWater || !grounded) {
        angles[TurtleModel::RightHindLeg] = a * 28.6f * amount;
        angles[TurtleModel::LeftHindLeg] = b * 28.6f * amount;
        partRoll[TurtleModel::RightFrontLeg] = b * 35.0f * amount;
        partRoll[TurtleModel::LeftFrontLeg] = a * 35.0f * amount;
    } else {
        partYaw[TurtleModel::RightFrontLeg] = b * 40.0f * amount;
        partYaw[TurtleModel::LeftFrontLeg] = a * 40.0f * amount;
        partYaw[TurtleModel::RightHindLeg] = b * 15.0f * amount;
        partYaw[TurtleModel::LeftHindLeg] = a * 15.0f * amount;
    }

    const float progress = deathProgress();
    const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    const float scale = modelScale();
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                partYaw.data(), partRoll.data(), dying ? 0.0f : pitchDegrees,
                Vec3{0.0f, 0.2f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f}, Vec3{scale, scale, scale});
}
'''

NEW_FILES = {
    "src/entities/mobs/passive/turtle/TurtleModel.hpp": TURTLE_MODEL_HPP,
    "src/entities/mobs/passive/turtle/TurtleModel.cpp": TURTLE_MODEL_CPP,
    "src/entities/mobs/passive/turtle/Turtle.hpp": TURTLE_HPP,
    "src/entities/mobs/passive/turtle/Turtle.cpp": TURTLE_CPP,
}

# ----------------------------------------------------------------------------------------
# main.cpp blocks
# ----------------------------------------------------------------------------------------

MAIN_SPAWN_BLOCK = r'''        // TURTLE: groups of 2-5 turtles on sand beaches (sand with the sea close by).
        turtleSpawnTimer -= deltaTime;
        if (turtleSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextTurtleSpawnDelay(18.0f, 30.0f);
            turtleSpawnTimer = nextTurtleSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalTurtles = 10;
            int turtleCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Turtle) ++turtleCount;
            }
            // Dry sand with two free blocks above it.
            const auto isBeachSand = [&world](int x, int z, int& surface) {
                surface = world.terrainHeightAt(x, z);
                Block ground = Block::Air;
                Block lower = Block::Air;
                Block upper = Block::Air;
                return world.tryGetBlockAtWorld(x, surface, z, ground)
                    && (ground == Block::Sand || ground == Block::RedSand)
                    && world.tryGetBlockAtWorld(x, surface + 1, z, lower) && lower == Block::Air
                    && world.tryGetBlockAtWorld(x, surface + 2, z, upper) && upper == Block::Air;
            };
            const auto seaNearby = [&world](int x, int z, int surface) {
                for (int dz = -8; dz <= 8; dz += 2) {
                    for (int dx = -8; dx <= 8; dx += 2) {
                        for (int y = surface - 2; y <= surface; ++y) {
                            Block block = Block::Air;
                            if (world.tryGetBlockAtWorld(x + dx, y, z + dz, block)
                                && isWaterBlock(block)) {
                                return true;
                            }
                        }
                    }
                }
                return false;
            };
            if (turtleCount < MaximumNaturalTurtles) {
                std::uniform_real_distribution<float> turtleAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> turtleDistance(14.0f, 36.0f);
                std::uniform_int_distribution<int> turtleOffset(-3, 3);
                std::uniform_int_distribution<int> turtleGroupSize(2, 5);
                const Vec3 turtlePlayer = player.position();
                for (int attempt = 0; attempt < 30 && turtleCount < MaximumNaturalTurtles;
                     ++attempt) {
                    const float angle = turtleAngle(naturalMobSpawnRandom);
                    const float distance = turtleDistance(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        turtlePlayer.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        turtlePlayer.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ)) continue;
                    int centerSurface = 0;
                    if (!isBeachSand(centerX, centerZ, centerSurface)
                        || !seaNearby(centerX, centerZ, centerSurface)) {
                        continue;
                    }
                    const int groupSize = std::min(turtleGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalTurtles - turtleCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + turtleOffset(naturalMobSpawnRandom);
                        const int z = centerZ + turtleOffset(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z)) continue;
                        int surface = 0;
                        if (!isBeachSand(x, z, surface)) continue;
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float cx = entity->position.x - (static_cast<float>(x) + 0.5f);
                            const float cz = entity->position.z - (static_cast<float>(z) + 0.5f);
                            if (cx * cx + cz * cz < 2.25f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded) continue;
                        const bool baby = std::bernoulli_distribution(0.05)(naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Turtle>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f}, baby));
                        ++turtleCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

MAIN_KEY_BLOCK = r'''        // TURTLE: 0 puts a turtle 2.5 blocks in front of the player (Left Shift: baby).
        {
            static bool spawnTurtleKeyWasDown = false;
            const bool spawnTurtleKeyDown = glfwGetKey(window, GLFW_KEY_0) == GLFW_PRESS;
            if (spawnTurtleKeyDown && !spawnTurtleKeyWasDown && !inventoryOpen
                && !craftingOpen) {
                const Vec3 f = camera.forward();
                const float length = std::sqrt(f.x * f.x + f.z * f.z);
                const float fx = length > 0.001f ? f.x / length : 1.0f;
                const float fz = length > 0.001f ? f.z / length : 0.0f;
                const Vec3 feet = player.position();
                const bool babyTurtle = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                entityManager.spawn(std::make_unique<Turtle>(
                    Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f}, babyTurtle));
            }
            spawnTurtleKeyWasDown = spawnTurtleKeyDown;
        }
'''

MAIN_HOLD_BLOCK = r'''        // TURTLE: turtles follow a player who holds seagrass.
        {
            const ItemStack& turtleHeld = inventory.selectedStack();
            const bool holdsSeagrass = !inventoryOpen && !craftingOpen
                && !turtleHeld.isCraftItem() && turtleHeld.count > 0
                && turtleHeld.type == Block::Seagrass;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Turtle) {
                    static_cast<Turtle*>(entity.get())->setPlayerHoldsSeagrass(holdsSeagrass);
                }
            }
        }
'''

MAIN_FEED_BLOCK = r'''        // TURTLE: seagrass on a baby turtle makes it grow up faster.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Turtle && meleeTarget->isBaby()
            && !meleeTarget->dying && !fedWolf) {
            const std::size_t turtleSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& turtleFood = inventory.slot(turtleSlot);
            if (!turtleFood.isCraftItem() && turtleFood.count > 0
                && turtleFood.type == Block::Seagrass
                && static_cast<Turtle*>(meleeTarget)->tryFeedSeagrass()
                && inventory.remove(turtleSlot, 1)) {
                fedWolf = true;   // the click is used up (no placing the seagrass)
                shearedSheep = true;
            }
        }
'''

NAUTILUS_ANCHOR = ('        // NAUTILUS: a calm nautilus follows a player holding a fish; the rider '
                   'steers.\n')
BREEDING_ANCHOR = ('        // BREEDING: the right food on an animal puts an adult in love '
                   '(a baby grows faster).\n')
SLIME_ANCHOR = ('        // SLIME_FROG: quick previews, the mob appears 2.5 blocks in front of '
                'the player.\n')
SQUID_INCLUDE = '#include "entities/mobs/passive/squid/SquidModel.hpp"'
SQUID_INIT = '    if (!SquidModel::initialize()) std::cerr << "Squid model unavailable\\n";'
SQUID_SHUTDOWN = '    SquidModel::shutdown();'
SQUID_TIMER = '    float squidSpawnTimer = 14.0f;'
CAMEL_ANCHOR = '        camelSpawnTimer -= deltaTime;'

# ----------------------------------------------------------------------------------------
# Patches of existing files: (path, anchor that must appear exactly once, replacement)
# ----------------------------------------------------------------------------------------

PATCHES = [
    ("src/entities/core/Entity.hpp",
     "    Arrow,",
     "    Arrow,\n    Turtle,   // TURTLE"),

    ("src/MobSound.hpp",
     "    BowHit,",
     "    BowHit,\n"
     "    TurtleIdle,   // TURTLE\n"
     "    TurtleHurt,\n"
     "    TurtleDeath,\n"
     "    TurtleWalk,"),

    ("src/SoundManager.cpp",
     "    case MobSound::BowHit: return 0.8f;",
     "    case MobSound::BowHit: return 0.8f;\n"
     "    case MobSound::TurtleIdle: return 0.7f;   // TURTLE\n"
     "    case MobSound::TurtleHurt: return 0.9f;\n"
     "    case MobSound::TurtleDeath: return 0.9f;\n"
     "    case MobSound::TurtleWalk: return 0.5f;"),

    ("src/SoundManager.cpp",
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},',
     '        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},\n'
     '        {MobSound::TurtleIdle, "entities/turtle", numberedNames("idle", 3)},   // TURTLE\n'
     '        {MobSound::TurtleHurt, "entities/turtle", numberedNames("hurt", 5)},\n'
     '        {MobSound::TurtleDeath, "entities/turtle", numberedNames("death", 3)},\n'
     '        {MobSound::TurtleWalk, "entities/turtle", numberedNames("walk", 5)},'),

    ("src/main.cpp",
     SQUID_INCLUDE,
     SQUID_INCLUDE + '\n'
     '#include "entities/mobs/passive/turtle/Turtle.hpp"   // TURTLE\n'
     '#include "entities/mobs/passive/turtle/TurtleModel.hpp"'),

    ("src/main.cpp",
     SQUID_INIT,
     SQUID_INIT + '\n'
     '    if (!TurtleModel::initialize()) std::cerr << "Turtle model unavailable\\n";   // TURTLE'),

    ("src/main.cpp",
     SQUID_SHUTDOWN,
     SQUID_SHUTDOWN + '\n    TurtleModel::shutdown();   // TURTLE'),

    ("src/main.cpp",
     SQUID_TIMER,
     SQUID_TIMER + '\n    float turtleSpawnTimer = 12.0f;   // TURTLE'),

    ("src/main.cpp",
     CAMEL_ANCHOR,
     MAIN_SPAWN_BLOCK + CAMEL_ANCHOR),

    ("src/main.cpp",
     NAUTILUS_ANCHOR,
     MAIN_HOLD_BLOCK + NAUTILUS_ANCHOR),

    ("src/main.cpp",
     BREEDING_ANCHOR,
     MAIN_FEED_BLOCK + BREEDING_ANCHOR),

    ("src/main.cpp",
     SLIME_ANCHOR,
     MAIN_KEY_BLOCK + SLIME_ANCHOR),
]

# ----------------------------------------------------------------------------------------


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1

    for asset in ("assets/textures/entity/turtle/turtle.png",
                  "assets/audio/entities/turtle/idle1.ogg",
                  "assets/audio/entities/turtle/hurt1.ogg",
                  "assets/audio/entities/turtle/death1.ogg",
                  "assets/audio/entities/turtle/walk1.ogg"):
        if not os.path.exists(os.path.join(ROOT, asset)):
            print("warning: missing asset " + asset)

    # 1. Validate every patch before touching anything.
    texts = {}
    errors = []
    for path, old, new in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text:
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    # 2. Backups + writes.
    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_turtle"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)

    for path, content in NEW_FILES.items():
        full = os.path.join(ROOT, path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        if os.path.exists(full) and read(full) != content:
            backup = full + ".before_turtle"
            if not os.path.exists(backup):
                shutil.copy2(full, backup)
        write(full, content)
        changed.append(path)

    print("Turtle applied. Files written:")
    for path in changed:
        print("  " + path)
    print("\nNext: build (CMake re-globs src/entities on its own), then press 0 while "
          "looking at the ground or the sea (Left Shift + 0 = baby).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
