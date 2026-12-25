#pragma once

// SILVERFISH and ENDERMITE (MOBAI-FRAMEWORK, header-only): tiny hostile bugs that chew on the
// player. Same brain for both: melee attack, stroll, look around; being hit alerts the others of
// the same kind (HurtByTargetGoal::setAlertOthers). Differences:
//   silverfish : 1 damage, notices the player from 12 blocks
//   endermite  : 2 damage, notices the player from 16 blocks, disappears after 2 minutes
// Not done yet: hiding inside stone (infested blocks) and endermen attacking endermites.

#include "entities/ai/goal/CommonGoals.hpp"
#include "entities/ai/goal/target/TargetGoals.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/silverfish/SilverfishModel.hpp"

#include <algorithm>
#include <array>
#include <cmath>

class Silverfish : public Mob {
  public:
    explicit Silverfish(Vec3 feetPosition, bool endermiteVariant = false)
        : Mob(feetPosition, 0.4f, 0.3f, 8.0f), endermite(endermiteVariant) {
        movementSpeed = 3.7f;
        followRange = endermite ? 16.0f : 12.0f;
        eyeHeight = 0.13f;
        jumpSpeed = 6.5f;
        turnSpeed = 540.0f;
        yaw = AiMath::randomRange(-180.0f, 180.0f);
        sayTimer = AiMath::randomRange(3.0f, 9.0f);
        registerGoals();
    }

    MobType mobType() const override {
        return endermite ? MobType::Endermite : MobType::Silverfish;
    }
    bool isEndermite() const {
        return endermite;
    }
    // main calls this every frame: true when the bug bit the player since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }

    void onHurt(bool died) override {
        if (endermite) {
            pendingSounds.push_back(died ? MobSound::EndermiteDeath : MobSound::EndermiteHurt);
        } else {
            pendingSounds.push_back(died ? MobSound::SilverfishDeath : MobSound::SilverfishHurt);
        }
    }

    void draw(GLuint shaderProgram) const override {
        const SkinModel* model = SilverfishModel::get(endermite);
        if (model == nullptr)
            return;
        constexpr float Pi = 3.14159265f;
        constexpr float RadToDeg = 57.29577951f;
        constexpr std::size_t MaxParts = SilverfishModel::SilverfishPartCount;
        std::array<float, MaxParts> pitch{};
        std::array<float, MaxParts> yawAngles{};
        std::array<Vec3, MaxParts> offsets{};
        const float t = animTime * 20.0f * 0.9f; // vanilla uses ticks: 0.9 rad per tick
        const std::size_t segments =
            endermite ? SilverfishModel::EndermiteSegments : SilverfishModel::SilverfishSegments;
        for (std::size_t i = 0; i < segments; ++i) {
            const float phase = t + static_cast<float>(i) * 0.15f * Pi;
            const float away = std::abs(static_cast<float>(i) - 2.0f);
            const float yawAmount = endermite ? 0.01f : 0.05f;
            const float sideAmount = endermite ? 0.1f : 0.2f;
            yawAngles[i] = std::cos(phase) * Pi * yawAmount * (1.0f + away) * RadToDeg;
            offsets[i] = Vec3{std::sin(phase) * Pi * sideAmount * away, 0.0f, 0.0f};
        }
        if (!endermite) { // the three plates follow segments 2, 4 and 1
            constexpr std::array<std::size_t, 3> Follow{2, 4, 1};
            for (std::size_t layer = 0; layer < 3; ++layer) {
                yawAngles[7 + layer] = yawAngles[Follow[layer]];
                offsets[7 + layer] = offsets[Follow[layer]];
            }
        }
        const std::size_t count =
            endermite ? SilverfishModel::EndermitePartCount : SilverfishModel::SilverfishPartCount;

        const float progress = deathProgress();
        const float fall = std::sqrt(std::min(1.0f, progress * 1.6f));
        const float roll = -90.0f * fall;
        const float flash = dying ? 0.3f + 0.7f * (1.0f - progress) : hurtTimer / Entity::HurtDuration;
        model->draw(shaderProgram, position, yaw, pitch.data(), count, flash, roll,
                    yawAngles.data(), nullptr, 0.0f, Vec3{0.0f, 0.0f, 0.0f},
                    Vec3{0.0f, 0.0f, 0.0f}, Vec3{1.0f, 1.0f, 1.0f}, Vec3{1.0f, 0.1f, 0.1f},
                    offsets.data());
    }

  protected:
    void frameStart(World& world, float deltaTime) override {
        (void)world;
        if (endermite) { // an endermite lives for 2 minutes
            lifeSeconds -= deltaTime;
            if (lifeSeconds <= 0.0f)
                dead = true;
        }
    }

    void afterPhysics(float deltaTime) override {
        const bool moving = isMoving();
        animTime += deltaTime;
        walkPhase += (moving ? moveSpeed : 0.0f) * deltaTime * 6.0f;
        const int stepIndex = static_cast<int>(walkPhase / 3.14159265f);
        if (stepIndex != lastStepIndex) {
            lastStepIndex = stepIndex;
            if (grounded && moving)
                pendingSounds.push_back(endermite ? MobSound::EndermiteStep
                                                  : MobSound::SilverfishStep);
        }
        sayTimer -= deltaTime;
        if (sayTimer <= 0.0f) {
            pendingSounds.push_back(endermite ? MobSound::EndermiteSay : MobSound::SilverfishSay);
            sayTimer = hasTarget() ? AiMath::randomRange(3.0f, 6.0f) : AiMath::randomRange(8.0f, 20.0f);
        }
    }

  private:
    void registerGoals() override {
        constexpr float StrollModifier = 1.2f / 3.7f;
        goalSelector.add<FloatGoal>(1, *this);
        goalSelector.add<MeleeAttackGoal>(4, *this, 1.0f, false);
        goalSelector.add<RandomStrollGoal>(5, *this, StrollModifier);
        goalSelector.add<LookAtPlayerGoal>(6, *this, 6.0f);
        goalSelector.add<RandomLookAroundGoal>(6, *this);

        targetSelector.add<HurtByTargetGoal>(1, *this)->setAlertOthers();
        targetSelector.add<NearestAttackablePlayerGoal>(2, *this, true);
    }

    bool endermite{false};
    float lifeSeconds{120.0f};
    float animTime{0.0f};
    float walkPhase{0.0f};
    float sayTimer{5.0f};
    int lastStepIndex{0};
};

// Convenience name: new Endermite(position).
class Endermite : public Silverfish {
  public:
    explicit Endermite(Vec3 feetPosition) : Silverfish(feetPosition, true) {}
};
