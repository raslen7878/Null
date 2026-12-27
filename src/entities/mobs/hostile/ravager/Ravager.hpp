// RAID: the ravager, the big beast of the raid waves (skin 128 x 128,
// assets/textures/entity/illager/ravager.png).
#pragma once

#include "entities/core/Mob.hpp"

namespace RavagerModel {
// Call while the OpenGL context is current.
bool initialize();
void shutdown();
} // namespace RavagerModel

class Ravager : public Mob {
  public:
    explicit Ravager(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Ravager;
    }
    void draw(GLuint shaderProgram) const override;
    void registerGoals() override;
    // main.cpp: true on the frame the bite hits the player.
    bool attackPlayer(Vec3 playerPosition);

  protected:
    void afterPhysics(float deltaTime) override;
    void onHurt(bool died) override;

  private:
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float bite{0.0f};
    float sayTimer{4.0f};
};
