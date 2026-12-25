#!/usr/bin/env python3
"""
apply_spider_fix.py - fixes the spider's look, leg animation and AI.

Run from the project root (the folder that contains src/):

    python3 apply_spider_fix.py            # apply
    python3 apply_spider_fix.py --revert   # restore the original files

What was wrong, and what changes

  LOOK  (SpiderModel.cpp)
    * The head overlapped the neck (it must sit IN FRONT of it) -> fixed.
    * The head used skin row v=0, vanilla uses v=4 -> fixed.
    * The legs were 14 px long (vanilla 16) so their texture was cut -> fixed.
    * The body was 2 px too low and the legs started at the wrong height.
    * Legs are now the vanilla layout: 4 per side, spread forward/backward.

  ANIMATION  (SkinModel.hpp/.cpp + Spider.cpp)
    * The old code rotated each leg around X. A leg lying along X does not
      change when you rotate it around X, so the legs never moved.
      SkinModel::draw now accepts an optional per-part yaw and roll (the other
      mobs are not affected - the new arguments are optional).
    * Vanilla walk cycle: legs sweep forward/back and lift in pairs, and the
      phase follows the distance really walked, so the feet do not slide.

  AI  (Spider.cpp / Spider.hpp)
    * Removed the random hopping while walking.
    * Leap attack: when hunting and the player is 2-4 blocks away it pounces.
    * Wall climbing: when it walks into a wall it climbs it, like vanilla.
    * It always turns to face the player while hunting.

If the result looks mirrored, see the two constants LegYawSign / LegRollSign at
the top of src/entities/mobs/hostile/spider/Spider.cpp.

Nothing is written unless EVERY check matches. Originals go to .spider_backup/.
"""
import pathlib
import shutil
import sys

ROOT = pathlib.Path(".")
SRC = ROOT / "src"
SPIDER_DIR = SRC / "entities" / "mobs" / "hostile" / "spider"
RENDER_DIR = SRC / "entities" / "render"
BACKUP = ROOT / ".spider_backup"

TARGETS = {
    "Spider.hpp": SPIDER_DIR / "Spider.hpp",
    "Spider.cpp": SPIDER_DIR / "Spider.cpp",
    "SpiderModel.cpp": SPIDER_DIR / "SpiderModel.cpp",
    "SkinModel.hpp": RENDER_DIR / "SkinModel.hpp",
    "SkinModel.cpp": RENDER_DIR / "SkinModel.cpp",
}


class PatchError(Exception):
    pass


def sub(text, old, new, name):
    found = text.count(old)
    if found != 1:
        first = old.strip().splitlines()[0][:90]
        raise PatchError(f"{name}: expected 1 match but found {found} for:\n    {first}")
    return text.replace(old, new)


def require(text, marker, name):
    if marker not in text:
        raise PatchError(f"{name}: expected to find `{marker}` - the file differs from "
                         f"what this script expects (or the patch is already applied).")


