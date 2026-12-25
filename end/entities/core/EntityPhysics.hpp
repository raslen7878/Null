#pragma once

#include "EndPlayer.hpp"

#include <functional>

namespace end_dim {

using SolidQuery = std::function<bool(int, int, int)>;

// A creature that walks and falls (feet position, box of width x height).
struct WalkBody {
    Vec3 position;
    float yaw{0.0f};              // facing: forward is (cos yaw, sin yaw)
    float verticalVelocity{0.0f};
    bool onGround{false};
    float width{0.6f};
    float height{2.9f};
};

// True when a box standing at `feet` overlaps no solid block.
bool boxFree(Vec3 feet, float width, float height, const SolidQuery& isSolid);

// Moves the body by (dx, dz) blocks, climbing single steps, then lets gravity
// act for dt seconds. Returns the distance it really walked.
float walkAndFall(WalkBody& body, float dx, float dz, float deltaTime, const SolidQuery& isSolid);

// Scans a column from fromY down to toY for a place to stand (free box above a
// solid block). Returns the feet height, or -1 when there is none.
float findStandingY(int x, int z, int fromY, int toY, float width, float height,
                    const SolidQuery& isSolid);

// Ray against an axis-aligned box; hitDistance is where the ray enters it.
bool rayIntersectsBox(Vec3 origin, Vec3 direction, Vec3 low, Vec3 high, float& hitDistance);

}
