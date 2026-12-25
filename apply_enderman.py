#!/usr/bin/env python3
"""REDSTONE_ENDERMAN: the enderman (phase 1: model, stare anger, teleporting, water damage, melee).

Run from the project root:   python3 apply_enderman.py [--dry-run]
New files (src/entities/mobs/hostile/enderman/): Enderman.hpp/.cpp, EndermanModel.hpp/.cpp
  - tall mob (0.6 x 2.9, 40 hp) with the skin and the glowing eyes layer
  - peaceful until you look at its head for ~0.3 s (or you hurt it), then it chases and hits for 7
  - teleports: toward you when you are far (> 16 blocks), away (30% chance) when it is hurt
  - water hurts it (1 hp every 0.5 s) and makes it teleport away
  - walks around, natural spawn at night (rare, 1 at a time, max 2), debug key ' (apostrophe)
  - gives 5 xp like the zombie
Edits: Entity.hpp (MobType::Enderman), main.cpp (include, model init/shutdown, viewer, attack,
xp, spawn, debug key), CMakeLists.txt only if the creeper files are listed there by name.
Not in this phase: picking up / placing blocks, ender pearls, sounds (no audio files yet).
Backups: *.before_enderman. Writes nothing unless every anchor is found.
"""
import re
import sys
from pathlib import Path

MARK = "REDSTONE_ENDERMAN"
DRY = "--dry-run" in sys.argv


def die(msg):
    print(f"{MARK}: nothing changed. {msg}")
    sys.exit(1)


def find(name, hint=None):
    if hint and (Path(hint) / name).is_file():
        return Path(hint) / name
    hits = [h for h in Path(".").rglob(name) if ".before" not in h.name and "build" not in h.parts]
    if hint:
        hits = [h for h in hits if hint.replace("\\", "/") in h.as_posix()] or hits
    return hits[0] if len(hits) == 1 else None


entity_p = find("Entity.hpp", "src/entities/core")
main_p = find("main.cpp", "src")
if not entity_p or not main_p:
    die("Entity.hpp or main.cpp not found. Run from the project root.")
cmake_p = Path("CMakeLists.txt") if Path("CMakeLists.txt").is_file() else None

DIR = Path("src/entities/mobs/hostile/enderman")
NEW_FILES = {}

NEW_FILES["EndermanModel.hpp"] = r'''#pragma once
// REDSTONE_ENDERMAN
#include "entities/render/SkinModel.hpp"

namespace EndermanModel {

// The skin is the vanilla 64 x 32 enderman. Limbs are 2 x 30 x 2 pixels.
enum Part : std::size_t { Head, Body, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getEyes();   // only the head, with the glowing eyes picture (may be null)

}
'''

NEW_FILES["EndermanModel.cpp"] = r'''#include "entities/mobs/hostile/enderman/EndermanModel.hpp"

// REDSTONE_ENDERMAN
#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
constexpr const char* SkinPath = "assets/textures/entity/enderman/enderman.png";
constexpr const char* EyesPath = "assets/textures/entity/enderman/enderman_eyes.png";

std::unique_ptr<SkinModel> bodyModel;
std::unique_ptr<SkinModel> eyesModel;

// Everything in pixels above the ground. The body hides the top of the legs.
ModelPart headPart() {
    return {{0.0f, 38.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};
}
ModelPart limb(float x, float pivotY) {
    return {{x, pivotY, 0.0f}, {-1.0f, -30.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 56, 0};
}

}

namespace EndermanModel {

bool initialize() {
    shutdown();
    std::vector<ModelPart> parts(PartCount);
    parts[Head] = headPart();
    parts[Body] = {{0.0f, 26.0f, 0.0f}, {-4.0f, 0.0f, -2.0f}, {4.0f, 12.0f, 2.0f}, 32, 16};
    parts[RightArm] = limb(-5.0f, 36.0f);
    parts[LeftArm] = limb(5.0f, 36.0f);
    parts[RightLeg] = limb(-2.0f, 30.0f);
    parts[LeftLeg] = limb(2.0f, 30.0f);
    bodyModel = std::make_unique<SkinModel>(SkinPath, std::move(parts), PixelScale);
    if (!bodyModel->isValid()) {
        std::cerr << "Could not load the enderman skin '" << SkinPath << "'\n";
        bodyModel.reset();
        return false;
    }
    // The eyes: the head again, a hair bigger, with the picture that only has the eyes.
    std::vector<ModelPart> eyeParts(1);
    eyeParts[0] = headPart();
    eyeParts[0].inflate = 0.05f;
    eyesModel = std::make_unique<SkinModel>(EyesPath, std::move(eyeParts), PixelScale);
    if (!eyesModel->isValid()) {
        std::cerr << "Enderman eyes unavailable ('" << EyesPath << "')\n";
        eyesModel.reset();
    }
    return true;
}

void shutdown() {
    bodyModel.reset();
    eyesModel.reset();
}

const SkinModel* get() { return bodyModel.get(); }
const SkinModel* getEyes() { return eyesModel.get(); }

}
'''

