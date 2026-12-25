#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
apply_mob_ai.py  -  Minecraft-style goal AI for Zombie / Creeper / Spider (Mini Voxel)

What it does
  1. Adds the AI framework (header-only, so NO CMake change is needed):
       entities/ai/AiMath.hpp
       entities/ai/goal/{Goal,GoalSelector,CommonGoals}.hpp, goal/target/TargetGoals.hpp
       entities/ai/control/MobControls.hpp
       entities/ai/navigation/PathNavigation.hpp
       entities/core/{Mob,MobImpl}.hpp
  2. Replaces Zombie / Creeper / Spider (.hpp/.cpp) with goal-based versions.
     The public API used by main.cpp is unchanged (attackPlayer, takeExplosion,
     explosionCenter, setNighttimeActive, updateSunExposure, constructors).
  3. Patches Entity.hpp/.cpp: adds  hurt(damage, impulse, byPlayer)  + hurtByPlayerStamp.
  4. Patches main.cpp: the player's melee hit passes byPlayer = true (so mobs retaliate).

Every file that is changed gets a backup next to it:  <file>.mobai.bak
Usage
  python3 apply_mob_ai.py                  (auto-detects the folder that contains entities/)
  python3 apply_mob_ai.py --src path/to/src --main path/to/main.cpp
  python3 apply_mob_ai.py --dry-run        (shows what would happen, changes nothing)
  python3 apply_mob_ai.py --force          (apply even if your files differ from the ones I analysed)
  python3 apply_mob_ai.py --revert         (restores every backup and removes the new files)
