#pragma once

#include "Math.hpp"

#include <random>
#include <vector>

class World;
class DroppedItems;
class BlockBreakParticles;
class EntityManager;
class Entity;

struct ExplosionResult {
    float playerDamage{0.0f};             // before armour
    Vec3 playerImpulse{0.0f, 0.0f, 0.0f}; // x/z = horizontal speed, y = upward speed
    std::vector<Vec3> chainTnt;
};

// An explosion like a creeper's (power 3): hurts and throws away the nearby mobs, destroys
// blocks in a rough sphere (chests and furnaces survive) and marks `source` as dead.
// The damage and push for the PLAYER are returned: the caller applies them.
ExplosionResult createExplosion(World& world, DroppedItems& droppedItems,
                                BlockBreakParticles& particles, EntityManager& entities,
                                Entity* source, Vec3 center, Vec3 playerFeet, std::mt19937& random,
                                float power = 3.0f);
