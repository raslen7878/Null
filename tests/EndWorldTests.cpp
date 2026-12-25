#include "EndChunk.hpp"
#include "EndWorld.hpp"

#include <algorithm>
#include <cmath>
#include <cstdlib>
#include <iostream>
#include <map>
#include <set>
#include <tuple>
#include <utility>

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

end_dim::Block blockAt(std::uint64_t seed, int x, int y, int z, int gatewaysOpen = 0) {
    const int chunkX = floorDivide(x, end_dim::Chunk::Size);
    const int chunkZ = floorDivide(z, end_dim::Chunk::Size);
    end_dim::Chunk chunk(chunkX, chunkZ);
    end_dim::World::generateChunkData(chunk, seed, gatewaysOpen);
    return chunk.get(x - chunkX * end_dim::Chunk::Size, y,
                     z - chunkZ * end_dim::Chunk::Size);
}

}

int main() {
    constexpr std::uint64_t Seed = 937;
    using end_dim::Block;
    using end_dim::World;

    const int surface = World::surfaceHeightAt(14, 0, Seed);
    check(surface > 0 && blockAt(Seed, 14, surface, 0) == Block::EndStone,
          "the main island surface is end stone");
    check(blockAt(Seed, 14, surface + 1, 0) == Block::Air,
          "air above the main island");

    // Exit podium: column in the middle, raised rim, sunken basin.
    check(blockAt(Seed, 0, World::IslandTop + 3, 0) == Block::Bedrock,
          "podium column is four blocks tall");
    check(blockAt(Seed, 0, World::IslandTop + 4, 0) == Block::Air,
          "nothing above the podium column");
    check(blockAt(Seed, 3, World::IslandTop, 0) == Block::Bedrock,
          "podium rim is bedrock");
    check(blockAt(Seed, 3, World::IslandTop + 1, 0) == Block::Air,
          "podium rim is a single layer");
    check(blockAt(Seed, 1, World::IslandTop, 1) == Block::Air,
          "podium basin is open");
    check(blockAt(Seed, 1, World::IslandTop - 1, 1) == Block::Bedrock,
          "podium basin floor is bedrock");
    check(blockAt(Seed, 5, World::IslandTop, 0) == Block::EndStone,
          "ground next to the podium is flat end stone");

    // The island is not flat: some column is higher and some lower than the centre.
    int highest = World::IslandTop;
    int lowest = World::IslandTop;
    for (int x = -45; x <= 45; ++x) {
        for (int z = -45; z <= 45; ++z) {
            const int height = World::surfaceHeightAt(x, z, Seed);
            if (height < 0) continue;
            highest = std::max(highest, height);
            lowest = std::min(lowest, height);
        }
    }
    check(highest >= World::IslandTop + 4, "the island has hills");
    check(lowest <= World::IslandTop - 3, "the island has pits");
    check(highest < 76, "hills stay below the lowest tower");
    check(blockAt(Seed, 300, World::IslandTop, 300) == Block::Air,
          "the void between the islands is empty");
    check(blockAt(Seed, 14, 0, 0) == Block::Air, "nothing at the bottom of the world");

    const auto towers = World::pillars();
    std::set<int> heights;
    for (const auto& tower : towers) {
        heights.insert(tower.height);
        check(tower.height >= 76 && tower.height <= 103, "pillar height in range");
        check(blockAt(Seed, tower.x, tower.height, tower.z) == Block::Obsidian,
              "pillar top is obsidian");
        check(blockAt(Seed, tower.x, tower.height + 1, tower.z) == Block::Bedrock,
              "bedrock cap on top of a pillar");
        check(blockAt(Seed, tower.x, tower.crystalY(), tower.z) == Block::Air,
              "room for the crystal above the cap");
        const int base = World::surfaceHeightAt(tower.x, tower.z, Seed);
        check(base >= 0 && blockAt(Seed, tower.x, base + 1, tower.z) == Block::Obsidian,
              "pillar stands on the island");
    }
    check(heights.size() == towers.size(), "every pillar has its own height");

    const auto spawn = World::findSpawnPoint(Seed);
    check(blockAt(Seed, spawn.x, spawn.y - 1, spawn.z) == Block::EndStone,
          "spawn stands on end stone");
    check(blockAt(Seed, spawn.x, spawn.y, spawn.z) == Block::Air, "spawn feet are free");
    check(blockAt(Seed, spawn.x, spawn.y + 1, spawn.z) == Block::Air, "spawn head is free");

    check(blockAt(Seed, 20, World::IslandTop, 7) == blockAt(Seed, 20, World::IslandTop, 7),
          "generation is deterministic");

    // Gateways: twenty on a ring, opened one at a time, each leading to its own island.
    {
        const auto g = World::gatewayMain(0);
        const float ring = std::sqrt(static_cast<float>(g.x * g.x + g.z * g.z));
        check(ring > 95.0f && ring < 97.0f && g.y == World::GatewayHeight,
              "gateways float on a ring of radius 96");
        check(blockAt(Seed, g.x, g.y, g.z, 0) == Block::Air, "no gateway before one is opened");
        check(blockAt(Seed, g.x, g.y, g.z, 1) == Block::EndGateway, "the portal block");
        check(blockAt(Seed, g.x, g.y - 1, g.z, 1) == Block::Bedrock, "bedrock under it");
        check(blockAt(Seed, g.x + 1, g.y - 1, g.z, 1) == Block::Bedrock
                  && blockAt(Seed, g.x - 1, g.y - 1, g.z, 1) == Block::Bedrock
                  && blockAt(Seed, g.x, g.y - 1, g.z + 1, 1) == Block::Bedrock
                  && blockAt(Seed, g.x, g.y - 1, g.z - 1, 1) == Block::Bedrock,
              "the bedrock under it is a plus");
        check(blockAt(Seed, g.x, g.y + 1, g.z, 1) == Block::EndGateway,
              "the portal is two blocks tall, so a player fits inside");
        check(blockAt(Seed, g.x, g.y + 2, g.z, 1) == Block::Bedrock, "a bedrock cap above it");
        check(blockAt(Seed, g.x + 1, g.y, g.z, 1) == Block::Air
                  && blockAt(Seed, g.x + 1, g.y + 1, g.z, 1) == Block::Air
                  && blockAt(Seed, g.x + 1, g.y + 2, g.z, 1) == Block::Air,
              "the sides are open, so you can walk in");
        // A player is 1.8 blocks tall: standing in the portal, nothing solid is in the way.
        const auto inside = [&](int dy) { return end_dim::isSolidBlock(blockAt(Seed, g.x, g.y + dy, g.z, 1)); };
        check(!inside(0) && !inside(1), "the portal's cells are free to stand in");
        check(!end_dim::isSolidBlock(Block::EndGateway), "the portal block is walk-through");
        const auto g5 = World::gatewayMain(5);
        check(blockAt(Seed, g5.x, g5.y, g5.z, 1) == Block::Air, "the other gateways stay closed");
        check(blockAt(Seed, g5.x, g5.y, g5.z, 6) == Block::EndGateway, "until they are opened");

        // The islands: far out, solid, with a gateway on top once it is open.
        bool allIslands = true;
        bool allLandings = true;
        for (int i = 0; i < World::GatewayCount; ++i) {
            const auto e = World::gatewayExit(i, Seed);
            const float far = std::sqrt(static_cast<float>(e.x * e.x + e.z * e.z));
            allIslands = allIslands && far > 1000.0f && World::surfaceHeightAt(e.x, e.z, Seed) == e.y - 2;
            const auto land = World::gatewayLanding(i, Seed);
            allLandings = allLandings
                && blockAt(Seed, land.x, land.y - 1, land.z, i + 1) == Block::EndStone
                && blockAt(Seed, land.x, land.y, land.z, i + 1) == Block::Air
                && blockAt(Seed, land.x, land.y + 1, land.z, i + 1) == Block::Air;
        }
        check(allIslands, "all twenty islands are far out, with the gateway just above the ground");
        check(allLandings, "you arrive on end stone with room to stand on every island");
        const auto e0 = World::gatewayExit(0, Seed);
        check(blockAt(Seed, e0.x, e0.y, e0.z, 1) == Block::EndGateway, "the way back is open too");
        check(blockAt(Seed, e0.x, e0.y, e0.z, 0) == Block::Air, "and closed with the rest");
        const auto back = World::gatewayReturn(0);
        check(blockAt(Seed, back.x, back.y - 1, back.z, 1) == Block::Bedrock
                  && blockAt(Seed, back.x, back.y, back.z, 1) == Block::Air
                  && blockAt(Seed, back.x, back.y + 1, back.z, 1) == Block::Air,
              "you come back standing on top of the ring gateway");
    }

    // Chorus plants: on the outer islands only, whole, rooted in end stone.
    {
        const auto e = World::gatewayExit(0, Seed);
        std::map<std::pair<int, int>, end_dim::Chunk> area;
        const int firstX = floorDivide(e.x - 60, end_dim::Chunk::Size);
        const int lastX = floorDivide(e.x + 60, end_dim::Chunk::Size);
        const int firstZ = floorDivide(e.z - 60, end_dim::Chunk::Size);
        const int lastZ = floorDivide(e.z + 60, end_dim::Chunk::Size);
        for (int cz = firstZ; cz <= lastZ; ++cz) {
            for (int cx = firstX; cx <= lastX; ++cx) {
                auto placed = area.emplace(std::make_pair(cx, cz), end_dim::Chunk(cx, cz));
                World::generateChunkData(placed.first->second, Seed, World::GatewayCount);
            }
        }
        const auto at = [&area](int x, int y, int z) {
            const int cx = floorDivide(x, end_dim::Chunk::Size);
            const int cz = floorDivide(z, end_dim::Chunk::Size);
            const auto found = area.find(std::make_pair(cx, cz));
            if (found == area.end()) return Block::Air;
            return found->second.get(x - cx * end_dim::Chunk::Size, y, z - cz * end_dim::Chunk::Size);
        };
        std::vector<std::tuple<int, int, int>> chorus;
        int flowers = 0;
        bool flowersOnStems = true;
        bool clearOfGateway = true;
        for (int x = e.x - 60; x <= e.x + 60; ++x) {
            for (int z = e.z - 60; z <= e.z + 60; ++z) {
                for (int y = 40; y < 100; ++y) {
                    const Block b = at(x, y, z);
                    if (!end_dim::isChorus(b)) continue;
                    chorus.emplace_back(x, y, z);
                    if (b == Block::ChorusFlowerDead) {
                        ++flowers;
                        flowersOnStems = flowersOnStems && at(x, y - 1, z) == Block::ChorusPlant;
                    }
                    if ((x - e.x) * (x - e.x) + (z - e.z) * (z - e.z) < 10 * 10) clearOfGateway = false;
                }
            }
        }
        check(chorus.size() > 20, "chorus plants grow on a gateway island");
        check(flowers > 3, "with grown flowers at their tips");
        check(flowersOnStems, "every flower sits on a stem");
        check(clearOfGateway, "none grows over the gateway");

        // Every plant is one piece with end stone under some part of it: nothing floats,
        // nothing is cut off at a chunk border.
        std::set<std::tuple<int, int, int>> done;
        bool allRooted = true;
        for (const auto& start : chorus) {
            if (done.count(start) != 0) continue;
            std::vector<std::tuple<int, int, int>> pending{start};
            done.insert(start);
            bool rooted = false;
            bool touchesWindowEdge = false;
            while (!pending.empty()) {
                const auto cell = pending.back();
                pending.pop_back();
                const int x = std::get<0>(cell);
                const int y = std::get<1>(cell);
                const int z = std::get<2>(cell);
                if (at(x, y - 1, z) == Block::EndStone) rooted = true;
                if (std::abs(x - e.x) > 50 || std::abs(z - e.z) > 50) touchesWindowEdge = true;
                const int steps[6][3] = {{1, 0, 0}, {-1, 0, 0}, {0, 1, 0}, {0, -1, 0}, {0, 0, 1}, {0, 0, -1}};
                for (const auto& step : steps) {
                    const auto neighbour = std::make_tuple(x + step[0], y + step[1], z + step[2]);
                    if (done.count(neighbour) != 0) continue;
                    if (!end_dim::isChorus(at(x + step[0], y + step[1], z + step[2]))) continue;
                    done.insert(neighbour);
                    pending.push_back(neighbour);
                }
            }
            // A plant at the very edge of the scanned window may be rooted outside it.
            allRooted = allRooted && (rooted || touchesWindowEdge);
        }
        check(allRooted, "every chorus plant is rooted in end stone and in one piece");

        // The main island has none.
        bool mainIslandBare = true;
        for (int cz = -4; cz <= 4; ++cz) {
            for (int cx = -4; cx <= 4; ++cx) {
                end_dim::Chunk chunk(cx, cz);
                World::generateChunkData(chunk, Seed, World::GatewayCount);
                for (int y = 0; y < end_dim::Chunk::Height; ++y) {
                    for (int z = 0; z < end_dim::Chunk::Size; ++z) {
                        for (int x = 0; x < end_dim::Chunk::Size; ++x) {
                            mainIslandBare = mainIslandBare && !end_dim::isChorus(chunk.get(x, y, z));
                        }
                    }
                }
            }
        }
        check(mainIslandBare, "the main island has no chorus plants");
        check(!end_dim::hidesFaces(Block::ChorusPlant) && end_dim::hidesFaces(Block::EndStone),
              "a plant does not hide the faces next to it, a stone block does");
    }

    if (failures == 0) std::cout << "End world tests passed\n";
    return failures == 0 ? 0 : 1;
}
