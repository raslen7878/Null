#pragma once

// Mob AI for the Nether: line of sight, wandering, A* pathfinding and a chase
// brain with memory. Ported from the overworld's src/entities/ai, but it only
// needs a "is this block solid" query (unloaded chunks must count as solid)
// and an optional "is this block lava" query, so it does not depend on World.
// Header-only: no CMake change needed.

#include "NetherEntity.hpp"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <functional>
#include <queue>
#include <random>
#include <unordered_map>
#include <unordered_set>
#include <vector>

namespace nether {
namespace ai {

inline float randomRange(float low, float high) {
    static std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(low, high)(generator);
}

inline float horizontalDistance(Vec3 a, Vec3 b) {
    const float dx = a.x - b.x;
    const float dz = a.z - b.z;
    return std::sqrt(dx * dx + dz * dz);
}

// True if no solid block lies on the straight line between the two points.
inline bool canSee(const BlockQuery& solid, Vec3 from, Vec3 to) {
    const float dx = to.x - from.x;
    const float dy = to.y - from.y;
    const float dz = to.z - from.z;
    const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
    const int samples = std::max(1, static_cast<int>(distance / 0.25f));
    for (int index = 1; index < samples; ++index) {
        const float t = static_cast<float>(index) / static_cast<float>(samples);
        if (solid(static_cast<int>(std::floor(from.x + dx * t)),
                  static_cast<int>(std::floor(from.y + dy * t)),
                  static_cast<int>(std::floor(from.z + dz * t)))) {
            return false;
        }
    }
    return true;
}

// Is it safe to take a step of `ahead` blocks along `direction`? False for a
// drop of more than 3 blocks and for lava on the way down.
inline bool safeToWalk(const BlockQuery& solid, const BlockQuery& liquid,
                       Vec3 feet, Vec3 direction, float ahead = 0.9f) {
    const int cx = static_cast<int>(std::floor(feet.x + direction.x * ahead));
    const int cz = static_cast<int>(std::floor(feet.z + direction.z * ahead));
    const int baseY = static_cast<int>(std::floor(feet.y + 0.1f));
    for (int drop = 0; drop <= 3; ++drop) {
        if (liquid && liquid(cx, baseY - drop, cz)) return false;
        if (solid(cx, baseY - 1 - drop, cz)) return true;
    }
    return false;
}

// Random wandering: walk in a random direction for a while, then idle or turn.
class Wander {
public:
    // Unit direction (y = 0), or zero while idling.
    Vec3 update(float deltaTime) {
        timer -= deltaTime;
        if (timer <= 0.0f) {
            if (randomRange(0.0f, 1.0f) < 0.4f) {
                direction = {0.0f, 0.0f, 0.0f};
                timer = randomRange(1.0f, 3.0f);
            } else {
                const float angle = randomRange(0.0f, 6.2831853f);
                direction = {std::cos(angle), 0.0f, std::sin(angle)};
                timer = randomRange(2.0f, 5.0f);
            }
        }
        return direction;
    }

    // After bumping into a wall or an edge: head off roughly the other way.
    void turnAround() {
        const float away = std::atan2(direction.z, direction.x) + 3.14159265f;
        const float angle = away + randomRange(-1.0f, 1.0f);
        direction = {std::cos(angle), 0.0f, std::sin(angle)};
        timer = randomRange(1.5f, 4.0f);
    }

private:
    float timer{0.0f};
    Vec3 direction{0.0f, 0.0f, 0.0f};
};

namespace detail {

struct Node {
    int x, y, z;
    float g;
    int parent;
};

struct QueueEntry {
    float f;
    int index;
    bool operator>(const QueueEntry& other) const { return f > other.f; }
};

struct Neighbor {
    int x, y, z;
    float cost;
};

inline std::uint64_t keyOf(int x, int y, int z) {
    constexpr int Offset = 1 << 20;
    const std::uint64_t ux = static_cast<std::uint64_t>(x + Offset) & 0x1FFFFFull;
    const std::uint64_t uy = static_cast<std::uint64_t>(y + Offset) & 0x1FFFFFull;
    const std::uint64_t uz = static_cast<std::uint64_t>(z + Offset) & 0x1FFFFFull;
    return (ux << 42) | (uy << 21) | uz;
}

struct Grid {
    const BlockQuery& solidFn;
    const BlockQuery* liquidFn;
    bool wide{false};   // body wider than one block: keep away from walls

