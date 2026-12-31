// RAID phase 1: Bad Omen, waves of pillagers and witches, Hero of the Village.
// Game logic only; the bar and the icons are drawn by RaidHud.
#pragma once

#include "Math.hpp"

#include <filesystem>
#include <random>

class EntityManager;
class World;

class Raid {
  public:
    static constexpr int MaxWaves = 7;
    static constexpr float BadOmenSeconds = 6000.0f;
    static constexpr float HeroSeconds = 2400.0f;

    // What happened this frame (sounds are played by main).
    struct Events {
        bool horn{false};
        bool bell{false};
        bool bottle{false}; // OMINOUS_BOTTLE: a captain fell here
        Vec3 bottleAt{};
        bool victory{false}; // RAID_END
        bool defeat{false};
    };

    Events update(float deltaTime, World& world, EntityManager& entities, Vec3 playerPosition);
    // RAID_SAVE: raid.txt in the world folder. A raid in progress restarts its current wave.
    // RAID_WAVES: easy 3, normal 5, hard 7. A running raid keeps the one it started with.
    const char* cycleDifficulty() {
        difficulty = (difficulty + 1) % 3;
        constexpr const char* Names[3] = {"Easy (3 waves)", "Normal (5 waves)", "Hard (7 waves)"};
        return Names[difficulty];
    }
    bool save(const std::filesystem::path& directory) const;
    void load(const std::filesystem::path& directory);
    void giveBadOmen() {
        badOmen = BadOmenSeconds;
    }
    void clearBadOmen() { // on death or milk
        badOmen = 0.0f;
    }

    bool active() const {
        return running;
    }
    // RAID_END: the VICTORY / DEFEAT banner stays for a few seconds.
    bool showsResult() const {
        return resultSeconds > 0.0f;
    }
    bool won() const {
        return lastWon;
    }
    // RAID_BELL: a bell rung during a raid shows the raiders through walls for 3 s.
    void revealRaiders() {
        if (running)
            revealSeconds = 3.0f;
    }
    bool revealsRaiders() const {
        return running && revealSeconds > 0.0f;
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
    int difficulty{1};  // for the next raid: 0 easy, 1 normal, 2 hard
    int totalWaves{5};  // of the running raid
    float resultSeconds{0.0f};
    float revealSeconds{0.0f};
    bool lastWon{false};
    float waveDelay{0.0f};
    float awaySeconds{0.0f};
    float thinkSeconds{0.0f};
    float progressValue{0.0f};
    float resumeSeconds{0.0f}; // after loading: time for the villagers to appear
    Vec3 center{};
    std::mt19937 random{std::random_device{}()};

    int spawnWave(World& world, EntityManager& entities);
    void stop(EntityManager& entities);
};
