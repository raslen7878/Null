#pragma once

#include "Math.hpp"

struct GLFWwindow;
class World;

class Player {
  public:
    static constexpr float Height = 1.8f;
    static constexpr float Width = 0.6f;
    static constexpr float EyeHeight = 1.62f;

    explicit Player(Vec3 initialFeetPosition = {8.0f, 45.0f, 20.0f});

    void update(GLFWwindow* window, World& world, Camera& camera, float deltaTime);
    void syncCamera(Camera& camera) const;
    void teleport(Vec3 feetPosition);
    void setSpeedMultiplier(float multiplier) {
        speedMultiplier = multiplier > 0.0f ? multiplier : 1.0f;
    }
    // JUMP_BOOST: 1 = normal jump, 1.24 = Jump Boost I.
    void setJumpMultiplier(float multiplier) {
        jumpMultiplier = multiplier > 0.0f ? multiplier : 1.0f;
    }

    Vec3 position() const {
        return feetPosition;
    }
    Vec3 velocity() const {
        return movementVelocity;
    }
    bool isGrounded() const {
        return grounded;
    }
    bool isFlying() const {
        return flying;
    } // NOCLIP
    bool jumpedThisFrame() const {
        return jumpedThisFrameFlag;
    }
    // SNEAK_SPRINT: Shift = sneak (30% speed, no falling off edges, lower eyes);
    // double-tap W or Ctrl + W = sprint.
    bool isSneaking() const {
        return sneakingFlag;
    }
    // JAVA_PLAYER: no sprinting with 3 drumsticks or less; a sprint hit ends the sprint
    void allowSprint(bool allowed) {
        sprintAllowed = allowed;
    }
    void stopSprinting() {
        sprintingFlag = false;
    }
    bool isSprinting() const {
        return sprintingFlag;
    }
    // Called by main every frame before update(): update() sets it again when it runs.
    void releaseSneak() {
        sneakingFlag = false;
    }
    // SNEAK_HITBOX: 1.8 standing, 1.5 sneaking.
    float hitboxHeight() const {
        return bodyHeight;
    }
    // SWIMMING
    bool inWater() const {
        return inWaterFlag;
    }
    bool inLava() const {
        return inLavaFlag;
    } // LAVA
    // Breath of the Nautilus: no air is lost while riding a nautilus.
    bool headUnderwater() const {
        return headUnderwaterFlag && !riding;
    }
    void setRiding(bool value) {
        riding = value;
    }
    bool isRiding() const {
        return riding;
    }
    // SIT: seated on the ground (T) or riding.
    void setSitting(bool value) {
        sitting = value;
    }
    bool isSitting() const {
        return sitting;
    }
    bool isSeated() const {
        return sitting || riding;
    }
    float takeLandingDistance();
    void setSlowFalling(bool value) {
        slowFalling = value;
    } // REDSTONE_SLOW_FALLING
    bool slowFalling{false};
    bool intersectsBlock(int blockX, int blockY, int blockZ) const;
    // Pushes the player (explosions): x/z = horizontal speed that fades out quickly,
    // y = upward speed.
    void addImpulse(Vec3 impulse);

  private:
    Vec3 feetPosition;
    Vec3 movementVelocity{0.0f, 0.0f, 0.0f};
    bool grounded{false};
    bool jumpedThisFrameFlag{false};
    float fallDistance{0.0f};
    float landingDistance{0.0f};
    Vec3 impulseVelocity{0.0f, 0.0f, 0.0f};
    bool inWaterFlag{false}; // SWIMMING
    bool headUnderwaterFlag{false};
    bool inLavaFlag{false}; // LAVA
    bool riding{false};
    bool sitting{false};                // SIT
    mutable float sitDropCurrent{0.0f}; // how far the eyes dropped
    bool flying{false};                 // NOCLIP
    float speedMultiplier{1.0f};
    float jumpMultiplier{1.0f}; // JUMP_BOOST
    bool flyKeyWasDown{false};
    bool sneakingFlag{false};  // SNEAK_SPRINT
    bool sprintingFlag{false};
    bool sprintAllowed{true};
    bool wasForwardDown{false};
    float sprintTapTimer{0.0f};
    bool hitWallLastFrame{false};
    float bodyHeight{Height}; // SNEAK_HITBOX
    mutable float sneakDropCurrent{0.0f}; // how far the eyes dropped while sneaking
    bool waterAt(const World& world, float y) const;
    bool lavaAt(const World& world, float y) const;                  // LAVA
    void updateFlight(GLFWwindow* window, Camera& camera, float dt); // NOCLIP

    // DRIPSTONE_COLLISION: withPointed = pointed dripstone counts as solid too.
    bool collidesAt(const World& world, Vec3 feet, bool blockOnUnloadedHorizontal,
                    bool withPointed = true) const;
    bool moveAxis(World& world, int axis, float distance);
};
