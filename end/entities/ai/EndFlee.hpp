#pragma once

#include "EndPlayer.hpp"

namespace end_dim {

class Flee {
public:
    void start(Vec3 awayDirection, float seconds);
    bool active() const { return timer > 0.0f; }
    Vec3 update(float deltaTime);

private:
    float timer{0.0f};
    float baseAngle{0.0f};
    float wobble{0.0f};
    float wobbleTimer{0.0f};
};

}
