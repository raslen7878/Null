#pragma once

// Lets mobs throw fireballs without including the fireball class.

#include "../entities/NetherEntity.hpp"

#include <memory>

namespace nether {

std::unique_ptr<NetherEntity> makeGhastFireball(Vec3 feet, Vec3 velocity);
// A Blaze's small fireball (feet = bottom of the ball).
std::unique_ptr<NetherEntity> makeBlazeFireball(Vec3 feet, Vec3 velocity);
// A flame burning on the ground (feet = the block cell it burns in).
std::unique_ptr<NetherEntity> makeFlame(Vec3 feet);

} // namespace nether