# =========================================================================
# SpiderModel.cpp (rewritten)
# =========================================================================
SPIDER_MODEL_CPP = r'''#include "entities/mobs/hostile/spider/SpiderModel.hpp"

#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// Vanilla spider proportions (skin 64x32; +Z is forward, -X is the spider's right).
// The body floats 9 pixels above the ground. Every leg is a 16x2x2 stick that starts
// at the body; Spider::draw tilts it down so that the tip touches the floor.
constexpr float BodyHeight = 9.0f;

ModelPart rightLeg(float z) {
    return {{-4.0f, BodyHeight, z}, {-15.0f, -1.0f, -1.0f}, {1.0f, 1.0f, 1.0f}, 18, 0};
}

ModelPart leftLeg(float z) {
    return {{4.0f, BodyHeight, z}, {-1.0f, -1.0f, -1.0f}, {15.0f, 1.0f, 1.0f}, 18, 0};
}

}

namespace SpiderModel {

bool initialize() {
    std::vector<ModelPart> parts(PartCount);

    // Head in FRONT of the neck (z 3..11), abdomen BEHIND it (z -15..-3).
    parts[Head] = {{0.0f, BodyHeight, 3.0f}, {-4.0f, -4.0f, 0.0f},
                   {4.0f, 4.0f, 8.0f}, 32, 4};
    parts[Thorax] = {{0.0f, BodyHeight, 0.0f}, {-3.0f, -3.0f, -3.0f},
                     {3.0f, 3.0f, 3.0f}, 0, 0};
    parts[Abdomen] = {{0.0f, BodyHeight, -9.0f}, {-5.0f, -4.0f, -6.0f},
                      {5.0f, 4.0f, 6.0f}, 0, 12};

    parts[FrontRightLeg] = rightLeg(1.0f);
    parts[FrontLeftLeg] = leftLeg(1.0f);
    parts[MidFrontRightLeg] = rightLeg(0.0f);
    parts[MidFrontLeftLeg] = leftLeg(0.0f);
    parts[MidBackRightLeg] = rightLeg(-1.0f);
    parts[MidBackLeftLeg] = leftLeg(-1.0f);
    parts[BackRightLeg] = rightLeg(-2.0f);
    parts[BackLeftLeg] = leftLeg(-2.0f);

    model = std::make_unique<SkinModel>(
        "assets/textures/entity/spider/spider.png", std::move(parts), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the spider skin\n";
        model.reset();
        return false;
    }
    return true;
}

void shutdown() { model.reset(); }

const SkinModel* get() { return model.get(); }

}
'''

