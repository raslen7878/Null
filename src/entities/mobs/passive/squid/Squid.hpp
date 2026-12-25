#pragma once

#include "entities/core/Entity.hpp"

class Squid : public Entity {
  public:
    explicit Squid(Vec3 feetPosition, bool baby = false, bool glow = false); // GLOW_SQUID

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Squid;
    }
    bool isGlowing() const {
        return glowing;
    } // GLOW_SQUID

  private:
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    float directionTimer{0.0f};
    float animationPhase{0.0f};
    float outOfWaterTimer{0.0f};
    float soundTimer{0.0f};
    // Minecraft's jet-propulsion cycle: the tentacles swing out and the squid pushes
    // forward during each pulse, then it relaxes and glides.
    float tentacleMovement{0.0f}; // 0 .. 2*pi
    float tentacleSpeed{0.15f};   // radians per tick (20 ticks per second)
    float tentacleAngle{0.0f};    // radians
    float thrust{0.0f};           // 0 .. 1
    float bodyPitch{0.0f};        // degrees
    bool glowing{false};          // GLOW_SQUID
};
