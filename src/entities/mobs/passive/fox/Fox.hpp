#pragma once

#include "entities/core/PassiveMob.hpp"
#include "entities/mobs/passive/fox/FoxModel.hpp"

// Goal-based fox (MOBAI-FRAMEWORK).
//   by day  : strolls, then falls asleep after standing still for a few seconds
//   at night: awake; hunts the nearest chicken or rabbit (EntityManager picks it, see
//             setPrey): runs it down along a path, pounces from 2-4 blocks, bites for 2
//   always  : skittish (runs away when the player comes within 7 blocks) and panics when hurt
class Fox : public PassiveMob {
  public:
    explicit Fox(Vec3 feetPosition, bool baby = false,
                 FoxModel::Variant variant = FoxModel::Variant::Red);

    void draw(GLuint shaderProgram) const override;
    void onHurt(bool died) override;
    MobType mobType() const override {
        return MobType::Fox;
    }

    // main.cpp: foxes sleep during the day and are awake at night.
    void setNighttime(bool night) {
        nighttime = night;
    }
    // EntityManager (every frame): the nearest chicken or rabbit, or nullptr.
    // The pointer is only used during the next update().
    void setPrey(Entity* target) {
        prey = target;
    }
    bool isSleeping() const {
        return sleeping;
    }

    // ---- used by the fox goals (Fox.cpp) ----
    bool isNighttime() const {
        return nighttime;
    }
    Entity* currentPrey() const {
        return prey;
    } // valid during update() only
    int idleTicks() const {
        return idleCount;
    }
    void setSleeping(bool value) {
        sleeping = value;
    }

  protected:
    void frameStart(World& world, float deltaTime) override;
    void customAiStep() override;
    void afterPhysics(float deltaTime) override;
    void whileDying(float deltaTime) override;

  private:
    void registerGoals() override;

    FoxModel::Variant variant;
    Entity* prey{nullptr};
    bool nighttime{false};
    bool sleeping{false};
    int idleCount{0}; // AI ticks without moving
    float sleepBlend{0.0f};
    float sayTimer{8.0f};
    float sleepSoundTimer{10.0f};
};
