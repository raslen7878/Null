#pragma once

#include "Math.hpp"

#include <cstddef>
#include <vector>

class World;

// Sight + memory + path following.
//  - Sees the player only with a clear line of sight (or when very close).
//  - Remembers where it last saw the player and keeps going there.
//  - Follows an A* path, recomputed a few times per second.
class ChasePlayer {
  public:
    // Returns true while hunting (seeing the player or searching the last known spot).
    // `direction` is a unit vector (y = 0), zero when it should stand still.
    // `wantsJump` is true when the next waypoint is higher than the mob.
    bool update(const World& world, Vec3 selfFeet, float selfEyeHeight, Vec3 playerFeet,
                float deltaTime, Vec3& direction, bool& wantsJump);

    // For mobs wider than one block (spider): paths keep away from walls.
    void setWideBody(bool wide) {
        wideBody = wide;
    }

  private:
    bool hasMemory{false};
    Vec3 lastKnown{0.0f, 0.0f, 0.0f};
    float memoryTimer{0.0f};

    bool wideBody{false};

    std::vector<Vec3> path;
    std::size_t pathIndex{0};
    float repathTimer{0.0f};
};
