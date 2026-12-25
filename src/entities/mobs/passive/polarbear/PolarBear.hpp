#pragma once

#include "entities/ai/Flee.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/polarbear/PolarBearModel.hpp"

// POLAR_BEAR: a neutral mob. It wanders until it is hurt, then the adult chases and bites
// the player for a while. An adult also attacks a player who comes close to its cub, and
// a hurt cub makes the adults around it angry. Cubs follow the nearest adult and run away
// when hurt; they never attack.
class PolarBear : public Entity {
  public:
    explicit PolarBear(Vec3 feetPosition, bool baby = false);

    MobType mobType() const override {
        return MobType::PolarBear;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    void onHerdAlarm(Vec3 awayDirection) override;

    // True once when an angry adult is within reach of the player (then main.cpp hurts
    // the player). Restarts a cooldown.
    bool attackPlayer(Vec3 playerPosition);

    // Set by EntityManager every frame.
    void setProtectingCub(bool value) {
        protectingCub = value;
    }
    void setMother(bool has, Vec3 position) {
        hasMother = has;
        motherPosition = position;
    }
    bool isAngry() const {
        return angerTimer > 0.0f;
    }

  private:
    void makeAngry(float seconds);

    Wander wander;
    Flee flee;
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float stateTimer{0.0f};
    float sayTimer{10.0f};
    float angerTimer{0.0f};
    float attackCooldown{0.0f};
    int lastStepIndex{0};
    bool protectingCub{false};
    bool hasMother{false};
    Vec3 motherPosition{0.0f, 0.0f, 0.0f};
};