    bool solid(int x, int y, int z) const { return solidFn(x, y, z); }
    bool liquid(int x, int y, int z) const {
        return liquidFn != nullptr && *liquidFn && (*liquidFn)(x, y, z);
    }
    // A wide body cannot squeeze between two walls one block apart.
    bool tight(int x, int y, int z) const {
        return (solid(x - 1, y, z) && solid(x + 1, y, z))
            || (solid(x, y, z - 1) && solid(x, y, z + 1));
    }
    bool nearWall(int x, int y, int z) const {
        return solid(x - 1, y, z) || solid(x + 1, y, z)
            || solid(x, y, z - 1) || solid(x, y, z + 1);
    }
    // A 2-block-tall body fits here and it is not lava.
    bool passable(int x, int y, int z) const {
        return !solid(x, y, z) && !solid(x, y + 1, z) && !liquid(x, y, z);
    }
    bool walkable(int x, int y, int z) const {
        return passable(x, y, z) && solid(x, y - 1, z);
    }
    bool snapToGround(int x, int& y, int z, int maxDown) const {
        for (int up = 0; up < 2 && solid(x, y, z); ++up) ++y;
        for (int down = 0; down <= maxDown; ++down) {
            if (walkable(x, y - down, z)) {
                y -= down;
                return true;
            }
        }
        return false;
    }
};

inline void collectNeighbors(const Grid& grid, int x, int y, int z,
                             std::vector<Neighbor>& out) {
    static const int Directions[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1},
                                         {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
    constexpr int MaxDrop = 3;
    out.clear();
    for (int i = 0; i < 8; ++i) {
        const int dx = Directions[i][0];
        const int dz = Directions[i][1];
        const int nx = x + dx;
        const int nz = z + dz;

        if (i >= 4) {  // diagonal: both side cells must be free (no corner clipping)
            if (!grid.passable(x + dx, y, z) || !grid.passable(x, y, z + dz)) continue;
            if (grid.walkable(nx, y, nz)) out.push_back({nx, y, nz, 1.414f});
            continue;
        }

        if (grid.passable(nx, y, nz)) {
            if (grid.solid(nx, y - 1, nz)) {
                out.push_back({nx, y, nz, 1.0f});
            } else {
                for (int drop = 1; drop <= MaxDrop; ++drop) {
                    const int ny = y - drop;
                    if (!grid.passable(nx, ny, nz)) break;
                    if (grid.solid(nx, ny - 1, nz)) {
                        out.push_back({nx, ny, nz, 1.0f + 0.5f * static_cast<float>(drop)});
                        break;
                    }
                }
            }
        } else if (grid.solid(nx, y, nz) && !grid.solid(x, y + 2, z)
                   && grid.passable(nx, y + 1, nz)) {
            out.push_back({nx, y + 1, nz, 1.5f});  // step up one block
        }
    }

    if (grid.wide) {
        out.erase(std::remove_if(out.begin(), out.end(),
                                 [&](const Neighbor& n) { return grid.tight(n.x, n.y, n.z); }),
                  out.end());
        for (Neighbor& n : out) {
            if (grid.nearWall(n.x, n.y, n.z)) n.cost += 1.5f;   // prefer open ground
        }
    }
}

}  // namespace detail

// A* over walkable cells for a 2-block-tall mob: flat steps, diagonals,
// 1-block step-ups, drops of up to 3 blocks; never through lava. Returns
// waypoints (cell centres at feet level) without the start cell. If the goal
// is unreachable inside the budget, the path leads to the closest cell found.
inline std::vector<Vec3> findPath(const BlockQuery& solid, const BlockQuery* liquid,
                                  Vec3 startFeet, Vec3 goalFeet,
                                  int maxExpansions = 900, bool wideBody = false) {
    constexpr int SearchRadius = 28;
    const detail::Grid grid{solid, liquid, wideBody};

    const int sx = static_cast<int>(std::floor(startFeet.x));
    const int sz = static_cast<int>(std::floor(startFeet.z));
    int sy = static_cast<int>(std::floor(startFeet.y + 0.1f));
    const int gx = static_cast<int>(std::floor(goalFeet.x));
    const int gz = static_cast<int>(std::floor(goalFeet.z));
    int gy = static_cast<int>(std::floor(goalFeet.y + 0.1f));

    if (!grid.snapToGround(sx, sy, sz, 4)) return {};
    if (!grid.snapToGround(gx, gy, gz, 6)) return {};
    if (sx == gx && sy == gy && sz == gz) return {};

    const auto heuristic = [&](int x, int y, int z) {
        const float dx = static_cast<float>(std::abs(x - gx));
        const float dz = static_cast<float>(std::abs(z - gz));
        const float dy = static_cast<float>(std::abs(y - gy));
        return std::max(dx, dz) + 0.414f * std::min(dx, dz) + dy;
    };

    std::vector<detail::Node> nodes;
    nodes.reserve(static_cast<std::size_t>(maxExpansions) * 4);
    std::priority_queue<detail::QueueEntry, std::vector<detail::QueueEntry>,
                        std::greater<detail::QueueEntry>> open;
    std::unordered_map<std::uint64_t, float> bestCost;
    std::unordered_set<std::uint64_t> closed;
    std::vector<detail::Neighbor> neighbors;
    neighbors.reserve(8);

    nodes.push_back({sx, sy, sz, 0.0f, -1});
    open.push({heuristic(sx, sy, sz), 0});
    bestCost[detail::keyOf(sx, sy, sz)] = 0.0f;

    int closestIndex = 0;
    float closestH = heuristic(sx, sy, sz);
    int goalIndex = -1;
    int expansions = 0;

    while (!open.empty() && expansions < maxExpansions) {
        const detail::QueueEntry current = open.top();
        open.pop();
        const detail::Node node = nodes[static_cast<std::size_t>(current.index)];
        const std::uint64_t key = detail::keyOf(node.x, node.y, node.z);
        if (!closed.insert(key).second) continue;

        if (node.x == gx && node.y == gy && node.z == gz) {
            goalIndex = current.index;
            break;
        }
        ++expansions;

        const float h = heuristic(node.x, node.y, node.z);
        if (h < closestH) {
            closestH = h;
            closestIndex = current.index;
        }

        detail::collectNeighbors(grid, node.x, node.y, node.z, neighbors);
        for (const detail::Neighbor& next : neighbors) {
            if (std::abs(next.x - sx) > SearchRadius
                || std::abs(next.z - sz) > SearchRadius) continue;
            const std::uint64_t nextKey = detail::keyOf(next.x, next.y, next.z);
            if (closed.count(nextKey) != 0) continue;
            const float cost = node.g + next.cost;
            const auto known = bestCost.find(nextKey);
            if (known != bestCost.end() && known->second <= cost) continue;
            bestCost[nextKey] = cost;
            nodes.push_back({next.x, next.y, next.z, cost, current.index});
            open.push({cost + heuristic(next.x, next.y, next.z),
                       static_cast<int>(nodes.size()) - 1});
        }
    }

    const int endIndex = goalIndex >= 0 ? goalIndex : closestIndex;
    if (endIndex == 0) return {};

    std::vector<Vec3> path;
    for (int index = endIndex; index > 0;
         index = nodes[static_cast<std::size_t>(index)].parent) {
        const detail::Node& node = nodes[static_cast<std::size_t>(index)];
        path.push_back({static_cast<float>(node.x) + 0.5f,
                        static_cast<float>(node.y),
                        static_cast<float>(node.z) + 0.5f});
    }
    std::reverse(path.begin(), path.end());
    return path;
}

// Sight + memory + path following. Sees the player only with a clear line of
// sight (or when very close), remembers where it last saw them and keeps
// going there along an A* path that is recomputed a few times per second.
class Chase {
public:
    explicit Chase(float visionRange = 16.0f, bool wideBody = false)
        : visionRange(visionRange), wideBody(wideBody) {}

