// MOBAI-FRAMEWORK (passive animals)
#pragma once

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/PassiveGoals.hpp"
#include "entities/core/Mob.hpp"

#include <algorithm>
#include <cmath>

// Shared brain and animation state of the farm animals (cow, sheep, pig, chicken):
//   0 float   1 panic when hurt   5 graze (cow, sheep)   6 stroll   7 look at player   8 look
//   around
class PassiveMob : public Mob {
  protected:
    PassiveMob(Vec3 feetPosition, float entityWidth, float entityHeight, float maxHealth)
        : Mob(feetPosition, entityWidth, entityHeight, maxHealth) {}

    // Call from registerGoals(). strollModifier = walking speed as a fraction of movementSpeed
    // (movementSpeed is the PANIC speed).
    void addPassiveGoals(float strollModifier, bool grazes) {
        goalSelector.add<FloatGoal>(0, *this);
        panicGoal = goalSelector.add<PanicGoal>(1, *this, 1.0f);
        if (grazes) {
            goalSelector.add<GrazeGoal>(5, *this, graze);
            graze.cooldownTicks = 80 + AiMath::randomInt(161); // first graze after 4-12 s
        }
        goalSelector.add<RandomStrollGoal>(6, *this, strollModifier);
        goalSelector.add<LookAtPlayerGoal>(7, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(8, *this);
    }

    // Run away from the attacker (Entity::hurt stored the knockback pointing away from him).
    void startPanic(float seconds) {
        graze.grazing = false;
        const Vec3 away = normalize(Vec3{knockback.x, 0.0f, knockback.z});
        if (panicGoal != nullptr)
            panicGoal->trigger(away.x, away.z, static_cast<int>(seconds * 20.0f));
    }

    void customAiStep() override {
        Mob::customAiStep();
        if (!graze.grazing && graze.cooldownTicks > 0)
            --graze.cooldownTicks;
    }

    // Walk cycle + head-down blend. Returns true when a footstep should sound.
    bool animate(float deltaTime, float phaseRate) {
        constexpr float Pi = 3.14159265f;
        const bool moving = isMoving();
        animTime += deltaTime;
        walkBlend += ((moving ? 1.0f : 0.0f) - walkBlend) * std::min(1.0f, 10.0f * deltaTime);
        headBlend += ((graze.grazing ? 1.0f : 0.0f) - headBlend) * std::min(1.0f, 6.0f * deltaTime);
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * phaseRate;
        const int stepIndex = static_cast<int>(walkPhase / Pi);
        bool stepped = false;
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            stepped = grounded && moving;
        }
        return stepped;
    }

    // Head pitch/yaw for the model: grazing pulls the head down, otherwise it follows the
    // LookControl (looking at the player).
    float headPitchAngle(float grazeDegrees) const {
        return headBlend * grazeDegrees + (1.0f - headBlend) * (dying ? 0.0f : modelHeadPitch());
    }
    float headYawAngle() const {
        return dying ? 0.0f : (1.0f - headBlend) * relativeHeadYaw();
    }

    PanicGoal* panicGoal{nullptr};
    GrazeState graze;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
    float headBlend{0.0f}; // 0 = head up, 1 = head down (grazing)
    int lastStepIndex{0};
};
