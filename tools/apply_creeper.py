#!/usr/bin/env python3
"""
apply_creeper.py - adds the Creeper mob.

Run it from the project root (the folder that contains src/), AFTER the spider
patches (it needs the SkinModel changes of apply_spider_climb.py):

    python3 apply_creeper.py            # apply
    python3 apply_creeper.py --revert   # undo everything

What you get
  * Creeper model (vanilla proportions, skin 64x32) with the diagonal 4-leg walk.
  * AI: wanders, chases the player; within 3 blocks (and in sight) it stops and
    the fuse burns for 1.5 s: it hisses, swells (wider and taller, wobbling) and
    flashes white. If the player gets away (more than 7 blocks, or out of sight)
    the fuse goes back down. When it reaches the end the creeper explodes.
  * Explosion (src/Explosion.cpp): power 3 like vanilla. It hurts the player
    (vanilla damage formula, less behind walls, armour counts), throws the player
    and nearby mobs away, and blows a crater of about 4 blocks. Chests and
    furnaces are NOT destroyed (their contents would be lost). Some of the
    destroyed blocks drop as items.
  * Sounds: say1-4 are the hurt sounds (a random one each hit), death.ogg, plus
    fuse.ogg and explode.ogg (the script looks for them under assets/audio and
    copies them to assets/audio/mobs/creeper/ if they are not there yet).
  * Natural spawn at night (max 3), and key N spawns one where you look.
  * Killing a creeper gives 5 experience like a zombie.
  * Player::addImpulse() so that explosions can push the player.

NOT included yet: gunpowder (it needs a new item and icon).

Nothing is written unless EVERY check matches. Originals go to .creeper_backup/.
"""
import pathlib
import re
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
BACKUP = ROOT / ".creeper_backup"
MANIFEST = BACKUP / "created.txt"
CREEPER_DIR = SRC / "entities" / "mobs" / "hostile" / "creeper"
AUDIO_DIR = ROOT / "assets" / "audio"
CREEPER_AUDIO = AUDIO_DIR / "mobs" / "creeper"

PATCHED = {
    "Entity.hpp": SRC / "entities" / "core" / "Entity.hpp",
    "MobSound.hpp": SRC / "MobSound.hpp",
    "SoundManager.cpp": SRC / "SoundManager.cpp",
    "Player.hpp": SRC / "Player.hpp",
    "Player.cpp": SRC / "Player.cpp",
    "SkinModel.hpp": SRC / "entities" / "render" / "SkinModel.hpp",
    "SkinModel.cpp": SRC / "entities" / "render" / "SkinModel.cpp",
    "main.cpp": SRC / "main.cpp",
}
CMAKE = ROOT / "CMakeLists.txt"


class PatchError(Exception):
    pass


def sub(text, old, new, name):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"{name}: expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


# =========================================================================
# New files
# =========================================================================
CREEPER_MODEL_HPP = r'''#pragma once

#include "entities/render/SkinModel.hpp"

namespace CreeperModel {

enum Part : std::size_t {
    Head,
    Body,
    FrontRightLeg,
    FrontLeftLeg,
    BackRightLeg,
    BackLeftLeg,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get();

}
'''

CREEPER_MODEL_CPP = r'''#include "entities/mobs/hostile/creeper/CreeperModel.hpp"

#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// Vanilla creeper (skin 64x32). Everything is in pixels, +Z is forward, -X is its right.
//   legs 0..6   body 6..18   head 18..26 (pixels above the ground)
ModelPart leg(float x, float z) {
    return {{x, 6.0f, z}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
}

}

namespace CreeperModel {

bool initialize() {
    std::vector<ModelPart> parts(PartCount);
    parts[Head] = {{0.0f, 18.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};
    parts[Body] = {{0.0f, 18.0f, 0.0f}, {-4.0f, -12.0f, -2.0f}, {4.0f, 0.0f, 2.0f}, 16, 16};
    parts[FrontRightLeg] = leg(-2.0f, 4.0f);
    parts[FrontLeftLeg] = leg(2.0f, 4.0f);
    parts[BackRightLeg] = leg(-2.0f, -4.0f);
    parts[BackLeftLeg] = leg(2.0f, -4.0f);

    model = std::make_unique<SkinModel>(
        "assets/textures/entity/creeper/creeper.png", std::move(parts), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the creeper skin\n";
        model.reset();
        return false;
    }
    return true;
}

void shutdown() { model.reset(); }

const SkinModel* get() { return model.get(); }

}
'''

