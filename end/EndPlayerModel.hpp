#pragma once

#include "EndPlayer.hpp"

#include <vector>

namespace end_dim {

struct PlayerModelVertex {
    Vec3 position;
    Vec3 color;
};

class PlayerModel {
public:
    static std::vector<PlayerModelVertex> buildVertices(Vec3 feetPosition,
                                                        float yawDegrees);
};

}
