#include "entities/ai/Pathfinder.hpp"

#include "World.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <functional>
#include <queue>
#include <unordered_map>
#include <unordered_set>

namespace {

constexpr int MaxDrop = 3;
constexpr int SearchRadius = 28;

struct Node {
    int x, y, z;
    float g;
    int parent;
};

struct QueueEntry {
    float f;
    int index;
    bool operator>(const QueueEntry& other) const {
        return f > other.f;
    }
};

struct Neighbor {
    int x, y, z;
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
    const World& world;
    bool wide{false}; // body wider than one block (spider)

    bool solid(int x, int y, int z) const {
        return world.isSolidAtBlock(x, y, z);
    }

    // A body about 1.4 blocks wide cannot squeeze between two walls one block apart.
    bool tight(int x, int y, int z) const {
        return (solid(x - 1, y, z) && solid(x + 1, y, z)) ||
               (solid(x, y, z - 1) && solid(x, y, z + 1));
    }

    bool nearWall(int x, int y, int z) const {
        return solid(x - 1, y, z) || solid(x + 1, y, z) || solid(x, y, z - 1) || solid(x, y, z + 1);
    }

    // A 2-block-tall body fits here.
    bool passable(int x, int y, int z) const {
        return world.isChunkLoadedAt(x, z) && !solid(x, y, z) && !solid(x, y + 1, z);
    }

    bool walkable(int x, int y, int z) const {
        return passable(x, y, z) && solid(x, y - 1, z);
    }

    // Moves y to the nearest standable cell in this column (up out of blocks, down to ground).
    bool snapToGround(int x, int& y, int z, int maxDown) const {
        for (int up = 0; up < 2 && solid(x, y, z); ++up)
            ++y;
        for (int down = 0; down <= maxDown; ++down) {
            if (walkable(x, y - down, z)) {
                y -= down;
                return true;
            }
        }
        return false;
    }
};

void collectNeighbors(const Grid& grid, int x, int y, int z, std::vector<Neighbor>& out) {
    static const int Directions[8][2] = {{1, 0}, {-1, 0}, {0, 1},  {0, -1},
                                         {1, 1}, {1, -1}, {-1, 1}, {-1, -1}};
    out.clear();
    for (int i = 0; i < 8; ++i) {
        const int dx = Directions[i][0];
        const int dz = Directions[i][1];
        const int nx = x + dx;
        const int nz = z + dz;

        if (i >= 4) { // diagonal: both side cells must be free so we don't clip corners
            if (!grid.passable(x + dx, y, z) || !grid.passable(x, y, z + dz))
                continue;
            if (grid.walkable(nx, y, nz))
                out.push_back({nx, y, nz, 1.414f});
            continue;
        }

        if (grid.passable(nx, y, nz)) {
            if (grid.solid(nx, y - 1, nz)) {
                out.push_back({nx, y, nz, 1.0f}); // flat
            } else {
                for (int drop = 1; drop <= MaxDrop; ++drop) { // walk off an edge
                    const int ny = y - drop;
                    if (!grid.passable(nx, ny, nz))
                        break;
                    if (grid.solid(nx, ny - 1, nz)) {
                        out.push_back({nx, ny, nz, 1.0f + 0.5f * static_cast<float>(drop)});
                        break;
                    }
                }
            }
        } else if (grid.solid(nx, y, nz) && !grid.solid(x, y + 2, z) &&
                   grid.passable(nx, y + 1, nz)) {
            out.push_back({nx, y + 1, nz, 1.5f}); // step up one block
        }
    }

    if (grid.wide) {
        out.erase(std::remove_if(out.begin(), out.end(),
                                 [&](const Neighbor& n) { return grid.tight(n.x, n.y, n.z); }),
                  out.end());
        for (Neighbor& n : out) {
            if (grid.nearWall(n.x, n.y, n.z))
                n.cost += 1.5f; // prefer open ground
        }
    }
}

} // namespace

namespace Pathfinder {

std::vector<Vec3> findPath(const World& world, Vec3 startFeet, Vec3 goalFeet, int maxExpansions,
                           bool wideBody) {
    const Grid grid{world, wideBody};

    const int sx = static_cast<int>(std::floor(startFeet.x));
    const int sz = static_cast<int>(std::floor(startFeet.z));
    int sy = static_cast<int>(std::floor(startFeet.y + 0.1f));
    const int gx = static_cast<int>(std::floor(goalFeet.x));
    const int gz = static_cast<int>(std::floor(goalFeet.z));
    int gy = static_cast<int>(std::floor(goalFeet.y + 0.1f));

    if (!grid.snapToGround(sx, sy, sz, 4))
        return {};
    if (!grid.snapToGround(gx, gy, gz, 6))
        return {};
    if (sx == gx && sy == gy && sz == gz)
        return {};

    const auto heuristic = [&](int x, int y, int z) {
        const float dx = static_cast<float>(std::abs(x - gx));
        const float dz = static_cast<float>(std::abs(z - gz));
        const float dy = static_cast<float>(std::abs(y - gy));
        return std::max(dx, dz) + 0.414f * std::min(dx, dz) + dy;
    };

    std::vector<Node> nodes;
    nodes.reserve(static_cast<std::size_t>(maxExpansions) * 4);
    std::priority_queue<QueueEntry, std::vector<QueueEntry>, std::greater<QueueEntry>> open;
    std::unordered_map<std::uint64_t, float> bestCost;
    std::unordered_set<std::uint64_t> closed;
    std::vector<Neighbor> neighbors;
    neighbors.reserve(8);

    nodes.push_back({sx, sy, sz, 0.0f, -1});
    open.push({heuristic(sx, sy, sz), 0});
    bestCost[keyOf(sx, sy, sz)] = 0.0f;

    int closestIndex = 0;
    float closestH = heuristic(sx, sy, sz);
    int goalIndex = -1;
    int expansions = 0;

    while (!open.empty() && expansions < maxExpansions) {
        const QueueEntry current = open.top();
        open.pop();
        const Node node = nodes[static_cast<std::size_t>(current.index)]; // copy: vector may grow
        const std::uint64_t key = keyOf(node.x, node.y, node.z);
        if (!closed.insert(key).second)
            continue;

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

        collectNeighbors(grid, node.x, node.y, node.z, neighbors);
        for (const Neighbor& next : neighbors) {
            if (std::abs(next.x - sx) > SearchRadius || std::abs(next.z - sz) > SearchRadius)
                continue;
            const std::uint64_t nextKey = keyOf(next.x, next.y, next.z);
            if (closed.count(nextKey) != 0)
                continue;
            const float cost = node.g + next.cost;
            const auto known = bestCost.find(nextKey);
            if (known != bestCost.end() && known->second <= cost)
                continue;
            bestCost[nextKey] = cost;
            nodes.push_back({next.x, next.y, next.z, cost, current.index});
            open.push(
                {cost + heuristic(next.x, next.y, next.z), static_cast<int>(nodes.size()) - 1});
        }
    }

    int endIndex = goalIndex >= 0 ? goalIndex : closestIndex;
    if (endIndex == 0)
        return {};

    std::vector<Vec3> path;
    for (int index = endIndex; index > 0; index = nodes[static_cast<std::size_t>(index)].parent) {
        const Node& node = nodes[static_cast<std::size_t>(index)];
        path.push_back({static_cast<float>(node.x) + 0.5f, static_cast<float>(node.y),
                        static_cast<float>(node.z) + 0.5f});
    }
    std::reverse(path.begin(), path.end());
    return path;
}

} // namespace Pathfinder
