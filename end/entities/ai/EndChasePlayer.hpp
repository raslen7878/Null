#pragma once

#include "EndPlayer.hpp"

#include <cstddef>
#include <vector>

namespace end_dim {

class EntityWorldView;

class ChasePlayer {
public:
    bool update(const EntityWorldView& world, Vec3 selfFeet, float selfEyeHeight,
                Vec3 playerFeet, float deltaTime, Vec3& direction, bool& wantsJump);
    void setWideBody(bool wide) { wideBody = wide; }

private:
    bool hasMemory{false};
    Vec3 lastKnown{};
    float memoryTimer{0.0f};
    bool wideBody{false};
    std::vector<Vec3> path;
    std::size_t pathIndex{0};
    float repathTimer{0.0f};
};

}
