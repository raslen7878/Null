#pragma once
// VILLAGE_SPACING: where Java Edition puts the candidates of a "random spread" structure set.
#include <cstdint>

namespace placement {

constexpr int VillageSpacing = 34;   // chunks: the side of a region
constexpr int VillageSeparation = 8; // chunks
constexpr std::uint64_t VillageSalt = 10387312;

// java.util.Random (the same generator as Minecraft's LegacyRandomSource)
class JavaRandom {
  public:
    explicit JavaRandom(std::uint64_t seed) : state((seed ^ Multiplier) & Mask) {}

    int nextInt(int bound) { // bound > 0
        if ((bound & (bound - 1)) == 0)
            return static_cast<int>((static_cast<std::int64_t>(bound) * next31()) >> 31);
        std::int64_t bits = 0;
        std::int64_t value = 0;
        do {
            bits = next31();
            value = bits % bound;
        } while (bits - value + (bound - 1) > INT32_MAX);
        return static_cast<int>(value);
    }

  private:
    static constexpr std::uint64_t Multiplier = 0x5DEECE66DULL;
    static constexpr std::uint64_t Mask = (1ULL << 48) - 1;
    std::uint64_t state;

    std::int64_t next31() {
        state = (state * Multiplier + 0xBULL) & Mask;
        return static_cast<std::int64_t>(state >> 17);
    }
};

struct ChunkPos {
    int x;
    int z;
};

// The candidate chunk of one region (linear spread). Unsigned math wraps like Java's long.
inline ChunkPos randomSpreadChunk(std::uint64_t worldSeed, int regionX, int regionZ, int spacing,
                                  int separation, std::uint64_t salt) {
    const std::uint64_t seed =
        static_cast<std::uint64_t>(static_cast<std::int64_t>(regionX)) * 341873128712ULL +
        static_cast<std::uint64_t>(static_cast<std::int64_t>(regionZ)) * 132897987541ULL +
        worldSeed + salt;
    JavaRandom random(seed);
    const int offsetX = random.nextInt(spacing - separation);
    const int offsetZ = random.nextInt(spacing - separation);
    return {regionX * spacing + offsetX, regionZ * spacing + offsetZ};
}

} // namespace placement
