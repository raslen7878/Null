#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/armadillo/ArmadilloModel.hpp"

// Goal-based armadillo (MOBAI-FRAMEWORK). It strolls along A* paths; the roll-up / peek /
// unroll cycle (scared by a close or moving player, or by being hurt) is the same state
// machine as before, now running on the 20 Hz AI clock. While rolled up a goal holds its
// movement, so it stands still.
class Armadillo : public Mob {
  public:
    explicit Armadillo(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Armadillo;
    }

    bool isRolledUp() const {
        return rolled;
    }
    // BRUSH: true when the armadillo lets itself be brushed; it then drops a scute.
    bool brush();

  protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    void rollUp(float seconds);
    void unroll();
    void updateCurlState(float deltaTime);

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    bool rolled{false};
    float rollHoldTimer{0.0f}; // seconds left before it may unroll
    float settleTimer{0.0f};   // squash animation after rolling / unrolling
    bool unrolling{false};     // opening up, can be cancelled if it gets scared again
    bool unrollStartPlayed{false};
    float brushCooldown{0.0f};
    float unrollDelay{0.0f};
    float sayTimer{8.0f};
    int lastStepIndex{0};
    Vec3 lastPlayerPosition{0.0f, 0.0f, 0.0f};
    bool hasLastPlayerPosition{false};
    bool wasGroundedBeforePhysics{false};
    float fallSpeedBeforePhysics{0.0f};
};
