#pragma once

#include "Math.hpp"

class World;

namespace Vision {

// True if no solid block lies on the straight line between the two points.
bool canSee(const World& world, Vec3 from, Vec3 to);

} // namespace Vision
