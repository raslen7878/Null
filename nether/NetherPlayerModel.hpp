#pragma once

#include "NetherPlayer.hpp"

#include <vector>

namespace nether {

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
