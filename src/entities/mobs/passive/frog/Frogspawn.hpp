#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/frog/FrogModel.hpp"

// TADPOLE: frogspawn floating on the water. After 3-10 minutes (vanilla: 3600-12000 ticks) it
// hatches into 2-6 tadpoles of its variant (EntityManager spawns them when takeHatchCount() > 0).
class Frogspawn : public Entity {
  public:
    explicit Frogspawn(Vec3 surfacePosition,
                       FrogModel::Variant variant = FrogModel::Variant::Temperate,
                       float hatchSeconds = -1.0f);

    MobType mobType() const override {
        return MobType::Frogspawn;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    FrogModel::Variant variant() const {
        return frogVariant;
    }
    // 0 until it hatches, then the number of tadpoles (once); the spawn then removes itself.
    int takeHatchCount();

  private:
    FrogModel::Variant frogVariant;
    float hatchTimer;
    bool hatched{false};
};
