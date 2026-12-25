#!/usr/bin/env python3
"""apply_snowman.py - adds the SNOWMAN: a small golem that throws snowballs at monsters.

Usage: python3 apply_snowman.py [project_root]        (run AFTER apply_projectile_rules.py)

Design: an original snowman (stacked snowballs, carrot nose, coal eyes, top hat, stick arms). The
model and the texture are generated here (nothing copied from the original game); the layout is
written down in SnowmanModel.hpp, so you can paint your own skin over it later.

  * 4 health, 0.6 x 1.7 hitbox, wanders, looks at the player, is peaceful toward him
  * throws a snowball every second at the nearest monster within 10 blocks (zombie, skeleton,
    spider, slime, witch, creeper, pillager ...); a snowball hurts for 0 but knocks the monster back
  * leaves a layer of snow behind it (not in deserts)
  * melts: 1 damage per second in water or in a desert

Creates (header-only): src/entities/mobs/passive/snowman/Snowman.hpp, SnowmanModel.hpp
Patches (backups *.bak_snowman): Entity.hpp, MobSound.hpp, SoundManager.cpp, ProjectileRules.hpp,
Arrow.hpp, Arrow.cpp, main.cpp.  A snowball is an Arrow with setSnowball(true): it flies like an
arrow, ignores the player, melts on blocks and plays no bow sounds.
Textures generated if missing (needs Pillow): assets/textures/entity/snowman/snowman.png (64x64)
and snowball.png (32x32).  Debug spawn key: the first FREE one (the script prints it).
Nothing is written unless EVERY patch matches.
"""
import os
import random
import re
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


def pick_key_anchor(text):
    for name in ("Wolf", "Endermite", "Silverfish", "Cat", "IronGolem", "Mule", "CaveSpider"):
        anchor = f"        spawn{name}KeyWasDown = spawn{name}KeyDown;\n"
        if text.count(anchor) == 1:
            return anchor
    return "        spawnWolfKeyWasDown = spawnWolfKeyDown;\n"


# parts of the model: name, u, v, w, h, d (also used to paint the texture)
PARTS = {
    "lower": (0, 0, 10, 8, 10), "middle": (0, 18, 8, 7, 8), "head": (0, 33, 6, 6, 6),
    "nose": (24, 33, 1, 1, 3), "brim": (0, 45, 8, 1, 8), "hat": (32, 45, 4, 4, 4),
    "armR": (48, 0, 1, 9, 1), "armL": (52, 0, 1, 9, 1),
}

