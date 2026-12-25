#pragma once

#include "Math.hpp"

class World;
class Entity;

namespace EntityPhysics {

bool collidesAt(const World& world, Vec3 feet, float width, float height,
                bool blockOnUnloadedHorizontal);

// Moves `feet` along one axis (0=x, 1=y, 2=z). Returns true if blocked.
bool moveAxis(const World& world, Vec3& feet, int axis, float distance, float width, float height);

// Gravity + collision for one frame, using entity.velocity.
void step(const World& world, Entity& entity, float deltaTime);

} // namespace EntityPhysics
