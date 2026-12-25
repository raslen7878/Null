#include "NetherFortress.hpp"

#include <chrono>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <map>
#include <queue>
#include <set>
#include <tuple>
#include <utility>

using namespace nether;

static int failures = 0;
#define CHECK(cond, msg) do { if (!(cond)) { std::printf("FAIL: %s\n", msg); ++failures; } else { std::printf("ok:   %s\n", msg); } } while (0)

namespace {

int floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    return value % divisor < 0 ? quotient - 1 : quotient;
}

// A made-up Nether floor: netherrack up to y = 40, a lava pool, a tall hill.
struct World {
    std::map<std::pair<int, int>, Chunk> chunks;
    std::uint64_t seed;
    int hillX, hillZ, poolX0, poolX1, poolZ0, poolZ1;

    explicit World(std::uint64_t s, FortressSite site) : seed(s) {
        hillX = site.centerX + 10;
        hillZ = site.centerZ;
        poolX0 = site.centerX + 18; poolX1 = site.centerX + 30;
        poolZ0 = site.centerZ - 8;  poolZ1 = site.centerZ + 8;
    }

    void generateAround(int centerX, int centerZ, int radiusBlocks) {
        for (int cz = floorDivide(centerZ - radiusBlocks, 16); cz <= floorDivide(centerZ + radiusBlocks, 16); ++cz) {
            for (int cx = floorDivide(centerX - radiusBlocks, 16); cx <= floorDivide(centerX + radiusBlocks, 16); ++cx) {
                Chunk chunk(cx, cz);
                for (int lz = 0; lz < 16; ++lz) for (int lx = 0; lx < 16; ++lx) {
                    const int x = cx * 16 + lx, z = cz * 16 + lz;
                    chunk.set(lx, 0, lz, Block::Bedrock);
                    for (int y = 1; y <= 40; ++y) chunk.set(lx, y, lz, Block::Netherrack);
                    if (x >= poolX0 && x <= poolX1 && z >= poolZ0 && z <= poolZ1)
                        for (int y = 20; y <= 40; ++y) chunk.set(lx, y, lz, Block::Lava);
                    if ((x - hillX) * (x - hillX) + (z - hillZ) * (z - hillZ) <= 36)
                        for (int y = 41; y <= 78; ++y) chunk.set(lx, y, lz, Block::Netherrack);
                }
                generateFortresses(chunk, seed);
                chunks.emplace(std::make_pair(cx, cz), std::move(chunk));
            }
        }
    }

    Block at(int x, int y, int z) const {
        const int cx = floorDivide(x, 16), cz = floorDivide(z, 16);
        const auto found = chunks.find({cx, cz});
        if (found == chunks.end()) return Block::Bedrock;   // outside: treat as wall
        return found->second.get(x - cx * 16, y, z - cz * 16);
    }
};

}