CREEPER_HPP = r'''#pragma once

#include "entities/ai/ChasePlayer.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"

class Creeper : public Entity {
public:
    static constexpr float FuseDuration = 1.5f;  // seconds from the first hiss to the blast

    explicit Creeper(Vec3 feetPosition);

    MobType mobType() const override { return MobType::Creeper; }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // True exactly once, when the fuse has burnt down. The caller then creates the explosion.
    bool takeExplosion();
    Vec3 explosionCenter() const { return {position.x, position.y + 0.9f, position.z}; }

private:
    Wander wander;
    ChasePlayer chase;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float fuseTime{0.0f};
    float lastX{0.0f};
    float lastZ{0.0f};
    bool hasLastPosition{false};
    bool exploded{false};
    bool explosionTaken{false};
};
'''

CREEPER_CPP = r'''#include "entities/mobs/hostile/creeper/Creeper.hpp"

#include "entities/ai/Vision.hpp"
#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/hostile/creeper/CreeperModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.2f;
constexpr float ChaseSpeed = 3.6f;
constexpr float EyeHeight = 1.45f;
constexpr float PlayerEyeHeight = 1.62f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;  // degrees per second

constexpr float IgniteDistance = 3.0f;  // the fuse starts this close (and in sight)
constexpr float KeepDistance = 7.0f;    // farther than this the fuse goes back down

constexpr float StepsPerBlock = 4.5f;     // walk-cycle radians per block walked
constexpr float LegSwingDegrees = 55.0f;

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

Creeper::Creeper(Vec3 feetPosition) : Entity(feetPosition, 0.6f, 1.7f, 20.0f) {
    yaw = randomRange(-180.0f, 180.0f);
}

void Creeper::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CreeperDeath : MobSound::CreeperHurt);
}

bool Creeper::takeExplosion() {
    if (!exploded || explosionTaken || dying || dead) return false;
    explosionTaken = true;
    return true;
}

void Creeper::update(World& world, Vec3 playerPosition, float deltaTime) {
    if (dying) {  // no AI while dying; knockback still slides the body
        fuseTime = 0.0f;
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }
    if (exploded) return;  // waiting for the explosion to be created

    Vec3 direction{0.0f, 0.0f, 0.0f};
    bool wantsJump = false;
    const bool hunting = chase.update(world, position, EyeHeight, playerPosition, deltaTime,
                                      direction, wantsJump);
    if (!hunting) direction = wander.update(deltaTime);

    // ---- fuse ----
    const float toPlayerX = playerPosition.x - position.x;
    const float toPlayerZ = playerPosition.z - position.z;
    const float toPlayerY = (playerPosition.y + 0.9f) - (position.y + 0.85f);
    const float distance = std::sqrt(toPlayerX * toPlayerX + toPlayerY * toPlayerY
                                     + toPlayerZ * toPlayerZ);
    const bool sees = distance <= KeepDistance
        && Vision::canSee(world, Vec3{position.x, position.y + EyeHeight, position.z},
                          Vec3{playerPosition.x, playerPosition.y + PlayerEyeHeight,
                               playerPosition.z});
    // Once lit it keeps burning while the player stays in sight within 7 blocks.
    const bool wantsFuse = sees && (fuseTime > 0.0f || distance <= IgniteDistance);

    const float previousFuse = fuseTime;
    fuseTime = std::clamp(fuseTime + (wantsFuse ? deltaTime : -deltaTime),
                          0.0f, FuseDuration);
    if (previousFuse <= 0.0f && fuseTime > 0.0f) {
        pendingSounds.push_back(MobSound::CreeperFuse);
    }
    if (fuseTime >= FuseDuration) {
        exploded = true;
        return;
    }
    const bool fusing = fuseTime > 0.0f && wantsFuse;
    if (fusing) direction = {0.0f, 0.0f, 0.0f};  // stands still while the fuse burns

    // ---- movement ----
    const float speed = hunting ? ChaseSpeed : WanderSpeed;
    const bool moving = direction.x != 0.0f || direction.z != 0.0f;
    velocity.x = direction.x * speed;
    velocity.z = direction.z * speed;

    Vec3 facing = direction;
    if ((hunting && !moving) || fusing) facing = {toPlayerX, 0.0f, toPlayerZ};
    if (facing.x != 0.0f || facing.z != 0.0f) {
        // The model faces +Z, so yaw = atan2(x, z).
        const float targetYaw = std::atan2(facing.x, facing.z) * 57.29577951f;
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(wrapDegrees(targetYaw - yaw), -maxTurn, maxTurn));
    }

    if (moving && grounded && (wantsJump || collidedHorizontally)) velocity.y = JumpSpeed;

    EntityPhysics::step(world, *this, deltaTime);

    // ---- walk animation follows the distance really walked ----
    float moved = 0.0f;
    if (hasLastPosition) {
        moved = std::min(1.0f, std::hypot(position.x - lastX, position.z - lastZ));
    }
    lastX = position.x;
    lastZ = position.z;
    hasLastPosition = true;
    const bool walking = deltaTime > 0.0f && moved / deltaTime > 0.15f;
    walkBlend += ((walking ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    if (walking) walkPhase += moved * StepsPerBlock;
}

void Creeper::draw(GLuint shaderProgram) const {
    const SkinModel* model = CreeperModel::get();
    if (model == nullptr) return;

    // Diagonal legs move together.
    std::array<float, CreeperModel::PartCount> angles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::cos(walkPhase) * LegSwingDegrees * blend;
    angles[CreeperModel::BackRightLeg] = swing;
    angles[CreeperModel::FrontLeftLeg] = swing;
    angles[CreeperModel::FrontRightLeg] = -swing;
    angles[CreeperModel::BackLeftLeg] = -swing;

    // Swelling like vanilla: wider and a little taller, wobbling, flashing white.
    const float f = dying ? 0.0f : std::min(1.0f, fuseTime / (FuseDuration - 0.1f));
    const float wobble = 1.0f + std::sin(f * 100.0f) * f * 0.01f;
    const float growth = f * f * f * f;
    const float widthScale = (1.0f + growth * 0.4f) * wobble;
    const float heightScale = (1.0f + growth * 0.1f) / wobble;
    const bool whiteFlash = f > 0.0f && static_cast<int>(f * 10.0f) % 2 == 1;

    // Death: fall over sideways quickly, then lie still until removal.
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float redFlash = dying ? 0.3f + 0.7f * (1.0f - progress)
                                 : hurtTimer / Entity::HurtDuration;

    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(),
                whiteFlash ? 1.0f : redFlash, roll,
                nullptr, nullptr,
                0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{widthScale, heightScale, widthScale},
                whiteFlash ? Vec3{1.0f, 1.0f, 1.0f} : Vec3{1.0f, 0.1f, 0.1f});
}
'''