# =========================================================================
# Spider.cpp (rewritten)
# =========================================================================
SPIDER_CPP = r'''#include "entities/mobs/hostile/spider/Spider.hpp"

#include "entities/core/EntityPhysics.hpp"
#include "entities/mobs/hostile/spider/SpiderModel.hpp"
#include "Player.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float WanderSpeed = 1.0f;
constexpr float ChaseSpeed = 3.2f;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float Pi = 3.14159265f;

// Leap attack: a hunting spider pounces when the player is 2-4 blocks away.
constexpr float LeapMinDistance = 2.0f;
constexpr float LeapMaxDistance = 4.0f;
constexpr float LeapUpSpeed = 6.5f;
constexpr float LeapSpeed = 7.5f;
constexpr float LeapDuration = 0.7f;   // upper bound, a landing ends it earlier

// Wall climbing (blocks per second).
constexpr float ClimbSpeed = 3.5f;

// Legs. If the legs point UP instead of down, set LegRollSign to -1.0f.
// If the front legs point backwards, set LegYawSign to -1.0f.
constexpr float LegRollSign = 1.0f;
constexpr float LegYawSign = 1.0f;
constexpr float StepsPerBlock = 3.9f;      // walk-cycle radians per block walked
constexpr float LegSwingDegrees = 23.0f;   // vanilla: 0.4 rad

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

float wrapDegrees(float angle) {
    while (angle > 180.0f) angle -= 360.0f;
    while (angle < -180.0f) angle += 360.0f;
    return angle;
}

// Vanilla spider legs. Angles are for the RIGHT leg; the left leg mirrors them.
// restYaw: + sweeps the tip forward, - backward. restRoll: how far the leg tilts down.
struct LegSetup {
    SpiderModel::Part right;
    SpiderModel::Part left;
    float restYaw;
    float restRoll;
    float phase;
};

constexpr std::array<LegSetup, 4> Legs{{
    {SpiderModel::FrontRightLeg,    SpiderModel::FrontLeftLeg,     45.0f, 45.0f, 1.5f * Pi},
    {SpiderModel::MidFrontRightLeg, SpiderModel::MidFrontLeftLeg,  22.5f, 33.3f, 0.5f * Pi},
    {SpiderModel::MidBackRightLeg,  SpiderModel::MidBackLeftLeg,  -22.5f, 33.3f, Pi},
    {SpiderModel::BackRightLeg,     SpiderModel::BackLeftLeg,     -45.0f, 45.0f, 0.0f},
}};

void poseLegs(float walkPhase, float amount, float* yaw, float* roll) {
    for (const LegSetup& leg : Legs) {
        const float swing = std::cos(walkPhase * 2.0f + leg.phase) * LegSwingDegrees * amount;
        const float lift = std::abs(std::sin(walkPhase + leg.phase)) * LegSwingDegrees * amount;
        const float legYaw = (leg.restYaw + swing) * LegYawSign;
        const float legRoll = (leg.restRoll - lift) * LegRollSign;
        yaw[leg.right] = legYaw;
        roll[leg.right] = legRoll;
        yaw[leg.left] = -legYaw;
        roll[leg.left] = -legRoll;
    }
}

}

Spider::Spider(Vec3 feetPosition) : Entity(feetPosition, 1.4f, 0.9f, 16.0f) {
    yaw = randomRange(-180.0f, 180.0f);
    jumpTimer = randomRange(0.7f, 1.6f);   // leap cooldown
    sayTimer = randomRange(3.0f, 7.0f);
}

void Spider::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SpiderDeath : MobSound::SpiderHurt);
    provokedTimer = 18.0f;
}

bool Spider::attackPlayer(Vec3 playerPosition) {
    if (!nighttimeActive && provokedTimer <= 0.0f) return false;
    if (dying || dead || attackCooldown > 0.0f) return false;
    constexpr float AttackReach = 0.45f;
    const float dx = std::max(
        0.0f, std::abs(position.x - playerPosition.x) - (width + Player::Width) * 0.5f);
    const float dz = std::max(
        0.0f, std::abs(position.z - playerPosition.z) - (width + Player::Width) * 0.5f);
    const float verticalGap = std::max({
        0.0f,
        playerPosition.y - (position.y + height),
        position.y - (playerPosition.y + Player::Height)
    });
    if (dx * dx + dz * dz > AttackReach * AttackReach || verticalGap > 0.25f) {
        return false;
    }
    attackCooldown = 1.4f;
    return true;
}

void Spider::update(World& world, Vec3 playerPosition, float deltaTime) {
    attackCooldown = std::max(0.0f, attackCooldown - deltaTime);
    provokedTimer = std::max(0.0f, provokedTimer - deltaTime);
    jumpTimer = std::max(0.0f, jumpTimer - deltaTime);   // leap cooldown
    if (dying) {
        leapTime = 0.0f;
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }

    Vec3 direction{0.0f, 0.0f, 0.0f};
    bool wantsJump = false;
    const bool angry = nighttimeActive || provokedTimer > 0.0f;
    const bool hunting = angry
        ? chase.update(world, position, EyeHeight, playerPosition, deltaTime,
                       direction, wantsJump)
        : false;
    if (!hunting) direction = wander.update(deltaTime);

    const float toPlayerX = playerPosition.x - position.x;
    const float toPlayerZ = playerPosition.z - position.z;
    const float playerDistance = std::sqrt(toPlayerX * toPlayerX + toPlayerZ * toPlayerZ);

    // ---- leap attack ----
    if (leapTime > 0.0f) {
        leapTime -= deltaTime;
        const bool inAirLongEnough = leapTime < LeapDuration - 0.1f;
        if (inAirLongEnough && (grounded || collidedHorizontally)) leapTime = 0.0f;
    } else if (hunting && grounded && jumpTimer <= 0.0f
               && playerDistance >= LeapMinDistance && playerDistance <= LeapMaxDistance
               && std::abs(playerPosition.y - position.y) < 1.0f) {
        leapDirX = toPlayerX / playerDistance;
        leapDirZ = toPlayerZ / playerDistance;
        leapTime = LeapDuration;
        velocity.y = LeapUpSpeed;
        jumpTimer = randomRange(1.2f, 2.2f);
    }
    const bool leaping = leapTime > 0.0f;

    // ---- movement ----
    const float speed = hunting ? ChaseSpeed : WanderSpeed;
    const bool moving = leaping || direction.x != 0.0f || direction.z != 0.0f;
    if (leaping) {
        velocity.x = leapDirX * LeapSpeed;
        velocity.z = leapDirZ * LeapSpeed;
    } else {
        velocity.x = direction.x * speed;
        velocity.z = direction.z * speed;
    }

    // ---- facing ----
    float faceX = direction.x;
    float faceZ = direction.z;
    if (leaping) {
        faceX = leapDirX;
        faceZ = leapDirZ;
    } else if (hunting && faceX == 0.0f && faceZ == 0.0f && playerDistance > 0.01f) {
        faceX = toPlayerX;   // standing next to the player: keep looking at them
        faceZ = toPlayerZ;
    }
    if (faceX != 0.0f || faceZ != 0.0f) {
        const float targetYaw = std::atan2(faceX, faceZ) * 57.29577951f;
        const float maxTurn = TurnSpeed * deltaTime;
        yaw = wrapDegrees(yaw + std::clamp(
            wrapDegrees(targetYaw - yaw), -maxTurn, maxTurn));
    }

    // ---- climbing / hopping (no more random hops) ----
    climbing = !leaping && moving && collidedHorizontally;
    if (climbing) {
        velocity.y = std::max(velocity.y, ClimbSpeed);
    } else if (!leaping && wantsJump && moving && grounded) {
        velocity.y = JumpSpeed;
    }

    EntityPhysics::step(world, *this, deltaTime);

    // ---- walk animation follows the distance really walked ----
    float moved = 0.0f;
    if (hasLastPosition) {
        moved = std::min(1.0f, std::hypot(position.x - lastX, position.z - lastZ));
    }
    lastX = position.x;
    lastZ = position.z;
    hasLastPosition = true;
    if (climbing) moved = std::max(moved, ClimbSpeed * deltaTime);
    const bool walking = deltaTime > 0.0f && moved / deltaTime > 0.15f;
    walkBlend += ((walking ? 1.0f : 0.0f) - walkBlend)
        * std::min(1.0f, 10.0f * deltaTime);
    if (walking) walkPhase += moved * StepsPerBlock;

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && walking) pendingSounds.push_back(MobSound::SpiderStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SpiderSay);
        sayTimer = hunting ? randomRange(3.0f, 6.0f) : randomRange(7.0f, 14.0f);
    }
}

void Spider::draw(GLuint shaderProgram) const {
    const SkinModel* model = SpiderModel::get();
    if (model == nullptr) return;

    std::array<float, SpiderModel::PartCount> pitch{};
    std::array<float, SpiderModel::PartCount> legYaw{};
    std::array<float, SpiderModel::PartCount> legRoll{};
    // In the air the legs stay almost still, spread out.
    poseLegs(walkPhase, walkBlend * (grounded ? 1.0f : 0.35f),
             legYaw.data(), legRoll.data());

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, pitch.data(), pitch.size(), flash, roll,
                legYaw.data(), legRoll.data());
}
'''

