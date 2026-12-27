// RAID: the vex, the small flying spirit an evoker summons. It flies through blocks.
#pragma once

#include "entities/core/Mob.hpp"

namespace VexModel {
bool initialize(); // call while the OpenGL context is current
void shutdown();
} // namespace VexModel

class Vex : public Mob {
  public:
    explicit Vex(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Vex;
    }
    void draw(GLuint shaderProgram) const override;
    // Moves the vex towards the player; true when its blade hits him this frame.
    bool hunt(Vec3 playerPosition, float deltaTime);

  protected:
    void afterPhysics(float deltaTime) override;
    void onHurt(bool died) override;

  private:
    Vec3 flight{};
    float life{45.0f};
    float rest{1.5f}; // hovers before the next charge
    float animation{0.0f};
    float sayTimer{2.0f};
    bool charging{false};
};
