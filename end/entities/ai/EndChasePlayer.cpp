#include "EndChasePlayer.hpp"

#include "EndEntityWorld.hpp"
#include "EndPathfinder.hpp"
#include "EndVision.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

constexpr float VisionRange = 24.0f;
constexpr float HearingRange = 3.0f;
constexpr float MemorySeconds = 7.0f;
constexpr float StopDistance = 1.0f;
constexpr float ArriveDistance = 1.5f;
constexpr float PlayerEyeHeight = 1.55f;
constexpr float WaypointReach = 0.35f;
unsigned repathCounter = 0;

float distance(Vec3 a, Vec3 b) {
    const float x = a.x - b.x;
    const float y = a.y - b.y;
    const float z = a.z - b.z;
    return std::sqrt(x * x + y * y + z * z);
}

}

bool ChasePlayer::update(const EntityWorldView& world, Vec3 selfFeet,
                         float selfEyeHeight, Vec3 playerFeet, float deltaTime,
                         Vec3& direction, bool& wantsJump) {
    direction = {};
    wantsJump = false;
    repathTimer -= deltaTime;
    const Vec3 selfEye{selfFeet.x, selfFeet.y + selfEyeHeight, selfFeet.z};
    const Vec3 playerEye{playerFeet.x, playerFeet.y + PlayerEyeHeight, playerFeet.z};
    const Vec3 toPlayer{playerFeet.x - selfFeet.x,
                        playerFeet.y - selfFeet.y,
                        playerFeet.z - selfFeet.z};
    const bool sees = distance(selfFeet, playerFeet) <= HearingRange
        || (distance(selfFeet, playerFeet) <= VisionRange
            && Vision::canSee(world, selfEye, playerEye));
    const bool hadMemory = hasMemory;
    if (sees) {
        lastKnown = playerFeet;
        memoryTimer = MemorySeconds;
        hasMemory = true;
    } else if (hasMemory && (memoryTimer -= deltaTime) <= 0.0f) {
        hasMemory = false;
    }
    if (!hasMemory) {
        path.clear();
        pathIndex = 0;
        return false;
    }
    if (!hadMemory) repathTimer = 0.0f;

    const float goalX = lastKnown.x - selfFeet.x;
    const float goalZ = lastKnown.z - selfFeet.z;
    const float horizontalDistance = std::sqrt(goalX * goalX + goalZ * goalZ);
    if (!sees && horizontalDistance < ArriveDistance) {
        hasMemory = false;
        path.clear();
        pathIndex = 0;
        return false;
    }
    if (sees && horizontalDistance <= StopDistance && std::abs(toPlayer.y) < 2.0f) {
        path.clear();
        pathIndex = 0;
        return true;
    }
    if (repathTimer <= 0.0f) {
        repathTimer = 0.4f + 0.02f * static_cast<float>(repathCounter++ % 10);
        path = Pathfinder::findPath(world, selfFeet, lastKnown, 900, wideBody);
        pathIndex = 0;
    }
    while (pathIndex < path.size()) {
        const Vec3 waypoint = path[pathIndex];
        const float dx = waypoint.x - selfFeet.x;
        const float dz = waypoint.z - selfFeet.z;
        if (dx * dx + dz * dz < WaypointReach * WaypointReach
            && std::abs(waypoint.y - selfFeet.y) < 1.1f) {
            ++pathIndex;
        } else {
            break;
        }
    }
    Vec3 aim{};
    if (pathIndex < path.size()) {
        aim = path[pathIndex];
        wantsJump = aim.y > selfFeet.y + 0.5f;
    } else if (sees) {
        aim = lastKnown;
    }
    const float dx = aim.x - selfFeet.x;
    const float dz = aim.z - selfFeet.z;
    const float length = std::sqrt(dx * dx + dz * dz);
    if (length > 0.001f) direction = {dx / length, 0.0f, dz / length};
    return true;
}

}
