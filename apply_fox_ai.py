#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_fox_ai.py  -  goal-based Fox: sleeps by day, hunts chickens and rabbits at night
(run apply_mob_ai.py and apply_passive_ai.py first)

The fox after this
  * BY DAY  : strolls; after standing still for 4 s it falls asleep (eyes-closed skin, head
              down) and stays asleep until night, until the player comes within 7 blocks, or
              until it is hurt. It never hunts by day.
  * AT NIGHT: awake. It hunts the nearest chicken or rabbit within 14 blocks (the choice is
              made by EntityManager::updateFoxHunting, which you already have: it covers
              chickens AND rabbits). It runs the prey down along an A* path, pounces from
              2-4 blocks and bites for 2 damage once a second. The prey flees when bitten.
  * ALWAYS  : skittish (runs away for 4 s when the player comes within 7 blocks) and panics
              when hurt; pups never hunt; head turns toward what it looks at.
Hunting speed was raised from 3.4 to 4.2 blocks/s (HuntSpeed at the top of Fox.cpp): a
bitten chicken flees at 3.5, so a fox at 3.4 could not catch it.

Replaced: entities/mobs/passive/fox/Fox.hpp and Fox.cpp (same constructor and public API:
setNighttime, setPrey, isSleeping). main.cpp, EntityManager and FoxModel are NOT touched.
Backups: <file>.foxai.bak            Undo: python3 apply_fox_ai.py --revert
Usage:   python3 apply_fox_ai.py [--src folder] [--dry-run] [--force]
"""
import argparse
import hashlib
import re
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".foxai.bak"

FOX_SOURCES = {
    'entities/mobs/passive/fox/Fox.hpp': r'''#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/fox/FoxModel.hpp"

// Goal-based fox (MOBAI-FRAMEWORK).
//   by day  : strolls, then falls asleep after standing still for a few seconds
//   at night: awake; hunts the nearest chicken or rabbit (EntityManager picks it, see
//             setPrey): runs it down along a path, pounces from 2-4 blocks, bites for 2
//   always  : skittish (runs away when the player comes within 7 blocks) and panics when hurt
class Fox : public PassiveMob {
public:
    explicit Fox(Vec3 feetPosition, bool baby = false,
                 FoxModel::Variant variant = FoxModel::Variant::Red);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override { return MobType::Fox; }

    // main.cpp: foxes sleep during the day and are awake at night.
    void setNighttime(bool night) { nighttime = night; }
    // EntityManager (every frame): the nearest chicken or rabbit, or nullptr.
    // The pointer is only used during the next update().
    void setPrey(Entity* target) { prey = target; }
    bool isSleeping() const { return sleeping; }

    // ---- used by the fox goals (Fox.cpp) ----
    bool isNighttime() const { return nighttime; }
    Entity* currentPrey() const { return prey; }   // valid during update() only
    int idleTicks() const { return idleCount; }
    void setSleeping(bool value) { sleeping = value; }

protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;
    void whileDying(float deltaTime) override;

private:
    void registerGoals() override;

    FoxModel::Variant variant;
    Entity* prey{nullptr};
    bool nighttime{false};
    bool sleeping{false};
    int idleCount{0};          // AI ticks without moving
    float sleepBlend{0.0f};
    float sayTimer{8.0f};
    float sleepSoundTimer{10.0f};
};
''',
    'entities/mobs/passive/fox/Fox.cpp': r'''#include "entities/mobs/passive/fox/Fox.hpp"

#include "entities/ai/Vision.hpp"
#include "entities/mobs/passive/fox/FoxModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <optional>
#include <random>

namespace {

// Speeds in blocks/second. movementSpeed = the panic speed; walking and hunting are fractions.
constexpr float WanderSpeed = 1.4f;
constexpr float FleeSpeed = 5.5f;
constexpr float HuntSpeed = 4.2f;       // was 3.4: a chicken flees at 3.5, so the fox must be faster
constexpr float StrollModifier = WanderSpeed / FleeSpeed;
constexpr float HuntModifier = HuntSpeed / FleeSpeed;
constexpr float FleeSeconds = 4.0f;
constexpr float PlayerFearRange = 7.0f;
constexpr int SleepAfterIdleTicks = 80;  // 4 s standing still by day
constexpr float BiteReach = 0.6f;        // gap between the hitboxes
constexpr float AttackDamage = 2.0f;
constexpr int AttackCooldownTicks = 20;  // 1 s
constexpr float PounceUpSpeed = 6.0f;
constexpr int PounceCooldownTicks = 40;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 300.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

bool preyIsValid(const Entity* prey) { return prey != nullptr && !prey->dying && !prey->dead; }

// ---- SleepGoal: by day, after standing still for a while, sleep until night / danger ----
class SleepGoal : public Goal {
public:
    explicit SleepGoal(Fox& owner) : fox(owner) {
        setFlags(Flag::Move | Flag::Look | Flag::Jump);
    }
    bool canUse() override {
        return !fox.isNighttime() && fox.grounded && !fox.isInWater()
            && fox.idleTicks() >= SleepAfterIdleTicks;
    }
    bool canContinueToUse() override { return !fox.isNighttime() && fox.grounded; }
    void start() override {
        fox.navigation.stop();
        fox.setSleeping(true);
    }
    void stop() override { fox.setSleeping(false); }

private:
    Fox& fox;
};

// ---- HuntGoal: at night, run the prey down and bite it ----
class HuntGoal : public Goal {
public:
    explicit HuntGoal(Fox& owner) : fox(owner) { setFlags(Flag::Move | Flag::Look); }

    bool canUse() override { return active(); }
    bool canContinueToUse() override { return active(); }
    void start() override {
        recalcTicks = 0;
        hasPathedTarget = false;
    }
    void stop() override { fox.navigation.stop(); }
    bool requiresUpdateEveryTick() const override { return true; }

    void tick() override {
        Entity* prey = fox.currentPrey();
        if (!preyIsValid(prey)) return;
        fox.lookControl.setLookAt(prey->position.x, prey->position.y + prey->height * 0.5f,
                                  prey->position.z, 30.0f, 30.0f);

        recalcTicks = std::max(recalcTicks - 1, 0);
        if (recalcTicks <= 0 && (!hasPathedTarget
                                 || AiMath::distanceSqr(prey->position, pathedTarget) >= 1.0f
                                 || AiMath::randomFloat() < 0.05f)) {
            pathedTarget = prey->position;
            hasPathedTarget = true;
            recalcTicks = 4 + AiMath::randomInt(7);
            if (!fox.navigation.moveTo(prey->position, 1, HuntModifier)) recalcTicks += 15;
        }
        // No path (or it ended early) but the prey is close: run straight at it.
        const float dx = prey->position.x - fox.position.x;
        const float dz = prey->position.z - fox.position.z;
        const float distanceSqr = dx * dx + dz * dz;
        if (fox.navigation.isDone() && distanceSqr > 0.81f && distanceSqr < 16.0f) {
            fox.moveControl.setWantedPosition(prey->position.x, fox.position.y,
                                              prey->position.z, HuntModifier);
        }

        cooldown = std::max(cooldown - 1, 0);
        if (cooldown <= 0 && withinBiteRange(*prey)) {
            const float distance = std::sqrt(distanceSqr);
            const float nx = distance > 0.001f ? dx / distance : 0.0f;
            const float nz = distance > 0.001f ? dz / distance : 1.0f;
            prey->hurt(AttackDamage, Vec3{nx * 3.0f, 4.0f, nz * 3.0f});
            cooldown = AttackCooldownTicks;
            fox.pendingSounds.push_back(MobSound::FoxBite);
        }
    }

private:
    Fox& fox;
    Vec3 pathedTarget{0.0f, 0.0f, 0.0f};
    bool hasPathedTarget{false};
    int recalcTicks{0};
    int cooldown{0};

    bool active() const {
        return fox.isNighttime() && !fox.isBaby() && !fox.isSleeping()
            && preyIsValid(fox.currentPrey());
    }

    // The hitboxes are at most BiteReach apart horizontally and overlap vertically.
    bool withinBiteRange(const Entity& prey) const {
        const float gapX = std::max(0.0f, std::abs(prey.position.x - fox.position.x)
                                              - (prey.width + fox.width) * 0.5f);
        const float gapZ = std::max(0.0f, std::abs(prey.position.z - fox.position.z)
                                              - (prey.width + fox.width) * 0.5f);
        const bool verticalOverlap = fox.position.y < prey.position.y + prey.height + 0.3f
            && fox.position.y + fox.height > prey.position.y - 0.3f;
        return gapX <= BiteReach && gapZ <= BiteReach && verticalOverlap;
    }
};

// ---- PounceGoal: leap at the prey from 2-4 blocks (the speed makes the leap land on it) ----
class PounceGoal : public Goal {
public:
    explicit PounceGoal(Fox& owner) : fox(owner) { setFlags(Flag::Move | Flag::Jump); }

    bool canUse() override {
        Entity* prey = fox.currentPrey();
        if (!fox.isNighttime() || fox.isBaby() || fox.isSleeping() || !fox.grounded
            || !preyIsValid(prey) || fox.aiTime() < nextAllowedTick) {
            return false;
        }
        const float distanceSqr = AiMath::distanceSqr(fox.position, prey->position);
        if (distanceSqr < 4.0f || distanceSqr > 16.0f) return false;
        if (std::abs(prey->position.y - fox.position.y) >= 1.2f) return false;
        if (!Vision::canSee(fox.world(), fox.eyePosition(),
                            Vec3{prey->position.x, prey->position.y + prey->height * 0.5f,
                                 prey->position.z})) {
            return false;
        }
        return AiMath::randomInt(reducedTickDelay(5)) == 0;
    }
    bool canContinueToUse() override { return !fox.grounded; }

    void start() override {
        Entity* prey = fox.currentPrey();
        if (preyIsValid(prey)) {
            const float dx = prey->position.x - fox.position.x;
            const float dz = prey->position.z - fox.position.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (distance > 1.0e-4f) {
                constexpr float Gravity = 24.0f;
                const float flightTime = 2.0f * PounceUpSpeed / Gravity;
                const float speed = std::clamp((distance - 0.4f) / flightTime, 3.0f, 7.5f);
                fox.velocity.x = dx / distance * speed;
                fox.velocity.z = dz / distance * speed;
            }
        }
        fox.velocity.y = PounceUpSpeed;
        fox.grounded = false;
        fox.leaping = true;
        nextAllowedTick = fox.aiTime() + PounceCooldownTicks;
    }
    void stop() override { fox.leaping = false; }

private:
    Fox& fox;
    long nextAllowedTick{0};
};

}

Fox::Fox(Vec3 feetPosition, bool baby, FoxModel::Variant skinVariant)
    : PassiveMob(feetPosition, 0.6f, 0.7f, 10.0f), variant(skinVariant) {
    if (baby) startAsBaby();
    movementSpeed = FleeSpeed;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(5.0f, 15.0f);
    sleepSoundTimer = randomRange(6.0f, 15.0f);
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

// The fox's brain: 0 float, 1 panic, 2 sleep (day), 3 pounce, 4 hunt (night), 6 stroll,
// 7 look at the player, 8 look around.
void Fox::registerGoals() {
    addPassiveGoals(StrollModifier, false);
    goalSelector.add<SleepGoal>(2, *this);
    goalSelector.add<PounceGoal>(3, *this);
    goalSelector.add<HuntGoal>(4, *this);
}

void Fox::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::FoxDeath : MobSound::FoxHurt);
    sleeping = false;
    idleCount = 0;
    if (died) return;   // a fox drops nothing
    startPanic(FleeSeconds);
}

void Fox::frameStart(World& world, float deltaTime) {
    (void)world;
    advanceGrowth(deltaTime);
}

// Per AI tick: count the time standing still (-> sleep by day) and be skittish: when the
// player comes within 7 blocks the fox runs away from him (this also wakes it up).
void Fox::customAiStep() {
    PassiveMob::customAiStep();
    idleCount = isMoving() ? 0 : idleCount + 1;

    const Vec3 player = playerFeet();
    const float dx = position.x - player.x;
    const float dz = position.z - player.z;
    if (panicGoal != nullptr && !panicGoal->isPanicking()
        && dx * dx + dz * dz < PlayerFearRange * PlayerFearRange) {
        const Vec3 away = normalize(Vec3{dx, 0.0f, dz});
        panicGoal->trigger(away.x, away.z, static_cast<int>(FleeSeconds * 20.0f));
        sleeping = false;
    }
}

void Fox::whileDying(float deltaTime) {
    (void)deltaTime;
    prey = nullptr;
}

void Fox::afterPhysics(float deltaTime) {
    animate(deltaTime, 3.5f);
    sleepBlend += ((sleeping ? 1.0f : 0.0f) - sleepBlend) * std::min(1.0f, 6.0f * deltaTime);

    if (sleeping) {
        sleepSoundTimer -= deltaTime;
        if (sleepSoundTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FoxSleep);
            sleepSoundTimer = randomRange(10.0f, 25.0f);
        }
    } else {
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(MobSound::FoxSay);
            sayTimer = randomRange(10.0f, 25.0f);
        }
    }
    prey = nullptr;   // the pointer was only valid for this frame
}

void Fox::draw(GLuint shaderProgram) const {
    const bool sleepSkin = sleepBlend > 0.5f;
    const SkinModel* babyModel = isBaby() ? FoxModel::getBaby(variant, sleepSkin) : nullptr;
    const SkinModel* model = babyModel != nullptr
        ? babyModel : FoxModel::get(variant, sleepSkin);
    if (model == nullptr) return;

    std::array<float, FoxModel::PartCount> angles{};
    std::array<float, FoxModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 40.0f * blend;
    angles[FoxModel::RightFrontLeg] = swing;
    angles[FoxModel::LeftHindLeg] = swing;
    angles[FoxModel::LeftFrontLeg] = -swing;
    angles[FoxModel::RightHindLeg] = -swing;
    // Sleeping: the head tilts down. Awake: it follows what the fox looks at. The ears and
    // the nose share the head's pivot, so they turn with it.
    const float lookPitch = dying ? 0.0f : modelHeadPitch();
    const float lookYaw = dying ? 0.0f : relativeHeadYaw();
    const float headTilt = 20.0f * sleepBlend + (1.0f - sleepBlend) * lookPitch;
    const float headYaw = (1.0f - sleepBlend) * lookYaw;
    for (const FoxModel::Part part : {FoxModel::Head, FoxModel::EarA, FoxModel::EarB,
                                      FoxModel::Nose}) {
        angles[part] = headTilt;
        yawAngles[part] = headYaw;
    }

    float scale = modelScale();
    float lowering = 0.18f;
    if (babyModel != nullptr) {
        // The baby model is already baby-sized. modelScale() runs 0.5 -> 1.0 while
        // growing, which maps to 1.0x -> 1.2x here (about the adult's size).
        angles[FoxModel::Tail] = std::sin(walkPhase) * 6.0f * blend;
        scale = 1.0f + (modelScale() - 0.5f) * 0.4f;
        lowering = 0.07f;
    } else {
        angles[FoxModel::Body] = 90.0f;
        angles[FoxModel::Tail] = 87.0f + std::sin(walkPhase) * 5.0f * blend;
    }

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{0.0f, -lowering * sleepBlend * scale, 0.0f},
                Vec3{scale, scale, scale});
}
''',
}

KNOWN_ORIGINALS = {
    'entities/mobs/passive/fox/Fox.hpp': '4abc26201094c8058fb59c1fd4198c8c3b1ead2008011dd3a438a8e9423f41bf',
    'entities/mobs/passive/fox/Fox.cpp': 'e815edc49cc5ff783fa1a8f964ca0aed37f00e83869f291f691fa0963ced86d2',
}

FOX_HPP = "entities/mobs/passive/fox/Fox.hpp"
FOX_CPP = "entities/mobs/passive/fox/Fox.cpp"
FOX_MODEL_HPP = "entities/mobs/passive/fox/FoxModel.hpp"
REQUIRED = ["entities/core/Mob.hpp", "entities/core/PassiveMob.hpp", "entities/ai/goal/PassiveGoals.hpp"]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def find_src_root(explicit):
    marker = Path(FOX_CPP)
    cands = []
    if explicit:
        cands.append(Path(explicit))
    cwd = Path.cwd()
    cands += [cwd, *cwd.parents]
    for base in [cwd, *cwd.parents[:2]]:
        try:
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith("."):
                    cands.append(child)
                    try:
                        cands += [c for c in child.iterdir() if c.is_dir()]
                    except OSError:
                        pass
        except OSError:
            pass
    for c in cands:
        if (c / marker).exists():
            return c.resolve()
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = find_src_root(args.src)
    if root is None:
        print("ERROR: could not find entities/mobs/passive/fox/Fox.cpp. "
              "Run from your project or pass --src <folder containing entities/>.")
        return 2
    print(f"source root : {root}")
    paths = [root / FOX_HPP, root / FOX_CPP]

    if args.revert:
        for path in paths:
            bak = path.with_name(path.name + BACKUP_SUFFIX)
            if bak.exists():
                print(f"  restore  {path.relative_to(root)}")
                if not args.dry_run:
                    shutil.copy2(bak, path)
                    bak.unlink()
        print("Reverted.")
        return 0

    missing = [r for r in REQUIRED if not (root / r).exists()]
    if missing:
        print("ERROR: missing " + ", ".join(missing) +
              ".\nRun apply_mob_ai.py and apply_passive_ai.py first (in that order).")
        return 2

    model = root / FOX_MODEL_HPP
    if model.exists():
        text = model.read_text(encoding="utf-8", errors="ignore")
        absent = [n for n in ("Head", "EarA", "EarB", "Nose", "Body", "Tail") if not re.search(rf"\b{n}\b", text)]
        if absent:
            print(f"WARNING: FoxModel.hpp has no part(s) named {', '.join(absent)}: "
                  "the new Fox.cpp will not compile until they are renamed in Fox::draw.")

    already = "class Fox : public PassiveMob" in paths[0].read_text(encoding="utf-8", errors="ignore")
    if already:
        print("Fox.hpp already uses the new AI: refreshing the fox files to the latest version.")
    else:
        mismatched = [rel for rel, path in ((FOX_HPP, paths[0]), (FOX_CPP, paths[1]))
                      if KNOWN_ORIGINALS.get(rel) and
                      sha256(path.read_bytes().replace(b"\r\n", b"\n")) != KNOWN_ORIGINALS[rel]]
        if mismatched and not args.force:
            print("STOP: these files will be REPLACED but differ from the versions I analysed:\n  "
                  + "\n  ".join(mismatched)
                  + "\nRe-run with --force to replace them anyway (a backup is made), "
                    "or send me the new versions.")
            return 3

    dry = args.dry_run
    prefix = "[dry-run] " if dry else ""
    for rel, path in ((FOX_HPP, paths[0]), (FOX_CPP, paths[1])):
        print(f"{prefix}{'refresh ' if already else 'replace '} {rel}   (backup: {path.name}{BACKUP_SUFFIX})")
        if not dry:
            bak = path.with_name(path.name + BACKUP_SUFFIX)
            if not bak.exists():
                shutil.copy2(path, bak)
            path.write_text(FOX_SOURCES[rel], encoding="utf-8", newline="")
    print("\nDone." + (" (dry run: nothing written)" if dry else ""))
    print("Header-only framework: no CMake change. Undo: python3 apply_fox_ai.py --revert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
