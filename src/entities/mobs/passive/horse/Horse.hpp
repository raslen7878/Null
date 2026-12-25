#pragma once

#include "entities/core/HerdMob.hpp"
#include "entities/mobs/passive/horse/HorseModel.hpp"

// Goal-based horse (MOBAI-FRAMEWORK): strolls along A* paths, grazes, stays with its herd,
// gallops away when hurt (and the herd with it), looks at the player.
class Horse : public HerdMob {
  public:
    explicit Horse(Vec3 feetPosition, bool baby = false,
                   HorseModel::Variant variant = HorseModel::Variant::Brown);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Horse;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;
    void drawFoal(GLuint shaderProgram, const SkinModel& model) const;
    bool isGalloping() const {
        return panicGoal != nullptr && panicGoal->isPanicking();
    }

    HorseModel::Variant skinVariant{HorseModel::Variant::Brown};
    float sayTimer{10.0f};
};
