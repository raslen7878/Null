#pragma once

#include "entities/core/Entity.hpp"

#include "Chest.hpp" // chest boat cargo

class SkinModel;
namespace BoatModel {
bool initialize(); // needs the OpenGL context
void shutdown();
} // namespace BoatModel

// BOAT: floats on water, is paddled with W/S and turned with A/D, barely moves on land.
class Boat final : public Entity {
  public:
    Boat(Vec3 position, float yawDegrees);
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    MobType mobType() const override {
        return MobType::Boat;
    }
    void onHurt(bool died) override;
    bool hasChest{false};
    int wood{0}; // index into BoatTypes
    ChestState cargo{};
    // throttle: +1 forward, -1 backward. turn: +1 right, -1 left.
    void setRiderInput(float throttleInput, float turnInput) {
        throttle = throttleInput;
        turn = turnInput;
    }

  private:
    float throttle{0.0f};
    float turn{0.0f};
    float speed{0.0f};
    float wobble{0.0f};
    float leftStroke{0.0f};  // paddle phase, 0 = at rest
    float rightStroke{0.0f};
};
