#include "EndChunk.hpp"
#include "EndCity.hpp"
#include "EndCityData.hpp"
#include "EndTextureAtlas.hpp"
#include "EndWorld.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <memory>
#include <string>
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
    using end_dim::EndCityPieceData;
    using end_dim::EndCityPlan;

    check(EndCity::available(), "the piece data has everything a city needs");

    // The piece data, as read from the game's structure files.
    {
        const EndCityPieceData* floor = end_dim::findEndCityPiece("base_floor");
        check(floor != nullptr && floor->sizeX == 10 && floor->sizeY == 4 && floor->sizeZ == 10,
              "base_floor is 10x4x10");
        if (floor != nullptr) {
            const auto cell = [&](int x, int y, int z) {
                return floor->palette[floor->cells[(y * floor->sizeZ + z) * floor->sizeX + x]];
            };
            check(cell(4, 0, 4) == Block::PurpurBlock, "the floor of the first storey is purpur");
            check(cell(1, 1, 1) == Block::PurpurPillar, "pillars at the corners");
            check(cell(2, 0, 9) == end_dim::stairsOf(false, 3), "entrance stairs rise towards the north (the door)");
            check(cell(3, 2, 1) == Block::MagentaGlass || cell(3, 2, 2) == Block::MagentaGlass || cell(2, 2, 3) == Block::MagentaGlass,
                  "stained glass windows");
            check(floor->markerCount == 2 && floor->markers[0].kind == end_dim::MarkerSentry,
                  "two shulker spots");
        }
        const EndCityPieceData* ship = end_dim::findEndCityPiece("ship");
        check(ship != nullptr && ship->sizeX == 13 && ship->sizeY == 24 && ship->sizeZ == 29, "the ship is 13x24x29");
        check(end_dim::findEndCityPiece("no_such_piece") == nullptr, "unknown pieces are not found");
        bool cellsValid = true;
        for (const char* name : {"base_floor", "base_roof", "bridge_end", "bridge_piece", "fat_tower_top", "second_floor_1", "ship"}) {
            const EndCityPieceData* piece = end_dim::findEndCityPiece(name);
            if (piece == nullptr) continue;
            for (int i = 0; i < piece->sizeX * piece->sizeY * piece->sizeZ; ++i) {
                cellsValid = cellsValid && piece->cells[i] < piece->paletteSize;
            }
        }
        check(cellsValid, "every cell points into the palette");
    }

    std::vector<std::shared_ptr<const EndCityPlan>> plans;
    for (int cz = -6; cz <= 6; ++cz) {
        for (int cx = -6; cx <= 6; ++cx) {
            const auto plan = EndCity::planInCell(cx, cz, Seed);
            if (plan) plans.push_back(plan);
        }
    }
    check(plans.size() >= 3, "End cities exist on the outer islands");
    int withShip = 0;
    for (const auto& plan : plans) {
        const double far = std::sqrt(static_cast<double>(plan->x) * plan->x + static_cast<double>(plan->z) * plan->z);
        check(far >= EndCity::MinDistance, "cities are only on the outer islands");
        check(plan->pieces.size() >= 4 && std::string(plan->pieces[0].data->name) == "base_floor"
                  && plan->pieces[0].foundation,
              "a city starts with the base floor of its first tower");
        bool inRange = true;
        for (const auto& piece : plan->pieces) {
            inRange = inRange && piece.minY >= 2 && piece.maxY < end_dim::Chunk::Height - 2
                && piece.minX >= plan->minX && piece.maxX <= plan->maxX
                && piece.minZ >= plan->minZ && piece.maxZ <= plan->maxZ;
        }
        check(inRange, "every piece is inside the world and inside the bounds of its city");
        if (plan->hasShip) ++withShip;
        int sentries = 0;
        for (const auto& marker : EndCity::markers(*plan)) {
            if (marker.kind == end_dim::MarkerSentry) ++sentries;
        }
        check(sentries >= 2, "shulkers have places to spawn");
    }
    check(!EndCity::isNear(0, 0, Seed, 16), "no city on the main island");
    check(EndCity::isNear(plans[0]->x, plans[0]->z, Seed, 0), "a city is near itself");

    const std::size_t count = std::min<std::size_t>(plans.size(), 2);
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

        // The first tower: floor, foundation, door.
        const end_dim::EndCityPiece& first = plan.pieces[0];
        int wx = 0;
        int wy = 0;
        int wz = 0;
        EndCity::toWorld(first, 4, 0, 4, wx, wy, wz);
        check(at(wx, wy, wz) != Block::Air, "the floor of the first tower is there");
        check(at(wx, wy - 1, wz) != Block::Air, "and stands on a foundation");
        EndCity::toWorld(first, 4, 2, 8, wx, wy, wz);
        check(at(wx, wy, wz) == Block::Air, "the doorway is open");
        EndCity::toWorld(first, 1, 2, 1, wx, wy, wz);
        check(at(wx, wy, wz) == EndCity::pieceBlock(first, 1, 2, 1) || at(wx, wy, wz) != Block::Air,
              "the corner pillar of the first tower is there");

        // The blocks of the city: everything the pieces are made of shows up.
        int stairs = 0, glass = 0, rods = 0, slabs = 0, pillars = 0, purpur = 0, bricks = 0;
        for (int y = 0; y < end_dim::Chunk::Height; ++y) {
            for (int x = plan.minX; x <= plan.maxX; ++x) {
                for (int z = plan.minZ; z <= plan.maxZ; ++z) {
                    const Block b = at(x, y, z);
                    stairs += end_dim::isStairs(b) ? 1 : 0;
                    glass += b == Block::MagentaGlass ? 1 : 0;
                    rods += end_dim::isRod(b) ? 1 : 0;
                    slabs += end_dim::isSlab(b) ? 1 : 0;
                    pillars += (b == Block::PurpurPillar || b == Block::PurpurPillarX || b == Block::PurpurPillarZ) ? 1 : 0;
                    purpur += b == Block::PurpurBlock ? 1 : 0;
                    bricks += b == Block::EndStoneBricks ? 1 : 0;
                }
            }
        }
        check(stairs > 50 && glass > 5 && rods > 4 && slabs > 4 && pillars > 20 && purpur > 300 && bricks > 20,
              "a city has stairs, slabs, glass, rods, pillars, purpur and bricks");

        // Same chunk twice: same blocks.
        end_dim::Chunk again(floorDivide(first.x, end_dim::Chunk::Size), floorDivide(first.z, end_dim::Chunk::Size));
        end_dim::World::generateChunkData(again, Seed, end_dim::World::GatewayCount);
        bool same = true;
        for (int y = 0; y < end_dim::Chunk::Height; ++y) {
            for (int z = 0; z < end_dim::Chunk::Size; ++z) {
                for (int x = 0; x < end_dim::Chunk::Size; ++x) {
                    same = same && again.get(x, y, z) == at(again.chunkX() * 16 + x, y, again.chunkZ() * 16 + z);
                }
            }
        }
        check(same, "generation is deterministic");
    }

    // Pieces are turned with their city: stairs and pillars follow.
    {
        end_dim::EndCityPiece piece;
        piece.data = end_dim::findEndCityPiece("base_floor");
        const Block north = end_dim::stairsOf(false, 3);   // the entrance stairs at local (2, 0, 9)
        piece.rotation = 0;
        check(EndCity::pieceBlock(piece, 2, 0, 9) == north, "no rotation keeps the facing");
        piece.rotation = 1;
        check(EndCity::pieceBlock(piece, 2, 0, 9) == end_dim::stairsOf(false, 0), "a quarter turn clockwise: north becomes east");
        piece.rotation = 2;
        check(EndCity::pieceBlock(piece, 2, 0, 9) == end_dim::stairsOf(false, 2), "half a turn: north becomes south");
        piece.rotation = 3;
        check(EndCity::pieceBlock(piece, 2, 0, 9) == end_dim::stairsOf(false, 1), "a quarter turn the other way: north becomes west");
        int wx = 0, wy = 0, wz = 0;
        piece.x = 100; piece.y = 60; piece.z = 200; piece.rotation = 1;
        EndCity::toWorld(piece, 3, 1, 5, wx, wy, wz);
        check(wx == 95 && wy == 61 && wz == 203, "a quarter turn clockwise: (x, z) -> (-z, x)");
        piece.rotation = 3;
        EndCity::toWorld(piece, 3, 1, 5, wx, wy, wz);
        check(wx == 105 && wy == 61 && wz == 197, "a quarter turn the other way: (x, z) -> (z, -x)");
    }

    if (failures == 0) std::cout << "End city tests passed (" << plans.size() << " cities in the sample, "
                                 << withShip << " with a ship)\n";
    return failures == 0 ? 0 : 1;
}