EXPLOSION_HPP = r'''#pragma once

#include "Math.hpp"

#include <random>

class World;
class DroppedItems;
class BlockBreakParticles;
class EntityManager;
class Entity;

struct ExplosionResult {
    float playerDamage{0.0f};                  // before armour
    Vec3 playerImpulse{0.0f, 0.0f, 0.0f};      // x/z = horizontal speed, y = upward speed
};

// An explosion like a creeper's (power 3): hurts and throws away the nearby mobs, destroys
// blocks in a rough sphere (chests and furnaces survive) and marks `source` as dead.
// The damage and push for the PLAYER are returned: the caller applies them.
ExplosionResult createExplosion(World& world, DroppedItems& droppedItems,
                                BlockBreakParticles& particles, EntityManager& entities,
                                Entity* source, Vec3 center, Vec3 playerFeet,
                                std::mt19937& random, float power = 3.0f);
'''

EXPLOSION_CPP = r'''#include "Explosion.hpp"

#include "BlockInteraction.hpp"
#include "Tools.hpp"
#include "World.hpp"
#include "entities/ai/Vision.hpp"
#include "entities/core/EntityManager.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace {

constexpr int MaximumDrops = 30;
constexpr int MaximumParticleBursts = 20;
constexpr float DropChance = 0.3f;
constexpr float CoverExposure = 0.3f;  // damage factor when a wall is in the way

// Containers keep their contents in separate data, so they are never destroyed.
bool isProtected(Block block) {
    return block == Block::Chest || block == Block::Furnace || block == Block::LitFurnace;
}

// Vanilla formula: full damage next to the blast, nothing at 2 * power blocks.
float blastDamage(float distance, float power, float exposure) {
    const float radius = power * 2.0f;
    if (distance >= radius) return 0.0f;
    const float impact = (1.0f - distance / radius) * exposure;
    if (impact <= 0.0f) return 0.0f;
    return (impact * impact + impact) * 0.5f * 7.0f * radius + 1.0f;
}

void dropFor(DroppedItems& items, Block block, Vec3 position) {
    if (isPlantBlock(block)) return;
    if (block == Block::CoalOre || block == Block::DeepslateCoalOre) {
        items.spawnCraftStack(CraftItem::Coal, 1, position);
    } else if (block == Block::IronOre || block == Block::DeepslateIronOre) {
        items.spawnCraftStack(CraftItem::RawIron, 1, position);
    } else if (block == Block::DiamondOre || block == Block::DeepslateDiamondOre) {
        items.spawnCraftStack(CraftItem::Diamond, 1, position);
    } else {
        const Block dropped = block == Block::Stone ? Block::Cobblestone
            : block == Block::DirtPath ? Block::Dirt : block;
        if (Inventory::isValidBlock(dropped)) items.spawn(dropped, position);
    }
}

struct Removed {
    int x;
    int y;
    int z;
    Block block;
};

}

ExplosionResult createExplosion(World& world, DroppedItems& droppedItems,
                                BlockBreakParticles& particles, EntityManager& entities,
                                Entity* source, Vec3 center, Vec3 playerFeet,
                                std::mt19937& random, float power) {
    ExplosionResult result;
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    const float damageRadius = power * 2.0f;

    // ---- 1. who gets hurt (checked BEFORE the blocks disappear, so walls give cover) ----
    const auto exposureTo = [&](Vec3 target) {
        return Vision::canSee(world, center, target) ? 1.0f : CoverExposure;
    };

    {
        const Vec3 body{playerFeet.x, playerFeet.y + 0.9f, playerFeet.z};
        const float dx = body.x - center.x;
        const float dy = body.y - center.y;
        const float dz = body.z - center.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        const float damage = blastDamage(distance, power, exposureTo(body));
        if (damage > 0.0f) {
            const float impact = 1.0f - distance / damageRadius;
            const float horizontal = std::sqrt(dx * dx + dz * dz);
            const float nx = horizontal > 0.001f ? dx / horizontal : 0.0f;
            const float nz = horizontal > 0.001f ? dz / horizontal : 0.0f;
            result.playerDamage = damage;
            result.playerImpulse = {nx * 18.0f * impact, 6.5f * impact, nz * 18.0f * impact};
        }
    }

    for (const auto& entity : entities.entities()) {
        if (entity.get() == source || entity->dying || entity->dead) continue;
        const Vec3 body{entity->position.x, entity->position.y + entity->height * 0.5f,
                        entity->position.z};
        const float dx = body.x - center.x;
        const float dy = body.y - center.y;
        const float dz = body.z - center.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        const float damage = blastDamage(distance, power, exposureTo(body));
        if (damage <= 0.0f) continue;
        const float impact = 1.0f - distance / damageRadius;
        const float horizontal = std::sqrt(dx * dx + dz * dz);
        const float nx = horizontal > 0.001f ? dx / horizontal : 0.0f;
        const float nz = horizontal > 0.001f ? dz / horizontal : 0.0f;
        entity->hurt(damage, {nx * 14.0f * impact, 5.0f * impact, nz * 14.0f * impact});
    }

    // ---- 2. blocks: a rough sphere, ragged at the rim ----
    const float radius = power * 1.3f;
    const int reach = static_cast<int>(std::ceil(radius));
    const int centerX = static_cast<int>(std::floor(center.x));
    const int centerY = static_cast<int>(std::floor(center.y));
    const int centerZ = static_cast<int>(std::floor(center.z));
    std::vector<Removed> removed;
    for (int x = centerX - reach; x <= centerX + reach; ++x) {
        for (int y = centerY - reach; y <= centerY + reach; ++y) {
            if (y < 1 || y >= Chunk::Height) continue;  // never dig through the world floor
            for (int z = centerZ - reach; z <= centerZ + reach; ++z) {
                const float dx = static_cast<float>(x) + 0.5f - center.x;
                const float dy = static_cast<float>(y) + 0.5f - center.y;
                const float dz = static_cast<float>(z) + 0.5f - center.z;
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                if (distance > radius) continue;
                // Always inside 65% of the radius, fewer and fewer blocks toward the rim.
                if (distance > radius * (0.65f + 0.35f * unit(random))) continue;
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, block) || block == Block::Air
                    || isProtected(block)) {
                    continue;
                }
                if (world.setBlockAtWorld(x, y, z, Block::Air)) {
                    removed.push_back({x, y, z, block});
                }
            }
        }
    }

    // Plants cannot hang in the air once the block under them is gone.
    for (const Removed& cell : removed) {
        for (int y = cell.y + 1; y <= cell.y + 2; ++y) {
            Block above = Block::Air;
            if (!world.tryGetBlockAtWorld(cell.x, y, cell.z, above) || !isPlantBlock(above)) {
                break;
            }
            world.setBlockAtWorld(cell.x, y, cell.z, Block::Air);
        }
    }

    int drops = 0;
    const std::size_t burstStride = std::max<std::size_t>(
        1, removed.size() / static_cast<std::size_t>(MaximumParticleBursts));
    for (std::size_t index = 0; index < removed.size(); ++index) {
        const Removed& cell = removed[index];
        if (index % burstStride == 0) {
            particles.spawnBurst(cell.block, {static_cast<float>(cell.x),
                                              static_cast<float>(cell.y),
                                              static_cast<float>(cell.z)});
        }
        if (drops < MaximumDrops && unit(random) < DropChance) {
            dropFor(droppedItems, cell.block, {static_cast<float>(cell.x) + 0.5f,
                                               static_cast<float>(cell.y) + 0.5f,
                                               static_cast<float>(cell.z) + 0.5f});
            ++drops;
        }
    }

    if (source != nullptr) source->dead = true;
    return result;
}
'''

