// RAID phase 1: Bad Omen, waves of pillagers and witches, Hero of the Village.
// Game logic only; the bar and the icons are drawn by RaidHud.
#pragma once

#include "Math.hpp"

#include <random>

class EntityManager;
class World;

class Raid {
  public:
    static constexpr int WaveCount = 4;
    static constexpr float BadOmenSeconds = 6000.0f;
    static constexpr float HeroSeconds = 2400.0f;

    // What happened this frame (sounds are played by main).
    struct Events {
        bool horn{false};
        bool bell{false};
    };

    Events update(float deltaTime, World& world, EntityManager& entities, Vec3 playerPosition);
    void giveBadOmen() {
        badOmen = BadOmenSeconds;
    }
    void clearBadOmen() { // on death or milk
        badOmen = 0.0f;
    }

    bool active() const {
        return running;
    }
    bool hasBadOmen() const {
        return badOmen > 0.0f;
    }
    bool isHero() const {
        return hero > 0.0f;
    }
    // Added to the villagers' opinion of the player: cheaper trades.
    int tradeBonus() const {
        return isHero() ? 100 : 0;
    }
    // 0..1: how much of the current wave is still alive.
    float progress() const {
        return progressValue;
    }

  private:
    float badOmen{0.0f};
    float hero{0.0f};
    bool running{false};
    int wave{0};
    int waveSize{0};
    float waveDelay{0.0f};
    float awaySeconds{0.0f};
    float thinkSeconds{0.0f};
    float progressValue{0.0f};
    Vec3 center{};
    std::mt19937 random{std::random_device{}()};

    int spawnWave(World& world, EntityManager& entities);
    void stop(EntityManager& entities);
};