# =========================================================================
# Spider.hpp
# =========================================================================
HPP_OLD = "    int lastStepIndex{0};\n"
HPP_NEW = '''    int lastStepIndex{0};
    float leapTime{0.0f};
    float leapDirX{0.0f};
    float leapDirZ{0.0f};
    float lastX{0.0f};
    float lastZ{0.0f};
    bool hasLastPosition{false};
    bool climbing{false};
'''

# =========================================================================
# SkinModel.hpp / SkinModel.cpp: optional per-part yaw and roll
# =========================================================================
SKIN_HPP_COMMENT_OLD = "    // partAngles: one rotation (degrees, around X) per part, around its pivot.\n"
SKIN_HPP_COMMENT_NEW = (
    "    // partAngles: one rotation (degrees, around X) per part, around its pivot.\n"
    "    // partYaw / partRoll (optional): extra rotation around Y / Z per part, applied\n"
    "    // in the same order as Minecraft (pitch, then yaw, then roll) around the pivot.\n")
SKIN_HPP_SIG_OLD = "              float hurtAmount = 0.0f, float rollDegrees = 0.0f) const;\n"
SKIN_HPP_SIG_NEW = (
    "              float hurtAmount = 0.0f, float rollDegrees = 0.0f,\n"
    "              const float* partYaw = nullptr, const float* partRoll = nullptr) const;\n")

