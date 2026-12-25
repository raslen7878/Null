// MOBAI-FRAMEWORK
#pragma once

#include <cstdint>

class Mob;

// Controls turn what goals ASK for into inputs on the mob (speed, direction, jump, look).
// They do not move the mob themselves: Mob::update applies the inputs and runs physics.
// Method bodies live in entities/core/MobImpl.hpp.

class MoveControl {
  public:
    explicit MoveControl(Mob& owner) : mob(owner) {}

    void setWantedPosition(float x, float y, float z, float speedModifier) {
        wantedX = x;
        wantedY = y;
        wantedZ = z;
        speedMod = speedModifier;
        if (operation != Operation::Jumping)
            operation = Operation::MoveTo;
    }
    bool hasWanted() const {
        return operation == Operation::MoveTo;
    }
    float speedModifier() const {
        return speedMod;
    }
    void setWait() {
        operation = Operation::Wait;
    }
    void tick();

  private:
    enum class Operation : std::uint8_t { Wait, MoveTo, Jumping };
    Mob& mob;
    Operation operation{Operation::Wait};
    float wantedX{0.0f};
    float wantedY{0.0f};
    float wantedZ{0.0f};
    float speedMod{0.0f};
};

class LookControl {
  public:
    explicit LookControl(Mob& owner) : mob(owner) {}

    // yMaxRotSpeed / xMaxRotAngle: maximum degrees turned per AI tick (20 ticks/second).
    void setLookAt(float x, float y, float z, float yMaxRotSpeed = 10.0f,
                   float xMaxRotAngle = 40.0f) {
        wantedX = x;
        wantedY = y;
        wantedZ = z;
        yRotSpeed = yMaxRotSpeed;
        xRotSpeed = xMaxRotAngle;
        lookAtCooldown = 2;
    }
    bool isLookingAtTarget() const {
        return lookAtCooldown > 0;
    }
    void tick();

  private:
    Mob& mob;
    int lookAtCooldown{0};
    float wantedX{0.0f};
    float wantedY{0.0f};
    float wantedZ{0.0f};
    float yRotSpeed{10.0f};
    float xRotSpeed{40.0f};
};

class JumpControl {
  public:
    explicit JumpControl(Mob& owner) : mob(owner) {}
    void jump() {
        wantsJump = true;
    }
    void tick();

  private:
    Mob& mob;
    bool wantsJump{false};
};
