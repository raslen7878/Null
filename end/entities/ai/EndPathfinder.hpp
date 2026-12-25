#pragma once

#include "EndPlayer.hpp"

#include <vector>

namespace end_dim {

class EntityWorldView;

namespace Pathfinder {

std::vector<Vec3> findPath(const EntityWorldView& world, Vec3 startFeet, Vec3 goalFeet,
                           int maxExpansions = 900, bool wideBody = false);

}

}
