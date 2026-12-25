#!/usr/bin/env python3
"""apply_end_city_v2.py - replaces the simple End City with a tree-shaped one.

A tall trunk (big rooms joined by narrow necks), bridges from its upper rooms to
branch towers, and a second generation of bridges and towers. Every tower has a
spiral of one-block steps round a central pillar, windows, doors, battlements
and a spire. Only blocks that already exist are used (no stairs/slabs yet).

Needs apply_end_city.py to have been run first (EndWorld.cpp already calls
EndCity::isNear and EndCity::place; those signatures do not change).

Run from the project root:  python3 apply_end_city_v2.py
Backups: <file>.before_end_city_v2
"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "end").is_dir() else HERE.parent
END = ROOT / "end"
TESTS = ROOT / "tests"
SUFFIX = ".before_end_city_v2"

END_CITY_HPP = r'''#pragma once

#include "EndChunk.hpp"

#include <cstdint>
#include <memory>
#include <vector>

namespace end_dim {

constexpr int EndCityLevelHeight = 8;

// A door in the wall of a tower: `level` is the storey, (dx, dz) the side it faces.
struct EndCityDoor {
    int level;
    int dx;
    int dz;
};

// A tower: a stack of storeys around a central pillar with a spiral of one-block
// steps. radius[i] is the half-width of storey i (4 = big room, 3 = small room,
// 2 = narrow shaft). The first storey's floor is at y0, each one is 8 higher.
struct EndCityTower {
    int x{0};
    int z{0};
    int y0{0};
    bool trunk{false};
    std::vector<int> radius;
    std::vector<EndCityDoor> doors;
    int deckY() const { return y0 + EndCityLevelHeight * static_cast<int>(radius.size()); }
};

// A walkway: `length` floor cells starting at (x, z) and going in (dx, dz); 5 wide.
struct EndCityBridge {
    int x;
    int z;
    int y;
    int dx;
    int dz;
    int length;
};

// An End City is a tree: a tall trunk with bridges to smaller towers, which may
// carry a second generation of bridges and towers.
struct EndCityPlan {
    int x{0};
    int z{0};
    int baseY{0};
    int minX{0};
    int maxX{0};
    int minZ{0};
    int maxZ{0};
    std::vector<EndCityTower> towers;   // towers[0] is the trunk
    std::vector<EndCityBridge> bridges;
};

class EndCity {
public:
    static constexpr int CellSize = 160;       // one city at most per cell
    static constexpr int MinDistance = 1080;   // only on the outer islands

    // The city of a grid cell (nullptr when the cell has none). Cached and deterministic.
    static std::shared_ptr<const EndCityPlan> planInCell(int cellX, int cellZ, std::uint64_t seed);
    // True when (worldX, worldZ) is within `margin` blocks of a city.
    static bool isNear(int worldX, int worldZ, std::uint64_t seed, int margin);
    // Builds every part of every city that falls inside this chunk.
    static void place(Chunk& chunk, std::uint64_t seed);
};

}
'''

END_CITY_CPP = r'''#include "EndCity.hpp"

#include "EndWorld.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <map>
#include <mutex>
#include <random>
#include <tuple>
#include <utility>

namespace end_dim {
namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int Level = EndCityLevelHeight;
constexpr int CellMargin = 50;          // a whole city (at most 40 blocks from its centre) fits in its cell
constexpr int Attempts = 12;
constexpr int MaxFoundationDepth = 18;  // support columns over the void
constexpr int IslandClearance = 80;     // keep away from the gateway islands
constexpr int TrunkRadius = 4;
constexpr int BranchRadius = 3;
constexpr int MaxTowers = 14;
constexpr int TopLimit = 121;           // highest block a city may use
constexpr int RampLength = 6;

constexpr int DirX[4] = {1, -1, 0, 0};
constexpr int DirZ[4] = {0, 0, 1, -1};   // direction ^ 1 is the opposite one
// The 8 cells around the central pillar, in walking order: step k is at y0 + 1 + k.
constexpr int RingX[8] = {-1, 0, 1, 1, 1, 0, -1, -1};
constexpr int RingZ[8] = {-1, -1, -1, 0, 1, 1, 1, 0};

std::uint32_t mix(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

int floorDiv(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

// Same formula the world uses for the centre of a gateway island.
void islandCentre(int index, int& x, int& z) {
    const float angle = 2.0f * Pi * static_cast<float>(index) / static_cast<float>(World::GatewayCount)
        + Pi / static_cast<float>(World::GatewayCount);
    const float radius = static_cast<float>(World::OuterIslandStart + 40 + 17 * index);
    x = static_cast<int>(std::lround(std::cos(angle) * radius));
    z = static_cast<int>(std::lround(std::sin(angle) * radius));
}

struct Box {
    int x0;
    int x1;
    int y0;
    int y1;
    int z0;
    int z1;
};

bool overlap(const Box& a, const Box& b) {
    return a.x0 <= b.x1 && b.x0 <= a.x1 && a.y0 <= b.y1 && b.y0 <= a.y1 && a.z0 <= b.z1 && b.z0 <= a.z1;
}

Box towerBox(const EndCityTower& t, int pad) {
    const int r = *std::max_element(t.radius.begin(), t.radius.end()) + pad;
    return {t.x - r, t.x + r, t.y0 - 3, t.deckY() + 4, t.z - r, t.z + r};
}

Box bridgeBox(const EndCityBridge& b, int pad) {
    const int endX = b.x + b.dx * (b.length - 1);
    const int endZ = b.z + b.dz * (b.length - 1);
    const int sideX = b.dz != 0 ? 2 : 0;   // the bridge is 5 wide, across its direction
    const int sideZ = b.dx != 0 ? 2 : 0;
    return {std::min(b.x, endX) - sideX - pad, std::max(b.x, endX) + sideX + pad,
            b.y - 1, b.y + 3,
            std::min(b.z, endZ) - sideZ - pad, std::max(b.z, endZ) + sideZ + pad};
}

// ---- planning --------------------------------------------------------------

class PlanBuilder {
public:
    PlanBuilder(EndCityPlan& target, std::uint32_t randomSeed) : plan(target), rng(randomSeed) {}

    void build(int levels) {
        EndCityTower trunk;
        trunk.x = plan.x;
        trunk.z = plan.z;
        trunk.y0 = plan.baseY;
        trunk.trunk = true;
        trunk.radius.resize(static_cast<std::size_t>(levels));
        for (int i = 0; i < levels; ++i) {
            int radius = TrunkRadius;
            if (i != 0 && i != levels - 1) {
                if (i % 2 == 1) radius = 2;                  // a narrow neck between rooms
                else if (next(3) == 0) radius = 2;
            }
            trunk.radius[static_cast<std::size_t>(i)] = radius;
        }
        const int entrance = next(4);
        EndCityDoor door;
        door.level = 0;
        door.dx = DirX[entrance];
        door.dz = DirZ[entrance];
        trunk.doors.push_back(door);
        plan.towers.push_back(trunk);
        boxes.emplace_back(towerBox(trunk, 0), 0);
        branch(0, 0, -1);
        finish();
    }

private:
    EndCityPlan& plan;
    std::mt19937 rng;
    std::vector<std::pair<Box, int>> boxes;   // second: owning tower, or -1 for a bridge

    int next(int count) { return static_cast<int>(rng() % static_cast<unsigned>(count)); }

    void branch(int towerIndex, int depth, int fromDirection) {
        const int levels = static_cast<int>(plan.towers[static_cast<std::size_t>(towerIndex)].radius.size());
        for (int level = 0; level < levels; ++level) {
            const int radius = plan.towers[static_cast<std::size_t>(towerIndex)].radius[static_cast<std::size_t>(level)];
            if (radius < BranchRadius) continue;
            if (depth == 0 && level < 2) continue;    // the trunk branches from its upper rooms
            if (depth > 0 && level < 1) continue;
            for (int d = 0; d < 4; ++d) {
                if (fromDirection >= 0 && d == (fromDirection ^ 1)) continue;   // not back to the parent
                if (static_cast<int>(plan.towers.size()) >= MaxTowers) return;
                if (next(100) >= (depth == 0 ? 60 : 35)) continue;
                tryBranch(towerIndex, level, d, depth);
            }
        }
    }

    void tryBranch(int towerIndex, int level, int d, int depth) {
        const EndCityTower parent = plan.towers[static_cast<std::size_t>(towerIndex)];
        const int radius = parent.radius[static_cast<std::size_t>(level)];
        const int length = 6 + next(6);   // 6..11
        const int floor = parent.y0 + Level * level;
        int childLevels = 2 + next(2);
        childLevels = std::min(childLevels, (TopLimit - 3 - floor) / Level);
        if (childLevels < 1) return;

        EndCityBridge bridge;
        bridge.x = parent.x + DirX[d] * (radius + 1);
        bridge.z = parent.z + DirZ[d] * (radius + 1);
        bridge.y = floor;
        bridge.dx = DirX[d];
        bridge.dz = DirZ[d];
        bridge.length = length;

        EndCityTower child;
        const int offset = radius + length + 1 + BranchRadius;
        child.x = parent.x + DirX[d] * offset;
        child.z = parent.z + DirZ[d] * offset;
        child.y0 = floor;
        child.trunk = false;
        child.radius.assign(static_cast<std::size_t>(childLevels), BranchRadius);
        if (childLevels == 3 && next(2) == 0) child.radius[1] = 2;
        EndCityDoor back;
        back.level = 0;
        back.dx = -DirX[d];
        back.dz = -DirZ[d];
        child.doors.push_back(back);

        const Box bridgeArea = bridgeBox(bridge, 1);
        for (const auto& entry : boxes) {
            if (entry.second != towerIndex && overlap(bridgeArea, entry.first)) return;
        }
        const Box childArea = towerBox(child, 1);
        for (const auto& entry : boxes) {
            if (overlap(childArea, entry.first)) return;
        }

        const int childIndex = static_cast<int>(plan.towers.size());
        EndCityDoor out;
        out.level = level;
        out.dx = DirX[d];
        out.dz = DirZ[d];
        plan.towers[static_cast<std::size_t>(towerIndex)].doors.push_back(out);
        plan.towers.push_back(child);
        plan.bridges.push_back(bridge);
        boxes.emplace_back(bridgeBox(bridge, 0), -1);
        boxes.emplace_back(towerBox(child, 0), childIndex);
        if (depth + 1 < 2) branch(childIndex, depth + 1, d);
    }

    void finish() {
        plan.minX = plan.maxX = plan.x;
        plan.minZ = plan.maxZ = plan.z;
        const auto grow = [this](const Box& box) {
            plan.minX = std::min(plan.minX, box.x0);
            plan.maxX = std::max(plan.maxX, box.x1);
            plan.minZ = std::min(plan.minZ, box.z0);
            plan.maxZ = std::max(plan.maxZ, box.z1);
        };
        for (const EndCityTower& tower : plan.towers) grow(towerBox(tower, tower.trunk ? RampLength + 1 : 0));
        for (const EndCityBridge& bridge : plan.bridges) grow(bridgeBox(bridge, 0));
    }
};

std::shared_ptr<const EndCityPlan> buildPlan(int cellX, int cellZ, std::uint64_t seed) {
    std::uint32_t h = mix(static_cast<std::uint32_t>(seed) ^ 0xC17F5EEDU);
    h = mix(h ^ (static_cast<std::uint32_t>(cellX) * 0x9e3779b9U));
    h = mix(h ^ (static_cast<std::uint32_t>(cellZ) * 0x85ebca6bU));
    if ((h & 0xFFU) >= 190U) return nullptr;

    constexpr int Span = EndCity::CellSize - 2 * CellMargin;
    const int originX = cellX * EndCity::CellSize;
    const int originZ = cellZ * EndCity::CellSize;

    for (int attempt = 0; attempt < Attempts; ++attempt) {
        const std::uint32_t a = mix(h ^ (static_cast<std::uint32_t>(attempt) * 0xc2b2ae35U + 101U));
        const std::uint32_t b = mix(a ^ 0x68e31da4U);
        const int cx = originX + CellMargin + static_cast<int>(a % static_cast<std::uint32_t>(Span));
        const int cz = originZ + CellMargin + static_cast<int>(b % static_cast<std::uint32_t>(Span));

        const double fx = static_cast<double>(cx);
        const double fz = static_cast<double>(cz);
        if (std::sqrt(fx * fx + fz * fz) < static_cast<double>(EndCity::MinDistance)) continue;

        bool nearIsland = false;
        for (int i = 0; i < World::GatewayCount && !nearIsland; ++i) {
            int ix = 0;
            int iz = 0;
            islandCentre(i, ix, iz);
            nearIsland = (cx - ix) * (cx - ix) + (cz - iz) * (cz - iz) < IslandClearance * IslandClearance;
        }
        if (nearIsland) continue;

        int highest = -1;
        int lowest = 1000;
        int solid = 0;
        bool centreSolid = false;
        for (int dz = -TrunkRadius; dz <= TrunkRadius; ++dz) {
            for (int dx = -TrunkRadius; dx <= TrunkRadius; ++dx) {
                const int s = World::surfaceHeightAt(cx + dx, cz + dz, seed);
                if (s < 0) continue;
                ++solid;
                highest = std::max(highest, s);
                lowest = std::min(lowest, s);
                if (dx == 0 && dz == 0) centreSolid = true;
            }
        }
        if (!centreSolid || solid < 40 || highest - lowest > 8) continue;
        const int baseY = highest;   // the floor is flush with the highest ground under the trunk
        if (baseY < 20) continue;
        const int maxLevels = (TopLimit - 3 - baseY) / Level;
        if (maxLevels < 3) continue;

        auto plan = std::make_shared<EndCityPlan>();
        plan->x = cx;
        plan->z = cz;
        plan->baseY = baseY;
        PlanBuilder builder(*plan, mix(h ^ 0x51ED270BU ^ static_cast<std::uint32_t>(attempt)));
        builder.build(std::min(5 + static_cast<int>((a >> 20U) & 1U), maxLevels));
        return plan;
    }
    return nullptr;
}

// ---- building --------------------------------------------------------------

struct Builder {
    Chunk& chunk;
    std::uint64_t seed;
    int originX;
    int originZ;

    bool inChunk(int wx, int wz) const {
        const int cx = wx - originX;
        const int cz = wz - originZ;
        return cx >= 0 && cx < Chunk::Size && cz >= 0 && cz < Chunk::Size;
    }

    void put(int wx, int y, int wz, Block block) {
        if (!inChunk(wx, wz) || y < 0 || y >= Chunk::Height) return;
        chunk.set(wx - originX, y, wz - originZ, block);
    }

    // End stone bricks from the island surface (or a capped depth over the void) up to `top`.
    void foundation(int wx, int wz, int top) {
        if (!inChunk(wx, wz)) return;
        const int ground = World::surfaceHeightAt(wx, wz, seed);
        const int lowest = ground >= 0 ? ground + 1 : std::max(1, top - MaxFoundationDepth);
        for (int y = lowest; y <= top; ++y) put(wx, y, wz, Block::EndStoneBricks);
    }
};

int sideOf(int dx, int dz) { return std::max(std::abs(dx), std::abs(dz)); }

// A square layer of bricks. The 3x3 core (the stair well) is left open unless `core`.
void slab(Builder& b, int cx, int cz, int y, int radius, bool core) {
    for (int dz = -radius; dz <= radius; ++dz) {
        for (int dx = -radius; dx <= radius; ++dx) {
            if (!core && sideOf(dx, dz) <= 1) continue;
            b.put(cx + dx, y, cz + dz, Block::EndStoneBricks);
        }
    }
}

// The underside of a room that sits on something narrower: two stepped layers.
void taper(Builder& b, const EndCityTower& t, int floorY, int radius, int minSide) {
    for (int step = 1; step <= 2; ++step) {
        const int outer = radius - step;
        for (int dz = -outer; dz <= outer; ++dz) {
            for (int dx = -outer; dx <= outer; ++dx) {
                if (sideOf(dx, dz) < minSide) continue;
                b.put(t.x + dx, floorY - step, t.z + dz, Block::PurpurBlock);
            }
        }
    }
}

void buildTower(Builder& b, const EndCityTower& t) {
    const int levels = static_cast<int>(t.radius.size());
    const int firstRadius = t.radius[0];

    if (t.trunk) {
        for (int dz = -firstRadius; dz <= firstRadius; ++dz) {
            for (int dx = -firstRadius; dx <= firstRadius; ++dx) b.foundation(t.x + dx, t.z + dz, t.y0 - 1);
        }
        // The ground door: a short ramp down to the island, and the way in cleared of terrain.
        for (const EndCityDoor& door : t.doors) {
            if (door.level != 0) continue;
            const int px = door.dz != 0 ? 1 : 0;
            const int pz = door.dx != 0 ? 1 : 0;
            for (int k = 1; k <= RampLength; ++k) {
                for (int s = -1; s <= 1; ++s) {
                    const int wx = t.x + door.dx * (firstRadius + k) + s * px;
                    const int wz = t.z + door.dz * (firstRadius + k) + s * pz;
                    if (!b.inChunk(wx, wz)) continue;
                    if (k <= 4) {
                        for (int rel = 1; rel <= 3; ++rel) b.put(wx, t.y0 + rel, wz, Block::Air);
                    }
                    const int ground = World::surfaceHeightAt(wx, wz, b.seed);
                    if (ground < 0) continue;
                    for (int y = ground + 1; y <= t.y0 - k; ++y) b.put(wx, y, wz, Block::EndStoneBricks);
                }
            }
        }
    }

    for (int i = 0; i < levels; ++i) {
        const int radius = t.radius[static_cast<std::size_t>(i)];
        const int floorY = t.y0 + Level * i;

        // Floor, and the underside when the storey below is narrower.
        slab(b, t.x, t.z, floorY, radius, i == 0);
        if (i >= 1 && t.radius[static_cast<std::size_t>(i - 1)] < radius) taper(b, t, floorY, radius, 2);
        if (i == 0 && !t.trunk) taper(b, t, floorY, radius, 0);

        // Walls: purpur, pillars at the corners.
        for (int rel = 1; rel < Level; ++rel) {
            for (int dz = -radius; dz <= radius; ++dz) {
                for (int dx = -radius; dx <= radius; ++dx) {
                    if (sideOf(dx, dz) != radius) continue;
                    const bool corner = std::abs(dx) == radius && std::abs(dz) == radius;
                    b.put(t.x + dx, floorY + rel, t.z + dz, corner ? Block::PurpurPillar : Block::PurpurBlock);
                }
            }
        }
        // Windows: two blocks tall, on every side.
        const int offset = radius == 2 ? 0 : radius - 2;
        const int low = radius == 2 ? 4 : 3;
        for (int side : {-1, 1}) {
            for (int off : {-offset, offset}) {
                for (int rel = low; rel <= low + 1; ++rel) {
                    b.put(t.x + side * radius, floorY + rel, t.z + off, Block::Air);
                    b.put(t.x + off, floorY + rel, t.z + side * radius, Block::Air);
                }
            }
        }
        // Doors: three wide, three high.
        for (const EndCityDoor& door : t.doors) {
            if (door.level != i) continue;
            const int px = door.dz != 0 ? 1 : 0;
            const int pz = door.dx != 0 ? 1 : 0;
            for (int s = -1; s <= 1; ++s) {
                for (int rel = 1; rel <= 3; ++rel) {
                    b.put(t.x + door.dx * radius + s * px, floorY + rel, t.z + door.dz * radius + s * pz, Block::Air);
                }
            }
        }
        // Ceiling (the deck, on the top storey); the stair well stays open.
        slab(b, t.x, t.z, floorY + Level, radius, false);
        // The spiral: one block higher at every step, around the central pillar.
        for (int k = 0; k < 8; ++k) {
            b.put(t.x + RingX[k], floorY + 1 + k, t.z + RingZ[k], Block::PurpurBlock);
        }
    }

    const int deck = t.deckY();
    for (int y = t.y0; y <= deck + 3; ++y) b.put(t.x, y, t.z, Block::PurpurPillar);   // pillar and spire

    // Battlements round the deck.
    const int topRadius = t.radius[static_cast<std::size_t>(levels - 1)];
    for (int dz = -topRadius; dz <= topRadius; ++dz) {
        for (int dx = -topRadius; dx <= topRadius; ++dx) {
            if (sideOf(dx, dz) != topRadius) continue;
            if (std::abs(dx) == topRadius && std::abs(dz) == topRadius) {
                b.put(t.x + dx, deck + 1, t.z + dz, Block::PurpurPillar);
                b.put(t.x + dx, deck + 2, t.z + dz, Block::PurpurPillar);
            } else if (((dx + dz) & 1) == 0) {
                b.put(t.x + dx, deck + 1, t.z + dz, Block::PurpurBlock);
            }
        }
    }
}

void buildBridge(Builder& b, const EndCityBridge& bridge) {
    const int px = bridge.dz != 0 ? 1 : 0;
    const int pz = bridge.dx != 0 ? 1 : 0;
    for (int i = 0; i < bridge.length; ++i) {
        const int cx = bridge.x + bridge.dx * i;
        const int cz = bridge.z + bridge.dz * i;
        for (int s = -2; s <= 2; ++s) b.put(cx + s * px, bridge.y, cz + s * pz, Block::EndStoneBricks);
        for (int s = -1; s <= 1; ++s) {
            for (int rel = 1; rel <= 3; ++rel) b.put(cx + s * px, bridge.y + rel, cz + s * pz, Block::Air);
        }
        const bool post = i % 4 == 0 || i == bridge.length - 1;
        for (int s : {-2, 2}) {
            b.put(cx + s * px, bridge.y + 1, cz + s * pz, post ? Block::PurpurPillar : Block::PurpurBlock);
            if (post) b.put(cx + s * px, bridge.y + 2, cz + s * pz, Block::PurpurPillar);
        }
    }
}

bool touchesChunk(const Box& box, int originX, int originZ) {
    return box.x1 >= originX && box.x0 < originX + Chunk::Size
        && box.z1 >= originZ && box.z0 < originZ + Chunk::Size;
}

}

std::shared_ptr<const EndCityPlan> EndCity::planInCell(int cellX, int cellZ, std::uint64_t seed) {
    static std::mutex lock;
    static std::map<std::tuple<std::uint64_t, int, int>, std::shared_ptr<const EndCityPlan>> cache;
    std::lock_guard<std::mutex> guard(lock);
    const auto key = std::make_tuple(seed, cellX, cellZ);
    const auto found = cache.find(key);
    if (found != cache.end()) return found->second;
    auto plan = buildPlan(cellX, cellZ, seed);
    cache[key] = plan;
    return plan;
}

bool EndCity::isNear(int worldX, int worldZ, std::uint64_t seed, int margin) {
    const long long limit = MinDistance - 100;
    if (static_cast<long long>(worldX) * worldX + static_cast<long long>(worldZ) * worldZ < limit * limit) {
        return false;
    }
    const int cellX = floorDiv(worldX, CellSize);
    const int cellZ = floorDiv(worldZ, CellSize);
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const auto plan = planInCell(cellX + dx, cellZ + dz, seed);
            if (!plan) continue;
            if (worldX >= plan->minX - margin && worldX <= plan->maxX + margin
                && worldZ >= plan->minZ - margin && worldZ <= plan->maxZ + margin) {
                return true;
            }
        }
    }
    return false;
}

void EndCity::place(Chunk& chunk, std::uint64_t seed) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const long long limit = MinDistance - 100;
    const long long midX = originX + 8;
    const long long midZ = originZ + 8;
    if (midX * midX + midZ * midZ < limit * limit) return;

    Builder builder{chunk, seed, originX, originZ};
    for (int cellZ = floorDiv(originZ, CellSize); cellZ <= floorDiv(originZ + Chunk::Size - 1, CellSize); ++cellZ) {
        for (int cellX = floorDiv(originX, CellSize); cellX <= floorDiv(originX + Chunk::Size - 1, CellSize); ++cellX) {
            const auto plan = planInCell(cellX, cellZ, seed);
            if (!plan) continue;
            if (plan->maxX < originX || plan->minX >= originX + Chunk::Size
                || plan->maxZ < originZ || plan->minZ >= originZ + Chunk::Size) {
                continue;
            }
            for (const EndCityTower& tower : plan->towers) {
                if (touchesChunk(towerBox(tower, tower.trunk ? RampLength + 1 : 0), originX, originZ)) {
                    buildTower(builder, tower);
                }
            }
            for (const EndCityBridge& bridge : plan->bridges) {
                if (touchesChunk(bridgeBox(bridge, 0), originX, originZ)) buildBridge(builder, bridge);
            }
        }
    }
}

}
'''

END_CITY_TESTS = r'''#include "EndChunk.hpp"
#include "EndCity.hpp"
#include "EndTextureAtlas.hpp"
#include "EndWorld.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <memory>
#include <utility>
#include <vector>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

}

int main() {
    constexpr std::uint64_t Seed = 937;
    using end_dim::Block;
    using end_dim::EndCity;
    using end_dim::EndCityPlan;

    std::vector<std::shared_ptr<const EndCityPlan>> plans;
    for (int cz = -12; cz <= 12; ++cz) {
        for (int cx = -12; cx <= 12; ++cx) {
            const auto plan = EndCity::planInCell(cx, cz, Seed);
            if (plan) plans.push_back(plan);
        }
    }
    check(plans.size() >= 3, "End cities exist on the outer islands");
    std::size_t branched = 0;
    for (const auto& plan : plans) {
        const double far = std::sqrt(static_cast<double>(plan->x) * plan->x + static_cast<double>(plan->z) * plan->z);
        check(far >= EndCity::MinDistance, "cities are only on the outer islands");
        check(plan->towers[0].trunk && plan->towers[0].radius.size() >= 3, "a city has a tall trunk");
        if (plan->towers.size() >= 2) ++branched;
        check(plan->towers.size() <= 14, "a city has a bounded number of towers");
        check(plan->towers.size() == plan->bridges.size() + 1, "every branch tower has one bridge");
        for (const auto& tower : plan->towers) {
            check(tower.deckY() + 3 < end_dim::Chunk::Height, "a city fits under the sky limit");
        }
    }
    check(branched * 2 >= plans.size(), "most cities are trees with branch towers");
    check(!EndCity::isNear(0, 0, Seed, 16), "no city on the main island");

    check(end_dim::textureForBlock(Block::PurpurBlock) != end_dim::TextureTile::None
              && end_dim::textureForBlock(Block::EndStoneBricks) != end_dim::TextureTile::None,
          "city blocks have textures");
    check(end_dim::textureForBlockFace(Block::PurpurPillar, 2) == end_dim::TextureTile::PurpurPillarTop
              && end_dim::textureForBlockFace(Block::PurpurPillar, 0) == end_dim::TextureTile::PurpurPillar,
          "a purpur pillar has its own top and sides");

    const std::size_t count = std::min<std::size_t>(plans.size(), 3);
    for (std::size_t n = 0; n < count; ++n) {
        const EndCityPlan& plan = *plans[n];
        std::map<std::pair<int, int>, end_dim::Chunk> area;
        for (int cz = floorDivide(plan.minZ - 2, end_dim::Chunk::Size); cz <= floorDivide(plan.maxZ + 2, end_dim::Chunk::Size); ++cz) {
            for (int cx = floorDivide(plan.minX - 2, end_dim::Chunk::Size); cx <= floorDivide(plan.maxX + 2, end_dim::Chunk::Size); ++cx) {
                auto placed = area.emplace(std::make_pair(cx, cz), end_dim::Chunk(cx, cz));
                end_dim::World::generateChunkData(placed.first->second, Seed, end_dim::World::GatewayCount);
            }
        }
        const auto at = [&](int wx, int y, int wz) {
            const int cx = floorDivide(wx, end_dim::Chunk::Size);
            const int cz = floorDivide(wz, end_dim::Chunk::Size);
            const auto found = area.find(std::make_pair(cx, cz));
            if (found == area.end()) return Block::Air;
            return found->second.get(wx - cx * end_dim::Chunk::Size, y, wz - cz * end_dim::Chunk::Size);
        };

        for (const auto& t : plan.towers) {
            const int r0 = t.radius[0];
            const int rt = t.radius.back();
            const int deck = t.deckY();
            check(at(t.x + r0 - 1, t.y0, t.z + r0 - 1) == Block::EndStoneBricks, "a floor of bricks");
            check(at(t.x + r0, t.y0 + 2, t.z + r0) == Block::PurpurPillar, "corner pillars");
            check(at(t.x + r0, t.y0 + 2, t.z + r0 - 1) == Block::PurpurBlock, "purpur walls");
            check(at(t.x + r0 - 1, t.y0 + 2, t.z + r0 - 1) == Block::Air, "the room is hollow");
            check(at(t.x, t.y0 + 3, t.z) == Block::PurpurPillar, "a pillar in the middle");
            check(at(t.x - 1, t.y0 + 1, t.z - 1) == Block::PurpurBlock, "the spiral starts at ground level");
            check(at(t.x + 1, t.y0 + 4, t.z) == Block::PurpurBlock
                      && at(t.x + 1, t.y0 + 5, t.z) == Block::Air
                      && at(t.x + 1, t.y0 + 6, t.z) == Block::Air,
                  "steps have headroom");
            check(at(t.x - 1, t.y0 + 8, t.z) == Block::PurpurBlock, "the first flight ends at the next floor");
            check(at(t.x + rt - 1, deck, t.z + rt - 1) == Block::EndStoneBricks, "a deck on top");
            check(at(t.x + 1, deck, t.z) == Block::Air, "the stair well opens onto the deck");
            check(at(t.x + rt, deck + 1, t.z + rt) == Block::PurpurPillar, "corner posts on the deck");
            check(at(t.x, deck + 3, t.z) == Block::PurpurPillar, "a spire in the middle");
            for (const auto& door : t.doors) {
                const int r = t.radius[static_cast<std::size_t>(door.level)];
                const int wx = t.x + door.dx * r;
                const int wz = t.z + door.dz * r;
                const int fy = t.y0 + 8 * door.level;
                check(at(wx, fy + 1, wz) == Block::Air && at(wx, fy + 3, wz) == Block::Air
                          && at(wx, fy + 4, wz) == Block::PurpurBlock,
                      "a door with a lintel");
            }
            if (t.trunk) {
                check(at(t.x + 3, t.y0 - 1, t.z - 3) != Block::Air, "the trunk stands on a foundation");
                check(t.radius.size() >= 3 && t.radius[1] == 2 ? at(t.x + 2, t.y0 + 8 + 2, t.z + 2) == Block::PurpurPillar : true,
                      "a narrow neck above the first room");
            }
        }
        for (const auto& b : plan.bridges) {
            const int mid = b.length / 2;
            const int mx = b.x + b.dx * mid;
            const int mz = b.z + b.dz * mid;
            const int px = b.dz != 0 ? 1 : 0;
            const int pz = b.dx != 0 ? 1 : 0;
            check(at(mx, b.y, mz) == Block::EndStoneBricks, "bridge floor");
            check(at(mx, b.y + 1, mz) == Block::Air && at(mx, b.y + 2, mz) == Block::Air, "bridge is walkable");
            check(at(mx + 2 * px, b.y + 1, mz + 2 * pz) != Block::Air && at(mx - 2 * px, b.y + 1, mz - 2 * pz) != Block::Air,
                  "bridge railings");
            check(at(mx, b.y - 1, mz) == Block::Air, "nothing under the bridge");
        }
        bool noChorus = true;
        for (int x = plan.minX; x <= plan.maxX; ++x) {
            for (int z = plan.minZ; z <= plan.maxZ; ++z) {
                for (int y = 20; y < end_dim::Chunk::Height; ++y) noChorus = noChorus && !end_dim::isChorus(at(x, y, z));
            }
        }
        check(noChorus, "no chorus plant grows inside a city");

        // Same chunk twice: same blocks.
        const auto& trunk = plan.towers[0];
        end_dim::Chunk again(floorDivide(trunk.x, end_dim::Chunk::Size), floorDivide(trunk.z, end_dim::Chunk::Size));
        end_dim::World::generateChunkData(again, Seed, end_dim::World::GatewayCount);
        const int lx0 = trunk.x - again.chunkX() * end_dim::Chunk::Size;
        const int lz0 = trunk.z - again.chunkZ() * end_dim::Chunk::Size;
        bool same = true;
        for (int y = trunk.y0; y < trunk.deckY() + 4; ++y) same = same && again.get(lx0, y, lz0) == at(trunk.x, y, trunk.z);
        check(same, "generation is deterministic");
    }

    if (failures == 0) std::cout << "End city tests passed (" << plans.size() << " cities in the sample)\n";
    return failures == 0 ? 0 : 1;
}
'''


def main():
    world = END / "EndWorld.cpp"
    old_header = END / "EndCity.hpp"
    if not world.is_file() or not old_header.is_file() or 'EndCity::place' not in world.read_text(encoding="utf-8"):
        raise SystemExit("Run apply_end_city.py first (end/EndCity.hpp or the call in EndWorld.cpp is missing).")
    if "EndCityPlan" in old_header.read_text(encoding="utf-8"):
        print("End City v2 is already applied. Nothing to do.")
        return

    targets = (
        (END / "EndCity.hpp", END_CITY_HPP),
        (END / "EndCity.cpp", END_CITY_CPP),
        (TESTS / "EndCityTests.cpp", END_CITY_TESTS),
    )
    for path, _ in targets:
        if path.exists():
            backup = path.with_name(path.name + SUFFIX)
            if not backup.exists():
                shutil.copy2(path, backup)
    for path, content in targets:
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")

    print("\nDone. Build and test:")
    print("  cmake --build build_asan --target end_city_tests end_world_tests mini_end")
    print("  ctest --test-dir build_asan -R end_")
    print("Then: END_GATEWAYS=1 ./build_asan/end/mini_end, press F, fly ~1100+ blocks out.")


if __name__ == "__main__":
    sys.exit(main())
