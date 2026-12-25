#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/rabbit/RabbitModel.hpp"

// Goal-based rabbit (MOBAI-FRAMEWORK): strolls along A* paths in hops, runs away (hopping
// faster) when the player comes within 6 blocks or when it is hurt, looks around.
class Rabbit : public PassiveMob {
  public:
    explicit Rabbit(Vec3 feetPosition, bool baby = false,
                    RabbitModel::Variant variant = RabbitModel::Variant::Brown);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Rabbit;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    bool isFleeing() const {
        return panicGoal != nullptr && panicGoal->isPanicking();
    }

    RabbitModel::Variant skinVariant{RabbitModel::Variant::Brown};
    float hopTimer{0.0f};
    float hopPhase{0.0f};
    float soundTimer{0.0f};
};
