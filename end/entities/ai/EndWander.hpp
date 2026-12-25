#pragma once

#include "EndPlayer.hpp"

namespace end_dim {

class Wander {
public:
    Vec3 update(float deltaTime);
    void turnAround();

private:
    float timer{0.0f};
    Vec3 direction{};
};

}