NEW_FILES = {
    CREEPER_DIR / "CreeperModel.hpp": CREEPER_MODEL_HPP,
    CREEPER_DIR / "CreeperModel.cpp": CREEPER_MODEL_CPP,
    CREEPER_DIR / "Creeper.hpp": CREEPER_HPP,
    CREEPER_DIR / "Creeper.cpp": CREEPER_CPP,
    SRC / "Explosion.hpp": EXPLOSION_HPP,
    SRC / "Explosion.cpp": EXPLOSION_CPP,
}

# =========================================================================
# Entity.hpp / MobSound.hpp / SoundManager.cpp
# =========================================================================
ENTITY_OLD = "    Spider,\n    Unknown\n"
ENTITY_NEW = "    Spider,\n    Creeper,\n    Unknown\n"

MOBSOUND_OLD = "    SpiderStep,\n    Count\n"
MOBSOUND_NEW = ("    SpiderStep,\n    CreeperHurt,\n    CreeperDeath,\n    CreeperFuse,\n"
                "    CreeperExplode,\n    Count\n")

SM_GAIN_OLD = "    case MobSound::SpiderStep: return 0.35f;\n    case MobSound::Count: break;\n"
SM_GAIN_NEW = ("    case MobSound::SpiderStep: return 0.35f;\n"
               "    case MobSound::CreeperHurt: return 1.0f;\n"
               "    case MobSound::CreeperDeath: return 1.0f;\n"
               "    case MobSound::CreeperFuse: return 1.0f;\n"
               "    case MobSound::CreeperExplode: return 1.0f;\n"
               "    case MobSound::Count: break;\n")
