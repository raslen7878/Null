#pragma once

#include "VeilChunk.hpp"

#include <cstdint>
#include <optional>
#include <vector>

namespace veil_dim {

enum class Biome : unsigned char {
    OpenOcean,
    WitheredForest,
    AshenWaste,
    ShatteredHighlands,
    HollowMarsh,
    ForgottenRuins,
    FracturedPlains
};

struct FogColor {
    float r;
    float g;
    float b;
};

struct SpawnPoint {
    int x;
    int y;
    int z;
};

class World {
public:
    static constexpr int WorldWidth = 1'000'000;
    static constexpr int WorldMin = -WorldWidth / 2;
    static constexpr int WorldMax = WorldMin + WorldWidth;
    static constexpr int PaleWaterLevel = 46;
    static constexpr int OceanFloorLevel = 20;
    static constexpr int SurfaceMin = 28;
    static constexpr int SurfaceMax = 118;
    static constexpr int FloatingIslandMin = 84;
    static constexpr int FloatingIslandMax = 112;

    explicit World(std::uint64_t seed = 1337) : worldSeed(seed) {}

    std::uint64_t seed() const { return worldSeed; }

    static bool isWithinBounds(int worldX, int worldZ);
    static bool isLandAt(int worldX, int worldZ, std::uint64_t seed);
    static Biome biomeAt(int worldX, int worldZ, std::uint64_t seed);
    static Block surfaceMaterialAt(int worldX, int worldZ, std::uint64_t seed);
    static int surfaceHeightAt(int worldX, int worldZ, std::uint64_t seed);
    static void generateChunkData(Chunk& chunk, std::uint64_t seed);
    static SpawnPoint findSpawnPoint(std::uint64_t seed);
    static std::optional<SpawnPoint> findSpawnPointInBiome(
        Biome biome, std::uint64_t seed);
    static std::optional<SpawnPoint> findBlueVeinMountain(std::uint64_t seed);
    // Buildings the Alien_Roots can sleep beneath (shrine, stone circle, crypt,
    // ruined fort). (x, y, z) is the centre; y is the top ground block.
    struct LairSite {
        int x;
        int y;
        int z;
        const char* kind;
    };
    static std::vector<LairSite> findCreatureLairs(int centerX, int centerZ,
                                                   int radius, std::uint64_t seed);
    static FogColor skyColor();

private:
    std::uint64_t worldSeed;
};

}
