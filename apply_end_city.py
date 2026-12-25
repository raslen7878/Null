#!/usr/bin/env python3
"""apply_end_city.py - adds simple End Cities (tower + bridge + outpost) to mini_end.

Run from the project root:  python3 apply_end_city.py
Backups: <file>.before_end_city
"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "end").is_dir() else HERE.parent
END = ROOT / "end"
TESTS = ROOT / "tests"
SUFFIX = ".before_end_city"

# --------------------------------------------------------------------------
# New files
# --------------------------------------------------------------------------

END_CITY_HPP = r'''#pragma once

#include "EndChunk.hpp"

#include <cstdint>

namespace end_dim {

// One End City. Local frame: the main tower is centred on (0, 0), the bridge
// runs along +x to a small outpost. `direction` (0..3) rotates the whole thing.
// y of local height `ry` is baseY + ry.
struct EndCityInfo {
    int x;
    int z;
    int baseY;
    int direction;
};

class EndCity {
public:
    static constexpr int CellSize = 160;       // one city at most per cell
    static constexpr int MinDistance = 1080;   // only on the outer islands
    static constexpr int TowerHalf = 4;        // main tower is 9x9
    static constexpr int FloorHeight = 5;
    static constexpr int Floors = 3;
    static constexpr int BridgeFirst = 5;      // bridge floor: local x 5..13
    static constexpr int BridgeLast = 13;
    static constexpr int OutpostX = 16;        // outpost centre (local x)
    static constexpr int OutpostHalf = 2;      // outpost is 5x5

    // The city of a grid cell, if it has one (cached, deterministic).
    static bool cityInCell(int cellX, int cellZ, std::uint64_t seed, EndCityInfo& out);
    // True when (worldX, worldZ) is within `margin` blocks of a city.
    static bool isNear(int worldX, int worldZ, std::uint64_t seed, int margin);
    // Builds every city part that falls inside this chunk.
    static void place(Chunk& chunk, std::uint64_t seed);
    // Local city coordinates -> world coordinates.
    static void toWorld(const EndCityInfo& city, int localX, int localZ, int& worldX, int& worldZ);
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
#include <tuple>
#include <utility>

namespace end_dim {
namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int CellMargin = 24;          // the whole city stays inside its cell
constexpr int Attempts = 8;
constexpr int MaxFoundationDepth = 18;  // support columns over the void
constexpr int IslandClearance = 80;     // keep away from the gateway islands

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

void toLocal(const EndCityInfo& city, int worldX, int worldZ, int& lx, int& lz) {
    const int dx = worldX - city.x;
    const int dz = worldZ - city.z;
    switch (city.direction & 3) {
    case 0: lx = dx; lz = dz; break;
    case 1: lx = dz; lz = -dx; break;
    case 2: lx = -dx; lz = -dz; break;
    default: lx = -dz; lz = dx; break;
    }
}

bool evaluate(int cellX, int cellZ, std::uint64_t seed, EndCityInfo& out) {
    std::uint32_t h = mix(static_cast<std::uint32_t>(seed) ^ 0xC17F5EEDU);
    h = mix(h ^ (static_cast<std::uint32_t>(cellX) * 0x9e3779b9U));
    h = mix(h ^ (static_cast<std::uint32_t>(cellZ) * 0x85ebca6bU));
    if ((h & 0xFFU) >= 190U) return false;

    constexpr int Span = EndCity::CellSize - 2 * CellMargin;
    const int originX = cellX * EndCity::CellSize;
    const int originZ = cellZ * EndCity::CellSize;
    constexpr int H = EndCity::TowerHalf;
    constexpr int OH = EndCity::OutpostHalf;

    for (int attempt = 0; attempt < Attempts; ++attempt) {
        const std::uint32_t a = mix(h ^ (static_cast<std::uint32_t>(attempt) * 0xc2b2ae35U + 101U));
        const std::uint32_t b = mix(a ^ 0x68e31da4U);
        EndCityInfo city{originX + CellMargin + static_cast<int>(a % static_cast<std::uint32_t>(Span)),
                         originZ + CellMargin + static_cast<int>(b % static_cast<std::uint32_t>(Span)),
                         0, static_cast<int>((a >> 28U) & 3U)};

        const double dx0 = static_cast<double>(city.x);
        const double dz0 = static_cast<double>(city.z);
        if (std::sqrt(dx0 * dx0 + dz0 * dz0) < static_cast<double>(EndCity::MinDistance)) continue;

        bool nearIsland = false;
        for (int i = 0; i < World::GatewayCount && !nearIsland; ++i) {
            int ix = 0;
            int iz = 0;
            islandCentre(i, ix, iz);
            nearIsland = (city.x - ix) * (city.x - ix) + (city.z - iz) * (city.z - iz)
                < IslandClearance * IslandClearance;
        }
        if (nearIsland) continue;

        int mainMax = -1;
        int mainSolid = 0;
        bool centreSolid = false;
        for (int lz = -H; lz <= H; ++lz) {
            for (int lx = -H; lx <= H; ++lx) {
                int wx = 0;
                int wz = 0;
                EndCity::toWorld(city, lx, lz, wx, wz);
                const int s = World::surfaceHeightAt(wx, wz, seed);
                if (s < 0) continue;
                ++mainSolid;
                mainMax = std::max(mainMax, s);
                if (lx == 0 && lz == 0) centreSolid = true;
            }
        }
        if (!centreSolid || mainSolid < 55) continue;

        int outMax = -1;
        int outSolid = 0;
        bool outCentreSolid = false;
        for (int lz = -OH; lz <= OH; ++lz) {
            for (int lx = EndCity::OutpostX - OH; lx <= EndCity::OutpostX + OH; ++lx) {
                int wx = 0;
                int wz = 0;
                EndCity::toWorld(city, lx, lz, wx, wz);
                const int s = World::surfaceHeightAt(wx, wz, seed);
                if (s < 0) continue;
                ++outSolid;
                outMax = std::max(outMax, s);
                if (lx == EndCity::OutpostX && lz == 0) outCentreSolid = true;
            }
        }
        if (!outCentreSolid || outSolid < 15) continue;

        // The outpost floor is one storey up, so its ground may be a bit higher.
        city.baseY = std::max(mainMax + 1, outMax - (EndCity::FloorHeight - 2));
        if (city.baseY < 20 || city.baseY + 3 * EndCity::FloorHeight + 3 >= Chunk::Height) continue;
        out = city;
        return true;
    }
    return false;
}

struct Builder {
    Chunk& chunk;
    std::uint64_t seed;
    EndCityInfo city;
    int originX;
    int originZ;

    bool inside(int wx, int wz, int& cx, int& cz) const {
        cx = wx - originX;
        cz = wz - originZ;
        return cx >= 0 && cx < Chunk::Size && cz >= 0 && cz < Chunk::Size;
    }

    void put(int lx, int ry, int lz, Block block) {
        int wx = 0;
        int wz = 0;
        EndCity::toWorld(city, lx, lz, wx, wz);
        int cx = 0;
        int cz = 0;
        if (!inside(wx, wz, cx, cz)) return;
        chunk.set(cx, city.baseY + ry, cz, block);
    }

    // End stone bricks from the island surface (or a capped depth over the void) up to `topRy`.
    void foundation(int lx, int lz, int topRy) {
        int wx = 0;
        int wz = 0;
        EndCity::toWorld(city, lx, lz, wx, wz);
        int cx = 0;
        int cz = 0;
        if (!inside(wx, wz, cx, cz)) return;
        const int ground = World::surfaceHeightAt(wx, wz, seed);
        const int top = city.baseY + topRy;
        const int lowest = ground >= 0 ? ground + 1 : std::max(1, top - MaxFoundationDepth);
        for (int y = lowest; y <= top; ++y) chunk.set(cx, y, cz, Block::EndStoneBricks);
    }
};

void buildMainTower(Builder& b) {
    constexpr int H = EndCity::TowerHalf;
    constexpr int F = EndCity::FloorHeight;
    constexpr int Roof = F * EndCity::Floors;

    for (int z = -H; z <= H; ++z) {
        for (int x = -H; x <= H; ++x) b.foundation(x, z, -1);
    }
    // Slabs every F blocks, walls in between, air inside.
    for (int ry = 0; ry <= Roof; ++ry) {
        for (int z = -H; z <= H; ++z) {
            for (int x = -H; x <= H; ++x) {
                const bool edge = std::abs(x) == H || std::abs(z) == H;
                const bool corner = std::abs(x) == H && std::abs(z) == H;
                if (ry % F == 0) b.put(x, ry, z, Block::EndStoneBricks);
                else if (edge) b.put(x, ry, z, corner ? Block::PurpurPillar : Block::PurpurBlock);
                else b.put(x, ry, z, Block::Air);
            }
        }
    }
    // Battlements on the roof.
    for (int z = -H; z <= H; ++z) {
        for (int x = -H; x <= H; ++x) {
            const bool edge = std::abs(x) == H || std::abs(z) == H;
            if (!edge) continue;
            if (std::abs(x) == H && std::abs(z) == H) {
                b.put(x, Roof + 1, z, Block::PurpurPillar);
                b.put(x, Roof + 2, z, Block::PurpurPillar);
            } else if (((x + z) & 1) == 0) {
                b.put(x, Roof + 1, z, Block::PurpurBlock);
            }
        }
    }
    // Stair flights (one block per step) with a hole in the slab above each one.
    const auto flight = [&b](int slab, int z, int startX, int stepX) {
        for (int i = 0; i < 4; ++i) {
            for (int h = 1; h <= i + 1; ++h) b.put(startX + stepX * i, slab + h, z, Block::PurpurBlock);
        }
    };
    for (int i = 0; i < 4; ++i) {
        b.put(-3 + i, F, -3, Block::Air);
        b.put(3 - i, 2 * F, 3, Block::Air);
        b.put(-3 + i, 3 * F, -3, Block::Air);
    }
    flight(0, -3, -3, 1);
    flight(F, 3, 3, -1);
    flight(2 * F, -3, -3, 1);

    // Windows on every storey, and the door on the side opposite the bridge.
    for (int k = 0; k < EndCity::Floors; ++k) {
        for (int ry = k * F + 2; ry <= k * F + 3; ++ry) {
            for (int side : {-2, 2}) {
                b.put(H, ry, side, Block::Air);
                b.put(-H, ry, side, Block::Air);
                b.put(side, ry, H, Block::Air);
                b.put(side, ry, -H, Block::Air);
            }
        }
    }
    for (int z = -1; z <= 1; ++z) {
        for (int ry = 1; ry <= 3; ++ry) b.put(-H, ry, z, Block::Air);
        for (int ry = F + 1; ry <= F + 3; ++ry) b.put(H, ry, z, Block::Air);   // the bridge door
    }
}

void buildBridge(Builder& b) {
    constexpr int F = EndCity::FloorHeight;
    for (int x = EndCity::BridgeFirst; x <= EndCity::BridgeLast; ++x) {
        for (int z = -2; z <= 2; ++z) b.put(x, F, z, Block::EndStoneBricks);
        const bool post = (x - EndCity::BridgeFirst) % 4 == 0;
        for (int z : {-2, 2}) {
            b.put(x, F + 1, z, post ? Block::PurpurPillar : Block::PurpurBlock);
            if (post) b.put(x, F + 2, z, Block::PurpurPillar);
        }
    }
}

void buildOutpost(Builder& b) {
    constexpr int F = EndCity::FloorHeight;
    constexpr int OH = EndCity::OutpostHalf;
    constexpr int CX = EndCity::OutpostX;
    constexpr int Roof = 2 * F;

    for (int z = -OH; z <= OH; ++z) {
        for (int x = CX - OH; x <= CX + OH; ++x) b.foundation(x, z, F - 1);
    }
    for (int ry = F; ry <= Roof; ++ry) {
        for (int z = -OH; z <= OH; ++z) {
            for (int x = CX - OH; x <= CX + OH; ++x) {
                const bool edge = std::abs(x - CX) == OH || std::abs(z) == OH;
                const bool corner = std::abs(x - CX) == OH && std::abs(z) == OH;
                if (ry == F || ry == Roof) b.put(x, ry, z, Block::EndStoneBricks);
                else if (edge) b.put(x, ry, z, corner ? Block::PurpurPillar : Block::PurpurBlock);
                else b.put(x, ry, z, Block::Air);
            }
        }
    }
    for (int z = -OH; z <= OH; ++z) {
        for (int x = CX - OH; x <= CX + OH; ++x) {
            const bool edge = std::abs(x - CX) == OH || std::abs(z) == OH;
            if (!edge) continue;
            if (std::abs(x - CX) == OH && std::abs(z) == OH) {
                b.put(x, Roof + 1, z, Block::PurpurPillar);
                b.put(x, Roof + 2, z, Block::PurpurPillar);
            } else if (((x + z) & 1) == 0) {
                b.put(x, Roof + 1, z, Block::PurpurBlock);
            }
        }
    }
    for (int z = -1; z <= 1; ++z) {
        for (int ry = F + 1; ry <= F + 3; ++ry) b.put(CX - OH, ry, z, Block::Air);   // from the bridge
    }
    for (int ry = F + 2; ry <= F + 3; ++ry) {
        b.put(CX + OH, ry, 0, Block::Air);
        b.put(CX, ry, OH, Block::Air);
        b.put(CX, ry, -OH, Block::Air);
    }
}

}

void EndCity::toWorld(const EndCityInfo& city, int lx, int lz, int& wx, int& wz) {
    switch (city.direction & 3) {
    case 0: wx = city.x + lx; wz = city.z + lz; break;
    case 1: wx = city.x - lz; wz = city.z + lx; break;
    case 2: wx = city.x - lx; wz = city.z - lz; break;
    default: wx = city.x + lz; wz = city.z - lx; break;
    }
}

bool EndCity::cityInCell(int cellX, int cellZ, std::uint64_t seed, EndCityInfo& out) {
    static std::mutex lock;
    static std::map<std::tuple<std::uint64_t, int, int>, std::pair<bool, EndCityInfo>> cache;
    std::lock_guard<std::mutex> guard(lock);
    const auto key = std::make_tuple(seed, cellX, cellZ);
    const auto found = cache.find(key);
    if (found != cache.end()) {
        if (found->second.first) out = found->second.second;
        return found->second.first;
    }
    EndCityInfo city{0, 0, 0, 0};
    const bool ok = evaluate(cellX, cellZ, seed, city);
    cache[key] = {ok, city};
    if (ok) out = city;
    return ok;
}

bool EndCity::isNear(int worldX, int worldZ, std::uint64_t seed, int margin) {
    const long long limit = MinDistance - 80;
    if (static_cast<long long>(worldX) * worldX + static_cast<long long>(worldZ) * worldZ < limit * limit) {
        return false;
    }
    const int cellX = floorDiv(worldX, CellSize);
    const int cellZ = floorDiv(worldZ, CellSize);
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            EndCityInfo city{0, 0, 0, 0};
            if (!cityInCell(cellX + dx, cellZ + dz, seed, city)) continue;
            int lx = 0;
            int lz = 0;
            toLocal(city, worldX, worldZ, lx, lz);
            if (lx >= -TowerHalf - margin && lx <= OutpostX + OutpostHalf + margin
                && lz >= -TowerHalf - margin && lz <= TowerHalf + margin) {
                return true;
            }
        }
    }
    return false;
}

void EndCity::place(Chunk& chunk, std::uint64_t seed) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const long long limit = MinDistance - 80;
    const long long midX = originX + 8;
    const long long midZ = originZ + 8;
    if (midX * midX + midZ * midZ < limit * limit) return;

    for (int cellZ = floorDiv(originZ, CellSize); cellZ <= floorDiv(originZ + Chunk::Size - 1, CellSize); ++cellZ) {
        for (int cellX = floorDiv(originX, CellSize); cellX <= floorDiv(originX + Chunk::Size - 1, CellSize); ++cellX) {
            EndCityInfo city{0, 0, 0, 0};
            if (!cityInCell(cellX, cellZ, seed, city)) continue;

            // Skip cities that do not touch this chunk.
            int minX = city.x;
            int maxX = city.x;
            int minZ = city.z;
            int maxZ = city.z;
            for (int lx : {-TowerHalf, OutpostX + OutpostHalf}) {
                for (int lz : {-TowerHalf, TowerHalf}) {
                    int wx = 0;
                    int wz = 0;
                    toWorld(city, lx, lz, wx, wz);
                    minX = std::min(minX, wx);
                    maxX = std::max(maxX, wx);
                    minZ = std::min(minZ, wz);
                    maxZ = std::max(maxZ, wz);
                }
            }
            if (maxX < originX || minX >= originX + Chunk::Size
                || maxZ < originZ || minZ >= originZ + Chunk::Size) {
                continue;
            }
            Builder builder{chunk, seed, city, originX, originZ};
            buildMainTower(builder);
            buildBridge(builder);
            buildOutpost(builder);
        }
    }
}

}
'''

END_CITY_TESTS = r'''#include "EndChunk.hpp"
#include "EndCity.hpp"
#include "EndTextureAtlas.hpp"
#include "EndWorld.hpp"

#include <cmath>
#include <iostream>
#include <map>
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
    using end_dim::EndCityInfo;

    std::vector<EndCityInfo> cities;
    for (int cz = -12; cz <= 12; ++cz) {
        for (int cx = -12; cx <= 12; ++cx) {
            EndCityInfo city{};
            if (EndCity::cityInCell(cx, cz, Seed, city)) cities.push_back(city);
        }
    }
    check(cities.size() >= 3, "End cities exist on the outer islands");
    for (const EndCityInfo& city : cities) {
        const double far = std::sqrt(static_cast<double>(city.x) * city.x + static_cast<double>(city.z) * city.z);
        check(far >= EndCity::MinDistance, "cities are only on the outer islands");
    }
    check(!EndCity::isNear(0, 0, Seed, 16), "no city on the main island");

    // Block textures exist.
    check(end_dim::textureForBlock(Block::PurpurBlock) != end_dim::TextureTile::None
              && end_dim::textureForBlock(Block::EndStoneBricks) != end_dim::TextureTile::None,
          "city blocks have textures");
    check(end_dim::textureForBlockFace(Block::PurpurPillar, 2) == end_dim::TextureTile::PurpurPillarTop
              && end_dim::textureForBlockFace(Block::PurpurPillar, 0) == end_dim::TextureTile::PurpurPillar,
          "a purpur pillar has its own top and sides");

    const std::size_t count = std::min<std::size_t>(cities.size(), 3);
    for (std::size_t n = 0; n < count; ++n) {
        const EndCityInfo city = cities[n];
        std::map<std::pair<int, int>, end_dim::Chunk> area;
        for (int cz = floorDivide(city.z - 26, end_dim::Chunk::Size); cz <= floorDivide(city.z + 26, end_dim::Chunk::Size); ++cz) {
            for (int cx = floorDivide(city.x - 26, end_dim::Chunk::Size); cx <= floorDivide(city.x + 26, end_dim::Chunk::Size); ++cx) {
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
        const auto W = [&](int lx, int ry, int lz) {
            int wx = 0;
            int wz = 0;
            EndCity::toWorld(city, lx, lz, wx, wz);
            return at(wx, city.baseY + ry, wz);
        };

        check(W(0, 0, 0) == Block::EndStoneBricks, "ground slab of the tower");
        check(W(0, 1, 0) == Block::Air && W(0, 4, 0) == Block::Air, "the tower is hollow");
        check(W(-4, 1, -4) == Block::PurpurPillar, "corner pillars");
        check(W(-4, 1, 2) == Block::PurpurBlock, "purpur walls");
        check(W(-4, 1, 0) == Block::Air && W(-4, 2, 0) == Block::Air && W(-4, 4, 0) == Block::PurpurBlock,
              "a door with a lintel");
        check(W(4, 2, 2) == Block::PurpurBlock && W(4, 3, 2) == Block::Air, "windows start above the first step");
        check(W(-4, -1, -4) == Block::EndStoneBricks, "the tower has a foundation");
        check(W(0, 15, 0) == Block::EndStoneBricks && W(0, 16, 0) == Block::Air, "flat roof");
        check(W(-4, 16, -4) == Block::PurpurPillar, "roof corner posts");

        check(W(-3, 1, -3) == Block::PurpurBlock && W(0, 4, -3) == Block::PurpurBlock, "first stair flight");
        check(W(0, 5, -3) == Block::Air && W(1, 5, -3) == Block::EndStoneBricks, "hole in the slab above the stairs");
        check(W(3, 6, 3) == Block::PurpurBlock && W(0, 10, 3) == Block::Air, "second stair flight");
        check(W(-3, 11, -3) == Block::PurpurBlock && W(-3, 15, -3) == Block::Air, "third flight leads to the roof");

        check(W(9, 5, 0) == Block::EndStoneBricks && W(9, 6, 0) == Block::Air, "bridge floor is walkable");
        check(W(9, 6, 2) != Block::Air, "bridge railing");
        check(W(4, 6, 0) == Block::Air && W(4, 8, 0) == Block::Air, "door from the tower onto the bridge");

        check(W(16, 5, 0) == Block::EndStoneBricks && W(16, 4, 0) == Block::EndStoneBricks, "outpost floor on a foundation");
        check(W(16, 6, 0) == Block::Air && W(14, 6, 0) == Block::Air, "outpost is hollow and open towards the bridge");
        check(W(14, 9, 0) == Block::PurpurBlock, "outpost wall above the door");

        bool noChorus = true;
        for (int lz = -4; lz <= 4; ++lz) {
            for (int lx = -4; lx <= 18; ++lx) {
                for (int ry = 0; ry <= 18; ++ry) noChorus = noChorus && !end_dim::isChorus(W(lx, ry, lz));
            }
        }
        check(noChorus, "no chorus plant grows inside a city");

        // Same chunk twice: same blocks.
        end_dim::Chunk again(floorDivide(city.x, end_dim::Chunk::Size), floorDivide(city.z, end_dim::Chunk::Size));
        end_dim::World::generateChunkData(again, Seed, end_dim::World::GatewayCount);
        const int lx0 = city.x - again.chunkX() * end_dim::Chunk::Size;
        const int lz0 = city.z - again.chunkZ() * end_dim::Chunk::Size;
        check(again.get(lx0, city.baseY, lz0) == at(city.x, city.baseY, city.z), "generation is deterministic");
    }

    if (failures == 0) std::cout << "End city tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

# --------------------------------------------------------------------------
# Helpers
# --------------------------------------------------------------------------

def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


def patch_chunk(text):
    return replace_once(
        text,
        "    ChorusFlowerDead  // the grown flower at the tip of a stem\n};",
        "    ChorusFlowerDead,  // the grown flower at the tip of a stem\n"
        "    PurpurBlock,       // End City walls\n"
        "    PurpurPillar,      // End City corner pillars (own top texture)\n"
        "    EndStoneBricks     // End City floors, foundations and bridges\n};",
        "EndChunk.hpp")


def patch_atlas_hpp(text):
    text = replace_once(
        text,
        "    ChorusFlowerDead,\n    DestroyStage0,",
        "    ChorusFlowerDead,\n    PurpurBlock,\n    PurpurPillar,\n    PurpurPillarTop,\n"
        "    EndStoneBricks,\n    DestroyStage0,",
        "EndTextureAtlas enum")
    text = replace_once(
        text,
        "    case Block::ChorusFlowerDead: return TextureTile::ChorusFlowerDead;\n",
        "    case Block::ChorusFlowerDead: return TextureTile::ChorusFlowerDead;\n"
        "    case Block::PurpurBlock: return TextureTile::PurpurBlock;\n"
        "    case Block::PurpurPillar: return TextureTile::PurpurPillar;\n"
        "    case Block::EndStoneBricks: return TextureTile::EndStoneBricks;\n",
        "EndTextureAtlas switch")
    text = replace_once(
        text,
        "inline TextureTile textureForBlockFace(Block block, int /*face*/) {\n"
        "    return textureForBlock(block);\n}",
        "inline TextureTile textureForBlockFace(Block block, int face) {\n"
        "    if (block == Block::PurpurPillar && (face == 2 || face == 3)) {\n"
        "        return TextureTile::PurpurPillarTop;\n"
        "    }\n"
        "    return textureForBlock(block);\n}",
        "EndTextureAtlas face")
    return text


def patch_generate_atlas(text):
    return replace_once(
        text,
        '    ("block/chorus_flower_dead.png", "Chorus flower (grown)"),\n',
        '    ("block/chorus_flower_dead.png", "Chorus flower (grown)"),\n'
        '    ("block/purpur_block.png", "Purpur block"),\n'
        '    ("block/purpur_pillar.png", "Purpur pillar"),\n'
        '    ("block/purpur_pillar_top.png", "Purpur pillar top"),\n'
        '    ("block/end_stone_bricks.png", "End stone bricks"),\n',
        "generate_atlas.py")


def patch_world(text):
    text = replace_once(
        text, '#include "EndWorld.hpp"\n', '#include "EndWorld.hpp"\n\n#include "EndCity.hpp"\n', "EndWorld include")
    text = replace_once(
        text,
        "                if (nearGateway) continue;\n",
        "                if (nearGateway) continue;\n"
        "                if (EndCity::isNear(x, z, seed, 16)) continue;   // keep cities free of chorus\n",
        "EndWorld chorus")
    text = replace_once(
        text,
        "    placeChorusPlants(chunk, seed);\n",
        "    placeChorusPlants(chunk, seed);\n    EndCity::place(chunk, seed);\n",
        "EndWorld place")
    return text


def patch_game(text):
    return replace_once(
        text,
        "    case ed::Block::Obsidian: return 6.0f;\n",
        "    case ed::Block::Obsidian: return 6.0f;\n"
        "    case ed::Block::PurpurBlock:\n"
        "    case ed::Block::PurpurPillar:\n"
        "    case ed::Block::EndStoneBricks: return 1.5f;\n",
        "EndGame breakDuration")


def patch_cmake(text):
    text = replace_once(text, "    EndWorld.cpp\n)", "    EndWorld.cpp\n    EndCity.cpp\n)", "CMake library")
    text = replace_once(
        text,
        "    end_stone obsidian bedrock chorus_plant chorus_flower chorus_flower_dead\n",
        "    end_stone obsidian bedrock chorus_plant chorus_flower chorus_flower_dead\n"
        "    purpur_block purpur_pillar purpur_pillar_top end_stone_bricks\n",
        "CMake textures")
    text = replace_once(
        text,
        "add_test(NAME end_world_tests COMMAND end_world_tests)\n",
        "add_test(NAME end_world_tests COMMAND end_world_tests)\n\n"
        'add_executable(end_city_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndCityTests.cpp")\n'
        "target_link_libraries(end_city_tests PRIVATE end_world)\n"
        "target_compile_options(end_city_tests PRIVATE -Wall -Wextra -Wpedantic)\n"
        "add_test(NAME end_city_tests COMMAND end_city_tests)\n",
        "CMake tests")
    return text


def main():
    if not END.is_dir():
        raise SystemExit(f"Cannot find the end/ folder next to {HERE}")

    world_path = END / "EndWorld.cpp"
    if '#include "EndCity.hpp"' in world_path.read_text(encoding="utf-8"):
        print("End City is already applied (EndWorld.cpp includes EndCity.hpp). Nothing to do.")
        return

    required_textures = ["purpur_block", "purpur_pillar", "purpur_pillar_top", "end_stone_bricks"]
    for name in required_textures:
        if not (END / "assets" / "textures" / "block" / f"{name}.png").is_file():
            raise SystemExit(f"Missing texture: end/assets/textures/block/{name}.png")

    patches = [
        (END / "EndChunk.hpp", patch_chunk),
        (END / "EndTextureAtlas.hpp", patch_atlas_hpp),
        (END / "generate_atlas.py", patch_generate_atlas),
        (END / "EndWorld.cpp", patch_world),
        (END / "EndGame.cpp", patch_game),
        (END / "CMakeLists.txt", patch_cmake),
    ]

    # Compute everything first: if any patch fails, nothing is written.
    results = []
    for path, function in patches:
        results.append((path, function(path.read_text(encoding="utf-8"))))

    for path, _ in results:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
    for path, content in results:
        path.write_text(content, encoding="utf-8")
        print(f"patched {path.relative_to(ROOT)}")

    for path, content in ((END / "EndCity.hpp", END_CITY_HPP),
                          (END / "EndCity.cpp", END_CITY_CPP),
                          (TESTS / "EndCityTests.cpp", END_CITY_TESTS)):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        print(f"wrote   {path.relative_to(ROOT)}")

    print("\nDone. Build and test:")
    print("  cmake -S . -B build_asan && cmake --build build_asan --target end_city_tests end_world_tests mini_end")
    print("  ctest --test-dir build_asan -R end_")
    print("Then run mini_end with END_GATEWAYS=1, press F to fly, and head ~1100+ blocks out.")


if __name__ == "__main__":
    sys.exit(main())
