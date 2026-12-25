#pragma once

#include "entities/ai/Flee.hpp"
#include "entities/ai/Wander.hpp"
#include "entities/core/Entity.hpp"
#include "entities/mobs/passive/goat/GoatModel.hpp"

class Goat : public Entity {
  public:
    // Screaming goats are rare (2%): same model, different sounds.
    explicit Goat(Vec3 feetPosition, bool baby = false);

    void update(World& world, Vec3 playerPosition, float deltaTime) override;
    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Goat;
    }

    // main.cpp calls this every frame: true once, on the frame a charging goat reaches
    // the player (then main hurts the player and applies the knockback).
    bool attackPlayer(Vec3 playerPosition);
    // Direction (x/z) of the charge, for the knockback.
    Vec3 ramDirection() const {
        return ramDir;
    }

  private:
    enum class State { Roam, PreRam, Charge, Recover };

    bool screaming{false};
    Wander wander;
    Flee flee;
    State state{State::Roam};
    float stateTimer{0.0f};
    float ramCooldown{0.0f};
    float blockedSeconds{0.0f};
    bool hitThisRam{false};
    Vec3 ramDir{0.0f, 0.0f, 1.0f};
    // The player's movement, to know when they are standing still.
    Vec3 lastPlayerPosition{0.0f, 0.0f, 0.0f};
    bool hasLastPlayer{false};
    float standingSeconds{0.0f};
    float jumpTimer{3.0f};
    float walkPhase{0.0f};
    float walkBlend{0.0f};
    float headPitch{0.0f}; // extra degrees the head is lowered (ram)
    float sayTimer{8.0f};
    int lastStepIndex{0};
};