NEW_FILES["Enderman.hpp"] = r'''#pragma once
// REDSTONE_ENDERMAN

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/enderman/EndermanModel.hpp"

// Goal-based enderman (MOBAI-FRAMEWORK). It ignores you until you look at its head (or hurt
// it). Then it hunts you, hits hard, and teleports. Water hurts it.
class Enderman : public Mob {
public:
    explicit Enderman(Vec3 feetPosition);

    MobType mobType() const override { return MobType::Enderman; }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when it landed a hit since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }

    // main tells every enderman where the player's eyes are and where they look.
    static void setViewer(Vec3 eye, Vec3 forward) {
        viewerEye = eye;
        viewerForward = forward;
        viewerSet = true;
    }
    // True while the player's crosshair is on this enderman's head (vanilla rule).
    bool isPlayerStaring() const;

    bool teleportRandom();        // somewhere within 24 blocks
    bool teleportNearPlayer();    // 4-7 blocks from the player

protected:
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;
    bool teleportTo(float x, float y, float z);

    static inline Vec3 viewerEye{0.0f, 0.0f, 0.0f};
    static inline Vec3 viewerForward{0.0f, 0.0f, 1.0f};
    static inline bool viewerSet{false};

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    int teleportCooldown{0};   // AI ticks
    int waterTicks{0};
    bool wantTeleport{false};
};
'''

