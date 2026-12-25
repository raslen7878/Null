#pragma once

#include "EndPlayer.hpp"

namespace end_dim {

class Entity;
class EntityWorldView;

namespace EntityPhysics {

bool collidesAt(const EntityWorldView& world, Vec3 feet, float width, float height,
                bool blockOnUnloadedHorizontal);
bool moveAxis(const EntityWorldView& world, Vec3& feet, int axis, float distance,
              float width, float height);
void step(const EntityWorldView& world, Entity& entity, float deltaTime);

}

}
