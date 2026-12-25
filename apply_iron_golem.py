#!/usr/bin/env python3
"""apply_iron_golem.py - adds the IRON GOLEM.

Usage: python3 apply_iron_golem.py [project_root]

Creates (header-only: NO CMake change needed):
  src/entities/mobs/passive/irongolem/IronGolem.hpp
  src/entities/mobs/passive/irongolem/IronGolemModel.hpp
Patches (backups *.bak_iron_golem):
  Entity.hpp : MobType::IronGolem (before Unknown)
  main.cpp   : include + model init/shutdown, the golem's punch on the player (damage 7.5-22.5
               and a launch), natural spawn near villages, debug key V
Textures (assets/textures/entity/iron_golem/): if iron_golem_crackiness_{low,medium,high}.png
exist, three damaged skins iron_golem_damaged_{1,2,3}.png are generated (needs Pillow).
Nothing is written unless EVERY patch matches.
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."


def find(name):
    hits = []
    for base, dirs, files in os.walk(ROOT):
        dirs[:] = [d for d in dirs if d not in (".git", "Decompiled", "decompiled", "build")]
        if name in files:
            hits.append(os.path.join(base, name))
    if len(hits) > 1:
        pref = [h for h in hits if os.sep + "src" + os.sep in os.path.abspath(h)
                and os.sep + "end" + os.sep not in os.path.abspath(h)]
        if len(pref) == 1:
            hits = pref
    if len(hits) != 1:
        sys.exit(f"ERROR: expected exactly one {name}, found {len(hits)}: {hits}")
    return hits[0]


ENTITY = find("Entity.hpp")
MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
DIR = os.path.join(ROOT, "src", "entities", "mobs", "passive", "irongolem")
NEW_FILES = {os.path.join(DIR, "IronGolem.hpp"): None, os.path.join(DIR, "IronGolemModel.hpp"): None}
for path in list(NEW_FILES) + [ENTITY, MAIN]:
    if os.path.exists(path + ".bak_iron_golem") or (path in NEW_FILES and os.path.exists(path)):
        sys.exit(f"Already applied ({path}). Nothing changed.")

entity_text = open(ENTITY, encoding="utf-8").read()
cave_clause = " ||\n           kind == MobType::CaveSpider" if "CaveSpider" in entity_text else ""

MODEL_HPP = r'''#pragma once

// IRON_GOLEM model (header-only). Vanilla iron golem, 128x128 skin, converted to the engine
// convention (y up with the feet on y = 0, front = +z; vanilla y' = 24 - y, z' = -z).
// Skins: [0] healthy, [1..3] cracked (low / medium / high), generated from the crackiness
// overlays by apply_iron_golem.py. A missing damaged skin falls back to the healthy one.

#include "entities/render/SkinModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace IronGolemModel {

enum Part { Head, Nose, Body, Waist, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };

inline constexpr float PixelScale = 1.0f / 16.0f;
inline std::array<std::unique_ptr<SkinModel>, 4> models;

inline std::vector<ModelPart> makeParts() {
    std::vector<ModelPart> parts(PartCount);
    const Vec3 headPivot{0.0f, 31.0f, 2.0f};
    const Vec3 bodyPivot{0.0f, 31.0f, 0.0f};
    parts[Head] = {headPivot, {-4.0f, 2.0f, -2.5f}, {4.0f, 12.0f, 5.5f}, 0, 0};
    // The nose follows the head (same pivot, parent = Head).
    parts[Nose] = {headPivot, {-1.0f, 1.0f, 5.5f}, {1.0f, 5.0f, 7.5f}, 24, 0, 0.0f, false, 1.0f, Head};
    parts[Body] = {bodyPivot, {-9.0f, -10.0f, -5.0f}, {9.0f, 2.0f, 6.0f}, 0, 40};
    parts[Waist] = {bodyPivot, {-4.5f, -15.0f, -3.0f}, {4.5f, -10.0f, 3.0f}, 0, 70, 0.5f};
    parts[RightArm] = {bodyPivot, {-13.0f, -27.5f, -3.0f}, {-9.0f, 2.5f, 3.0f}, 60, 21};
    parts[LeftArm] = {bodyPivot, {9.0f, -27.5f, -3.0f}, {13.0f, 2.5f, 3.0f}, 60, 58};
    parts[RightLeg] = {{-4.0f, 13.0f, 0.0f}, {-3.5f, -13.0f, -2.0f}, {2.5f, 3.0f, 3.0f}, 37, 0};
    parts[LeftLeg] = {{5.0f, 13.0f, 0.0f}, {-3.5f, -13.0f, -2.0f}, {2.5f, 3.0f, 3.0f}, 60, 0};
    return parts;
}

inline void shutdown() {
    for (auto& model : models)
        model.reset();
}

// Call while the OpenGL context is current.
inline bool initialize() {
    shutdown();
    constexpr std::array<const char*, 4> paths{
        "assets/textures/entity/iron_golem/iron_golem.png",
        "assets/textures/entity/iron_golem/iron_golem_damaged_1.png",
        "assets/textures/entity/iron_golem/iron_golem_damaged_2.png",
        "assets/textures/entity/iron_golem/iron_golem_damaged_3.png"};
    models[0] = std::make_unique<SkinModel>(paths[0], makeParts(), PixelScale);
    if (!models[0]->isValid()) {
        std::cerr << "Could not load the iron golem skin '" << paths[0] << "'\n";
        models[0].reset();
        return false;
    }
    for (std::size_t index = 1; index < paths.size(); ++index) {
        models[index] = std::make_unique<SkinModel>(paths[index], makeParts(), PixelScale);
        if (!models[index]->isValid())
            models[index].reset(); // optional: the healthy skin is used instead
    }
    return true;
}

// crackLevel: 0 = healthy ... 3 = very damaged.
inline const SkinModel* get(int crackLevel) {
    const std::size_t index = static_cast<std::size_t>(crackLevel < 0 ? 0 : crackLevel > 3 ? 3 : crackLevel);
    return models[index] != nullptr ? models[index].get() : models[0].get();
}

} // namespace IronGolemModel
'''

GOLEM_HPP = r'''#pragma once

// IRON_GOLEM (MOBAI-FRAMEWORK, header-only).
//   * neutral toward the player; if you hit it, it hunts you (HurtByTargetGoal) and each punch
//     hurts 7.5-22.5 and flings you up (main applies that: see IronGolem::attackPlayer)
//   * attacks nearby monsters by itself (AttackNearbyMonstersGoal): zombies, skeletons, spiders,
//     slimes, witches - NOT creepers (like vanilla)
//   * 100 health, no knockback, 3-5 iron ingots and 0-2 poppies when it dies
// The framework's only built-in target is the player, so the golem's attacks on monsters are done
// by the goal below, straight through Entity::hurt().

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/irongolem/IronGolemModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <functional>
#include <utility>

namespace IronGolemTuning {
constexpr float Width = 1.4f;
constexpr float Height = 2.7f;
constexpr float Health = 100.0f;
constexpr float ChaseSpeed = 3.8f; // blocks/second
constexpr float WanderSpeed = 2.0f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 2.4f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 180.0f;
constexpr float AttackReach = 1.2f;    // added around both hitboxes
constexpr float AttackSeconds = 0.6f;  // length of the arms-up animation
constexpr float VictimLiftSpeed = 7.5f; // upward launch of a monster it punches
constexpr float VictimPushSpeed = 3.0f;
constexpr float Pi = 3.14159265f;
// Placeholder sounds (no golem sounds exist yet): swap these 4 lines when you add real ones.
constexpr MobSound HurtSound = MobSound::ZombieHurt;
constexpr MobSound DeathSound = MobSound::ZombieDeath;
constexpr MobSound StepSound = MobSound::ZombieStep;
constexpr MobSound AttackSound = MobSound::PlayerAttackStrong;
} // namespace IronGolemTuning

inline bool isGolemEnemy(MobType kind) {
    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||
           kind == MobType::Slime || kind == MobType::Witch@CAVE_SPIDER@;
}

// ---- AttackNearbyMonstersGoal -------------------------------------------------------------
class AttackNearbyMonstersGoal : public Goal {
  public:
    AttackNearbyMonstersGoal(Mob& owner, float speed, float range, std::function<float()> damage,
                             std::function<void()> struck)
        : mob(owner), speedModifier(speed), searchRange(range), rollDamage(std::move(damage)),
          onStrike(std::move(struck)) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (mob.aiTime() < nextSearch)
            return false;
        nextSearch = mob.aiTime() + 10 + AiMath::randomInt(10);
        victim = findVictim();
        return victim != nullptr;
    }
    bool canContinueToUse() override {
        return isValid(victim, searchRange * 1.5f);
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        mob.navigation.moveTo(victim->position, 1, speedModifier);
        mob.setAggressive(true);
        repathIn = 0;
        cooldown = 0;
    }
    void stop() override {
        mob.navigation.stop();
        mob.setAggressive(false);
        victim = nullptr;
    }
    void tick() override {
        if (!isValid(victim, searchRange * 1.5f))
            return;
        mob.lookControl.setLookAt(victim->position.x, victim->position.y + victim->height * 0.8f,
                                  victim->position.z, 30.0f, 30.0f);
        if (--repathIn <= 0) {
            repathIn = 6 + AiMath::randomInt(6);
            mob.navigation.moveTo(victim->position, 1, speedModifier);
        }
        cooldown = std::max(cooldown - 1, 0);
        if (cooldown > 0 || !inReach(*victim))
            return;
        cooldown = mob.attackIntervalTicks;
        float dx = victim->position.x - mob.position.x;
        float dz = victim->position.z - mob.position.z;
        const float length = std::sqrt(dx * dx + dz * dz);
        if (length > 1.0e-4f) {
            dx /= length;
            dz /= length;
        }
        victim->hurt(rollDamage(),
                     Vec3{dx * IronGolemTuning::VictimPushSpeed, IronGolemTuning::VictimLiftSpeed,
                          dz * IronGolemTuning::VictimPushSpeed},
                     false);
        onStrike();
    }

  private:
    Mob& mob;
    float speedModifier;
    float searchRange;
    std::function<float()> rollDamage;
    std::function<void()> onStrike;
    Mob* victim{nullptr};
    long nextSearch{0};
    int repathIn{0};
    int cooldown{0};

    // The registry only holds living Mob objects, so it doubles as a "still exists" check.
    bool isValid(const Mob* other, float range) const {
        if (other == nullptr)
            return false;
        const auto& list = Mob::registry();
        if (std::find(list.begin(), list.end(), other) == list.end())
            return false;
        if (other->dying || other->dead)
            return false;
        return AiMath::horizontalDistanceSqr(mob.position, other->position) <= range * range &&
               std::abs(other->position.y - mob.position.y) < 8.0f;
    }

    Mob* findVictim() const {
        Mob* best = nullptr;
        float bestDistance = searchRange * searchRange;
        for (Mob* other : Mob::registry()) {
            if (other == &mob || !isGolemEnemy(other->mobType()) || !isValid(other, searchRange))
                continue;
            const float distance = AiMath::horizontalDistanceSqr(mob.position, other->position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = other;
            }
        }
        return best;
    }

    bool inReach(const Mob& other) const {
        const float half = mob.width * 0.5f + other.width * 0.5f + IronGolemTuning::AttackReach;
        return AiMath::horizontalDistanceSqr(mob.position, other.position) <= half * half &&
               mob.position.y < other.position.y + other.height &&
               mob.position.y + mob.height > other.position.y;
    }
};

// ---- IronGolem ------------------------------------------------------------------------------
class IronGolem : public Mob {
  public:
    explicit IronGolem(Vec3 feetPosition)
        : Mob(feetPosition, IronGolemTuning::Width, IronGolemTuning::Height,
              IronGolemTuning::Health) {
        movementSpeed = IronGolemTuning::ChaseSpeed;
        followRange = IronGolemTuning::FollowRange;
        eyeHeight = IronGolemTuning::EyeHeight;
        jumpSpeed = IronGolemTuning::JumpSpeed;
        turnSpeed = IronGolemTuning::TurnSpeed;
        attackReach = 1.2f;
        wideBody = true; // 1.4 blocks wide: keep its paths off the walls
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return MobType::IronGolem;
    }

    // main calls this every frame: true when the golem punched the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        if (!takeAttack())
            return false;
        startAttackAnimation();
        return true;
    }
    // Vanilla: 7.5 + 0..15 damage per punch.
    float rollAttackDamage() const {
        return 7.5f + AiMath::randomFloat() * 15.0f;
    }

    void onHurt(bool died) override {
        // Knockback resistance 1: hits never push it.
        knockback = Vec3{0.0f, 0.0f, 0.0f};
        velocity.y = 0.0f;
        pendingSounds.push_back(died ? IronGolemTuning::DeathSound : IronGolemTuning::HurtSound);
        if (!died)
            return;
        const int ingots = 3 + AiMath::randomInt(3); // 3-5
        pendingDrops.push_back({Block::Air, ingots, ToolType::None, 0, CraftItem::IronIngot});
        const int poppies = AiMath::randomInt(3); // 0-2
        if (poppies > 0)
            pendingDrops.push_back({Block::Poppy, poppies, ToolType::None, 0});
    }

    void draw(GLuint shaderProgram) const override {
        const float fraction = health / IronGolemTuning::Health;
        const int crackLevel = fraction < 0.25f ? 3 : fraction < 0.5f ? 2 : fraction < 0.75f ? 1 : 0;
        const SkinModel* model = IronGolemModel::get(crackLevel);
        if (model == nullptr)
            return;

        std::array<float, IronGolemModel::PartCount> angles{};
        std::array<float, IronGolemModel::PartCount> yawAngles{};
        const float blend = dying ? 0.0f : walkBlend;
        const float swing = std::sin(walkPhase) * 38.0f * blend;
        angles[IronGolemModel::RightLeg] = swing;
        angles[IronGolemModel::LeftLeg] = -swing;
        // Arms swing against the legs and hang a little forward while walking.
        angles[IronGolemModel::RightArm] = -swing * 0.8f - 6.0f * blend;
        angles[IronGolemModel::LeftArm] = swing * 0.8f - 6.0f * blend;
        if (attackAnim > 0.0f) {
            // Both arms fly up at the moment of the punch, then come back down.
            const float progress = attackAnim / IronGolemTuning::AttackSeconds; // 1 -> 0
            const float raised = -110.0f * progress * progress;
            angles[IronGolemModel::RightArm] = raised;
            angles[IronGolemModel::LeftArm] = raised;
        }
        angles[IronGolemModel::Head] = dying ? 0.0f : modelHeadPitch();
        yawAngles[IronGolemModel::Head] = dying ? 0.0f : relativeHeadYaw();

        const float progress = deathProgress();
        const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
        const float roll = -90.0f * fall;
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                    yawAngles.data(), nullptr);
    }

  protected:
    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 2.2f;
        attackAnim = std::max(0.0f, attackAnim - deltaTime);
        const int stepIndex = static_cast<int>(walkPhase / IronGolemTuning::Pi);
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            if (grounded && moving)
                pendingSounds.push_back(IronGolemTuning::StepSound);
        }
    }

  private:
    void registerGoals() override {
        // priority: 1 punch the player that hit it, 2 hunt monsters, then stroll / look around
        goalSelector.add<MeleeAttackGoal>(1, *this, 1.0f, true);
        goalSelector.add<AttackNearbyMonstersGoal>(
            2, *this, 1.0f, 16.0f, [this]() { return rollAttackDamage(); },
            [this]() { startAttackAnimation(); });
        goalSelector.add<RandomStrollGoal>(5, *this, IronGolemTuning::StrollModifier);
        goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(8, *this);

        targetSelector.add<HurtByTargetGoal>(1, *this);
    }

    void startAttackAnimation() {
        attackAnim = IronGolemTuning::AttackSeconds;
        pendingSounds.push_back(IronGolemTuning::AttackSound);
    }

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float attackAnim{0.0f};
    int lastStepIndex{0};
};
'''
GOLEM_HPP = GOLEM_HPP.replace("@CAVE_SPIDER@", cave_clause)

SPAWN_ANCHOR = "        // ---- creepers: natural spawn at night, and the explosion when a fuse ends\n"
SPAWN_NEW = r'''        // IRON_GOLEM: a group of 3 or more villagers (within 24 blocks of each other) with no golem
        // within 40 blocks gets a guard. At most 4 golems exist at a time.
        {
            static float golemSpawnTimer = 20.0f;
            golemSpawnTimer -= deltaTime;
            if (golemSpawnTimer <= 0.0f) {
                golemSpawnTimer = 30.0f;
                int golemCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::IronGolem && !entity->dying && !entity->dead)
                        ++golemCount;
                }
                bool spawnedGolem = false;
                for (const auto& villager : entityManager.entities()) {
                    if (spawnedGolem || golemCount >= 4)
                        break;
                    if (villager->mobType() != MobType::Villager || villager->dying || villager->dead)
                        continue;
                    int neighbours = 0;
                    bool guarded = false;
                    for (const auto& other : entityManager.entities()) {
                        if (other->dying || other->dead)
                            continue;
                        const float dx = other->position.x - villager->position.x;
                        const float dz = other->position.z - villager->position.z;
                        const float distanceSquared = dx * dx + dz * dz;
                        if (other->mobType() == MobType::Villager && distanceSquared <= 24.0f * 24.0f)
                            ++neighbours;
                        if (other->mobType() == MobType::IronGolem &&
                            distanceSquared <= 40.0f * 40.0f)
                            guarded = true;
                    }
                    if (guarded || neighbours < 3)
                        continue;
                    std::uniform_int_distribution<int> golemOffset(-8, 8);
                    for (int attempt = 0; attempt < 16 && !spawnedGolem; ++attempt) {
                        const int x = static_cast<int>(std::floor(villager->position.x)) +
                                      golemOffset(naturalMobSpawnRandom);
                        const int z = static_cast<int>(std::floor(villager->position.z)) +
                                      golemOffset(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        const int baseY = static_cast<int>(std::floor(villager->position.y));
                        for (int y = baseY + 2; y >= baseY - 3; --y) {
                            if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                                world.isSolidAtBlock(x, y + 2, z) || !world.isSolidAtBlock(x, y - 1, z))
                                continue; // a golem needs 3 free blocks above solid ground
                            Block here = Block::Air;
                            if (!world.tryGetBlockAtWorld(x, y, z, here) || isWaterBlock(here))
                                break;
                            entityManager.spawn(std::make_unique<IronGolem>(
                                Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                     static_cast<float>(z) + 0.5f}));
                            spawnedGolem = true;
                            ++golemCount;
                            break;
                        }
                    }
                }
            }
        }
''' + SPAWN_ANCHOR

KEY_ANCHOR = "        spawnWolfKeyWasDown = spawnWolfKeyDown;\n"
KEY_NEW = KEY_ANCHOR + r'''        // IRON_GOLEM: V spawns an iron golem where you aim (debug key).
        static bool spawnIronGolemKeyWasDown = false;
        const bool spawnIronGolemKeyDown = glfwGetKey(window, GLFW_KEY_V) == GLFW_PRESS;
        if (spawnIronGolemKeyDown && !spawnIronGolemKeyWasDown && hasTarget && !inventoryOpen &&
            !craftingOpen && !signEditorOpen) {
            entityManager.spawn(std::make_unique<IronGolem>(spawnPoint()));
        }
        spawnIronGolemKeyWasDown = spawnIronGolemKeyDown;
'''

BEE_ANCHOR = ("            if (entity->mobType() == MobType::Bee &&\n"
              "                static_cast<Bee*>(entity.get())->attackPlayer(player.position())) {\n")
GOLEM_ATTACK = r'''            if (entity->mobType() == MobType::IronGolem && // IRON_GOLEM: punch + launch
                static_cast<IronGolem*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position,
                               static_cast<IronGolem*>(entity.get())->rollAttackDamage(), 3.0f);
                player.addImpulse(Vec3{0.0f, 5.0f, 0.0f});
            }
''' + BEE_ANCHOR

PATCHES = {
    ENTITY: [("    Unknown\n};", "    IronGolem, // IRON_GOLEM\n    Unknown\n};")],
    MAIN: [
        ('#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n',
         '#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n'
         '#include "entities/mobs/passive/irongolem/IronGolem.hpp"      // IRON_GOLEM\n'
         '#include "entities/mobs/passive/irongolem/IronGolemModel.hpp" // IRON_GOLEM\n'),
        ('    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n',
         '    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n'
         '    if (!IronGolemModel::initialize()) // IRON_GOLEM\n'
         '        std::cerr << "Iron golem model unavailable\\n";\n'),
        ("    DonkeyModel::shutdown();\n", "    DonkeyModel::shutdown();\n    IronGolemModel::shutdown(); // IRON_GOLEM\n"),
        (BEE_ANCHOR, GOLEM_ATTACK),
        (KEY_ANCHOR, KEY_NEW),
        (SPAWN_ANCHOR, SPAWN_NEW),
    ],
}

results = {}
for path, pairs in PATCHES.items():
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    results[path] = text

os.makedirs(DIR, exist_ok=True)
for path, text in results.items():
    shutil.copy2(path, path + ".bak_iron_golem")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)
for path, content in ((os.path.join(DIR, "IronGolem.hpp"), GOLEM_HPP),
                      (os.path.join(DIR, "IronGolemModel.hpp"), MODEL_HPP)):
    open(path, "w", encoding="utf-8", newline="\n").write(content)
    print("created", path)

# ---- damaged skins: base + crackiness overlay
tex = os.path.join(ROOT, "assets", "textures", "entity", "iron_golem")
base_path = os.path.join(tex, "iron_golem.png")
if not os.path.exists(base_path):
    print(f"NOTE: {base_path} is missing - copy iron_golem.png there.")
else:
    try:
        from PIL import Image
    except ImportError:
        print("NOTE: Pillow missing (pip install pillow): damaged skins not generated "
              "(the golem will just never look cracked).")
    else:
        base = Image.open(base_path).convert("RGBA")
        for level, name in ((1, "low"), (2, "medium"), (3, "high")):
            overlay_path = os.path.join(tex, f"iron_golem_crackiness_{name}.png")
            if not os.path.exists(overlay_path):
                print("NOTE: missing", overlay_path)
                continue
            overlay = Image.open(overlay_path).convert("RGBA")
            if overlay.size != base.size:
                print("NOTE: size mismatch for", overlay_path)
                continue
            out = os.path.join(tex, f"iron_golem_damaged_{level}.png")
            Image.alpha_composite(base, overlay).save(out)
            print("generated", out)

print("\nDone. Press V to spawn a golem; villages with 3+ villagers get one by themselves.")
print("Golem sounds are placeholders (zombie sounds): see IronGolemTuning in IronGolem.hpp.")
