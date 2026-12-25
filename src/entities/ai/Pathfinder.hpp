#pragma once

#include "Math.hpp"

#include <vector>

class World;

namespace Pathfinder {

// A* over walkable cells for a 2-block-tall mob. Supports flat steps, diagonals,
// 1-block step-ups and drops of up to 3 blocks.
// Returns waypoints (cell centers at feet level), excluding the starting cell.
// If the goal is unreachable within the budget, returns a path to the closest
// cell found. Returns an empty vector if there is nothing to follow.
std::vector<Vec3> findPath(const World& world, Vec3 startFeet, Vec3 goalFeet,
                           int maxExpansions = 900, bool wideBody = false);
// wideBody: for mobs wider than one block (spider). Such a mob is kept away from
// walls and never routed between two walls that are one block apart.

} // namespace Pathfinder