SM_LOAD_OLD = '        {MobSound::SpiderStep, "mobs/spider", {"step1.ogg", "step2.ogg"}},\n'
SM_LOAD_NEW = SM_LOAD_OLD + '''        {MobSound::CreeperHurt, "mobs/creeper", numberedNames("say", 4)},  // vanilla: say1-4 are the hurt sounds
        {MobSound::CreeperDeath, "mobs/creeper", {"death.ogg"}},
        {MobSound::CreeperFuse, "mobs/creeper", {"fuse.ogg"}},
        {MobSound::CreeperExplode, "mobs/creeper",
         {"explode.ogg", "explode1.ogg", "explode2.ogg", "explode3.ogg", "explode4.ogg"}},
'''

# =========================================================================
# Player: addImpulse
# =========================================================================
PL_HPP_OLD = "    bool intersectsBlock(int blockX, int blockY, int blockZ) const;\n"
PL_HPP_NEW = (PL_HPP_OLD +
              "    // Pushes the player (explosions): x/z = horizontal speed that fades out quickly,\n"
              "    // y = upward speed.\n"
              "    void addImpulse(Vec3 impulse);\n")
PL_HPP_MEMBER_OLD = "    float landingDistance{0.0f};\n"
PL_HPP_MEMBER_NEW = PL_HPP_MEMBER_OLD + "    Vec3 impulseVelocity{0.0f, 0.0f, 0.0f};\n"

PL_CPP_MOVE_OLD = ("    const float moveX = horizontalWish.x * speed * dt;\n"
                   "    const float moveZ = horizontalWish.z * speed * dt;\n")
PL_CPP_MOVE_NEW = '''    const float moveX = (horizontalWish.x * speed + impulseVelocity.x) * dt;
    const float moveZ = (horizontalWish.z * speed + impulseVelocity.z) * dt;
    const float impulseDecay = std::exp(-5.0f * dt);  // an explosion push fades quickly
    impulseVelocity.x *= impulseDecay;
    impulseVelocity.z *= impulseDecay;
'''
PL_CPP_FUNC_OLD = "float Player::takeLandingDistance() {\n"
PL_CPP_FUNC_NEW = '''void Player::addImpulse(Vec3 impulse) {
    impulseVelocity.x += impulse.x;
    impulseVelocity.z += impulse.z;
    if (impulse.y > 0.0f) {
        movementVelocity.y = std::max(movementVelocity.y, impulse.y);
        grounded = false;
        fallDistance = 0.0f;
    }
}

''' + PL_CPP_FUNC_OLD

# =========================================================================
# SkinModel: body scale and tint colour (needs apply_spider_climb.py)
# =========================================================================
SK_HPP_OLD = "              Vec3 bodyOffset = Vec3{0.0f, 0.0f, 0.0f}) const;\n"
SK_HPP_NEW = ("              Vec3 bodyOffset = Vec3{0.0f, 0.0f, 0.0f},\n"
              "              Vec3 bodyScale = Vec3{1.0f, 1.0f, 1.0f},\n"
              "              Vec3 tintColor = Vec3{1.0f, 0.1f, 0.1f}) const;\n")
SK_CPP_SIG_OLD = "                     float bodyPitchDegrees, Vec3 pitchPivot, Vec3 bodyOffset) const {\n"
SK_CPP_SIG_NEW = ("                     float bodyPitchDegrees, Vec3 pitchPivot, Vec3 bodyOffset,\n"
                  "                     Vec3 bodyScale, Vec3 tintColor) const {\n")