MODEL_HPP = r'''#pragma once

// SNOWMAN model (header-only): an ORIGINAL design, built from boxes in a 64 x 64 skin that
// apply_snowman.py paints (assets/textures/entity/snowman/snowman.png). Skin layout (u, v):
//   lower snowball 10x8x10 at (0,0)    middle 8x7x8 at (0,18)     head 6x6x6 at (0,33)
//   nose 1x1x3 at (24,33)              hat brim 8x1x8 at (0,45)   hat 4x4x4 at (32,45)
//   right arm 1x9x1 at (48,0)          left arm 1x9x1 at (52,0)
// Coordinates: y up with the feet on y = 0, front = +z. Snowman::draw scales the model by 1.25.
// Paint your own skin over the same layout to change the look.

#include "entities/render/SkinModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace SnowmanModel {

enum Part { Lower, Middle, Head, Nose, Brim, HatTop, RightArm, LeftArm, PartCount };

inline constexpr float PixelScale = 1.0f / 16.0f;
inline std::unique_ptr<SkinModel> model;

inline std::vector<ModelPart> makeParts() {
    const Vec3 neck{0.0f, 15.0f, 0.0f};
    std::vector<ModelPart> p(PartCount);
    p[Lower] = {{0.0f, 0.0f, 0.0f}, {-5.0f, 0.0f, -5.0f}, {5.0f, 8.0f, 5.0f}, 0, 0};
    p[Middle] = {{0.0f, 0.0f, 0.0f}, {-4.0f, 8.0f, -4.0f}, {4.0f, 15.0f, 4.0f}, 0, 18};
    p[Head] = {neck, {-3.0f, 0.0f, -3.0f}, {3.0f, 6.0f, 3.0f}, 0, 33};
    // The nose and the hat follow the head (same pivot, parent = Head).
    p[Nose] = {neck, {-0.5f, 2.0f, 3.0f}, {0.5f, 3.0f, 6.0f}, 24, 33, 0.0f, false, 1.0f, Head};
    p[Brim] = {neck, {-4.0f, 6.0f, -4.0f}, {4.0f, 7.0f, 4.0f}, 0, 45, 0.0f, false, 1.0f, Head};
    p[HatTop] = {neck, {-2.0f, 7.0f, -2.0f}, {2.0f, 11.0f, 2.0f}, 32, 45, 0.0f, false, 1.0f, Head};
    p[RightArm] = {{-4.0f, 12.0f, 0.0f}, {-0.5f, -8.0f, -0.5f}, {0.5f, 1.0f, 0.5f}, 48, 0};
    p[LeftArm] = {{4.0f, 12.0f, 0.0f}, {-0.5f, -8.0f, -0.5f}, {0.5f, 1.0f, 0.5f}, 52, 0};
    return p;
}

inline void shutdown() {
    model.reset();
}

// Call while the OpenGL context is current.
inline bool initialize() {
    shutdown();
    constexpr const char* Path = "assets/textures/entity/snowman/snowman.png";
    model = std::make_unique<SkinModel>(Path, makeParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the snowman skin '" << Path << "'\n";
        model.reset();
        return false;
    }
    return true;
}

inline const SkinModel* get() {
    return model.get();
}

} // namespace SnowmanModel
'''

