#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/pillager/PillagerModel.hpp"

// PILLAGER: a goal-based ranged illager (MOBAI-FRAMEWORK). It hunts the player (32 blocks),
// walks to within 8 blocks, loads for 25 ticks, waits 1-2 s and shoots an arrow (the crossbow
// itself comes later; for now it shoots with empty hands). It does not burn in daylight.
class Pillager : public Mob {
  public:
    explicit Pillager(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Pillager;
    }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // The AI calls this to shoot; main collects the shot with takeShot() and spawns the Arrow.
    void shootAt(Vec3 targetFeet);
    bool takeShot(Vec3& origin, Vec3& velocity);

    // Set by the AI, read by draw() (and by the crossbow model later).
    int crossbowChargeTicks{0}; // 0..25 while loading
    bool crossbowCharged{false}; // loaded and waiting for the moment to fire

  protected:
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
    float chargePose{0.0f}; // CROSSBOW_ANIM: 0 = hold pose, 1 = loading pose (smoothed)
    float sayTimer{4.0f};
    bool shotPending{false};
    Vec3 shotOrigin{0.0f, 0.0f, 0.0f};
    Vec3 shotVelocity{0.0f, 0.0f, 0.0f};
};