SK_CPP_TINT_OLD = "    glUniform4f(tintLocation, 1.0f, 0.1f, 0.1f, 0.6f * hurtAmount);\n"
SK_CPP_TINT_NEW = ("    glUniform4f(tintLocation, tintColor.x, tintColor.y, tintColor.z,\n"
                   "                0.6f * hurtAmount);\n")
SK_CPP_BASE_OLD = (" " * 25 + "rotationZMatrix(rollDegrees));\n"
                   "    if (bodyPitchDegrees != 0.0f) {\n")
SK_CPP_BASE_NEW = (" " * 25 + "rotationZMatrix(rollDegrees));\n" + '''    if (bodyScale.x != 1.0f || bodyScale.y != 1.0f || bodyScale.z != 1.0f) {
        // Scale around the feet (a swelling creeper).
        Mat4 scaling = Mat4::identity();
        scaling.value[0] = bodyScale.x;
        scaling.value[5] = bodyScale.y;
        scaling.value[10] = bodyScale.z;
        base = multiply(base, scaling);
    }
    if (bodyPitchDegrees != 0.0f) {
''')

# =========================================================================
# main.cpp
# =========================================================================
M_INCLUDE_OLD = '#include "entities/mobs/hostile/spider/SpiderModel.hpp"\n'
M_INCLUDE_NEW = (M_INCLUDE_OLD +
                 '#include "entities/mobs/hostile/creeper/Creeper.hpp"\n'
                 '#include "entities/mobs/hostile/creeper/CreeperModel.hpp"\n'
                 '#include "Explosion.hpp"\n')

M_INIT_OLD = r'''    if (!SpiderModel::initialize()) std::cerr << "Spider model unavailable\n";''' + "\n"
M_INIT_NEW = M_INIT_OLD + (
    r'''    if (!CreeperModel::initialize()) std::cerr << "Creeper model unavailable\n";''' + "\n")

M_SHUTDOWN_OLD = "    SpiderModel::shutdown();\n"
M_SHUTDOWN_NEW = M_SHUTDOWN_OLD + "    CreeperModel::shutdown();\n"

M_KEYSTATE_OLD = "    bool spawnSpiderKeyWasDown = false;\n"
M_KEYSTATE_NEW = M_KEYSTATE_OLD + "    bool spawnCreeperKeyWasDown = false;\n"

M_TIMER_OLD = "    float spiderSpawnTimer = 5.0f;\n"
M_TIMER_NEW = M_TIMER_OLD + "    float creeperSpawnTimer = 7.0f;\n"

M_XP_OLD = "lastHitWasZombie = meleeTarget->mobType() == MobType::Zombie;\n"
M_XP_NEW = ("lastHitWasZombie = meleeTarget->mobType() == MobType::Zombie\n"
            "    || meleeTarget->mobType() == MobType::Creeper;\n")

M_KEY_OLD = "        spawnSpiderKeyWasDown = spawnSpiderKeyDown;\n"
M_KEY_NEW = M_KEY_OLD + '''        const bool spawnCreeperKeyDown = glfwGetKey(window, GLFW_KEY_N) == GLFW_PRESS;
        if (spawnCreeperKeyDown && !spawnCreeperKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Creeper>(spawnPoint()));
        }
        spawnCreeperKeyWasDown = spawnCreeperKeyDown;
'''

M_ATTACK_OLD = ("        for (const auto& entity : entityManager.entities()) {\n"
                "            if (entity->mobType() == MobType::Zombie\n"
                "                && static_cast<Zombie*>(entity.get())->attackPlayer(player.position())) {\n")
