#include "EndCity.hpp"

#include "EndWorld.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <map>
#include <mutex>
#include <random>
#include <string>
#include <tuple>
#include <utility>

namespace end_dim {
namespace {

constexpr float Pi = 3.14159265358979323846f;
constexpr int MaxDepth = 8;                   // the game's limit on how far a city branches
constexpr int YLimit = Chunk::Height - 3;     // pieces must stay below this (no cut-off towers)
constexpr int Attempts = 16;
constexpr int MaxFoundationDepth = 18;        // support columns over the void
constexpr int IslandClearance = 80;           // keep away from the gateway islands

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

// Clockwise quarter turns seen from above: (x, z) -> (-z, x) for one turn.
void rotateXZ(int rotation, int x, int z, int& rx, int& rz) {
    switch (rotation & 3) {
    case 0: rx = x; rz = z; break;
    case 1: rx = -z; rz = x; break;
    case 2: rx = -x; rz = -z; break;
    default: rx = z; rz = -x; break;
    }
}

// Facings (stairs numbering: 0 +x, 1 -x, 2 +z, 3 -z) in clockwise order: east, south, west, north.
int rotateFacing(int facing, int rotation) {
    constexpr int Cycle[4] = {0, 2, 1, 3};
    int index = 0;
    for (int i = 0; i < 4; ++i) {
        if (Cycle[i] == (facing & 3)) index = i;
    }
    return Cycle[(index + rotation) & 3];
}

Block rotateBlock(Block block, int rotation) {
    if (rotation == 0) return block;
    if (isStairs(block)) {
        return stairsOf(isBrickStairs(block), rotateFacing(stairsFacing(block), rotation),
                        stairsTop(block), stairsShape(block));
    }
    if (block == Block::PurpurPillarX && (rotation & 1) != 0) return Block::PurpurPillarZ;
    if (block == Block::PurpurPillarZ && (rotation & 1) != 0) return Block::PurpurPillarX;
    if (isRod(block)) {
        const int facing = rodFacing(block);
        if (facing < 2) return block;   // up and down stay
        // rod facings: 2 north, 3 south, 4 east, 5 west -> stairs numbering 3, 2, 0, 1 and back
        constexpr int ToStairs[6] = {0, 0, 3, 2, 0, 1};
        constexpr int FromStairs[4] = {4, 5, 3, 2};
        return rodOf(FromStairs[rotateFacing(ToStairs[facing], rotation)]);
    }
    return block;
}

void fitBox(EndCityPiece& piece) {
    const EndCityPieceData& d = *piece.data;
    int ax = 0, az = 0, bx = 0, bz = 0;
    rotateXZ(piece.rotation, 0, 0, ax, az);
    rotateXZ(piece.rotation, d.sizeX - 1, d.sizeZ - 1, bx, bz);
    piece.minX = piece.x + std::min(ax, bx);
    piece.maxX = piece.x + std::max(ax, bx);
    piece.minZ = piece.z + std::min(az, bz);
    piece.maxZ = piece.z + std::max(az, bz);
    piece.minY = piece.y;
    piece.maxY = piece.y + d.sizeY - 1;
}

bool intersects(const EndCityPiece& a, const EndCityPiece& b) {
    return a.minX <= b.maxX && b.minX <= a.maxX && a.minY <= b.maxY && b.minY <= a.maxY
        && a.minZ <= b.maxZ && b.minZ <= a.maxZ;
}

// ---- planning: the game's way of assembling a city out of its pieces ----------------

using PiecePtr = std::shared_ptr<EndCityPiece>;
using Pieces = std::vector<PiecePtr>;

enum class Gen { House, Tower, Bridge, Fat };

struct Offset {
    int x{0};
    int y{0};
    int z{0};
    bool set{false};
};

struct Branch {
    int rotation;
    int x;
    int y;
    int z;
};
constexpr Branch TowerBridges[4] = {{0, 1, -1, 0}, {1, 6, -1, 1}, {3, 0, -1, 5}, {2, 5, -1, 6}};
constexpr Branch FatTowerBridges[4] = {{0, 4, -1, 0}, {1, 12, -1, 4}, {3, 0, -1, 8}, {2, 8, -1, 12}};

class Planner {
public:
    explicit Planner(std::uint32_t seed) : rng(seed) {
        const auto has = [](const char* name) { return findEndCityPiece(name) != nullptr; };
        hasThirdTower = has("third_floor_1") && has("third_roof");
        hasThirdHouse = hasThirdTower && has("third_floor_2");
        hasThinTower = has("tower_base") && has("tower_piece") && has("tower_top");
        shipCreated = !has("ship");
    }

