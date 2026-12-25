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

    constexpr int Radius = 24;  // chunks around the plains spawn
    const int centerX = origin->x / Chunk::Size;
    const int centerZ = origin->z / Chunk::Size;
    int chunksWithWood = 0;
    int sealChunks = 0;
    long woodBlocks = 0;
    int firstX = 0;
    int firstZ = 0;
    bool haveFirst = false;

    for (int cz = centerZ - Radius; cz <= centerZ + Radius; ++cz) {
        for (int cx = centerX - Radius; cx <= centerX + Radius; ++cx) {
            Chunk chunk(cx, cz);
            World::generateChunkData(chunk, seed);
            int wood = 0;
            bool seal = false;
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    // Veil Wood only comes from trees (forest) or from camps
                    // and buildings, so inside the plains it marks a site.
                    if (World::biomeAt(cx * Chunk::Size + x, cz * Chunk::Size + z, seed)
                        != Biome::FracturedPlains) {
                        continue;
                    }
                    for (int y = 30; y < 100; ++y) {
                        if (chunk.get(x, y, z) == Block::VeilWood) ++wood;
                        if (chunk.get(x, y, z) == Block::VeilSeal) seal = true;
                    }
                }
            }
            if (seal) ++sealChunks;
            if (wood > 0) {
                ++chunksWithWood;
                woodBlocks += wood;
                if (!haveFirst) {
                    haveFirst = true;
                    firstX = cx;
                    firstZ = cz;
                }
            }
        }
    }
    check(chunksWithWood >= 3, "camps or buildings appear in the plains");
    check(sealChunks >= 1, "altars, circles, crypts or forts appear (Veil Seal)");
    if (haveFirst) {
        Chunk a(firstX, firstZ);
        Chunk b(firstX, firstZ);
        World::generateChunkData(a, seed);
        World::generateChunkData(b, seed);
        bool same = true;
        for (int y = 0; y < Chunk::Height && same; ++y)
            for (int z = 0; z < Chunk::Size && same; ++z)
                for (int x = 0; x < Chunk::Size; ++x)
                    if (a.get(x, y, z) != b.get(x, y, z)) { same = false; break; }
        check(same, "a chunk with a site generates identically every time");
    }
    if (failures == 0) {
        std::cout << "Settlement tests passed (" << chunksWithWood
                  << " chunks with wood, " << woodBlocks << " blocks, " << sealChunks
                  << " with seals).\n";
    }
    return failures == 0 ? 0 : 1;
}
