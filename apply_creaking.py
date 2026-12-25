#!/usr/bin/env python3
"""apply_creaking.py  (CREAKING)  - the Creaking of the Pale Garden

Run it after apply_creaking_heart.py (the hearts are what wake it).

What it adds
  * src/entities/mobs/hostile/creaking/  Creaking.hpp/.cpp (the mob), CreakingModel.hpp/.cpp (its model,
    from assets/textures/entity/creaking/creaking.png + creaking_eyes.png) and CreakingSpawner.hpp/.cpp.
  * The Creaking: 2.7 blocks tall, walks at 5 blocks/s towards the player and hits for 3 (about once a
    second). It STANDS COMPLETELY STILL while the player looks at it (within 32 blocks, with it inside a
    cone of about 40 degrees around the view direction and a clear line of sight). Hitting it does nothing.
  * The spawner: at night a creaking heart that sits between two logs and has the player within 32 blocks
    wakes up (its block changes to the glowing CreakingHeartAwake, visual only, not saved) and spawns ONE
    Creaking on the ground within 16 blocks of it (never closer than 10 blocks to the player). By day, or when
    the player goes away, the heart sleeps again and its Creaking collapses; when the heart is broken the
    Creaking collapses too.
  * Entity.hpp: MobType::Creaking. main.cpp: include, model init / shutdown, the hit on the player, the
    viewer (camera) and the spawner each frame. CMakeLists.txt: the three .cpp files (when it lists sources).
Not included: sounds (needs MobSound.hpp + the audio files), resin, the Creaking's hurt-by-heart reaction.

Usage: python3 apply_creaking.py [project_root]    Backups: <file>.before_creaking
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import re
import sys
from pathlib import Path

TAG = "CREAKING"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
SUFFIX = ".before_creaking"
STAGED = {}

FILES = {
    "Creaking.hpp": r'''#pragma once

#include "entities/core/Mob.hpp"

// CREAKING: the Creaking of the Pale Garden. It stands completely still while a player looks at
// it and walks fast towards the player when nobody does; it hits for 3. It cannot be killed by
// hitting it (a huge health pool): it dies when its creaking heart is gone, or collapse() is called
// (day time). The CreakingSpawner (CreakingSpawner.hpp) wakes the hearts at night and spawns one.
class Creaking : public Mob {
public:
    explicit Creaking(Vec3 feetPosition);

    MobType mobType() const override { return MobType::Creaking; }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // main calls this every frame: true when the Creaking landed a hit since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }

    // main calls this every frame before EntityManager::update: where the player's eyes are and
    // which way they look (a unit vector). The Creaking freezes while it is in view.
    static void setViewer(Vec3 eye, Vec3 direction) {
        viewerEye = eye;
        viewerDirection = direction;
        viewerKnown = true;
    }
    static void clearViewer() { viewerKnown = false; }

    // The Creaking falls to pieces (the heart is gone, or it is day).
    void collapse();
    bool isFrozen() const { return frozen; }

    // Tuning: how far away it can be looked at, and how central the player's gaze must be
    // (cosine of the angle between the view direction and the direction to the Creaking).
    static constexpr float WatchRange = 32.0f;
    static constexpr float GazeCosine = 0.75f;   // about 41 degrees

protected:
    bool isAiFrozen() const override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    bool isBeingWatched() const;

    static inline Vec3 viewerEye{0.0f, 0.0f, 0.0f};
    static inline Vec3 viewerDirection{0.0f, 0.0f, 1.0f};
    static inline bool viewerKnown{false};

    mutable bool frozen{false};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
};
''',
    "Creaking.cpp": r'''#include "entities/mobs/hostile/creaking/Creaking.hpp"

#include "entities/ai/Vision.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/creaking/CreakingModel.hpp"
#include "Player.hpp"
#include "World.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace {

constexpr float ChaseSpeed = 5.0f;        // blocks per second (a zombie walks 3.4)
constexpr float FollowRange = 32.0f;
constexpr float EyeHeight = 2.2f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;
constexpr float HugeHealth = 1.0e6f;      // hitting it does nothing

}

Creaking::Creaking(Vec3 feetPosition) : Mob(feetPosition, 0.9f, 2.7f, HugeHealth) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    attackIntervalTicks = 25;
    attackReach = 1.0f;
    registerGoals();
}

// The brain: go after the player and hit; it never wanders (it stays near its heart).
void Creaking::registerGoals() {
    goalSelector.add<MeleeAttackGoal>(2, *this, 1.0f, true);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 16.0f);

    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, false);
}

void Creaking::onHurt(bool died) {
    (void)died;   // no sounds yet (see the sound phase)
}

void Creaking::collapse() {
    if (dying || dead) return;
    hurt(2.0f * HugeHealth, {0.0f, 0.0f, 0.0f});
}

// Is a player looking at it: in range, with the Creaking inside a cone around the view direction
// and a clear line of sight between the eyes and the Creaking's chest.
bool Creaking::isBeingWatched() const {
    if (!viewerKnown || !Mob::PlayerTargetable) return false;
    const Vec3 chest{position.x, position.y + height * 0.6f, position.z};
    const Vec3 toCreaking = chest - viewerEye;
    const float distanceSqr = dot(toCreaking, toCreaking);
    if (distanceSqr > WatchRange * WatchRange) return false;
    if (distanceSqr < 1.0e-4f) return true;
    if (dot(normalize(toCreaking), viewerDirection) < GazeCosine) return false;
    return Vision::canSee(world(), chest, viewerEye);
}

// While watched (and standing on the ground) the whole mob stops: no AI, no physics, no animation.
bool Creaking::isAiFrozen() const {
    frozen = !dying && !dead && isBeingWatched() && grounded;
    return frozen;
}

void Creaking::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    animTime += deltaTime;
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 3.2f;
}

void Creaking::draw(GLuint shaderProgram) const {
    const SkinModel* model = CreakingModel::get();
    if (model == nullptr) return;

    using namespace CreakingModel;
    std::array<float, PartCount> angles{};
    std::array<float, PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 36.0f * blend;
    angles[LeftLeg] = swing;
    angles[RightLeg] = -swing;
    // Arms hang long and swing against the legs, with a slow sway even when standing.
    const float sway = std::sin(animTime * 1.1f) * 2.5f;
    angles[RightArm] = swing * 0.8f + sway;
    angles[LeftArm] = -swing * 0.8f - sway;
    angles[UpperBody] = std::sin(animTime * 0.8f) * 1.2f;
    angles[Head] = dying ? 0.0f : modelHeadPitch();
    yawAngles[Head] = dying ? 0.0f : relativeHeadYaw();

    // Falling apart: it topples over, then lies still until removed.
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);
}
''',
    "CreakingModel.hpp": r'''#pragma once

#include "entities/render/SkinModel.hpp"

// CREAKING: the model of the Creaking (a tall, lopsided wooden figure with two branches on its head).
// The skin is the vanilla 64x64 creaking.png with creaking_eyes.png drawn over it (the eyes glow).
namespace CreakingModel {

// One entry per box of the model. The "Upper body" has no box: it only holds the head, the
// torso and the arms together so they sway as one.
enum Part {
    UpperBody, Head, HeadTop, BranchRight, BranchLeft,
    Body, BodyUpper,
    RightArm, RightArmTip,
    LeftArm, LeftArmShoulder, LeftArmHand,
    LeftLeg, RightLeg,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();

}
''',
    "CreakingModel.cpp": r'''#include "entities/mobs/hostile/creaking/CreakingModel.hpp"

#include "TextureAtlas.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
// The Creaking is 2.7 blocks (43.2 pixels) tall: one pixel = 1/16 of a block.
constexpr float PixelScale = 1.0f / 16.0f;

// The numbers below are the vanilla ones: y down, feet at y = 24, front towards -z.
// This game's models use y up and look towards +z, so y and z are flipped here.
ModelPart part(Vec3 pivot, Vec3 boxMin, Vec3 boxSize, int u, int v, int parent = -1) {
    ModelPart result{};
    result.pivot = {pivot.x, 24.0f - pivot.y, -pivot.z};
    result.boxMin = {boxMin.x, -(boxMin.y + boxSize.y), -(boxMin.z + boxSize.z)};
    result.boxMax = {boxMin.x + boxSize.x, -boxMin.y, -boxMin.z};
    result.u = u;
    result.v = v;
    result.parent = parent;
    return result;
}

std::vector<ModelPart> creakingParts() {
    using namespace CreakingModel;
    std::vector<ModelPart> parts(PartCount);
    const Vec3 upperPivot{-1.0f, 5.0f, 0.0f};
    parts[UpperBody] = part(upperPivot, {0, 0, 0}, {0, 0, 0}, 0, 0);

    const Vec3 headPivot{-4.0f, -6.0f, 0.0f};
    parts[Head] = part(headPivot, {-3, -10, -3}, {6, 10, 6}, 0, 0, UpperBody);
    parts[HeadTop] = part(headPivot, {-3, -13, -3}, {6, 3, 6}, 28, 31, Head);
    parts[BranchRight] = part(headPivot, {3, -13, 0}, {9, 14, 0}, 12, 40, Head);
    parts[BranchLeft] = part(headPivot, {-12, -14, 0}, {9, 14, 0}, 34, 12, Head);

    const Vec3 bodyPivot{-1.0f, -2.0f, 1.0f};
    parts[Body] = part(bodyPivot, {0, -3, -3}, {6, 13, 5}, 0, 16, UpperBody);
    parts[BodyUpper] = part(bodyPivot, {-6, -4, -3}, {6, 7, 5}, 24, 0, Body);

    const Vec3 rightArmPivot{-8.0f, -4.5f, 1.5f};
    parts[RightArm] = part(rightArmPivot, {-2, -1.5f, -1.5f}, {3, 21, 3}, 22, 13, UpperBody);
    parts[RightArmTip] = part(rightArmPivot, {-2, 19.5f, -1.5f}, {3, 4, 3}, 46, 0, RightArm);

    const Vec3 leftArmPivot{5.0f, -4.0f, 0.5f};
    parts[LeftArm] = part(leftArmPivot, {0, -1, -1.5f}, {3, 16, 3}, 30, 40, UpperBody);
    parts[LeftArmShoulder] = part(leftArmPivot, {0, -5, -1.5f}, {3, 4, 3}, 52, 12, LeftArm);
    parts[LeftArmHand] = part(leftArmPivot, {2, 15, -1.5f}, {3, 4, 3}, 52, 40, LeftArm);

    // The legs are different lengths (16 and 19 pixels) and both reach the ground.
    parts[LeftLeg] = part({1.5f, 8.0f, 0.5f}, {-1.5f, 0, -1.5f}, {3, 16, 3}, 42, 40);
    parts[RightLeg] = part({-1.5f, 5.0f, 0.5f}, {-1.5f, 0, -1.5f}, {3, 19, 3}, 0, 34);
    return parts;
}

}

namespace CreakingModel {

bool initialize() {
    LoadedImage skin;
    if (!loadPngRgba("assets/textures/entity/creaking/creaking.png", skin)) {
        std::cerr << "Could not load the creaking skin\n";
        return false;
    }
    // The glowing eyes: draw creaking_eyes.png over the skin once, here (the skin is one picture).
    LoadedImage eyes;
    if (loadPngRgba("assets/textures/entity/creaking/creaking_eyes.png", eyes)
        && eyes.width == skin.width && eyes.height == skin.height) {
        for (std::size_t pixel = 0; pixel < static_cast<std::size_t>(skin.width) * skin.height; ++pixel) {
            const unsigned char* over = &eyes.rgba[pixel * 4];
            if (over[3] == 0) continue;
            unsigned char* under = &skin.rgba[pixel * 4];
            const float alpha = static_cast<float>(over[3]) / 255.0f;
            for (int channel = 0; channel < 3; ++channel) {
                under[channel] = static_cast<unsigned char>(
                    static_cast<float>(over[channel]) * alpha
                    + static_cast<float>(under[channel]) * (1.0f - alpha));
            }
            under[3] = 255;
        }
    } else {
        std::cerr << "Creaking eyes not applied (creaking_eyes.png missing or another size)\n";
    }
    model = std::make_unique<SkinModel>(skin, creakingParts(), PixelScale);
    if (!model->isValid()) {
        model.reset();
        return false;
    }
    return true;
}

void shutdown() { model.reset(); }

const SkinModel* get() { return model.get(); }

}
''',
    "CreakingSpawner.hpp": r'''#pragma once

#include "Math.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/mobs/hostile/creaking/Creaking.hpp"

#include <random>
#include <vector>

class World;

// CREAKING: wakes the creaking hearts of the Pale Garden at night and gives each one a Creaking.
//
//  * The hearts near the player are found by sweeping the area around the player one slice at a time.
//  * At night a heart that sits between two logs and has the player within 32 blocks wakes up (the
//    block changes to CreakingHeartAwake, a visual change that is not saved) and spawns ONE Creaking
//    on the ground within 16 blocks of it, never closer than 10 blocks to the player.
//  * By day, or when the player goes away, the heart goes back to sleep and its Creaking collapses.
//    When the heart is broken, the Creaking collapses too.
class CreakingSpawner {
public:
    void update(World& world, EntityManager& entities, Vec3 playerPosition, bool night,
                float deltaTime);
    void clear() { hearts.clear(); }

private:
    struct Heart {
        int x;
        int y;
        int z;
        Creaking* creaking{nullptr};
        float cooldown{0.0f};
    };

    std::vector<Heart> hearts;
    float scanTimer{0.0f};
    float tickTimer{0.0f};
    int slice{0};
    std::mt19937 random{std::random_device{}()};

    void scanSlice(World& world, Vec3 playerPosition);
    void tickHearts(World& world, EntityManager& entities, Vec3 playerPosition, bool night);
    Creaking* trySpawn(World& world, EntityManager& entities, const Heart& heart,
                       Vec3 playerPosition);
    static Creaking* aliveCreaking(const EntityManager& entities, Creaking* creaking);
};
''',
    "CreakingSpawner.cpp": r'''#include "entities/mobs/hostile/creaking/CreakingSpawner.hpp"

#include "World.hpp"

#include <algorithm>
#include <cmath>

namespace {

constexpr int ScanRadius = 24;           // horizontal, 49 x 49 around the player
constexpr int ScanDown = 16;
constexpr int ScanUp = 16;
constexpr float WakeRange = 32.0f;       // the player must be this close for a heart to wake
constexpr float ForgetRange = 64.0f;
constexpr float SpawnRadius = 16.0f;
constexpr float MinSpawnDistanceToPlayer = 10.0f;
constexpr std::size_t MaxHearts = 96;

bool isHeart(Block block) {
    return block == Block::CreakingHeartDormant || block == Block::CreakingHeartAwake;
}

bool isLogAt(const World& world, int x, int y, int z) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && isLogBlock(block);
}

}

Creaking* CreakingSpawner::aliveCreaking(const EntityManager& entities, Creaking* creaking) {
    if (creaking == nullptr) return nullptr;
    for (const auto& entity : entities.entities()) {
        if (entity.get() == creaking) return entity->dying || entity->dead ? nullptr : creaking;
    }
    return nullptr;
}

void CreakingSpawner::update(World& world, EntityManager& entities, Vec3 playerPosition,
                             bool night, float deltaTime) {
    scanTimer -= deltaTime;
    if (scanTimer <= 0.0f) {
        scanTimer = 0.2f;
        scanSlice(world, playerPosition);
    }
    tickTimer -= deltaTime;
    if (tickTimer <= 0.0f) {
        tickTimer = 0.5f;
        tickHearts(world, entities, playerPosition, night);
    }
}

// One vertical slice (49 x 33 cells) of the area around the player per call: the whole area is
// swept in about 10 seconds.
void CreakingSpawner::scanSlice(World& world, Vec3 playerPosition) {
    const int centerX = static_cast<int>(std::floor(playerPosition.x));
    const int centerY = static_cast<int>(std::floor(playerPosition.y));
    const int centerZ = static_cast<int>(std::floor(playerPosition.z));
    const int x = centerX - ScanRadius + slice;
    slice = (slice + 1) % (2 * ScanRadius + 1);
    for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
        for (int y = centerY - ScanDown; y <= centerY + ScanUp; ++y) {
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y, z, block) || !isHeart(block)) continue;
            const bool known = std::any_of(hearts.begin(), hearts.end(), [&](const Heart& heart) {
                return heart.x == x && heart.y == y && heart.z == z;
            });
            if (!known && hearts.size() < MaxHearts) hearts.push_back({x, y, z});
        }
    }
}

void CreakingSpawner::tickHearts(World& world, EntityManager& entities, Vec3 playerPosition,
                                 bool night) {
    for (std::size_t index = 0; index < hearts.size();) {
        Heart& heart = hearts[index];
        heart.creaking = aliveCreaking(entities, heart.creaking);
        Block block = Block::Air;
        const bool loaded = world.tryGetBlockAtWorld(heart.x, heart.y, heart.z, block);
        const float dx = static_cast<float>(heart.x) + 0.5f - playerPosition.x;
        const float dy = static_cast<float>(heart.y) + 0.5f - playerPosition.y;
        const float dz = static_cast<float>(heart.z) + 0.5f - playerPosition.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);

        // Broken, unloaded or far away: forget it (its Creaking falls apart).
        if (!loaded || !isHeart(block) || distance > ForgetRange) {
            if (heart.creaking != nullptr) heart.creaking->collapse();
            hearts.erase(hearts.begin() + static_cast<std::ptrdiff_t>(index));
            continue;
        }

        heart.cooldown = std::max(0.0f, heart.cooldown - 0.5f);
        const bool betweenLogs = isLogAt(world, heart.x, heart.y + 1, heart.z)
            && isLogAt(world, heart.x, heart.y - 1, heart.z);
        const bool active = night && betweenLogs && distance <= WakeRange;
        if (active) {
            if (block == Block::CreakingHeartDormant) {
                world.setTransientBlockAtWorld(heart.x, heart.y, heart.z, Block::CreakingHeartAwake);
            }
            if (heart.creaking == nullptr && heart.cooldown <= 0.0f) {
                heart.creaking = trySpawn(world, entities, heart, playerPosition);
                heart.cooldown = heart.creaking != nullptr ? 0.0f : 3.0f;
            }
        } else {
            if (block == Block::CreakingHeartAwake) {
                world.setTransientBlockAtWorld(heart.x, heart.y, heart.z, Block::CreakingHeartDormant);
            }
            if (heart.creaking != nullptr) {
                heart.creaking->collapse();
                heart.creaking = nullptr;
                heart.cooldown = 10.0f;
            }
        }
        ++index;
    }
}

// A random spot on the ground within 16 blocks of the heart: solid below, 3 free cells above, no
// water, not too close to the player.
Creaking* CreakingSpawner::trySpawn(World& world, EntityManager& entities, const Heart& heart,
                                    Vec3 playerPosition) {
    std::uniform_real_distribution<float> offset(-SpawnRadius, SpawnRadius);
    for (int attempt = 0; attempt < 30; ++attempt) {
        const int x = heart.x + static_cast<int>(std::floor(offset(random)));
        const int z = heart.z + static_cast<int>(std::floor(offset(random)));
        if (!world.isChunkLoadedAt(x, z)) continue;
        const float ox = static_cast<float>(x) + 0.5f - playerPosition.x;
        const float oz = static_cast<float>(z) + 0.5f - playerPosition.z;
        if (ox * ox + oz * oz < MinSpawnDistanceToPlayer * MinSpawnDistanceToPlayer) continue;
        for (int y = heart.y + 8; y >= heart.y - 8; --y) {
            if (!world.isSolidAtBlock(x, y - 1, z)) continue;
            Block ground = Block::Air;   // not on a tree: leaves and logs are no ground
            if (world.tryGetBlockAtWorld(x, y - 1, z, ground) && (isLeavesBlock(ground) || isLogBlock(ground))) continue;
            if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z)
                || world.isSolidAtBlock(x, y + 2, z)) {
                break;   // no room here (the ground below is a ceiling of a cave, a tree ...)
            }
            Block feet = Block::Air;
            if (world.tryGetBlockAtWorld(x, y, z, feet) && isWaterBlock(feet)) break;
            auto creaking = std::make_unique<Creaking>(
                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y), static_cast<float>(z) + 0.5f});
            return static_cast<Creaking*>(entities.spawn(std::move(creaking)));
        }
    }
    return nullptr;
}
''',
}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def all_files(suffixes):
    for path in ROOT.rglob("*"):
        if (path.suffix in suffixes and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") or p.startswith("cmake-build")
                            for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain=""):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def load(path):
    return STAGED.get(path, path.read_text(encoding="utf-8"))


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


zombie_cpp = find_one("Zombie.cpp", "Zombie::Zombie")
hostile_dir = zombie_cpp.parent.parent          # .../mobs/hostile
creaking_dir = hostile_dir / "creaking"
cmake_files = [p for p in ROOT.glob("CMakeLists.txt")]

if "--undo" in sys.argv:
    restored = 0
    for path in list(ROOT.rglob("*" + SUFFIX)):
        original = path.with_name(path.name[:-len(SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    for name in FILES:
        path = creaking_dir / name
        if path.exists():
            path.unlink()
            print("removed ", path)
    try:
        creaking_dir.rmdir()
    except OSError:
        pass
    print(f"{restored} file(s) restored.")
    sys.exit(0)

# ----------------------------------------------------------------------------- checks
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
if "CreakingHeartDormant" not in load(chunk_h):
    fail("run apply_creaking_heart.py first (Block::CreakingHeartDormant not found)")
if creaking_dir.exists() and (creaking_dir / "Creaking.cpp").exists():
    fail("already applied (run --undo first)")

# ----------------------------------------------------------------------------- Entity.hpp
entity_h = find_one("Entity.hpp", "enum class MobType")
text = load(entity_h)
if "Creaking" in text:
    fail("Entity.hpp already has MobType::Creaking")
text = sub_once(text, r"(\n)(    Unknown\n\};)",
                lambda m: m.group(1) + "    Creaking,   // " + TAG + "\n" + m.group(2), "MobType enum")
STAGED[entity_h] = text

# ----------------------------------------------------------------------------- main.cpp
main_cpp = find_one("main.cpp", "ZombieModel::initialize")
text = load(main_cpp)
text = sub_once(text, r'(#include "entities/mobs/hostile/zombie/Zombie\.hpp"\n)',
                lambda m: m.group(1) + '#include "entities/mobs/hostile/creaking/Creaking.hpp"   // ' + TAG + '\n'
                '#include "entities/mobs/hostile/creaking/CreakingModel.hpp"\n'
                '#include "entities/mobs/hostile/creaking/CreakingSpawner.hpp"\n', "includes")
text = sub_once(text, r'(    if \(!ZombieModel::initialize\(\)\) std::cerr << "Zombie model unavailable\\n";\n)',
                lambda m: m.group(1) + '    if (!CreakingModel::initialize()) std::cerr << "Creaking model unavailable\\n";   // '
                + TAG + "\n", "model initialisation")
text = sub_once(text, r"(    ZombieModel::shutdown\(\);\n)",
                lambda m: m.group(1) + "    CreakingModel::shutdown();   // " + TAG + "\n", "model shutdown")
text = sub_once(
    text, r"(            if \(entity->mobType\(\) == MobType::Spider\n"
          r"                && static_cast<Spider\*>\(entity\.get\(\)\)->attackPlayer\(player\.position\(\)\)\) \{\n)",
    lambda m: "            if (entity->mobType() == MobType::Creaking   // " + TAG + ": hits for 3\n"
    "                && static_cast<Creaking*>(entity.get())->attackPlayer(player.position())) {\n"
    "                hurtPlayerFrom(entity->position, 3.0f);\n"
    "            }\n" + m.group(1), "the hit on the player")
text = sub_once(
    text, r"(        entityManager\.update\(world, player\.position\(\), deltaTime\);\n)",
    lambda m: "        // " + TAG + ": the Creaking freezes while the player looks at it; hearts wake it at night.\n"
    "        Creaking::setViewer(camera.position, camera.forward());\n"
    "        {\n"
    "            static CreakingSpawner creakingSpawner;\n"
    "            creakingSpawner.update(world, entityManager, player.position(), dayNight.isNight(), deltaTime);\n"
    "        }\n" + m.group(1), "viewer and spawner")
STAGED[main_cpp] = text

# ----------------------------------------------------------------------------- CMakeLists.txt
cmake_note = ""
cmake_sources = ["Creaking.cpp", "CreakingModel.cpp", "CreakingSpawner.cpp"]
if cmake_files:
    cmake = cmake_files[0]
    text = load(cmake)
    if re.search(r"GLOB(?:_RECURSE)?[^)]*\.cpp", text):
        cmake_note = ("CMakeLists.txt collects the sources with a GLOB: run cmake again so it sees the new "
                      "files:  cmake -S . -B build")
    else:
        match = re.search(r"^([ \t]*)(\S*?)(zombie/Zombie\.cpp)(\S*)[ \t]*$", text, re.M)
        if match is None:
            cmake_note = ("add these files to the sources in CMakeLists.txt (next to Zombie.cpp):  "
                          + "  ".join("creaking/" + n for n in cmake_sources))
        else:
            lines = "".join(f"\n{match.group(1)}{match.group(2)}creaking/{name}{match.group(4)}"
                            for name in cmake_sources)
            text = text[:match.end()] + lines + text[match.end():]
            STAGED[cmake] = text
            cmake_note = "CMakeLists.txt: the three .cpp files were added."
else:
    cmake_note = "CMakeLists.txt not found in the project root: add the three creaking .cpp files to the sources."

# ----------------------------------------------------------------------------- write
for path, new_text in STAGED.items():
    backup = path.with_name(path.name + SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
    print("patched ", path)
creaking_dir.mkdir(parents=True, exist_ok=True)
for name, content in FILES.items():
    (creaking_dir / name).write_text(content, encoding="utf-8")
    print("created ", creaking_dir / name)

print("\n" + cmake_note)
textures = ROOT / "assets" / "textures" / "entity" / "creaking"
for name in ("creaking.png", "creaking_eyes.png"):
    if not (textures / name).exists():
        print(f"note: assets/textures/entity/creaking/{name} is missing")
print("\nNext: cmake --build build. Test: at night (sleep in a bed to skip to it) go to a Pale Garden tree that has a creaking heart (the heart glows), and watch the Creaking: it only moves when you look away.")
