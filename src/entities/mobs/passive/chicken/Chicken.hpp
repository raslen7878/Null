#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/chicken/ChickenModel.hpp"

// Goal-based chicken (MOBAI-FRAMEWORK): strolls, flaps and glides when falling, lays eggs,
// runs away when hurt.
class Chicken : public PassiveMob {
  public:
    explicit Chicken(Vec3 feetPosition, bool baby = false,
                     ChickenModel::Variant variant = ChickenModel::Variant::Temperate);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Chicken;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float sayTimer{5.0f};
    float flapPhase{0.0f};
    float flapAmount{0.0f};
    float eggTimer{300.0f};
    ChickenModel::Variant skinVariant{ChickenModel::Variant::Temperate};
};
