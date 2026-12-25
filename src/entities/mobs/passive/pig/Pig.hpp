#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/pig/PigModel.hpp"

// Goal-based pig (MOBAI-FRAMEWORK).
class Pig : public PassiveMob {
  public:
    explicit Pig(Vec3 feetPosition, PigModel::Variant variant = PigModel::Variant::Temperate,
                 bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Pig;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    PigModel::Variant variant;
    float sayTimer{5.0f};
};
