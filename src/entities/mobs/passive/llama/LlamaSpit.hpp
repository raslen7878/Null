#pragma once

#include "entities/core/Entity.hpp"

// Shared by the llama (it aims) and the spit (it flies), so they always agree.
namespace LlamaSpitPhysics {
constexpr float Speed = 14.0f;   // blocks per second
constexpr float Gravity = 10.0f; // blocks per second squared (a small arc)
constexpr float Lifetime = 4.0f; // seconds before it disappears
} // namespace LlamaSpitPhysics

// The projectile a hurt llama spits at the player. `position` is its centre.
class LlamaSpit : public Entity {
  public:
    LlamaSpit(Vec3 center, Vec3 launchVelocity);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    MobType mobType() const override {
        return MobType::LlamaSpit;
    }

    // True once, when the spit reached the player (the caller applies the damage).
    bool takeHit();

  private:
    float age{0.0f};
    float hitAge{0.0f};
    float spin{0.0f};
    bool hit{false};
    bool hitTaken{false};
};
