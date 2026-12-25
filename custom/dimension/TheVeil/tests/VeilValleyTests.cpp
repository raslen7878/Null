#include "VeilWorld.hpp"

#include <cstdint>
#include <iostream>

using namespace veil_dim;

namespace {
int failures = 0;
void check(bool ok, const char* what) {
    if (!ok) {
        std::cerr << "FAIL: " << what << '\n';
        ++failures;
    }
}
}  // namespace

int main() {
    const std::uint64_t seed = 1337;
    const auto origin = World::findSpawnPointInBiome(Biome::FracturedPlains, seed);
    check(origin.has_value(), "the seed has a Fractured Plains area");
    if (!origin) return 1;

    constexpr int Radius = 18;  // chunks around the plains spawn
    const int centerX = origin->x / Chunk::Size;
    const int centerZ = origin->z / Chunk::Size;
    long bridgeBlocks = 0;
    long veinBlocks = 0;
    long vines = 0;
    long pathBlocks = 0;

    for (int cz = centerZ - Radius; cz <= centerZ + Radius; ++cz) {
        for (int cx = centerX - Radius; cx <= centerX + Radius; ++cx) {
            Chunk chunk(cx, cz);
            World::generateChunkData(chunk, seed);
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    const int wx = cx * Chunk::Size + x;
                    const int wz = cz * Chunk::Size + z;
                    if (World::biomeAt(wx, wz, seed) != Biome::FracturedPlains) continue;
                    const int ground = World::surfaceHeightAt(wx, wz, seed);
                    const Block natural = World::surfaceMaterialAt(wx, wz, seed);
                    const bool valley = natural == Block::FracturedVeilstone
                        || natural == Block::BlueVeinStone;
                    if (valley) {
                        if (chunk.get(x, ground, z) == Block::BlueVeinStone
                            && natural == Block::FracturedVeilstone) {
                            ++veinBlocks;
                        }
                        for (int y = ground + 1; y < ground + 12; ++y) {
                            const Block b = chunk.get(x, y, z);
                            if (b == Block::VeilWood) ++bridgeBlocks;
                            if (b == Block::VeilRoots) ++vines;
                        }
                    } else if (chunk.get(x, ground, z) == Block::VeilGravel) {
                        ++pathBlocks;
                    }
                }
            }
        }
    }
    check(bridgeBlocks > 0, "bridges span the valleys");
    check(veinBlocks > 50, "valley walls have glowing veins");
    check(vines > 0, "vines hang in the valleys");
    check(pathBlocks > 50, "gravel paths run across the plains");

    Chunk a(centerX, centerZ);
    Chunk b(centerX, centerZ);
    World::generateChunkData(a, seed);
    World::generateChunkData(b, seed);
    bool same = true;
    for (int y = 0; y < Chunk::Height && same; ++y)
        for (int z = 0; z < Chunk::Size && same; ++z)
            for (int x = 0; x < Chunk::Size; ++x)
                if (a.get(x, y, z) != b.get(x, y, z)) { same = false; break; }
    check(same, "chunks generate identically every time");

    if (failures == 0) {
        std::cout << "Valley tests passed (" << bridgeBlocks << " bridge blocks, "
                  << veinBlocks << " veins, " << vines << " vines, "
                  << pathBlocks << " path blocks).\n";
    }
    return failures == 0 ? 0 : 1;
}
