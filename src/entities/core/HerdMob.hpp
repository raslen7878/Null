// MOBAI-FRAMEWORK (herd animals)
#pragma once

#include "entities/core/PassiveMob.hpp"

#include <cmath>

// ---- FollowHerdGoal ---------------------------------------------------------------------
// EntityManager tells each horse / donkey / llama where the nearest animal of its kind is
// (Entity::hasHerdMate / herdMatePosition). When the animal has strayed more than 7 blocks
// from it, it walks back (along a path) until it is within 4 blocks.
class FollowHerdGoal : public Goal {
  public:
    FollowHerdGoal(Mob& owner, float speed) : mob(owner), speedModifier(speed) {
        setFlags(Flag::Move);
    }
    bool canUse() override {
        return mob.hasHerdMate && distanceSqr() > 49.0f;
    }
    bool canContinueToUse() override {
        return mob.hasHerdMate && distanceSqr() > 16.0f && !mob.navigation.isDone();
    }
    void start() override {
        mob.navigation.moveTo(mob.herdMatePosition, 1, speedModifier);
        nextRepath = mob.aiTime() + 20 + AiMath::randomInt(10);
    }
    void tick() override {
        if (mob.aiTime() < nextRepath)
            return;
        nextRepath = mob.aiTime() + 20 + AiMath::randomInt(10);
        mob.navigation.moveTo(mob.herdMatePosition, 1, speedModifier);
    }
    void stop() override {
        mob.navigation.stop();
    }

  private:
    Mob& mob;
    float speedModifier;
    long nextRepath{0};

    float distanceSqr() const {
        return AiMath::horizontalDistanceSqr(mob.position, mob.herdMatePosition);
    }
};

// ---- TimedGrazeGoal ---------------------------------------------------------------------
// Graze (head down, standing still) for 3-6 s, then walk for 8-20 s. Plays `eatSound` when it
// starts. The animal owns the GrazeState (its cooldown is counted in PassiveMob::customAiStep).
class TimedGrazeGoal : public Goal {
  public:
    TimedGrazeGoal(Mob& owner, GrazeState& graze, MobSound eat)
        : mob(owner), state(graze), eatSound(eat) {
        setFlags(Flag::Move | Flag::Look);
    }
    bool canUse() override {
        return state.cooldownTicks <= 0 && mob.grounded;
    }
    bool canContinueToUse() override {
        return state.remainingTicks > 0;
    }
    bool requiresUpdateEveryTick() const override {
        return true;
    }
    void start() override {
        state.grazing = true;
        state.remainingTicks = 60 + AiMath::randomInt(61); // 3-6 s
        mob.navigation.stop();
        mob.pendingSounds.push_back(eatSound);
    }
    void tick() override {
        --state.remainingTicks;
    }
    void stop() override {
        state.grazing = false;
        state.remainingTicks = 0;
        state.cooldownTicks = 160 + AiMath::randomInt(241); // 8-20 s
    }

  private:
    Mob& mob;
    GrazeState& state;
    MobSound eatSound;
};

// Shared brain of horse, donkey and llama:
//   0 float   1 panic   5 graze   6 follow the herd / stroll   7 look at the player   8 look around
// plus the HERD_FLEE alarm: when one animal is hurt, EntityManager calls onHerdAlarm() on the
// animals of the same kind nearby and they run away too (each in a slightly different direction).
class HerdMob : public PassiveMob {
  public:
    void onHerdAlarm(Vec3 direction) override {
        if (dying || (panicGoal != nullptr && panicGoal->isPanicking()))
            return;
        // Spread the herd a little: every animal turns a bit differently.
        const float turn = AiMath::randomRange(-0.45f, 0.45f);
        const float cosine = std::cos(turn);
        const float sine = std::sin(turn);
        graze.grazing = false;
        graze.cooldownTicks = 100 + AiMath::randomInt(81); // no grazing for 5-9 s
        if (panicGoal != nullptr) {
            panicGoal->trigger(direction.x * cosine - direction.z * sine,
                               direction.x * sine + direction.z * cosine,
                               static_cast<int>(herdFleeSeconds * 0.8f * 20.0f));
        }
    }

  protected:
    HerdMob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
        : PassiveMob(feetPosition, entityWidth, entityHeight, maxHealth) {}

    void addHerdGoals(float strollModifier, MobSound eatSound) {
        goalSelector.add<FloatGoal>(0, *this);
        panicGoal = goalSelector.add<PanicGoal>(1, *this, 1.0f);
        goalSelector.add<TimedGrazeGoal>(5, *this, graze, eatSound);
        goalSelector.add<FollowHerdGoal>(6, *this,
                                         strollModifier); // before the stroll: it wins ties
        goalSelector.add<RandomStrollGoal>(6, *this, strollModifier);
        goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(8, *this);
        graze.cooldownTicks = 60 + AiMath::randomInt(141); // first graze after 3-10 s
    }

    // Hurt: run away from the attacker, and tell the herd.
    void herdHurtReaction() {
        Vec3 away = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        if (away.x == 0.0f && away.z == 0.0f) {
            const float angle = AiMath::randomRange(0.0f, 6.28318530718f);
            away = {std::cos(angle), 0.0f, std::sin(angle)};
        }
        herdAlarm = true;
        herdAlarmDirection = away;
        graze.grazing = false;
        graze.cooldownTicks = 100 + AiMath::randomInt(81); // no grazing for 5-9 s
        if (panicGoal != nullptr) {
            panicGoal->trigger(away.x, away.z, static_cast<int>(herdFleeSeconds * 20.0f));
        }
    }

    // Animals farther than this from the player are removed (the old rule).
    bool farFromPlayer() const {
        return AiMath::horizontalDistanceSqr(position, playerFeet()) > 100.0f * 100.0f;
    }

    float herdFleeSeconds{4.0f};
};
