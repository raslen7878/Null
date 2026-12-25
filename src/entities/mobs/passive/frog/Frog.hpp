#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/frog/FrogModel.hpp"

// SLIME_FROG: a peaceful frog (vanilla: 10 health, long jumps every 5-7 s with small steps in
// between, panics when hurt, and eats small slimes within 10 blocks: when closer than 1.75
// blocks it shoots its tongue, pulls the slime in and 0.3 s later eats it). EntityManager hands
// it the nearest small slime with setPrey every frame.
class Frog : public Entity {
  public:
    explicit Frog(Vec3 feetPosition, FrogModel::Variant variant = FrogModel::Variant::Temperate);

    MobType mobType() const override {
        return MobType::Frog;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    void setPrey(Entity* target) {
        prey = target;
    }
    FrogModel::Variant variant() const {
        return frogVariant;
    }

  private:
    FrogModel::Variant frogVariant;
    Entity* prey{nullptr};
    float jumpTimer{1.0f};
    float longJumpTimer{5.0f};
    float sayTimer{8.0f};
    float eatCooldown{0.0f};
    float tongueTimer{0.0f}; // > 0 while the tongue is out
    float fleeTimer{0.0f};
    float airBlend{0.0f};
    float jumpAmount{1.0f}; // 1 = long jump pose, smaller for a little step
    float hopSpeed{2.0f};
    Vec3 hopDirection{0.0f, 0.0f, 1.0f};
    bool wasGrounded{false};
};