NEW_FILES["Enderman.cpp"] = r'''#include "entities/mobs/hostile/enderman/Enderman.hpp"

// REDSTONE_ENDERMAN
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "Player.hpp"
#include "World.hpp"

#include <algorithm>
#include <array>
#include <cmath>

namespace {

constexpr float ChaseSpeed = 4.4f;     // blocks/second at speed modifier 1.0
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 28.0f;   // the A* search radius is 28
constexpr float EyeHeight = 2.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float Pi = 3.14159265f;

// Vanilla EnderMan "look for player": angry once the player has looked at its head for a moment.
class EndermanStareGoal : public TargetGoal {
public:
    explicit EndermanStareGoal(Enderman& owner) : TargetGoal(owner, false), enderman(owner) {
        setFlags(Flag::Target);
    }

    bool canUse() override {
        if (!Mob::PlayerTargetable) {
            staring = 0;
            return false;
        }
        const float within = mob.followRange;
        if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within
            || !enderman.isPlayerStaring() || !enderman.hasLineOfSightToPlayer()) {
            staring = 0;
            return false;
        }
        return ++staring >= 3;   // 3 selector passes = about 0.3 s
    }

    void start() override {
        staring = 0;
        mob.setTarget(true);
        unseenMemoryTicks = 300;
        TargetGoal::start();
    }

private:
    Enderman& enderman;
    int staring{0};
};

}

Enderman::Enderman(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 2.9f, 40.0f) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = AiMath::randomRange(-180.0f, 180.0f);
    registerGoals();
}

void Enderman::registerGoals() {
    goalSelector.add<FloatGoal>(0, *this);
    goalSelector.add<MeleeAttackGoal>(2, *this, 1.0f, false);
    goalSelector.add<RandomStrollGoal>(7, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);

    targetSelector.add<EndermanStareGoal>(1, *this);
    targetSelector.add<HurtByTargetGoal>(2, *this);
}

bool Enderman::isPlayerStaring() const {
    if (!viewerSet) return false;
    const Vec3 head = eyePosition();
    const float dx = head.x - viewerEye.x;
    const float dy = head.y - viewerEye.y;
    const float dz = head.z - viewerEye.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    if (distance < 0.001f) return true;
    const float lookLength = std::sqrt(viewerForward.x * viewerForward.x
        + viewerForward.y * viewerForward.y + viewerForward.z * viewerForward.z);
    if (lookLength < 0.001f) return false;
    const float cosine = (viewerForward.x * dx + viewerForward.y * dy + viewerForward.z * dz)
        / (distance * lookLength);
    return cosine > 1.0f - 0.025f / distance;
}

// A free spot below (x, y, z): solid floor, 3 free cells above it, no water. False if there is none.
bool Enderman::teleportTo(float targetX, float targetY, float targetZ) {
    World& level = world();
    const int x = static_cast<int>(std::floor(targetX));
    const int z = static_cast<int>(std::floor(targetZ));
    int feet = static_cast<int>(std::floor(targetY));
    if (!level.isChunkLoadedAt(x, z)) return false;
    int steps = 0;
    while (feet > 1 && !level.isSolidAtBlock(x, feet - 1, z) && steps < 24) {
        --feet;
        ++steps;
    }
    if (feet <= 1 || !level.isSolidAtBlock(x, feet - 1, z)) return false;
    for (int dy = -1; dy < 3; ++dy) {
        Block block = Block::Air;
        if (!level.tryGetBlockAtWorld(x, feet + dy, z, block) || isWaterBlock(block)) return false;
        if (dy >= 0 && level.isSolidAtBlock(x, feet + dy, z)) return false;
    }
    position = {static_cast<float>(x) + 0.5f, static_cast<float>(feet), static_cast<float>(z) + 0.5f};
    velocity = {0.0f, 0.0f, 0.0f};
    navigation.stop();
    return true;
}

bool Enderman::teleportRandom() {
    for (int attempt = 0; attempt < 16; ++attempt) {
        if (teleportTo(position.x + AiMath::randomRange(-24.0f, 24.0f), position.y + 8.0f,
                       position.z + AiMath::randomRange(-24.0f, 24.0f))) {
            return true;
        }
    }
    return false;
}

bool Enderman::teleportNearPlayer() {
    const Vec3 player = playerFeet();
    for (int attempt = 0; attempt < 16; ++attempt) {
        const float angle = AiMath::randomRange(0.0f, 2.0f * Pi);
        const float radius = AiMath::randomRange(4.0f, 7.0f);
        if (teleportTo(player.x + std::cos(angle) * radius, player.y + 4.0f,
                       player.z + std::sin(angle) * radius)) {
            return true;
        }
    }
    return false;
}

void Enderman::onHurt(bool died) {
    // Hurt: sometimes it blinks away (done in the next AI tick, where the world is at hand).
    if (!died && AiMath::randomFloat() < 0.3f) wantTeleport = true;
}

// Runs every AI tick (20 Hz).
void Enderman::customAiStep() {
    Mob::customAiStep();
    if (teleportCooldown > 0) --teleportCooldown;

    if (isInWater()) {   // water hurts it: 1 hp every half second, and it flees
        if (waterTicks++ % 10 == 0) hurt(1.0f, {0.0f, 0.0f, 0.0f});
        if (teleportCooldown <= 0 && teleportRandom()) teleportCooldown = 20;
    } else {
        waterTicks = 0;
    }

    if (wantTeleport) {
        wantTeleport = false;
        if (teleportCooldown <= 0 && teleportRandom()) teleportCooldown = 40;
    }

    // Far from its target: sometimes it blinks next to it.
    if (hasTarget() && teleportCooldown <= 0
        && AiMath::distanceSqr(position, targetFeet()) > 16.0f * 16.0f
        && AiMath::randomInt(40) == 0) {
        if (teleportNearPlayer()) teleportCooldown = 60;
    }
}

void Enderman::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 3.0f;
}

void Enderman::draw(GLuint shaderProgram) const {
    const SkinModel* model = EndermanModel::get();
    if (model == nullptr) return;

    std::array<float, EndermanModel::PartCount> angles{};
    std::array<float, EndermanModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 45.0f * blend;
    angles[EndermanModel::RightLeg] = swing;
    angles[EndermanModel::LeftLeg] = -swing;
    angles[EndermanModel::RightArm] = -swing * 0.6f;
    angles[EndermanModel::LeftArm] = swing * 0.6f;
    angles[EndermanModel::Head] = dying ? 0.0f : modelHeadPitch();
    yawAngles[EndermanModel::Head] = dying ? 0.0f : relativeHeadYaw();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);

    if (const SkinModel* eyes = EndermanModel::getEyes()) {   // the glowing eyes, on top
        const float eyeAngle[1] = {angles[EndermanModel::Head]};
        const float eyeYaw[1] = {yawAngles[EndermanModel::Head]};
        eyes->draw(shaderProgram, position, yaw, eyeAngle, 1, 0.0f, roll, eyeYaw, nullptr);
    }
}
'''

