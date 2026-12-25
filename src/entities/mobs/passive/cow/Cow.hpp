#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/cow/CowModel.hpp"

// Goal-based cow (MOBAI-FRAMEWORK): strolls along A* paths, grazes, looks at the player and
// runs away when hurt.
class Cow : public PassiveMob {
  public:
    explicit Cow(Vec3 feetPosition, CowModel::Variant variant = CowModel::Variant::Temperate,
                 bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Cow;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    CowModel::Variant variant;
    float sayTimer{5.0f};
};
