#pragma once
// LEADS: leashed mobs follow the player, a fence knot or the wandering trader.
// The state lives on the entity (Entity::leashed...) and is not saved with the world.
#include "entities/core/EntityManager.hpp"

#include <GL/glew.h>

class World;

namespace leads {

bool canLeash(MobType type);
// Moves the leashed mobs and breaks ropes. `dropped` gets one position per lead to drop.
void update(const World& world, EntityManager& entities, Vec3 playerFeet, float deltaTime,
            std::vector<Vec3>& dropped);
// Ties every mob the player is leading to the fence at this block. Returns true if any.
bool tieToFence(EntityManager& entities, int x, int y, int z);
void draw(GLuint shaderProgram, const EntityManager& entities);
void shutdown();

} // namespace leads
