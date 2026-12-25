#pragma once

#include "NetherChunk.hpp"

#include <cstdint>

namespace nether {

enum class Biome : unsigned char {
    NetherWastes,
    SoulSandValley,
    BasaltDeltas,
    WarpedForest,
    CrimsonForest
};

struct FogColor {
    float r;
    float g;
    float b;
};

// What the air looks like at a place: fog colour (blended smoothly between
// biomes) and how strongly each biome's ambient particles are present (0..1).
struct Atmosphere {
    FogColor fog;
    float valley;
    float deltas;
    float warped;
    float crimson;
};

struct SpawnPoint {
    int x;
    int y;
    int z;
};

class World {
public:
    // Air at or below this height is filled with lava (the lava sea).
    static constexpr int LavaSeaLevel = 32;

    explicit World(std::uint64_t seed = 1337) : worldSeed(seed) {}

    std::uint64_t seed() const { return worldSeed; }

    // Height of the lowest standing surface above the lava sea in this column
    // (solid block with two blocks of air above it), or LavaSeaLevel when the
    // column has none. Uses the same terrain density as generateChunkData.
    static int floorHeightAt(int worldX, int worldZ, std::uint64_t seed);
    static void generateChunkData(Chunk& chunk, std::uint64_t seed);
    // Biome of a column; the terrain blends smoothly across biome borders.
    static Biome biomeAt(int worldX, int worldZ, std::uint64_t seed);
    // A safe place to stand: y is the first air block above a solid block.
    static SpawnPoint findSpawnPoint(std::uint64_t seed);
    // The middle platform of the Nether Fortress near the start: stand at y.
    static SpawnPoint fortressStandPoint(std::uint64_t seed);
    static Atmosphere atmosphereAt(int worldX, int worldZ, std::uint64_t seed);

private:
    std::uint64_t worldSeed;
};

}
