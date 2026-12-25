#pragma once

#include "entities/core/Entity.hpp"

// TURTLE: slow on the beach, fast in the sea. Like Fish, Squid and Dolphin it is a plain Entity
// that moves itself (the Mob framework only walks on dry ground).
class Turtle : public Entity {
  public:
    explicit Turtle(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Turtle;
    }

    // main tells every turtle each frame whether the player holds seagrass (they follow it).
    void setPlayerHoldsSeagrass(bool holds) {
        playerHoldsSeagrass = holds;
    }
    // Seagrass on a baby: it grows up faster. Returns true when it was accepted.
    bool tryFeedSeagrass();
    // TURTLE_EGGS: the beach where it was born / spawned. A mother lays her eggs there.
    Vec3 homePosition() const {
        return homePos;
    }

  private:
    void chooseHeading(const World& world);
    bool findWaterDirection(const World& world, Vec3& direction) const;
    void onGrownUp();

    Vec3 homePos{0.0f, 0.0f, 0.0f}; // TURTLE_EGGS
    Vec3 heading{0.0f, 0.0f, 1.0f}; // wanted direction (unit vector)
    bool wantsToMove{false};
    bool inWater{false};
    bool playerHoldsSeagrass{false};
    float directionTimer{0.0f};
    float soundTimer{0.0f};
    float stepTimer{0.0f};
    float swimSoundTimer{0.0f};
    float panicTimer{0.0f};
    float hopTimer{0.0f};
    float limbPhase{0.0f};
    float limbAmount{0.0f};
    float pitchDegrees{0.0f}; // + = nose down
};
