#pragma once

// GOLEM_COMBAT (MOBAI-FRAMEWORK, header-only): lets a monster fight an iron golem.
// The framework's only built-in target is the player, so this goal does it by itself:
// it looks for the nearest living iron golem (Mob::registry()), walks up to it and hurts it
// straight through Entity::hurt(). Give it a `shoot` callback for ranged mobs (skeletons).
// It stands down while the monster is busy with the player (a player target within 12 blocks).

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"

#include <algorithm>
#include <cmath>
#include <functional>
#include <utility>

class AttackGolemGoal : public Goal {
  public:
    // shootRange == 0: melee. shootRange > 0: stops that far away and calls `shoot(golem)`
    // (before the damage is applied) every 40 ticks.
    AttackGolemGoal(Mob& owner, float speed, float damagePerHit, float shootRange = 0.0f,
                    std::function<void(Mob&)> shoot = {})
        : mob(owner), speedModifier(speed), damage(damagePerHit), range(shootRange),
          onShoot(std::move(shoot)) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override {
        if (mob.aiTime() < nextSearch)
            return false;
        nextSearch = mob.aiTime() + 10 + AiMath::randomInt(10);
        if (busyWithPlayer())
            return false;
        golem = findGolem();
        return golem != nullptr;
    }
    bool canContinueToUse() override {
        return !busyWithPlayer() && isValid(golem, SearchRange * 1.5f);
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        mob.setAggressive(true);
        repathIn = 0;
        cooldown = 10;
        mob.navigation.moveTo(golem->position, 1, speedModifier);
    }
    void stop() override {
        mob.setAggressive(false);
        mob.navigation.stop();
        golem = nullptr;
    }
    void tick() override {
        if (!isValid(golem, SearchRange * 1.5f))
            return;
        mob.lookControl.setLookAt(golem->position.x, golem->position.y + golem->height * 0.7f,
                                  golem->position.z, 30.0f, 30.0f);
        const float distanceSqr = AiMath::horizontalDistanceSqr(mob.position, golem->position);
        const bool ranged = range > 0.0f;
        const bool closeEnough = ranged ? distanceSqr <= range * range * 0.64f : inReach(*golem);
        if (ranged && closeEnough) {
            mob.navigation.stop(); // stands still to shoot
        } else if (--repathIn <= 0) {
            repathIn = 6 + AiMath::randomInt(6);
            mob.navigation.moveTo(golem->position, 1, speedModifier);
        }
        cooldown = std::max(cooldown - 1, 0);
        if (cooldown > 0 || !closeEnough)
            return;
        cooldown = ranged ? 40 : std::max(mob.attackIntervalTicks, 10);
        float dx = golem->position.x - mob.position.x;
        float dz = golem->position.z - mob.position.z;
        const float length = std::sqrt(dx * dx + dz * dz);
        if (length > 1.0e-4f) {
            dx /= length;
            dz /= length;
        }
        if (onShoot) // ranged mobs shoot a real arrow: ProjectileRules + main hurt the golem
            onShoot(*golem);
        else
            golem->hurt(damage, Vec3{dx * 2.0f, 3.0f, dz * 2.0f}, false);
    }

  private:
    static constexpr float SearchRange = 14.0f;

    Mob& mob;
    float speedModifier;
    float damage;
    float range;
    std::function<void(Mob&)> onShoot;
    Mob* golem{nullptr};
    long nextSearch{0};
    int repathIn{0};
    int cooldown{0};

    bool busyWithPlayer() const {
        return mob.hasTarget() &&
               AiMath::horizontalDistanceSqr(mob.position, mob.playerFeet()) < 12.0f * 12.0f;
    }

    // The registry only holds living Mob objects, so it doubles as a "still exists" check.
    bool isValid(const Mob* other, float maxDistance) const {
        if (other == nullptr || other->mobType() != MobType::IronGolem)
            return false;
        const auto& list = Mob::registry();
        if (std::find(list.begin(), list.end(), other) == list.end())
            return false;
        if (other->dying || other->dead)
            return false;
        return AiMath::horizontalDistanceSqr(mob.position, other->position) <=
                   maxDistance * maxDistance &&
               std::abs(other->position.y - mob.position.y) < 6.0f;
    }

    Mob* findGolem() const {
        Mob* best = nullptr;
        float bestDistance = SearchRange * SearchRange;
        for (Mob* other : Mob::registry()) {
            if (other == &mob || !isValid(other, SearchRange))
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
        const float half = mob.width * 0.5f + other.width * 0.5f + mob.attackReach;
        return AiMath::horizontalDistanceSqr(mob.position, other.position) <= half * half &&
               mob.position.y < other.position.y + other.height &&
               mob.position.y + mob.height > other.position.y;
    }
};