# ---- read the files that change --------------------------------------------------------
texts = {entity_p: entity_p.read_text(encoding="utf-8"), main_p: main_p.read_text(encoding="utf-8")}
if MARK in texts[main_p] or (DIR / "Enderman.cpp").exists():
    print(f"{MARK}: already applied.")
    sys.exit(0)


def rep(p, old, new, label):
    if texts[p].count(old) != 1:
        die(f"anchor not found exactly once in {p.name}: {label}")
    texts[p] = texts[p].replace(old, new, 1)


rep(entity_p, "    Creaking,   // CREAKING\n    Unknown\n};",
    "    Creaking,   // CREAKING\n    Enderman,   // REDSTONE_ENDERMAN\n    Unknown\n};", "MobType enum")

rep(main_p, '#include "entities/mobs/hostile/creeper/Creeper.hpp"\n',
    '#include "entities/mobs/hostile/creeper/Creeper.hpp"\n'
    '#include "entities/mobs/hostile/enderman/Enderman.hpp"   // REDSTONE_ENDERMAN\n', "include")
rep(main_p, '    if (!CreeperModel::initialize()) std::cerr << "Creeper model unavailable\\n";\n',
    '    if (!CreeperModel::initialize()) std::cerr << "Creeper model unavailable\\n";\n'
    '    if (!EndermanModel::initialize()) std::cerr << "Enderman model unavailable\\n";   // REDSTONE_ENDERMAN\n',
    "model initialize")
rep(main_p, "    CreeperModel::shutdown();\n",
    "    CreeperModel::shutdown();\n    EndermanModel::shutdown();   // REDSTONE_ENDERMAN\n", "model shutdown")
rep(main_p, "        Creaking::setViewer(camera.position, camera.forward());\n",
    "        Creaking::setViewer(camera.position, camera.forward());\n"
    "        Enderman::setViewer(camera.position, camera.forward());   // REDSTONE_ENDERMAN\n", "viewer")
rep(main_p, "            if (entity->mobType() == MobType::Creaking   // CREAKING: hits for 3\n",
    "            if (entity->mobType() == MobType::Enderman   // REDSTONE_ENDERMAN: hits for 7\n"
    "                && static_cast<Enderman*>(entity.get())->attackPlayer(player.position())) {\n"
    "                hurtPlayerFrom(entity->position, 7.0f);\n"
    "            }\n"
    "            if (entity->mobType() == MobType::Creaking   // CREAKING: hits for 3\n", "attack")
rep(main_p, "                || struck->mobType() == MobType::Skeleton || struck->mobType() == MobType::Creeper;\n",
    "                || struck->mobType() == MobType::Skeleton || struck->mobType() == MobType::Creeper\n"
    "                || struck->mobType() == MobType::Enderman;   // REDSTONE_ENDERMAN\n", "xp arrow")
rep(main_p, "    || meleeTarget->mobType() == MobType::Skeleton   // SKELETON: 5 xp like the zombie\n",
    "    || meleeTarget->mobType() == MobType::Skeleton   // SKELETON: 5 xp like the zombie\n"
    "    || meleeTarget->mobType() == MobType::Enderman   // REDSTONE_ENDERMAN\n", "xp melee")