"""
import argparse
import base64
import hashlib
import re
import shutil
import sys
from pathlib import Path

BACKUP_SUFFIX = ".mobai.bak"

# ---------------------------------------------------------------------------------------
# Embedded files
# ---------------------------------------------------------------------------------------
NEW_FILES = {
    'entities/ai/AiMath.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include "Math.hpp"

#include <algorithm>
#include <cmath>
#include <random>

// Small helpers shared by the goal-based mob AI (goals, controls, navigation).
namespace AiMath {

constexpr float RadToDeg = 57.29577951f;
constexpr float DegToRad = 0.01745329251994329577f;

inline std::mt19937& rng() {
    static std::mt19937 generator{std::random_device{}()};
    return generator;
}

inline float randomFloat() {
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(rng());
}

inline float randomRange(float low, float high) {
    return std::uniform_real_distribution<float>(low, high)(rng());
}

// Uniform integer in [0, bound).
inline int randomInt(int bound) {
    return bound <= 1 ? 0 : std::uniform_int_distribution<int>(0, bound - 1)(rng());
}

inline float wrapDegrees(float angle) {
    angle = std::fmod(angle, 360.0f);
    if (angle >= 180.0f) angle -= 360.0f;
    else if (angle < -180.0f) angle += 360.0f;
    return angle;
}

// Turns `current` toward `target` by at most `maxStep` degrees.
inline float approachAngle(float current, float target, float maxStep) {
    const float difference = std::clamp(wrapDegrees(target - current), -maxStep, maxStep);
    return wrapDegrees(current + difference);
}

// The mob models face +Z, so a direction (x, z) has yaw = atan2(x, z).
inline float yawTowards(float dx, float dz) { return std::atan2(dx, dz) * RadToDeg; }

inline float lengthSqr(Vec3 v) { return dot(v, v); }
inline float distanceSqr(Vec3 a, Vec3 b) { return lengthSqr(a - b); }
inline float distance(Vec3 a, Vec3 b) { return std::sqrt(distanceSqr(a, b)); }
inline float horizontalDistanceSqr(Vec3 a, Vec3 b) {
    const float dx = a.x - b.x;
    const float dz = a.z - b.z;
    return dx * dx + dz * dz;
}

}
''',
    'entities/ai/goal/Goal.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include <cstdint>

// A behaviour a mob can run (walk around, attack, look at the player ...).
// Same contract as Minecraft: the GoalSelector asks canUse() to start it, canContinueToUse()
// to keep it, and lets goals that use the same control flag (move/look/jump/target)
// replace each other by priority.
class Goal {
public:
    enum Flag : std::uint8_t { Move = 1, Look = 2, Jump = 4, Target = 8 };

    virtual ~Goal() = default;

    virtual bool canUse() = 0;
    virtual bool canContinueToUse() { return canUse(); }
    virtual bool isInterruptable() const { return true; }
    virtual void start() {}
    virtual void stop() {}
    // false: only ticked on the "full" selector ticks (every 2nd AI tick, like vanilla).
    virtual bool requiresUpdateEveryTick() const { return false; }
    virtual void tick() {}

    std::uint8_t flags() const { return flagMask; }

protected:
    void setFlags(std::uint8_t flags) { flagMask = flags; }

    // The selector runs every 2nd AI tick, so delays are halved (rounded up).
    static int reducedTickDelay(int ticks) { return (ticks + 1) / 2; }
    int adjustedTickDelay(int ticks) const {
        return requiresUpdateEveryTick() ? ticks : reducedTickDelay(ticks);
    }

private:
    std::uint8_t flagMask{0};
};
''',
    'entities/ai/goal/GoalSelector.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include "entities/ai/goal/Goal.hpp"

#include <algorithm>
#include <array>
#include <cstdint>
#include <memory>
#include <utility>
#include <vector>

// Picks which goals run. Goals are visited in the order they were added; priority only
// decides who may replace whom: a goal replaces a running one that holds the same flag
// only if its priority number is strictly LOWER (and the running one is interruptable).
class GoalSelector {
public:
    Goal* addGoal(int priority, std::unique_ptr<Goal> goal) {
        goals.push_back(std::make_unique<Wrapped>(priority, std::move(goal)));
        return goals.back()->goal.get();
    }

    template <class T, class... Args>
    T* add(int priority, Args&&... args) {
        auto goal = std::make_unique<T>(std::forward<Args>(args)...);
        T* raw = goal.get();
        addGoal(priority, std::move(goal));
        return raw;
    }

    void removeGoal(const Goal* toRemove) {
        for (auto& wrapped : goals) {
            if (wrapped->goal.get() != toRemove) continue;
            stopWrapped(*wrapped);
            for (Wrapped*& slot : locked) {
                if (slot == wrapped.get()) slot = nullptr;
            }
        }
        goals.erase(std::remove_if(goals.begin(), goals.end(),
                                   [&](const std::unique_ptr<Wrapped>& w) {
                                       return w->goal.get() == toRemove;
                                   }),
                    goals.end());
    }

    bool isRunning(const Goal* goal) const {
        for (const auto& wrapped : goals) {
            if (wrapped->goal.get() == goal) return wrapped->running;
        }
        return false;
    }

    void disableControlFlag(std::uint8_t flag) {
        disabled = static_cast<std::uint8_t>(disabled | flag);
    }
    void enableControlFlag(std::uint8_t flag) {
        disabled = static_cast<std::uint8_t>(disabled & ~flag);
    }

    // Full selection pass (start/stop goals), then tick everything that is running.
    void tick() {
        for (auto& wrapped : goals) {
            if (!wrapped->running) continue;
            if ((wrapped->goal->flags() & disabled) != 0 || !wrapped->goal->canContinueToUse()) {
                stopWrapped(*wrapped);
            }
        }
        for (Wrapped*& slot : locked) {
            if (slot != nullptr && !slot->running) slot = nullptr;
        }

        for (auto& wrapped : goals) {
            if (wrapped->running || (wrapped->goal->flags() & disabled) != 0) continue;
            if (!canReplaceAllFlags(*wrapped) || !wrapped->goal->canUse()) continue;
            for (int bit = 0; bit < FlagCount; ++bit) {
                if ((wrapped->goal->flags() & (1u << bit)) == 0) continue;
                if (locked[bit] != nullptr) stopWrapped(*locked[bit]);
                locked[bit] = wrapped.get();
            }
            wrapped->running = true;
            wrapped->goal->start();
        }
        tickRunningGoals(true);
    }

    // Light pass between full ticks: only goals that need it run.
    void tickRunningGoals(bool forceAll) {
        for (auto& wrapped : goals) {
            if (!wrapped->running) continue;
            if (!forceAll && !wrapped->goal->requiresUpdateEveryTick()) continue;
            wrapped->goal->tick();
        }
    }

private:
    static constexpr int FlagCount = 4;

    struct Wrapped {
        Wrapped(int p, std::unique_ptr<Goal> g) : priority(p), goal(std::move(g)) {}
        int priority;
        std::unique_ptr<Goal> goal;
        bool running{false};
    };

    std::vector<std::unique_ptr<Wrapped>> goals;
    std::array<Wrapped*, FlagCount> locked{};
    std::uint8_t disabled{0};

    static void stopWrapped(Wrapped& wrapped) {
        if (!wrapped.running) return;
        wrapped.running = false;
        wrapped.goal->stop();
    }

    bool canReplaceAllFlags(const Wrapped& candidate) const {
        for (int bit = 0; bit < FlagCount; ++bit) {
            if ((candidate.goal->flags() & (1u << bit)) == 0) continue;
            const Wrapped* current = locked[bit];
            if (current == nullptr) continue;
            if (!(current->goal->isInterruptable() && candidate.priority < current->priority)) {
                return false;
            }
        }
        return true;
    }
};
''',
    'entities/ai/goal/CommonGoals.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"
#include "Player.hpp"
#include "World.hpp"

#include <algorithm>
#include <cmath>
#include <optional>

// ---- FloatGoal ------------------------------------------------------------------------
// Keeps a mob afloat: while it is deep in water it keeps asking to jump (swim up).
class FloatGoal : public Goal {
public:
    explicit FloatGoal(Mob& owner) : mob(owner) { setFlags(Flag::Jump); }
    bool canUse() override { return mob.isInWater(); }
    bool requiresUpdateEveryTick() const override { return true; }
    void tick() override {
        if (AiMath::randomFloat() < 0.8f) mob.jumpControl.jump();
    }

private:
    Mob& mob;
};

// ---- RandomStrollGoal -----------------------------------------------------------------
// Picks a random spot on dry ground within 10 blocks (+3/-7 vertically) and walks there.
// On average one stroll every `intervalTicks` AI ticks.
class RandomStrollGoal : public Goal {
public:
    RandomStrollGoal(Mob& owner, float speed, int intervalTicks = 120)
        : mob(owner), speedModifier(speed), interval(intervalTicks) {
        setFlags(Flag::Move);
    }

    bool canUse() override {
        if (AiMath::randomInt(reducedTickDelay(interval)) != 0) return false;
        Vec3 spot{};
        if (!pickPosition(spot)) return false;
        wanted = spot;
        return true;
    }
    bool canContinueToUse() override { return !mob.navigation.isDone(); }
    void start() override { mob.navigation.moveTo(wanted, 0, speedModifier); }
    void stop() override { mob.navigation.stop(); }

private:
    Mob& mob;
    float speedModifier;
    int interval;
    Vec3 wanted{0.0f, 0.0f, 0.0f};

    bool pickPosition(Vec3& out) const {
        const World& world = mob.world();
        const int baseX = static_cast<int>(std::floor(mob.position.x));
        const int baseZ = static_cast<int>(std::floor(mob.position.z));
        const int baseY = static_cast<int>(std::floor(mob.position.y + 0.1f));
        for (int attempt = 0; attempt < 10; ++attempt) {
            const int x = baseX + AiMath::randomInt(21) - 10;
            const int z = baseZ + AiMath::randomInt(21) - 10;
            if (!world.isChunkLoadedAt(x, z)) continue;
            for (int y = baseY + 3; y >= baseY - 7; --y) {
                if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z)
                    || !world.isSolidAtBlock(x, y - 1, z)) {
                    continue;
                }
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block)) break;
                out = {static_cast<float>(x) + 0.5f, static_cast<float>(y),
                       static_cast<float>(z) + 0.5f};
                return true;
            }
        }
        return false;
    }
};

// ---- LookAtPlayerGoal -----------------------------------------------------------------
class LookAtPlayerGoal : public Goal {
public:
    LookAtPlayerGoal(Mob& owner, float distance = 8.0f, float chance = 0.02f)
        : mob(owner), lookDistance(distance), probability(chance) {
        setFlags(Flag::Look);
    }

    bool canUse() override {
        if (AiMath::randomFloat() >= probability) return false;
        return playerNear();
    }
    bool canContinueToUse() override { return playerNear() && lookTime > 0; }
    void start() override { lookTime = adjustedTickDelay(40 + AiMath::randomInt(40)); }
    void tick() override {
        const Vec3 player = mob.playerFeet();
        mob.lookControl.setLookAt(player.x, player.y + Player::EyeHeight, player.z);
        --lookTime;
    }

private:
    Mob& mob;
    float lookDistance;
    float probability;
    int lookTime{0};

    bool playerNear() const {
        return AiMath::distanceSqr(mob.eyePosition(), mob.playerFeet())
            <= lookDistance * lookDistance;
    }
};

// ---- RandomLookAroundGoal -------------------------------------------------------------
class RandomLookAroundGoal : public Goal {
public:
    explicit RandomLookAroundGoal(Mob& owner) : mob(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override { return AiMath::randomFloat() < 0.02f; }
    bool canContinueToUse() override { return lookTime >= 0; }
    void start() override {
        const float angle = 6.2831853f * AiMath::randomFloat();
        relX = std::cos(angle);
        relZ = std::sin(angle);
        lookTime = 20 + AiMath::randomInt(20);
    }
    void tick() override {
        --lookTime;
        mob.lookControl.setLookAt(mob.position.x + relX, mob.position.y + mob.eyeHeight,
                                  mob.position.z + relZ);
    }

private:
    Mob& mob;
    float relX{0.0f};
    float relZ{0.0f};
    int lookTime{0};
};

// ---- MeleeAttackGoal ------------------------------------------------------------------
// Chase the target along a path and attack when in reach. The attack itself is only
// queued (Mob::queueAttack): main applies the damage to the player.
//   followEvenIfNotSeen = false: stops when the path ends (zombie, creeper)
//   followEvenIfNotSeen = true : keeps hunting while it has a target (spider)
class MeleeAttackGoal : public Goal {
public:
    MeleeAttackGoal(Mob& owner, float speed, bool followEvenIfNotSeen)
        : mob(owner), speedModifier(speed), followUnseen(followEvenIfNotSeen) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        const long time = mob.aiTime();
        if (time - lastCanUseCheck < 20) return false;
        lastCanUseCheck = time;
        if (!mob.hasTarget()) return false;
        path = mob.navigation.createPath(mob.targetFeet(), 0);
        if (path) return true;
        return mob.isWithinMeleeAttackRange();
    }

    bool canContinueToUse() override {
        if (!mob.hasTarget()) return false;
        if (!followUnseen) return !mob.navigation.isDone();
        return Mob::PlayerTargetable;
    }

    void start() override {
        mob.navigation.moveTo(path, speedModifier);
        mob.setAggressive(true);
        ticksUntilNextPathRecalculation = 0;
        ticksUntilNextAttack = 0;
        hasPathedTarget = false;
    }

    void stop() override {
        if (!Mob::PlayerTargetable) mob.clearTarget();
        mob.setAggressive(false);
        mob.navigation.stop();
    }

    bool requiresUpdateEveryTick() const override { return true; }

    void tick() override {
        if (!mob.hasTarget()) return;
        const Vec3 target = mob.targetFeet();
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        ticksUntilNextPathRecalculation = std::max(ticksUntilNextPathRecalculation - 1, 0);
        if ((followUnseen || mob.hasLineOfSightToPlayer()) && ticksUntilNextPathRecalculation <= 0
            && (!hasPathedTarget || AiMath::distanceSqr(target, pathedTarget) >= 1.0f
                || AiMath::randomFloat() < 0.05f)) {
            pathedTarget = target;
            hasPathedTarget = true;
            ticksUntilNextPathRecalculation = 4 + AiMath::randomInt(7);
            const float distanceSqr = AiMath::distanceSqr(mob.position, target);
            if (distanceSqr > 1024.0f) ticksUntilNextPathRecalculation += 10;
            else if (distanceSqr > 256.0f) ticksUntilNextPathRecalculation += 5;
            if (!mob.navigation.moveTo(target, 1, speedModifier)) {
                ticksUntilNextPathRecalculation += 15;
            }
        }

        ticksUntilNextAttack = std::max(ticksUntilNextAttack - 1, 0);
        if (ticksUntilNextAttack <= 0 && mob.isWithinMeleeAttackRange()
            && mob.hasLineOfSightToPlayer()) {
            ticksUntilNextAttack = mob.attackIntervalTicks;
            mob.queueAttack();
        }
    }

protected:
    Mob& mob;

private:
    float speedModifier;
    bool followUnseen;
    std::optional<NavPath> path;
    Vec3 pathedTarget{0.0f, 0.0f, 0.0f};
    bool hasPathedTarget{false};
    int ticksUntilNextPathRecalculation{0};
    int ticksUntilNextAttack{0};
    long lastCanUseCheck{-100};
};

// ---- LeapAtTargetGoal -----------------------------------------------------------------
// Pounce on the target from 2-4 blocks away. The horizontal speed is chosen so the leap
// lands on the player instead of flying past (EntityPhysics gravity is 24).
class LeapAtTargetGoal : public Goal {
public:
    LeapAtTargetGoal(Mob& owner, float upSpeed = 6.5f, float minDistance = 2.0f,
                     float maxDistance = 4.0f, int cooldownTicks = 0)
        : mob(owner), up(upSpeed), minRange(minDistance), maxRange(maxDistance),
          cooldown(cooldownTicks) {
        setFlags(Flag::Jump | Flag::Move);
    }

    bool canUse() override {
        if (!mob.hasTarget() || !mob.grounded || mob.aiTime() < nextAllowedTick) return false;
        const Vec3 target = mob.targetFeet();
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        if (distanceSqr < minRange * minRange || distanceSqr > maxRange * maxRange) return false;
        if (std::abs(target.y - mob.position.y) >= 1.5f) return false;
        if (!mob.hasLineOfSightToPlayer()) return false;
        return AiMath::randomInt(reducedTickDelay(5)) == 0;
    }
    bool canContinueToUse() override { return !mob.grounded; }

    void start() override {
        const Vec3 target = mob.targetFeet();
        const float dx = target.x - mob.position.x;
        const float dz = target.z - mob.position.z;
        const float distance = std::sqrt(dx * dx + dz * dz);
        if (distance > 1.0e-4f) {
            constexpr float Gravity = 24.0f;
            const float flightTime = 2.0f * up / Gravity;
            const float speed = std::clamp((distance - 0.4f) / flightTime, 3.0f, 7.5f);
            mob.velocity.x = dx / distance * speed;
            mob.velocity.z = dz / distance * speed;
        }
        mob.velocity.y = up;
        mob.grounded = false;
        mob.leaping = true;
        nextAllowedTick = mob.aiTime() + cooldown;
    }
    void stop() override { mob.leaping = false; }

private:
    Mob& mob;
    float up;
    float minRange;
    float maxRange;
    int cooldown;
    long nextAllowedTick{0};
};
''',
    'entities/ai/goal/target/TargetGoals.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"

#include <cmath>

// ---- TargetGoal -----------------------------------------------------------------------
// Base of the goals that choose the target. While it runs it also decides when the target
// is lost: too far away, or not seen for `unseenMemoryTicks` (counted in selector ticks).
class TargetGoal : public Goal {
public:
    TargetGoal(Mob& owner, bool mustSeeTarget) : mob(owner), mustSee(mustSeeTarget) {}

    bool canContinueToUse() override {
        if (!mob.hasTarget() || !Mob::PlayerTargetable) return false;
        const float within = mob.followRange;
        if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within) return false;
        if (mustSee) {
            if (mob.hasLineOfSightToPlayer()) {
                unseenTicks = 0;
            } else if (++unseenTicks > reducedTickDelay(unseenMemoryTicks)) {
                return false;
            }
        }
        return true;
    }

    void start() override { unseenTicks = 0; }
    void stop() override { mob.clearTarget(); }

    TargetGoal& setUnseenMemoryTicks(int ticks) {
        unseenMemoryTicks = ticks;
        return *this;
    }

protected:
    Mob& mob;
    bool mustSee;
    int unseenTicks{0};
    int unseenMemoryTicks{60};
};

// ---- NearestAttackablePlayerGoal ------------------------------------------------------
// Every ~randomInterval ticks look for the player within followRange with a clear line of
// sight.
class NearestAttackablePlayerGoal : public TargetGoal {
public:
    NearestAttackablePlayerGoal(Mob& owner, bool mustSeeTarget = true, int randomInterval = 10)
        : TargetGoal(owner, mustSeeTarget), interval(reducedTickDelay(randomInterval)) {
        setFlags(Flag::Target);
    }

    bool canUse() override {
        if (interval > 0 && AiMath::randomInt(interval) != 0) return false;
        if (!Mob::PlayerTargetable) return false;
        const float within = mob.followRange;
        if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within) return false;
        return mob.hasLineOfSightToPlayer();
    }

    void start() override {
        mob.setTarget(true);
        TargetGoal::start();
    }

private:
    int interval;
};

// ---- HurtByTargetGoal -----------------------------------------------------------------
// Retaliate against the player when hit (Entity::hurt(..., byPlayer = true)). Optionally
// alerts mobs of the same kind nearby.
class HurtByTargetGoal : public TargetGoal {
public:
    explicit HurtByTargetGoal(Mob& owner) : TargetGoal(owner, true) {
        setFlags(Flag::Target);
    }

    HurtByTargetGoal& setAlertOthers() {
        alertSameType = true;
        return *this;
    }

    bool canUse() override {
        const unsigned stamp = mob.hurtByPlayerStamp;
        if (stamp == 0 || stamp == lastStamp) return false;
        return Mob::PlayerTargetable;
    }

    void start() override {
        mob.setTarget(true);
        lastStamp = mob.hurtByPlayerStamp;
        unseenMemoryTicks = 300;
        if (alertSameType) alertOthers();
        TargetGoal::start();
    }

private:
    bool alertSameType{false};
    unsigned lastStamp{0};

    void alertOthers() {
        const float within = mob.followRange;
        for (Mob* other : Mob::registry()) {
            if (other == &mob || other->dying || other->dead || other->hasTarget()
                || other->mobType() != mob.mobType()) {
                continue;
            }
            const float dx = other->position.x - mob.position.x;
            const float dz = other->position.z - mob.position.z;
            if (std::abs(dx) > within || std::abs(dz) > within
                || std::abs(other->position.y - mob.position.y) > 10.0f) {
                continue;
            }
            other->setTarget(true);
        }
    }
};
''',
    'entities/ai/control/MobControls.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include <cstdint>

class Mob;

// Controls turn what goals ASK for into inputs on the mob (speed, direction, jump, look).
// They do not move the mob themselves: Mob::update applies the inputs and runs physics.
// Method bodies live in entities/core/MobImpl.hpp.

class MoveControl {
public:
    explicit MoveControl(Mob& owner) : mob(owner) {}

    void setWantedPosition(float x, float y, float z, float speedModifier) {
        wantedX = x;
        wantedY = y;
        wantedZ = z;
        speedMod = speedModifier;
        if (operation != Operation::Jumping) operation = Operation::MoveTo;
    }
    bool hasWanted() const { return operation == Operation::MoveTo; }
    float speedModifier() const { return speedMod; }
    void setWait() { operation = Operation::Wait; }
    void tick();

private:
    enum class Operation : std::uint8_t { Wait, MoveTo, Jumping };
    Mob& mob;
    Operation operation{Operation::Wait};
    float wantedX{0.0f};
    float wantedY{0.0f};
    float wantedZ{0.0f};
    float speedMod{0.0f};
};

class LookControl {
public:
    explicit LookControl(Mob& owner) : mob(owner) {}

    // yMaxRotSpeed / xMaxRotAngle: maximum degrees turned per AI tick (20 ticks/second).
    void setLookAt(float x, float y, float z, float yMaxRotSpeed = 10.0f,
                   float xMaxRotAngle = 40.0f) {
        wantedX = x;
        wantedY = y;
        wantedZ = z;
        yRotSpeed = yMaxRotSpeed;
        xRotSpeed = xMaxRotAngle;
        lookAtCooldown = 2;
    }
    bool isLookingAtTarget() const { return lookAtCooldown > 0; }
    void tick();

private:
    Mob& mob;
    int lookAtCooldown{0};
    float wantedX{0.0f};
    float wantedY{0.0f};
    float wantedZ{0.0f};
    float yRotSpeed{10.0f};
    float xRotSpeed{40.0f};
};

class JumpControl {
public:
    explicit JumpControl(Mob& owner) : mob(owner) {}
    void jump() { wantsJump = true; }
    void tick();

private:
    Mob& mob;
    bool wantsJump{false};
};
''',
    'entities/ai/navigation/PathNavigation.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include "Math.hpp"

#include <cstddef>
#include <optional>
#include <vector>

class Mob;

struct NavPath {
    std::vector<Vec3> nodes;   // cell centres at feet level
    std::size_t next{0};
    Vec3 target{0.0f, 0.0f, 0.0f};

    bool isDone() const { return next >= nodes.size(); }
    bool sameAs(const NavPath& other) const {
        if (nodes.size() != other.nodes.size()) return false;
        for (std::size_t i = 0; i < nodes.size(); ++i) {
            if (nodes[i].x != other.nodes[i].x || nodes[i].y != other.nodes[i].y
                || nodes[i].z != other.nodes[i].z) {
                return false;
            }
        }
        return true;
    }
};

// Ground navigation: asks Pathfinder (A*) for a path and walks it node by node.
// Same job as the vanilla PathNavigation: waypoint reach scaled by body width, corner
// cutting, stuck detection and a per-node timeout. Bodies are in entities/core/MobImpl.hpp.
class PathNavigation {
public:
    static constexpr int MaxExpansions = 900;

    explicit PathNavigation(Mob& owner) : mob(owner) {}

    // reachRange: the path may end this many cells (Manhattan) before the target.
    std::optional<NavPath> createPath(Vec3 targetFeet, int reachRange);
    bool moveTo(std::optional<NavPath> newPath, float speedModifier);
    bool moveTo(Vec3 targetFeet, int reachRange, float speedModifier) {
        return moveTo(createPath(targetFeet, reachRange), speedModifier);
    }

    void tick();
    bool isDone() const { return !path || path->isDone(); }
    void stop() { path.reset(); }
    // True when the next node is clearly higher than the mob (used for wall climbing).
    bool nextNodeIsAbove(float minimumRise) const;

private:
    Mob& mob;
    std::optional<NavPath> path;
    float speedModifier{1.0f};
    long tickCount{0};
    long lastStuckCheck{0};
    Vec3 lastStuckPosition{0.0f, 0.0f, 0.0f};
    std::size_t timeoutNode{static_cast<std::size_t>(-1)};
    long timeoutTimer{0};
    long lastTimeoutCheck{0};
    double timeoutLimit{0.0};

    bool canUpdatePath() const;
    void followThePath();
    bool shouldTargetNextNodeInDirection(Vec3 mobPosition) const;
    void doStuckDetection(Vec3 mobPosition);
};
''',
    'entities/core/Mob.hpp': r'''// MOBAI-FRAMEWORK
#pragma once

#include "entities/ai/AiMath.hpp"
#include "entities/ai/control/MobControls.hpp"
#include "entities/ai/goal/GoalSelector.hpp"
#include "entities/ai/navigation/PathNavigation.hpp"
#include "entities/core/Entity.hpp"

#include <vector>

// Base class for mobs driven by goals (Minecraft style):
//
//   targetSelector  -> decides WHO the mob is after (HurtByTargetGoal, NearestAttackable...)
//   goalSelector    -> decides WHAT it does (attack, stroll, look around...)
//   navigation      -> A* path + path following
//   move/look/jump  -> turn requests into speed, direction, head rotation and jumps
//
// The AI runs on a fixed 20 Hz clock (like Minecraft ticks) no matter the frame rate;
// physics, turning and animation run every frame. The only target a mob can have is the
// player (position given to update()).
//
// Subclass checklist: set the attributes in the constructor, add goals in registerGoals()
// (call it at the END of the derived constructor), override the hooks you need.
class Mob : public Entity {
public:
    static constexpr float AiTickSeconds = 0.05f;
    static constexpr float MaxUpStep = 0.6f;
    static constexpr float MaxHeadYawFromBody = 75.0f;
    static constexpr float MaxHeadPitch = 40.0f;
    // main can flip this to false while the player is in creative mode (no targeting).
    static inline bool PlayerTargetable = true;

    Mob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth);
    ~Mob() override;
    Mob(const Mob&) = delete;
    Mob& operator=(const Mob&) = delete;

    void update(World& world, Vec3 playerPosition, float deltaTime) final;

    // ---- attributes (set in the derived constructor) ----
    float movementSpeed{3.0f};        // blocks/second at speed modifier 1.0
    float followRange{16.0f};         // how far the target goals look for the player
    float eyeHeight{1.5f};
    float jumpSpeed{8.5f};
    float turnSpeed{360.0f};          // body turning, degrees per second
    float attackReach{0.828f};        // melee reach added around the hitbox (vanilla value)
    int attackIntervalTicks{20};
    bool wideBody{false};             // paths keep away from walls (spider)
    bool autoJumpOnCollision{true};   // jump when walking into a wall (1-block steps)

    // ---- the AI parts ----
    GoalSelector goalSelector;
    GoalSelector targetSelector;
    MoveControl moveControl;
    LookControl lookControl;
    JumpControl jumpControl;
    PathNavigation navigation;

    // ---- outputs of the controls (read by locomotion) ----
    float moveSpeed{0.0f};            // blocks/second, 0 = no movement wanted
    float moveDirX{0.0f};
    float moveDirZ{1.0f};
    bool jumping{false};
    bool leaping{false};              // set by LeapAtTargetGoal while it is in the air
    float headYaw{0.0f};              // world yaw of the head, degrees
    float headPitch{0.0f};            // + = looking down
    float wantedHeadYaw{0.0f};
    float wantedHeadPitch{0.0f};
    float headYawSpeed{200.0f};       // degrees per second
    float headPitchSpeed{200.0f};

    // ---- target (always the player) ----
    bool hasTarget() const { return targeting; }
    void setTarget(bool on) { targeting = on; }
    void clearTarget() { targeting = false; }
    Vec3 targetFeet() const { return playerFeetPosition; }

    // ---- queries ----
    World& world() const { return *worldPointer; }
    Vec3 playerFeet() const { return playerFeetPosition; }
    Vec3 eyePosition() const { return {position.x, position.y + eyeHeight, position.z}; }
    long aiTime() const { return aiTickCount; }
    // 0..1: how far the 20 Hz clock is into the next tick (for smooth animations).
    float aiPartial() const { return aiAccumulator / AiTickSeconds; }
    bool isInWater() const { return inWaterCached; }
    bool isMoving() const { return moveSpeed > 0.0001f; }
    bool isAggressive() const { return aggressive; }
    void setAggressive(bool value) { aggressive = value; }
    bool hasLineOfSightToPlayer();
    bool isWithinMeleeAttackRange() const;

    // A goal calls queueAttack(); main applies the damage by calling the mob's attackPlayer().
    void queueAttack() { pendingAttack = true; }
    bool takeAttack() {
        const bool value = pendingAttack;
        pendingAttack = false;
        return value;
    }

    // Head rotation relative to the body, ready for the model (+ yaw turns toward +X).
    float relativeHeadYaw() const;
    float modelHeadPitch() const;

    // All living mobs (used by HurtByTargetGoal to alert neighbours of the same kind).
    static std::vector<Mob*>& registry() {
        // Never destroyed on purpose: mobs owned by a static/global manager may be deleted
        // after this function's statics would otherwise be gone at program exit.
        static std::vector<Mob*>& list = *new std::vector<Mob*>();
        return list;
    }

protected:
    virtual void registerGoals() {}
    // Per frame, before the AI ticks (environment checks, skin selection...).
    virtual void frameStart(World& world, float deltaTime) {
        (void)world;
        (void)deltaTime;
    }
    // Per AI tick (20 Hz), after navigation and before the controls run.
    virtual void customAiStep();
    // Per frame, after locomotion and just before physics (climbing, special velocity).
    virtual void beforePhysics(float deltaTime) { (void)deltaTime; }
    // Per frame, after physics (walk animation, footsteps, ambient sounds).
    virtual void afterPhysics(float deltaTime) { (void)deltaTime; }
    virtual void whileDying(float deltaTime) { (void)deltaTime; }
    // true: skip everything (an exploded creeper waiting to be removed).
    virtual bool isAiFrozen() const { return false; }

private:
    World* worldPointer{nullptr};
    Vec3 playerFeetPosition{0.0f, 0.0f, 0.0f};
    bool targeting{false};
    bool aggressive{false};
    bool pendingAttack{false};
    bool inWaterCached{false};
    bool rotationsInitialised{false};
    float aiAccumulator{0.0f};
    long aiTickCount{0};
    int aiOffset{0};
    long losCacheTick{-1};
    bool losCache{false};

    void serverAiStep();
    void updateRotations(float deltaTime);
    void applyLocomotion(float deltaTime);
    bool computeInWater() const;
};

#include "entities/core/MobImpl.hpp"
''',
    'entities/core/MobImpl.hpp': r'''// MOBAI-FRAMEWORK
// Inline bodies for Mob, MoveControl, LookControl, JumpControl and PathNavigation.
// Included at the bottom of Mob.hpp (header-only: no CMake change needed).
#pragma once

#include "entities/core/Mob.hpp"

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/Pathfinder.hpp"
#include "entities/ai/Vision.hpp"
#include "entities/core/EntityPhysics.hpp"

#include <algorithm>
#include <cmath>

// ======================================================================================
// Mob
// ======================================================================================

inline Mob::Mob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
    : Entity(feetPosition, entityWidth, entityHeight, maxHealth),
      moveControl(*this),
      lookControl(*this),
      jumpControl(*this),
      navigation(*this) {
    registry().push_back(this);
}

inline Mob::~Mob() {
    auto& list = registry();
    list.erase(std::remove(list.begin(), list.end(), this), list.end());
}

inline void Mob::update(World& world, Vec3 playerPosition, float deltaTime) {
    worldPointer = &world;
    playerFeetPosition = playerPosition;
    pendingAttack = false;   // an attack not collected by main during the last frame is stale

    if (!rotationsInitialised) {
        rotationsInitialised = true;
        headYaw = yaw;
        wantedHeadYaw = yaw;
        aiOffset = AiMath::randomInt(2);
    }
    if (isAiFrozen()) return;

    inWaterCached = computeInWater();

    if (dying) {  // no AI while dying; knockback still slides the body
        velocity.x = 0.0f;
        velocity.z = 0.0f;
        whileDying(deltaTime);
        EntityPhysics::step(world, *this, deltaTime);
        return;
    }

    frameStart(world, deltaTime);

    aiAccumulator += std::min(deltaTime, 0.25f);
    int steps = 0;
    while (aiAccumulator >= AiTickSeconds && steps < 5) {
        aiAccumulator -= AiTickSeconds;
        ++steps;
        serverAiStep();
    }
    if (steps == 5) aiAccumulator = 0.0f;   // fell far behind: do not spiral

    updateRotations(deltaTime);
    applyLocomotion(deltaTime);
    beforePhysics(deltaTime);
    EntityPhysics::step(world, *this, deltaTime);
    afterPhysics(deltaTime);
}

// Same order as vanilla Mob.serverAiStep: target goals, goals, navigation, controls.
// The full selector pass runs every 2nd tick, the other ticks only update goals that ask
// for it. Each mob starts on a random phase so mobs do not all think in the same frame.
inline void Mob::serverAiStep() {
    ++aiTickCount;
    if (((aiTickCount + aiOffset) & 1) == 0) {
        targetSelector.tick();
        goalSelector.tick();
    } else {
        targetSelector.tickRunningGoals(false);
        goalSelector.tickRunningGoals(false);
    }
    navigation.tick();
    customAiStep();
    moveControl.tick();
    lookControl.tick();
    jumpControl.tick();
}

inline void Mob::customAiStep() {
    // A target that ran far away (e.g. one set by an alert) is forgotten.
    if (targeting) {
        const float limit = followRange * 1.5f;
        if (AiMath::distanceSqr(position, playerFeetPosition) > limit * limit) targeting = false;
    }
}

inline bool Mob::computeInWater() const {
    if (worldPointer == nullptr) return false;
    const int x = static_cast<int>(std::floor(position.x));
    const int z = static_cast<int>(std::floor(position.z));
    const int y = static_cast<int>(std::floor(position.y + std::min(0.4f, height * 0.5f)));
    Block block = Block::Air;
    return worldPointer->tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block);
}

inline void Mob::updateRotations(float deltaTime) {
    const bool moving = isMoving();
    if (moving) {
        yaw = AiMath::approachAngle(yaw, AiMath::yawTowards(moveDirX, moveDirZ),
                                    turnSpeed * deltaTime);
    }
    headYaw = AiMath::approachAngle(headYaw, wantedHeadYaw, headYawSpeed * deltaTime);
    const float pitchStep = headPitchSpeed * deltaTime;
    headPitch += std::clamp(wantedHeadPitch - headPitch, -pitchStep, pitchStep);

    // Walking: the head may not twist too far from the body. Standing: the body follows.
    const float delta = AiMath::wrapDegrees(headYaw - yaw);
    const float clamped = std::clamp(delta, -MaxHeadYawFromBody, MaxHeadYawFromBody);
    if (moving) {
        headYaw = AiMath::wrapDegrees(yaw + clamped);
    } else if (delta != clamped) {
        yaw = AiMath::wrapDegrees(yaw + (delta - clamped));
    }
}

inline void Mob::applyLocomotion(float deltaTime) {
    (void)deltaTime;
    const bool water = inWaterCached;
    if (isMoving()) {
        const float speed = moveSpeed * (water ? 0.5f : 1.0f);
        velocity.x = moveDirX * speed;
        velocity.z = moveDirZ * speed;
    } else if (grounded || water) {
        velocity.x = 0.0f;
        velocity.z = 0.0f;
    }
    // (in the air with no input the horizontal momentum is kept: leaps, knock-offs)

    if (jumping) {
        if (water) {
            velocity.y = std::max(velocity.y, 2.5f);   // swim up
        } else if (grounded) {
            velocity.y = jumpSpeed;
            grounded = false;
        }
    } else if (water) {
        velocity.y = std::max(velocity.y, -1.5f);      // sink slowly
    }

    if (autoJumpOnCollision && isMoving() && grounded && collidedHorizontally) {
        velocity.y = jumpSpeed;
        grounded = false;
    }
}

inline bool Mob::hasLineOfSightToPlayer() {
    if (losCacheTick == aiTickCount) return losCache;
    losCacheTick = aiTickCount;
    losCache = worldPointer != nullptr
        && Vision::canSee(*worldPointer, eyePosition(),
                          Vec3{playerFeetPosition.x, playerFeetPosition.y + Player::EyeHeight,
                               playerFeetPosition.z});
    return losCache;
}

// Vanilla melee range: the mob's hitbox grown by `attackReach` horizontally must touch the
// target's hitbox (vertically the two boxes must overlap).
inline bool Mob::isWithinMeleeAttackRange() const {
    const float half = width * 0.5f + attackReach;
    const float playerHalf = Player::Width * 0.5f;
    const Vec3 p = playerFeetPosition;
    return position.x - half < p.x + playerHalf && position.x + half > p.x - playerHalf
        && position.z - half < p.z + playerHalf && position.z + half > p.z - playerHalf
        && position.y < p.y + Player::Height && position.y + height > p.y;
}

inline float Mob::relativeHeadYaw() const {
    return std::clamp(AiMath::wrapDegrees(headYaw - yaw), -MaxHeadYawFromBody,
                      MaxHeadYawFromBody);
}

inline float Mob::modelHeadPitch() const {
    return std::clamp(headPitch, -MaxHeadPitch, MaxHeadPitch);
}

// ======================================================================================
// Controls
// ======================================================================================

inline void MoveControl::tick() {
    if (operation == Operation::MoveTo) {
        operation = Operation::Wait;
        const float xd = wantedX - mob.position.x;
        const float zd = wantedZ - mob.position.z;
        const float yd = wantedY - mob.position.y;
        if (xd * xd + yd * yd + zd * zd < 2.5e-7f) {
            mob.moveSpeed = 0.0f;
            return;
        }
        const float horizontalSqr = xd * xd + zd * zd;
        if (horizontalSqr > 1.0e-8f) {
            const float horizontal = std::sqrt(horizontalSqr);
            mob.moveDirX = xd / horizontal;
            mob.moveDirZ = zd / horizontal;
        }
        mob.moveSpeed = speedMod * mob.movementSpeed;
        const float reach = std::max(1.0f, mob.width);
        if (yd > Mob::MaxUpStep && horizontalSqr < reach * reach) {
            mob.jumpControl.jump();
            operation = Operation::Jumping;
        }
    } else if (operation == Operation::Jumping) {
        mob.moveSpeed = speedMod * mob.movementSpeed;
        if (mob.grounded || mob.isInWater()) operation = Operation::Wait;
    } else {
        mob.moveSpeed = 0.0f;
    }
}

inline void LookControl::tick() {
    if (lookAtCooldown > 0) {
        --lookAtCooldown;
        const float xd = wantedX - mob.position.x;
        const float yd = wantedY - (mob.position.y + mob.eyeHeight);
        const float zd = wantedZ - mob.position.z;
        const float horizontal = std::sqrt(xd * xd + zd * zd);
        if (horizontal > 1.0e-5f) mob.wantedHeadYaw = AiMath::yawTowards(xd, zd);
        if (horizontal > 1.0e-5f || std::abs(yd) > 1.0e-5f) {
            mob.wantedHeadPitch = std::clamp(-std::atan2(yd, horizontal) * AiMath::RadToDeg,
                                             -Mob::MaxHeadPitch, Mob::MaxHeadPitch);
        }
        mob.headYawSpeed = yRotSpeed * 20.0f;
        mob.headPitchSpeed = xRotSpeed * 20.0f;
    } else {
        mob.wantedHeadYaw = mob.yaw;   // back to looking where the body looks
        mob.wantedHeadPitch = 0.0f;
        mob.headYawSpeed = 200.0f;
        mob.headPitchSpeed = 200.0f;
    }
}

inline void JumpControl::tick() {
    mob.jumping = wantsJump;
    wantsJump = false;
}

// ======================================================================================
// PathNavigation
// ======================================================================================

inline bool PathNavigation::canUpdatePath() const { return mob.grounded || mob.isInWater(); }

inline std::optional<NavPath> PathNavigation::createPath(Vec3 target, int reachRange) {
    if (!canUpdatePath()) return std::nullopt;
    const auto cell = [](float value) { return static_cast<int>(std::floor(value)); };

    // Same target cell as the path being followed: keep it (and its progress).
    if (path && !path->isDone() && cell(path->target.x) == cell(target.x)
        && cell(path->target.y + 0.1f) == cell(target.y + 0.1f)
        && cell(path->target.z) == cell(target.z)) {
        return path;
    }

    std::vector<Vec3> nodes =
        Pathfinder::findPath(mob.world(), mob.position, target, MaxExpansions, mob.wideBody);
    if (nodes.empty()) return std::nullopt;

    if (reachRange > 0) {
        const int tx = cell(target.x);
        const int ty = cell(target.y + 0.1f);
        const int tz = cell(target.z);
        for (std::size_t index = 0; index < nodes.size(); ++index) {
            const int manhattan = std::abs(cell(nodes[index].x) - tx)
                + std::abs(cell(nodes[index].y + 0.1f) - ty) + std::abs(cell(nodes[index].z) - tz);
            if (manhattan <= reachRange) {
                nodes.resize(index + 1);
                break;
            }
        }
    }

    NavPath result;
    result.nodes = std::move(nodes);
    result.target = target;
    return result;
}

inline bool PathNavigation::moveTo(std::optional<NavPath> newPath, float speed) {
    if (!newPath) {
        path.reset();
        return false;
    }
    if (!path || !path->sameAs(*newPath)) path = std::move(newPath);
    if (path->isDone()) return false;
    speedModifier = speed;
    lastStuckCheck = tickCount;
    lastStuckPosition = mob.position;
    timeoutNode = static_cast<std::size_t>(-1);
    timeoutTimer = 0;
    return true;
}

inline bool PathNavigation::nextNodeIsAbove(float minimumRise) const {
    return path && !path->isDone() && path->nodes[path->next].y > mob.position.y + minimumRise;
}

inline void PathNavigation::tick() {
    ++tickCount;
    if (isDone()) return;

    if (canUpdatePath()) {
        followThePath();
    } else {
        // In the air: skip a node we have already flown past.
        const Vec3& node = path->nodes[path->next];
        if (mob.position.y > node.y && !mob.grounded
            && std::floor(mob.position.x) == std::floor(node.x)
            && std::floor(mob.position.z) == std::floor(node.z)) {
            ++path->next;
        }
    }
    if (isDone()) return;

    const Vec3& next = path->nodes[path->next];
    mob.moveControl.setWantedPosition(next.x, next.y, next.z, speedModifier);
}

inline void PathNavigation::followThePath() {
    const Vec3 mobPosition = mob.position;
    const float maxDistance =
        mob.width > 0.75f ? mob.width * 0.5f : 0.75f - mob.width * 0.5f;
    const Vec3& node = path->nodes[path->next];
    const bool close = std::abs(mobPosition.x - node.x) < maxDistance
        && std::abs(mobPosition.z - node.z) < maxDistance
        && std::abs(mobPosition.y - node.y) < 1.0f;
    if (close || shouldTargetNextNodeInDirection(mobPosition)) ++path->next;
    doStuckDetection(mobPosition);
}

// Corner cutting: skip the current node when the mob is already past it on the way to the
// next one.
inline bool PathNavigation::shouldTargetNextNodeInDirection(Vec3 mobPosition) const {
    if (path->next + 1 >= path->nodes.size()) return false;
    const Vec3 current = path->nodes[path->next];
    if (AiMath::distanceSqr(mobPosition, current) >= 4.0f) return false;
    const Vec3 next = path->nodes[path->next + 1];
    const Vec3 toCurrent = current - mobPosition;
    const Vec3 toNext = next - mobPosition;
    const float currentSqr = AiMath::lengthSqr(toCurrent);
    const float nextSqr = AiMath::lengthSqr(toNext);
    if (nextSqr < currentSqr || currentSqr < 0.5f) {
        return dot(normalize(toNext), normalize(toCurrent)) < 0.0f;
    }
    return false;
}

inline void PathNavigation::doStuckDetection(Vec3 mobPosition) {
    if (isDone()) return;
    const float speedBlocksPerSecond = mob.movementSpeed * speedModifier;

    // Every 100 ticks (5 s): if the mob barely moved, give up on the path.
    if (tickCount - lastStuckCheck > 100) {
        const float threshold = std::max(0.4f, speedBlocksPerSecond * 5.0f * 0.06f);
        if (AiMath::distanceSqr(mobPosition, lastStuckPosition) < threshold * threshold) {
            stop();
        }
        lastStuckCheck = tickCount;
        lastStuckPosition = mobPosition;
        if (isDone()) return;
    }

    // Spending far too long on the same node also cancels the path.
    const std::size_t index = path->next;
    if (index == timeoutNode) {
        timeoutTimer += tickCount - lastTimeoutCheck;
    } else {
        timeoutNode = index;
        timeoutTimer = 0;
        const float distance = AiMath::distance(mobPosition, path->nodes[index]);
        timeoutLimit = speedBlocksPerSecond > 0.0f
            ? static_cast<double>(distance) / speedBlocksPerSecond * 20.0 * 18.7
            : 0.0;
    }
    lastTimeoutCheck = tickCount;
    if (timeoutLimit > 0.0 && static_cast<double>(timeoutTimer) > timeoutLimit * 3.0) {
        timeoutNode = static_cast<std::size_t>(-1);
        timeoutTimer = 0;
        timeoutLimit = 0.0;
        stop();
    }
}
''',
}

MOB_SOURCES = {
    'entities/mobs/hostile/zombie/Zombie.hpp': r'''#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/zombie/ZombieModel.hpp"

// Goal-based zombie (MOBAI-FRAMEWORK). Brain: see registerGoals() in Zombie.cpp.
class Zombie : public Mob {
public:
    explicit Zombie(Vec3 feetPosition,
                    ZombieModel::Skin skin = ZombieModel::Skin::Automatic);

    MobType mobType() const override { return MobType::Zombie; }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when the zombie landed a hit since the last call.
    // (the position is not needed any more: the attack goal checks the reach itself)
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }
    void updateSunExposure(const World& world, bool daytime, float deltaTime);

protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};  // 0 = standing, 1 = full walk swing
    float animTime{0.0f};
    float sayTimer{4.0f};
    int lastStepIndex{0};
    float sunCheckTimer{0.25f};
    float sunExposureTime{0.0f};
    bool useEnvironmentSkin{true};
    ZombieModel::Skin skin{ZombieModel::Skin::Zombie};
};
''',
    'entities/mobs/hostile/zombie/Zombie.cpp': r'''#include "entities/mobs/hostile/zombie/Zombie.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/zombie/ZombieModel.hpp"
#include "biomes/Biome.hpp"
#include "Player.hpp"
#include "World.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second. The brain asks for a fraction of ChaseSpeed:
// chasing = 1.0, strolling = WanderSpeed / ChaseSpeed.
constexpr float ChaseSpeed = 3.4f;
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 28.0f;   // vanilla 35; the A* search radius is 28
constexpr float EyeHeight = 1.7f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;  // degrees per second
constexpr float Pi = 3.14159265f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

}

Zombie::Zombie(Vec3 feetPosition, ZombieModel::Skin initialSkin)
    : Mob(feetPosition, 0.6f, 1.95f, 20.0f),
      useEnvironmentSkin(initialSkin == ZombieModel::Skin::Automatic),
      skin(useEnvironmentSkin ? ZombieModel::Skin::Zombie : initialSkin) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    sayTimer = randomRange(2.0f, 7.0f);
    registerGoals();
}

// The zombie's brain (vanilla priorities; lower number = more important).
void Zombie::registerGoals() {
    goalSelector.add<MeleeAttackGoal>(3, *this, 1.0f, false);
    goalSelector.add<RandomStrollGoal>(7, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(8, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(8, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this)->setAlertOthers();
    targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
}

void Zombie::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::ZombieDeath : MobSound::ZombieHurt);
    if (died) {
        static std::mt19937 lootRandom{std::random_device{}()};
        const int count = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (count > 0) {
            pendingDrops.push_back(
                {Block::Air, count, ToolType::None, 0, CraftItem::RottenFlesh});
        }
    }
}

void Zombie::updateSunExposure(const World& world, bool daytime, float deltaTime) {
    if (!daytime || dying || dead) {
        sunCheckTimer = 0.25f;
        sunExposureTime = 0.0f;
        return;
    }

    sunCheckTimer -= deltaTime;
    if (sunCheckTimer > 0.0f) return;
    constexpr float ExposureCheckInterval = 0.25f;
    sunCheckTimer = ExposureCheckInterval;

    const int blockX = static_cast<int>(std::floor(position.x));
    const int blockZ = static_cast<int>(std::floor(position.z));
    const int firstBlockY = static_cast<int>(std::floor(position.y + height));
    bool exposedToSun = world.isChunkLoadedAt(blockX, blockZ);
    for (int y = firstBlockY; exposedToSun && y < Chunk::Height; ++y) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(blockX, y, blockZ, block)
            || block != Block::Air) {
            exposedToSun = false;
        }
    }

    if (!exposedToSun) {
        sunExposureTime = 0.0f;
        return;
    }

    sunExposureTime += ExposureCheckInterval;
    constexpr float SunDamageInterval = 0.5f;
    while (sunExposureTime >= SunDamageInterval) {
        sunExposureTime -= SunDamageInterval;
        hurt(2.0f, {0.0f, 0.0f, 0.0f});
        if (dying) {
            sunExposureTime = 0.0f;
            break;
        }
    }
}

// Skin follows the environment (water -> drowned, desert -> husk).
void Zombie::frameStart(World& world, float deltaTime) {
    (void)deltaTime;
    if (!useEnvironmentSkin) return;
    const int blockX = static_cast<int>(std::floor(position.x));
    const int blockZ = static_cast<int>(std::floor(position.z));
    bool inWater = false;
    const int firstBlockY = static_cast<int>(std::floor(position.y + 0.1f));
    const int lastBlockY = static_cast<int>(std::floor(position.y + height - 0.1f));
    for (int y = firstBlockY; y <= lastBlockY && !inWater; ++y) {
        Block block = Block::Air;
        inWater = world.tryGetBlockAtWorld(blockX, y, blockZ, block)
            && isWaterBlock(block);
    }
    if (inWater) {
        skin = ZombieModel::Skin::Drowned;
    } else if (world.biomeAtWorld(blockX, blockZ) == BiomeType::Desert) {
        skin = ZombieModel::Skin::Husk;
    } else {
        skin = ZombieModel::Skin::Zombie;
    }
}

void Zombie::afterPhysics(float deltaTime) {
    const bool moving = isMoving();
    animTime += deltaTime;
    walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
    walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 4.0f;

    // One footstep each time a leg passes the middle of its swing.
    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && moving) pendingSounds.push_back(MobSound::ZombieStep);
    }

    // Random groan, more often while hunting.
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::ZombieSay);
        sayTimer = hasTarget() ? randomRange(2.5f, 5.0f) : randomRange(5.0f, 12.0f);
    }
}

void Zombie::draw(GLuint shaderProgram) const {
    const SkinModel* model = ZombieModel::get(skin);
    if (model == nullptr) return;

    std::array<float, ZombieModel::PartCount> angles{};
    std::array<float, ZombieModel::PartCount> yawAngles{};
    const float blend = dying ? 0.0f : walkBlend;
    const float swing = std::sin(walkPhase) * 50.0f * blend;
    angles[ZombieModel::RightLeg] = swing;
    angles[ZombieModel::LeftLeg] = -swing;

    // Arms stay stretched forward, with a slow sway plus a small swing while walking.
    const float armSway = std::sin(animTime * 1.6f) * 3.0f + std::sin(walkPhase) * 6.0f * blend;
    angles[ZombieModel::RightArm] = -90.0f + armSway;
    angles[ZombieModel::LeftArm] = -90.0f - armSway;
    // Head: idle breathing + looking at what the LookControl wants.
    angles[ZombieModel::Head] = std::sin(animTime * 1.2f) * 2.0f + (dying ? 0.0f : modelHeadPitch());
    yawAngles[ZombieModel::Head] = dying ? 0.0f : relativeHeadYaw();

    // Death: fall over sideways quickly, then lie still until removal.
    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    model->draw(shaderProgram, position, yaw, angles.data(), angles.size(), flash, roll,
                yawAngles.data(), nullptr);
}
''',
    'entities/mobs/hostile/creeper/Creeper.hpp': r'''#pragma once

#include "entities/core/Mob.hpp"

// Goal-based creeper (MOBAI-FRAMEWORK). The fuse works like vanilla: a "swell" counter in
// AI ticks that goes up while the SwellGoal is lit and down otherwise.
class Creeper : public Mob {
public:
    static constexpr float FuseDuration = 1.5f;  // seconds from the first hiss to the blast

    explicit Creeper(Vec3 feetPosition);

    MobType mobType() const override { return MobType::Creeper; }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // True exactly once, when the fuse has burnt down. The caller then creates the explosion.
    bool takeExplosion();
    Vec3 explosionCenter() const { return {position.x, position.y + 0.9f, position.z}; }

    // Used by the SwellGoal: +1 = the fuse burns, -1 = it goes back down.
    int swellDirection() const { return swellDir; }
    void setSwellDirection(int direction) { swellDir = direction; }

protected:
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;
    void whileDying(float deltaTime) override;
    bool isAiFrozen() const override { return exploded; }  // waiting for the explosion

private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    int swell{0};            // AI ticks of fuse burnt (30 = explode)
    int swellDir{-1};
    float lastX{0.0f};
    float lastZ{0.0f};
    bool hasLastPosition{false};
    bool exploded{false};
    bool explosionTaken{false};
};
''',
    'entities/mobs/hostile/creeper/Creeper.cpp': r'''#include "entities/mobs/hostile/creeper/Creeper.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/creeper/CreeperModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

constexpr float ChaseSpeed = 3.6f;
constexpr float WanderSpeed = 1.2f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 1.45f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;  // degrees per second

constexpr int MaxSwell = 30;            // AI ticks: 1.5 s from the first hiss to the blast
constexpr float IgniteDistanceSqr = 9.0f;   // the fuse starts this close (3 blocks)
constexpr float KeepDistanceSqr = 49.0f;    // farther than 7 blocks the fuse goes back down

constexpr float StepsPerBlock = 4.5f;     // walk-cycle radians per block walked
constexpr float LegSwingDegrees = 55.0f;

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// Vanilla SwellGoal: light the fuse while the target is close and visible, stand still.
class SwellGoal : public Goal {
public:
    explicit SwellGoal(Creeper& owner) : creeper(owner) { setFlags(Flag::Move); }

    bool canUse() override {
        return creeper.swellDirection() > 0
            || (creeper.hasTarget()
                && AiMath::distanceSqr(creeper.position, creeper.targetFeet()) < IgniteDistanceSqr);
    }
    void start() override { creeper.navigation.stop(); }
    bool requiresUpdateEveryTick() const override { return true; }
    void tick() override {
        if (!creeper.hasTarget()
            || AiMath::distanceSqr(creeper.position, creeper.targetFeet()) > KeepDistanceSqr
            || !creeper.hasLineOfSightToPlayer()) {
            creeper.setSwellDirection(-1);
            return;
        }
        creeper.setSwellDirection(1);
    }

private:
    Creeper& creeper;
};

}

Creeper::Creeper(Vec3 feetPosition) : Mob(feetPosition, 0.6f, 1.7f, 20.0f) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    yaw = randomRange(-180.0f, 180.0f);
    registerGoals();
}

// The creeper's brain (vanilla priorities).
void Creeper::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    goalSelector.add<SwellGoal>(2, *this);
    goalSelector.add<MeleeAttackGoal>(4, *this, 1.0f, false);   // only used to walk up to you
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(6, *this);

    targetSelector.add<NearestAttackablePlayerGoal>(1, *this, true);
    targetSelector.add<HurtByTargetGoal>(2, *this);
}

void Creeper::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::CreeperDeath : MobSound::CreeperHurt);
}

bool Creeper::takeExplosion() {
    if (!exploded || explosionTaken || dying || dead) return false;
    explosionTaken = true;
    return true;
}

// Vanilla Creeper.tick(): runs every AI tick (20 Hz).
void Creeper::customAiStep() {
    Mob::customAiStep();
    if (swellDir > 0 && swell == 0) pendingSounds.push_back(MobSound::CreeperFuse);
    swell += swellDir;
    if (swell < 0) swell = 0;
    if (swell >= MaxSwell) {
        swell = MaxSwell;
        exploded = true;
    }
}

void Creeper::whileDying(float deltaTime) {
    (void)deltaTime;
    swell = 0;
    swellDir = -1;
}

void Creeper::afterPhysics(float deltaTime) {
    // Walk animation follows the distance really walked.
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

    const float* partYaw = nullptr;
    // @@HEAD_BEGIN
    std::array<float, CreeperModel::PartCount> headYawAngles{};
    angles[CreeperModel::Head] = dying ? 0.0f : modelHeadPitch();
    headYawAngles[CreeperModel::Head] = dying ? 0.0f : relativeHeadYaw();
    partYaw = headYawAngles.data();
    // @@HEAD_END

    // Swelling like vanilla: wider and a little taller, wobbling, flashing white.
    // (the fuse counter is smoothed with the time into the current AI tick)
    const float fuseTime = dying ? 0.0f
        : std::clamp((static_cast<float>(swell) + static_cast<float>(swellDir) * aiPartial())
                         * Mob::AiTickSeconds,
                     0.0f, FuseDuration);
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
                partYaw, nullptr,
                0.0f, Vec3{0.0f, 0.0f, 0.0f}, Vec3{0.0f, 0.0f, 0.0f},
                Vec3{widthScale, heightScale, widthScale},
                whiteFlash ? Vec3{1.0f, 1.0f, 1.0f} : Vec3{1.0f, 0.1f, 0.1f});
}
''',
    'entities/mobs/hostile/spider/Spider.hpp': r'''#pragma once

#include "entities/core/Mob.hpp"

// Goal-based spider (MOBAI-FRAMEWORK): hostile at night or when hurt, neutral by day,
// leaps at the target and climbs walls while hunting.
class Spider : public Mob {
public:
    explicit Spider(Vec3 feetPosition);

    MobType mobType() const override { return MobType::Spider; }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when the spider landed a hit since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }
    // main sets this every frame (true at night). By day the spider only fights back.
    void setNighttimeActive(bool active) { nighttimeActive = active; }
    bool isNighttimeActive() const { return nighttimeActive; }

protected:
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float sayTimer{5.0f};
    int lastStepIndex{0};
    float lastX{0.0f};
    float lastZ{0.0f};
    bool hasLastPosition{false};
    bool climbing{false};
    bool wantsClimb{false};
    float climbTimer{0.0f};   // how long it has been climbing without a break
    float climbHold{0.0f};    // keeps the pose for a moment at the top
    float climbBlend{0.0f};   // 0 = walking pose, 1 = belly on the wall
    bool nighttimeActive{false};
};
''',
    'entities/mobs/hostile/spider/Spider.cpp': r'''#include "entities/mobs/hostile/spider/Spider.hpp"

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/mobs/hostile/spider/SpiderModel.hpp"
#include "Player.hpp"
#include "World.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <random>

namespace {

// Speeds in blocks/second; the brain asks for a fraction of ChaseSpeed.
constexpr float ChaseSpeed = 3.2f;
constexpr float WanderSpeed = 1.0f;
constexpr float StrollModifier = WanderSpeed / ChaseSpeed;
constexpr float FollowRange = 16.0f;
constexpr float EyeHeight = 0.55f;
constexpr float JumpSpeed = 8.5f;
constexpr float TurnSpeed = 360.0f;
constexpr float Pi = 3.14159265f;

// Leap attack (LeapAtTargetGoal): pounce when the player is 2-4 blocks away.
constexpr float LeapUpSpeed = 6.5f;
constexpr int LeapCooldownTicks = 24;   // 1.2 s between leaps

// Wall climbing (blocks per second).
constexpr float ClimbSpeed = 3.5f;

// Legs. If the legs point UP instead of down, set LegRollSign to -1.0f.
// If the front legs point backwards, set LegYawSign to -1.0f.
constexpr float LegRollSign = 1.0f;
constexpr float LegYawSign = 1.0f;
constexpr float StepsPerBlock = 3.9f;      // walk-cycle radians per block walked
constexpr float LegSwingDegrees = 23.0f;   // vanilla: 0.4 rad

// Climbing pose: the body turns belly-to-wall and all eight legs grip the wall.
// If the spider's head points DOWN while climbing, set ClimbPitchSign to -1.0f.
constexpr float ClimbPitchSign = 1.0f;
constexpr float ClimbPitchDegrees = 90.0f;
constexpr float ClimbSwingDegrees = 30.0f;   // wider leg swing on the wall
constexpr float ClimbExtraRoll = 10.0f;      // legs press harder against the wall
constexpr float ClimbPoseDelay = 0.3f;       // short step-ups do not tilt the body
constexpr float ClimbPoseHold = 0.2f;        // keep the pose a moment at the top

float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

// If the spider is pushing against a solid block on one of its four sides, returns true
// and the yaw (degrees) that faces that wall squarely.
bool wallYawAt(const World& world, Vec3 position, float dirX, float dirZ, float& outYaw) {
    struct Side {
        int dx;
        int dz;
    };
    constexpr std::array<Side, 4> Sides{{{1, 0}, {-1, 0}, {0, 1}, {0, -1}}};
    float bestDot = 0.05f;
    bool found = false;
    for (const Side& side : Sides) {
        const float alignment = static_cast<float>(side.dx) * dirX
            + static_cast<float>(side.dz) * dirZ;
        if (alignment <= bestDot) continue;
        const int blockX = static_cast<int>(
            std::floor(position.x + static_cast<float>(side.dx) * 0.85f));
        const int blockZ = static_cast<int>(
            std::floor(position.z + static_cast<float>(side.dz) * 0.85f));
        // Three heights (just above the feet, middle, top): a low step counts, and the
        // wall still counts until the feet are above its top edge.
        bool solidAhead = false;
        for (const float rise : {0.02f, 0.45f, 0.85f}) {
            const int blockY = static_cast<int>(std::floor(position.y + rise));
            if (world.isSolidAtBlock(blockX, blockY, blockZ)) {
                solidAhead = true;
                break;
            }
        }
        if (solidAhead) {
            bestDot = alignment;
            outYaw = std::atan2(static_cast<float>(side.dx), static_cast<float>(side.dz))
                * 57.29577951f;
            found = true;
        }
    }
    return found;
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

void poseLegs(float walkPhase, float amount, float climb, float* yaw, float* roll) {
    const float swingDegrees = LegSwingDegrees + (ClimbSwingDegrees - LegSwingDegrees) * climb;
    for (const LegSetup& leg : Legs) {
        const float swing = std::cos(walkPhase * 2.0f + leg.phase) * swingDegrees * amount;
        const float lift = std::abs(std::sin(walkPhase + leg.phase)) * swingDegrees * amount;
        const float legYaw = (leg.restYaw + swing) * LegYawSign;
        const float legRoll = (leg.restRoll + ClimbExtraRoll * climb - lift) * LegRollSign;
        yaw[leg.right] = legYaw;
        roll[leg.right] = legRoll;
        yaw[leg.left] = -legYaw;
        roll[leg.left] = -legRoll;
    }
}

// Vanilla SpiderTargetGoal: no new target while it is light (here: daytime).
class SpiderTargetGoal : public NearestAttackablePlayerGoal {
public:
    explicit SpiderTargetGoal(Spider& owner)
        : NearestAttackablePlayerGoal(owner, true), spider(owner) {}
    bool canUse() override {
        if (!spider.isNighttimeActive()) return false;
        return NearestAttackablePlayerGoal::canUse();
    }

private:
    Spider& spider;
};

// Vanilla SpiderAttackGoal: keeps hunting even without seeing the player, but in daylight
// it gives up after a while (1 % per selector tick).
class SpiderAttackGoal : public MeleeAttackGoal {
public:
    explicit SpiderAttackGoal(Spider& owner)
        : MeleeAttackGoal(owner, 1.0f, true), spider(owner) {}
    bool canContinueToUse() override {
        if (!spider.isNighttimeActive() && AiMath::randomInt(100) == 0) {
            mob.clearTarget();
            return false;
        }
        return MeleeAttackGoal::canContinueToUse();
    }

private:
    Spider& spider;
};

}

Spider::Spider(Vec3 feetPosition) : Mob(feetPosition, 1.4f, 0.9f, 16.0f) {
    movementSpeed = ChaseSpeed;
    followRange = FollowRange;
    eyeHeight = EyeHeight;
    jumpSpeed = JumpSpeed;
    turnSpeed = TurnSpeed;
    wideBody = true;              // 1.4 blocks wide: keep its paths off the walls
    autoJumpOnCollision = false;  // it climbs instead of hopping at walls
    yaw = randomRange(-180.0f, 180.0f);
    sayTimer = randomRange(3.0f, 7.0f);
    registerGoals();
}

// The spider's brain (vanilla priorities).
void Spider::registerGoals() {
    goalSelector.add<FloatGoal>(1, *this);
    goalSelector.add<LeapAtTargetGoal>(3, *this, LeapUpSpeed, 2.0f, 4.0f, LeapCooldownTicks);
    goalSelector.add<SpiderAttackGoal>(4, *this);
    goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
    goalSelector.add<LookAtPlayerGoal>(6, *this, 8.0f);
    goalSelector.add<RandomLookAroundGoal>(6, *this);

    targetSelector.add<HurtByTargetGoal>(1, *this);
    targetSelector.add<SpiderTargetGoal>(2, *this);
}

void Spider::onHurt(bool died) {
    pendingSounds.push_back(died ? MobSound::SpiderDeath : MobSound::SpiderHurt);
}

// Per AI tick: does the hunt need the spider to go UP (a higher path node, or a player
// standing higher than it)?
void Spider::customAiStep() {
    Mob::customAiStep();
    const bool playerAbove = hasTarget() && targetFeet().y > position.y + 0.6f;
    wantsClimb = hasTarget() && (navigation.nextNodeIsAbove(0.5f) || playerAbove);

    // The A* path cannot go up a wall: when it ends (or there is none) and the player is
    // higher, walk straight at the player so the spider presses against the wall and climbs.
    if (playerAbove && navigation.isDone() && !leaping) {
        const Vec3 target = targetFeet();
        moveControl.setWantedPosition(target.x, position.y, target.z, 1.0f);
    }
}

// Per frame, right before physics: wall climbing and the climbing pose.
void Spider::beforePhysics(float deltaTime) {
    const bool moving = isMoving();
    const bool leapingNow = leaping;

    if (leapingNow && (std::abs(velocity.x) + std::abs(velocity.z)) > 0.1f) {
        yaw = AiMath::approachAngle(yaw, AiMath::yawTowards(velocity.x, velocity.z),
                                    TurnSpeed * deltaTime);
    }

    // Climb only when there really is a solid block in front of the spider and the hunt
    // needs height: a wide spider scraping along a wall must not start climbing it.
    float wallYaw = 0.0f;
    const bool wallAhead = !leapingNow && moving
        && wallYawAt(world(), position, moveDirX, moveDirZ, wallYaw);
    climbing = !leapingNow && moving && collidedHorizontally && wantsClimb && wallAhead;

    // Pose: belly to the wall, all legs gripping.
    if (climbing) {
        climbHold = ClimbPoseHold;
        climbTimer += deltaTime;
        if (wallAhead) yaw = AiMath::approachAngle(yaw, wallYaw, TurnSpeed * deltaTime);
    } else {
        climbHold = std::max(0.0f, climbHold - deltaTime);
        if (climbHold <= 0.0f || leapingNow) {
            climbHold = 0.0f;
            climbTimer = 0.0f;
        }
    }
    const bool climbPose = climbHold > 0.0f && climbTimer > ClimbPoseDelay;
    climbBlend += ((climbPose ? 1.0f : 0.0f) - climbBlend) * std::min(1.0f, 8.0f * deltaTime);

    if (climbing) velocity.y = std::max(velocity.y, ClimbSpeed);
}

void Spider::afterPhysics(float deltaTime) {
    // Walk animation follows the distance really walked.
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
    if (walking) walkPhase += moved * StepsPerBlock * (climbing ? 0.6f : 1.0f);

    const int stepIndex = static_cast<int>(walkPhase / Pi);
    if (stepIndex != lastStepIndex) {
        lastStepIndex = stepIndex;
        if (grounded && walking) pendingSounds.push_back(MobSound::SpiderStep);
    }
    sayTimer -= deltaTime;
    if (sayTimer <= 0.0f) {
        pendingSounds.push_back(MobSound::SpiderSay);
        sayTimer = hasTarget() ? randomRange(3.0f, 6.0f) : randomRange(7.0f, 14.0f);
    }
}

void Spider::draw(GLuint shaderProgram) const {
    const SkinModel* model = SpiderModel::get();
    if (model == nullptr) return;

    std::array<float, SpiderModel::PartCount> pitch{};
    std::array<float, SpiderModel::PartCount> legYaw{};
    std::array<float, SpiderModel::PartCount> legRoll{};
    const float pitchBlend = dying ? 0.0f : climbBlend;
    // In the air the legs stay almost still, spread out - but not while climbing.
    const float legAmount = grounded ? 1.0f : 0.35f + 0.65f * pitchBlend;
    poseLegs(walkPhase, walkBlend * legAmount, pitchBlend, legYaw.data(), legRoll.data());

    // Head follows the LookControl (the leg poses do not touch the head entries).
    pitch[SpiderModel::Head] = dying ? 0.0f : modelHeadPitch();
    legYaw[SpiderModel::Head] = dying ? 0.0f : relativeHeadYaw();

    const float progress = deathProgress();
    const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
    const float roll = -90.0f * fall;
    const float flash = dying ? 0.3f + 0.7f * (1.0f - progress)
                              : hurtTimer / Entity::HurtDuration;
    // Climbing: tilt the body around its middle (thorax height, a little behind it), lift
    // it so the abdomen does not sink into the floor and push it toward the wall.
    model->draw(shaderProgram, position, yaw, pitch.data(), pitch.size(), flash, roll,
                legYaw.data(), legRoll.data(),
                -ClimbPitchDegrees * ClimbPitchSign * pitchBlend,
                Vec3{0.0f, 9.0f / 16.0f, -2.0f / 16.0f},
                Vec3{0.0f, 0.4f * pitchBlend, 0.15f * pitchBlend});
}
''',
}

# sha256 of the files I analysed. If yours differ the script stops (use --force to override).
KNOWN_ORIGINALS = {
    'entities/mobs/hostile/zombie/Zombie.hpp': '5e637731c0a47d937fbd916d42a2c305994826b25140c8ea7d3288561a34da8e',
    'entities/mobs/hostile/zombie/Zombie.cpp': '7941c9d1a87b2f53ad4b461f51aad3992ca4e4ab26f89115ef1bf3ff329a3dee',
    'entities/mobs/hostile/creeper/Creeper.hpp': '9212b1598880e09d3a8bc8efe1d72de79ee476f04955fb76dbb8eac0c5461c5b',
    'entities/mobs/hostile/creeper/Creeper.cpp': '398ca9003a7fc1a30521e765c996f381a9697d8b60f965dd768a90481ff94b7e',
    'entities/mobs/hostile/spider/Spider.hpp': '4adeeb9bc6a3cfde7d355fc5a4140c559b392076bdb39e7e8715165a85b14720',
    'entities/mobs/hostile/spider/Spider.cpp': 'be40ff76649e2768d649f4a9f770c5e0ffcf757da5c07667db99df4fc3a53fc2',
    'entities/core/Entity.hpp': '774b90130fcb8793f329a16090d71b24039be648a21b2108c83741b37238603c',
    'entities/core/Entity.cpp': '6481cef234710939a1d11ab93af58d21f05b8b3d144f3a5c095e7cd0c9e204e3',
}

MOB_FILES = [
    "entities/mobs/hostile/zombie/Zombie.hpp",
    "entities/mobs/hostile/zombie/Zombie.cpp",
    "entities/mobs/hostile/creeper/Creeper.hpp",
    "entities/mobs/hostile/creeper/Creeper.cpp",
    "entities/mobs/hostile/spider/Spider.hpp",
    "entities/mobs/hostile/spider/Spider.cpp",
]
ENTITY_HPP = "entities/core/Entity.hpp"
ENTITY_CPP = "entities/core/Entity.cpp"
REQUIRED_EXISTING = [
    ENTITY_HPP, ENTITY_CPP,
    "entities/core/EntityPhysics.hpp",
    "entities/ai/Pathfinder.hpp",
    "entities/ai/Vision.hpp",
] + MOB_FILES

HEAD_RE = re.compile(r"[ \t]*// @@HEAD_BEGIN\n(.*?)[ \t]*// @@HEAD_END\n", re.S)
MELEE_RE = re.compile(
    r"meleeTarget->hurt\(\s*damage,\s*\{\s*dx\s*\*\s*knockbackPower,\s*2\.0f,\s*"
    r"dz\s*\*\s*knockbackPower\s*\}\s*\);")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def read_text(path: Path):
    raw = path.read_bytes()
    text = raw.decode("utf-8")
    crlf = "\r\n" in text
    if crlf:
        text = text.replace("\r\n", "\n")
    return text, crlf


def write_text(path: Path, text: str, crlf: bool = False):
    path.parent.mkdir(parents=True, exist_ok=True)
    if crlf:
        text = text.replace("\n", "\r\n")
    path.write_bytes(text.encode("utf-8"))


def backup(path: Path):
    bak = path.with_name(path.name + BACKUP_SUFFIX)
    if not bak.exists():
        shutil.copy2(path, bak)


def find_src_root(explicit):
    marker = Path("entities/core/Entity.hpp")
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    cwd = Path.cwd()
    candidates += [cwd, *cwd.parents]
    for base in [cwd, *cwd.parents[:2]]:
        try:
            for child in base.iterdir():
                if child.is_dir() and not child.name.startswith("."):
                    candidates.append(child)
                    try:
                        candidates += [c for c in child.iterdir() if c.is_dir()]
                    except OSError:
                        pass
        except OSError:
            pass
    for candidate in candidates:
        if (candidate / marker).exists():
            return candidate.resolve()
    return None


def find_main(root: Path, explicit):
    if explicit:
        p = Path(explicit)
        return p if p.exists() else None
    for base in [root, root.parent, *[c for c in root.iterdir() if c.is_dir()]]:
        p = base / "main.cpp"
        if p.exists():
            try:
                if "meleeTarget->hurt(" in p.read_text(encoding="utf-8", errors="ignore"):
                    return p
            except OSError:
                pass
    return None


def patch_entity_hpp(text: str):
    if "hurtByPlayerStamp" in text:
        return text, False
    pattern = re.compile(r"^([ \t]*)void hurt\(float damage, Vec3 impulse\);[ \t]*$", re.M)
    match = pattern.search(text)
    if not match:
        raise RuntimeError("Entity.hpp: could not find 'void hurt(float damage, Vec3 impulse);'")
    indent = match.group(1)
    addition = (
        f"{match.group(0)}\n"
        f"{indent}// byPlayer = true when the hit comes from the player: lets mobs retaliate\n"
        f"{indent}// (HurtByTargetGoal).\n"
        f"{indent}void hurt(float damage, Vec3 impulse, bool byPlayer);\n"
        f"{indent}unsigned hurtByPlayerStamp{{0}};   // increases every time the player hits this entity"
    )
    return text[:match.start()] + addition + text[match.end():], True


def patch_entity_cpp(text: str):
    if "hurtByPlayerStamp" in text:
        return text, False
    pattern = re.compile(
        r"void Entity::hurt\(float damage, Vec3 impulse\) \{\n([ \t]*)if \(dead \|\| dying\) return;")
    match = pattern.search(text)
    if not match:
        raise RuntimeError("Entity.cpp: could not find the start of Entity::hurt(...)")
    indent = match.group(1)
    replacement = (
        "void Entity::hurt(float damage, Vec3 impulse) { hurt(damage, impulse, false); }\n\n"
        "void Entity::hurt(float damage, Vec3 impulse, bool byPlayer) {\n"
        f"{indent}if (dead || dying) return;\n"
        f"{indent}if (byPlayer) ++hurtByPlayerStamp;")
    return text[:match.start()] + replacement + text[match.end():], True


def patch_main(text: str):
    if MELEE_RE.search(text) is None:
        if re.search(r"meleeTarget->hurt\([^;]*,\s*true\s*\)\s*;", text):
            return text, False
        raise RuntimeError("main.cpp: the player's melee call 'meleeTarget->hurt(damage, {...})' "
                           "was not found in the expected form")
    new = "meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);"
    return MELEE_RE.sub(new, text, count=1), True


def process_creeper(source: str, root: Path):
    model = root / "entities/mobs/hostile/creeper/CreeperModel.hpp"
    has_head = False
    if model.exists():
        has_head = re.search(r"\bHead\b", model.read_text(encoding="utf-8", errors="ignore")) is not None
    return HEAD_RE.sub(lambda m: m.group(1) if has_head else "", source), has_head


def do_revert(root: Path, main_path, dry: bool):
    restored = 0
    candidates = [root / ENTITY_HPP, root / ENTITY_CPP] + [root / f for f in MOB_FILES]
    if main_path:
        candidates.append(main_path)
    for path in candidates:
        bak = path.with_name(path.name + BACKUP_SUFFIX)
        if bak.exists():
            print(f"  restore  {path}")
            if not dry:
                shutil.copy2(bak, path)
                bak.unlink()
            restored += 1
    for rel in NEW_FILES:
        path = root / rel
        if path.exists():
            print(f"  delete   {path}")
            if not dry:
                path.unlink()
    if not dry:
        for rel in ("entities/ai/goal/target", "entities/ai/goal", "entities/ai/control",
                    "entities/ai/navigation"):
            d = root / rel
            if d.is_dir() and not any(d.iterdir()):
                d.rmdir()
    print(f"Reverted ({restored} file(s) restored).")


def main():
    ap = argparse.ArgumentParser(description="Apply the goal-based mob AI")
    ap.add_argument("--src", help="folder that contains entities/ (auto-detected)")
    ap.add_argument("--main", help="path of main.cpp (auto-detected)")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--revert", action="store_true")
    args = ap.parse_args()

    root = find_src_root(args.src)
    if root is None:
        print("ERROR: could not find a folder containing entities/core/Entity.hpp.\n"
              "       Run the script from your project or pass --src <folder containing entities/>.")
        return 2
    main_path = find_main(root, args.main)
    print(f"source root : {root}")
    print(f"main.cpp    : {main_path if main_path else '(not found)'}")

    if args.revert:
        do_revert(root, main_path, args.dry_run)
        return 0

    # ---------------- 1. check everything BEFORE writing anything ----------------
    problems = []
    for rel in REQUIRED_EXISTING:
        if not (root / rel).exists():
            problems.append(f"missing file: {rel}")
    if problems:
        print("ERROR:\n  " + "\n  ".join(problems))
        return 2

    already = "class Zombie : public Mob" in (root / MOB_FILES[0]).read_text(encoding="utf-8", errors="ignore")
    if already:
        print("Zombie.hpp already uses the new AI: mob files are left alone "
              "(framework files are refreshed).")

    mismatched = []
    if not already:
        # Only the files that are REPLACED are checked. Entity.hpp/.cpp and main.cpp are patched
        # at one anchor, so your own edits in them are kept (the script stops with an error if
        # an anchor is missing).
        for rel in MOB_FILES:
            current = sha256((root / rel).read_bytes().replace(b"\r\n", b"\n"))
            expected = KNOWN_ORIGINALS.get(rel)
            if expected and current != expected:
                mismatched.append(rel)
        if mismatched and not args.force:
            print("STOP: these files will be REPLACED but differ from the versions I analysed (you changed them since):\n  "
                  + "\n  ".join(mismatched)
                  + "\nThe script would overwrite them (a .mobai.bak backup is made, but your edits would be "
                    "lost in the new files).\nRe-run with --force if you accept that, or send me the new versions.")
            return 3

    try:
        entity_hpp, crlf_hpp = read_text(root / ENTITY_HPP)
        entity_cpp, crlf_cpp = read_text(root / ENTITY_CPP)
        new_entity_hpp, changed_hpp = patch_entity_hpp(entity_hpp)
        new_entity_cpp, changed_cpp = patch_entity_cpp(entity_cpp)
        new_main = None
        changed_main = False
        crlf_main = False
        if main_path:
            main_text, crlf_main = read_text(main_path)
            try:
                new_main, changed_main = patch_main(main_text)
            except RuntimeError as error:
                print(f"WARNING: {error}")
                new_main = None
    except RuntimeError as error:
        print(f"ERROR: {error}\nNothing was changed.")
        return 2

    creeper_source, has_head = process_creeper(MOB_SOURCES["entities/mobs/hostile/creeper/Creeper.cpp"], root)

    # ---------------- 2. write ----------------
    dry = args.dry_run
    prefix = "[dry-run] " if dry else ""
    for rel, content in NEW_FILES.items():
        print(f"{prefix}write    {rel}")
        if not dry:
            write_text(root / rel, content)

    if not already:
        for rel in MOB_FILES:
            content = creeper_source if rel.endswith("Creeper.cpp") else MOB_SOURCES[rel]
            print(f"{prefix}replace  {rel}   (backup: {Path(rel).name}{BACKUP_SUFFIX})")
            if not dry:
                backup(root / rel)
                write_text(root / rel, content)

    for rel, text, crlf, changed in ((ENTITY_HPP, new_entity_hpp, crlf_hpp, changed_hpp),
                                     (ENTITY_CPP, new_entity_cpp, crlf_cpp, changed_cpp)):
        if changed:
            print(f"{prefix}patch    {rel}   (hurt(..., byPlayer))")
            if not dry:
                backup(root / rel)
                write_text(root / rel, text, crlf)
        else:
            print(f"         {rel} already patched")

    if main_path and new_main is not None:
        if changed_main:
            print(f"{prefix}patch    {main_path}   (player hit -> byPlayer = true)")
            if not dry:
                backup(main_path)
                write_text(main_path, new_main, crlf_main)
        else:
            print(f"         {main_path} already patched")
    else:
        print("\nNOTE: main.cpp was not patched. Without this change mobs do not retaliate when you hit\n"
              "      them (the zombie/spider still hunt on their own). Edit your player melee hit to:\n"
              "          meleeTarget->hurt(damage, {dx * knockbackPower, 2.0f, dz * knockbackPower}, true);")

    if not has_head:
        print("\nNOTE: CreeperModel.hpp has no part named 'Head', so the creeper does not turn its head\n"
              "      (zombie and spider do). If its head part has another name, tell me and I add it.")
    print("\nDone." + (" (nothing was written: dry run)" if dry else ""))
    print("Build as usual: everything new is header-only, no CMake change is needed.\n"
          "If something goes wrong: python3 apply_mob_ai.py --revert")
    return 0


if __name__ == "__main__":
    sys.exit(main())
