#pragma once

#include "Math.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/mobs/hostile/creaking/Creaking.hpp"

#include <random>
#include <vector>

class World;

// CREAKING: wakes the creaking hearts of the Pale Garden at night and gives each one a Creaking.
//
//  * The hearts near the player are found by sweeping the area around the player one slice at a
//  time.
//  * At night a heart that sits between two logs and has the player within 32 blocks wakes up (the
//    block changes to CreakingHeartAwake, a visual change that is not saved) and spawns ONE
//    Creaking on the ground within 16 blocks of it, never closer than 10 blocks to the player.
//  * By day, or when the player goes away, the heart goes back to sleep and its Creaking collapses.
//    When the heart is broken, the Creaking collapses too.
class CreakingSpawner {
  public:
    void update(World& world, EntityManager& entities, Vec3 playerPosition, bool night,
                float deltaTime);
    void clear() {
        hearts.clear();
    }

  private:
    struct Heart {
        int x;
        int y;
        int z;
        Creaking* creaking{nullptr};
        float cooldown{0.0f};
    };

    std::vector<Heart> hearts;
    float scanTimer{0.0f};
    float tickTimer{0.0f};
    int slice{0};
    std::mt19937 random{std::random_device{}()};

    void scanSlice(World& world, Vec3 playerPosition);
    void tickHearts(World& world, EntityManager& entities, Vec3 playerPosition, bool night);
    Creaking* trySpawn(World& world, EntityManager& entities, const Heart& heart,
                       Vec3 playerPosition);
    static Creaking* aliveCreaking(const EntityManager& entities, Creaking* creaking);
};
