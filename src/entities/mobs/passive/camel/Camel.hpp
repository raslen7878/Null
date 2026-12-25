#pragma once

#include "entities/core/PassiveMob.hpp"

// Goal-based camel (MOBAI-FRAMEWORK) with a sitting cycle like Minecraft's:
//   Standing -> SittingDown (2.0 s) -> Sitting -> StandingUp (2.6 s) -> Standing
// While sitting or changing pose it does not walk. A hurt camel stands up at once and runs.
class Camel : public PassiveMob {
  public:
    enum class Pose { Standing, SittingDown, Sitting, StandingUp };

    explicit Camel(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Camel;
    }

    // True while it is sitting or in the middle of sitting down / standing up.
    bool isSitting() const {
        return pose != Pose::Standing;
    }
    Pose currentPose() const {
        return pose;
    }

    // ---- used by the sit goal (Camel.cpp) ----
    void sitDown();
    void standUp();
    void standUpInstantly();
    int poseTicks() const {
        return poseTick;
    } // AI ticks (20/s) in the current pose
    int sitCooldown() const {
        return sitCooldownTicks;
    }
    void setSitCooldown(int ticks) {
        sitCooldownTicks = ticks;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    Pose pose{Pose::Standing};
    int poseTick{0};
    float jumpTimer{0.0f};
    float sayTimer{6.0f};
    int sitCooldownTicks{60};
};