MOB_HPP = r'''#pragma once

// SNOWMAN (MOBAI-FRAMEWORK, header-only): a small snow golem that guards you with snowballs.
//   * peaceful toward the player; 4 health; wanders and looks at the player
//   * throws a snowball every second at the nearest monster within 10 blocks. A snowball is an Arrow
//     with setSnowball(true): main spawns it (takeThrow), ProjectileRules lets it hit monsters, it
//     deals no damage but knocks them back
//   * leaves a layer of snow behind it; melts (1 damage per second) in water or in a desert

#include "biomes/Biome.hpp"
#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/skeleton/Arrow.hpp" // ArrowPhysics
#include "entities/mobs/passive/snowman/SnowmanModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

// Monsters the snowman throws at.
inline bool isSnowmanTarget(MobType kind) {
    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||
           kind == MobType::Slime || kind == MobType::Witch || kind == MobType::Creeper ||
           kind == MobType::Pillager@EXTRA_TARGETS@;
}

class Snowman : public Mob {
  public:
    static constexpr float BallSpeed = 18.0f; // blocks per second

    explicit Snowman(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.7f, 4.0f) {
        movementSpeed = 3.2f;
        followRange = 12.0f;
        eyeHeight = 1.5f;
        jumpSpeed = 7.5f;
        turnSpeed = 240.0f;
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return MobType::Snowman;
    }

    // The attack goal calls this; main collects the snowball with takeThrow() and spawns it.
    void throwAt(Vec3 targetFeet, float aimHeight) {
        const float yawRadians = yaw / 57.29577951f;
        const Vec3 eye = eyePosition();
        shotOrigin = {eye.x + std::sin(yawRadians) * 0.4f, eye.y - 0.1f,
                      eye.z + std::cos(yawRadians) * 0.4f};
        const float dx = targetFeet.x - shotOrigin.x;
        const float dy = targetFeet.y + aimHeight - shotOrigin.y;
        const float dz = targetFeet.z - shotOrigin.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        const float flightTime = std::max(0.1f, distance / BallSpeed);
        const float spread = 0.03f * BallSpeed;
        shotVelocity = {dx / flightTime + AiMath::randomRange(-spread, spread),
                        dy / flightTime + 0.5f * ArrowPhysics::Gravity * flightTime +
                            AiMath::randomRange(-spread, spread),
                        dz / flightTime + AiMath::randomRange(-spread, spread)};
        shotPending = true;
        throwAnim = 0.4f;
        pendingSounds.push_back(MobSound::SnowmanThrow);
    }
    bool takeThrow(Vec3& origin, Vec3& velocityOut) {
        if (!shotPending)
            return false;
        shotPending = false;
        origin = shotOrigin;
        velocityOut = shotVelocity;
        return true;
    }

    void onHurt(bool died) override {
        pendingSounds.push_back(died ? MobSound::SnowmanDeath : MobSound::SnowmanHurt);
    }

    void draw(GLuint shaderProgram) const override {
        const SkinModel* skin = SnowmanModel::get();
        if (skin == nullptr)
            return;
        std::array<float, SnowmanModel::PartCount> angles{};
        std::array<float, SnowmanModel::PartCount> yawAngles{};
        std::array<float, SnowmanModel::PartCount> rollAngles{};
        const float blend = dying ? 0.0f : walkBlend;
        const float swing = std::sin(walkPhase) * 12.0f * blend;
        // arms hang out sideways like sticks (roll), swing a little while walking
        rollAngles[SnowmanModel::RightArm] = -38.0f;
        rollAngles[SnowmanModel::LeftArm] = 38.0f;
        angles[SnowmanModel::RightArm] = swing;
        angles[SnowmanModel::LeftArm] = -swing;
        if (throwAnim > 0.0f) { // the right arm flings forward and up
            const float progress = throwAnim / 0.4f; // 1 -> 0
            angles[SnowmanModel::RightArm] = -100.0f * std::sin(progress * 3.14159265f);
        }
        angles[SnowmanModel::Head] = dying ? 0.0f : modelHeadPitch();
        yawAngles[SnowmanModel::Head] = dying ? 0.0f : relativeHeadYaw();

        const float progress = deathProgress();
        const float roll = -90.0f * std::sqrt(std::min(1.0f, progress * 1.6f));
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        constexpr float Scale = 1.25f;
        skin->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                   yawAngles.data(), rollAngles.data(), 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                   Vec3{0.0f, 0.0f, 0.0f}, Vec3{Scale, Scale, Scale});
    }

  protected:
    void frameStart(World& world, float deltaTime) override {
        // melting: water or a desert hurts it once per second
        const int blockX = static_cast<int>(std::floor(position.x));
        const int blockZ = static_cast<int>(std::floor(position.z));
        const bool desert = world.biomeAtWorld(blockX, blockZ) == BiomeType::Desert;
        if (isInWater() || desert) {
            meltTimer += deltaTime;
            if (meltTimer >= 1.0f) {
                meltTimer -= 1.0f;
                hurt(1.0f, {0.0f, 0.0f, 0.0f});
            }
        } else {
            meltTimer = 0.0f;
        }
        // the snow trail
        trailTimer -= deltaTime;
        if (trailTimer <= 0.0f && !dying && !desert) {
            trailTimer = 0.3f;
            leaveSnow(world);
        }
    }

    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 8.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 3.0f;
        throwAnim = std::max(0.0f, throwAnim - deltaTime);
    }

  private:
    void registerGoals() override; // below, after the goal

    void leaveSnow(World& world) {
        if (!grounded)
            return;
        const int x = static_cast<int>(std::floor(position.x));
        const int y = static_cast<int>(std::floor(position.y + 0.05f));
        const int z = static_cast<int>(std::floor(position.z));
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, here) || here != Block::Air)
            return;
        Block below = Block::Air;
        if (!world.isSolidAtBlock(x, y - 1, z) || !world.tryGetBlockAtWorld(x, y - 1, z, below) ||
            isWaterBlock(below) || below == Block::SnowLayer)
            return;
        world.setBlockAtWorld(x, y, z, Block::SnowLayer);
    }

    float meltTimer{0.0f};
    float trailTimer{0.5f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float throwAnim{0.0f};
    bool shotPending{false};
    Vec3 shotOrigin{0.0f, 0.0f, 0.0f};
    Vec3 shotVelocity{0.0f, 0.0f, 0.0f};
};

// Throws a snowball at the nearest monster (10 blocks) every second; comes closer when it is
// farther than 7 blocks.
class SnowballAttackGoal : public Goal {
  public:
    SnowballAttackGoal(Snowman& owner, float speed, float range)
        : snowman(owner), speedModifier(speed), attackRange(range) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (snowman.aiTime() < nextSearch)
            return false;
        nextSearch = snowman.aiTime() + 10 + AiMath::randomInt(10);
        target = findTarget();
        return target != nullptr;
    }
    bool canContinueToUse() override {
        return isValid(target, attackRange * 1.3f);
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        cooldown = 10;
        repathIn = 0;
    }
    void stop() override {
        snowman.navigation.stop();
        target = nullptr;
    }
    void tick() override {
        if (!isValid(target, attackRange * 1.3f))
            return;
        snowman.lookControl.setLookAt(target->position.x, target->position.y + target->height * 0.6f,
                                      target->position.z, 30.0f, 30.0f);
        const float distanceSqr = AiMath::horizontalDistanceSqr(snowman.position, target->position);
        if (distanceSqr > 7.0f * 7.0f) {
            if (--repathIn <= 0) {
                repathIn = 8;
                snowman.navigation.moveTo(target->position, 4, speedModifier);
            }
        } else {
            snowman.navigation.stop();
        }
        cooldown = std::max(cooldown - 1, 0);
        if (cooldown <= 0 && distanceSqr <= attackRange * attackRange) {
            snowman.throwAt(target->position, target->height * 0.6f);
            cooldown = 20;
        }
    }

  private:
    Snowman& snowman;
    float speedModifier;
    float attackRange;
    Mob* target{nullptr};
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
        return AiMath::horizontalDistanceSqr(snowman.position, other->position) <= range * range &&
               std::abs(other->position.y - snowman.position.y) < 6.0f;
    }

    Mob* findTarget() const {
        Mob* best = nullptr;
        float bestDistance = attackRange * attackRange;
        for (Mob* other : Mob::registry()) {
            if (other == &snowman || !isSnowmanTarget(other->mobType()) ||
                !isValid(other, attackRange))
                continue;
            const float distance = AiMath::horizontalDistanceSqr(snowman.position, other->position);
            if (distance < bestDistance) {
                bestDistance = distance;
                best = other;
            }
        }
        return best;
    }
};

inline void Snowman::registerGoals() {
    constexpr float StrollModifier = 1.0f / 3.2f;
    goalSelector.add<SnowballAttackGoal>(2, *this, 1.0f, 10.0f);
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 6.0f);
    goalSelector.add<RandomLookAroundGoal>(7, *this);
}
'''