int main() {
    const std::uint64_t seed = 1337;
    const FortressSite site = startFortress(seed);
    std::printf("start fortress: x=%d z=%d floor y=%d\n", site.centerX, site.centerZ, site.floorY);

    CHECK(std::hypot(site.centerX, site.centerZ) < 140.0, "the start fortress is within about 140 blocks of the origin");
    CHECK(site.floorY >= 62 && site.floorY <= 69, "its floor is at a sensible height above the lava sea");
    {
        const FortressSite again = startFortress(seed);
        CHECK(again.centerX == site.centerX && again.centerZ == site.centerZ && again.floorY == site.floorY, "same seed, same fortress");
        const FortressSite other = startFortress(seed + 1);
        CHECK(other.centerX != site.centerX || other.centerZ != site.centerZ || other.floorY != site.floorY, "another seed, another fortress");
    }

    World world(seed, site);
    const auto t0 = std::chrono::steady_clock::now();
    world.generateAround(site.centerX, site.centerZ, 90);
    const double ms = std::chrono::duration<double, std::milli>(std::chrono::steady_clock::now() - t0).count();
    std::printf("generated %zu chunks in %.0f ms\n", world.chunks.size(), ms);

    const int fy = site.floorY;
    CHECK(world.at(site.centerX, fy, site.centerZ) == Block::NetherBricks, "the middle platform has a brick floor");
    CHECK(world.at(site.centerX, fy + 1, site.centerZ) == Block::Air && world.at(site.centerX, fy + 2, site.centerZ) == Block::Air, "and room to stand on it");

    // Walk the whole fortress: every cell with a brick floor and two air blocks above, reached by steps.
    std::set<std::tuple<int, int>> reached;
    std::queue<std::tuple<int, int>> todo;
    const auto walkable = [&](int x, int z) {
        return world.at(x, fy, z) == Block::NetherBricks && world.at(x, fy + 1, z) == Block::Air
            && world.at(x, fy + 2, z) == Block::Air;
    };
    todo.push({site.centerX, site.centerZ});
    reached.insert({site.centerX, site.centerZ});
    int headroomProblems = 0;
    while (!todo.empty()) {
        const auto [x, z] = todo.front();
        todo.pop();
        for (int y = fy + 1; y <= fy + 3; ++y) {
            if (world.at(x, y, z) != Block::Air) ++headroomProblems;
        }
        const int step[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
        for (const auto& s : step) {
            const int nx = x + s[0], nz = z + s[1];
            if (reached.count({nx, nz}) != 0 || !walkable(nx, nz)) continue;
            reached.insert({nx, nz});
            todo.push({nx, nz});
        }
    }
    std::printf("walkable cells reached from the middle: %zu\n", reached.size());
    CHECK(reached.size() > 1500, "a big connected network of floors can be walked (bridges cross chunk borders)");
    CHECK(headroomProblems == 0, "three blocks of headroom on every walkable cell, even in corridors");
    CHECK(reached.count({site.centerX + 60, site.centerZ}) == 1 && reached.count({site.centerX - 60, site.centerZ}) == 1
          && reached.count({site.centerX, site.centerZ + 60}) == 1 && reached.count({site.centerX, site.centerZ - 60}) == 1,
          "the four ends of the spine, 60 blocks away, are all reachable");

    // The hill sits in the way of the bridge to the east: the bridge is carved through it.
    CHECK(world.at(site.centerX + 10, fy, site.centerZ) == Block::NetherBricks
          && world.at(site.centerX + 10, fy + 1, site.centerZ) == Block::Air
          && world.at(site.centerX + 10, fy + 3, site.centerZ) == Block::Air, "a hill in the way is carved out above the bridge");
    CHECK(world.at(site.centerX + 10, fy + 12, site.centerZ) == Block::Netherrack, "but the hill stays untouched higher up");

    // Pillars: the corner post of the next platform east (x = +24, z = +4) stands in the lava pool and reaches the pool floor.
    {
        const int px = site.centerX + 24, pz = site.centerZ + 4;
        bool solidDown = true;
        for (int y = fy - 2; y >= 20; --y) if (world.at(px, y, pz) != Block::NetherBricks) solidDown = false;
        CHECK(solidDown, "a support goes down through the lava to the ground");
        CHECK(world.at(px, 19, pz) == Block::Netherrack, "and stops on the pool floor");
    }

    // Count what the fortress is made of, and check there is variety (towers, corridors, open bridges).
    int bricks = 0, parapets = 0, roofs = 0;
    for (const auto& [key, chunk] : world.chunks) {
        for (int lz = 0; lz < 16; ++lz) for (int lx = 0; lx < 16; ++lx) {
            if (chunk.get(lx, fy + 1, lz) == Block::NetherBricks) ++parapets;
            if (chunk.get(lx, fy + 7, lz) == Block::NetherBricks) ++roofs;
            for (int y = fy - 1; y <= fy + 7; ++y) bricks += chunk.get(lx, y, lz) == Block::NetherBricks;
        }
    }
    std::printf("nether bricks near the floor and walls: %d (parapet cells %d, tower roof cells %d)\n", bricks, parapets, roofs);
    CHECK(roofs > 0, "there are towers with roofs");
    CHECK(parapets > 200, "bridges have low walls along their sides");

    // Nothing is built far from the fortress.
    {
        Chunk far(40, 40);
        generateFortresses(far, seed);
        int count = 0;
        for (int y = 0; y < Chunk::Height; ++y) for (int lz = 0; lz < 16; ++lz) for (int lx = 0; lx < 16; ++lx)
            count += far.get(lx, y, lz) == Block::NetherBricks;
        CHECK(count == 0, "a chunk far from any fortress is left alone");
    }

    // Other regions have fortresses too, but not all of them.
    int regionsWithOne = 0;
    for (int rz = -4; rz <= 4; ++rz) for (int rx = -4; rx <= 4; ++rx) {
        Chunk probe(rx * 32 + 16, rz * 32 + 16);
        (void)probe;
    }
    {
        // scan a big area for brick-bearing chunks
        std::set<std::pair<int, int>> regions;
        for (int cz = -60; cz <= 60; cz += 2) for (int cx = -60; cx <= 60; cx += 2) {
            Chunk chunk(cx, cz);
            generateFortresses(chunk, seed);
            bool any = false;
            for (int lz = 0; lz < 16 && !any; ++lz) for (int lx = 0; lx < 16 && !any; ++lx)
                any = chunk.get(lx, site.floorY, lz) == Block::NetherBricks || chunk.get(lx, 70, lz) == Block::NetherBricks
                    || chunk.get(lx, 64, lz) == Block::NetherBricks || chunk.get(lx, 66, lz) == Block::NetherBricks;
            if (any) regions.insert({floorDivide(cx * 16, 512), floorDivide(cz * 16, 512)});
        }
        regionsWithOne = static_cast<int>(regions.size());
        std::printf("regions with a fortress in a 1920 x 1920 block area: %d\n", regionsWithOne);
        CHECK(regionsWithOne >= 3 && regionsWithOne <= 16, "fortresses appear in some regions, not in all of them");
    }

    // Blaze spawners: a pedestal in the middle of a tower; the tower next to the middle platform has one.
    {
        int spawners = 0;
        bool onPedestal = true;
        for (const auto& [key, chunk] : world.chunks) {
            for (int y = 1; y < Chunk::Height - 3; ++y) for (int lz = 0; lz < 16; ++lz) for (int lx = 0; lx < 16; ++lx) {
                if (chunk.get(lx, y, lz) != Block::BlazeSpawner) continue;
                ++spawners;
                const int x = key.first * 16 + lx, z = key.second * 16 + lz;
                for (int dz = -1; dz <= 1; ++dz) for (int dx = -1; dx <= 1; ++dx)
                    if (world.at(x + dx, y - 1, z + dz) != Block::NetherBricks) onPedestal = false;
                if (world.at(x, y + 1, z) != Block::Air || world.at(x, y + 2, z) != Block::Air) onPedestal = false;
            }
        }
        std::printf("blaze spawners: %d\n", spawners);
        CHECK(spawners >= 1, "the fortress has blaze spawners");
        CHECK(onPedestal, "every spawner stands on a 3x3 brick pedestal with room above it");
        CHECK(world.at(site.centerX + 20, fy + 2, site.centerZ) == Block::BlazeSpawner,
              "the tower next to the middle platform always has one");
        CHECK(world.at(site.centerX + 20, fy + 1, site.centerZ) == Block::NetherBricks, "on top of a brick pedestal");
    }

    std::printf("\n%s (%d failure%s)\n", failures ? "FAILED" : "ALL PASSED", failures, failures == 1 ? "" : "s");
    return failures ? 1 : 0;
}