    // The first tower: base floor, second floor, a roof; then the towers and bridges that grow from it.
    void start(int x, int y, int z, int rotation, Pieces& all) {
        PiecePtr gen = create("base_floor", x, y, z, rotation, true);
        gen->foundation = true;
        all.push_back(gen);
        gen = add(all, gen, -1, 0, -1, "second_floor_1", rotation, false);
        if (hasThirdTower) {
            gen = add(all, gen, -1, 4, -1, "third_floor_1", rotation, false);
            gen = add(all, gen, -1, 8, -1, "third_roof", rotation, true);
        } else {
            gen = add(all, gen, -1, 8, -1, "second_roof", rotation, true);
        }
        recurse(Gen::Tower, 1, gen, Offset{}, all);
    }

private:
    std::mt19937 rng;
    bool hasThirdTower{false};
    bool hasThirdHouse{false};
    bool hasThinTower{false};
    bool shipCreated{false};

    int next(int count) { return static_cast<int>(rng() % static_cast<unsigned>(count)); }
    bool nextBool() { return next(2) == 1; }

    static PiecePtr create(const char* name, int x, int y, int z, int rotation, bool overwrite) {
        auto piece = std::make_shared<EndCityPiece>();
        piece->data = findEndCityPiece(name);
        piece->x = x;
        piece->y = y;
        piece->z = z;
        piece->rotation = rotation & 3;
        piece->overwrite = overwrite;
        fitBox(*piece);
        return piece;
    }

    // A piece placed relative to its parent: the offset is turned with the parent.
    static PiecePtr add(Pieces& list, const PiecePtr& parent, int ox, int oy, int oz, const char* name,
                        int rotation, bool overwrite) {
        int rx = 0;
        int rz = 0;
        rotateXZ(parent->rotation, ox, oz, rx, rz);
        PiecePtr piece = create(name, parent->x + rx, parent->y + oy, parent->z + rz, rotation, overwrite);
        list.push_back(piece);
        return piece;
    }

    static PiecePtr findCollision(const Pieces& list, const EndCityPiece& piece) {
        for (const PiecePtr& other : list) {
            if (intersects(*other, piece)) return other;
        }
        return nullptr;
    }

    // Generates a batch of pieces from `parent`; it is only kept when none of it runs into
    // pieces of another branch (and stays inside the height of the world).
    bool recurse(Gen gen, int depth, const PiecePtr& parent, Offset offset, Pieces& pieces) {
        if (depth > MaxDepth) return false;
        Pieces list;
        if (!generate(gen, depth, parent, offset, list)) return false;
        const int batch = static_cast<int>(rng());
        for (const PiecePtr& piece : list) {
            piece->genDepth = batch;
            const PiecePtr other = findCollision(pieces, *piece);
            if ((other && other->genDepth != parent->genDepth) || piece->maxY >= YLimit || piece->minY < 2) {
                return false;
            }
        }
        pieces.insert(pieces.end(), list.begin(), list.end());
        return true;
    }

    bool generate(Gen gen, int depth, const PiecePtr& parent, Offset offset, Pieces& list) {
        switch (gen) {
        case Gen::House: return house(depth, parent, offset, list);
        case Gen::Tower: return tower(depth, parent, list);
        case Gen::Bridge: return bridge(depth, parent, list);
        default: return fat(depth, parent, offset, list);
        }
    }