# ------------------------------------------------------------------ locate everything
DIR = os.path.join(ROOT, "src", "entities", "mobs", "passive", "snowman")
NEW_FILES = {os.path.join(DIR, "SnowmanModel.hpp"): MODEL_HPP}
ENTITY = find("Entity.hpp")
MOB_SOUND = find("MobSound.hpp")
SOUND_MANAGER = find("SoundManager.cpp")
RULES = find("ProjectileRules.hpp")
ARROW_HPP = find("Arrow.hpp")
ARROW_CPP = find("Arrow.cpp")
MAIN = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(MAIN):
    sys.exit(f"ERROR: {MAIN} not found (run this from the project root)")
for path in [os.path.join(DIR, "Snowman.hpp")] + list(NEW_FILES):
    if os.path.exists(path):
        sys.exit(f"Already applied ({path} exists). Nothing changed.")

entity_text = open(ENTITY, encoding="utf-8").read()
extra = "".join(f" ||\n           kind == MobType::{n}" for n in ("CaveSpider", "Silverfish", "Endermite")
                if re.search(r"\b" + n + r"\b", entity_text))
NEW_FILES[os.path.join(DIR, "Snowman.hpp")] = MOB_HPP.replace("@EXTRA_TARGETS@", extra)
extra_rules = "".join(f" ||\n           kind == MobType::{n}" for n in ("CaveSpider", "Silverfish", "Endermite")
                      if re.search(r"\b" + n + r"\b", entity_text))

