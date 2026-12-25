
#include "entities/ai/ChasePlayer.hpp"
#include "entities/ai/Pathfinder.hpp"
#include "entities/ai/Vision.hpp"

#include <cmath>

namespace {

constexpr float VisionRange = 24.0f;
constexpr float HearingRange = 3.0f;
constexpr float MemorySeconds = 7.0f;
constexpr float StopDistance = 1.0f;
constexpr float ArriveDistance = 1.5f;
constexpr float PlayerEyeHeight = 1.62f;
constexpr float WaypointReach = 0.35f;

unsigned repathCounter = 0;

} // namespace

bool ChasePlayer::update(const World& world, Vec3 selfFeet, float selfEyeHeight, Vec3 playerFeet,
                         float deltaTime, Vec3& direction, bool& wantsJump) {
    direction = {0.0f, 0.0f, 0.0f};
    wantsJump = false;
    repathTimer -= deltaTime;

    const Vec3 selfEye{selfFeet.x, selfFeet.y + selfEyeHeight, selfFeet.z};
    const Vec3 playerEye{playerFeet.x, playerFeet.y + PlayerEyeHeight, playerFeet.z};

    const Vec3 toPlayer = playerFeet - selfFeet;
    const float distance = std::sqrt(dot(toPlayer, toPlayer));

    const bool sees = distance <= HearingRange ||
                      (distance <= VisionRange && Vision::canSee(world, selfEye, playerEye));

    const bool hadMemory = hasMemory;

    if (sees) {
        lastKnown = playerFeet;
        memoryTimer = MemorySeconds;
        hasMemory = true;
    } else if (hasMemory) {
        memoryTimer -= deltaTime;
        if (memoryTimer <= 0.0f) {
            hasMemory = false;
        }
    }

    if (!hasMemory) {
        path.clear();
        pathIndex = 0;
        return false;
    }

    if (!hadMemory) {
        repathTimer = 0.0f;
    }

    const Vec3 goal = lastKnown;
    const float goalDx = goal.x - selfFeet.x;
    const float goalDz = goal.z - selfFeet.z;
    const float horizontal = std::sqrt(goalDx * goalDx + goalDz * goalDz);

    if (!sees && horizontal < ArriveDistance) {
        hasMemory = false;
        path.clear();
        pathIndex = 0;
        return false;
    }

    if (sees && horizontal <= StopDistance && std::abs(toPlayer.y) < 2.0f) {
        path.clear();
        pathIndex = 0;
        return true;
    }

    if (repathTimer <= 0.0f) {
        repathTimer = 0.4f + 0.02f * static_cast<float>(repathCounter++ % 10);

        path = Pathfinder::findPath(world, selfFeet, goal, 900, wideBody);
        pathIndex = 0;
    }

    while (pathIndex < path.size()) {
        const Vec3& waypoint = path[pathIndex];

        const float wx = waypoint.x - selfFeet.x;
        const float wz = waypoint.z - selfFeet.z;

        if (wx * wx + wz * wz < WaypointReach * WaypointReach &&
            std::abs(waypoint.y - selfFeet.y) < 1.1f) {
            ++pathIndex;
        } else {
            break;
        }
    }

    if (pathIndex < path.size()) {
        const Vec3& aim = path[pathIndex];

        wantsJump = aim.y > selfFeet.y + 0.5f;

        const float ax = aim.x - selfFeet.x;
        const float az = aim.z - selfFeet.z;
        const float length = std::sqrt(ax * ax + az * az);

        if (length > 0.001f) {
            direction = {ax / length, 0.0f, az / length};
        }
    } else if (sees) {
        // Direct approach is allowed only while the player is visible.
        const float ax = goal.x - selfFeet.x;
        const float az = goal.z - selfFeet.z;
        const float length = std::sqrt(ax * ax + az * az);

        if (length > 0.001f) {
            direction = {ax / length, 0.0f, az / length};
        }
    }

    return true;
}
