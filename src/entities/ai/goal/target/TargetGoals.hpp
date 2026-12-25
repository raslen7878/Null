// MOBAI-FRAMEWORK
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
        if (!mob.hasTarget() || !Mob::PlayerTargetable)
            return false;
        const float within = mob.followRange;
        if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within)
            return false;
        if (mustSee) {
            if (mob.hasLineOfSightToPlayer()) {
                unseenTicks = 0;
            } else if (++unseenTicks > reducedTickDelay(unseenMemoryTicks)) {
                return false;
            }
        }
        return true;
    }

    void start() override {
        unseenTicks = 0;
    }
    void stop() override {
        mob.clearTarget();
    }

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
        if (interval > 0 && AiMath::randomInt(interval) != 0)
            return false;
        if (!Mob::PlayerTargetable)
            return false;
        const float within = mob.followRange * Mob::PlayerDetectionScale; // INVISIBILITY
        if (AiMath::distanceSqr(mob.position, mob.targetFeet()) > within * within)
            return false;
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
        if (stamp == 0 || stamp == lastStamp)
            return false;
        return Mob::PlayerTargetable;
    }

    void start() override {
        mob.setTarget(true);
        lastStamp = mob.hurtByPlayerStamp;
        unseenMemoryTicks = 300;
        if (alertSameType)
            alertOthers();
        TargetGoal::start();
    }

  private:
    bool alertSameType{false};
    unsigned lastStamp{0};

    void alertOthers() {
        const float within = mob.followRange;
        for (Mob* other : Mob::registry()) {
            if (other == &mob || other->dying || other->dead || other->hasTarget() ||
                other->mobType() != mob.mobType()) {
                continue;
            }
            const float dx = other->position.x - mob.position.x;
            const float dz = other->position.z - mob.position.z;
            if (std::abs(dx) > within || std::abs(dz) > within ||
                std::abs(other->position.y - mob.position.y) > 10.0f) {
                continue;
            }
            other->setTarget(true);
        }
    }
};