SPAWN = '''        // REDSTONE_ENDERMAN: natural spawn at night, rare, one at a time, up to 2.
        static float endermanSpawnTimer = 30.0f;
        endermanSpawnTimer -= deltaTime;
        if (dayNight.isNight() && endermanSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextEndermanSpawnDelay(25.0f, 45.0f);
            endermanSpawnTimer = nextEndermanSpawnDelay(naturalMobSpawnRandom);
            constexpr int MaximumNaturalEndermen = 2;
            int endermanCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Enderman) ++endermanCount;
            }
            if (endermanCount < MaximumNaturalEndermen) {
                std::uniform_real_distribution<float> angleDistribution(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(20.0f, 40.0f);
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
                    Block middleSpace = Block::Air;
                    Block upperSpace = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                        || ground == Block::Air || ground == Block::Glass
                        || ground == Block::Cactus || isWaterBlock(ground)
                        || !world.tryGetBlockAtWorld(x, surface + 1, z, lowerSpace)
                        || lowerSpace != Block::Air
                        || !world.tryGetBlockAtWorld(x, surface + 2, z, middleSpace)
                        || middleSpace != Block::Air
                        || !world.tryGetBlockAtWorld(x, surface + 3, z, upperSpace)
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
                    const int spawned = spawnHostilePackAt(
                        x, z, 1, [](Vec3 position) {
                            return std::make_unique<Enderman>(position);
                        });
                    if (spawned > 0) break;
                }
            }
        }
'''
rep(main_p, "        spiderSpawnTimer -= deltaTime;\n", SPAWN + "        spiderSpawnTimer -= deltaTime;\n",
    "spawn (before the spider timer)")
rep(main_p, "            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;\n        }\n",
    "            spawnSkeletonKeyWasDown = spawnSkeletonKeyDown;\n        }\n"
    "        // REDSTONE_ENDERMAN: ' (apostrophe) puts an enderman where you look.\n"
    "        {\n"
    "            static bool spawnEndermanKeyWasDown = false;\n"
    "            const bool spawnEndermanKeyDown = glfwGetKey(window, GLFW_KEY_APOSTROPHE) == GLFW_PRESS;\n"
    "            if (spawnEndermanKeyDown && !spawnEndermanKeyWasDown && hasTarget\n"
    "                && !inventoryOpen && !craftingOpen && !signEditorOpen) {\n"
    "                entityManager.spawn(std::make_unique<Enderman>(spawnPoint()));\n"
    "            }\n"
    "            spawnEndermanKeyWasDown = spawnEndermanKeyDown;\n"
    "        }\n", "debug key")

# ---- CMakeLists (only if the creeper files are listed by name) -------------------------
cmake_new = None
cmake_note = "CMakeLists.txt: sources are globbed, nothing to add."
if cmake_p:
    ct = cmake_p.read_text(encoding="utf-8")
    pat = re.compile(r"^([ \t]*)(\S*hostile/creeper/CreeperModel\.cpp)[ \t]*\n", re.M)
    if pat.search(ct) and "enderman/Enderman.cpp" not in ct:
        def add(m):
            base = m.group(2).replace("creeper/CreeperModel.cpp", "enderman/")
            return (m.group(0) + f"{m.group(1)}{base}Enderman.cpp\n"
                    f"{m.group(1)}{base}EndermanModel.cpp\n")
        cmake_new = pat.sub(add, ct)
        cmake_note = "CMakeLists.txt: Enderman.cpp / EndermanModel.cpp added next to the creeper files."

if DRY:
    print(f"{MARK}: would create {', '.join(NEW_FILES)} in {DIR} and patch "
          f"{entity_p}, {main_p}. {cmake_note}")
    sys.exit(0)

DIR.mkdir(parents=True, exist_ok=True)
for name, content in NEW_FILES.items():
    (DIR / name).write_text(content, encoding="utf-8")
for p, t in texts.items():
    bk = p.with_name(p.name + ".before_enderman")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(t, encoding="utf-8")
if cmake_new is not None:
    bk = cmake_p.with_name(cmake_p.name + ".before_enderman")
    if not bk.exists():
        bk.write_bytes(cmake_p.read_bytes())
    cmake_p.write_text(cmake_new, encoding="utf-8")
print(f"{MARK}: done. {cmake_note} Now run cbuild. Press ' (apostrophe) to spawn an enderman.")
