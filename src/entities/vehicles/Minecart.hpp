#pragma once

#include "entities/core/Entity.hpp"

#include "Chest.hpp" // CHEST_MINECART

class SkinModel;
namespace MinecartModel {
bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* chest();
} // namespace MinecartModel

class Minecart final : public Entity {
  public:
    explicit Minecart(Vec3 position, Vec3 launchDirection = {0.0f, 0.0f, 1.0f});
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    MobType mobType() const override {
        return MobType::Minecart;
    }
    void onHurt(bool died) override;
    bool hasChest{false};
    ChestState cargo{};
    // throttle: +1 = forward, -1 = brake, 0 = coast. forward = rider's view.
    void setRiderInput(float throttleInput, Vec3 forward) {
        throttle = throttleInput;
        riderForward = forward;
    }

  private:
    float throttle{0.0f};
    float wobble{0.0f};     // MINECART_WOBBLE: seconds left
    float wobbleSide{1.0f}; // every hit starts to the other side
    float slopePitch{0.0f}; // RAIL_ICON_FIX
    Vec3 riderForward{0.0f, 0.0f, 1.0f};
};
