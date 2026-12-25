// MOBAI-FRAMEWORK
#pragma once

#include "Player.hpp"
#include "World.hpp"
#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"

#include <algorithm>
#include <cmath>
#include <optional>

// ---- FloatGoal ------------------------------------------------------------------------
// Keeps a mob afloat: while it is deep in water it keeps asking to jump (swim up).
class FloatGoal : public Goal {
  public:
    explicit FloatGoal(Mob& owner) : mob(owner) {
        setFlags(Flag::Jump);
    }
    bool canUse() override {
        return mob.isInWater();
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void tick() override {
        if (AiMath::randomFloat() < 0.8f)
            mob.jumpControl.jump();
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
        if (AiMath::randomInt(reducedTickDelay(interval)) != 0)
            return false;
        Vec3 spot{};
        if (!pickPosition(spot))
            return false;
        wanted = spot;
        return true;
    }
    bool canContinueToUse() override {
        return !mob.navigation.isDone();
    }
    void start() override {
        mob.navigation.moveTo(wanted, 0, speedModifier);
    }
    void stop() override {
        mob.navigation.stop();
    }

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
            if (!world.isChunkLoadedAt(x, z))
                continue;
            for (int y = baseY + 3; y >= baseY - 7; --y) {
                if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                    !world.isSolidAtBlock(x, y - 1, z)) {
                    continue;
                }
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, block) && isWaterBlock(block))
                    break;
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
        if (AiMath::randomFloat() >= probability)
            return false;
        return playerNear();
    }
    bool canContinueToUse() override {
        return playerNear() && lookTime > 0;
    }
    void start() override {
        lookTime = adjustedTickDelay(40 + AiMath::randomInt(40));
    }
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
        return AiMath::distanceSqr(mob.eyePosition(), mob.playerFeet()) <=
               lookDistance * lookDistance;
    }
};

// ---- RandomLookAroundGoal -------------------------------------------------------------
class RandomLookAroundGoal : public Goal {
  public:
    explicit RandomLookAroundGoal(Mob& owner) : mob(owner) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return AiMath::randomFloat() < 0.02f;
    }
    bool canContinueToUse() override {
        return lookTime >= 0;
    }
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
        if (time - lastCanUseCheck < 20)
            return false;
        lastCanUseCheck = time;
        if (!mob.hasTarget())
            return false;
        path = mob.navigation.createPath(mob.targetFeet(), 0);
        if (path)
            return true;
        return mob.isWithinMeleeAttackRange();
    }

    bool canContinueToUse() override {
        if (!mob.hasTarget())
            return false;
        if (!followUnseen)
            return !mob.navigation.isDone();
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
        if (!Mob::PlayerTargetable)
            mob.clearTarget();
        mob.setAggressive(false);
        mob.navigation.stop();
    }

    bool requiresUpdateEveryTick() const override {
        return true;
    }

    void tick() override {
        if (!mob.hasTarget())
            return;
        const Vec3 target = mob.targetFeet();
        mob.lookControl.setLookAt(target.x, target.y + Player::EyeHeight, target.z, 30.0f, 30.0f);

        ticksUntilNextPathRecalculation = std::max(ticksUntilNextPathRecalculation - 1, 0);
        if ((followUnseen || mob.hasLineOfSightToPlayer()) &&
            ticksUntilNextPathRecalculation <= 0 &&
            (!hasPathedTarget || AiMath::distanceSqr(target, pathedTarget) >= 1.0f ||
             AiMath::randomFloat() < 0.05f)) {
            pathedTarget = target;
            hasPathedTarget = true;
            ticksUntilNextPathRecalculation = 4 + AiMath::randomInt(7);
            const float distanceSqr = AiMath::distanceSqr(mob.position, target);
            if (distanceSqr > 1024.0f)
                ticksUntilNextPathRecalculation += 10;
            else if (distanceSqr > 256.0f)
                ticksUntilNextPathRecalculation += 5;
            if (!mob.navigation.moveTo(target, 1, speedModifier)) {
                ticksUntilNextPathRecalculation += 15;
            }
        }

        ticksUntilNextAttack = std::max(ticksUntilNextAttack - 1, 0);
        if (ticksUntilNextAttack <= 0 && mob.isWithinMeleeAttackRange() &&
            mob.hasLineOfSightToPlayer()) {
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
        if (!mob.hasTarget() || !mob.grounded || mob.aiTime() < nextAllowedTick)
            return false;
        const Vec3 target = mob.targetFeet();
        const float distanceSqr = AiMath::distanceSqr(mob.position, target);
        if (distanceSqr < minRange * minRange || distanceSqr > maxRange * maxRange)
            return false;
        if (std::abs(target.y - mob.position.y) >= 1.5f)
            return false;
        if (!mob.hasLineOfSightToPlayer())
            return false;
        return AiMath::randomInt(reducedTickDelay(5)) == 0;
    }
    bool canContinueToUse() override {
        return !mob.grounded;
    }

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
    void stop() override {
        mob.leaping = false;
    }

  private:
    Mob& mob;
    float up;
    float minRange;
    float maxRange;
    int cooldown;
    long nextAllowedTick{0};
};
