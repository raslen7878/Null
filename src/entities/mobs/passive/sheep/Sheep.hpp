#pragma once

#include "DyeColor.hpp" // DYES
#include "entities/core/PassiveMob.hpp"

// Goal-based sheep (MOBAI-FRAMEWORK): strolls, grazes (the wool grows back faster while the
// head is down), looks at the player, runs away when hurt.
class Sheep : public PassiveMob {
  public:
    explicit Sheep(Vec3 feetPosition, bool baby = false);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    // Returns true (and queues 1-3 wool drops) when the sheep was shorn.
    bool shear();
    bool isSheared() const {
        return sheared;
    }
    // DYES
    DyeColor woolColor() const {
        return color;
    }
    // Dyes the wool. Returns false (and changes nothing) when the sheep is shorn,
    // dying, or already that color, so the caller keeps the dye item.
    bool dye(DyeColor newColor);
    MobType mobType() const override {
        return MobType::Sheep;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float sayTimer{5.0f};
    bool sheared{false};
    float woolRegrowTimer{0.0f};
    DyeColor color{DyeColor::White}; // DYES
};
