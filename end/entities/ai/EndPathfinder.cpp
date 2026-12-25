#include "EndPathfinder.hpp"

#include "EndChunk.hpp"
#include "EndEntityWorld.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <queue>
#include <unordered_map>
#include <unordered_set>

namespace end_dim {
namespace Pathfinder {
namespace {

constexpr int MaxDrop = 3;
constexpr int SearchRadius = 28;

struct Node {
    int x;
    int y;
    int z;
    float cost;
    int parent;
};

struct QueueEntry {
    float score;
    int index;
    bool operator>(const QueueEntry& other) const { return score > other.score; }
};

struct Neighbor {
    int x;
    int y;
    int z;
    float cost;
};

std::uint64_t keyOf(int x, int y, int z) {
    constexpr int Offset = 1 << 20;
    const std::uint64_t ux = static_cast<std::uint64_t>(x + Offset) & 0x1FFFFFull;
    const std::uint64_t uy = static_cast<std::uint64_t>(y + Offset) & 0x1FFFFFull;
    const std::uint64_t uz = static_cast<std::uint64_t>(z + Offset) & 0x1FFFFFull;
    return (ux << 42) | (uy << 21) | uz;
}

struct Grid {
    const EntityWorldView& world;
    bool wide;

    bool solid(int x, int y, int z) const {
        return y < 0 || y >= Chunk::Height || world.isSolidAtBlock(x, y, z);
    }

    bool tight(int x, int y, int z) const {
        return (solid(x - 1, y, z) && solid(x + 1, y, z))
            || (solid(x, y, z - 1) && solid(x, y, z + 1));
    }

    bool nearWall(int x, int y, int z) const {
        return solid(x - 1, y, z) || solid(x + 1, y, z)
            || solid(x, y, z - 1) || solid(x, y, z + 1);
    }

    bool passable(int x, int y, int z) const {
        return y >= 0 && y + 1 < Chunk::Height
            && world.isChunkLoadedAt(x, z)
            && !solid(x, y, z) && !solid(x, y + 1, z);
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

void collectNeighbors(const Grid& grid, int x, int y, int z,
                      std::vector<Neighbor>& out) {
    static constexpr int Directions[8][2] = {
        {1, 0}, {-1, 0}, {0, 1}, {0, -1},
        {1, 1}, {1, -1}, {-1, 1}, {-1, -1}
    };
    out.clear();
    for (int index = 0; index < 8; ++index) {
        const int dx = Directions[index][0];
        const int dz = Directions[index][1];
        const int nx = x + dx;
        const int nz = z + dz;
        if (index >= 4) {
            if (!grid.passable(x + dx, y, z)
                || !grid.passable(x, y, z + dz)) continue;
            if (grid.walkable(nx, y, nz)) out.push_back({nx, y, nz, 1.414f});
            continue;
        }

        if (grid.passable(nx, y, nz)) {
            if (grid.solid(nx, y - 1, nz)) {
                out.push_back({nx, y, nz, 1.0f});
            } else {
                for (int drop = 1; drop <= MaxDrop; ++drop) {
                    const int nextY = y - drop;
                    if (!grid.passable(nx, nextY, nz)) break;
                    if (grid.solid(nx, nextY - 1, nz)) {
                        out.push_back(
                            {nx, nextY, nz, 1.0f + 0.5f * static_cast<float>(drop)});
                        break;
                    }
                }
            }
        } else if (grid.solid(nx, y, nz) && !grid.solid(x, y + 2, z)
                   && grid.passable(nx, y + 1, nz)) {
            out.push_back({nx, y + 1, nz, 1.5f});
        }
    }

    if (!grid.wide) return;
    out.erase(std::remove_if(out.begin(), out.end(), [&](const Neighbor& neighbor) {
        return grid.tight(neighbor.x, neighbor.y, neighbor.z);
    }), out.end());
    for (Neighbor& neighbor : out) {
        if (grid.nearWall(neighbor.x, neighbor.y, neighbor.z)) neighbor.cost += 1.5f;
    }
}

}

std::vector<Vec3> findPath(const EntityWorldView& world, Vec3 startFeet, Vec3 goalFeet,
                           int maxExpansions, bool wideBody) {
    if (maxExpansions <= 0) return {};
    const Grid grid{world, wideBody};
    const int startX = static_cast<int>(std::floor(startFeet.x));
    const int startZ = static_cast<int>(std::floor(startFeet.z));
    int startY = static_cast<int>(std::floor(startFeet.y + 0.1f));
    const int goalX = static_cast<int>(std::floor(goalFeet.x));
    const int goalZ = static_cast<int>(std::floor(goalFeet.z));
    int goalY = static_cast<int>(std::floor(goalFeet.y + 0.1f));
    if (!grid.snapToGround(startX, startY, startZ, 4)
        || !grid.snapToGround(goalX, goalY, goalZ, 6)) return {};
    if (startX == goalX && startY == goalY && startZ == goalZ) return {};

    const auto heuristic = [&](int x, int y, int z) {
        const float dx = static_cast<float>(std::abs(x - goalX));
        const float dz = static_cast<float>(std::abs(z - goalZ));
        const float dy = static_cast<float>(std::abs(y - goalY));
        return std::max(dx, dz) + 0.414f * std::min(dx, dz) + dy;
    };

    std::vector<Node> nodes;
    nodes.reserve(static_cast<std::size_t>(maxExpansions) * 4);
    std::priority_queue<QueueEntry, std::vector<QueueEntry>, std::greater<QueueEntry>> open;
    std::unordered_map<std::uint64_t, float> bestCost;
    std::unordered_set<std::uint64_t> closed;
    std::vector<Neighbor> neighbors;
    neighbors.reserve(8);

    nodes.push_back({startX, startY, startZ, 0.0f, -1});
    open.push({heuristic(startX, startY, startZ), 0});
    bestCost[keyOf(startX, startY, startZ)] = 0.0f;
    int closestIndex = 0;
    float closestHeuristic = heuristic(startX, startY, startZ);
    int goalIndex = -1;
    int expansions = 0;

    while (!open.empty() && expansions < maxExpansions) {
        const QueueEntry current = open.top();
        open.pop();
        const Node node = nodes[static_cast<std::size_t>(current.index)];
        const std::uint64_t key = keyOf(node.x, node.y, node.z);
        if (!closed.insert(key).second) continue;
        if (node.x == goalX && node.y == goalY && node.z == goalZ) {
            goalIndex = current.index;
            break;
        }
        ++expansions;

        const float h = heuristic(node.x, node.y, node.z);
        if (h < closestHeuristic) {
            closestHeuristic = h;
            closestIndex = current.index;
        }
        collectNeighbors(grid, node.x, node.y, node.z, neighbors);
        for (const Neighbor& next : neighbors) {
            if (std::abs(next.x - startX) > SearchRadius
                || std::abs(next.z - startZ) > SearchRadius) continue;
            const std::uint64_t nextKey = keyOf(next.x, next.y, next.z);
            if (closed.count(nextKey) != 0) continue;
            const float cost = node.cost + next.cost;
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
        const Node& node = nodes[static_cast<std::size_t>(index)];
        path.push_back({static_cast<float>(node.x) + 0.5f,
                        static_cast<float>(node.y),
                        static_cast<float>(node.z) + 0.5f});
    }
    std::reverse(path.begin(), path.end());
    return path;
}

}
}
