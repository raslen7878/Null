#pragma once

#include "entities/core/Mob.hpp"

// Goal-based creeper (MOBAI-FRAMEWORK). The fuse works like vanilla: a "swell" counter in
// AI ticks that goes up while the SwellGoal is lit and down otherwise.
class Creeper : public Mob {
  public:
    // CREEPER_FEAR: set by EntityManager every frame: an ocelot is close, run from it.
    void setFearSource(bool afraidNow, Vec3 from) {
        afraid = afraidNow;
        fearFrom = from;
    }

    static constexpr float FuseDuration = 1.5f; // seconds from the first hiss to the blast

    explicit Creeper(Vec3 feetPosition);

    MobType mobType() const override {
        return MobType::Creeper;
    }
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;

    // True exactly once, when the fuse has burnt down. The caller then creates the explosion.
    bool takeExplosion();
    Vec3 explosionCenter() const {
        return {position.x, position.y + 0.9f, position.z};
    }

    // Used by the SwellGoal: +1 = the fuse burns, -1 = it goes back down.
    int swellDirection() const {
        return swellDir;
    }
    void setSwellDirection(int direction) {
        swellDir = direction;
    }

  protected:
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;
    void whileDying(float deltaTime) override;
    void beforePhysics(float deltaTime) override; // CREEPER_FEAR
    bool isAiFrozen() const override {
        return exploded;
    } // waiting for the explosion

  private:
    void registerGoals() override;

    float walkPhase{0.0f};
    float walkBlend{0.0f};
    int swell{0}; // AI ticks of fuse burnt (30 = explode)
    int swellDir{-1};
    float lastX{0.0f};
    float lastZ{0.0f};
    bool hasLastPosition{false};
    bool exploded{false};
    bool explosionTaken{false};
    bool afraid{false}; // CREEPER_FEAR
    Vec3 fearFrom{0.0f, 0.0f, 0.0f};
};
