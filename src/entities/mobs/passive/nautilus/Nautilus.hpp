#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

class Nautilus : public Entity {
  public:
    explicit Nautilus(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Nautilus;
    }

    // main.cpp calls this every frame: true once, on the frame a dashing nautilus
    // touches the player (then main hurts the player and applies the knockback).
    bool attackPlayer(Vec3 playerPosition);
    Vec3 attackDirection() const {
        return dashDirection;
    }

    // main.cpp: bubbles to spawn this frame (a burst while dashing, a few while swimming).
    int takeBubbles() {
        const int count = pendingBubbles;
        pendingBubbles = 0;
        return count;
    }
    Vec3 bubbleOrigin() const {
        return Vec3{position.x, position.y + height * 0.5f, position.z};
    }

    // main.cpp, every frame: the player holds a fish (a calm nautilus follows them).
    void setPlayerHoldsFish(bool holds) {
        playerHoldsFish = holds;
    }
    // Right click with an item. True if the nautilus took it (the item is used up): a fish
    // heals it; a pufferfish may tame a wild one (1/3).
    bool feed(CraftItem item);
    // Right click with a saddle. True if it was equipped (tamed adults only).
    bool saddle();
    bool isTamed() const {
        return tamed;
    }
    void restoreTamed() { // PET-SAVE
        tamed = true;
        persistent = true;
    }
    bool isSaddled() const {
        return saddled;
    }
    void setSaddled(bool value) {
        saddled = value;
    } // the nautilus screen

    // Riding: main.cpp gives the rider's wish every frame: the world direction to swim in
    // (zero = none) and whether SPACE was pressed this frame (dash).
    void setRiderInput(Vec3 wish, bool dash) {
        riderActive = true;
        riderWish = wish;
        riderDash = dash;
    }

  private:
    enum class State { Swim, Ready, Dash, Rest };

    State state{State::Swim};
    float stateTimer{0.0f};
    float angerSeconds{0.0f};
    bool hitThisDash{false};
    bool inWater{true};
    float outOfWaterTimer{0.0f};

    bool tamed{false};
    bool saddled{false};
    bool persistent{false};
    bool playerHoldsFish{false};

    bool riderActive{false};
    Vec3 riderWish{0.0f, 0.0f, 0.0f};
    bool riderDash{false};
    float rideSpeed{0.0f};
    float dashCooldown{0.0f};

    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    Vec3 dashDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float pulseTimer{0.0f};
    float thrust{0.0f};
    float soundTimer{0.0f};
    float landSoundTimer{0.0f};
    float bubbleAccumulator{0.0f};
    int pendingBubbles{0};
    float bodyPitch{0.0f};
    float finPhase{0.0f};
};
