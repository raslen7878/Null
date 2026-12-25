#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/frog/FrogModel.hpp"

// TADPOLE: a tadpole swims about in water (6 health, flops on land) and grows into a frog of its
// variant after GrowSeconds (vanilla: 20 minutes). EntityManager turns it into the frog when
// takeGrowth() says so.
class Tadpole : public Entity {
  public:
    static constexpr float GrowSeconds = 30.0f;

    // followClimate: the frog it becomes is chosen by the biome it lives in (cold / warm /
    // temperate).
    Tadpole(Vec3 feetPosition, FrogModel::Variant variant, bool followClimate = true,
            float startAge = 0.0f);

    MobType mobType() const override {
        return MobType::Tadpole;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    FrogModel::Variant variant() const {
        return frogVariant;
    }
    // True once when the tadpole is old enough; it then removes itself.
    bool takeGrowth();

  private:
    FrogModel::Variant frogVariant;
    bool followClimate;
    float climateTimer{0.0f};
    float age;
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float flopTimer{0.0f};
    float fleeTimer{0.0f};
    float animationPhase{0.0f};
    bool inWater{true};
    bool grown{false};
};
