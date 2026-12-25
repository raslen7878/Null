#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/hostile/slime/SlimeModel.hpp"

// SLIME_FROG: a slime hops around and, when the player is near, hops towards them. Size 4
// (large), 2 (medium) or 1 (small). Health = size * size. Medium and large slimes hurt on
// touch (damage = size); the small ones are harmless. A dead slime of size 2 or 4 splits into
// 2-4 slimes of half its size (EntityManager spawns them, see takeSplitCount).
class Slime : public Entity {
  public:
    explicit Slime(Vec3 feetPosition, int size = 4);

    MobType mobType() const override {
        return MobType::Slime;
    }
    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    int size() const {
        return slimeSize;
    }
    float contactDamage() const {
        return slimeSize > 1 ? static_cast<float>(slimeSize) : 0.0f;
    }
    // True once when the slime touches the player (then main.cpp hurts the player).
    bool attackPlayer(Vec3 playerPosition);
    // How many smaller slimes this dead slime still has to spawn (returns it once, then 0).
    int takeSplitCount();

  private:
    int slimeSize;
    float jumpTimer{1.0f};
    float attackCooldown{0.0f};
    float stretch{0.0f}; // > 0 stretched (in the air), < 0 squashed (just landed)
    float hopSpeed{2.5f};
    Vec3 hopDirection{0.0f, 0.0f, 1.0f};
    bool wasGrounded{false};
    int splitCount{0};
};
