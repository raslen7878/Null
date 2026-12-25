#include "NetherFortress.hpp"

#include <algorithm>
#include <cstdlib>

namespace nether {
namespace {

// Layout: platforms ("nodes") on a grid, joined by bridges and corridors.
constexpr int NodeSpacing = 20;     // from the middle of one platform to the next
constexpr int NodeRadius = 3;       // 7 x 7 platforms at most
constexpr int NodeHalf = 4;         // a platform is 9 x 9
constexpr int EdgeHalf = 2;         // bridges and corridors are 5 wide
constexpr int RegionSize = 512;     // at most one fortress per region
constexpr int FootprintHalf = NodeRadius * NodeSpacing + NodeHalf;

struct Fortress {
    int centerX;
    int centerZ;
    int floorY;
    std::uint32_t id;
};

std::uint32_t mix(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

std::uint32_t hash(std::uint64_t seed, int a, int b, std::uint32_t salt) {
    std::uint32_t value = static_cast<std::uint32_t>(seed)
        ^ static_cast<std::uint32_t>(seed >> 32U) ^ (salt * 0x9e3779b9U);
    value = mix(value ^ (static_cast<std::uint32_t>(a) * 0x85ebca6bU));
    return mix(value ^ (static_cast<std::uint32_t>(b) * 0xc2b2ae35U));
}

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

// The fortress of a region, if it has one. The region around the origin always
// has one, close to the start, so there is something to find at the beginning.
bool fortressInRegion(std::uint64_t seed, int regionX, int regionZ, Fortress& out) {
    const std::uint32_t h = hash(seed, regionX, regionZ, 0xf07715U);
    if (regionX == 0 && regionZ == 0) {
        out.centerX = 64 + static_cast<int>(h % 24U);
        out.centerZ = 64 + static_cast<int>((h >> 8U) % 24U);
    } else {
        if (h % 100U >= 55U) return false;
        const int span = RegionSize - 160;
        out.centerX = regionX * RegionSize + 80 + static_cast<int>((h >> 8U) % static_cast<std::uint32_t>(span));
        out.centerZ = regionZ * RegionSize + 80 + static_cast<int>((h >> 16U) % static_cast<std::uint32_t>(span));
    }
    out.floorY = 62 + static_cast<int>((h >> 24U) % 8U);
    out.id = mix(h ^ 0x51ed270bU);
    return true;
}

bool inRadius(int grid) { return std::abs(grid) <= NodeRadius; }

// axis 0: from node (gx, gz) to (gx + 1, gz); axis 1: to (gx, gz + 1).
bool edgeExists(const Fortress& f, int gx, int gz, int axis) {
    const int nx = axis == 0 ? gx + 1 : gx;
    const int nz = axis == 0 ? gz : gz + 1;
    if (!inRadius(gx) || !inRadius(gz) || !inRadius(nx) || !inRadius(nz)) return false;
    // The two lines through the middle always exist, so there is a connected spine.
    if (axis == 0 && gz == 0) return true;
    if (axis == 1 && gx == 0) return true;
    return hash(f.id, gx * 8 + axis, gz, 0x77U) % 100U < 70U;
}

bool edgeIsCorridor(const Fortress& f, int gx, int gz, int axis) {
    return hash(f.id, gx * 8 + axis, gz, 0x91U) % 100U < 40U;
}

bool nodeActive(const Fortress& f, int gx, int gz) {
    return inRadius(gx) && inRadius(gz)
        && (edgeExists(f, gx, gz, 0) || edgeExists(f, gx - 1, gz, 0)
            || edgeExists(f, gx, gz, 1) || edgeExists(f, gx, gz - 1, 1));
}

bool nodeIsTower(const Fortress& f, int gx, int gz) {
    if (gx == 0 && gz == 0) return false;   // the middle is an open platform to land on
    if (gx == 1 && gz == 0) return true;    // the blaze tower next to the middle, on the spine
    return hash(f.id, gx, gz, 0x3aU) % 100U < 45U;
}

// A blaze spawner stands in the middle of the tower next to the middle platform, and in
// about one other tower in three.
bool nodeHasSpawner(const Fortress& f, int gx, int gz) {
    if (!nodeIsTower(f, gx, gz)) return false;
    if (gx == 1 && gz == 0) return true;
    return hash(f.id, gx, gz, 0xb1a2eU) % 100U < 30U;
}

struct Column {
    enum Kind { None, Node, Edge } kind{None};
    // Node: offsets from the platform's middle, which sides have an opening, tower or not.
    int ox{0};
    int oz{0};
    bool open[4]{false, false, false, false};   // +x, -x, +z, -z
    bool tower{false};
    bool spawner{false};   // a blaze spawner stands in the middle of this tower
    // Edge: how far along it (from its first node) and sideways from its middle line.
    int along{0};
    int lateral{0};
    bool corridor{false};
};

Column columnAt(const Fortress& f, int x, int z) {
    Column column;
    const int lx = x - f.centerX;
    const int lz = z - f.centerZ;
    if (std::abs(lx) > FootprintHalf || std::abs(lz) > FootprintHalf) return column;

    const int gx = floorDivide(lx + NodeSpacing / 2, NodeSpacing);
    const int gz = floorDivide(lz + NodeSpacing / 2, NodeSpacing);
    const int dx = lx - gx * NodeSpacing;   // -10 .. 9
    const int dz = lz - gz * NodeSpacing;

    if (std::abs(dx) <= NodeHalf && std::abs(dz) <= NodeHalf) {
        if (!nodeActive(f, gx, gz)) return column;
        column.kind = Column::Node;
        column.ox = dx;
        column.oz = dz;
        column.open[0] = edgeExists(f, gx, gz, 0);
        column.open[1] = edgeExists(f, gx - 1, gz, 0);
        column.open[2] = edgeExists(f, gx, gz, 1);
        column.open[3] = edgeExists(f, gx, gz - 1, 1);
        column.tower = nodeIsTower(f, gx, gz);
        column.spawner = nodeHasSpawner(f, gx, gz);
        return column;
    }
    if (std::abs(dz) <= EdgeHalf) {          // a bridge or corridor along x
        const int startNode = dx > 0 ? gx : gx - 1;
        if (!edgeExists(f, startNode, gz, 0)) return column;
        column.kind = Column::Edge;
        column.along = dx > 0 ? dx : dx + NodeSpacing;
        column.lateral = dz;
        column.corridor = edgeIsCorridor(f, startNode, gz, 0);
        return column;
    }
    if (std::abs(dx) <= EdgeHalf) {          // along z
        const int startNode = dz > 0 ? gz : gz - 1;
        if (!edgeExists(f, gx, startNode, 1)) return column;
        column.kind = Column::Edge;
        column.along = dz > 0 ? dz : dz + NodeSpacing;
        column.lateral = dx;
        column.corridor = edgeIsCorridor(f, gx, startNode, 1);
        return column;
    }
    return column;
}

void put(Chunk& chunk, int localX, int y, int localZ, Block block) {
    if (y < 1 || y >= Chunk::Height - 1) return;
    chunk.set(localX, y, localZ, block);
}

void carve(Chunk& chunk, int localX, int fromY, int toY, int localZ) {
    for (int y = fromY; y <= toY; ++y) put(chunk, localX, y, localZ, Block::Air);
}

// A support from just under the floor down to the ground (or through lava).
void pillar(Chunk& chunk, int localX, int floorY, int localZ) {
    for (int y = floorY - 2; y >= 1; --y) {
        const Block here = chunk.get(localX, y, localZ);
        if (here != Block::Air && here != Block::Lava) break;
        chunk.set(localX, y, localZ, Block::NetherBricks);
    }
}

void fillColumn(Chunk& chunk, int localX, int localZ, const Fortress& f, const Column& c) {
    const int floor = f.floorY;
    const Block bricks = Block::NetherBricks;

    if (c.kind == Column::Node) {
        const int ox = c.ox;
        const int oz = c.oz;
        const bool perimeter = std::max(std::abs(ox), std::abs(oz)) == NodeHalf;
        put(chunk, localX, floor, localZ, bricks);
        put(chunk, localX, floor - 1, localZ, bricks);

        // Is this wall column where a bridge or corridor comes in?
        const int doorHalf = c.tower ? 1 : EdgeHalf;
        bool doorway = false;
        if (std::abs(ox) == NodeHalf && std::abs(oz) <= doorHalf) doorway = c.open[ox > 0 ? 0 : 1];
        if (std::abs(oz) == NodeHalf && std::abs(ox) <= doorHalf) doorway = c.open[oz > 0 ? 2 : 3];

        if (!c.tower) {
            // An open platform: a low wall around it, with gaps where bridges arrive.
            carve(chunk, localX, floor + 2, floor + 6, localZ);
            if (perimeter && !doorway) put(chunk, localX, floor + 1, localZ, bricks);
            else put(chunk, localX, floor + 1, localZ, Block::Air);
        } else {
            // A tower: walls and a roof, with doorways three blocks wide.
            if (perimeter) {
                for (int y = floor + 1; y <= floor + 6; ++y) {
                    const bool door = doorway && y <= floor + 3;
                    put(chunk, localX, y, localZ, door ? Block::Air : bricks);
                }
            } else {
                carve(chunk, localX, floor + 1, floor + 6, localZ);
                if (c.spawner && std::max(std::abs(ox), std::abs(oz)) <= 1) {
                    // A blaze spawner on a small brick pedestal in the middle of the tower.
                    put(chunk, localX, floor + 1, localZ, bricks);
                    if (ox == 0 && oz == 0) put(chunk, localX, floor + 2, localZ, Block::BlazeSpawner);
                }
            }
            put(chunk, localX, floor + 7, localZ, bricks);
        }
        if (std::abs(ox) == NodeHalf && std::abs(oz) == NodeHalf) pillar(chunk, localX, floor, localZ);
        return;
    }

    // A bridge or a corridor.
    const int side = std::abs(c.lateral);
    put(chunk, localX, floor, localZ, bricks);
    put(chunk, localX, floor - 1, localZ, bricks);
    if (!c.corridor) {
        put(chunk, localX, floor + 1, localZ, side == EdgeHalf ? bricks : Block::Air);
        carve(chunk, localX, floor + 2, floor + 6, localZ);
    } else if (side == EdgeHalf) {
        const bool window = c.along % 4 == 2;
        for (int y = floor + 1; y <= floor + 4; ++y) {
            const bool gap = window && (y == floor + 2 || y == floor + 3);
            put(chunk, localX, y, localZ, gap ? Block::Air : bricks);
        }
    } else {
        carve(chunk, localX, floor + 1, floor + 3, localZ);
        put(chunk, localX, floor + 4, localZ, bricks);
    }
    if (side == EdgeHalf && c.along % 5 == 0) pillar(chunk, localX, floor, localZ);
}

}

FortressSite startFortress(std::uint64_t seed) {
    Fortress f{};
    fortressInRegion(seed, 0, 0, f);
    return {f.centerX, f.centerZ, f.floorY};
}

void generateFortresses(Chunk& chunk, std::uint64_t seed) {
    const int originX = chunk.chunkX() * Chunk::Size;
    const int originZ = chunk.chunkZ() * Chunk::Size;
    const int firstRegionX = floorDivide(originX - FootprintHalf, RegionSize);
    const int lastRegionX = floorDivide(originX + Chunk::Size - 1 + FootprintHalf, RegionSize);
    const int firstRegionZ = floorDivide(originZ - FootprintHalf, RegionSize);
    const int lastRegionZ = floorDivide(originZ + Chunk::Size - 1 + FootprintHalf, RegionSize);

    for (int regionZ = firstRegionZ; regionZ <= lastRegionZ; ++regionZ) {
        for (int regionX = firstRegionX; regionX <= lastRegionX; ++regionX) {
            Fortress f{};
            if (!fortressInRegion(seed, regionX, regionZ, f)) continue;
            if (f.centerX + FootprintHalf < originX || f.centerX - FootprintHalf >= originX + Chunk::Size
                || f.centerZ + FootprintHalf < originZ || f.centerZ - FootprintHalf >= originZ + Chunk::Size) {
                continue;
            }
            for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
                for (int localX = 0; localX < Chunk::Size; ++localX) {
                    const Column column = columnAt(f, originX + localX, originZ + localZ);
                    if (column.kind == Column::None) continue;
                    fillColumn(chunk, localX, localZ, f, column);
                }
            }
        }
    }
}

}