    // Returns true while hunting (seeing the player or searching the last
    // known spot). `direction` is a unit vector (y = 0), zero when it should
    // stand still. `wantsJump` is true when the next waypoint is higher.
    bool update(const BlockQuery& solid, const BlockQuery* liquid,
                Vec3 selfFeet, float selfEyeHeight,
                Vec3 playerFeet, Vec3 playerEye, float deltaTime,
                Vec3& direction, bool& wantsJump) {
        constexpr float HearingRange = 3.0f;
        constexpr float MemorySeconds = 7.0f;
        constexpr float StopDistance = 1.0f;
        constexpr float ArriveDistance = 1.5f;
        constexpr float WaypointReach = 0.35f;

        direction = {0.0f, 0.0f, 0.0f};
        wantsJump = false;
        repathTimer -= deltaTime;

        const Vec3 selfEye{selfFeet.x, selfFeet.y + selfEyeHeight, selfFeet.z};
        const float dx = playerFeet.x - selfFeet.x;
        const float dy = playerFeet.y - selfFeet.y;
        const float dz = playerFeet.z - selfFeet.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);

        const bool sees = distance <= HearingRange
            || (distance <= visionRange && canSee(solid, selfEye, playerEye));

        const bool hadMemory = hasMemory;
        if (sees) {
            lastKnown = playerFeet;
            memoryTimer = MemorySeconds;
            hasMemory = true;
        } else if (hasMemory) {
            memoryTimer -= deltaTime;
            if (memoryTimer <= 0.0f) hasMemory = false;
        }