    // A small house at the end of a bridge: a floor with a roof, or one or two storeys more.
    bool house(int depth, const PiecePtr& parent, Offset offset, Pieces& list) {
        if (depth > MaxDepth) return false;
        const int rotation = parent->rotation;
        PiecePtr gen = add(list, parent, offset.x, offset.y, offset.z, "base_floor", rotation, true);
        int variant = next(3);
        if (variant == 2 && !hasThirdHouse) variant = 1;
        if (variant == 0) {
            add(list, gen, -1, 4, -1, "base_roof", rotation, true);
        } else if (variant == 1) {
            gen = add(list, gen, -1, 0, -1, "second_floor_2", rotation, false);
            gen = add(list, gen, -1, 8, -1, "second_roof", rotation, false);
            recurse(Gen::Tower, depth + 1, gen, Offset{}, list);
        } else {
            gen = add(list, gen, -1, 0, -1, "second_floor_2", rotation, false);
            gen = add(list, gen, -1, 4, -1, "third_floor_2", rotation, false);
            gen = add(list, gen, -1, 8, -1, "third_roof", rotation, true);
            recurse(Gen::Tower, depth + 1, gen, Offset{}, list);
        }
        return true;
    }

    // A thin tower of stacked pieces, with bridges out of it, topped by a roof or a fat tower.
    bool tower(int depth, const PiecePtr& parent, Pieces& list) {
        const int rotation = parent->rotation;
        if (!hasThinTower) {
            // Without the thin tower pieces: the fat tower stands on the roof directly.
            Offset onRoof;
            onRoof.x = next(2);
            onRoof.y = 2;
            onRoof.z = next(2);
            onRoof.set = true;
            return recurse(Gen::Fat, depth + 1, parent, onRoof, list);
        }
        PiecePtr gen = add(list, parent, 3 + next(2), -3, 3 + next(2), "tower_base", rotation, true);
        gen = add(list, gen, 0, 7, 0, "tower_piece", rotation, true);
        PiecePtr bridgeFrom = next(3) == 0 ? gen : nullptr;
        const int pieces = 1 + next(3);
        for (int i = 0; i < pieces; ++i) {
            gen = add(list, gen, 0, 4, 0, "tower_piece", rotation, true);
            if (i < pieces - 1 && nextBool()) bridgeFrom = gen;
        }
        if (bridgeFrom) {
            for (const Branch& branch : TowerBridges) {
                if (!nextBool()) continue;
                PiecePtr end = add(list, bridgeFrom, branch.x, branch.y, branch.z, "bridge_end",
                                   rotation + branch.rotation, true);
                recurse(Gen::Bridge, depth + 1, end, Offset{}, list);
            }
            add(list, gen, -1, 4, -1, "tower_top", rotation, true);
        } else if (depth == 7) {
            add(list, gen, -1, 4, -1, "tower_top", rotation, true);
        } else {
            return recurse(Gen::Fat, depth + 1, gen, Offset{}, list);
        }
        return true;
    }

    // A walkway of one to four pieces (flat or stairs), then a house, or the ship, at its end.
    bool bridge(int depth, const PiecePtr& parent, Pieces& list) {
        const int rotation = parent->rotation;
        const int length = next(4) + 1;
        PiecePtr gen = add(list, parent, 0, 0, -4, "bridge_piece", rotation, true);
        gen->genDepth = -1;
        int rise = 0;
        for (int i = 0; i < length; ++i) {
            if (nextBool()) {
                gen = add(list, gen, 0, rise, -4, "bridge_piece", rotation, true);
                rise = 0;
            } else {
                if (nextBool()) gen = add(list, gen, 0, rise, -4, "bridge_steep_stairs", rotation, true);
                else gen = add(list, gen, 0, rise, -8, "bridge_gentle_stairs", rotation, true);
                rise = 4;
            }
        }
        if (!shipCreated && next(10 - depth) == 0) {
            add(list, gen, -8 + next(8), rise, -70 + next(10), "ship", rotation, true);
            shipCreated = true;
        } else {
            Offset house;
            house.x = -3;
            house.y = rise + 1;
            house.z = -11;
            house.set = true;
            if (!recurse(Gen::House, depth + 1, gen, house, list)) return false;
        }
        gen = add(list, gen, 4, rise, 0, "bridge_end", rotation + 2, true);
        gen->genDepth = -1;
        return true;
    }