main_text = open(MAIN, encoding="utf-8").read()
if "MobType shooter{MobType::Unknown}; // PROJECTILE_RULES" not in main_text:
    sys.exit("ERROR: run apply_projectile_rules.py first (main.cpp has no PROJECTILE_RULES yet).")
CANDIDATES = ["J", "SEMICOLON", "LEFT_BRACKET", "GRAVE_ACCENT", "HOME", "END", "INSERT", "DELETE",
              "PAGE_UP", "PAGE_DOWN"]
free = [k for k in CANDIDATES if not re.search(r"GLFW_KEY_" + k + r"\b", main_text)]
if not free:
    sys.exit("ERROR: no free debug key found in main.cpp. Nothing changed.")
KEY = free[0]
KEY_ANCHOR = pick_key_anchor(main_text)

mob_sound_text = open(MOB_SOUND, encoding="utf-8").read()
mob_sound_pairs = [("    Count\n};", "    // SNOWMAN_SOUNDS\n    SnowmanHurt,\n    SnowmanDeath,\n    SnowmanThrow,\n    Count\n};")]
if "enum class MobSound : std::uint8_t {" in mob_sound_text:
    mob_sound_pairs.insert(0, ("enum class MobSound : std::uint8_t {", "enum class MobSound : std::uint16_t {"))

KEY_NEW = KEY_ANCHOR + f'''        // SNOWMAN: {KEY} spawns a snowman where you aim (debug key).
        static bool spawnSnowmanKeyWasDown = false;
        const bool spawnSnowmanKeyDown = glfwGetKey(window, GLFW_KEY_{KEY}) == GLFW_PRESS;
        if (spawnSnowmanKeyDown && !spawnSnowmanKeyWasDown && hasTarget && !inventoryOpen &&
            !craftingOpen && !signEditorOpen) {{
            entityManager.spawn(std::make_unique<Snowman>(spawnPoint()));
        }}
        spawnSnowmanKeyWasDown = spawnSnowmanKeyDown;
'''
ZOMBIE_BRANCH = "                } else if (entity->mobType() == MobType::Zombie) { // REDSTONE_DROWNED_TRIDENT\n"
SNOW_BRANCH = r'''                } else if (entity->mobType() == MobType::Snowman) { // SNOWMAN: throws snowballs
                    Vec3 ballOrigin{0.0f, 0.0f, 0.0f};
                    Vec3 ballVelocity{0.0f, 0.0f, 0.0f};
                    if (static_cast<Snowman*>(entity.get())->takeThrow(ballOrigin, ballVelocity)) {
                        arrowLaunches.push_back(
                            {ballOrigin, ballVelocity, false, false, MobType::Snowman, true});
                    }
''' + ZOMBIE_BRANCH

