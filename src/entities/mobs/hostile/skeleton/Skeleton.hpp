#pragma once

#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"

// SKELETON: a goal-based archer (MOBAI-FRAMEWORK). It hunts the player (16 blocks), walks
// into bow range (15 blocks) and shoots an arrow about every 1.5 s while it can see you.
// It burns in daylight like the zombie. Drops 0-2 bones and 0-2 arrows.
class Skeleton : public Mob {
  public:
    explicit Skeleton(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Skeleton;
    }

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    void updateSunExposure(const World& world, bool daytime, float deltaTime);

    // The AI calls this to shoot; main collects the shot with takeShot() and spawns the Arrow.
    void shootAt(Vec3 targetFeet);
    bool takeShot(Vec3& origin, Vec3& velocity);
    // SKELETON_AI: the AI asks for a sideways / back-and-forth slide (blocks per second) while it
    // keeps facing the player.
    void setStrafe(bool on, float velocityX, float velocityZ) {
        strafing = on;
        strafeVelX = on ? velocityX : 0.0f;
        strafeVelZ = on ? velocityZ : 0.0f;
        if (!on)
            strafeBlocked = false;
    }
    bool takeStrafeBlocked() {
        const bool blocked = strafeBlocked;
        strafeBlocked = false;
        return blocked;
    }
    int bowPullTicks{0}; // SKELETON_PULL: how long the bow has been drawn (the AI sets it)

    bool isStray() const {
        return stray;
    } // REDSTONE_STRAY: the skin of a snowy biome

  protected:
    void frameStart(World& world, float deltaTime) override; // REDSTONE_STRAY
    void beforePhysics(float deltaTime) override;
    void afterPhysics(float deltaTime) override;

  private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float animTime{0.0f};
    float sayTimer{4.0f};
    int lastStepIndex{0};
    float sunCheckTimer{0.25f};
    float sunExposureTime{0.0f};
    bool shotPending{false};
    bool strafing{false};
    bool strafeBlocked{false};
    float strafeVelX{0.0f};
    float strafeVelZ{0.0f};
    bool stray{false}; // REDSTONE_STRAY
    Vec3 shotOrigin{0.0f, 0.0f, 0.0f};
    Vec3 shotVelocity{0.0f, 0.0f, 0.0f};
};
