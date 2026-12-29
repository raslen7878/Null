// VILLAGE_SPACING: village candidates must match Java Edition.
// Expected values: cubiomes, getFeaturePos(Village, MC 1.21) - an independent implementation.
#include "StructurePlacement.hpp"
#include <cstdio>

int main() {
    struct Case {
        long long seed;
        int regionX, regionZ, blockX, blockZ;
    };
    const Case cases[] = {
        {0LL, 0, 0, 240, 32},
        {0LL, -1, -1, -144, -544},
        {1337LL, 0, 0, 288, 352},
        {1337LL, 1, -2, 800, -784},
        {1337LL, -7, 5, -3440, 2784},
        {-1LL, 0, 0, 48, 352},
        {123456789LL, -1, -1, -352, -352},
        {123456789LL, 1000, -1000, 544064, -543824},
        {-4172144997902289642LL, -7, 5, -3680, 2768},
        {9223372036854775807LL, 1, -2, 928, -768},
    };
    int failed = 0;
    for (const Case& c : cases) {
        const placement::ChunkPos p = placement::randomSpreadChunk(
            static_cast<std::uint64_t>(c.seed), c.regionX, c.regionZ, placement::VillageSpacing,
            placement::VillageSeparation, placement::VillageSalt);
        if (p.x * 16 != c.blockX || p.z * 16 != c.blockZ) {
            std::printf("FAIL seed %lld region %d %d: got %d %d, expected %d %d\n", c.seed,
                        c.regionX, c.regionZ, p.x * 16, p.z * 16, c.blockX, c.blockZ);
            ++failed;
        }
    }
    if (failed == 0)
        std::printf("village placement: all cases match\n");
    return failed == 0 ? 0 : 1;
}
