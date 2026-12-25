#pragma once

#include "entities/core/Mob.hpp"

// Goal-based spider (MOBAI-FRAMEWORK): hostile at night or when hurt, neutral by day,
// leaps at the target and climbs walls while hunting.
class Spider : public Mob {
  public:
    // caveVariant: the small poisonous cave spider (same brain, smaller body).
    explicit Spider(Vec3 feetPosition, bool caveVariant = false);

    MobType mobType() const override {
        return caveSpider ? MobType::CaveSpider : MobType::Spider;
    }
    bool isCaveSpider() const {
        return caveSpider;
    }
    // main: after attackPlayer() returns true, apply Poison to the player when this is true
    // (vanilla: Easy none, Normal 7 s, Hard 15 s).
    bool poisonsOnHit() const {
        return caveSpider;
    }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // main calls this every frame: true when the spider landed a hit since the last call.
    bool attackPlayer(Vec3 playerPosition) {
        (void)playerPosition;
        return takeAttack();
    }
    // main sets this every frame (true at night). By day the spider only fights back.
    void setNighttimeActive(bool active) {
        nighttimeActive = active;
    }
    bool isNighttimeActive() const {
        return nighttimeActive;
    }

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
    float climbTimer{0.0f}; // how long it has been climbing without a break
    float climbHold{0.0f};  // keeps the pose for a moment at the top
    float climbBlend{0.0f}; // 0 = walking pose, 1 = belly on the wall
    bool nighttimeActive{false};
    bool caveSpider{false};
};