M_CREEPER_NEW = '''        // ---- creepers: natural spawn at night, and the explosion when a fuse ends ----
        creeperSpawnTimer -= deltaTime;
        if (dayNight.isNight() && creeperSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextCreeperSpawnDelay(10.0f, 18.0f);
            creeperSpawnTimer = nextCreeperSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalCreepers = 3;
            int creeperCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Creeper) ++creeperCount;
            }
            if (creeperCount < MaximumNaturalCreepers) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 30.0f);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 20; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int x = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int z = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(x, z)) continue;

                    const int surface = world.terrainHeightAt(x, z);
                    Block ground = Block::Air;
                    Block lowerSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                        || ground == Block::Air || ground == Block::Glass
                        || ground == Block::Cactus
                        || !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace)
                        || lowerSpace != Block::Air
                        || !world.tryGetBlockAtWorld(x, surface + 2, z, upperSpace)
                        || upperSpace != Block::Air) {
                        continue;
                    }

                    bool crowded = false;
                    for (const auto& entity : entityManager.entities()) {
                        const float dx = entity->position.x - (static_cast<float>(x) + 0.5f);
                        const float dz = entity->position.z - (static_cast<float>(z) + 0.5f);
                        if (dx * dx + dz * dz < 64.0f) {
                            crowded = true;
                            break;
                        }
                    }
                    if (crowded) continue;

                    entityManager.spawn(std::make_unique<Creeper>(
                        Vec3{static_cast<float>(x) + 0.5f,
                             static_cast<float>(surface + 1),
                             static_cast<float>(z) + 0.5f}));
                    break;
                }
            }
        }
        for (const auto& entity : entityManager.entities()) {
            if (entity->mobType() != MobType::Creeper) continue;
            Creeper* creeper = static_cast<Creeper*>(entity.get());
            if (!creeper->takeExplosion()) continue;
            const Vec3 blastCenter = creeper->explosionCenter();
            const ExplosionResult blast = createExplosion(
                world, droppedItems, breakParticles, entityManager, creeper, blastCenter,
                player.position(), naturalMobSpawnRandom);
            soundManager.playMobSound(MobSound::CreeperExplode, blastCenter,
                                      camera.position, camera.yaw, 1.6f);
            if (blast.playerDamage > 0.0f) {
                player.addImpulse(blast.playerImpulse);
                if (survival.damage(blast.playerDamage, armorProtectionPoints(inventory))) {
                    soundManager.playGlobalSound(MobSound::PlayerHurt);
                    survival.addExhaustion(0.1f);
                }
            }
        }
''' + M_ATTACK_OLD


def build_patches():
    texts = {}
    for key, path in PATCHED.items():
        if not path.exists():
            raise PatchError(f"{path} not found - run this from the project root.")
        texts[key] = path.read_text(encoding="utf-8")

    if "bodyPitchDegrees" not in texts["SkinModel.hpp"]:
        raise PatchError("SkinModel.hpp has no body pitch yet - run the spider patches "
                         "first (apply_spider_fix.py ... apply_spider_climb.py).")
    if "Creeper" in texts["Entity.hpp"]:
        raise PatchError("Entity.hpp already knows the Creeper - the patch looks "
                         "already applied.")
    for path in NEW_FILES:
        if path.exists():
            raise PatchError(f"{path} already exists - the patch looks already applied.")

    texts["Entity.hpp"] = sub(texts["Entity.hpp"], ENTITY_OLD, ENTITY_NEW, "Entity.hpp")
    texts["MobSound.hpp"] = sub(texts["MobSound.hpp"], MOBSOUND_OLD, MOBSOUND_NEW,
                                "MobSound.hpp")

    t = texts["SoundManager.cpp"]
    t = sub(t, SM_GAIN_OLD, SM_GAIN_NEW, "SoundManager.cpp")
    t = sub(t, SM_LOAD_OLD, SM_LOAD_NEW, "SoundManager.cpp")
    texts["SoundManager.cpp"] = t

    t = texts["Player.hpp"]
    t = sub(t, PL_HPP_OLD, PL_HPP_NEW, "Player.hpp")
    t = sub(t, PL_HPP_MEMBER_OLD, PL_HPP_MEMBER_NEW, "Player.hpp")
    texts["Player.hpp"] = t
    t = texts["Player.cpp"]
    t = sub(t, PL_CPP_MOVE_OLD, PL_CPP_MOVE_NEW, "Player.cpp")
    t = sub(t, PL_CPP_FUNC_OLD, PL_CPP_FUNC_NEW, "Player.cpp")
    texts["Player.cpp"] = t

    texts["SkinModel.hpp"] = sub(texts["SkinModel.hpp"], SK_HPP_OLD, SK_HPP_NEW,
                                 "SkinModel.hpp")
    t = texts["SkinModel.cpp"]
    t = sub(t, SK_CPP_SIG_OLD, SK_CPP_SIG_NEW, "SkinModel.cpp")
    t = sub(t, SK_CPP_TINT_OLD, SK_CPP_TINT_NEW, "SkinModel.cpp")
    t = sub(t, SK_CPP_BASE_OLD, SK_CPP_BASE_NEW, "SkinModel.cpp")
    texts["SkinModel.cpp"] = t

    t = texts["main.cpp"]
    t = sub(t, M_INCLUDE_OLD, M_INCLUDE_NEW, "main.cpp")
    t = sub(t, M_INIT_OLD, M_INIT_NEW, "main.cpp")
    t = sub(t, M_SHUTDOWN_OLD, M_SHUTDOWN_NEW, "main.cpp")
    t = sub(t, M_KEYSTATE_OLD, M_KEYSTATE_NEW, "main.cpp")
    t = sub(t, M_TIMER_OLD, M_TIMER_NEW, "main.cpp")
    t = sub(t, M_XP_OLD, M_XP_NEW, "main.cpp")
    t = sub(t, M_KEY_OLD, M_KEY_NEW, "main.cpp")
    t = sub(t, M_ATTACK_OLD, M_CREEPER_NEW, "main.cpp")
    texts["main.cpp"] = t
    return texts