    // A fat tower: a base, one to three middle pieces (with bridges), a top.
    bool fat(int depth, const PiecePtr& parent, Offset offset, Pieces& list) {
        const int rotation = parent->rotation;
        const int bx = offset.set ? offset.x : -3;
        const int by = offset.set ? offset.y : 4;
        const int bz = offset.set ? offset.z : -3;
        PiecePtr gen = add(list, parent, bx, by, bz, "fat_tower_base", rotation, true);
        gen = add(list, gen, 0, 4, 0, "fat_tower_middle", rotation, true);
        for (int i = 0; i < 2 && next(3) != 0; ++i) {
            gen = add(list, gen, 0, 8, 0, "fat_tower_middle", rotation, true);
            for (const Branch& branch : FatTowerBridges) {
                if (!nextBool()) continue;
                PiecePtr end = add(list, gen, branch.x, branch.y, branch.z, "bridge_end",
                                   rotation + branch.rotation, true);
                recurse(Gen::Bridge, depth + 1, end, Offset{}, list);
            }
        }
        add(list, gen, -2, 8, -2, "fat_tower_top", rotation, true);
        return true;
    }
};

std::shared_ptr<const EndCityPlan> buildPlan(int cellX, int cellZ, std::uint64_t seed) {
    if (!EndCity::available()) return nullptr;
    std::uint32_t h = mix(static_cast<std::uint32_t>(seed) ^ 0xC17F5EEDU);
    h = mix(h ^ (static_cast<std::uint32_t>(cellX) * 0x9e3779b9U));
    h = mix(h ^ (static_cast<std::uint32_t>(cellZ) * 0x85ebca6bU));
    if ((h & 0xFFU) >= 212U) return nullptr;   // was 200: a few more cities

    constexpr int Margin = (EndCity::CellSize - EndCity::SiteWindow) / 2;
    for (int attempt = 0; attempt < Attempts; ++attempt) {
        const std::uint32_t a = mix(h ^ (static_cast<std::uint32_t>(attempt) * 0xc2b2ae35U + 101U));
        const std::uint32_t b = mix(a ^ 0x68e31da4U);
        const int ox = cellX * EndCity::CellSize + Margin + static_cast<int>(a % static_cast<std::uint32_t>(EndCity::SiteWindow));
        const int oz = cellZ * EndCity::CellSize + Margin + static_cast<int>(b % static_cast<std::uint32_t>(EndCity::SiteWindow));
        const int rotation = static_cast<int>((a >> 24U) & 3U);

        const double fx = static_cast<double>(ox);
        const double fz = static_cast<double>(oz);
        if (std::sqrt(fx * fx + fz * fz) < static_cast<double>(EndCity::MinDistance)) continue;
        bool nearIsland = false;
        for (int i = 0; i < World::GatewayCount && !nearIsland; ++i) {
            int ix = 0;
            int iz = 0;
            islandCentre(i, ix, iz);
            nearIsland = (ox - ix) * (ox - ix) + (oz - iz) * (oz - iz) < IslandClearance * IslandClearance;
        }
        if (nearIsland) continue;

        // The floor of the first tower (8x8, local cells 1..8) needs ground under most of it.
        int highest = -1;
        int lowest = 1000;
        int solid = 0;
        for (int lz = 1; lz <= 8; ++lz) {
            for (int lx = 1; lx <= 8; ++lx) {
                int rx = 0;
                int rz = 0;
                rotateXZ(rotation, lx, lz, rx, rz);
                const int s = World::surfaceHeightAt(ox + rx, oz + rz, seed);
                if (s < 0) continue;
                ++solid;
                highest = std::max(highest, s);
                lowest = std::min(lowest, s);
            }
        }
        if (solid < 52 || highest - lowest > 6 || highest < 40) continue;

        auto plan = std::make_shared<EndCityPlan>();
        plan->x = ox;
        plan->y = highest;   // the floor is flush with the highest ground under it
        plan->z = oz;
        Pieces pieces;
        Planner planner(mix(h ^ 0x51ED270BU ^ static_cast<std::uint32_t>(attempt)));
        planner.start(ox, highest, oz, rotation, pieces);
        plan->minX = plan->maxX = ox;
        plan->minZ = plan->maxZ = oz;
        for (const PiecePtr& piece : pieces) {
            plan->pieces.push_back(*piece);
            plan->minX = std::min(plan->minX, piece->minX);
            plan->maxX = std::max(plan->maxX, piece->maxX);
            plan->minZ = std::min(plan->minZ, piece->minZ);
            plan->maxZ = std::max(plan->maxZ, piece->maxZ);
            if (piece->data != nullptr && std::string(piece->data->name) == "ship") plan->hasShip = true;
        }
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

void placePiece(Builder& b, const EndCityPiece& piece) {
    const EndCityPieceData& d = *piece.data;
    for (int ly = 0; ly < d.sizeY; ++ly) {
        for (int lz = 0; lz < d.sizeZ; ++lz) {
            for (int lx = 0; lx < d.sizeX; ++lx) {
                int wx = 0;
                int wy = 0;
                int wz = 0;
                EndCity::toWorld(piece, lx, ly, lz, wx, wy, wz);
                if (!b.inChunk(wx, wz)) continue;
                const Block block = EndCity::pieceBlock(piece, lx, ly, lz);
                if (block == IgnoreBlock) continue;
                if (block == Block::Air && !piece.overwrite) continue;
                b.put(wx, wy, wz, block);
                if (piece.foundation && ly == 0 && block == Block::PurpurBlock) b.foundation(wx, wz, wy - 1);
            }
        }
    }
}

}

bool EndCity::available() {
    static const char* const Required[] = {
        "base_floor", "base_roof", "second_floor_1", "second_floor_2", "second_roof", "bridge_end",
        "bridge_piece", "bridge_steep_stairs", "bridge_gentle_stairs", "fat_tower_base",
        "fat_tower_middle", "fat_tower_top"};
    for (const char* name : Required) {
        if (findEndCityPiece(name) == nullptr) return false;
    }
    return true;
}

void EndCity::toWorld(const EndCityPiece& piece, int lx, int ly, int lz, int& wx, int& wy, int& wz) {
    int rx = 0;
    int rz = 0;
    rotateXZ(piece.rotation, lx, lz, rx, rz);
    wx = piece.x + rx;
    wy = piece.y + ly;
    wz = piece.z + rz;
}

// How the ladders of the structure files are turned: 0 as they are, 1 half a turn,
// 2 and 3 a quarter turn (xor with the facing).
constexpr int LadderFacingFix = 0;

Block EndCity::pieceBlock(const EndCityPiece& piece, int lx, int ly, int lz) {
    const EndCityPieceData& d = *piece.data;
    if (lx < 0 || lx >= d.sizeX || ly < 0 || ly >= d.sizeY || lz < 0 || lz >= d.sizeZ) return IgnoreBlock;
    const Block block = d.palette[d.cells[(ly * d.sizeZ + lz) * d.sizeX + lx]];
    if (block == IgnoreBlock) return block;
    return rotateBlock(block, piece.rotation);
}

std::vector<EndCityMarkerWorld> EndCity::markers(const EndCityPlan& plan) {
    std::vector<EndCityMarkerWorld> result;
    for (const EndCityPiece& piece : plan.pieces) {
        for (int i = 0; i < piece.data->markerCount; ++i) {
            const EndCityMarker& marker = piece.data->markers[i];
            EndCityMarkerWorld world{0, 0, 0, marker.kind, marker.data};
            toWorld(piece, marker.x, marker.y, marker.z, world.x, world.y, world.z);
            if (marker.kind == MarkerChest || marker.kind == MarkerLadder || marker.kind == MarkerDragonHead) {
                world.data = rotateFacing(marker.data, piece.rotation);
            }
            result.push_back(world);
        }
    }
    return result;
}

int EndCity::chestFacing(int x, int y, int z, std::uint64_t seed) {
    static std::mutex lock;
    static std::map<std::tuple<std::uint64_t, int, int, int>, int> cache;
    const auto key = std::make_tuple(seed, x, y, z);
    {
        std::lock_guard<std::mutex> guard(lock);
        const auto found = cache.find(key);
        if (found != cache.end()) return found->second;
    }
    int facing = 2;
    const int cellX = floorDiv(x, CellSize);
    const int cellZ = floorDiv(z, CellSize);
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const auto plan = planInCell(cellX + dx, cellZ + dz, seed);
            if (!plan || x < plan->minX || x > plan->maxX || z < plan->minZ || z > plan->maxZ) continue;
            for (const EndCityMarkerWorld& marker : markers(*plan)) {
                if (marker.kind == MarkerChest && marker.x == x && marker.y == y && marker.z == z) {
                    facing = marker.data & 3;
                }
            }
        }
    }
    std::lock_guard<std::mutex> guard(lock);
    cache.emplace(key, facing);
    return facing;
}

std::shared_ptr<const EndCityPlan> EndCity::planInCell(int cellX, int cellZ, std::uint64_t seed) {
    static std::mutex lock;
    static std::map<std::tuple<std::uint64_t, int, int>, std::shared_ptr<const EndCityPlan>> cache;
    const auto key = std::make_tuple(seed, cellX, cellZ);
    {
        std::lock_guard<std::mutex> guard(lock);
        const auto found = cache.find(key);
        if (found != cache.end()) return found->second;
    }

    auto plan = buildPlan(cellX, cellZ, seed);
    std::lock_guard<std::mutex> guard(lock);
    const auto inserted = cache.emplace(key, std::move(plan));
    return inserted.first->second;
}

std::shared_ptr<const EndCityPlan> EndCity::nearestCity(int worldX, int worldZ,
                                                        std::uint64_t seed) {
    constexpr int MaxSearchRadius = 16;
    const int centerCellX = floorDiv(worldX, CellSize);
    const int centerCellZ = floorDiv(worldZ, CellSize);
    std::shared_ptr<const EndCityPlan> nearest;
    long long nearestDistanceSquared = 0;

    for (int radius = 0; radius <= MaxSearchRadius; ++radius) {
        for (int dz = -radius; dz <= radius; ++dz) {
            for (int dx = -radius; dx <= radius; ++dx) {
                if (radius > 0 && std::abs(dx) != radius && std::abs(dz) != radius) continue;
                const auto plan = planInCell(centerCellX + dx, centerCellZ + dz, seed);
                if (!plan) continue;

                const long long offsetX = static_cast<long long>(plan->x) - worldX;
                const long long offsetZ = static_cast<long long>(plan->z) - worldZ;
                const long long distanceSquared = offsetX * offsetX + offsetZ * offsetZ;
                if (!nearest || distanceSquared < nearestDistanceSquared) {
                    nearest = plan;
                    nearestDistanceSquared = distanceSquared;
                }
            }
        }

        if (nearest) {
            const long long left = static_cast<long long>(worldX)
                - static_cast<long long>(centerCellX - radius) * CellSize;
            const long long right = static_cast<long long>(centerCellX + radius + 1) * CellSize
                - worldX;
            const long long north = static_cast<long long>(worldZ)
                - static_cast<long long>(centerCellZ - radius) * CellSize;
            const long long south = static_cast<long long>(centerCellZ + radius + 1) * CellSize
                - worldZ;
            const long long nearestUnsearchedDistance = std::min(
                std::min(left, right), std::min(north, south));
            if (nearestUnsearchedDistance * nearestUnsearchedDistance > nearestDistanceSquared) {
                break;
            }
        }
    }

    return nearest;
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
    // A city reaches a good way from where it starts: look at the cells round this one too.
    const int cellX = floorDiv(originX, CellSize);
    const int cellZ = floorDiv(originZ, CellSize);
    if (midX * midX + midZ * midZ < (limit - 400) * (limit - 400)) return;

    Builder builder{chunk, seed, originX, originZ};
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            const auto plan = planInCell(cellX + dx, cellZ + dz, seed);
            if (!plan) continue;
            if (plan->maxX < originX || plan->minX >= originX + Chunk::Size
                || plan->maxZ < originZ || plan->minZ >= originZ + Chunk::Size) {
                continue;
            }
            for (const EndCityPiece& piece : plan->pieces) {
                if (piece.maxX < originX || piece.minX >= originX + Chunk::Size
                    || piece.maxZ < originZ || piece.minZ >= originZ + Chunk::Size) {
                    continue;
                }
                placePiece(builder, piece);
            }
            bool hasChest = false;
            for (const EndCityMarkerWorld& marker : markers(*plan)) {
                if (marker.kind == MarkerLadder) {
                    builder.put(marker.x, marker.y, marker.z, ladderOf(marker.data ^ LadderFacingFix));
                    continue;
                }
                if (marker.kind != MarkerChest) continue;
                builder.put(marker.x, marker.y, marker.z, Block::Chest);
                hasChest = true;
            }
            if (!hasChest && !plan->pieces.empty()) {
                int chestX = 0;
                int chestY = 0;
                int chestZ = 0;
                toWorld(plan->pieces.front(), 4, 1, 4, chestX, chestY, chestZ);
                builder.put(chestX, chestY, chestZ, Block::Chest);
            }
        }
    }
}

}