        if (!hasMemory) {
            path.clear();
            pathIndex = 0;
            return false;
        }
        if (!hadMemory) repathTimer = 0.0f;

        const Vec3 goal = lastKnown;
        const float horizontal = horizontalDistance(goal, selfFeet);

        if (!sees && horizontal < ArriveDistance) {  // reached the last known spot
            hasMemory = false;
            path.clear();
            pathIndex = 0;
            return false;
        }

        if (sees && horizontal <= StopDistance && std::abs(dy) < 2.0f) {
            path.clear();
            pathIndex = 0;
            return true;  // next to the player: stand and fight
        }

        if (repathTimer <= 0.0f) {
            repathTimer = 0.4f + 0.02f * static_cast<float>(repathCounter++ % 10);
            path = findPath(solid, liquid, selfFeet, goal, 900, wideBody);
            pathIndex = 0;
        }

        while (pathIndex < path.size()) {
            const Vec3& waypoint = path[pathIndex];
            const float wx = waypoint.x - selfFeet.x;
            const float wz = waypoint.z - selfFeet.z;
            if (wx * wx + wz * wz < WaypointReach * WaypointReach
                && std::abs(waypoint.y - selfFeet.y) < 1.1f) {
                ++pathIndex;
            } else {
                break;
            }
        }

        Vec3 aim = goal;
        bool follow = false;
        if (pathIndex < path.size()) {
            aim = path[pathIndex];
            wantsJump = aim.y > selfFeet.y + 0.5f;
            follow = true;
        } else if (sees) {
            follow = true;  // straight at the player, only while visible
        }

        if (follow) {
            const float ax = aim.x - selfFeet.x;
            const float az = aim.z - selfFeet.z;
            const float length = std::sqrt(ax * ax + az * az);
            if (length > 0.001f) direction = {ax / length, 0.0f, az / length};
        }
        return true;
    }

    // Start hunting at once (the mob was hit from behind, say).
    void alert(Vec3 playerFeet) {
        lastKnown = playerFeet;
        memoryTimer = 7.0f;
        hasMemory = true;
        repathTimer = 0.0f;
    }

    void forget() {
        hasMemory = false;
        path.clear();
        pathIndex = 0;
    }

private:
    float visionRange;
    bool wideBody;
    bool hasMemory{false};
    Vec3 lastKnown{};
    float memoryTimer{0.0f};
    std::vector<Vec3> path;
    std::size_t pathIndex{0};
    float repathTimer{0.0f};
    unsigned repathCounter{0};
};

}  // namespace ai
}  // namespace nether