PATCHES = {
    ENTITY: [("    Unknown\n};", "    Snowman, // SNOWMAN\n    Unknown\n};")],
    MOB_SOUND: mob_sound_pairs,
    SOUND_MANAGER: [
        ("    case MobSound::Count:\n        break;\n",
         "    // SNOWMAN_SOUNDS\n"
         "    case MobSound::SnowmanHurt: return 1.0f;\n"
         "    case MobSound::SnowmanDeath: return 1.0f;\n"
         "    case MobSound::SnowmanThrow: return 0.7f;\n"
         "    case MobSound::Count:\n        break;\n"),
        ("    };\n    for (const Source& source : sources) {\n",
         "        // SNOWMAN_SOUNDS (every file is optional)\n"
         '        {MobSound::SnowmanHurt, "entities/snowman", numberedNames("hurt", 4)},\n'
         '        {MobSound::SnowmanDeath, "entities/snowman", numberedNames("death", 3)},\n'
         '        {MobSound::SnowmanThrow, "entities/snowman", numberedNames("throw", 4)},\n'
         "    };\n    for (const Source& source : sources) {\n"),
    ],
    RULES: [
        ("// May a projectile shot by",
         "// Monsters a snowman fights.\n"
         "inline bool isMonster(MobType kind) {\n"
         "    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||\n"
         "           kind == MobType::Slime || kind == MobType::Witch || kind == MobType::Creeper ||\n"
         "           kind == MobType::Pillager" + extra_rules + ";\n}\n\n// May a projectile shot by"),
        ("    case MobType::Zombie: // a trident thrown by a drowned\n        return victim == MobType::IronGolem;\n",
         "    case MobType::Zombie: // a trident thrown by a drowned\n        return victim == MobType::IronGolem;\n"
         "    case MobType::Snowman: // a snowball knocks any monster back\n        return isMonster(victim);\n"),
        ("    case MobType::Pillager:\n        return 4.0f;\n",
         "    case MobType::Pillager:\n        return 4.0f;\n    case MobType::Snowman: // snowballs only knock back\n        return 0.0f;\n"),
    ],
    ARROW_HPP: [
        ("    MobType shooterType() const {\n        return shooter;\n    }\n",
         "    MobType shooterType() const {\n        return shooter;\n    }\n"
         "    // SNOWMAN: a snowball flies like an arrow but ignores the player, melts on blocks, no bow sound.\n"
         "    void setSnowball(bool on) {\n        snowball = on;\n    }\n"
         "    bool isSnowball() const {\n        return snowball;\n    }\n"),
        ("  private:\n    bool playerShot{false};\n",
         "  private:\n    void updateFlight(World& world, Vec3 playerPosition, float deltaTime); // SNOWMAN\n"
         "    bool snowball{false};\n    bool playerShot{false};\n"),
    ],
    ARROW_CPP: [
        ("void Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {\n    previousPosition = position; // PLAYER_BOW\n",
         "void Arrow::update(World& world, Vec3 playerPosition, float deltaTime) {\n"
         "    updateFlight(world, playerPosition, deltaTime);\n"
         "    if (snowball) { // SNOWMAN: a snowball melts where it lands and makes no bow sounds\n"
         "        pendingSounds.clear();\n"
         "        if (stuck && !hit) {\n            hit = true;\n            hitTaken = true;\n            endAge = age;\n        }\n"
         "    }\n}\n\n"
         "void Arrow::updateFlight(World& world, Vec3 playerPosition, float deltaTime) {\n"
         "    previousPosition = position; // PLAYER_BOW\n"),
        ("        if (!playerShot // PLAYER_BOW\n", "        if (!playerShot && !snowball // PLAYER_BOW\n"),
        ("std::unique_ptr<SkinModel> tridentModel;\nbool tridentModelTried = false;\n",
         "std::unique_ptr<SkinModel> tridentModel;\nbool tridentModelTried = false;\n"
         "std::unique_ptr<SkinModel> snowballModel; // SNOWMAN\nbool snowballModelTried = false;\n"),
        ("    return tridentModel.get();\n}\n} // namespace\n",
         "    return tridentModel.get();\n}\n\n"
         "// SNOWMAN: a 3 x 3 x 3 white cube (texture 32 x 32)\n"
         "const SkinModel* getSnowballModel() {\n"
         "    if (!snowballModelTried) {\n"
         "        snowballModelTried = true;\n"
         "        std::vector<ModelPart> parts(1);\n"
         "        parts[0] = {{0.0f, 0.0f, 0.0f}, {-1.5f, -1.5f, -1.5f}, {1.5f, 1.5f, 1.5f}, 0, 0};\n"
         '        const char* path = "assets/textures/entity/snowman/snowball.png";\n'
         "        auto model = std::make_unique<SkinModel>(path, parts, 1.0f / 16.0f);\n"
         "        if (model->isValid())\n            snowballModel = std::move(model);\n"
         "        else\n            std::cerr << \"Could not load the snowball skin '\" << path << \"'\\n\";\n"
         "    }\n    return snowballModel.get();\n}\n} // namespace\n"),
        ("void Arrow::releaseTridentModel() {\n    tridentModel.reset();\n}\n",
         "void Arrow::releaseTridentModel() {\n    tridentModel.reset();\n    snowballModel.reset(); // SNOWMAN\n"
         "    snowballModelTried = false;\n}\n"),
        ("void Arrow::draw(GLuint shaderProgram) const {\n    if (trident && !hit) { // REDSTONE_TRIDENT_MODEL\n",
         "void Arrow::draw(GLuint shaderProgram) const {\n"
         "    if (snowball) { // SNOWMAN\n"
         "        if (hit)\n            return;\n"
         "        if (const SkinModel* ball = getSnowballModel()) {\n"
         "            std::array<float, 1> ballAngles{};\n"
         "            ball->draw(shaderProgram, position, 0.0f, ballAngles.data(), ballAngles.size());\n"
         "        }\n        return;\n    }\n"
         "    if (trident && !hit) { // REDSTONE_TRIDENT_MODEL\n"),
    ],
    MAIN: [
        ('#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n',
         '#include "entities/mobs/passive/donkey/DonkeyModel.hpp"\n'
         '#include "entities/mobs/passive/snowman/Snowman.hpp"      // SNOWMAN\n'
         '#include "entities/mobs/passive/snowman/SnowmanModel.hpp" // SNOWMAN\n'),
        ('    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n',
         '    if (!DonkeyModel::initialize())\n        std::cerr << "Donkey model unavailable\\n";\n'
         '    if (!SnowmanModel::initialize()) // SNOWMAN\n'
         '        std::cerr << "Snowman model unavailable\\n";\n'),
        ("    DonkeyModel::shutdown();\n", "    DonkeyModel::shutdown();\n    SnowmanModel::shutdown(); // SNOWMAN\n"),
        ("                MobType shooter{MobType::Unknown}; // PROJECTILE_RULES\n            };\n",
         "                MobType shooter{MobType::Unknown}; // PROJECTILE_RULES\n"
         "                bool snowball{false};              // SNOWMAN\n            };\n"),
        (ZOMBIE_BRANCH, SNOW_BRANCH),
        ("                    launch.shooter, ProjectileRules::arrowDamage(launch.shooter, launch.trident));\n",
         "                    launch.shooter, ProjectileRules::arrowDamage(launch.shooter, launch.trident));\n"
         "                strayArrow->setSnowball(launch.snowball); // SNOWMAN\n"),
        (KEY_ANCHOR, KEY_NEW),
    ],
}

