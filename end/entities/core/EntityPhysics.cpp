#include "EntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace end_dim {
namespace {

constexpr float Epsilon = 0.001f;
constexpr float Gravity = 24.0f;
constexpr float TerminalVelocity = 40.0f;

}

bool boxFree(Vec3 feet, float width, float height, const SolidQuery& isSolid) {
    const float half = width * 0.5f;
    const int minX = static_cast<int>(std::floor(feet.x - half + Epsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + half - Epsilon));
    const int minY = static_cast<int>(std::floor(feet.y + Epsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - Epsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - half + Epsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + half - Epsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int y = minY; y <= maxY; ++y) {
            for (int z = minZ; z <= maxZ; ++z) {
                if (isSolid(x, y, z)) return false;
            }
        }
    }
    return true;
}

float walkAndFall(WalkBody& body, float dx, float dz, float deltaTime, const SolidQuery& isSolid) {
    if (!isSolid || !std::isfinite(deltaTime) || deltaTime <= 0.0f) return 0.0f;
    const float dt = std::min(deltaTime, 0.05f);
    float walked = 0.0f;

    // One axis at a time, so the body slides along walls; a one-block step is climbed.
    const auto tryMove = [&](float moveX, float moveZ) {
        if (moveX == 0.0f && moveZ == 0.0f) return;
        Vec3 next = body.position;
        next.x += moveX;
        next.z += moveZ;
        const float length = std::sqrt(moveX * moveX + moveZ * moveZ);
        if (boxFree(next, body.width, body.height, isSolid)) {
            body.position = next;
            walked += length;
        } else if (body.onGround) {
            next.y += 1.0f;
            if (boxFree(next, body.width, body.height, isSolid)) {
                body.position = next;
                walked += length;
            }
        }
    };
    tryMove(dx, 0.0f);
    tryMove(0.0f, dz);

    body.verticalVelocity = std::max(body.verticalVelocity - Gravity * dt, -TerminalVelocity);
    const float travel = body.verticalVelocity * dt;
    const int steps = std::max(1, static_cast<int>(std::ceil(std::fabs(travel) / 0.2f)));
    body.onGround = false;
    for (int i = 0; i < steps; ++i) {
        Vec3 next = body.position;
        next.y += travel / static_cast<float>(steps);
        if (boxFree(next, body.width, body.height, isSolid)) {
            body.position = next;
        } else {
            if (body.verticalVelocity < 0.0f) {
                body.onGround = true;
                // Rest exactly on top of the block, not a little above it.
                body.position.y = std::floor(body.position.y + Epsilon);
            }
            body.verticalVelocity = 0.0f;
            break;
        }
    }
    return walked;
}

float findStandingY(int x, int z, int fromY, int toY, float width, float height,
                    const SolidQuery& isSolid) {
    if (!isSolid) return -1.0f;
    const Vec3 column{static_cast<float>(x) + 0.5f, 0.0f, static_cast<float>(z) + 0.5f};
    for (int y = fromY; y >= toY; --y) {
        Vec3 feet = column;
        feet.y = static_cast<float>(y);
        if (isSolid(x, y - 1, z) && boxFree(feet, width, height, isSolid)) {
            return static_cast<float>(y);
        }
    }
    return -1.0f;
}

bool rayIntersectsBox(Vec3 origin, Vec3 direction, Vec3 low, Vec3 high, float& hitDistance) {
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    const float lo[3] = {low.x, low.y, low.z};
    const float hi[3] = {high.x, high.y, high.z};
    float nearest = 0.0f;
    float farthest = 1.0e9f;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::fabs(d[axis]) < 1.0e-8f) {
            if (o[axis] < lo[axis] || o[axis] > hi[axis]) return false;
            continue;
        }
        float t1 = (lo[axis] - o[axis]) / d[axis];
        float t2 = (hi[axis] - o[axis]) / d[axis];
        if (t1 > t2) std::swap(t1, t2);
        nearest = std::max(nearest, t1);
        farthest = std::min(farthest, t2);
        if (nearest > farthest) return false;
    }
    hitDistance = nearest;
    return true;
}

}
