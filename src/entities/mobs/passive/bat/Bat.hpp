#pragma once

#include "entities/core/Entity.hpp"

// BAT: flies around dark caves and hangs from ceilings.
class Bat : public Entity {
  public:
    explicit Bat(Vec3 feetPosition);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Bat;
    }

    static bool initialize(); // loads the skin once
    static void shutdown();

  private:
    Vec3 flight{0.0f, 0.0f, 0.0f};
    float turnTimer{0.0f};
    float wingPhase{0.0f};
    float soundTimer{3.0f};
    bool hanging{false};
};