SKIN_CPP_SIG_OLD = "                     float hurtAmount, float rollDegrees) const {\n"
SKIN_CPP_SIG_NEW = (
    "                     float hurtAmount, float rollDegrees,\n"
    "                     const float* partYaw, const float* partRoll) const {\n")
SKIN_CPP_LOOP_OLD = (
    "        const Mat4 local = multiply(translationMatrix(parts[index].pivot * scale),\n"
    + " " * 36 + "rotationXMatrix(angle));\n")
SKIN_CPP_LOOP_NEW = '''        const float yawAngle =
            partYaw != nullptr && index < angleCount ? partYaw[index] : 0.0f;
        const float rollAngle =
            partRoll != nullptr && index < angleCount ? partRoll[index] : 0.0f;
        // Same order as Minecraft: pitch first, then yaw, then roll, around the pivot.
        Mat4 local = translationMatrix(parts[index].pivot * scale);
        if (rollAngle != 0.0f) local = multiply(local, rotationZMatrix(rollAngle));
        if (yawAngle != 0.0f) {
            local = multiply(local, Mat4::translationYaw(Vec3{0.0f, 0.0f, 0.0f}, yawAngle));
        }
        local = multiply(local, rotationXMatrix(angle));
'''


def build():
    texts = {}
    for key, path in TARGETS.items():
        if not path.exists():
            raise PatchError(f"{path} not found - run this from the project root.")
        texts[key] = path.read_text(encoding="utf-8")

    if "leapTime" in texts["Spider.hpp"]:
        raise PatchError("Spider.hpp already contains the leap state - the patch "
                         "looks already applied.")

    require(texts["Spider.cpp"], "std::sin(walkPhase) * 25.0f * walkBlend", "Spider.cpp")
    require(texts["SpiderModel.cpp"], "parts[BackLeftLeg]", "SpiderModel.cpp")

    texts["Spider.hpp"] = sub(texts["Spider.hpp"], HPP_OLD, HPP_NEW, "Spider.hpp")
    texts["Spider.cpp"] = SPIDER_CPP
    texts["SpiderModel.cpp"] = SPIDER_MODEL_CPP

    t = texts["SkinModel.hpp"]
    t = sub(t, SKIN_HPP_COMMENT_OLD, SKIN_HPP_COMMENT_NEW, "SkinModel.hpp")
    t = sub(t, SKIN_HPP_SIG_OLD, SKIN_HPP_SIG_NEW, "SkinModel.hpp")
    texts["SkinModel.hpp"] = t

    t = texts["SkinModel.cpp"]
    t = sub(t, SKIN_CPP_SIG_OLD, SKIN_CPP_SIG_NEW, "SkinModel.cpp")
    t = sub(t, SKIN_CPP_LOOP_OLD, SKIN_CPP_LOOP_NEW, "SkinModel.cpp")
    texts["SkinModel.cpp"] = t
    return texts


def revert():
    if not BACKUP.exists():
        print("No .spider_backup/ folder - nothing to revert.")
        return 1
    for key, path in TARGETS.items():
        saved = BACKUP / key
        if saved.exists():
            shutil.copy2(saved, path)
            print(f"restored  {path}")
    print("Done. Rebuild the project.")
    return 0


def apply():
    if not SRC.is_dir():
        print("Run this from the project root (the folder that contains src/).")
        return 1
    try:
        texts = build()
    except PatchError as error:
        print("PATCH ABORTED - no file was changed.\n" + str(error))
        print("\nA file differs from what this script expects; send me that file.")
        return 1
    BACKUP.mkdir(exist_ok=True)
    for key, path in TARGETS.items():
        shutil.copy2(path, BACKUP / key)
        path.write_text(texts[key], encoding="utf-8")
        print(f"patched   {path}")
    print("\nDone. Rebuild the project (the textures are not touched).")
    return 0


if __name__ == "__main__":
    sys.exit(revert() if "--revert" in sys.argv else apply())