results = {}
for path, pairs in PATCHES.items():
    if os.path.exists(path + ".bak_snowman"):
        sys.exit(f"Already applied ({path}.bak_snowman exists). Nothing changed.")
    text = open(path, encoding="utf-8").read()
    for old, new in pairs:
        if text.count(old) != 1:
            sys.exit(f"ERROR in {path}: expected 1 match, found {text.count(old)} for:\n{old}\n"
                     "Nothing was changed.")
        text = text.replace(old, new)
    results[path] = text

os.makedirs(DIR, exist_ok=True)
for path, text in results.items():
    shutil.copy2(path, path + ".bak_snowman")
    open(path, "w", encoding="utf-8", newline="\n").write(text)
    print("patched", path)
for path, content in NEW_FILES.items():
    open(path, "w", encoding="utf-8", newline="\n").write(content)
    print("created", path)


# ------------------------------------------------------------------ textures (original art)
def face_rects(u, v, w, h, d):
    return {"top": (u + d, v, u + d + w, v + d), "bottom": (u + d + w, v, u + d + 2 * w, v + d),
            "right": (u, v + d, u + d, v + d + h), "front": (u + d, v + d, u + d + w, v + d + h),
            "left": (u + d + w, v + d, u + 2 * d + w, v + d + h),
            "back": (u + 2 * d + w, v + d, u + 2 * d + 2 * w, v + d + h)}


