#pragma once

#include "entities/core/Entity.hpp"

// DOLPHIN: swims around (sometimes towards the player), leaps out of the water now and then,
// panics when hurt and slowly dies out of the water. Like Fish and Squid it is a plain Entity
// that moves itself (the Mob framework has no real swimming).
class Dolphin : public Entity {
  public:
    explicit Dolphin(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Dolphin;
    }

    // Right click with raw cod / salmon: it eats the fish (heals, calms down). Returns true
    // when the item was accepted (the caller then uses one up).
    bool tryFeed(CraftItem item);
    // Called by main every frame: true on the frame a ram lands on the player.
    bool attackPlayer(Vec3 playerPosition);
    Vec3 attackDirection() const {
        return lungeDirection;
    }

  private:
    void chooseDirection(Vec3 playerPosition);
    bool tryLeap(const World& world);
    void updateLeap(World& world, float deltaTime);
    void turnTowardsVelocity(float deltaTime, float rate);

    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float swimSoundTimer{0.0f};
    float jumpTimer{0.0f};
    int jumpAttempts{0};
    float panicTimer{0.0f};
    unsigned lastHurtStamp{0}; // last value of hurtByPlayerStamp we reacted to
    float angryTimer{0.0f};    // > 0: hunting the player after being hit by them
    float attackCooldown{0.0f};
    Vec3 lungeDirection{0.0f, 0.0f, 1.0f};
    float outOfWaterTimer{0.0f};
    float damageTimer{0.0f};
    float leapTime{0.0f};
    float animationPhase{0.0f};
    float pitchDegrees{0.0f}; // + = nose down
    bool leaping{false};
    bool moving{false};
};
