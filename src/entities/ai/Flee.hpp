#pragma once

#include "Math.hpp"

// Run away in a roughly fixed direction for a few seconds, with a little wobble.
class Flee {
  public:
    // awayDirection: horizontal direction to run in (zero = random direction).
    void start(Vec3 awayDirection, float seconds);
    bool active() const {
        return timer > 0.0f;
    }
    // Unit direction (y = 0), or zero when no longer fleeing.
    Vec3 update(float deltaTime);

  private:
    float timer{0.0f};
    float baseAngle{0.0f};
    float wobble{0.0f};
    float wobbleTimer{0.0f};
};
