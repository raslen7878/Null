#pragma once

#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/axolotl/AxolotlModel.hpp"

// AXOLOTL: a slow swimmer that walks to the water when it is on land, hunts small sea animals
// and plays dead when it is hurt. Like Fish, Squid and Dolphin it is a plain Entity that moves
// itself (the Mob framework has no real swimming).
class Axolotl : public Entity {
  public:
    explicit Axolotl(Vec3 feetPosition, AxolotlModel::Variant variant = AxolotlModel::Variant::Lucy,
                     bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Axolotl;
    }

    AxolotlModel::Variant variant() const {
        return skin;
    }

    // main tells every axolotl each frame where the nearest prey (cod, salmon, squid) is.
    void setPrey(Vec3 bodyCentre);
    // True on the frame the axolotl bites its prey: the caller then hurts the prey (2 damage).
    bool tryBite(Vec3 preyBodyCentre);

  private:
    void chooseDirection();
    void chooseLandHeading(const World& world);
    bool findWaterDirection(const World& world, Vec3& direction) const;
    void turnTowardsVelocity(float deltaTime, float rate);

    AxolotlModel::Variant skin;
    Vec3 swimDirection{0.0f, 0.0f, 1.0f};
    Vec3 landHeading{0.0f, 0.0f, 1.0f};
    Vec3 preyPosition{0.0f, 0.0f, 0.0f};
    float preyTimer{0.0f}; // > 0: preyPosition is fresh
    float directionTimer{0.0f};
    float landTimer{0.0f};
    float soundTimer{0.0f};
    float panicTimer{0.0f};
    float playDeadTimer{0.0f};
    float playDeadBlend{0.0f}; // 0..1, how far it has rolled onto its side
    float biteCooldown{0.0f};
    float outOfWaterTimer{0.0f};
    float damageTimer{0.0f};
    float animationPhase{0.0f};
    float limbAmount{0.0f};
    float pitchDegrees{0.0f}; // + = nose down
    bool inWater{false};
    bool moving{false};
    bool wantsToWalk{false};
};