tex = os.path.join(ROOT, "assets", "textures", "entity", "snowman")
skin_path = os.path.join(tex, "snowman.png")
ball_path = os.path.join(tex, "snowball.png")
if os.path.exists(skin_path) and os.path.exists(ball_path):
    print("textures already exist")
else:
    try:
        from PIL import Image
    except ImportError:
        print(f"NOTE: Pillow missing (pip install pillow): put snowman.png (64x64) and snowball.png "
              f"(32x32) in {tex} by hand.")
    else:
        os.makedirs(tex, exist_ok=True)
        rng = random.Random(7)

        def fill(img, rect, colour, noise=8):
            for y in range(rect[1], rect[3]):
                for x in range(rect[0], rect[2]):
                    s = rng.randint(-noise, noise)
                    img.putpixel((x, y), tuple(max(0, min(255, c + s)) for c in colour) + (255,))

        if not os.path.exists(skin_path):
            skin = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            SNOW, SNOW_DARK = (238, 243, 250), (205, 216, 232)
            for name in ("lower", "middle", "head"):
                for face, rect in face_rects(*PARTS[name]).items():
                    fill(skin, rect, SNOW_DARK if face == "bottom" else SNOW)
            for face, rect in face_rects(*PARTS["nose"]).items():
                fill(skin, rect, (232, 118, 30), 6)
            for face, rect in face_rects(*PARTS["brim"]).items():
                fill(skin, rect, (34, 34, 40), 4)
            for face, rect in face_rects(*PARTS["hat"]).items():
                fill(skin, rect, (34, 34, 40), 4)
                if face in ("front", "back", "left", "right"):  # a red band at the bottom
                    for x in range(rect[0], rect[2]):
                        skin.putpixel((x, rect[3] - 1), (150, 36, 36, 255))
            for name in ("armR", "armL"):
                for face, rect in face_rects(*PARTS[name]).items():
                    fill(skin, rect, (112, 78, 42), 10)
            COAL = (28, 28, 32, 255)
            head = face_rects(*PARTS["head"])["front"]          # 6 x 6: two eyes and a smile
            for dx, dy in ((1, 2), (4, 2), (0, 4), (1, 5), (2, 5), (3, 5), (4, 5), (5, 4)):
                skin.putpixel((head[0] + dx, head[1] + dy), COAL)
            mid = face_rects(*PARTS["middle"])["front"]         # 8 x 7: three coal buttons
            for dy in (1, 3, 5):
                for dx in (3, 4):
                    skin.putpixel((mid[0] + dx, mid[1] + dy), COAL)
            skin.save(skin_path)
            print("generated", skin_path)
        if not os.path.exists(ball_path):
            ball = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
            fill(ball, (0, 0, 12, 6), (244, 248, 253), 6)
            ball.save(ball_path)
            print("generated", ball_path)

print(f"\nDone. Debug key: {KEY} spawns a snowman. Rebuild the whole project (MobSound.hpp changed).")
print("Sounds (optional): assets/audio/entities/snowman/ hurt1-4, death1-3, throw1-4 .ogg")