# =========================================================================
# CMakeLists.txt (best effort) and sound files
# =========================================================================
def patch_cmake():
    """Returns (new_text or None, message)."""
    if not CMAKE.exists():
        return None, "CMakeLists.txt not found"
    text = CMAKE.read_text(encoding="utf-8")
    if re.search(r"file\s*\(\s*(GLOB|GLOB_RECURSE)", text, re.IGNORECASE):
        return None, ("CMakeLists.txt uses file(GLOB ...): just re-run cmake so that the "
                      "new files are picked up")
    lines = text.split("\n")

    def add_after(anchor_regex, new_names):
        hits = [i for i, line in enumerate(lines) if re.match(anchor_regex, line)]
        if len(hits) != 1:
            return False
        line = lines[hits[0]]
        match = re.match(anchor_regex, line)
        indent, prefix = match.group(1), match.group(2)
        for offset, name in enumerate(new_names, start=1):
            lines.insert(hits[0] + offset, f"{indent}{prefix}{name}")
        return True

    ok1 = add_after(r"^(\s*)(\S*?)hostile/spider/SpiderModel\.cpp\s*$",
                    ["hostile/creeper/Creeper.cpp", "hostile/creeper/CreeperModel.cpp"])
    ok2 = add_after(r"^(\s*)(\S*?)BlockInteraction\.cpp\s*$", ["Explosion.cpp"])
    if ok1 and ok2:
        return "\n".join(lines), "added the new .cpp files to CMakeLists.txt"
    return None, "could not edit CMakeLists.txt automatically"


def find_sound_files():
    """Finds fuse/explode sounds anywhere under assets/audio. Returns {name: path}."""
    wanted = {"fuse.ogg", "explode.ogg", "explode1.ogg", "explode2.ogg", "explode3.ogg",
              "explode4.ogg"}
    found = {}
    if not AUDIO_DIR.is_dir():
        return found
    for path in sorted(AUDIO_DIR.rglob("*.ogg")):
        if path.name.lower() in wanted and CREEPER_AUDIO not in path.parents:
            found.setdefault(path.name.lower(), path)
    return found


def revert():
    if not BACKUP.exists():
        print("No .creeper_backup/ folder - nothing to revert.")
        return 1
    for key, path in PATCHED.items():
        saved = BACKUP / key
        if saved.exists():
            shutil.copy2(saved, path)
            print(f"restored  {path}")
    saved_cmake = BACKUP / "CMakeLists.txt"
    if saved_cmake.exists():
        shutil.copy2(saved_cmake, CMAKE)
        print(f"restored  {CMAKE}")
    if MANIFEST.exists():
        for name in MANIFEST.read_text(encoding="utf-8").splitlines():
            target = pathlib.Path(name)
            if target.exists():
                target.unlink()
                print(f"removed   {target}")
        try:
            CREEPER_DIR.rmdir()
        except OSError:
            pass
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    try:
        texts = build_patches()
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        return 1

    new_cmake, cmake_message = patch_cmake()
    BACKUP.mkdir(exist_ok=True)
    created = []

    for key, path in PATCHED.items():
        shutil.copy2(path, BACKUP / key)
        path.write_text(texts[key], encoding="utf-8")
        print(f"patched   {path}")
    for path, content in NEW_FILES.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        created.append(str(path))
        print(f"created   {path}")

    if new_cmake is not None:
        shutil.copy2(CMAKE, BACKUP / "CMakeLists.txt")
        CMAKE.write_text(new_cmake, encoding="utf-8")
        print(f"patched   {CMAKE}")
    print(f"CMake: {cmake_message}")

    CREEPER_AUDIO.mkdir(parents=True, exist_ok=True)
    for name, source in find_sound_files().items():
        target = CREEPER_AUDIO / name
        if not target.exists():
            shutil.copy2(source, target)
            created.append(str(target))
            print(f"copied    {source} -> {target}")
    for name in ("fuse.ogg", "explode.ogg"):
        if not (CREEPER_AUDIO / name).exists() and not (
                name == "explode.ogg" and (CREEPER_AUDIO / "explode1.ogg").exists()):
            print(f"note: {CREEPER_AUDIO / name} is missing - put the file there "
                  f"(until then that sound is silent)")
    if not (ROOT / "assets" / "textures" / "entity" / "creeper" / "creeper.png").exists():
        print("note: assets/textures/entity/creeper/creeper.png is missing")

    MANIFEST.write_text("\n".join(created) + "\n", encoding="utf-8")
    print("\nDone. Re-run cmake and rebuild. Press N to spawn a creeper where you look.")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
