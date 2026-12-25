#pragma once

#include "Math.hpp"

// Random wandering: walk in a random direction for a while, then idle or turn.
class Wander {
  public:
    // Returns a unit direction (y = 0), or a zero vector while idling.
    Vec3 update(float deltaTime);

    // Call after bumping into a wall: head off in a roughly opposite direction.
    void turnAround();

  private:
    float timer{0.0f};
    Vec3 direction{0.0f, 0.0f, 0.0f};
};
