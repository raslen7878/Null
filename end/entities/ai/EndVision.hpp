#pragma once

#include "EndPlayer.hpp"

namespace end_dim {

class EntityWorldView;

namespace Vision {

bool canSee(const EntityWorldView& world, Vec3 from, Vec3 to);

}

}
