#include "VanillaOres.hpp"
#include "World.hpp"
#include "StructureData.hpp"
#include "SwampHut.hpp" // SWAMP_HUT
#include "BuriedTreasure.hpp" // BURIED_TREASURE
#include "DesertTemple.hpp" // DESERT_TEMPLE
#include "VillageStructure.hpp"
#include "StructurePlacement.hpp"
#include "ShipwreckChests.inc"
#include <mutex>
#include <map>
#include <cstring>
#include "biomes/Biome.hpp"

#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <exception>
#include <iostream>
#include <iterator>
#include <random>
#include <unordered_set>
#include <utility>
#include <vector>

#include <array>
#include <string>

// WORLD_PROFILE: set MINI_VOXEL_PROFILE=1 to see where chunk generation time goes.
#include <atomic>
#include <chrono>
#include <cstdio>
#include <cstdlib>

namespace profile {

enum Phase {
    Columns,
    Tints,
    Terrain,
    Trees,
    Bushes,
    Boulders,
    Cacti,
    Ores,
    Caves,
    Sinkholes,
    Plants,
    Seagrass,
    Snow,
    Total,
    PhaseCount
};
constexpr const char* PhaseNames[PhaseCount] = {
    "columns", "tints", "terrain",   "trees",  "bushes",   "boulders", "cacti",
    "ores",    "caves", "sinkholes", "plants", "seagrass", "snow",     "TOTAL"};

struct State {
    std::atomic<long long> micros[PhaseCount]{};
    std::atomic<int> chunks{0};
    std::atomic<long long> meshMicros{0};
    std::atomic<int> meshes{0};
    const bool enabled = std::getenv("MINI_VOXEL_PROFILE") != nullptr;
};

inline State& state() {
    static State instance;
    return instance;
}

using Clock = std::chrono::steady_clock;

inline long long microsSince(Clock::time_point start) {
    return std::chrono::duration_cast<std::chrono::microseconds>(Clock::now() - start).count();
}

class Timer {
  public:
    explicit Timer(Phase phaseToTime) : phase(phaseToTime), active(state().enabled) {
        if (active)
            start = Clock::now();
    }
    ~Timer() {
        if (active)
            state().micros[phase] += microsSince(start);
    }

  private:
    Phase phase;
    bool active;
    Clock::time_point start{};
};

class MeshTimer {
  public:
    MeshTimer() : active(state().enabled) {
        if (active)
            start = Clock::now();
    }
    ~MeshTimer() {
        if (!active)
            return;
        state().meshMicros += microsSince(start);
        ++state().meshes;
    }

  private:
    bool active;
    Clock::time_point start{};
};

// One per generated chunk: adds the total time and prints the summary every 40 chunks.
class ChunkScope {
  public:
    ChunkScope() : active(state().enabled) {
        if (active)
            start = Clock::now();
    }
    ~ChunkScope() {
        if (!active)
            return;
        State& s = state();
        s.micros[Total] += microsSince(start);
        const int count = ++s.chunks;
        if (count % 40 != 0)
            return;
        std::fprintf(stderr, "[profile] %d chunks, average ms per chunk:", count);
        for (int i = 0; i < PhaseCount; ++i) {
            std::fprintf(stderr, " %s %.2f |", PhaseNames[i],
                         static_cast<double>(s.micros[i].load()) / count / 1000.0);
        }
        const int meshes = s.meshes.load();
        std::fprintf(stderr, " mesh %.2f ms x %d\n",
                     meshes > 0 ? static_cast<double>(s.meshMicros.load()) / meshes / 1000.0 : 0.0,
                     meshes);
    }

  private:
    bool active;
    Clock::time_point start{};
};

// Prints a line when World::update (main thread) takes long enough to be felt, with the time
// of each part that was marked.   // ASYNC_TUNING
class UpdateSpike {
  public:
    UpdateSpike() : active(state().enabled) {
        if (!active)
            return;
        start = Clock::now();
        last = start;
        if (const char* configured = std::getenv("MINI_VOXEL_PROFILE_MS")) {
            threshold = std::atof(configured);
        }
    }
    // Remembers how long the part since the previous mark took.
    void mark(const char* name) {
        if (!active || count >= MaxMarks)
            return;
        const Clock::time_point now = Clock::now();
        names[count] = name;
        micros[count] = std::chrono::duration_cast<std::chrono::microseconds>(now - last).count();
        ++count;
        last = now;
    }
    ~UpdateSpike() {
        if (!active)
            return;
        const double total = static_cast<double>(microsSince(start)) / 1000.0;
        if (total <= threshold)
            return;
        std::fprintf(stderr, "[profile] World::update took %.1f ms (", total);
        double marked = 0.0;
        for (int i = 0; i < count; ++i) {
            const double part = static_cast<double>(micros[i]) / 1000.0;
            marked += part;
            std::fprintf(stderr, " %s %.1f", names[i], part);
        }
        std::fprintf(stderr, " | jobs+rest %.1f\n", total - marked);
    }

  private:
    static constexpr int MaxMarks = 8;
    bool active;
    double threshold{8.0};
    int count{0};
    const char* names[MaxMarks]{};
    long long micros[MaxMarks]{};
    Clock::time_point start{};
    Clock::time_point last{};
};

} // namespace profile

// ---------------------------------------------------------------------------
// World generation (generator version 4; version 3 generation stays available
// for existing saves).
//
// Everything below is a pure function of (seed, world coordinates), so a chunk
// generates identically no matter which thread builds it or in which order.
// ---------------------------------------------------------------------------
namespace {

constexpr int ChunkSize = Chunk::Size;
constexpr int ChunkHeight = Chunk::Height;
// Terrain is generated for a world SurfaceSpan blocks tall and then sits on top
// of Depth blocks of rock.
constexpr int Depth = Chunk::DepthBelowOrigin;
constexpr int TerrainTop = Chunk::SurfaceSpan;
// Lowest layer caves may reach; everything below stays solid.
constexpr int CaveFloor = 5;
// WATER_GEN: sea level above the rock base (stored y).
constexpr int SeaLevel = 18;
constexpr int SeaY = Depth + SeaLevel;

// main.cpp spawns the player at (8, 20); keep trees and sinkholes away from it.
constexpr int SpawnX = 8;
constexpr int SpawnZ = 20;

struct Column {
    int height;
    BiomeType biome;
    Block top;
    float river{0.0f}; // RIVERS: 0 = no river, 1 = middle of the channel
};

// ----- hashing & noise ------------------------------------------------------

std::uint32_t mix32(std::uint32_t h) {
    h ^= h >> 16U;
    h *= 0x85ebca6bU;
    h ^= h >> 13U;
    h *= 0xc2b2ae35U;
    h ^= h >> 16U;
    return h;
}

std::uint32_t seededHash(std::uint64_t seed, int x, int y, int z) {
    std::uint32_t h = mix32(static_cast<std::uint32_t>(seed) + 0x9e3779b9U);
    h = mix32(h ^ (static_cast<std::uint32_t>(seed >> 32U) + 0x7f4a7c15U));
    h = mix32(h ^ (static_cast<std::uint32_t>(x) * 0x8da6b343U));
    h = mix32(h ^ (static_cast<std::uint32_t>(y) * 0xd8163841U));
    h = mix32(h ^ (static_cast<std::uint32_t>(z) * 0xcb1ab31fU));
    return h;
}

// Every noise field gets its own seed so the fields are uncorrelated.
constexpr std::uint64_t fieldSeed(std::uint64_t seed, std::uint64_t id) {
    return seed + id * 0x9e3779b97f4a7c15ULL;
}

int floorDiv(int value, int divisor) {
    const int quotient = value / divisor;
    return (value % divisor < 0) ? quotient - 1 : quotient;
}

float lerp(float a, float b, float t) {
    return a + (b - a) * t;
}

float fade(float t) {
    return t * t * t * (t * (t * 6.0f - 15.0f) + 10.0f);
}

float smoothStep(float low, float high, float value) {
    const float t = std::clamp((value - low) / (high - low), 0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

float coordinateRandom(std::uint64_t seed, int x, int z, std::uint64_t salt) {
    return static_cast<float>(seededHash(fieldSeed(seed, salt), x, 0, z) & 0x00ffffffU) /
           16777216.0f;
}

float grad2(std::uint32_t h, float dx, float dz) {
    constexpr float d = 0.70710678f;
    switch (h & 7U) {
    case 0:
        return dx;
    case 1:
        return -dx;
    case 2:
        return dz;
    case 3:
        return -dz;
    case 4:
        return (dx + dz) * d;
    case 5:
        return (dx - dz) * d;
    case 6:
        return (-dx + dz) * d;
    default:
        return (-dx - dz) * d;
    }
}

// NOISE_FAST: the steps of seededHash, split so that corners can share them.
inline std::uint32_t hashSeedStep(std::uint64_t seed) {
    std::uint32_t h = mix32(static_cast<std::uint32_t>(seed) + 0x9e3779b9U);
    return mix32(h ^ (static_cast<std::uint32_t>(seed >> 32U) + 0x7f4a7c15U));
}
inline std::uint32_t cachedHashSeedStep(std::uint64_t seed) {
    struct Entry {
        std::uint64_t seed{0};
        std::uint32_t step{0};
        bool valid{false};
    };
    static thread_local std::array<Entry, 256> cache{};
    const std::size_t index = static_cast<std::size_t>((seed ^ (seed >> 32U)) & (cache.size() - 1));
    Entry& entry = cache[index];
    if (entry.valid && entry.seed == seed)
        return entry.step;
    entry.seed = seed;
    entry.step = hashSeedStep(seed);
    entry.valid = true;
    return entry.step;
}
inline std::uint32_t hashXStep(std::uint32_t h, int x) {
    return mix32(h ^ (static_cast<std::uint32_t>(x) * 0x8da6b343U));
}
inline std::uint32_t hashYStep(std::uint32_t h, int y) {
    return mix32(h ^ (static_cast<std::uint32_t>(y) * 0xd8163841U));
}
inline std::uint32_t hashZStep(std::uint32_t h, int z) {
    return mix32(h ^ (static_cast<std::uint32_t>(z) * 0xcb1ab31fU));
}

// Gradient (Perlin) noise, roughly in [-1, 1].
float perlin2(std::uint64_t seed, float x, float z) {
    const float fx = std::floor(x);
    const float fz = std::floor(z);
    const int ix = static_cast<int>(fx);
    const int iz = static_cast<int>(fz);
    const float tx = x - fx;
    const float tz = z - fz;
    const float u = fade(tx);
    const float v = fade(tz);
    // Same as seededHash(seed, ix + dx, 0, iz + dz), with the shared steps done once.
    const std::uint32_t seedStep = cachedHashSeedStep(seed);
    const std::uint32_t row0 = hashYStep(hashXStep(seedStep, ix), 0);
    const std::uint32_t row1 = hashYStep(hashXStep(seedStep, ix + 1), 0);
    const float n00 = grad2(hashZStep(row0, iz), tx, tz);
    const float n10 = grad2(hashZStep(row1, iz), tx - 1.0f, tz);
    const float n01 = grad2(hashZStep(row0, iz + 1), tx, tz - 1.0f);
    const float n11 = grad2(hashZStep(row1, iz + 1), tx - 1.0f, tz - 1.0f);
    return lerp(lerp(n00, n10, u), lerp(n01, n11, u), v) * 1.4142f;
}

float grad3(std::uint32_t h, float x, float y, float z) {
    switch (h % 12U) {
    case 0:
        return x + y;
    case 1:
        return -x + y;
    case 2:
        return x - y;
    case 3:
        return -x - y;
    case 4:
        return x + z;
    case 5:
        return -x + z;
    case 6:
        return x - z;
    case 7:
        return -x - z;
    case 8:
        return y + z;
    case 9:
        return -y + z;
    case 10:
        return y - z;
    default:
        return -y - z;
    }
}

class Perlin3Sampler {
  public:
    explicit Perlin3Sampler(std::uint64_t seed) : seedStep(hashSeedStep(seed)) {}

    float sample(float x, float y, float z) const {
        const float fx = std::floor(x);
        const float fy = std::floor(y);
        const float fz = std::floor(z);
        const int ix = static_cast<int>(fx);
        const int iy = static_cast<int>(fy);
        const int iz = static_cast<int>(fz);
        const float tx = x - fx;
        const float ty = y - fy;
        const float tz = z - fz;
        const float u = fade(tx);
        const float v = fade(ty);
        const float w = fade(tz);
        const std::uint32_t atX[2] = {hashXStep(seedStep, ix), hashXStep(seedStep, ix + 1)};
        const std::uint32_t atXY[2][2] = {{hashYStep(atX[0], iy), hashYStep(atX[0], iy + 1)},
                                          {hashYStep(atX[1], iy), hashYStep(atX[1], iy + 1)}};
        const auto corner = [&](int dx, int dy, int dz) {
            return grad3(hashZStep(atXY[dx][dy], iz + dz), tx - static_cast<float>(dx),
                         ty - static_cast<float>(dy), tz - static_cast<float>(dz));
        };
        const float x00 = lerp(corner(0, 0, 0), corner(1, 0, 0), u);
        const float x10 = lerp(corner(0, 1, 0), corner(1, 1, 0), u);
        const float x01 = lerp(corner(0, 0, 1), corner(1, 0, 1), u);
        const float x11 = lerp(corner(0, 1, 1), corner(1, 1, 1), u);
        return lerp(lerp(x00, x10, v), lerp(x01, x11, v), w);
    }

  private:
    std::uint32_t seedStep;
};

class Perlin3VerticalSampler {
  public:
    Perlin3VerticalSampler(std::uint64_t seed, float x, float z) : seedStep(hashSeedStep(seed)) {
        const float fx = std::floor(x);
        const float fz = std::floor(z);
        ix = static_cast<int>(fx);
        iz = static_cast<int>(fz);
        tx = x - fx;
        tz = z - fz;
        fadeX = fade(tx);
        fadeZ = fade(tz);
        atX[0] = hashXStep(seedStep, ix);
        atX[1] = hashXStep(seedStep, ix + 1);
    }

    float sample(float y) {
        const float fy = std::floor(y);
        const int iy = static_cast<int>(fy);
        const float ty = y - fy;
        const float fadeY = fade(ty);
        const CornerHashes& hashes = planeFor(iy);
        const auto corner = [&](int dx, int dy, int dz) {
            return grad3(hashes[dx][dy][dz], tx - static_cast<float>(dx),
                         ty - static_cast<float>(dy), tz - static_cast<float>(dz));
        };
        const float x00 = lerp(corner(0, 0, 0), corner(1, 0, 0), fadeX);
        const float x10 = lerp(corner(0, 1, 0), corner(1, 1, 0), fadeX);
        const float x01 = lerp(corner(0, 0, 1), corner(1, 0, 1), fadeX);
        const float x11 = lerp(corner(0, 1, 1), corner(1, 1, 1), fadeX);
        return lerp(lerp(x00, x10, fadeY), lerp(x01, x11, fadeY), fadeZ);
    }

  private:
    using CornerHashes = std::uint32_t[2][2][2];
    struct CachedPlane {
        bool valid{false};
        int y{0};
        CornerHashes hashes{};
    };

    std::uint32_t seedStep;
    std::uint32_t atX[2]{};
    int ix{0};
    int iz{0};
    float tx{0.0f};
    float tz{0.0f};
    float fadeX{0.0f};
    float fadeZ{0.0f};
    std::array<CachedPlane, 4> planes{};
    std::size_t nextPlane{0};

    const CornerHashes& planeFor(int y) {
        for (const CachedPlane& plane : planes) {
            if (plane.valid && plane.y == y)
                return plane.hashes;
        }

        CachedPlane& plane = planes[nextPlane];
        nextPlane = (nextPlane + 1) % planes.size();
        plane.valid = true;
        plane.y = y;
        for (int dx = 0; dx < 2; ++dx) {
            for (int dy = 0; dy < 2; ++dy) {
                const std::uint32_t atXY = hashYStep(atX[dx], y + dy);
                for (int dz = 0; dz < 2; ++dz) {
                    plane.hashes[dx][dy][dz] = hashZStep(atXY, iz + dz);
                }
            }
        }
        return plane.hashes;
    }
};

constexpr std::uint64_t OctaveStride = 0x632be59bd9b4e019ULL;

// Fractal Brownian motion: several octaves of perlin2, normalised to ~[-1, 1].
float fbm2(std::uint64_t seed, float x, float z, int octaves = 2) { // FBM2_DEFAULT
    float sum = 0.0f;
    float amplitude = 1.0f;
    float norm = 0.0f;
    float frequency = 1.0f;
    for (int i = 0; i < octaves; ++i) {
        sum += perlin2(seed + static_cast<std::uint64_t>(i) * OctaveStride, x * frequency,
                       z * frequency) *
               amplitude;
        norm += amplitude;
        amplitude *= 0.5f;
        frequency *= 2.0f;
    }
    return sum / norm;
}

// Ridged noise in [0, 1]: sharp crests where the underlying noise crosses zero.
float ridged2(std::uint64_t seed, float x, float z, int octaves) {
    float sum = 0.0f;
    float amplitude = 0.5f;
    float norm = 0.0f;
    float frequency = 1.0f;
    for (int i = 0; i < octaves; ++i) {
        float n = 1.0f - std::abs(perlin2(seed + static_cast<std::uint64_t>(i) * OctaveStride,
                                          x * frequency, z * frequency));
        n *= n;
        sum += n * amplitude;
        norm += amplitude;
        amplitude *= 0.5f;
        frequency *= 2.0f;
    }
    return std::clamp(sum / norm, 0.0f, 1.0f);
}

// ----- terrain columns ------------------------------------------------------

// PEAKS_V2: the terrain is cut at 62 blocks (TerrainTop - 2). Instead of a hard cut that makes
// flat tops, bend the height smoothly towards that limit above a knee at 50.
float peakSoftCap(float height) {
    constexpr float Knee = 50.0f;
    constexpr float Limit = 61.5f;
    if (height <= Knee)
        return height;
    return Knee + (Limit - Knee) * std::tanh((height - Knee) / (Limit - Knee));
}

// Height, biome and surface block of one column. Biomes are blended through
// smooth weights, so the height never jumps at a biome border.
Column sampleColumn(std::uint64_t seed, int worldX, int worldZ, std::uint32_t generatorVersion) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);

    // TERRAIN_SHAPE: terrain fields are sampled at warped coordinates (organic
    // shapes); biome fields below keep the plain ones so biome centres stay put.
    constexpr float WarpStrength = 22.0f; // blocks; 0 turns the warp off
    const float tx = x + perlin2(fieldSeed(seed, 95), x / 120.0f, z / 120.0f) * WarpStrength;
    const float tz = z + perlin2(fieldSeed(seed, 96), x / 120.0f, z / 120.0f) * WarpStrength;
    // 0.45 = calm flat land, 1.4 = clearly hilly land, changing over ~200 blocks.
    const float rough =
        0.45f +
        0.95f * smoothStep(-0.35f, 0.45f, fbm2(fieldSeed(seed, 97), x / 210.0f, z / 210.0f, 2));
    const float continental = fbm2(fieldSeed(seed, 1), tx / 260.0f, tz / 260.0f, 3);
    const float hills = fbm2(fieldSeed(seed, 2), tx / 64.0f, tz / 64.0f, 3);
    const float detail = perlin2(fieldSeed(seed, 3), tx / 14.0f, tz / 14.0f);
    const float mountainField = fbm2(fieldSeed(seed, 4), x / 320.0f, z / 320.0f, 3);
    const float ridge = ridged2(fieldSeed(seed, 5), tx / 85.0f, tz / 85.0f, 3);
    const float temperature = fbm2(fieldSeed(seed, 6), x / 420.0f, z / 420.0f, 3);
    const float moisture = fbm2(fieldSeed(seed, 7), x / 300.0f, z / 300.0f, 3);
    const float regionalVariation = generatorVersion >= WorldSave::ClimateBiomeGeneratorVersion
                                        ? fbm2(fieldSeed(seed, 156), x / 165.0f, z / 165.0f, 3)
                                        : 0.0f;
    // Small high-frequency offset so biome borders are ragged instead of smooth curves.
    const float jitter = perlin2(fieldSeed(seed, 8), x / 9.0f, z / 9.0f) * 0.035f;
    // BIOME_BLEND: the decision threshold wobbles (patches of 6 and 2 blocks), so a
    // border becomes a ragged mix of both biomes instead of one straight line.
    constexpr float BlendStrength = 0.38f; // bigger = wider, patchier borders
    const float dither = (perlin2(fieldSeed(seed, 80), x / 6.0f, z / 6.0f) * 0.65f +
                          perlin2(fieldSeed(seed, 81), x / 2.2f, z / 2.2f) * 0.35f) *
                         BlendStrength;
    const float cut = 0.5f + dither;

    const float mountainWeight = smoothStep(0.10f, 0.34f, mountainField + jitter * 0.5f);
    const float desertWeight = (1.0f - mountainWeight) *
                               smoothStep(-0.04f, 0.20f, temperature + jitter) *
                               smoothStep(0.04f, -0.20f, moisture + jitter);
    // Jungle: hot AND wet. It takes over from forest where both are high.
    const float jungleWeight = (1.0f - mountainWeight) * (1.0f - desertWeight) *
                               smoothStep(0.0f, 0.18f, temperature + jitter) *
                               smoothStep(0.02f, 0.26f, moisture + jitter);
    // Savanna: hot but not dry enough for desert and not wet enough for jungle.
    const float savannaWeight = (1.0f - mountainWeight) * (1.0f - desertWeight) *
                                (1.0f - jungleWeight) *
                                smoothStep(0.02f, 0.20f, temperature + jitter) *
                                smoothStep(0.20f, 0.02f, moisture + jitter);
    const float forestWeight = (1.0f - mountainWeight) * (1.0f - desertWeight) *
                               (1.0f - jungleWeight) * (1.0f - savannaWeight) *
                               smoothStep(0.0f, 0.2f, moisture);

    // Generator version 8: cold biomes (the so far unused negative side of the
    // temperature field) and sub-variants of desert, forest and plains.
    const bool expanded = generatorVersion >= WorldSave::BiomeExpansionGeneratorVersion;
    float coldWeight = 0.0f;
    float badlandsWeight = 0.0f;
    float birchNoise = 0.0f;
    float cherryNoise = 0.0f;
    // BIOME_EXPANSION_V9
    const bool grouped = generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion;
    float oldGrowthNoise = 0.0f;
    float flowerForestNoise = 0.0f;
    float meadowNoise = 0.0f;
    if (expanded) {
        coldWeight = (1.0f - mountainWeight) * smoothStep(0.02f, -0.22f, temperature + jitter);
        badlandsWeight =
            desertWeight *
            smoothStep(0.04f, 0.16f, fbm2(fieldSeed(seed, 61), x / 190.0f, z / 190.0f, 2) + jitter);
        birchNoise = fbm2(fieldSeed(seed, 62), x / 170.0f, z / 170.0f, 2) + jitter;
        cherryNoise = fbm2(fieldSeed(seed, 63), x / 150.0f, z / 150.0f, 2) + jitter;
    }
    if (grouped) {
        oldGrowthNoise = fbm2(fieldSeed(seed, 70), x / 130.0f, z / 130.0f, 2) + jitter;
        flowerForestNoise = fbm2(fieldSeed(seed, 71), x / 140.0f, z / 140.0f, 2) + jitter;
        meadowNoise = fbm2(fieldSeed(seed, 72), x / 180.0f, z / 180.0f, 2) + jitter;
    }

    const float plains =
        22.0f + continental * 14.0f + hills * 12.0f * rough + detail * 1.4f * rough;
    const float mountain =
        30.0f + continental * 10.0f + ridge * 28.0f + hills * 6.0f + detail * 2.0f;
    float height = lerp(plains, mountain, mountainWeight);
    // Savanna: wide, nearly flat plains with only a gentle swell.
    // SAVANNA_TERRAIN: plateaus (flat, raised, rocky cliffs with some ramps) and
    // windswept hills inside the savanna. Tune the constants below.
    float plateauWeight = 0.0f;
    float plateauRamp = 0.0f; // 0 = cliff edge, 1 = gentle ramp
    float windsweptWeight = 0.0f;
    float savannaHeight = 21.0f + continental * 10.0f + hills * 4.0f + detail * 0.8f;
    if (generatorVersion >= WorldSave::SavannaTerrainGeneratorVersion && savannaWeight > 0.01f) {
        constexpr float PlateauRise = 11.0f;      // blocks above the plain
        constexpr float PlateauThreshold = 0.22f; // higher = fewer, smaller plateaus
        constexpr float CliffWidth = 3.0f;        // blocks an edge takes: steep cliff
        constexpr float RampWidth = 16.0f;        // blocks an edge takes: gentle ramp
        constexpr float WindsweptRelief = 14.0f;  // extra ridge height
        const auto plateauNoise = [&](float px, float pz) {
            return fbm2(fieldSeed(seed, 132), px / 240.0f, pz / 240.0f, 2);
        };
        // Distance to the plateau edge in blocks (noise value divided by its slope),
        // so every cliff has the same steepness however flat the noise is there.
        constexpr float SlopeStep = 3.0f;
        const float plateauField = plateauNoise(x, z);
        const float slopeX =
            (plateauNoise(x + SlopeStep, z) - plateauNoise(x - SlopeStep, z)) / (2.0f * SlopeStep);
        const float slopeZ =
            (plateauNoise(x, z + SlopeStep) - plateauNoise(x, z - SlopeStep)) / (2.0f * SlopeStep);
        const float noiseSlope = std::max(std::sqrt(slopeX * slopeX + slopeZ * slopeZ), 0.0015f);
        const float edgeDistance = (plateauField + jitter - PlateauThreshold) / noiseSlope;
        // Some stretches of every plateau edge are ramps, so it can be climbed.
        plateauRamp = smoothStep(0.05f, 0.35f, fbm2(fieldSeed(seed, 137), x / 90.0f, z / 90.0f, 2));
        const float edgeWidth = lerp(CliffWidth, RampWidth, plateauRamp);
        plateauWeight = smoothStep(-edgeWidth, edgeWidth, edgeDistance);
        const float windsweptField = fbm2(fieldSeed(seed, 133), x / 200.0f, z / 200.0f, 2) + jitter;
        windsweptWeight = (1.0f - plateauWeight) * smoothStep(0.18f, 0.30f, windsweptField);
        const float plateauTop =
            21.0f + continental * 10.0f + PlateauRise + detail * 0.6f + hills * 1.5f;
        savannaHeight = lerp(savannaHeight, plateauTop, plateauWeight);
        savannaHeight += windsweptWeight * (4.0f + ridge * WindsweptRelief + hills * 5.0f);
    }
    height = lerp(height, savannaHeight, savannaWeight);
    if (expanded) {
        // Cold lowlands: flat tundra, hillier taiga where it is wetter.
        const float coldHills = 4.0f + 5.0f * smoothStep(0.0f, 0.2f, moisture);
        const float coldHeight = 22.0f + continental * 11.0f + hills * coldHills + detail * 1.5f;
        height = lerp(height, coldHeight, coldWeight);
    }

    // Desert: long dune crests (stretched, rotated noise) plus rare rock outcrops.
    float outcrop = 0.0f;
    if (desertWeight > 0.0f) {
        const float across = (x * 0.82f + z * 0.57f) / 22.0f;
        const float along = (z * 0.82f - x * 0.57f) / 70.0f;
        const float crest = 1.0f - std::abs(perlin2(fieldSeed(seed, 41), across, along));
        const float dunes = 17.0f + continental * 5.0f + crest * crest * 10.0f + detail * 1.2f;
        height = lerp(height, dunes, desertWeight);

        const float rockNoise = fbm2(fieldSeed(seed, 42), x / 17.0f, z / 17.0f, 2);
        const float rockHeight =
            9.0f + 6.0f * (perlin2(fieldSeed(seed, 43), x / 90.0f, z / 90.0f) * 0.5f + 0.5f);
        outcrop =
            smoothStep(0.30f, 0.36f, rockNoise) * rockHeight * smoothStep(0.6f, 0.9f, desertWeight);
        if (expanded)
            outcrop *= 1.0f - badlandsWeight;
        height += outcrop;
        if (expanded && badlandsWeight > 0.0f) {
            // Mesas: broad terraces with short cliffs between the steps.
            const float terraceNoise = std::clamp(
                fbm2(fieldSeed(seed, 64), x / 55.0f, z / 55.0f, 3) * 0.9f + 0.5f, 0.0f, 0.999f);
            const float scaled = terraceNoise * 4.0f;
            const float step = std::floor(scaled);
            const float mesa =
                22.0f + continental * 4.0f + (step + smoothStep(0.82f, 1.0f, scaled - step)) * 5.0f;
            height = lerp(height, mesa, badlandsWeight);
        }
    }
    height += hills * 3.0f * forestWeight;
    height += (hills * 4.0f + 2.0f) * jungleWeight; // livelier, slightly raised ground

    // Soft ceiling instead of a hard clamp, so peaks round off rather than going flat.
    constexpr float CapStart = 50.0f;
    constexpr float CapMax = static_cast<float>(TerrainTop - 2);
    if (height > CapStart) {
        height =
            CapStart + (CapMax - CapStart) * std::tanh((height - CapStart) / (CapMax - CapStart));
    }

    // OCEANS (generator version): wide seas with beaches, a shallow shelf, deep basins and
    // a few islands. All the numbers are constants below, so they are easy to tune.
    float oceanWeight = 0.0f;          // 0 = land, 1 = open sea
    float oceanDepth = 0.0f;           // 0 = shallow shelf, 1 = deepest basin
    float mushroomIslandWeight = 0.0f; // MUSHROOM_FIELDS: 0 = not a mushroom island
    if (generatorVersion >= WorldSave::OceanGeneratorVersion) {
        constexpr float OceanScale = 340.0f; // blocks; bigger = larger seas
        constexpr float OceanStart =
            0.14f;                         // noise value where the coast begins (higher = less sea)
        constexpr float OceanFull = 0.32f; // noise value where the sea is fully open
        constexpr float DeepEnd = 0.42f;   // noise value of the deepest basins
        constexpr float ShallowFloor = static_cast<float>(SeaLevel) - 3.0f;
        constexpr float DeepestFloor = static_cast<float>(SeaLevel) - 13.0f;
        constexpr float BeachCeiling = static_cast<float>(SeaLevel) + 3.0f;
        constexpr float SpawnClear = 60.0f; // no sea closer than this to the spawn
        constexpr float SpawnFull = 140.0f; // full sea strength beyond this distance
        const float oceanField = fbm2(fieldSeed(seed, 120), tx / OceanScale, tz / OceanScale, 3);
        const float oceanSpawnDx = x - static_cast<float>(SpawnX);
        const float oceanSpawnDz = z - static_cast<float>(SpawnZ);
        const float spawnFade =
            smoothStep(SpawnClear, SpawnFull,
                       std::sqrt(oceanSpawnDx * oceanSpawnDx + oceanSpawnDz * oceanSpawnDz));
        oceanWeight =
            smoothStep(OceanStart, OceanFull, oceanField) * (1.0f - mountainWeight) * spawnFade;
        oceanDepth = smoothStep(OceanStart, DeepEnd, oceanField);

        // Beach: land next to the sea is pressed down to just above sea level.
        const float coast = smoothStep(0.0f, 0.22f, oceanWeight);
        height = lerp(height, std::min(height, BeachCeiling), coast);

        // Sea floor: shallow near the coast, deep in the middle of the sea.
        float floorHeight = lerp(ShallowFloor, DeepestFloor, oceanDepth) + detail * 1.2f;
        // Islands only rise in the deep parts of a sea.
        const float islandField = fbm2(fieldSeed(seed, 121), tx / 60.0f, tz / 60.0f, 2);
        const float island =
            smoothStep(0.18f, 0.38f, islandField) * smoothStep(0.55f, 0.90f, oceanDepth);
        floorHeight =
            lerp(floorHeight, static_cast<float>(SeaLevel) + 5.0f + detail * 2.0f, island);
        // MUSHROOM_FIELDS: a slow noise (240 blocks) picks WHOLE islands, so an island is
        // either Mushroom Fields or ordinary. Raise PickStart/PickFull for rarer ones.
        if (generatorVersion >= WorldSave::MushroomFieldsGeneratorVersion) {
            constexpr float PickStart = 0.05f;
            constexpr float PickFull = 0.20f;
            mushroomIslandWeight =
                island * smoothStep(PickStart, PickFull,
                                    perlin2(fieldSeed(seed, 256), x / 240.0f, z / 240.0f));
        }
        height = lerp(height, floorHeight, smoothStep(0.15f, 0.75f, oceanWeight));
    }

    // RIVER_SHAPE (generator version 10): rivers run along the zero line of a bent noise
    // field and cut a valley down to the sea level. Width and depth wander along the
    // river between the limits below (all in blocks). They fade out on high ground, in
    // mountains and near the spawn.
    constexpr float RiverMinHalfWidth = 2.0f; // half of the narrowest river
    constexpr float RiverMaxHalfWidth = 9.0f; // half of the widest river
    constexpr float RiverMinDepth = 1.0f;     // water depth in the shallows
    constexpr float RiverMaxDepth = 6.0f;     // water depth in the deepest pools
    constexpr float RiverBankRagged = 1.3f;   // random wobble of the banks
    constexpr float RiverMeander = 44.0f;     // how far the course is bent sideways
    float riverChannel = 0.0f;
    if (generatorVersion >= WorldSave::RiverGeneratorVersion) {
        // The river runs where `course` is zero; the noise is bent by two warps.
        const auto course = [&](float px, float pz) {
            const float bendX =
                perlin2(fieldSeed(seed, 82), px / 90.0f, pz / 90.0f) * RiverMeander +
                perlin2(fieldSeed(seed, 87), px / 31.0f, pz / 31.0f) * 7.0f;
            const float bendZ =
                perlin2(fieldSeed(seed, 83), px / 90.0f, pz / 90.0f) * RiverMeander +
                perlin2(fieldSeed(seed, 88), px / 31.0f, pz / 31.0f) * 7.0f;
            return perlin2(fieldSeed(seed, 84), (px + bendX) / 210.0f, (pz + bendZ) / 210.0f);
        };
        const float line = course(x, z);
        // Noise value -> distance to the river in blocks, using the local slope.
        const float slopeX = (course(x + 2.0f, z) - line) * 0.5f;
        const float slopeZ = (course(x, z + 2.0f) - line) * 0.5f;
        const float slope = std::max(std::sqrt(slopeX * slopeX + slopeZ * slopeZ), 0.0015f);
        const float distance =
            std::max(0.0f, std::abs(line) / slope +
                               perlin2(fieldSeed(seed, 89), x / 6.0f, z / 6.0f) * RiverBankRagged);

        // Width and depth change along the river on a long and a short scale.
        const float widthMix =
            std::clamp(0.5f + 0.75f * perlin2(fieldSeed(seed, 85), x / 120.0f, z / 120.0f) +
                           0.45f * perlin2(fieldSeed(seed, 98), x / 38.0f, z / 38.0f),
                       0.0f, 1.0f);
        const float depthMix =
            std::clamp(0.5f + 0.75f * perlin2(fieldSeed(seed, 99), x / 95.0f, z / 95.0f) +
                           0.45f * perlin2(fieldSeed(seed, 100), x / 29.0f, z / 29.0f),
                       0.0f, 1.0f);
        const float halfWidth = lerp(RiverMinHalfWidth, RiverMaxHalfWidth, widthMix);
        const float depth = lerp(RiverMinDepth, RiverMaxDepth, depthMix);

        const float spawnDx = x - static_cast<float>(SpawnX);
        const float spawnDz = z - static_cast<float>(SpawnZ);
        const float lowland = 1.0f - smoothStep(SeaLevel + 6.0f, SeaLevel + 16.0f, height);
        const float strength =
            smoothStep(18.0f, 48.0f, std::sqrt(spawnDx * spawnDx + spawnDz * spawnDz)) *
            (1.0f - 0.85f * mountainWeight) * lowland;
        const float valley = (1.0f - smoothStep(halfWidth, halfWidth * 3.0f, distance)) * strength;
        riverChannel =
            (1.0f - smoothStep(halfWidth * 0.9f, halfWidth * 1.15f, distance)) * strength;
        // Rounded bed: deepest in the middle, reaching the bank (sea level + 1) at the edge.
        const float across = std::min(distance / halfWidth, 1.0f);
        const float bedHeight = (SeaLevel + 1.0f) - (depth + 1.0f) * (1.0f - across * across);
        height = lerp(height, std::min(height, SeaLevel + 1.0f), valley);
        height = lerp(height, std::min(height, bedHeight), riverChannel);
    }

    Column column{};
    column.river = riverChannel;
    if (generatorVersion >= WorldSave::ClimateBiomeGeneratorVersion) {
        column.biome = selectBiomeForClimate(
            {temperature, moisture, continental, mountainField, regionalVariation},
            generatorVersion >= WorldSave::IceSpikesGeneratorVersion,
            generatorVersion >= WorldSave::GroveGeneratorVersion,
            generatorVersion >= WorldSave::SnowySlopesGeneratorVersion,
            generatorVersion >= WorldSave::FrozenPeaksGeneratorVersion,
            generatorVersion >= WorldSave::JaggedPeaksGeneratorVersion,
            generatorVersion >= WorldSave::WindsweptHillsGeneratorVersion,
            generatorVersion >= WorldSave::PaleGardenGeneratorVersion,
            generatorVersion >= WorldSave::SavannaVariantsGeneratorVersion,
            generatorVersion >= WorldSave::StonyPeaksGeneratorVersion);
        if (generatorVersion >= WorldSave::SavannaVariantsGeneratorVersion) {
            if (column.biome == BiomeType::WindsweptSavanna) {
                const float rugged = std::max(0.0f, mountainField - 0.28f);
                height += static_cast<int>(std::lround(rugged * (9.0f + ridge * 7.0f)));
            } else if (column.biome == BiomeType::SavannaPlateau) {
                const float plateau =
                    std::max(0.0f, perlin2(fieldSeed(seed, 272), x / 95.0f, z / 95.0f));
                height += 5 + static_cast<int>(std::lround(plateau * 5.0f));
            }
        }
        if (generatorVersion >= WorldSave::OldGrowthBirchGeneratorVersion &&
            generatorVersion < WorldSave::ClimateBiomeGeneratorVersion &&
            (column.biome == BiomeType::BirchForest || column.biome == BiomeType::Forest)) {
            const float oldGrowthPatch = fbm2(fieldSeed(seed, 261), x / 230.0f, z / 230.0f);
            if (oldGrowthPatch > 0.30f && moisture > 0.02f && temperature > -0.25f &&
                temperature < 0.20f && mountainWeight < 0.48f) {
                column.biome = BiomeType::OldGrowthBirchForest;
            }
        }
        // WINDSWEPT_VARIANTS: broad patches of Windswept Hills become the Gravelly Hills or
        // the Forest variant. Same terrain; only the label (and so surface and trees) changes.
        if (generatorVersion >= WorldSave::WindsweptVariantsGeneratorVersion &&
            column.biome == BiomeType::WindsweptHills) {
            const float windsweptVariant = fbm2(fieldSeed(seed, 276), x / 170.0f, z / 170.0f);
            if (windsweptVariant > 0.12f) {
                column.biome = BiomeType::WindsweptGravellyHills;
            } else if (windsweptVariant < -0.12f) {
                column.biome = BiomeType::WindsweptForest;
            }
        }
        if (generatorVersion >= WorldSave::FrozenRiverGeneratorVersion && riverChannel > 0.10f &&
            temperature < -0.20f && column.biome != BiomeType::Grove &&
            column.biome != BiomeType::SnowySlopes && column.biome != BiomeType::FrozenPeaks &&
            column.biome != BiomeType::JaggedPeaks && column.biome != BiomeType::StonyPeaks) {
            column.biome = BiomeType::FrozenRiver;
        }
        if (generatorVersion >= WorldSave::DeepFrozenOceanGeneratorVersion && oceanWeight > 0.70f &&
            oceanDepth > 0.78f && height < SeaLevel - 4.0f && temperature < -0.18f &&
            riverChannel < 0.20f) {
            column.biome = BiomeType::DeepFrozenOcean;
            height -= 4.0f + oceanDepth * 3.0f;
        } else if (generatorVersion >= WorldSave::FrozenOceanGeneratorVersion &&
                   oceanWeight > 0.55f && height < SeaLevel - 1.0f && temperature < -0.18f &&
                   riverChannel < 0.20f) {
            column.biome = BiomeType::FrozenOcean;
        }
        if (generatorVersion >= WorldSave::FrozenPeaksGeneratorVersion &&
            column.biome == BiomeType::FrozenPeaks) {
            height = peakSoftCap(std::max(height, 35.0f + continental * 5.0f + ridge * 22.0f +
                                                      hills * 4.0f + detail * 1.5f)); // PEAKS_V2
        }
        if (generatorVersion >= WorldSave::JaggedPeaksGeneratorVersion &&
            column.biome == BiomeType::JaggedPeaks) {
            const float sharpRidge =
                1.0f - std::abs(perlin2(fieldSeed(seed, 159), tx / 34.0f, tz / 34.0f));
            height =
                peakSoftCap(std::max(height, 39.0f + continental * 5.0f + ridge * 25.0f +
                                                 sharpRidge * 11.0f + hills * 5.0f)); // PEAKS_V2
        }
        if (generatorVersion >= WorldSave::StonyPeaksGeneratorVersion &&
            column.biome == BiomeType::StonyPeaks) {
            const float sharpRidge =
                1.0f - std::abs(perlin2(fieldSeed(seed, 274), tx / 31.0f, tz / 31.0f));
            height = peakSoftCap(std::max(height, 39.0f + continental * 5.0f + ridge * 27.0f +
                                                      sharpRidge * 9.0f + hills * 5.0f));
        }
    } else if (mountainWeight > 0.5f) {
        column.biome = BiomeType::Mountains;
    } else if (desertWeight > cut) {
        column.biome = expanded && badlandsWeight > cut ? BiomeType::Badlands : BiomeType::Desert;
    } else if (jungleWeight > cut) {
        column.biome = BiomeType::Jungle;
    } else if (savannaWeight > cut) {
        column.biome = BiomeType::Savanna;
    } else if (expanded && coldWeight > cut) {
        if (moisture + jitter + dither * 0.25f > 0.02f) {
            if (grouped && temperature + jitter < -0.20f) {
                column.biome = BiomeType::SnowyTaiga; // the coldest wet land
            } else if (generatorVersion >= WorldSave::OldGrowthTaigaGeneratorVersion && grouped &&
                       oldGrowthNoise > 0.04f) {
                // Distinct climate pockets for the spruce and pine old-growth variants.
                const float oldGrowthVariant =
                    perlin2(fieldSeed(seed, 263), x / 420.0f, z / 420.0f);
                column.biome = oldGrowthVariant > 0.0f ? BiomeType::OldGrowthTaiga
                                                       : BiomeType::OldGrowthPineTaiga;
            } else {
                column.biome = BiomeType::Taiga;
            }
        } else {
            column.biome = BiomeType::SnowyPlains;
        }
    } else if (grouped && mountainWeight > 0.18f && meadowNoise > -0.15f) {
        column.biome = BiomeType::Meadow; // mountain foothills
    } else if (expanded && cherryNoise > 0.20f && moisture + jitter > 0.0f) {
        column.biome = BiomeType::CherryGrove;
    } else if (moisture + jitter + dither * 0.25f > 0.10f) {
        if (grouped && flowerForestNoise > 0.07f) {
            column.biome = BiomeType::FlowerForest;
        } else {
            column.biome =
                expanded && birchNoise > 0.06f ? BiomeType::BirchForest : BiomeType::Forest;
        }
    } else {
        column.biome = BiomeType::Plains;
    }

    // SWAMP_BIOME: wet, flat lowland right at sea level, pitted with shallow ponds. The weight
    // is a smooth climate function (so the terrain has no cliffs at the border); the biome label
    // is taken from it where it is strong. Rivers, seas, deserts, mountains and the hot or cold
    // biomes keep their own terrain.
    float swampWeight = 0.0f;
    if (generatorVersion >= WorldSave::SwampGeneratorVersion) {
        constexpr float PondCover = 0.10f; // lower = more ponds
        const float swampPatches = fbm2(fieldSeed(seed, 240), x / 150.0f, z / 150.0f, 2) + jitter;
        swampWeight = (1.0f - mountainWeight) * (1.0f - desertWeight) * (1.0f - coldWeight) *
                      (1.0f - jungleWeight) * (1.0f - savannaWeight) * (1.0f - oceanWeight) *
                      smoothStep(0.08f, 0.22f, moisture + jitter) // wet
                      * smoothStep(0.12f, 0.00f, continental)     // low-lying
                      * smoothStep(0.00f, 0.14f, swampPatches);   // only in some regions
        const bool swampable =
            column.biome == BiomeType::Plains || column.biome == BiomeType::Forest ||
            column.biome == BiomeType::FlowerForest || column.biome == BiomeType::BirchForest ||
            column.biome == BiomeType::OldGrowthBirchForest ||
            column.biome == BiomeType::DarkForest;
        if (swampable && swampWeight > cut) {
            const float mangrovePatches = fbm2(fieldSeed(seed, 264), x / 185.0f, z / 185.0f);
            column.biome = generatorVersion >= WorldSave::MangroveSwampGeneratorVersion &&
                                   mangrovePatches > 0.28f
                               ? BiomeType::MangroveSwamp
                               : BiomeType::Swamp;
        }
        float shapeWeight =
            swampWeight * (1.0f - smoothStep(0.02f, 0.20f, riverChannel)); // keep river valleys
        const float mangroveTerrainPatch = fbm2(fieldSeed(seed, 266), x / 70.0f, z / 70.0f, 2);
        if (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion &&
            column.biome == BiomeType::MangroveSwamp) {
            // Mangrove swamps are wetter and flatter, with broad shallow pools and channels.
            shapeWeight =
                std::max(shapeWeight, 0.86f * smoothStep(-0.28f, 0.25f, mangroveTerrainPatch));
        }
        if (shapeWeight > 0.0f) {
            const float pond = smoothStep(PondCover, PondCover + 0.22f,
                                          fbm2(fieldSeed(seed, 241), x / 20.0f, z / 20.0f, 2));
            float swampHeight =
                static_cast<float>(SeaLevel) + 0.8f + hills * 1.0f + detail * 0.5f - pond * 3.0f;
            if (generatorVersion >= WorldSave::SwampExpansionGeneratorVersion) {
                const float shallowPond =
                    smoothStep(0.08f, 0.38f, fbm2(fieldSeed(seed, 251), x / 11.0f, z / 11.0f, 2));
                const float hummocks = fbm2(fieldSeed(seed, 252), x / 17.0f, z / 17.0f, 2);
                swampHeight += hummocks * 1.0f - shallowPond * 1.1f;
            }
            if (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion &&
                column.biome == BiomeType::MangroveSwamp) {
                const float channels =
                    smoothStep(-0.18f, 0.40f, fbm2(fieldSeed(seed, 267), x / 24.0f, z / 24.0f, 2));
                swampHeight = static_cast<float>(SeaLevel) + 0.15f + hills * 0.20f +
                              detail * 0.12f - channels * (2.2f + 0.6f * mangroveTerrainPatch);
            }
            height = lerp(height, swampHeight, shapeWeight);
        }
    }

    // ICE_FLAT: vanilla Ice Spikes is nearly flat; take the hills and the 1-block detail noise
    // of the cold lowlands out of the height (rivers and lakes stay).
    if (expanded && coldWeight > 0.0f) {
        float flatten = 0.0f;
        if (generatorVersion >= WorldSave::IceSpikesGeneratorVersion &&
            column.biome == BiomeType::IceSpikes) {
            flatten = 0.85f;
        } else if (generatorVersion >= WorldSave::FrozenWaterGeneratorVersion &&
                   column.biome == BiomeType::SnowyPlains) {
            flatten = 0.5f;
        }
        if (flatten > 0.0f) {
            const float coldHillsHere = 4.0f + 5.0f * smoothStep(0.0f, 0.2f, moisture);
            height -= flatten * coldWeight * (hills * coldHillsHere + detail * 1.5f);
        }
    }
    column.height = std::clamp(static_cast<int>(std::lround(height)), 4, TerrainTop - 2) + Depth;
    const float surfaceHeight = static_cast<float>(column.height - Depth);
    if (generatorVersion >= WorldSave::FrozenPeaksGeneratorVersion &&
        column.biome == BiomeType::FrozenPeaks) {
        const float peakPatch = perlin2(fieldSeed(seed, 158), x / 7.5f, z / 7.5f);
        column.top = peakPatch > 0.42f && surfaceHeight > 43.0f
                         ? Block::Stone
                         : (peakPatch < -0.48f ? Block::Ice : Block::Snow);
    } else if (generatorVersion >= WorldSave::JaggedPeaksGeneratorVersion &&
               column.biome == BiomeType::JaggedPeaks) {
        const float exposedRock = perlin2(fieldSeed(seed, 160), x / 8.0f, z / 8.0f);
        // PEAKS_V2: snow at the foot, bare rock on the faces, snow on the summits
        const float snowLine = 52.0f + exposedRock * 4.0f;
        column.top =
            (surfaceHeight < 38.0f || surfaceHeight > snowLine) ? Block::Snow : Block::Stone;
    } else if (generatorVersion >= WorldSave::StonyPeaksGeneratorVersion &&
               column.biome == BiomeType::StonyPeaks) {
        const float calciteBand =
            perlin2(fieldSeed(seed, 275), x / 8.0f, z / 8.0f) + (surfaceHeight - 40.0f) / 55.0f;
        column.top = calciteBand > 0.48f ? Block::Calcite : Block::Stone;
    } else if (generatorVersion >= WorldSave::FrozenRiverGeneratorVersion &&
               column.biome == BiomeType::FrozenRiver) {
        column.top = Block::SnowyGrass;
    } else if (expanded && column.biome == BiomeType::Mountains &&
               surfaceHeight > 46.0f + jitter * 60.0f) {
        column.top = Block::Snow; // snow cap
    } else if (expanded && column.biome == BiomeType::Mountains &&
               surfaceHeight > 38.0f + jitter * 80.0f &&
               perlin2(fieldSeed(seed, 65), x / 9.0f, z / 9.0f) > 0.35f) {
        column.top = Block::Gravel; // loose gravel among the bare rock
    } else if (generatorVersion >= WorldSave::WindsweptHillsGeneratorVersion &&
               (column.biome == BiomeType::WindsweptHills ||
                column.biome == BiomeType::WindsweptGravellyHills || // WINDSWEPT_VARIANTS
                column.biome == BiomeType::WindsweptForest)) {
        // WINDSWEPT_HILLS: grass with gravel and bare stone, rockier the higher it is.
        // WINDSWEPT_VARIANTS: Gravelly Hills are mostly gravel and rock, the Forest mostly grass.
        const float variantRockBias = column.biome == BiomeType::WindsweptGravellyHills ? 0.50f
                                      : column.biome == BiomeType::WindsweptForest      ? -0.30f
                                                                                        : 0.0f;
        const float rockiness = perlin2(fieldSeed(seed, 260), x / 9.0f, z / 9.0f) +
                                (surfaceHeight - 38.0f) / 30.0f + variantRockBias;
        column.top =
            rockiness > 0.62f ? Block::Stone : (rockiness > 0.38f ? Block::Gravel : Block::Grass);
    } else if (expanded && column.biome == BiomeType::Badlands) {
        column.top = perlin2(fieldSeed(seed, 66), x / 8.0f, z / 8.0f) > 0.18f ? Block::Terracotta
                                                                              : Block::RedSand;
    } else if (generatorVersion >= WorldSave::SnowySlopesGeneratorVersion &&
               column.biome == BiomeType::SnowySlopes) {
        const float exposedRock = perlin2(fieldSeed(seed, 157), x / 11.0f, z / 11.0f);
        const bool lowerSlope = surfaceHeight < 40.0f;
        column.top = lowerSlope && exposedRock < -0.55f
                         ? Block::SnowyGrass
                         : (exposedRock > 0.34f ? Block::Stone : Block::Snow);
    } else if (generatorVersion >= WorldSave::GroveGeneratorVersion &&
               column.biome == BiomeType::Grove) {
        column.top = Block::SnowyGrass;
    } else if (generatorVersion >= WorldSave::IceSpikesGeneratorVersion &&
               column.biome == BiomeType::IceSpikes) {
        column.top = Block::Snow;
    } else if (generatorVersion >= WorldSave::FrozenWaterGeneratorVersion &&
               column.biome == BiomeType::SnowyPlains) {
        column.top = Block::SnowyGrass;
    } else if (expanded && column.biome == BiomeType::SnowyPlains) {
        column.top = Block::SnowyGrass; // SNOW_LOOK: uniform snow cover, no full snow blocks
    } else if (grouped && column.biome == BiomeType::SnowyTaiga) {
        column.top = Block::SnowyGrass; // SNOW_LOOK
    } else if (grouped && (column.biome == BiomeType::OldGrowthTaiga ||
                           column.biome == BiomeType::OldGrowthPineTaiga)) {
        const float patch = perlin2(fieldSeed(seed, 68), x / 8.0f, z / 8.0f);
        column.top =
            patch > -0.25f ? Block::Podzol : (patch < -0.60f ? Block::CoarseDirt : Block::Grass);
    } else if (expanded && column.biome == BiomeType::Taiga) {
        const float patch = perlin2(fieldSeed(seed, 68), x / 8.0f, z / 8.0f);
        column.top =
            patch > 0.30f ? Block::Podzol : (patch < -0.55f ? Block::CoarseDirt : Block::Grass);
    } else if (column.biome == BiomeType::PaleGarden &&
               generatorVersion >= WorldSave::PaleGardenGeneratorVersion) {
        // PALE_GARDEN: grass with blotches of pale moss
        const float patch = perlin2(fieldSeed(seed, 290), x / 9.0f, z / 9.0f);
        column.top = patch > 0.12f ? Block::PaleMossBlock : Block::Grass;
    } else if (column.biome == BiomeType::Desert) {
        column.top = outcrop > 1.5f ? Block::Stone : Block::Sand;
    } else if (column.biome == BiomeType::Mountains &&
               static_cast<float>(column.height - Depth) > 38.0f + jitter * 80.0f) {
        column.top = Block::Stone; // bare rock above the tree line
    } else if (column.biome == BiomeType::SavannaPlateau &&
               generatorVersion >= WorldSave::SavannaVariantsGeneratorVersion &&
               plateauWeight > 0.72f && plateauRamp < 0.28f) {
        // SAVANNA_VARIANTS: expose stone around the edge of the raised plateau.
        column.top = perlin2(fieldSeed(seed, 273), x / 7.0f, z / 7.0f) > 0.0f ? Block::Stone
                                                                              : Block::CoarseDirt;
    } else if ((column.biome == BiomeType::Savanna ||
                column.biome == BiomeType::WindsweptSavanna) &&
               generatorVersion >= WorldSave::SavannaTerrainGeneratorVersion &&
               plateauWeight > 0.04f && plateauWeight < 0.96f && plateauRamp < 0.5f) {
        // SAVANNA_TERRAIN: rocky cliff band around a plateau (ramps stay grassy)
        column.top = perlin2(fieldSeed(seed, 135), x / 6.0f, z / 6.0f) > -0.15f ? Block::Stone
                                                                                : Block::CoarseDirt;
    } else if ((column.biome == BiomeType::Savanna ||
                column.biome == BiomeType::WindsweptSavanna) &&
               generatorVersion >= WorldSave::SavannaTerrainGeneratorVersion &&
               windsweptWeight > 0.25f) {
        // SAVANNA_TERRAIN: stone and coarse dirt patches on windswept hills
        const float patch = perlin2(fieldSeed(seed, 136), x / 9.0f, z / 9.0f);
        column.top =
            patch > 0.30f ? Block::Stone : (patch < -0.40f ? Block::CoarseDirt : Block::Grass);
    } else if ((column.biome == BiomeType::Savanna || column.biome == BiomeType::WindsweptSavanna ||
                column.biome == BiomeType::SavannaPlateau) &&
               perlin2(fieldSeed(seed, 51), x / 11.0f, z / 11.0f) > 0.3f) {
        // SAVANNA_COARSE_DIRT: vanilla savannas have coarse dirt patches. Older worlds keep
        // their dirt (which was drawn as a dirt path).
        column.top = generatorVersion >= WorldSave::SavannaCoarseDirtGeneratorVersion
                         ? Block::CoarseDirt
                         : Block::Dirt;
    } else {
        column.top = Block::Grass;
    }
    bool shoreSand = false; // SHORE_BIOMES: sand placed by the beach rule below
    // OCEANS: sand beaches around the sea, sand and gravel on its floor.
    if (generatorVersion >= WorldSave::OceanGeneratorVersion && oceanWeight > 0.0f) {
        const float shoreY = static_cast<float>(column.height - Depth);
        const bool softGround =
            column.top == Block::Grass || column.top == Block::Dirt ||
            column.top == Block::SnowyGrass || column.top == Block::Podzol ||
            column.top == Block::CoarseDirt || column.top == Block::PaleMossBlock // PALE_GARDEN
            || (column.top == Block::Snow && column.biome != BiomeType::Mountains);
        if (softGround && shoreY <= static_cast<float>(SeaLevel) + 2.0f) {
            column.top = Block::Sand;
            shoreSand = true;
        }
        if (oceanWeight > 0.35f && shoreY < static_cast<float>(SeaLevel) - 1.0f) {
            // Deeper water has more gravel.
            column.top =
                perlin2(fieldSeed(seed, 122), x / 9.0f, z / 9.0f) > 0.35f - 0.9f * oceanDepth
                    ? Block::Gravel
                    : Block::Sand;
        }
    }
    // RIVERS: sand and gravel patches on the river bed.
    if (riverChannel > 0.30f && column.height - Depth < SeaLevel) {
        column.top =
            perlin2(fieldSeed(seed, 86), x / 5.0f, z / 5.0f) > 0.05f ? Block::Gravel : Block::Sand;
    }
    // SWAMP_BIOME: ponds are lined with dirt (clay patches come from the sea-floor pass).
    if (generatorVersion >= WorldSave::SwampGeneratorVersion &&
        (column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp)) {
        const float surfaceY = static_cast<float>(column.height - Depth);
        if (surfaceY < static_cast<float>(SeaLevel) + 0.5f) {
            column.top = Block::Dirt;
        }
        if (generatorVersion >= WorldSave::SwampExpansionGeneratorVersion &&
            surfaceY > static_cast<float>(SeaLevel) - 0.5f &&
            surfaceY < static_cast<float>(SeaLevel) + 2.5f &&
            perlin2(fieldSeed(seed, 254), x / 8.0f, z / 8.0f) > 0.28f) {
            column.top = Block::CoarseDirt;
        }
        if (generatorVersion >= WorldSave::MudGeneratorVersion &&
            surfaceY >= static_cast<float>(SeaLevel) - 0.5f &&
            surfaceY < static_cast<float>(SeaLevel) + 2.5f &&
            perlin2(fieldSeed(seed, 255), x / 7.0f, z / 7.0f) > 0.18f) {
            column.top = Block::MudBlock;
        }
        if (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion &&
            column.biome == BiomeType::MangroveSwamp &&
            surfaceY >= static_cast<float>(SeaLevel) - 2.0f &&
            surfaceY < static_cast<float>(SeaLevel) + 1.8f) {
            const float mudPatch = fbm2(fieldSeed(seed, 268), x / 15.0f, z / 15.0f, 2);
            if (mudPatch > -0.10f)
                column.top = Block::MudBlock;
            else if (mudPatch > -0.35f)
                column.top = Block::Dirt;
        }
    }
    // SPARSE_JUNGLE: the drier, more open parts of a jungle. Only the label changes (terrain and
    // surface stay), the tree profile of the new biome has about a third of the trees.
    if (generatorVersion >= WorldSave::SparseJungleGeneratorVersion &&
        column.biome == BiomeType::Jungle) {
        const float openness =
            0.7f * fbm2(fieldSeed(seed, 253), x / 130.0f, z / 130.0f, 2) + (0.30f - moisture);
        if (openness > 0.05f)
            column.biome = BiomeType::SparseJungle;
    }
    // BAMBOO_JUNGLE: patches of a jungle where bamboo grows thickly. Only the label changes.
    if (generatorVersion >= WorldSave::BambooJungleGeneratorVersion &&
        (column.biome == BiomeType::Jungle || column.biome == BiomeType::SparseJungle) &&
        fbm2(fieldSeed(seed, 310), x / 85.0f, z / 85.0f, 2) > 0.10f) {
        column.biome = BiomeType::BambooJungle;
    }
    // SHORE_BIOMES: beaches, ordinary rivers and open oceans get their own biome. This only
    // relabels the column AFTER its height and surface block are decided, so the terrain stays
    // as it was (only the tints, plants, trees and mob rules follow the new biome).
    if (generatorVersion >= WorldSave::ShoreBiomesGeneratorVersion &&
        generatorVersion >= WorldSave::OceanGeneratorVersion) {
        const float surfaceY = static_cast<float>(column.height - Depth);
        const bool frozenWater = column.biome == BiomeType::FrozenRiver ||
                                 column.biome == BiomeType::FrozenOcean ||
                                 column.biome == BiomeType::DeepFrozenOcean;
        const bool alpine =
            column.biome == BiomeType::Grove || column.biome == BiomeType::SnowySlopes ||
            column.biome == BiomeType::FrozenPeaks || column.biome == BiomeType::JaggedPeaks;
        if (!frozenWater && !alpine) {
            if (oceanWeight > 0.55f && surfaceY < static_cast<float>(SeaLevel) - 1.0f &&
                riverChannel < 0.20f) {
                // Open sea: the temperature picks the ocean kind, depth picks deep/shallow.
                const bool deep = oceanWeight > 0.70f && oceanDepth > 0.78f &&
                                  surfaceY < static_cast<float>(SeaLevel) - 4.0f;
                if (temperature < -0.08f) {
                    column.biome = deep ? BiomeType::DeepColdOcean : BiomeType::ColdOcean;
                } else if (temperature < 0.05f) {
                    column.biome = deep ? BiomeType::DeepOcean : BiomeType::Ocean;
                } else if (temperature < 0.15f) {
                    column.biome = deep ? BiomeType::DeepLukewarmOcean : BiomeType::LukewarmOcean;
                } else {
                    // Vanilla has no deep warm ocean.
                    column.biome = deep ? BiomeType::DeepLukewarmOcean : BiomeType::WarmOcean;
                }
            } else if (riverChannel > 0.10f) {
                column.biome = BiomeType::River;
            } else if (shoreSand && column.top == Block::Sand &&
                       surfaceY >= static_cast<float>(SeaLevel) - 1.0f) {
                if (column.biome == BiomeType::Mountains ||
                    column.biome == BiomeType::WindsweptHills ||         // WINDSWEPT_HILLS
                    column.biome == BiomeType::WindsweptGravellyHills || // WINDSWEPT_VARIANTS
                    column.biome == BiomeType::WindsweptForest) {
                    column.biome = BiomeType::StonyShore;
                    column.top = perlin2(fieldSeed(seed, 230), x / 7.0f, z / 7.0f) > -0.25f
                                     ? Block::Stone
                                     : Block::Gravel;
                } else if (temperature < -0.18f) {
                    column.biome = BiomeType::SnowyBeach;
                } else {
                    column.biome = BiomeType::Beach;
                }
            }
        }
    }
    // MUSHROOM_FIELDS: the island picked above becomes a Mushroom Fields biome. Only the
    // label and the surface block change; the island keeps its own shape and its sand
    // beach ring at sea level.
    if (generatorVersion >= WorldSave::MushroomFieldsGeneratorVersion &&
        mushroomIslandWeight > 0.5f) {
        column.biome = BiomeType::MushroomFields;
        if (static_cast<float>(column.height - Depth) >= static_cast<float>(SeaLevel) + 1.5f) {
            column.top = Block::Mycelium;
        }
    }
    // SUNFLOWER_PLAINS: patches of ordinary Plains become Sunflower Plains. Done last, so
    // swamps, beaches, rivers and seas have already claimed their columns; the terrain and
    // the grass surface stay exactly those of Plains.
    if (generatorVersion >= WorldSave::SunflowerPlainsGeneratorVersion &&
        column.biome == BiomeType::Plains) {
        constexpr float SunflowerPatchScale = 300.0f;    // blocks across one patch region
        constexpr float SunflowerPatchThreshold = 0.15f; // higher = rarer (0.15 = ~26% of Plains)
        if (fbm2(fieldSeed(seed, 270), x / SunflowerPatchScale, z / SunflowerPatchScale) >
            SunflowerPatchThreshold) {
            column.biome = BiomeType::SunflowerPlains;
        }
    }
    // ERODED_BADLANDS: patches of ordinary Badlands become Eroded Badlands, with tall thin
    // pillars. Done last, so swamps, beaches, rivers and seas have already claimed their columns.
    // The colour bands come from badlandsBand(y), so a pillar continues the plateau's stripes.
    if (generatorVersion >= WorldSave::ErodedBadlandsGeneratorVersion &&
        column.biome == BiomeType::Badlands) {
        constexpr float ErodedPatchScale = 300.0f;    // blocks across one patch region
        constexpr float ErodedPatchThreshold = 0.15f; // higher = rarer (0.15 = ~26% of Badlands)
        constexpr int MaxPillarHeight = 30;           // blocks above the plateau (6..36)
        if (fbm2(fieldSeed(seed, 271), x / ErodedPatchScale, z / ErodedPatchScale) >
            ErodedPatchThreshold) {
            column.biome = BiomeType::ErodedBadlands;
            const int ground = column.height - Depth;
            // inland only: no pillars in river beds or on the shore line
            if (column.river < 0.05f && ground > SeaLevel + 3) {
                const float shape = perlin2(fieldSeed(seed, 272), x / 6.5f, z / 6.5f);
                const float crowd = smoothStep(-0.35f, 0.25f,
                                               perlin2(fieldSeed(seed, 273), x / 38.0f,
                                                       z / 38.0f)); // pillars come in clusters
                const int extra = static_cast<int>(std::lround(smoothStep(0.15f, 0.65f, shape) *
                                                               static_cast<float>(MaxPillarHeight) *
                                                               (0.35f + 0.65f * crowd)));
                if (extra > 0) {
                    column.height = std::min(ground + extra, TerrainTop - 2) + Depth;
                }
            }
        }
    }
    // WOODED_BADLANDS: patches of ordinary Badlands become Wooded Badlands: grass and
    // coarse dirt on the inland ground (with oaks), the usual red sand and bands elsewhere.
    if (generatorVersion >= WorldSave::WoodedBadlandsGeneratorVersion &&
        column.biome == BiomeType::Badlands) {
        constexpr float WoodedPatchScale = 260.0f;    // blocks across one patch region
        constexpr float WoodedPatchThreshold = 0.22f; // higher = rarer
        if (fbm2(fieldSeed(seed, 277), x / WoodedPatchScale, z / WoodedPatchScale) >
            WoodedPatchThreshold) {
            column.biome = BiomeType::WoodedBadlands;
            const int ground = column.height - Depth;
            // inland only: river beds and the shore line keep their sand
            if (column.river < 0.05f && ground > SeaLevel + 2) {
                const float grassPatch = perlin2(fieldSeed(seed, 278), x / 14.0f, z / 14.0f);
                const float coarsePatch = perlin2(fieldSeed(seed, 279), x / 6.0f, z / 6.0f);
                if (grassPatch > -0.05f) {
                    column.top = coarsePatch > 0.35f ? Block::CoarseDirt : Block::Grass;
                }
            }
        }
    }
    return column;
}

// Columns of one chunk plus a margin, computed once and shared by terrain,
// trees and caves (the margin lets broad mangrove roots cross chunk borders).
struct ColumnGrid {
    static constexpr int Margin = 5;
    static constexpr int Extent = ChunkSize + 2 * Margin;

    std::array<Column, Extent * Extent> columns;

    ColumnGrid(std::uint64_t seed, int chunkX, int chunkZ, std::uint32_t generatorVersion) {
        for (int localZ = -Margin; localZ < ChunkSize + Margin; ++localZ) {
            for (int localX = -Margin; localX < ChunkSize + Margin; ++localX) {
                columns[index(localX, localZ)] =
                    sampleColumn(seed, chunkX * ChunkSize + localX, chunkZ * ChunkSize + localZ,
                                 generatorVersion);
            }
        }
    }

    const Column& at(int localX, int localZ) const {
        return columns[index(localX, localZ)];
    }

  private:
    static std::size_t index(int localX, int localZ) {
        return static_cast<std::size_t>((localZ + Margin) * Extent + (localX + Margin));
    }
};

// Shallow underground rock stays stone; deeper rock gradually transitions
// into deepslate based on depth below this column's surface.
Block undergroundRock(Perlin3VerticalSampler& noise, int depth) {
    constexpr float MixTop = 18.0f;
    constexpr float MixBottom = 31.0f;
    const float undergroundDepth = static_cast<float>(depth);
    if (undergroundDepth <= MixTop)
        return Block::Stone;
    if (undergroundDepth >= MixBottom)
        return Block::Deepslate;
    const float coverage = smoothStep(MixTop, MixBottom, undergroundDepth);
    const float variation =
        std::clamp(0.5f + 0.65f * noise.sample(undergroundDepth / 4.0f), 0.0f, 1.0f);
    return variation < coverage ? Block::Deepslate : Block::Stone;
}

// ----- generator version 8: surface layers of the new biomes ------------------

// Horizontal clay strata of the badlands, one entry per block of height.
Block badlandsBand(int y, int shift) {
    static constexpr Block Bands[24] = {
        Block::Terracotta,          Block::Terracotta,       Block::OrangeTerracotta,
        Block::OrangeTerracotta,    Block::Terracotta,       Block::YellowTerracotta,
        Block::WhiteTerracotta,     Block::Terracotta,       Block::Terracotta,
        Block::RedTerracotta,       Block::RedTerracotta,    Block::OrangeTerracotta,
        Block::Terracotta,          Block::BrownTerracotta,  Block::Terracotta,
        Block::LightGrayTerracotta, Block::Terracotta,       Block::OrangeTerracotta,
        Block::YellowTerracotta,    Block::Terracotta,       Block::Terracotta,
        Block::BrownTerracotta,     Block::OrangeTerracotta, Block::WhiteTerracotta};
    return Bands[((y + shift) % 24 + 24) % 24];
}

// Soft ground that sits on a few layers of dirt, like grass does.
bool isEarthSurface(Block top) {
    return top == Block::SnowyGrass || top == Block::Podzol || top == Block::CoarseDirt ||
           top == Block::PaleMossBlock // PALE_GARDEN
           || top == Block::Mycelium;  // MUSHROOM_FIELDS
}

// Returns true when it chose the block; false leaves the choice to the original code.
bool expandedSurfaceBlock(const Column& column, Perlin3VerticalSampler& undergroundNoise, int y,
                          int depth, int dirtDepth, int bandShift, Block& block) {
    if (column.biome == BiomeType::Badlands || column.biome == BiomeType::ErodedBadlands ||
        column.biome == BiomeType::WoodedBadlands) { // ERODED_BADLANDS, WOODED_BADLANDS
        if (column.biome == BiomeType::WoodedBadlands &&
            (column.top == Block::Grass || column.top == Block::CoarseDirt) && depth <= 2) {
            block = depth == 0
                        ? column.top
                        : (column.top == Block::CoarseDirt ? Block::CoarseDirt : Block::Dirt);
        } else if (depth == 0 && column.top == Block::RedSand)
            block = Block::RedSand;
        // Eroded Badlands: pillars are up to 36 blocks tall, so the bands go 36 deeper
        else if (depth <= (column.biome == BiomeType::ErodedBadlands ? 18 + 36 : 18)) {
            block = badlandsBand(y, bandShift);
        } else
            block = undergroundRock(undergroundNoise, depth);
        return true;
    }
    if (column.top == Block::Sand && depth > 2 && depth <= 5) {
        block = Block::Sandstone;
        return true;
    }
    if (column.top == Block::Ice && column.biome == BiomeType::FrozenPeaks) {
        if (depth == 0)
            block = Block::Ice;
        else if (depth == 1)
            block = Block::Stone;
        else
            return false;
        return true;
    }
    if (column.biome == BiomeType::StonyPeaks && column.top == Block::Calcite) {
        if (depth == 0)
            block = Block::Calcite;
        else if (depth <= 2)
            block = Block::Stone;
        else
            return false;
        return true;
    }
    if (column.biome == BiomeType::JaggedPeaks && column.top == Block::Stone) {
        if (depth <= 2)
            block = Block::Stone;
        else
            return false;
        return true;
    }
    const bool tundraSnow =
        column.top == Block::Snow &&
        (column.biome == BiomeType::SnowyPlains || column.biome == BiomeType::IceSpikes ||
         column.biome == BiomeType::Grove || column.biome == BiomeType::SnowySlopes ||
         column.biome == BiomeType::FrozenPeaks || column.biome == BiomeType::JaggedPeaks ||
         column.biome == BiomeType::SnowyTaiga);
    if (column.top == Block::Snow && !tundraSnow) { // snow cap on a mountain
        if (depth > 1)
            return false;
        block = Block::Snow;
        return true;
    }
    if (column.top == Block::Gravel) {
        if (depth > 1)
            return false;
        block = Block::Gravel;
        return true;
    }
    // PEAKS_V2: on the peaks the snow lies on rock, not on dirt
    if (column.top == Block::Snow &&
        (column.biome == BiomeType::FrozenPeaks || column.biome == BiomeType::JaggedPeaks)) {
        if (depth == 0)
            block = Block::Snow;
        else if (depth <= dirtDepth)
            block = Block::Stone;
        else
            return false;
        return true;
    }
    if (isEarthSurface(column.top) || tundraSnow) {
        if (depth == 0)
            block = column.top;
        else if (depth <= dirtDepth)
            block = Block::Dirt;
        else
            return false;
        return true;
    }
    return false;
}

void generateTerrain(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    const bool expanded = generatorVersion >= WorldSave::BiomeExpansionGeneratorVersion;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            Perlin3VerticalSampler undergroundNoise(fieldSeed(seed, 9),
                                                    static_cast<float>(worldX) / 5.0f,
                                                    static_cast<float>(worldZ) / 5.0f);
            // WATER_GEN: lake beds and beaches are sand.
            Column column = grid.at(localX, localZ);
            if (column.height <= SeaY + 1 &&
                (column.top == Block::Grass || column.top == Block::Dirt ||
                 column.top == Block::SnowyGrass || column.top == Block::Podzol ||
                 column.top == Block::CoarseDirt)) {
                column.top = Block::Sand;
            }
            int dirtDepth = 3;
            const int bandShift =
                expanded && (column.biome == BiomeType::Badlands ||
                             column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS
                             column.biome == BiomeType::WoodedBadlands)   // WOODED_BADLANDS
                    ? static_cast<int>(std::lround(perlin2(fieldSeed(seed, 69),
                                                           static_cast<float>(worldX) / 45.0f,
                                                           static_cast<float>(worldZ) / 45.0f) *
                                                   3.0f))
                    : 0;
            if (column.top == Block::Grass &&
                perlin2(fieldSeed(seed, 10), static_cast<float>(worldX) / 7.0f,
                        static_cast<float>(worldZ) / 7.0f) > 0.1f) {
                dirtDepth = 4;
            }
            for (int y = 0; y <= column.height; ++y) {
                const int depth = column.height - y;
                Block block;
                if (expanded && expandedSurfaceBlock(column, undergroundNoise, y, depth, dirtDepth,
                                                     bandShift, block)) {
                    // surface layers of the version 8 biomes
                } else if (column.top == Block::Sand && depth <= 4) {
                    block = Block::Sand;
                } else if (column.top == Block::Grass && depth == 0) {
                    block = Block::Grass;
                } else if (column.top == Block::Dirt && depth == 0 &&
                           column.biome == BiomeType::Savanna &&
                           generatorVersion >= WorldSave::PreviousGeneratorVersion) {
                    block = Block::DirtPath;
                } else if ((column.top == Block::Grass || column.top == Block::Dirt) &&
                           depth <= dirtDepth) {
                    block = Block::Dirt;
                } else {
                    block = undergroundRock(undergroundNoise, depth);
                }
                chunk.set(localX, y, localZ, block);
            }
            // WATER_GEN
            for (int y = column.height + 1; y <= SeaY; ++y) {
                chunk.set(localX, y, localZ, Block::Water);
            }
        }
    }
}

// ----- sinkholes (cave entrances) -------------------------------------------

// One candidate sinkhole per 32x32 region, at a hashed position. Because a
// sinkhole only depends on its region, any chunk can find the ones that touch it.
constexpr int SinkholeRegion = 32;

struct Sinkhole {
    bool valid;
    int x;
    int z;
    float radius;
    int depth;
};

// LUSH_SINKHOLES: how big a sinkhole is depends on the generator version, and sinkholeInRegion(),
// nearSinkhole() (trees and plants keep out of a sinkhole) and carveSinkholes() must agree. The
// version of the chunk that is being generated on this thread is kept here (set at the top of
// World::generateChunkData), so none of the many callers needs a new parameter.
constexpr float SinkholeBigScale = 1.7f;
thread_local std::uint32_t sinkholeGeneratorVersion = 0;

struct SinkholeVersionScope {
    std::uint32_t previous;
    explicit SinkholeVersionScope(std::uint32_t version) : previous(sinkholeGeneratorVersion) {
        sinkholeGeneratorVersion = version;
    }
    ~SinkholeVersionScope() {
        sinkholeGeneratorVersion = previous;
    }
    SinkholeVersionScope(const SinkholeVersionScope&) = delete;
    SinkholeVersionScope& operator=(const SinkholeVersionScope&) = delete;
};

inline bool bigSinkholes() {
    return sinkholeGeneratorVersion >= WorldSave::BigSinkholeGeneratorVersion;
}

Sinkhole sinkholeInRegion(std::uint64_t seed, int regionX, int regionZ) {
    Sinkhole sinkhole{false, 0, 0, 0.0f, 0};
    const std::uint32_t h = seededHash(fieldSeed(seed, 31), regionX, 0, regionZ);
    if ((h & 0xffU) >= 80U)
        return sinkhole; // roughly 30% of regions
    sinkhole.x = regionX * SinkholeRegion + 5 + static_cast<int>((h >> 8U) % 22U);
    sinkhole.z = regionZ * SinkholeRegion + 5 + static_cast<int>((h >> 14U) % 22U);
    sinkhole.radius = 2.4f + static_cast<float>((h >> 20U) & 7U) * 0.18f;
    if (bigSinkholes())
        sinkhole.radius *= SinkholeBigScale; // LUSH_SINKHOLES
    sinkhole.depth = 10 + static_cast<int>((h >> 23U) % 8U);
    if (std::abs(sinkhole.x - SpawnX) < 16 && std::abs(sinkhole.z - SpawnZ) < 16) {
        return sinkhole;
    }
    sinkhole.valid = true;
    return sinkhole;
}

bool nearSinkhole(std::uint64_t seed, int worldX, int worldZ, float padding) {
    const int look = bigSinkholes() ? 12 : 6; // LUSH_SINKHOLES: look further for big ones
    for (int regionZ = floorDiv(worldZ - look, SinkholeRegion);
         regionZ <= floorDiv(worldZ + look, SinkholeRegion); ++regionZ) {
        for (int regionX = floorDiv(worldX - look, SinkholeRegion);
             regionX <= floorDiv(worldX + look, SinkholeRegion); ++regionX) {
            const Sinkhole sinkhole = sinkholeInRegion(seed, regionX, regionZ);
            if (!sinkhole.valid)
                continue;
            const float dx = static_cast<float>(worldX - sinkhole.x);
            const float dz = static_cast<float>(worldZ - sinkhole.z);
            const float reach = sinkhole.radius + 1.0f + padding;
            if (dx * dx + dz * dz <= reach * reach)
                return true;
        }
    }
    return false;
}

void carveSinkholes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                    std::uint32_t generatorVersion) {
    const int window =
        bigSinkholes() ? 7 : 5; // LUSH_SINKHOLES: how far from its middle a sinkhole is carved
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int regionZ = floorDiv(minZ - window - 1, SinkholeRegion);
         regionZ <= floorDiv(minZ + ChunkSize + window, SinkholeRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - window - 1, SinkholeRegion);
             regionX <= floorDiv(minX + ChunkSize + window, SinkholeRegion); ++regionX) {
            const Sinkhole sinkhole = sinkholeInRegion(seed, regionX, regionZ);
            if (!sinkhole.valid)
                continue;

            const int centerSurface =
                sampleColumn(seed, sinkhole.x, sinkhole.z, generatorVersion).height;
            if (generatorVersion >= WorldSave::OceanGeneratorVersion && centerSurface <= SeaY) {
                continue; // OCEANS: no sinkholes under water
            }
            const int bottom = std::max(centerSurface - sinkhole.depth, 6);
            const float span = static_cast<float>(std::max(centerSurface - bottom, 1));
            for (int worldZ = sinkhole.z - window; worldZ <= sinkhole.z + window; ++worldZ) {
                for (int worldX = sinkhole.x - window; worldX <= sinkhole.x + window; ++worldX) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (localX < 0 || localX >= ChunkSize || localZ < 0 || localZ >= ChunkSize) {
                        continue;
                    }
                    const float dx = static_cast<float>(worldX - sinkhole.x);
                    const float dz = static_cast<float>(worldZ - sinkhole.z);
                    const float distance = std::sqrt(dx * dx + dz * dz);
                    const int top = grid.at(localX, localZ).height;
                    for (int y = bottom; y <= top; ++y) {
                        // Funnel that narrows with depth, ending in a small chamber.
                        const float t =
                            std::clamp(static_cast<float>(y - bottom) / span, 0.0f, 1.0f);
                        const float radius = y < bottom + 3 ? sinkhole.radius * 0.9f + 0.6f
                                                            : sinkhole.radius * (0.6f + 0.4f * t);
                        if (distance <= radius)
                            chunk.set(localX, y, localZ, Block::Air);
                    }
                }
            }
        }
    }
}

// ----- trees ----------------------------------------------------------------

constexpr std::uint64_t TreeSalt = 11;
constexpr std::uint64_t TrunkSalt = 12;
constexpr std::uint64_t LeafSalt = 13;
constexpr std::uint64_t SavannaOakSalt = 131; // SAVANNA_OAK
constexpr std::uint64_t TaigaPineSalt = 132;

// VANILLA_TREES: Minecraft tries a number of spots in every chunk (plains: 1 tree
// in 1 chunk of 20; forest: 10 or 11; flower forest: 6 or 7).
bool hasVanillaTrees(BiomeType biome, std::uint32_t generatorVersion) {
    if (generatorVersion >= WorldSave::BirchTaigaGeneratorVersion && // BIRCH_TAIGA
        (biome == BiomeType::BirchForest || biome == BiomeType::Taiga))
        return true;
    return biome == BiomeType::Plains || biome == BiomeType::Forest ||
           biome == BiomeType::FlowerForest;
}

TreeKind vanillaTreeAt(std::uint64_t seed, int worldX, int worldZ, BiomeType biome) {
    const std::uint64_t salt = fieldSeed(seed, 340);
    const int chunkX = floorDiv(worldX, ChunkSize);
    const int chunkZ = floorDiv(worldZ, ChunkSize);
    int draw = 0;
    const auto random = [&](int count) { // 0 .. count-1
        return static_cast<int>(seededHash(salt, chunkX, draw++, chunkZ) %
                                static_cast<std::uint32_t>(count));
    };
    const int extra = random(10) == 0 ? 1 : 0;
    const bool dense = biome == BiomeType::Forest || biome == BiomeType::BirchForest ||
                       biome == BiomeType::Taiga;
    const int tries = dense                              ? 10 + extra
                      : biome == BiomeType::FlowerForest ? 6 + extra
                                                         : (random(20) == 0 ? 1 : 0);
    std::array<std::pair<int, int>, 11> earlier{};
    for (int i = 0; i < tries; ++i) {
        const int x = chunkX * ChunkSize + random(ChunkSize);
        const int z = chunkZ * ChunkSize + random(ChunkSize);
        const bool taiga = biome == BiomeType::Taiga;
        const bool birch = biome == BiomeType::BirchForest ||
                           (biome != BiomeType::Plains && !taiga && random(5) == 0);
        const bool pine = taiga && random(3) == 0;
        bool blocked = false; // no trunks side by side
        for (int j = 0; j < i; ++j) {
            const auto& other = earlier[static_cast<std::size_t>(j)];
            blocked = blocked || (std::abs(other.first - x) <= 1 && std::abs(other.second - z) <= 1);
        }
        earlier[static_cast<std::size_t>(i)] = {x, z};
        if (x == worldX && z == worldZ && !blocked)
            return taiga   ? (pine ? TreeKind::Pine : TreeKind::Spruce)
                   : birch ? TreeKind::Birch
                           : TreeKind::Oak;
    }
    return TreeKind::None;
}

TreeKind treeKindAt(std::uint64_t seed, int worldX, int worldZ, const Column& column,
                    std::uint32_t generatorVersion) {
    if (std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3)
        return TreeKind::None;
    if (column.height <= SeaY + 1)
        return TreeKind::None; // WATER_GEN

    if (generatorVersion >= WorldSave::VanillaTreeGeneratorVersion &&
        hasVanillaTrees(column.biome, generatorVersion)) { // VANILLA_TREES
        if ((column.top != Block::Grass && column.top != Block::Podzol) ||
            nearSinkhole(seed, worldX, worldZ, 2.0f))
            return TreeKind::None;
        return vanillaTreeAt(seed, worldX, worldZ, column.biome);
    }

    const float roll = coordinateRandom(seed, worldX, worldZ, TreeSalt);
    TreeKind kind = TreeKind::None;
    if (generatorVersion <= WorldSave::LegacyGeneratorVersion) {
        if (column.biome == BiomeType::Savanna) {
            if ((column.top == Block::Grass || column.top == Block::Dirt) && roll < 0.004f) {
                kind = TreeKind::Acacia;
            }
        } else if (column.top == Block::Grass) {
            if (column.biome == BiomeType::Forest && roll < 0.02f) {
                kind = TreeKind::Oak;
            } else if (column.biome == BiomeType::Plains && roll < 0.003f) {
                kind = TreeKind::Oak;
            } else if (column.biome == BiomeType::Jungle) {
                if (roll < 0.010f)
                    kind = TreeKind::Giant;
                else if (roll < 0.035f)
                    kind = TreeKind::Oak;
            }
        } else if (column.biome == BiomeType::Desert && column.top == Block::Sand &&
                   roll < 0.0015f) {
            kind = TreeKind::Dead;
        }
    } else {
        kind = selectBiomeTree(column.biome, column.top, roll);
        if (generatorVersion >= WorldSave::SwampExpansionGeneratorVersion &&
            (column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp) &&
            kind == TreeKind::None &&
            (column.top == Block::Grass || column.top == Block::Dirt ||
             column.top == Block::CoarseDirt || column.top == Block::MudBlock) &&
            roll < (generatorVersion >= WorldSave::SwampTreesGeneratorVersion ? 0.065f : 0.05f)) {
            kind = TreeKind::Oak;
        }
    }
    if (generatorVersion >= WorldSave::SwampTreesGeneratorVersion &&
        (column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp) &&
        kind == TreeKind::Oak) {
        kind = TreeKind::SwampOak;
    }
    // MANGROVE_WOOD: switch mangrove-biome tree candidates to the dedicated tree shape.
    if (generatorVersion >= WorldSave::MangroveWoodGeneratorVersion &&
        column.biome == BiomeType::MangroveSwamp &&
        (kind == TreeKind::SwampOak || kind == TreeKind::Oak)) {
        if (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion) {
            kind = TreeKind::Mangrove; // placement and clustering are resolved below.
        } else {
            kind = roll < 0.045f ? TreeKind::Mangrove : TreeKind::None;
        }
    }
    // SAVANNA_OAK: a few oaks among the acacias (same positions, other kind).
    if (generatorVersion >= WorldSave::SavannaOakGeneratorVersion &&
        column.biome == BiomeType::Savanna && kind == TreeKind::Acacia &&
        coordinateRandom(seed, worldX, worldZ, SavannaOakSalt) < 0.20f) {
        kind = TreeKind::Oak;
    }
    // A taiga contains the same spruce wood in two distinct silhouettes:
    // regular broad spruces and narrower, tiered pines.
    if ((column.biome == BiomeType::Taiga || column.biome == BiomeType::OldGrowthPineTaiga) &&
        kind == TreeKind::Spruce && coordinateRandom(seed, worldX, worldZ, TaigaPineSalt) < 0.35f) {
        kind = TreeKind::Pine;
    }
    if (generatorVersion >= WorldSave::OldGrowthBirchGeneratorVersion &&
        column.biome == BiomeType::OldGrowthBirchForest && kind == TreeKind::TallBirch &&
        coordinateRandom(seed, worldX, worldZ, 262) < 0.22f) {
        // Leave occasional shorter birches in the old-growth canopy.
        kind = TreeKind::Birch;
    }
    if (kind == TreeKind::None)
        return kind;
    const BiomeProfile& profile = biomeProfile(column.biome);
    const int spacing =
        generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion &&
                column.biome == BiomeType::MangroveSwamp
            ? 3
        : generatorVersion >= WorldSave::SwampExpansionGeneratorVersion &&
                (column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp)
            ? 1
        : generatorVersion <= WorldSave::LegacyGeneratorVersion
            ? ((kind == TreeKind::Giant || kind == TreeKind::Acacia) ? 2 : 1)
            : (kind == profile.primaryTree ? profile.primaryTreeSpacing
                                           : profile.secondaryTreeSpacing);

    // Mangrove trees form loose feature clusters, while other biomes keep the
    // original local-minimum spacing rule.
    if (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion &&
        column.biome == BiomeType::MangroveSwamp) {
        const float treePatch = fbm2(fieldSeed(seed, 265), worldX / 30.0f, worldZ / 30.0f);
        const float treeRoll = coordinateRandom(seed, worldX, worldZ, TreeSalt + 1);
        const float treeChance = 0.12f + 0.22f * smoothStep(-0.15f, 0.35f, treePatch);
        if (treeRoll >= treeChance)
            return TreeKind::None;
        for (int dz = -spacing; dz <= spacing; ++dz) {
            for (int dx = -spacing; dx <= spacing; ++dx) {
                if (dx == 0 && dz == 0)
                    continue;
                const int nx = worldX + dx;
                const int nz = worldZ + dz;
                const float neighborRoll = coordinateRandom(seed, nx, nz, TreeSalt + 1);
                if (neighborRoll < 0.34f && neighborRoll < treeRoll)
                    return TreeKind::None;
            }
        }
        return nearSinkhole(seed, worldX, worldZ, 2.0f) ? TreeKind::None : TreeKind::Mangrove;
    }
    // Only the lowest roll in the neighbourhood becomes a tree: no trunks side by side.
    for (int dz = -spacing; dz <= spacing; ++dz) {
        for (int dx = -spacing; dx <= spacing; ++dx) {
            if (dx == 0 && dz == 0)
                continue;
            const float other = coordinateRandom(seed, worldX + dx, worldZ + dz, TreeSalt);
            if (other < roll || (other == roll && (dz < 0 || (dz == 0 && dx < 0)))) {
                return TreeKind::None;
            }
        }
    }
    return nearSinkhole(seed, worldX, worldZ, 2.0f) ? TreeKind::None : kind;
}

// A tree may start up to 4 blocks outside the chunk and still reach into it, so
// every chunk visits the extended area and keeps only the blocks that fall inside.
void placeTrees(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const auto inside = [](int localX, int y, int localZ) {
        return localX >= 0 && localX < ChunkSize && localZ >= 0 && localZ < ChunkSize && y >= 0 &&
               y < ChunkHeight;
    };

    for (int worldZ = minZ - ColumnGrid::Margin; worldZ < minZ + ChunkSize + ColumnGrid::Margin;
         ++worldZ) {
        for (int worldX = minX - ColumnGrid::Margin; worldX < minX + ChunkSize + ColumnGrid::Margin;
             ++worldX) {
            const Column& column = grid.at(worldX - minX, worldZ - minZ);
            const TreeKind kind = treeKindAt(seed, worldX, worldZ, column, generatorVersion);
            if (kind == TreeKind::None)
                continue;

            const int surface = column.height;
            const float trunkRoll = coordinateRandom(seed, worldX, worldZ, TrunkSalt);
            const BiomeProfile& profile = biomeProfile(column.biome);
            Block logBlock = generatorVersion <= WorldSave::LegacyGeneratorVersion
                                 ? Block::Wood
                                 : profile.logBlock;
            Block leavesBlock = generatorVersion <= WorldSave::LegacyGeneratorVersion
                                    ? Block::Leaves
                                    : profile.leavesBlock;
            if (generatorVersion >= WorldSave::SavannaOakGeneratorVersion &&
                column.biome == BiomeType::Savanna && kind == TreeKind::Oak) {
                logBlock = Block::Wood; // SAVANNA_OAK: oak in the acacia biome
                leavesBlock = Block::Leaves;
            }
            if (generatorVersion >= WorldSave::WindsweptVariantsGeneratorVersion &&
                column.biome == BiomeType::WindsweptForest && kind == TreeKind::Oak) {
                logBlock = Block::Wood; // WINDSWEPT_VARIANTS: oak among the spruces
                leavesBlock = Block::Leaves;
            }
            if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion &&
                (kind == TreeKind::Birch || kind == TreeKind::TallBirch)) {
                logBlock = Block::BirchLog; // birch in a mixed (oak) biome
                leavesBlock = Block::BirchLeaves;
            }

            if (generatorVersion >= WorldSave::VanillaTreeGeneratorVersion &&
                hasVanillaTrees(column.biome, generatorVersion) && kind == TreeKind::Oak) {
                logBlock = Block::Wood; // VANILLA_TREES
                leavesBlock = Block::Leaves;
            }

            // FALLEN_TREES: now and then a stump, a gap and the trunk lying beside it.
            if (generatorVersion >= WorldSave::LyingLogGeneratorVersion &&
                hasVanillaTrees(column.biome, generatorVersion) &&
                (kind == TreeKind::Oak || kind == TreeKind::Birch)) {
                const std::uint32_t pick = seededHash(fieldSeed(seed, 342), worldX, 0, worldZ);
                const bool birch = kind == TreeKind::Birch;
                if (pick % 10000U <
                    (birch && column.biome != BiomeType::BirchForest ? 25U : 125U)) {
                    constexpr int dirs[4][2] = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}};
                    const int* dir = dirs[(pick >> 16U) & 3U];
                    const Block trunk = birch ? Block::BirchLog : Block::Wood;
                    const Block lying =
                        dir[0] != 0 ? (birch ? Block::LyingBirchLogX : Block::LyingOakLogX)
                                    : (birch ? Block::LyingBirchLogZ : Block::LyingOakLogZ);
                    const int end = 4 + static_cast<int>((pick >> 20U) & 1U); // 3 or 4 logs
                    for (int step = 0; step <= end; ++step) {
                        if (step == 1)
                            continue; // the gap after the stump
                        const int localX = worldX + dir[0] * step - minX;
                        const int localZ = worldZ + dir[1] * step - minZ;
                        if (!inside(localX, surface + 1, localZ) ||
                            grid.at(localX, localZ).height != surface)
                            continue;
                        const Block here = chunk.get(localX, surface + 1, localZ);
                        if (here == Block::Air || here == Block::ShortGrass)
                            chunk.set(localX, surface + 1, localZ, step == 0 ? trunk : lying);
                    }
                    continue;
                }
            }

            // FANCY_OAK: a tall trunk, a few rising branches and a leaf blob on each end.
            // It stays within 5 blocks of the trunk (ColumnGrid::Margin).
            if (generatorVersion >= WorldSave::FancyOakGeneratorVersion &&
                hasVanillaTrees(column.biome, generatorVersion) && kind == TreeKind::Oak &&
                seededHash(fieldSeed(seed, 341), worldX, 0, worldZ) %
                        (column.biome == BiomeType::Plains ? 3U : 10U) ==
                    0U) {
                int draw = 1;
                const auto random = [&](int count) {
                    return static_cast<int>(seededHash(fieldSeed(seed, 341), worldX, draw++,
                                                       worldZ) %
                                            static_cast<std::uint32_t>(count));
                };
                const int height = 7 + random(4); // 7 .. 10
                if (surface + height + 3 >= ChunkHeight)
                    continue;
                const auto put = [&](int x, int y, int z, Block block) {
                    const int localX = x - minX;
                    const int localZ = z - minZ;
                    if (!inside(localX, y, localZ))
                        return;
                    const Block here = chunk.get(localX, y, localZ);
                    // Wood may replace leaves, leaves only fill air.
                    if (here == Block::Air || (isLogBlock(block) && here == leavesBlock))
                        chunk.set(localX, y, localZ, block);
                };
                const auto blob = [&](int x, int y, int z) {
                    constexpr int radius[4] = {1, 2, 2, 1};
                    for (int layer = 0; layer < 4; ++layer) {
                        const int r = radius[layer];
                        for (int dz = -r; dz <= r; ++dz)
                            for (int dx = -r; dx <= r; ++dx)
                                if (r == 1 || dx * dx + dz * dz <= 5) // round corners
                                    put(x + dx, y + layer - 1, z + dz, leavesBlock);
                    }
                };
                for (int dy = 1; dy <= height; ++dy)
                    put(worldX, surface + dy, worldZ, logBlock);
                blob(worldX, surface + height, worldZ);
                constexpr int dirs[8][2] = {{1, 0}, {1, 1},  {0, 1},  {-1, 1},
                                            {-1, 0}, {-1, -1}, {0, -1}, {1, -1}};
                const int branches = 3 + random(3);
                const int first = random(8);
                for (int i = 0; i < branches; ++i) {
                    const int* dir = dirs[(first + i * 3) % 8]; // spread around the trunk
                    const int length = 2 + random(2);
                    const int from = height / 2 + random(height / 3 + 1);
                    int x = worldX, y = surface + from, z = worldZ;
                    for (int step = 1; step <= length; ++step) {
                        x += dir[0];
                        z += dir[1];
                        y += step % 2; // rises every other block
                        put(x, y, z,
                            generatorVersion < WorldSave::LyingLogGeneratorVersion ? logBlock
                            : dir[0] != 0 ? Block::LyingOakLogX
                                          : Block::LyingOakLogZ);
                    }
                    blob(x, y, z);
                }
                continue;
            }

            if (kind == TreeKind::Dead) {
                // Bare trunk with two short bent branches, no leaves.
                const int trunkHeight = 3 + static_cast<int>(trunkRoll * 3.0f);
                if (surface + trunkHeight + 1 >= ChunkHeight)
                    continue;
                constexpr int dirs[4][2] = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}};
                const std::uint32_t pick = seededHash(fieldSeed(seed, LeafSalt), worldX, 1, worldZ);
                const int* first = dirs[pick & 3U];
                const int* second = dirs[(pick >> 2U) & 3U];
                const auto put = [&](int dx, int y, int dz) {
                    const int localX = worldX + dx - minX;
                    const int localZ = worldZ + dz - minZ;
                    if (inside(localX, y, localZ) && chunk.get(localX, y, localZ) == Block::Air) {
                        chunk.set(localX, y, localZ, logBlock);
                    }
                };
                for (int dy = 1; dy <= trunkHeight; ++dy)
                    put(0, surface + dy, 0);
                put(first[0], surface + trunkHeight - 1, first[1]);
                put(first[0], surface + trunkHeight, first[1]);
                if (trunkHeight >= 4 && (second[0] != first[0] || second[1] != first[1])) {
                    put(second[0], surface + trunkHeight - 2, second[1]);
                }
                continue;
            }

            if (kind == TreeKind::Acacia) {
                // New worlds vary the canopy silhouette deterministically.
                const int trunkHeight = 4 + static_cast<int>(trunkRoll * 2.0f);
                if (surface + trunkHeight + 3 >= ChunkHeight)
                    continue;
                constexpr int dirs[4][2] = {{1, 0}, {0, 1}, {-1, 0}, {0, -1}};
                const std::uint32_t pick = seededHash(fieldSeed(seed, LeafSalt), worldX, 2, worldZ);
                const int* major = dirs[pick & 3U];
                const int* minor = dirs[(pick + 2U) & 3U]; // the opposite side

                const auto canopy = [&](int centerX, int centerZ, int y, int radius) {
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius)
                                continue;
                            if (radius >= 3 && distance2 > (radius - 1) * (radius - 1) + 1 &&
                                (seededHash(fieldSeed(seed, LeafSalt), centerX + dx, y,
                                            centerZ + dz) &
                                 3U) == 0U) {
                                continue; // ragged rim
                            }
                            const int localX = centerX + dx - minX;
                            const int localZ = centerZ + dz - minZ;
                            if (inside(localX, y, localZ) &&
                                chunk.get(localX, y, localZ) == Block::Air) {
                                chunk.set(localX, y, localZ, leavesBlock);
                            }
                        }
                    }
                };
                const int topY = surface + trunkHeight;
                const int shape = generatorVersion <= WorldSave::InitialBiomeGeneratorVersion
                                      ? 0
                                      : static_cast<int>(pick % 3U);
                if (shape == 0) {
                    canopy(worldX + major[0], worldZ + major[1], topY + 1, 3);
                    canopy(worldX + major[0], worldZ + major[1], topY + 2, 2);
                    canopy(worldX + minor[0], worldZ + minor[1], topY + 1, 2);
                    canopy(worldX + minor[0], worldZ + minor[1], topY + 2, 1);
                } else if (shape == 1) {
                    canopy(worldX, worldZ, topY + 1, 3);
                    canopy(worldX, worldZ, topY + 2, 3);
                    canopy(worldX, worldZ, topY + 3, 2);
                    canopy(worldX + major[0], worldZ + major[1], topY + 1, 2);
                } else {
                    canopy(worldX + major[0] * 2, worldZ + major[1] * 2, topY + 1, 2);
                    canopy(worldX + major[0] * 2, worldZ + major[1] * 2, topY + 2, 1);
                    canopy(worldX + minor[0], worldZ + minor[1], topY + 1, 2);
                    canopy(worldX + minor[0], worldZ + minor[1], topY + 2, 1);
                }

                const auto wood = [&](int dx, int y, int dz) {
                    const int localX = worldX + dx - minX;
                    const int localZ = worldZ + dz - minZ;
                    if (inside(localX, y, localZ))
                        chunk.set(localX, y, localZ, logBlock);
                };
                for (int dy = 1; dy <= trunkHeight; ++dy)
                    wood(0, surface + dy, 0);
                wood(major[0], topY, major[1]);
                wood(major[0], topY + 1, major[1]);
                wood(minor[0], topY - 1, minor[1]);
                wood(minor[0], topY, minor[1]);
                if (shape == 2) {
                    wood(major[0] * 2, topY - 1, major[1] * 2);
                    wood(major[0] * 2, topY, major[1] * 2);
                }
                continue;
            }

            if (kind == TreeKind::GiantSpruce || kind == TreeKind::GiantPine) {
                // BIOME_EXPANSION_V9: 2x2 trunk under a tall tiered cone. The
                // crown reaches -3..+4 blocks around the origin, which stays
                // inside ColumnGrid::Margin so chunk borders never cut it.
                const bool giantPine = kind == TreeKind::GiantPine;
                const int trunkHeight = 13 + static_cast<int>(trunkRoll * 6.0f); // 13..18
                const int topY = surface + trunkHeight;
                if (topY + 3 >= ChunkHeight)
                    continue;
                const int layers = giantPine ? 8 : trunkHeight - 1;
                for (int layer = 0; layer < layers; ++layer) {
                    const int y = topY + 2 - layer;
                    const int base = layer == 0  ? 0
                                     : giantPine ? std::min(3, 1 + (layer - 1) / 2)
                                                 : std::min(3, 1 + (layer - 1) / 3);
                    const int radius = (layer % 3 == 2 && base > 1) ? base - 1 : base;
                    for (int dz = -radius; dz <= radius + 1; ++dz) {
                        for (int dx = -radius; dx <= radius + 1; ++dx) {
                            const int reachX = dx < 1 ? -dx : dx - 1;
                            const int reachZ = dz < 1 ? -dz : dz - 1;
                            if (radius >= 2 && reachX == radius && reachZ == radius) {
                                continue; // cut the corners
                            }
                            if (giantPine && layer > 2 && radius >= 2 &&
                                ((reachX + reachZ + layer) % 4 == 0))
                                continue;
                            if (!giantPine && layer > 3 && radius >= 2 &&
                                ((reachX * 3 + reachZ + layer) % 7 == 0))
                                continue;
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, y, localZ) &&
                                chunk.get(localX, y, localZ) == Block::Air) {
                                chunk.set(localX, y, localZ, leavesBlock);
                            }
                        }
                    }
                }
                // Trunk down to the lowest of its four columns, so it never floats.
                const int gridLimit = ChunkSize + ColumnGrid::Margin - 1;
                int baseY = surface;
                for (int oz = 0; oz <= 1; ++oz) {
                    for (int ox = 0; ox <= 1; ++ox) {
                        baseY = std::min(baseY, grid.at(std::min(worldX - minX + ox, gridLimit),
                                                        std::min(worldZ - minZ + oz, gridLimit))
                                                    .height);
                    }
                }
                for (int y = baseY + 1; y <= topY + 1; ++y) {
                    for (int oz = 0; oz <= 1; ++oz) {
                        for (int ox = 0; ox <= 1; ++ox) {
                            const int localX = worldX + ox - minX;
                            const int localZ = worldZ + oz - minZ;
                            if (!inside(localX, y, localZ))
                                continue;
                            const Block there = chunk.get(localX, y, localZ);
                            if (there == Block::Air || isLeavesBlock(there)) {
                                chunk.set(localX, y, localZ, logBlock);
                            }
                        }
                    }
                }
                continue;
            }

            if (kind == TreeKind::PaleOak) {
                // PALE_GARDEN: a dark-oak shaped tree (2x2 trunk, wide flat crown with holes), pale
                // and ragged; pale moss hangs under the crown.
                const int trunkHeight = 5 + static_cast<int>(trunkRoll * 3.0f); // 5..7
                const int crownY = surface + trunkHeight;
                if (crownY + 3 >= ChunkHeight)
                    continue;
                for (int dy = -1; dy <= 3; ++dy) {
                    const int radius = dy == 3 ? 2 : (dy == -1 ? 2 : 3);
                    for (int dz = -radius; dz <= radius + 1; ++dz) {
                        for (int dx = -radius; dx <= radius + 1; ++dx) {
                            const int reachX = dx < 1 ? -dx : dx - 1;
                            const int reachZ = dz < 1 ? -dz : dz - 1;
                            if (reachX == radius && reachZ == radius)
                                continue;
                            if (dy <= 1 && reachX + reachZ >= radius + 2 &&
                                (seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + dy,
                                            worldZ + dz) &
                                 1U) != 0U)
                                continue;
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ) &&
                                chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                // Pale hanging moss: a strand of 1..3 under some leaves of the lowest layer.
                for (int dz = -2; dz <= 3; ++dz) {
                    for (int dx = -2; dx <= 3; ++dx) {
                        const std::uint32_t hang = seededHash(
                            fieldSeed(seed, LeafSalt), worldX + dx, crownY + 40, worldZ + dz);
                        if ((hang & 3U) != 0U)
                            continue; // 1 of 4
                        const int length = 1 + static_cast<int>((hang >> 4U) % 3U);
                        for (int step = 1; step <= length; ++step) {
                            const int y = crownY - 1 - step;
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (!inside(localX, y, localZ) || !inside(localX, y + 1, localZ))
                                break;
                            const Block above = chunk.get(localX, y + 1, localZ);
                            if (step == 1 && above != leavesBlock)
                                break;
                            if (chunk.get(localX, y, localZ) != Block::Air)
                                break;
                            chunk.set(localX, y, localZ,
                                      step == length ? Block::PaleHangingMossTip
                                                     : Block::PaleHangingMoss);
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight; ++dy) {
                    for (int ox = 0; ox <= 1; ++ox)
                        for (int oz = 0; oz <= 1; ++oz) {
                            const int localX = worldX + ox - minX;
                            const int localZ = worldZ + oz - minZ;
                            if (inside(localX, surface + dy, localZ)) {
                                chunk.set(localX, surface + dy, localZ, logBlock);
                            }
                        }
                }
                // CREAKING_HEART: about one tree in ten has a creaking heart in its trunk, between
                // two logs (like Minecraft). It only changes a log into the heart.
                {
                    const std::uint32_t heartRoll =
                        seededHash(fieldSeed(seed, LeafSalt), worldX, surface + 77, worldZ);
                    if (heartRoll % 10U == 0U && trunkHeight >= 5) {
                        const int heartY =
                            surface + 2 +
                            static_cast<int>((heartRoll >> 8U) %
                                             static_cast<std::uint32_t>(trunkHeight - 3));
                        const int heartX = worldX + static_cast<int>((heartRoll >> 4U) & 1U) - minX;
                        const int heartZ = worldZ + static_cast<int>((heartRoll >> 5U) & 1U) - minZ;
                        if (inside(heartX, heartY, heartZ)) {
                            chunk.set(heartX, heartY, heartZ, Block::CreakingHeartDormant);
                        }
                    }
                }
                continue;
            }

            if (kind == TreeKind::DarkOak) {
                const int trunkHeight = 5 + static_cast<int>(trunkRoll * 3.0f);
                const int crownY = surface + trunkHeight;
                if (crownY + 3 >= ChunkHeight)
                    continue;
                // Wide uneven roof, with a few holes so it does not become a solid cube.
                for (int dy = -1; dy <= 3; ++dy) {
                    const int radius = dy == 3 ? 2 : (dy == -1 ? 2 : 3);
                    for (int dz = -radius; dz <= radius + 1; ++dz) {
                        for (int dx = -radius; dx <= radius + 1; ++dx) {
                            const int reachX = dx < 1 ? -dx : dx - 1;
                            const int reachZ = dz < 1 ? -dz : dz - 1;
                            if (reachX == radius && reachZ == radius)
                                continue;
                            if (dy <= 1 && reachX + reachZ >= radius + 2 &&
                                (seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + dy,
                                            worldZ + dz) &
                                 1U) != 0U)
                                continue;
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ) &&
                                chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight; ++dy) {
                    for (int ox = 0; ox <= 1; ++ox)
                        for (int oz = 0; oz <= 1; ++oz) {
                            const int localX = worldX + ox - minX;
                            const int localZ = worldZ + oz - minZ;
                            if (inside(localX, surface + dy, localZ)) {
                                chunk.set(localX, surface + dy, localZ, logBlock);
                            }
                        }
                }
                continue;
            }

            if (kind == TreeKind::Spruce || kind == TreeKind::Pine) {
                // A pine uses the same spruce blocks but has a taller, narrower,
                // more clearly separated tiered crown than an ordinary spruce.
                const bool pine = kind == TreeKind::Pine;
                const int trunkHeight = (pine ? 7 : 6) + static_cast<int>(trunkRoll * 4.0f);
                const int topY = surface + trunkHeight;
                if (topY + 2 >= ChunkHeight)
                    continue;
                const int layers = trunkHeight - 1;
                for (int layer = 0; layer < layers; ++layer) {
                    const int y = topY + 1 - layer;
                    const int radius = layer == 0 ? 0
                                       : pine     ? std::min(2, 1 + (layer - 1) / 3)
                                                  : std::min(3, 1 + (layer - 1) / 2);
                    if (pine && layer > 1 && (layer % 3) == 2)
                        continue;
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            if (radius >= 2 && std::abs(dx) == radius && std::abs(dz) == radius) {
                                continue; // cut the corners: round, cone-like layers
                            }
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, y, localZ) &&
                                chunk.get(localX, y, localZ) == Block::Air) {
                                chunk.set(localX, y, localZ, leavesBlock);
                            }
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight; ++dy) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (inside(localX, surface + dy, localZ)) {
                        chunk.set(localX, surface + dy, localZ, logBlock);
                    }
                }
                continue;
            }

            if (kind == TreeKind::Cherry) {
                // Short trunk under a broad, rounded canopy.
                const int trunkHeight = 4 + static_cast<int>(trunkRoll * 2.0f); // 4..5
                const int crownY = surface + trunkHeight;
                if (crownY + 3 >= ChunkHeight)
                    continue;
                constexpr int layerRadius[5] = {2, 3, 3, 2, 1}; // dy = -1 .. +3
                for (int layer = 0; layer < 5; ++layer) {
                    const int dy = layer - 1;
                    const int radius = layerRadius[layer];
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius + 1)
                                continue;
                            if (distance2 > (radius - 1) * (radius - 1) + 1 &&
                                (seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + dy,
                                            worldZ + dz) &
                                 3U) == 0U) {
                                continue; // ragged rim
                            }
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ) &&
                                chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight + 1; ++dy) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (inside(localX, surface + dy, localZ)) {
                        chunk.set(localX, surface + dy, localZ, logBlock);
                    }
                }
                continue;
            }

            if (kind == TreeKind::Mangrove) {
                // MANGROVE_WOOD: stilt roots spread from the trunk into the mud and the water, a
                // log trunk grows out of them (some trees are tall), the crown is broad and ragged
                // and propagules hang under it.
                const bool tall =
                    generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion
                        ? trunkRoll > 0.68f
                    : generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                        ? trunkRoll > 0.56f
                        : trunkRoll > 0.85f;
                const std::uint32_t rootPick =
                    seededHash(fieldSeed(seed, LeafSalt), worldX, 9, worldZ);
                const int rootHeight =
                    generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                        ? 1 + static_cast<int>((rootPick >> 20U) %
                                               4U) // Minecraft trunk offset: 1..4
                        : 2 + static_cast<int>((rootPick >> 20U) & 1U);
                const int trunkHeight =
                    generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion
                        ? (tall ? 12 + static_cast<int>((rootPick >> 22U) % 5U)
                                : 6 + static_cast<int>((rootPick >> 25U) % 4U))
                    : generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                        ? (tall ? 9 + static_cast<int>((rootPick >> 22U) % 4U)
                                : 4 + static_cast<int>((rootPick >> 25U) % 4U))
                        : (tall ? 8 + static_cast<int>((rootPick >> 22U) % 4U)
                                : 3 + static_cast<int>(trunkRoll * 3.0f));
                const int canopyOffset =
                    generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion
                        ? (tall ? 4 + static_cast<int>((rootPick >> 17U) % 4U)
                                : 2 + static_cast<int>((rootPick >> 17U) % 3U))
                    : generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                        ? (tall ? 3 + static_cast<int>((rootPick >> 17U) % 4U)
                                : 1 + static_cast<int>((rootPick >> 17U) % 3U))
                        : 0;
                const int crownY = surface + rootHeight + trunkHeight + canopyOffset;
                if (crownY + 3 >= ChunkHeight)
                    continue;
                const auto place = [&](int dx, int y, int dz, Block block) {
                    const int localX = worldX + dx - minX;
                    const int localZ = worldZ + dz - minZ;
                    if (!inside(localX, y, localZ))
                        return;
                    const Block present = chunk.get(localX, y, localZ);
                    if (present == Block::Air || isAnyWater(present)) {
                        chunk.set(localX, y, localZ, block);
                    }
                };
                const auto placeLog = [&](int x, int y, int z) {
                    const int lx = worldX + x - minX;
                    const int lz = worldZ + z - minZ;
                    if (!inside(lx, y, lz))
                        return;
                    const Block present = chunk.get(lx, y, lz);
                    if (present == Block::Air || isAnyWater(present))
                        chunk.set(lx, y, lz, Block::MangroveLog);
                };
                constexpr int legs[8][2] = {{1, 0}, {-1, 0}, {0, 1},  {0, -1},
                                            {1, 1}, {-1, 1}, {1, -1}, {-1, -1}};
                for (int dy = 1; dy <= rootHeight; ++dy)
                    place(0, surface + dy, 0, Block::MangroveRoots);
                for (int leg = 0; leg < 8; ++leg) {
                    const unsigned rootBits =
                        generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion ? 1U
                                                                                           : 2U;
                    if (((rootPick >> static_cast<unsigned>(leg * 2)) & 3U) < rootBits)
                        continue;
                    const int dx = legs[leg][0];
                    const int dz = legs[leg][1];
                    for (int dy = 1; dy <= rootHeight; ++dy)
                        place(dx, surface + dy, dz, Block::MangroveRoots);
                    const int reach =
                        generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion
                            ? 2 + static_cast<int>(
                                      (rootPick >> (12U + static_cast<unsigned>(leg))) & 3U)
                        : generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                            ? 2 + static_cast<int>(
                                      (rootPick >> (12U + static_cast<unsigned>(leg))) & 3U)
                            : 2;
                    for (int step = 2; step <= reach; ++step) {
                        if (step <= 2) {
                            for (int dy = 1; dy < rootHeight; ++dy)
                                place(step * dx, surface + dy, step * dz, Block::MangroveRoots);
                        }
                        const int muddyDepth =
                            generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                                ? 1 + static_cast<int>(
                                          (rootPick >> (24U + static_cast<unsigned>(leg))) & 3U)
                                : 4;
                        for (int dy = 0; dy < muddyDepth; ++dy) {
                            place(step * dx, surface - dy, step * dz, Block::MuddyMangroveRoots);
                        }
                    }
                }
                const int trunkBaseY = surface + rootHeight;
                int trunkX = 0;
                int trunkZ = 0;
                for (int dy = 1; dy <= trunkHeight; ++dy) {
                    if (generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion &&
                        dy >= trunkHeight / 2) {
                        const std::uint32_t bend =
                            seededHash(fieldSeed(seed, TrunkSalt), worldX, dy, worldZ);
                        const int bendRadius =
                            generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion ? 2
                                                                                                : 1;
                        if ((bend & 7U) == 0U)
                            trunkX = std::clamp(trunkX + ((bend & 8U) ? 1 : -1), -bendRadius,
                                                bendRadius);
                        if ((bend & 15U) == 1U)
                            trunkZ = std::clamp(trunkZ + ((bend & 16U) ? 1 : -1), -bendRadius,
                                                bendRadius);
                    }
                    placeLog(trunkX, trunkBaseY + dy, trunkZ);
                }
                if (generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion) {
                    const int firstBranchY =
                        trunkBaseY + (tall ? trunkHeight / 2 : trunkHeight - 2);
                    const int branchCount =
                        tall ? (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion
                                    ? 4
                                    : 3)
                             : 1;
                    for (int branch = 0; branch < branchCount; ++branch) {
                        const std::uint32_t branchPick =
                            seededHash(fieldSeed(seed, TrunkSalt + 1), worldX, branch, worldZ);
                        const int branchY = std::min(trunkBaseY + trunkHeight - 2,
                                                     firstBranchY + branch * (tall ? 2 : 1));
                        const int branchX = (branchPick & 1U) ? 1 : -1;
                        const int branchZ = (branchPick & 2U) ? 1 : -1;
                        const int branchLength =
                            (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion
                                 ? 3
                                 : 2) +
                            static_cast<int>((branchPick >> 4U) % 3U);
                        for (int step = 1; step <= branchLength; ++step) {
                            const int by = branchY + (step > 1 ? 1 : 0);
                            placeLog(branchX * step, by, branchZ * step);
                            place(branchX * step, by + 1, branchZ * step, Block::MangroveLeaves);
                        }
                    }
                }
                const int extra = tall ? 1 : 0;
                const int crownRadius[4] = {
                    3 + (tall && generatorVersion < WorldSave::MangroveSwampVisualGeneratorVersion
                             ? extra
                             : 0),
                    4 + (tall && generatorVersion < WorldSave::MangroveSwampVisualGeneratorVersion
                             ? extra
                             : 0),
                    3 + (tall && generatorVersion < WorldSave::MangroveSwampVisualGeneratorVersion
                             ? extra
                             : 0),
                    2};
                for (int layer = 0; layer < 4; ++layer) {
                    const int dy = layer - 1;
                    const int radius = crownRadius[layer];
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius + 1)
                                continue;
                            if (distance2 > (radius - 1) * (radius - 1) + 1 &&
                                (seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + dy,
                                            worldZ + dz) &
                                 3U) == 0U) {
                                continue; // ragged rim
                            }
                            place(dx, crownY + dy, dz, Block::MangroveLeaves);
                            const unsigned propaguleChance =
                                generatorVersion >= WorldSave::MangroveSwampVisualGeneratorVersion
                                    ? 7U
                                    : 5U;
                            const int propaguleX = worldX + dx - minX;
                            const int propaguleZ = worldZ + dz - minZ;
                            const int propaguleY = crownY + dy - 1;
                            if (layer <= 1 && inside(propaguleX, propaguleY, propaguleZ) &&
                                chunk.get(propaguleX, propaguleY, propaguleZ) == Block::Air &&
                                seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + 11,
                                           worldZ + dz) %
                                        propaguleChance ==
                                    0U) {
                                place(dx, crownY + dy - 1, dz, Block::MangrovePropagule);
                            }
                        }
                    }
                }
                continue;
            }

            if (kind == TreeKind::SwampOak) {
                // SWAMP_TREES: low, broad, uneven swamp-oak crowns. Vines are
                // hung from the canopy in the dedicated swamp decoration pass.
                const int trunkHeight = 4 + static_cast<int>(trunkRoll * 2.0f);
                const int crownY = surface + trunkHeight;
                if (crownY + 2 >= ChunkHeight)
                    continue;
                constexpr int layerRadius[5] = {2, 3, 4, 4, 3};
                for (int layer = 0; layer < 5; ++layer) {
                    const int dy = layer - 2;
                    const int radius = layerRadius[layer];
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius + 1)
                                continue;
                            if (distance2 > (radius - 1) * (radius - 1) + 1 &&
                                (seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + dy,
                                            worldZ + dz) &
                                 3U) == 0U) {
                                continue; // ragged, open-edged crown
                            }
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ) &&
                                chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight + 1; ++dy) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (inside(localX, surface + dy, localZ)) {
                        chunk.set(localX, surface + dy, localZ, logBlock);
                    }
                }
                continue;
            }

            if (kind == TreeKind::Giant) {
                // Tall trunk under a wide, rounded, multi-layer canopy.
                const int trunkHeight = 10 + static_cast<int>(trunkRoll * 5.0f);
                const int crownY = surface + trunkHeight;
                if (crownY + 3 >= ChunkHeight)
                    continue;
                constexpr int layerRadius[7] = {2, 3, 4, 4, 3, 2, 1}; // dy = -3 .. +3
                for (int layer = 0; layer < 7; ++layer) {
                    const int dy = layer - 3;
                    const int radius = layerRadius[layer];
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius + 1)
                                continue; // round the layer
                            if (distance2 > (radius - 1) * (radius - 1) + 1 &&
                                (seededHash(fieldSeed(seed, LeafSalt), worldX + dx, crownY + dy,
                                            worldZ + dz) &
                                 1U) != 0U) {
                                continue; // ragged rim
                            }
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ) &&
                                chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight + 1; ++dy) {
                    const int localX = worldX - minX;
                    const int localZ = worldZ - minZ;
                    if (inside(localX, surface + dy, localZ)) {
                        chunk.set(localX, surface + dy, localZ, logBlock);
                    }
                }
                continue;
            }

            const int trunkHeight =
                kind == TreeKind::TallBirch
                    ? 10 + static_cast<int>(trunkRoll * 6.0f)
                    : (kind == TreeKind::Birch ? 5 : 4) + static_cast<int>(trunkRoll * 3.0f);
            const int crownY = surface + trunkHeight;
            if (crownY + 1 >= ChunkHeight)
                continue;

            for (int dy = -2; dy <= 1; ++dy) {
                const int radius = dy <= -1 ? 2 : 1;
                for (int dz = -radius; dz <= radius; ++dz) {
                    for (int dx = -radius; dx <= radius; ++dx) {
                        const bool corner = std::abs(dx) == radius && std::abs(dz) == radius;
                        if (corner) {
                            if (dy == 1)
                                continue; // top layer is a plus shape
                            if (dy < 0 && (seededHash(fieldSeed(seed, LeafSalt), worldX + dx,
                                                      crownY + dy, worldZ + dz) &
                                           1U) != 0U) {
                                continue; // ragged lower corners
                            }
                        }
                        const int localX = worldX + dx - minX;
                        const int localZ = worldZ + dz - minZ;
                        if (inside(localX, crownY + dy, localZ) &&
                            chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                            chunk.set(localX, crownY + dy, localZ, leavesBlock);
                        }
                    }
                }
            }
            for (int dy = 1; dy <= trunkHeight; ++dy) {
                const int localX = worldX - minX;
                const int localZ = worldZ - minZ;
                if (inside(localX, surface + dy, localZ)) {
                    chunk.set(localX, surface + dy, localZ, logBlock);
                }
            }
        }
    }
}

constexpr std::uint64_t BoulderSalt = 92;

// BIOME_EXPANSION_V9: half-buried mossy cobblestone boulders in old growth
// taiga. A boulder only depends on its own origin column, and it reaches at
// most 2 blocks, so visiting the 4-block margin is enough for chunk borders.
void placeBoulders(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int gridLimit = ChunkSize + ColumnGrid::Margin - 1;
    const auto columnAt = [&](int worldX, int worldZ) -> const Column& {
        return grid.at(std::clamp(worldX - minX, -ColumnGrid::Margin, gridLimit),
                       std::clamp(worldZ - minZ, -ColumnGrid::Margin, gridLimit));
    };
    for (int worldZ = minZ - ColumnGrid::Margin; worldZ < minZ + ChunkSize + ColumnGrid::Margin;
         ++worldZ) {
        for (int worldX = minX - ColumnGrid::Margin; worldX < minX + ChunkSize + ColumnGrid::Margin;
             ++worldX) {
            const Column& column = columnAt(worldX, worldZ);
            if (column.biome != BiomeType::OldGrowthTaiga &&
                column.biome != BiomeType::OldGrowthPineTaiga)
                continue;
            if (column.top != Block::Podzol && column.top != Block::Grass &&
                column.top != Block::CoarseDirt)
                continue;
            if (std::abs(worldX - SpawnX) <= 4 && std::abs(worldZ - SpawnZ) <= 4)
                continue;
            if (coordinateRandom(seed, worldX, worldZ, BoulderSalt) >= 0.0022f)
                continue;
            if (nearSinkhole(seed, worldX, worldZ, 3.0f))
                continue;

            const int radius =
                1 + static_cast<int>(
                        seededHash(fieldSeed(seed, BoulderSalt + 1), worldX, 0, worldZ) % 2U);
            const int centerY = column.height;
            for (int dz = -radius; dz <= radius; ++dz) {
                for (int dx = -radius; dx <= radius; ++dx) {
                    const int groundY = columnAt(worldX + dx, worldZ + dz).height;
                    const int localX = worldX + dx - minX;
                    const int localZ = worldZ + dz - minZ;
                    if (localX < 0 || localX >= ChunkSize || localZ < 0 || localZ >= ChunkSize) {
                        continue;
                    }
                    for (int dy = -1; dy <= radius; ++dy) {
                        if (dx * dx + dz * dz + dy * dy > radius * radius + 1)
                            continue;
                        const int y = centerY + dy;
                        if (y < 0 || y >= ChunkHeight)
                            continue;
                        // Above the ground only into empty cells; at or below it the
                        // ground block itself becomes boulder.
                        if (y > groundY && chunk.get(localX, y, localZ) != Block::Air)
                            continue;
                        chunk.set(localX, y, localZ, Block::MossyCobblestone);
                    }
                    // Fill any gap between the boulder and a lower neighbouring column.
                    for (int y = groundY + 1; y < centerY - 1; ++y) {
                        if (chunk.get(localX, y, localZ) == Block::Air) {
                            chunk.set(localX, y, localZ, Block::MossyCobblestone);
                        }
                    }
                }
            }
        }
    }
}

constexpr std::uint64_t BushSalt = 14;
constexpr std::uint64_t CactusSalt = 15;
constexpr std::uint64_t BeeNestSalt = 16;

// Flower forests have substantially more bee nests than regular forests.  A
// nest is attached only to oak or birch trunks and never replaces leaves.
void placeBeeNest(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                  std::uint32_t generatorVersion) {
    const int centerX = chunk.x * ChunkSize + ChunkSize / 2;
    const int centerZ = chunk.z * ChunkSize + ChunkSize / 2;
    const BiomeType biome = grid.at(ChunkSize / 2, ChunkSize / 2).biome;
    // BEE_RATES: the chance that a chunk with a trunk gets a nest.
    const bool newRates = generatorVersion >= WorldSave::BeeNestRateGeneratorVersion;
    float chance = 0.0f;
    if (biome == BiomeType::FlowerForest)
        chance = newRates ? 0.13f : 0.20f;
    else if (biome == BiomeType::Forest)
        chance = newRates ? 0.02f : 0.05f;
    else if (biome == BiomeType::BirchForest || biome == BiomeType::OldGrowthBirchForest)
        chance = 0.05f;
    else if (biome == BiomeType::Plains && newRates)
        chance = 0.05f;
    if (coordinateRandom(seed, centerX, centerZ, BeeNestSalt) >= chance)
        return;
    constexpr int Directions[4][2] = {{0, 1}, {1, 0}, {0, -1}, {-1, 0}};
    for (int y = 2; y < ChunkHeight - 1; ++y) {
        for (int z = 1; z < ChunkSize - 1; ++z) {
            for (int x = 1; x < ChunkSize - 1; ++x) {
                const Block trunk = chunk.get(x, y, z);
                if (trunk != Block::Wood && trunk != Block::BirchLog)
                    continue;
                for (const auto& direction : Directions) {
                    const int nestX = x + direction[0];
                    const int nestZ = z + direction[1];
                    if (chunk.get(nestX, y, nestZ) == Block::Air) {
                        chunk.set(nestX, y, nestZ, Block::BeeNest);
                        return;
                    }
                }
            }
        }
    }
}

// PALE_GARDEN: pale moss carpet on the ground (a lot on the moss, a little on the grass) and a few
// closed or open eyeblossoms. Only depends on the column, so chunk borders agree.
void placePaleGarden(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    constexpr std::uint64_t PaleCarpetSalt = 301;
    constexpr std::uint64_t PaleFlowerSalt = 302;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::PaleGarden)
                continue;
            if (column.top != Block::PaleMossBlock && column.top != Block::Grass)
                continue;
            const int y = column.height + 1;
            if (y + 1 >= ChunkHeight || chunk.get(localX, y, localZ) != Block::Air)
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            if (std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3)
                continue;
            if (nearSinkhole(seed, worldX, worldZ, 1.0f))
                continue;
            const bool moss = column.top == Block::PaleMossBlock;
            if (coordinateRandom(seed, worldX, worldZ, PaleCarpetSalt) < (moss ? 0.55f : 0.10f)) {
                chunk.set(localX, y, localZ, Block::PaleMossCarpet);
                continue;
            }
            const float flower = coordinateRandom(seed, worldX, worldZ, PaleFlowerSalt);
            if (flower < 0.010f) {
                chunk.set(localX, y, localZ,
                          flower < 0.005f ? Block::ClosedEyeblossom : Block::OpenEyeblossom);
            }
        }
    }
}

// Low bushes and leaf litter in regular forests. Both depend only on the
// column itself, so chunk borders always agree.
void placeBushes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            const bool darkForest = column.biome == BiomeType::DarkForest;
            if ((column.biome != BiomeType::Forest && !darkForest) || column.top != Block::Grass)
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            if (std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3)
                continue;
            const float roll = coordinateRandom(seed, worldX, worldZ, BushSalt);
            const float coverChance = darkForest ? 0.15f : 0.03f;
            if (roll >= coverChance || nearSinkhole(seed, worldX, worldZ, 1.0f))
                continue;

            const int y = column.height + 1;
            if (y + 1 >= ChunkHeight || chunk.get(localX, y, localZ) != Block::Air)
                continue;
            // Dark forest has the characteristic heavy leaf-litter floor.
            chunk.set(localX, y, localZ,
                      roll < (darkForest ? 0.012f : 0.006f) ? Block::Bush : Block::LeafLitter);
        }
    }
}

// Cacti grow on desert sand and on the red sand of the badlands.
bool cactusGround(const Column& column) {
    return (column.biome == BiomeType::Desert && column.top == Block::Sand) ||
           ((column.biome == BiomeType::Badlands ||
             column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS
             column.biome == BiomeType::WoodedBadlands)   // WOODED_BADLANDS
            && column.top == Block::RedSand);
}

void placeCacti(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    constexpr int Spacing = 3;
    constexpr float SpawnChance = 0.012f;
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!cactusGround(column))
                continue;

            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            if ((std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3) ||
                nearSinkhole(seed, worldX, worldZ, 1.0f)) {
                continue;
            }

            const float roll = coordinateRandom(seed, worldX, worldZ, CactusSalt);
            if (roll >= SpawnChance)
                continue;

            bool crowded = false;
            for (int dz = -Spacing; dz <= Spacing && !crowded; ++dz) {
                for (int dx = -Spacing; dx <= Spacing; ++dx) {
                    if (dx == 0 && dz == 0)
                        continue;
                    const int otherX = worldX + dx;
                    const int otherZ = worldZ + dz;
                    const Column& other = grid.at(localX + dx, localZ + dz);
                    if (!cactusGround(other))
                        continue;
                    const float otherRoll = coordinateRandom(seed, otherX, otherZ, CactusSalt);
                    if (otherRoll < roll ||
                        (otherRoll == roll && (dz < 0 || (dz == 0 && dx < 0)))) {
                        crowded = true;
                        break;
                    }
                }
            }
            if (crowded)
                continue;

            const std::uint32_t heightHash =
                seededHash(fieldSeed(seed, CactusSalt + 1), worldX, 0, worldZ);
            const int height = 1 + static_cast<int>(heightHash % 3U);
            const int baseY = column.height + 1;
            if (baseY + height > ChunkHeight)
                continue;
            bool clear = true;
            for (int dy = 0; dy < height; ++dy) {
                if (chunk.get(localX, baseY + dy, localZ) != Block::Air) {
                    clear = false;
                    break;
                }
            }
            if (!clear)
                continue;
            for (int dy = 0; dy < height; ++dy) {
                chunk.set(localX, baseY + dy, localZ, Block::Cactus);
            }
            // A short cactus occasionally bears a flower instead of growing taller.
            if (height < 3 && baseY + height < ChunkHeight &&
                coordinateRandom(seed, worldX, worldZ, CactusSalt + 2) < 0.10f) {
                chunk.set(localX, baseY + height, localZ, Block::CactusFlower);
            }
        }
    }
}

// Spring vegetation and firefly bushes near water.
void placeSpringPlants(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                       std::uint32_t generatorVersion) {
    constexpr std::uint64_t SugarCaneSalt = 117;
    constexpr std::uint64_t FireflyBushSalt = 118;
    constexpr std::uint64_t BerrySalt = 119;
    constexpr std::uint64_t WildflowerSalt = 120;
    const auto touchesWater = [&chunk](int x, int y, int z) {
        constexpr int Directions[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
        for (const auto& direction : Directions) {
            const int nx = x + direction[0];
            const int nz = z + direction[1];
            if (nx >= 0 && nx < ChunkSize && nz >= 0 && nz < ChunkSize &&
                isAnyWater(chunk.get(nx, y, nz)))
                return true;
        }
        return false;
    };
    for (int z = 1; z < ChunkSize - 1; ++z) {
        for (int x = 1; x < ChunkSize - 1; ++x) {
            const Column& column = grid.at(x, z);
            const int worldX = chunk.x * ChunkSize + x;
            const int worldZ = chunk.z * ChunkSize + z;
            const int y = column.height + 1;
            if (y + 2 >= ChunkHeight || chunk.get(x, y, z) != Block::Air)
                continue;
            const bool waterSide = touchesWater(x, column.height, z) || touchesWater(x, y, z);
            if (waterSide &&
                (column.top == Block::Grass || column.top == Block::Dirt ||
                 column.top == Block::Sand) &&
                coordinateRandom(seed, worldX, worldZ, SugarCaneSalt) < 0.035f) {
                const int height =
                    coordinateRandom(seed, worldX, worldZ, SugarCaneSalt + 1) < 0.5f ? 2 : 3;
                for (int dy = 0; dy < height && chunk.get(x, y + dy, z) == Block::Air; ++dy) {
                    chunk.set(x, y + dy, z, Block::SugarCane);
                }
                continue;
            }
            const bool swampBiome =
                column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp;
            const float fireflyChance =
                swampBiome && generatorVersion >= WorldSave::SwampExpansionGeneratorVersion
                    ? 0.026f
                    : 0.018f;
            if (waterSide &&
                (column.biome == BiomeType::Forest || column.biome == BiomeType::Plains ||
                 column.biome == BiomeType::SunflowerPlains // SUNFLOWER_PLAINS
                 || column.biome == BiomeType::Jungle || swampBiome) &&
                column.top == Block::Grass &&
                coordinateRandom(seed, worldX, worldZ, FireflyBushSalt) < fireflyChance) {
                chunk.set(x, y, z, Block::FireflyBush);
                continue;
            }
            if ((column.biome == BiomeType::Taiga || column.biome == BiomeType::SnowyTaiga ||
                 column.biome == BiomeType::OldGrowthTaiga ||
                 column.biome == BiomeType::OldGrowthPineTaiga) &&
                (column.top == Block::Grass || column.top == Block::Podzol ||
                 column.top == Block::CoarseDirt) &&
                coordinateRandom(seed, worldX, worldZ, BerrySalt) < 0.065f) {
                chunk.set(x, y, z, Block::SweetBerryBush3);
                continue;
            }
            // MUSHROOM_FIELDS: small mushrooms dot the mycelium.
            if (column.biome == BiomeType::MushroomFields && column.top == Block::Mycelium) {
                const float fieldRoll = coordinateRandom(seed, worldX, worldZ, 258);
                if (fieldRoll < 0.06f) {
                    chunk.set(x, y, z,
                              fieldRoll < 0.03f ? Block::BrownMushroom : Block::RedMushroom);
                    continue;
                }
            }
            // SWAMP_BIOME: mushrooms on the dim swamp floor.
            if (swampBiome && column.top == Block::Grass) {
                const float mushroomRoll = coordinateRandom(seed, worldX, worldZ, 250);
                const float mushroomChance =
                    generatorVersion >= WorldSave::SwampExpansionGeneratorVersion ? 0.045f : 0.030f;
                if (mushroomRoll < mushroomChance) {
                    chunk.set(x, y, z,
                              mushroomRoll < mushroomChance * 0.5f ? Block::BrownMushroom
                                                                   : Block::RedMushroom);
                    continue;
                }
            }
            if ((column.biome == BiomeType::BirchForest ||
                 column.biome == BiomeType::OldGrowthBirchForest ||
                 column.biome == BiomeType::Meadow) &&
                column.top == Block::Grass &&
                coordinateRandom(seed, worldX, worldZ, WildflowerSalt) < 0.075f) {
                chunk.set(x, y, z, Block::Wildflowers);
            }
        }
    }
}

// Small taiga details: mushrooms prefer the shaded forest floor, while a rare
// row of spruce logs suggests a fallen tree.  The block engine has no saved
// log-axis state yet, so the logs are deliberately a low horizontal line; when
// directional logs arrive this can gain the matching sideways end-grain.
void placeTaigaDecor(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    constexpr std::uint64_t MushroomSalt = 121;
    constexpr std::uint64_t FallenLogSalt = 122;
    const auto suitableGround = [](Block block) {
        return block == Block::Grass || block == Block::Podzol || block == Block::CoarseDirt;
    };
    for (int z = 1; z < ChunkSize - 1; ++z) {
        for (int x = 1; x < ChunkSize - 1; ++x) {
            const Column& column = grid.at(x, z);
            if (column.biome != BiomeType::Taiga && column.biome != BiomeType::SnowyTaiga &&
                    column.biome != BiomeType::OldGrowthTaiga &&
                    column.biome != BiomeType::OldGrowthPineTaiga ||
                !suitableGround(column.top)) {
                continue;
            }
            const int worldX = chunk.x * ChunkSize + x;
            const int worldZ = chunk.z * ChunkSize + z;
            const int y = column.height + 1;
            if (y >= ChunkHeight || chunk.get(x, y, z) != Block::Air)
                continue;

            const bool oldGrowth = column.biome == BiomeType::OldGrowthTaiga ||
                                   column.biome == BiomeType::OldGrowthPineTaiga;
            const float mushroomChance = oldGrowth ? 0.045f : 0.018f;
            const float roll = coordinateRandom(seed, worldX, worldZ, MushroomSalt);
            if (roll < mushroomChance) {
                chunk.set(x, y, z,
                          roll < mushroomChance * 0.5f ? Block::RedMushroom : Block::BrownMushroom);
            }

            const float fallenLogChance = oldGrowth ? 0.005f : 0.0035f;
            if (coordinateRandom(seed, worldX, worldZ, FallenLogSalt) >= fallenLogChance)
                continue;
            const bool alongX = coordinateRandom(seed, worldX, worldZ, FallenLogSalt + 1) < 0.5f;
            const int length =
                3 +
                static_cast<int>(coordinateRandom(seed, worldX, worldZ, FallenLogSalt + 2) * 3.0f);
            bool clear = true;
            for (int offset = 0; offset < length; ++offset) {
                const int localX = x + (alongX ? offset : 0);
                const int localZ = z + (alongX ? 0 : offset);
                if (localX >= ChunkSize - 1 || localZ >= ChunkSize - 1 ||
                    grid.at(localX, localZ).height != column.height ||
                    chunk.get(localX, y, localZ) != Block::Air) {
                    clear = false;
                    break;
                }
            }
            if (!clear)
                continue;
            for (int offset = 0; offset < length; ++offset) {
                chunk.set(x + (alongX ? offset : 0), y, z + (alongX ? 0 : offset),
                          Block::SpruceLog);
            }
        }
    }
}

// Huge mushrooms are a defining, deliberately uncommon Dark Forest feature.
// Red caps are a little more likely than brown ones; underside cells use the
// dedicated inside texture so a player sees a real cap rather than solid bark.
// MUSHROOM_FIELDS: biome/ground/chance/salt are parameters now (defaults = Dark Forest),
// so Mushroom Fields reuses this code.
void placeDarkForestMushrooms(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                              BiomeType biome = BiomeType::DarkForest, Block ground = Block::Grass,
                              float chance = 0.0045f, std::uint64_t HugeMushroomSalt = 123) {
    for (int z = 2; z < ChunkSize - 3; ++z) {
        for (int x = 2; x < ChunkSize - 3; ++x) {
            const Column& column = grid.at(x, z);
            if (column.biome != biome || column.top != ground)
                continue;
            const int worldX = chunk.x * ChunkSize + x;
            const int worldZ = chunk.z * ChunkSize + z;
            if (coordinateRandom(seed, worldX, worldZ, HugeMushroomSalt) >= chance)
                continue;
            const int baseY = column.height + 1;
            const int stemHeight =
                4 + static_cast<int>(coordinateRandom(seed, worldX, worldZ, HugeMushroomSalt + 1) *
                                     3.0f);
            const int capY = baseY + stemHeight;
            if (capY + 1 >= ChunkHeight)
                continue;
            bool clear = true;
            for (int y = baseY; y <= capY; ++y) {
                const int radius = y < capY - 1 ? 0 : 2;
                for (int dz = -radius; dz <= radius; ++dz) {
                    for (int dx = -radius; dx <= radius; ++dx) {
                        if (chunk.get(x + dx, y, z + dz) != Block::Air)
                            clear = false;
                    }
                }
            }
            if (!clear)
                continue;
            const Block cap = coordinateRandom(seed, worldX, worldZ, HugeMushroomSalt + 2) < 0.65f
                                  ? Block::RedMushroomBlock
                                  : Block::BrownMushroomBlock;
            for (int y = baseY; y < capY; ++y)
                chunk.set(x, y, z, Block::MushroomStem);
            for (int dz = -2; dz <= 2; ++dz) {
                for (int dx = -2; dx <= 2; ++dx) {
                    const int distance = std::abs(dx) + std::abs(dz);
                    if (distance == 4)
                        continue; // clipped cap corners
                    chunk.set(x + dx, capY, z + dz, cap);
                    if (distance >= 2)
                        chunk.set(x + dx, capY - 1, z + dz, cap);
                    else if (dx != 0 || dz != 0)
                        chunk.set(x + dx, capY - 1, z + dz, Block::MushroomBlockInside);
                }
            }
        }
    }
}

// ----- ores, gravel and bedrock -----------------------------------------------
//
// A vein is a rough sphere around a hashed centre, one candidate per 8x8x8 cell, so
// it only depends on its own cell and any chunk can find the veins that reach into
// it. To add another ore, add a row to Veins (and a Block + texture for it).
struct VeinType {
    std::uint64_t salt; // unique per type
    float chance;       // chance of a vein centre per 8x8x8 cell
    float minRadius;
    float maxRadius;
    float flatten; // > 1 squashes the vein vertically
    int minDepth;  // below the column's surface
    int maxDepth;
    Block inStone;
    Block inDeepslate; // Block::Air: leave deepslate alone
    bool replacesDirt;
};

constexpr std::array<VeinType, 8> Veins{{
    // Coal is common at every depth, with broad, irregular seams.
    {71, 0.48f, 1.8f, 3.4f, 1.0f, 5, 1000, Block::CoalOre, Block::DeepslateCoalOre, false},
    // Iron is less common and tends to form compact underground veins.
    {72, 0.34f, 1.4f, 2.8f, 1.0f, 22, 1000, Block::IronOre, Block::DeepslateIronOre, false},
    // gravel: wide flat pockets in the upper rock and dirt
    {73, 0.16f, 2.2f, 4.2f, 1.5f, 3, 60, Block::Gravel, Block::Air, true},
    {74, 0.025f, 1.2f, 2.4f, 1.0f, 45, 1000, Block::DiamondOre, Block::DeepslateDiamondOre, false},
    // copper: common veins throughout the upper underground.
    {75, 0.25f, 1.7f, 3.3f, 1.0f, 12, 96, Block::CopperOre, Block::DeepslateCopperOre, false},
    // gold: rarer and deeper than copper.
    {76, 0.07f, 1.2f, 2.5f, 1.0f, 18, 100, Block::GoldOre, Block::DeepslateGoldOre, false},
    // Lapis and redstone favor deeper stone and occur in compact seams.
    {77, 0.15f, 1.2f, 2.3f, 1.0f, 42, 112, Block::LapisOre, Block::DeepslateLapisOre, false},
    {78, 0.11f, 1.3f, 2.6f, 1.0f, 58, 160, Block::RedstoneOre, Block::DeepslateRedstoneOre, false},
}};

void placeRockPatches(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                      std::uint32_t generatorVersion) {
    // Jittered low-frequency patches keep the stone variants in visible clusters.
    constexpr int Cell = 12;
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    constexpr std::array<Block, 4> rocks{
        {Block::Granite, Block::Diorite, Block::Andesite, Block::Tuff}};
    constexpr std::array<float, 4> chances{{0.22f, 0.20f, 0.24f, 0.18f}};
    constexpr std::array<int, 4> depths{{8, 8, 8, 28}};
    for (int cz = floorDiv(minZ - 8, Cell); cz <= floorDiv(minZ + ChunkSize + 8, Cell); ++cz) {
        for (int cx = floorDiv(minX - 8, Cell); cx <= floorDiv(minX + ChunkSize + 8, Cell); ++cx) {
            const std::uint32_t h = seededHash(fieldSeed(seed, 280), cx, 0, cz);
            for (int kind = 0; kind < 4; ++kind) {
                const std::uint32_t cellHash = seededHash(fieldSeed(seed, 281 + kind), cx, 0, cz);
                if (static_cast<float>(cellHash & 0xffffU) / 65536.0f >= chances[kind])
                    continue;
                const float centerX = static_cast<float>(cx * Cell + ((h >> 8U) % Cell)) + 0.5f;
                const float centerZ = static_cast<float>(cz * Cell + ((h >> 16U) % Cell)) + 0.5f;
                const int centerSurface = sampleColumn(seed, static_cast<int>(centerX),
                                                       static_cast<int>(centerZ), generatorVersion)
                                              .height;
                const int centerDepth = (kind == 3 ? 40 : 12) +
                                        static_cast<int>((h >> 24U) % (kind == 3 ? 130U : 150U));
                const float centerY = static_cast<float>(centerSurface - centerDepth) + 0.5f;
                const float radius = 2.5f + static_cast<float>((cellHash >> 16U) & 7U) * 0.55f;
                const int span = static_cast<int>(std::ceil(radius));
                for (int wz = std::max(minZ, static_cast<int>(centerZ) - span);
                     wz <= std::min(minZ + ChunkSize - 1, static_cast<int>(centerZ) + span); ++wz) {
                    for (int wx = std::max(minX, static_cast<int>(centerX) - span);
                         wx <= std::min(minX + ChunkSize - 1, static_cast<int>(centerX) + span);
                         ++wx) {
                        const int x = wx - minX, z = wz - minZ;
                        const int surface = grid.at(x, z).height;
                        for (int y = std::max(4, static_cast<int>(centerY) - span);
                             y <= std::min(ChunkHeight - 1, static_cast<int>(centerY) + span);
                             ++y) {
                            const int depth = surface - y;
                            if (depth < depths[kind] || depth > (kind == 3 ? 190 : 220))
                                continue;
                            const float dx = static_cast<float>(wx) + 0.5f - centerX;
                            const float dy = static_cast<float>(y) + 0.5f - centerY;
                            const float dz = static_cast<float>(wz) + 0.5f - centerZ;
                            if (dx * dx + dy * dy + dz * dz > radius * radius)
                                continue;
                            const Block host = chunk.get(x, y, z);
                            if (host == Block::Stone || host == Block::Granite ||
                                host == Block::Diorite || host == Block::Andesite ||
                                (kind == 3 && host == Block::Deepslate)) {
                                chunk.set(x, y, z, rocks[kind]);
                            }
                        }
                    }
                }
            }
        }
    }
}

void placeVeins(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid, const VeinType& vein,
                std::uint32_t generatorVersion) {
    constexpr int Cell = 8;
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int reach = static_cast<int>(std::ceil(vein.maxRadius)) + 1;
    const std::uint64_t veinSeed = fieldSeed(seed, vein.salt);

    for (int cy = 0; cy <= ChunkHeight / Cell; ++cy) {
        for (int cz = floorDiv(minZ - reach, Cell);
             cz <= floorDiv(minZ + ChunkSize - 1 + reach, Cell); ++cz) {
            for (int cx = floorDiv(minX - reach, Cell);
                 cx <= floorDiv(minX + ChunkSize - 1 + reach, Cell); ++cx) {
                const std::uint32_t h = seededHash(veinSeed, cx, cy, cz);
                if (static_cast<float>(h & 0xffffU) / 65536.0f >= vein.chance)
                    continue;
                const float centerX = static_cast<float>(cx * Cell + ((h >> 16U) & 7U)) + 0.5f;
                const float centerY = static_cast<float>(cy * Cell + ((h >> 19U) & 7U)) + 0.5f;
                const float centerZ = static_cast<float>(cz * Cell + ((h >> 22U) & 7U)) + 0.5f;
                const float radius = lerp(vein.minRadius, vein.maxRadius,
                                          static_cast<float>((h >> 25U) & 127U) / 127.0f);
                const int span = static_cast<int>(std::ceil(radius)) + 1;

                for (int worldZ = std::max(minZ, static_cast<int>(centerZ) - span);
                     worldZ <= std::min(minZ + ChunkSize - 1, static_cast<int>(centerZ) + span);
                     ++worldZ) {
                    for (int worldX = std::max(minX, static_cast<int>(centerX) - span);
                         worldX <= std::min(minX + ChunkSize - 1, static_cast<int>(centerX) + span);
                         ++worldX) {
                        const int localX = worldX - minX;
                        const int localZ = worldZ - minZ;
                        const int surface = grid.at(localX, localZ).height;
                        for (int y = std::max(0, static_cast<int>(centerY) - span);
                             y <= std::min(ChunkHeight - 1, static_cast<int>(centerY) + span);
                             ++y) {
                            const int depth = surface - y;
                            if (depth < vein.minDepth || depth > vein.maxDepth)
                                continue;
                            const float dx = static_cast<float>(worldX) + 0.5f - centerX;
                            const float dy =
                                (static_cast<float>(y) + 0.5f - centerY) * vein.flatten;
                            const float dz = static_cast<float>(worldZ) + 0.5f - centerZ;
                            // Ragged edge: each block gets its own radius.
                            const float edge =
                                0.70f + 0.45f *
                                            static_cast<float>(
                                                seededHash(veinSeed, worldX, y, worldZ) & 0xffU) /
                                            255.0f;
                            if (dx * dx + dy * dy + dz * dz > radius * radius * edge)
                                continue;

                            const Block current = chunk.get(localX, y, localZ);
                            Block replacement = Block::Air;
                            if (current == Block::Stone || current == Block::Granite ||
                                current == Block::Diorite || current == Block::Andesite) {
                                replacement = vein.inStone;
                            } else if (current == Block::Tuff) {
                                replacement = depth > 55 ? vein.inDeepslate : vein.inStone;
                            } else if (current == Block::Deepslate)
                                replacement = vein.inDeepslate;
                            else if (current == Block::Dirt && vein.replacesDirt)
                                replacement = vein.inStone;
                            if (replacement != Block::Air) {
                                if (generatorVersion >=
                                        WorldSave::NaturalWorldBlocksGeneratorVersion &&
                                    vein.salt == 75 && replacement == Block::CopperOre &&
                                    static_cast<float>(seededHash(veinSeed ^ 0x7261776375707065ULL,
                                                                  worldX, y, worldZ) &
                                                       0xffffU) /
                                            65536.0f <
                                        0.025f) {
                                    replacement = Block::RawCopperBlock;
                                }
                                chunk.set(localX, y, localZ, replacement);
                            }
                        }
                    }
                }
            }
        }
    }
}

// Solid bottom layer, ragged over the next three layers. Caves never reach it.
void placeBedrock(Chunk& chunk, std::uint64_t seed) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            for (int y = 0; y < 4; ++y) {
                const float roll =
                    static_cast<float>(seededHash(fieldSeed(seed, 74), chunk.x * ChunkSize + localX,
                                                  y, chunk.z * ChunkSize + localZ) &
                                       0xffffU) /
                    65536.0f;
                if (y == 0 || roll < static_cast<float>(4 - y) * 0.25f) {
                    chunk.set(localX, y, localZ, Block::Bedrock);
                }
            }
        }
    }
}

void placeUnderground(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                      std::uint32_t generatorVersion) {
    if (generatorVersion >= WorldSave::CaveExpansionGeneratorVersion) {
        placeRockPatches(chunk, seed, grid, generatorVersion);
    }
    for (std::size_t i = 0; i < Veins.size(); ++i) {
        if (i >= 6 && generatorVersion < WorldSave::CaveExpansionGeneratorVersion)
            continue;
        // VANILLA_ORES: new worlds keep only the gravel pockets (salt 73) of this list.
        if (generatorVersion >= WorldSave::VanillaOreGeneratorVersion && Veins[i].salt != 73)
            continue;
        placeVeins(chunk, seed, grid, Veins[i], generatorVersion);
    }
    if (generatorVersion >= WorldSave::VanillaOreGeneratorVersion)
        vanillaores::place(chunk, seed, SeaY);
    placeBedrock(chunk, seed);
}

// ----- caves ----------------------------------------------------------------
//
// Cave generation is a list of "carvers" (see CaveCarvers below). A carver answers
// one question: "should the block at this height of this column become air?".
//
// TO ADD A NEW KIND OF CAVE:
//   1. (optional) add a noise field to CaveLattice and fill it in carveCaves();
//   2. write `bool carveMyCave(const CaveContext& context, int y)`;
//   3. add it to the CaveCarvers array.
// Nothing else needs to change.
//
// Lattice noise is sampled on a coarse 4-block grid aligned to world coordinates
// and interpolated per block: far fewer noise evaluations, and neighbouring
// chunks still agree exactly along their shared border.
struct CaveLattice {
    static constexpr int Step = 4;
    static constexpr int Columns = ChunkSize / Step + 1;
    static constexpr int Layers = ChunkHeight / Step + 1;
    static constexpr int Count = Columns * Columns * Layers;

    std::array<float, Count> tubeA{}; // tunnels: where both tube fields are ~0
    std::array<float, Count> tubeB{};
    std::array<float, Count> cavern{}; // big rounded rooms
    std::array<float, Count> hall{};   // wide, low galleries (squashed vertically)

    static int index(int i, int k, int j) {
        return (j * Columns + k) * Columns + i;
    }

    static float sample(const std::array<float, Count>& field, int localX, int y, int localZ) {
        const int i = localX / Step;
        const int k = localZ / Step;
        const int j = y / Step;
        const float tx = static_cast<float>(localX % Step) / Step;
        const float tz = static_cast<float>(localZ % Step) / Step;
        const float ty = static_cast<float>(y % Step) / Step;
        const auto at = [&](int di, int dk, int dj) {
            return field[static_cast<std::size_t>(index(i + di, k + dk, j + dj))];
        };
        const float c00 = lerp(at(0, 0, 0), at(1, 0, 0), tx);
        const float c10 = lerp(at(0, 1, 0), at(1, 1, 0), tx);
        const float c01 = lerp(at(0, 0, 1), at(1, 0, 1), tx);
        const float c11 = lerp(at(0, 1, 1), at(1, 1, 1), tx);
        return lerp(lerp(c00, c10, tz), lerp(c01, c11, tz), ty);
    }
};

// Per-column facts shared by all carvers.
struct CaveColumn {
    int surface;  // stored y of the ground
    float ravine; // 0 = no ravine here, up to 1 on the ravine's centre line
};

struct CaveContext {
    const CaveLattice& lattice;
    int localX;
    int localZ;
    const CaveColumn& column;

    int depthBelowSurface(int y) const {
        return column.surface - y;
    }
    // 0 at the surface, 1 at `range` blocks below it.
    float depthFraction(int y, float range) const {
        return std::clamp(static_cast<float>(depthBelowSurface(y)) / range, 0.0f, 1.0f);
    }
    float sample(const std::array<float, CaveLattice::Count>& field, int y) const {
        return CaveLattice::sample(field, localX, y, localZ);
    }
};

using CaveCarver = bool (*)(const CaveContext& context, int y);

// Winding tunnels; they get wider the deeper they run.
bool carveTunnel(const CaveContext& context, int y) {
    const float a = context.sample(context.lattice.tubeA, y);
    const float b = context.sample(context.lattice.tubeB, y);
    const float radius = 0.10f + 0.05f * context.depthFraction(y, 96.0f);
    return a * a + b * b < radius * radius;
}

// Large rooms: rare near the surface, more common and bigger with depth.
bool carveCavern(const CaveContext& context, int y) {
    if (context.depthBelowSurface(y) < 9)
        return false;
    const float threshold = 0.46f - 0.05f * context.depthFraction(y, 96.0f);
    return context.sample(context.lattice.cavern, y) > threshold;
}

// Wide, flat galleries with low ceilings. Only well below the surface.
bool carveHall(const CaveContext& context, int y) {
    if (context.depthBelowSurface(y) < 40)
        return false;
    return context.sample(context.lattice.hall, y) > 0.40f;
}

// Tall, narrow cracks that follow a curved line across the map. They have a
// V-shaped profile: widest in the middle of their height, closed at both ends.
bool carveRavine(const CaveContext& context, int y) {
    if (context.column.ravine <= 0.0f)
        return false;
    const int top = context.column.surface - 6;
    const int floor = context.column.surface - 70;
    if (y > top || y < floor || y < CaveFloor)
        return false;
    const float t = static_cast<float>(y - floor) / static_cast<float>(top - floor);
    const float profile = std::sin(t * 3.14159265f);
    return context.column.ravine > 1.0f - profile;
}

constexpr std::array<CaveCarver, 4> CaveCarvers{{carveTunnel, carveCavern, carveHall, carveRavine}};

// Ravine centre lines: the zero crossings of a slow noise field, kept only where
// a second, even slower field says "ravine country" so they stay fairly rare.
float ravineStrength(std::uint64_t seed, int worldX, int worldZ) {
    const float x = static_cast<float>(worldX);
    const float z = static_cast<float>(worldZ);
    const float country = perlin2(fieldSeed(seed, 27), x / 170.0f, z / 170.0f);
    if (country < 0.15f)
        return 0.0f;
    const float warp = perlin2(fieldSeed(seed, 28), x / 40.0f, z / 40.0f) * 9.0f;
    const float line = perlin2(fieldSeed(seed, 29), (x + warp) / 75.0f, (z - warp) / 75.0f);
    const float halfWidth = 0.028f * smoothStep(0.15f, 0.35f, country) + 0.004f;
    return std::clamp(1.0f - std::abs(line) / halfWidth, 0.0f, 1.0f);
}

void carveCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    // CAVE_FAST: the lattice only needs the layers up to the highest surface in the chunk.
    int highestSurface = 0;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            highestSurface = std::max(highestSurface, grid.at(localX, localZ).height);
        }
    }
    const int layersNeeded =
        std::min(CaveLattice::Layers, (highestSurface - 4) / CaveLattice::Step + 2);

    CaveLattice lattice;
    const Perlin3Sampler tubeA(fieldSeed(seed, 21));
    const Perlin3Sampler tubeB(fieldSeed(seed, 22));
    const Perlin3Sampler cavernLarge(fieldSeed(seed, 23));
    const Perlin3Sampler cavernDetail(fieldSeed(seed, 24));
    const Perlin3Sampler hallLarge(fieldSeed(seed, 25));
    const Perlin3Sampler hallDetail(fieldSeed(seed, 26));
    for (int j = 0; j < layersNeeded; ++j) {
        for (int k = 0; k < CaveLattice::Columns; ++k) {
            for (int i = 0; i < CaveLattice::Columns; ++i) {
                const float wx = static_cast<float>(chunk.x * ChunkSize + i * CaveLattice::Step);
                const float wy = static_cast<float>(j * CaveLattice::Step);
                const float wz = static_cast<float>(chunk.z * ChunkSize + k * CaveLattice::Step);
                const std::size_t at = static_cast<std::size_t>(CaveLattice::index(i, k, j));
                // Two independent fields; a tunnel is where both are close to zero.
                lattice.tubeA[at] = tubeA.sample(wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.tubeB[at] = tubeB.sample(wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.cavern[at] =
                    cavernLarge.sample(wx / 34.0f, wy / 18.0f, wz / 34.0f) * 0.75f +
                    cavernDetail.sample(wx / 15.0f, wy / 9.0f, wz / 15.0f) * 0.25f;
                // Small vertical scale: the field changes fast with height, so the
                // regions where it is high are thin horizontal slabs.
                lattice.hall[at] = hallLarge.sample(wx / 46.0f, wy / 6.0f, wz / 46.0f) * 0.8f +
                                   hallDetail.sample(wx / 20.0f, wy / 5.0f, wz / 20.0f) * 0.2f;
            }
        }
    }

    // Which carvers can possibly fire inside each 4x4x4 lattice cell. The limits are the
    // extreme values the carvers accept (tunnel radius <= 0.15, cavern > 0.41, hall > 0.40),
    // widened a little to stay safe against rounding of the interpolation.
    struct CellFlags {
        bool tunnel;
        bool cavern;
        bool hall;
    };
    constexpr float Slack = 1.0e-4f;
    constexpr int CellsPerSide = ChunkSize / CaveLattice::Step;
    std::array<CellFlags, CellsPerSide * CellsPerSide * CaveLattice::Layers> cells{};
    for (int j = 0; j < layersNeeded - 1; ++j) {
        for (int k = 0; k < CellsPerSide; ++k) {
            for (int i = 0; i < CellsPerSide; ++i) {
                float lowA = 1.0e9f, highA = -1.0e9f, lowB = 1.0e9f, highB = -1.0e9f;
                float highCavern = -1.0e9f, highHall = -1.0e9f;
                for (int dj = 0; dj <= 1; ++dj) {
                    for (int dk = 0; dk <= 1; ++dk) {
                        for (int di = 0; di <= 1; ++di) {
                            const std::size_t at = static_cast<std::size_t>(
                                CaveLattice::index(i + di, k + dk, j + dj));
                            lowA = std::min(lowA, lattice.tubeA[at]);
                            highA = std::max(highA, lattice.tubeA[at]);
                            lowB = std::min(lowB, lattice.tubeB[at]);
                            highB = std::max(highB, lattice.tubeB[at]);
                            highCavern = std::max(highCavern, lattice.cavern[at]);
                            highHall = std::max(highHall, lattice.hall[at]);
                        }
                    }
                }
                CellFlags& flags =
                    cells[static_cast<std::size_t>((j * CellsPerSide + k) * CellsPerSide + i)];
                flags.tunnel = !(lowA >= 0.15f + Slack || highA <= -0.15f - Slack ||
                                 lowB >= 0.15f + Slack || highB <= -0.15f - Slack);
                flags.cavern = highCavern > 0.41f - Slack;
                flags.hall = highHall > 0.40f - Slack;
            }
        }
    }

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int surface = grid.at(localX, localZ).height;
            const CaveColumn column{surface, ravineStrength(seed, worldX, worldZ)};
            const CaveContext context{lattice, localX, localZ, column};
            const int cellX = localX / CaveLattice::Step;
            const int cellZ = localZ / CaveLattice::Step;
            // Keep a few blocks of rock under the grass and a solid floor at the bottom.
            for (int y = CaveFloor; y <= surface - 4; ++y) {
                const CellFlags& flags = cells[static_cast<std::size_t>(
                    ((y / CaveLattice::Step) * CellsPerSide + cellZ) * CellsPerSide + cellX)];
                // Same four carvers as before; a carver that cannot fire here is skipped.
                if ((flags.tunnel && carveTunnel(context, y)) ||
                    (flags.cavern && carveCavern(context, y)) ||
                    (flags.hall && carveHall(context, y)) ||
                    (column.ravine > 0.0f && carveRavine(context, y))) {
                    chunk.set(localX, y, localZ, Block::Air);
                }
            }
        }
    }
}

// ----- caves v2 (CAVE_V2) ---------------------------------------------------
//
// Used for generator version 12 and newer; older worlds keep carveCaves() above.
// Same idea as before (a list of carvers on a 4-block lattice), but:
//   * rooms: lower threshold, larger scale, plus vertical pillars of rock inside them
//   * tunnels: their radius changes along the tunnel (CaveLatticeV2::tubeWidth)
//   * noodles: a second, thinner tunnel network
//   * entrances: where `entrance` is set the caves may reach the surface
// The numbers below are shared by the carvers and by the "can this carver fire in
// this cell" test, so change them here only.
namespace CaveV2 {
constexpr float TubeBase = 0.075f;  // tunnel radius (in noise units) at the surface...
constexpr float TubeDeepen = 0.03f; // ...plus this much at 96 blocks depth...
constexpr float TubeWiden = 0.05f;  // ...plus up to this much where tubeWidth is high
constexpr float TubeMax = TubeBase + TubeDeepen + TubeWiden;
constexpr float NoodleRadius = 0.055f;
constexpr float CavernBase = 0.36f;   // room threshold near the surface
constexpr float CavernDeepen = 0.05f; // lowered by this much at 96 blocks depth
constexpr float PillarLimit = 0.30f;  // rooms are not carved where pillar >= this
constexpr float HallThreshold = 0.37f;
constexpr int HallMinDepth = 30;
constexpr int CavernMinDepth = 9;
constexpr int CavernEntranceDepth = 2;
constexpr int NoodleMinDepth = 6;
} // namespace CaveV2

// ----- cave tuning (CAVES_BIGGER) ---------------------------------------------------
//
// The numbers that decide how big the CAVE_V2 caves are. Each generator version uses the table it
// was made with (a chunk is always generated with the table of its world), so old worlds do not
// change. The table is chosen when the caves of a chunk are carved (CaveTuningScope).
struct CaveTuning {
    float tubeBase;   // tunnel radius (noise units) at the surface...
    float tubeDeepen; // ...plus this at 96 blocks depth...
    float tubeWiden;  // ...plus up to this where tubeWidth is high
    float noodleRadius;
    float cavernBase;   // room threshold near the surface...
    float cavernDeepen; // ...lowered by this at 96 blocks depth
    float pillarLimit;  // rooms are not carved where the pillar noise is above this
    float hallThreshold;
    float roomScaleXZ; // the noise of the rooms and halls is stretched by these factors
    float roomScaleY;
};

constexpr CaveTuning ClassicCaves{CaveV2::TubeBase,
                                  CaveV2::TubeDeepen,
                                  CaveV2::TubeWiden,
                                  CaveV2::NoodleRadius,
                                  CaveV2::CavernBase,
                                  CaveV2::CavernDeepen,
                                  CaveV2::PillarLimit,
                                  CaveV2::HallThreshold,
                                  1.0f,
                                  1.0f};
constexpr CaveTuning BiggerCaves{0.090f, 0.04f, 0.06f, 0.060f, 0.32f,
                                 0.06f,  0.32f, 0.33f, 1.45f,  1.3f};

inline const CaveTuning*& activeCaveTuning() {
    static thread_local const CaveTuning* tuning = &ClassicCaves;
    return tuning;
}

inline const CaveTuning& caveTuning() {
    return *activeCaveTuning();
}

struct CaveTuningScope {
    explicit CaveTuningScope(std::uint32_t generatorVersion) : previous(activeCaveTuning()) {
        activeCaveTuning() = generatorVersion >= WorldSave::BiggerCavesGeneratorVersion
                                 ? &BiggerCaves
                                 : &ClassicCaves;
    }
    ~CaveTuningScope() {
        activeCaveTuning() = previous;
    }
    CaveTuningScope(const CaveTuningScope&) = delete;
    CaveTuningScope& operator=(const CaveTuningScope&) = delete;

  private:
    const CaveTuning* previous;
};

struct CaveLatticeV2 {
    std::array<float, CaveLattice::Count> tubeA{};
    std::array<float, CaveLattice::Count> tubeB{};
    std::array<float, CaveLattice::Count> tubeWidth{};
    std::array<float, CaveLattice::Count> cavern{};
    std::array<float, CaveLattice::Count> pillar{};
    std::array<float, CaveLattice::Count> noodleA{};
    std::array<float, CaveLattice::Count> noodleB{};
    std::array<float, CaveLattice::Count> hall{};
};

struct CaveContextV2 {
    const CaveLatticeV2& lattice;
    int localX;
    int localZ;
    int surface;
    bool entrance; // caves may open onto the surface in this column
    bool expanded;

    int depthBelowSurface(int y) const {
        return surface - y;
    }
    float depthFraction(int y) const {
        return std::clamp(static_cast<float>(depthBelowSurface(y)) / 96.0f, 0.0f, 1.0f);
    }
    float sample(const std::array<float, CaveLattice::Count>& field, int y) const {
        return CaveLattice::sample(field, localX, y, localZ);
    }
};

bool carveTunnelV2(const CaveContextV2& context, int y) {
    const float a = context.sample(context.lattice.tubeA, y);
    const float b = context.sample(context.lattice.tubeB, y);
    const float width =
        std::clamp(0.9f * context.sample(context.lattice.tubeWidth, y) + 0.5f, 0.0f, 1.0f);
    const CaveTuning& tuning = caveTuning();
    const float radius = tuning.tubeBase + tuning.tubeDeepen * context.depthFraction(y) +
                         tuning.tubeWiden * width + (context.expanded ? 0.025f : 0.0f);
    return a * a + b * b < radius * radius;
}

bool carveNoodleV2(const CaveContextV2& context, int y) {
    if (context.depthBelowSurface(y) < (context.entrance ? 0 : CaveV2::NoodleMinDepth)) {
        return false;
    }
    const float a = context.sample(context.lattice.noodleA, y);
    const float b = context.sample(context.lattice.noodleB, y);
    const float radius = caveTuning().noodleRadius * (context.expanded ? 1.18f : 1.0f);
    return a * a + b * b < radius * radius;
}

bool carveCavernV2(const CaveContextV2& context, int y) {
    const int minDepth = context.entrance ? CaveV2::CavernEntranceDepth : CaveV2::CavernMinDepth;
    if (context.depthBelowSurface(y) < minDepth)
        return false;
    const CaveTuning& tuning = caveTuning();
    const float threshold = tuning.cavernBase - tuning.cavernDeepen * context.depthFraction(y) -
                            (context.expanded ? 0.035f : 0.0f);
    return context.sample(context.lattice.cavern, y) > threshold &&
           context.sample(context.lattice.pillar, y) < tuning.pillarLimit;
}

bool carveHallV2(const CaveContextV2& context, int y) {
    if (context.depthBelowSurface(y) < CaveV2::HallMinDepth)
        return false;
    return context.sample(context.lattice.hall, y) >
           caveTuning().hallThreshold - (context.expanded ? 0.025f : 0.0f);
}

// Same V-shaped ravine profile as carveRavine().
bool carveRavineV2(float ravine, int surface, int y) {
    if (ravine <= 0.0f)
        return false;
    const int top = surface - 6;
    const int floor = surface - 70;
    if (y > top || y < floor || y < CaveFloor)
        return false;
    const float t = static_cast<float>(y - floor) / static_cast<float>(top - floor);
    return ravine > 1.0f - std::sin(t * 3.14159265f);
}

void carveCavesV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                  std::uint32_t generatorVersion) {
    const bool expanded = generatorVersion >= WorldSave::CaveExpansionGeneratorVersion;
    const CaveTuningScope tuningScope(generatorVersion); // CAVES_BIGGER
    const CaveTuning& tuning = caveTuning();
    int highestSurface = 0;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            highestSurface = std::max(highestSurface, grid.at(localX, localZ).height);
        }
    }
    // Entrance columns carve up to the surface itself, so one more lattice layer.
    const int layersNeeded = std::min(CaveLattice::Layers, highestSurface / CaveLattice::Step + 2);

    CaveLatticeV2 lattice;
    const Perlin3Sampler tubeA(fieldSeed(seed, 21));
    const Perlin3Sampler tubeB(fieldSeed(seed, 22));
    const Perlin3Sampler tubeWidth(fieldSeed(seed, 140));
    const Perlin3Sampler cavernLarge(fieldSeed(seed, 23));
    const Perlin3Sampler cavernDetail(fieldSeed(seed, 24));
    const Perlin3Sampler pillar(fieldSeed(seed, 141));
    const Perlin3Sampler noodleA(fieldSeed(seed, 142));
    const Perlin3Sampler noodleB(fieldSeed(seed, 143));
    const Perlin3Sampler hallLarge(fieldSeed(seed, 25));
    const Perlin3Sampler hallDetail(fieldSeed(seed, 26));
    for (int j = 0; j < layersNeeded; ++j) {
        for (int k = 0; k < CaveLattice::Columns; ++k) {
            for (int i = 0; i < CaveLattice::Columns; ++i) {
                const float wx = static_cast<float>(chunk.x * ChunkSize + i * CaveLattice::Step);
                const float wy = static_cast<float>(j * CaveLattice::Step);
                const float wz = static_cast<float>(chunk.z * ChunkSize + k * CaveLattice::Step);
                const std::size_t at = static_cast<std::size_t>(CaveLattice::index(i, k, j));
                lattice.tubeA[at] = tubeA.sample(wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.tubeB[at] = tubeB.sample(wx / 26.0f, wy / 17.0f, wz / 26.0f);
                lattice.tubeWidth[at] = tubeWidth.sample(wx / 70.0f, wy / 50.0f, wz / 70.0f);
                lattice.cavern[at] = cavernLarge.sample(wx / (48.0f * tuning.roomScaleXZ),
                                                        wy / (26.0f * tuning.roomScaleY),
                                                        wz / (48.0f * tuning.roomScaleXZ)) *
                                         0.8f +
                                     cavernDetail.sample(wx / (20.0f * tuning.roomScaleXZ),
                                                         wy / (12.0f * tuning.roomScaleY),
                                                         wz / (20.0f * tuning.roomScaleXZ)) *
                                         0.2f;
                // Tall, thin vertical scale: the rock columns left inside big rooms.
                lattice.pillar[at] = pillar.sample(wx / 11.0f, wy / 70.0f, wz / 11.0f);
                lattice.noodleA[at] = noodleA.sample(wx / 15.0f, wy / 10.0f, wz / 15.0f);
                lattice.noodleB[at] = noodleB.sample(wx / 15.0f, wy / 10.0f, wz / 15.0f);
                lattice.hall[at] = hallLarge.sample(wx / (46.0f * tuning.roomScaleXZ),
                                                    wy / (6.0f * tuning.roomScaleY),
                                                    wz / (46.0f * tuning.roomScaleXZ)) *
                                       0.8f +
                                   hallDetail.sample(wx / (20.0f * tuning.roomScaleXZ),
                                                     wy / (5.0f * tuning.roomScaleY),
                                                     wz / (20.0f * tuning.roomScaleXZ)) *
                                       0.2f;
            }
        }
    }

    // Which carvers can possibly fire inside each 4x4x4 lattice cell (trilinear
    // interpolation never leaves the range of the 8 corner values).
    struct CellFlags {
        bool tunnel;
        bool noodle;
        bool cavern;
        bool hall;
    };
    constexpr float Slack = 1.0e-4f;
    constexpr int CellsPerSide = ChunkSize / CaveLattice::Step;
    std::array<CellFlags, CellsPerSide * CellsPerSide * CaveLattice::Layers> cells{};
    const auto tubeCanFire = [](float lowA, float highA, float lowB, float highB, float radius) {
        return !(lowA >= radius + Slack || highA <= -radius - Slack || lowB >= radius + Slack ||
                 highB <= -radius - Slack);
    };
    for (int j = 0; j < layersNeeded - 1; ++j) {
        for (int k = 0; k < CellsPerSide; ++k) {
            for (int i = 0; i < CellsPerSide; ++i) {
                float lowA = 1.0e9f, highA = -1.0e9f, lowB = 1.0e9f, highB = -1.0e9f;
                float lowNA = 1.0e9f, highNA = -1.0e9f, lowNB = 1.0e9f, highNB = -1.0e9f;
                float highCavern = -1.0e9f, highHall = -1.0e9f;
                for (int dj = 0; dj <= 1; ++dj) {
                    for (int dk = 0; dk <= 1; ++dk) {
                        for (int di = 0; di <= 1; ++di) {
                            const std::size_t at = static_cast<std::size_t>(
                                CaveLattice::index(i + di, k + dk, j + dj));
                            lowA = std::min(lowA, lattice.tubeA[at]);
                            highA = std::max(highA, lattice.tubeA[at]);
                            lowB = std::min(lowB, lattice.tubeB[at]);
                            highB = std::max(highB, lattice.tubeB[at]);
                            lowNA = std::min(lowNA, lattice.noodleA[at]);
                            highNA = std::max(highNA, lattice.noodleA[at]);
                            lowNB = std::min(lowNB, lattice.noodleB[at]);
                            highNB = std::max(highNB, lattice.noodleB[at]);
                            highCavern = std::max(highCavern, lattice.cavern[at]);
                            highHall = std::max(highHall, lattice.hall[at]);
                        }
                    }
                }
                CellFlags& flags =
                    cells[static_cast<std::size_t>((j * CellsPerSide + k) * CellsPerSide + i)];
                flags.tunnel = tubeCanFire(lowA, highA, lowB, highB,
                                           tuning.tubeBase + tuning.tubeDeepen + tuning.tubeWiden +
                                               (expanded ? 0.025f : 0.0f));
                flags.noodle = tubeCanFire(lowNA, highNA, lowNB, highNB,
                                           tuning.noodleRadius * (expanded ? 1.18f : 1.0f));
                flags.cavern = highCavern > tuning.cavernBase - tuning.cavernDeepen -
                                                (expanded ? 0.035f : 0.0f) - Slack;
                flags.hall = highHall > tuning.hallThreshold - (expanded ? 0.025f : 0.0f) - Slack;
            }
        }
    }

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const Column& column = grid.at(localX, localZ);
            const int surface = column.height;

            // Entrances: only on dry land away from rivers, and never where a tree,
            // bush, boulder or cactus stands on the surface (they are placed first).
            bool entrance = false;
            if (surface > SeaY + 2 && column.river <= 0.0f &&
                perlin2(fieldSeed(seed, 144), static_cast<float>(worldX) / 52.0f,
                        static_cast<float>(worldZ) / 52.0f) > 0.12f) {
                entrance = surface + 1 >= ChunkHeight ||
                           chunk.get(localX, surface + 1, localZ) == Block::Air;
            }

            const float ravine = ravineStrength(seed, worldX, worldZ);
            const CaveContextV2 context{lattice, localX, localZ, surface, entrance, expanded};
            const int cellX = localX / CaveLattice::Step;
            const int cellZ = localZ / CaveLattice::Step;
            const int top = entrance ? surface : surface - 4;
            for (int y = CaveFloor; y <= top; ++y) {
                const CellFlags& flags = cells[static_cast<std::size_t>(
                    ((y / CaveLattice::Step) * CellsPerSide + cellZ) * CellsPerSide + cellX)];
                if ((flags.tunnel && carveTunnelV2(context, y)) ||
                    (flags.noodle && carveNoodleV2(context, y)) ||
                    (flags.cavern && carveCavernV2(context, y)) ||
                    (flags.hall && carveHallV2(context, y)) ||
                    (ravine > 0.0f && carveRavineV2(ravine, surface, y))) {
                    chunk.set(localX, y, localZ, Block::Air);
                }
            }
        }
    }
}

// ----- grand caves (GRAND_CAVES) ---------------------------------------------
//
// A huge chamber deep under the ground, reached through a small winding tunnel that
// starts as a hole in the surface. Everything is derived from (seed, 128x128 region),
// so each chunk recomputes the same cave and only carves the part that touches it.
constexpr int GrandRegion = 128;
constexpr float GrandMaxLength = 108.0f; // longest entrance tunnel (horizontal)

struct GrandCave {
    bool valid{false};
    float cx{0}, cy{0}, cz{0}; // chamber centre
    float rx{0}, ry{0}, rz{0}; // chamber radii
    float sx{0}, sy{0}, sz{0}; // tunnel start (a hole in the ground)
    float ex{0}, ey{0}, ez{0}; // tunnel end (inside the chamber, near its floor)
    float phase{0};            // decorrelates the tunnel's windings between caves
};

GrandCave computeGrandCave(std::uint64_t seed, int regionX, int regionZ,
                           std::uint32_t generatorVersion) {
    GrandCave cave;
    const std::uint32_t h = seededHash(fieldSeed(seed, 150), regionX, 0, regionZ);
    if ((h & 0xffU) >= 85U)
        return cave; // roughly one region in three
    const std::uint32_t g = seededHash(fieldSeed(seed, 151), regionX, 1, regionZ);

    const int centerX = regionX * GrandRegion + 36 + static_cast<int>((h >> 8U) % 56U);
    const int centerZ = regionZ * GrandRegion + 36 + static_cast<int>((h >> 14U) % 56U);
    if (std::abs(centerX - SpawnX) < 70 && std::abs(centerZ - SpawnZ) < 70)
        return cave;

    cave.cx = static_cast<float>(centerX);
    cave.cz = static_cast<float>(centerZ);
    const float caveScale =
        generatorVersion >= WorldSave::CaveExpansionGeneratorVersion ? 1.30f : 1.0f;
    cave.rx = (20.0f + static_cast<float>((h >> 20U) & 15U) * 1.1f) * caveScale;
    cave.rz = (20.0f + static_cast<float>((h >> 24U) & 15U) * 1.1f) * caveScale;
    cave.ry = (9.0f + static_cast<float>((h >> 28U) & 15U) * 0.9f) * caveScale;
    cave.phase = static_cast<float>(g >> 24U);
    const float length =
        (70.0f + static_cast<float>((g >> 10U) & 31U) * 1.2f) *
        (generatorVersion >= WorldSave::CaveExpansionGeneratorVersion ? 1.12f : 1.0f);
    const int topDepth = 12 + static_cast<int>((g >> 15U) % 8U);

    // The roof must stay under the lowest ground above the chamber.
    int lowestGround = 1 << 20;
    for (int i = 0; i < 9; ++i) {
        const float angle = static_cast<float>(i) * 0.785398f;
        const float k = i == 8 ? 0.0f : 0.92f;
        const int px = static_cast<int>(std::lround(cave.cx + std::cos(angle) * cave.rx * k));
        const int pz = static_cast<int>(std::lround(cave.cz + std::sin(angle) * cave.rz * k));
        const Column column = sampleColumn(seed, px, pz, generatorVersion);
        if (column.height <= SeaY + 4)
            return cave; // no giant caves under the sea
        lowestGround = std::min(lowestGround, column.height);
    }
    cave.cy = static_cast<float>(lowestGround - topDepth) - cave.ry;
    if (cave.cy - cave.ry < static_cast<float>(CaveFloor + 6))
        return cave;

    // Entrance: try three directions, take the first that starts on dry land.
    const float baseAngle = static_cast<float>((g & 0x3ffU)) / 1024.0f * 6.2831853f;
    for (int attempt = 0; attempt < 3; ++attempt) {
        const float angle = baseAngle + static_cast<float>(attempt) * 2.0943951f;
        const int startX = static_cast<int>(std::lround(cave.cx + std::cos(angle) * length));
        const int startZ = static_cast<int>(std::lround(cave.cz + std::sin(angle) * length));
        if (std::abs(startX - SpawnX) < 14 && std::abs(startZ - SpawnZ) < 14)
            continue;
        const Column start = sampleColumn(seed, startX, startZ, generatorVersion);
        if (start.height <= SeaY + 3 || start.river > 0.0f)
            continue;
        cave.sx = static_cast<float>(startX);
        cave.sz = static_cast<float>(startZ);
        cave.sy = static_cast<float>(start.height) + 1.0f;
        cave.ex = cave.cx + std::cos(angle) * cave.rx * 0.45f;
        cave.ez = cave.cz + std::sin(angle) * cave.rz * 0.45f;
        cave.ey = cave.cy - cave.ry * 0.55f;
        cave.valid = true;
        return cave;
    }
    return cave;
}

// The same region is asked for by many chunks; remember the last few answers.
GrandCave grandCaveInRegion(std::uint64_t seed, int regionX, int regionZ,
                            std::uint32_t generatorVersion) {
    struct Entry {
        bool used{false};
        std::uint64_t seed{0};
        int regionX{0};
        int regionZ{0};
        GrandCave cave;
    };
    static thread_local std::array<Entry, 8> cache{};
    static thread_local std::size_t nextEntry = 0;
    for (const Entry& entry : cache) {
        if (entry.used && entry.seed == seed && entry.regionX == regionX &&
            entry.regionZ == regionZ) {
            return entry.cave;
        }
    }
    Entry& entry = cache[nextEntry];
    nextEntry = (nextEntry + 1) % cache.size();
    entry.used = true;
    entry.seed = seed;
    entry.regionX = regionX;
    entry.regionZ = regionZ;
    entry.cave = computeGrandCave(seed, regionX, regionZ, generatorVersion);
    return entry.cave;
}

// Clears a ball of rock (never above the ground). `clearAbove` also removes anything
// standing on the ground over the ball: that is how the hole at the surface stays
// free of trees and plants.
void carveBall(Chunk& chunk, const ColumnGrid& grid, float x, float y, float z, float radius,
               bool clearAbove) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ)
        return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - radius)));
    const int toY = std::min(ChunkHeight - 1, static_cast<int>(std::ceil(y + radius)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = static_cast<float>(minX + localX) - x;
            const float dz = static_cast<float>(minZ + localZ) - z;
            const int ground = grid.at(localX, localZ).height;
            if (clearAbove && dx * dx + dz * dz <= (radius + 1.5f) * (radius + 1.5f)) {
                for (int yy = ground + 1; yy <= std::min(ChunkHeight - 1, ground + 14); ++yy) {
                    chunk.set(localX, yy, localZ, Block::Air);
                }
            }
            for (int yy = fromY; yy <= std::min(toY, ground); ++yy) {
                const float dy = static_cast<float>(yy) - y;
                if (dx * dx + dy * dy + dz * dz <= radius * radius) {
                    chunk.set(localX, yy, localZ, Block::Air);
                }
            }
        }
    }
}

void carveGrandChamber(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                       const GrandCave& cave) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const float margin = 1.3f; // walls wobble outwards by up to ~25%
    const int fromX = std::max(0, static_cast<int>(std::floor(cave.cx - cave.rx * margin)) - minX);
    const int toX =
        std::min(ChunkSize - 1, static_cast<int>(std::ceil(cave.cx + cave.rx * margin)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(cave.cz - cave.rz * margin)) - minZ);
    const int toZ =
        std::min(ChunkSize - 1, static_cast<int>(std::ceil(cave.cz + cave.rz * margin)) - minZ);
    if (fromX > toX || fromZ > toZ)
        return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(cave.cy - cave.ry * margin)));
    const int toY =
        std::min(ChunkHeight - 1, static_cast<int>(std::ceil(cave.cy + cave.ry * margin)));

    const Perlin3Sampler wall(fieldSeed(seed, 152));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float worldX = static_cast<float>(minX + localX);
            const float worldZ = static_cast<float>(minZ + localZ);
            const float dx = (worldX - cave.cx) / cave.rx;
            const float dz = (worldZ - cave.cz) / cave.rz;
            if (dx * dx + dz * dz > margin * margin)
                continue;
            // Columns of rock left standing between floor and ceiling.
            const bool pillar =
                perlin2(fieldSeed(seed, 153), worldX / 9.0f, worldZ / 9.0f) > 0.42f &&
                dx * dx + dz * dz < 0.55f;
            const int ceiling = grid.at(localX, localZ).height - 6; // never breach the ground
            for (int y = fromY; y <= std::min(toY, ceiling); ++y) {
                float dy = (static_cast<float>(y) - cave.cy) / cave.ry;
                if (dy < 0.0f)
                    dy *= 1.25f; // flatter floor than ceiling
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                if (distance > margin)
                    continue;
                const float bumps =
                    wall.sample(worldX / 11.0f, static_cast<float>(y) / 8.0f, worldZ / 11.0f);
                if (distance >= 1.0f + 0.22f * bumps)
                    continue;
                if (pillar && dy > -0.85f && dy < 0.9f)
                    continue;
                chunk.set(localX, y, localZ, Block::Air);
            }
        }
    }
}

void carveGrandEntrance(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                        const GrandCave& cave, std::uint32_t generatorVersion) {
    const float spanX = cave.ex - cave.sx;
    const float spanZ = cave.ez - cave.sz;
    const float spanY = cave.ey - cave.sy;
    const float flat = std::sqrt(spanX * spanX + spanZ * spanZ);
    const float perpX = -spanZ / flat;
    const float perpZ = spanX / flat;
    const int steps = static_cast<int>(std::sqrt(flat * flat + spanY * spanY)) + 1;
    for (int i = 0; i <= steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        const float sway = std::sin(t * 3.14159265f);
        const float side =
            perlin2(fieldSeed(seed, 154), t * 4.5f + cave.phase, cave.phase * 0.37f) * 9.0f * sway;
        const float bob =
            perlin2(fieldSeed(seed, 155), t * 6.0f + cave.phase, cave.phase * 0.53f) * 2.5f * sway;
        const float x = cave.sx + spanX * t + perpX * side;
        const float z = cave.sz + spanZ * t + perpZ * side;
        const float y = cave.sy + spanY * t + bob;
        // A narrow hole at the surface that widens towards the chamber.
        float radius =
            (1.9f + 1.8f * t) *
                (generatorVersion >= WorldSave::CaveExpansionGeneratorVersion ? 1.25f : 1.0f) +
            0.5f * perlin2(fieldSeed(seed, 156), t * 7.0f + cave.phase, 1.7f);
        if (generatorVersion >= WorldSave::EntranceGeneratorVersion) { // LUSH_ENTRANCES
            // A wide funnel at the surface that narrows into the tunnel (t = 0 .. 0.2).
            const float u = std::clamp(t / 0.20f, 0.0f, 1.0f);
            radius *= 1.0f + 1.15f * (1.0f - u * u * (3.0f - 2.0f * u));
        }
        carveBall(chunk, grid, x, y, z, radius,
                  t < (generatorVersion >= WorldSave::EntranceGeneratorVersion ? 0.16f : 0.08f));
    }
}

void carveGrandCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int reach = static_cast<int>(GrandMaxLength * 1.12f) + 70;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            // Cheap rejection before the (cached) terrain lookups.
            const std::uint32_t h = seededHash(fieldSeed(seed, 150), regionX, 0, regionZ);
            if ((h & 0xffU) >= 85U)
                continue;
            const GrandCave cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
            if (!cave.valid)
                continue;
            carveGrandChamber(chunk, seed, grid, cave);
            carveGrandEntrance(chunk, seed, grid, cave, generatorVersion);
        }
    }
}

// ----- underground water (AQUIFERS) -------------------------------------------
//
// The deep underground is split into irregular cells: one jittered point per
// 48 x 28 x 48 block cell. A point is "wet" or dry; a wet point has a water level.
// Each cave-air block belongs to its nearest point and is flooded when its height is
// at or below that point's level. Where the two nearest points disagree about this
// block (water for one, air for the other) the air becomes rock instead, so water is
// always sealed in. Only a pure function of (seed, position), so every chunk agrees.
namespace Aquifer {
constexpr int CellX = 48;
constexpr int CellY = 28;
constexpr int CellZ = 48;
constexpr int MaxY = 84;                 // deeper than the grand caves and their entrances
constexpr int SurfaceMargin = 12;        // never this close to the ground
constexpr float BarrierWidth = 0.065f;   // in cell units: about 2.5 blocks of rock
constexpr std::uint32_t WetChance = 100; // out of 256: roughly 4 cells in 10
constexpr int LavaTopY = 22;             // LAVA: wet cells at or below this stored height hold lava
} // namespace Aquifer

struct AquiferPoint {
    float x{0}, y{0}, z{0};
    int level{0};
    bool wet{false};
};

void carveAquifers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                   std::uint32_t generatorVersion) { // LAVA
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int firstI = floorDiv(minX, Aquifer::CellX) - 1;
    const int lastI = floorDiv(minX + ChunkSize - 1, Aquifer::CellX) + 1;
    const int firstK = floorDiv(minZ, Aquifer::CellZ) - 1;
    const int lastK = floorDiv(minZ + ChunkSize - 1, Aquifer::CellZ) + 1;
    const int firstJ = floorDiv(CaveFloor, Aquifer::CellY) - 1;
    const int lastJ = floorDiv(Aquifer::MaxY, Aquifer::CellY) + 1;
    const int countI = lastI - firstI + 1;
    const int countK = lastK - firstK + 1;
    const int countJ = lastJ - firstJ + 1;
    constexpr int MaxPoints = 4 * 4 * 6;
    if (countI * countK * countJ > MaxPoints)
        return;

    // Points for every cell that can matter to this chunk, computed once.
    std::array<AquiferPoint, MaxPoints> points{};
    bool anyWet = false;
    for (int j = 0; j < countJ; ++j) {
        for (int k = 0; k < countK; ++k) {
            for (int i = 0; i < countI; ++i) {
                const int cellI = firstI + i;
                const int cellJ = firstJ + j;
                const int cellK = firstK + k;
                const std::uint32_t h = seededHash(fieldSeed(seed, 160), cellI, cellJ, cellK);
                const std::uint32_t g = seededHash(fieldSeed(seed, 161), cellI, cellJ, cellK);
                AquiferPoint& point =
                    points[static_cast<std::size_t>((j * countK + k) * countI + i)];
                point.x = (static_cast<float>(cellI) + 0.15f +
                           0.7f * static_cast<float>(h & 0x3ffU) / 1023.0f) *
                          Aquifer::CellX;
                point.y = (static_cast<float>(cellJ) + 0.15f +
                           0.7f * static_cast<float>((h >> 10U) & 0x3ffU) / 1023.0f) *
                          Aquifer::CellY;
                point.z = (static_cast<float>(cellK) + 0.15f +
                           0.7f * static_cast<float>((h >> 20U) & 0x3ffU) / 1023.0f) *
                          Aquifer::CellZ;
                point.wet = (g & 0xffU) < Aquifer::WetChance;
                // Level: from a little below to a little above the point's own height.
                point.level =
                    static_cast<int>(std::floor(point.y)) + static_cast<int>((g >> 8U) % 19U) - 10;
                anyWet = anyWet || point.wet;
            }
        }
    }
    if (!anyWet)
        return;

    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int surface = grid.at(localX, localZ).height;
            const int top = std::min(Aquifer::MaxY, surface - Aquifer::SurfaceMargin);
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int baseI = floorDiv(worldX, Aquifer::CellX);
            const int baseK = floorDiv(worldZ, Aquifer::CellZ);
            for (int y = CaveFloor; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::Air)
                    continue;
                const int baseJ = floorDiv(y, Aquifer::CellY);
                // Distance (in cell units) to each of the 27 surrounding points.
                std::array<const AquiferPoint*, 27> near{};
                std::array<float, 27> distances{};
                int nearest = 0;
                int count = 0;
                for (int dj = -1; dj <= 1; ++dj) {
                    for (int dk = -1; dk <= 1; ++dk) {
                        for (int di = -1; di <= 1; ++di) {
                            const AquiferPoint& point = points[static_cast<std::size_t>(
                                ((baseJ + dj - firstJ) * countK + (baseK + dk - firstK)) * countI +
                                (baseI + di - firstI))];
                            const float dx =
                                (static_cast<float>(worldX) - point.x) / Aquifer::CellX;
                            const float dy = (static_cast<float>(y) - point.y) / Aquifer::CellY;
                            const float dz =
                                (static_cast<float>(worldZ) - point.z) / Aquifer::CellZ;
                            near[static_cast<std::size_t>(count)] = &point;
                            distances[static_cast<std::size_t>(count)] =
                                dx * dx + dy * dy + dz * dz;
                            if (distances[static_cast<std::size_t>(count)] <
                                distances[static_cast<std::size_t>(nearest)]) {
                                nearest = count;
                            }
                            ++count;
                        }
                    }
                }
                const AquiferPoint& owner = *near[static_cast<std::size_t>(nearest)];
                const bool water = owner.wet && y <= owner.level;
                // Rock wherever ANY other nearby point (not just the second nearest, so
                // that corners where three cells meet are sealed too) disagrees about
                // this block and is almost as close as the owner.
                const float ownerDistance = std::sqrt(distances[static_cast<std::size_t>(nearest)]);
                bool barrier = false;
                bool anyWater = water;
                for (int c = 0; c < count; ++c) {
                    if (c == nearest)
                        continue;
                    const AquiferPoint& other = *near[static_cast<std::size_t>(c)];
                    const bool otherWater = other.wet && y <= other.level;
                    anyWater = anyWater || otherWater;
                    if (otherWater != water &&
                        std::sqrt(distances[static_cast<std::size_t>(c)]) - ownerDistance <
                            Aquifer::BarrierWidth) {
                        barrier = true;
                    }
                }
                if (!anyWater)
                    continue; // dry on every side: leave the cave as it is
                if (barrier) {
                    chunk.set(localX, y, localZ,
                              surface - y >= 31 ? Block::Deepslate : Block::Stone);
                } else if (water) { // LAVA
                    chunk.set(localX, y, localZ,
                              generatorVersion >= WorldSave::LavaGeneratorVersion &&
                                      y <= Aquifer::LavaTopY
                                  ? Block::Lava
                                  : Block::Water);
                }
            }
        }
    }
}

// ----- lava pools (LAVA_POOLS) -----------------------------------------------
//
// Deep caves get lakes of lava. A slow noise decides where a lake is (and that there is a
// lake at all in this part of the world), a second hash decides its surface level. Every
// cave-air block under the level in a lake column becomes lava; stone is never touched, so
// the lake simply follows the cave floor. Depends only on (seed, position).
namespace LavaPools {
constexpr int MaxLevel = 14; // highest lava surface
constexpr int MinLevel = 6;  // lowest lava surface
constexpr int SurfaceMargin = 10;
constexpr float Threshold = 0.16f;
} // namespace LavaPools

void carveLavaPools(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const Perlin3Sampler shapeLarge(fieldSeed(seed, 340));
    const Perlin3Sampler shapeDetail(fieldSeed(seed, 341));
    const Perlin3Sampler regionNoise(fieldSeed(seed, 342));
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float wx = static_cast<float>(minX + localX);
            const float wz = static_cast<float>(minZ + localZ);
            // Is this "lava country"? (slow field, about 1 part in 3 of the world)
            if (regionNoise.sample(wx / 110.0f, 3.0f, wz / 110.0f) < 0.05f)
                continue;
            const float shape = shapeLarge.sample(wx / 24.0f, 7.0f, wz / 24.0f) * 0.75f +
                                shapeDetail.sample(wx / 9.0f, 11.0f, wz / 9.0f) * 0.25f;
            if (shape < LavaPools::Threshold)
                continue;
            // Lava level: constant over 48 x 48 blocks, so a lake has one flat surface.
            const std::uint32_t h = seededHash(fieldSeed(seed, 343), floorDiv(minX + localX, 48), 0,
                                               floorDiv(minZ + localZ, 48));
            const int level =
                LavaPools::MinLevel +
                static_cast<int>(
                    h % static_cast<std::uint32_t>(LavaPools::MaxLevel - LavaPools::MinLevel + 1));
            const int top =
                std::min(level, grid.at(localX, localZ).height - LavaPools::SurfaceMargin);
            for (int y = CaveFloor + 1; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) == Block::Air) {
                    chunk.set(localX, y, localZ, Block::Lava);
                }
            }
        }
    }
}

// ----- cave details (CAVE_DETAILS) --------------------------------------------
//
// Gravel / clay patches on cave floors, cave mushrooms and giant ore veins. Everything is a pure
// function of (seed, position) so neighbouring chunks agree.
namespace CaveDetails {
constexpr int FloorMinDepth = 8; // floors closer to the surface than this are left alone
constexpr float GravelThreshold = 0.30f;
constexpr float ClayThreshold = 0.22f;
constexpr float MushroomPatch = 0.34f;
constexpr float MushroomChance = 0.22f;
constexpr float VeinWidth = 0.05f;    // half width (noise units) of the giant ore tubes
constexpr float VeinOreShare = 0.72f; // the rest of the vein is filler rock
constexpr float VeinRawShare = 0.025f;
} // namespace CaveDetails

bool isCaveRock(Block block) {
    return block == Block::Stone || block == Block::Deepslate || block == Block::Granite ||
           block == Block::Diorite || block == Block::Andesite || block == Block::Tuff;
}

void carveCaveDetails(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const Perlin3Sampler gravelNoise(fieldSeed(seed, 350));
    const Perlin3Sampler clayNoise(fieldSeed(seed, 351));
    const Perlin3Sampler mushroomNoise(fieldSeed(seed, 352));
    const Perlin3Sampler veinA(fieldSeed(seed, 353));
    const Perlin3Sampler veinB(fieldSeed(seed, 354));
    const Perlin3Sampler veinKind(fieldSeed(seed, 355));
    const std::uint64_t veinHash = fieldSeed(seed, 356);
    const std::uint64_t floorHash = fieldSeed(seed, 357);
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const float wx = static_cast<float>(worldX);
            const float wz = static_cast<float>(worldZ);
            const int surface = grid.at(localX, localZ).height;
            const int top = surface - CaveDetails::FloorMinDepth;

            // --- giant ore veins: the crossing of two noise "sheets" is a winding tube
            for (int y = 12; y <= top; ++y) {
                const float wy = static_cast<float>(y);
                const float a = std::fabs(veinA.sample(wx / 26.0f, wy / 20.0f, wz / 26.0f));
                if (a > CaveDetails::VeinWidth)
                    continue;
                const float b = std::fabs(veinB.sample(wx / 26.0f + 41.0f, wy / 20.0f, wz / 26.0f));
                if (b > CaveDetails::VeinWidth)
                    continue;
                const Block host = chunk.get(localX, y, localZ);
                if (!isCaveRock(host))
                    continue;
                const int depth = surface - y;
                const bool copper = veinKind.sample(wx / 140.0f, 9.0f, wz / 140.0f) > 0.0f;
                if (copper ? (depth < 12 || depth > 75) : (depth < 45 || depth > 150))
                    continue;
                const float roll =
                    static_cast<float>(seededHash(veinHash, worldX, y, worldZ) & 0xffffU) /
                    65536.0f;
                Block block;
                if (roll < CaveDetails::VeinRawShare) {
                    block = copper ? Block::RawCopperBlock : Block::RawIronBlock;
                } else if (roll < CaveDetails::VeinOreShare) {
                    const bool deep = host == Block::Deepslate;
                    block = copper ? (deep ? Block::DeepslateCopperOre : Block::CopperOre)
                                   : (deep ? Block::DeepslateIronOre : Block::IronOre);
                } else {
                    block = copper ? Block::Granite : Block::Tuff;
                }
                chunk.set(localX, y, localZ, block);
            }

            // --- floors
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const Block floor = chunk.get(localX, y, localZ);
                if (!isCaveRock(floor))
                    continue;
                const Block above = chunk.get(localX, y + 1, localZ);
                if (above != Block::Air && above != Block::Water)
                    continue;
                const float wy = static_cast<float>(y);
                if (above == Block::Water) {
                    if (clayNoise.sample(wx / 8.0f, wy / 6.0f, wz / 8.0f) >
                        CaveDetails::ClayThreshold) {
                        chunk.set(localX, y, localZ, Block::Clay);
                    }
                    continue;
                }
                if (gravelNoise.sample(wx / 7.0f, wy / 6.0f, wz / 7.0f) >
                    CaveDetails::GravelThreshold) {
                    chunk.set(localX, y, localZ, Block::Gravel);
                    continue;
                }
                if (y > 3 && surface - y >= 14 &&
                    mushroomNoise.sample(wx / 12.0f, wy / 8.0f, wz / 12.0f) >
                        CaveDetails::MushroomPatch &&
                    static_cast<float>(seededHash(floorHash, worldX, y, worldZ) & 0xffffU) /
                            65536.0f <
                        CaveDetails::MushroomChance) {
                    chunk.set(localX, y + 1, localZ,
                              (seededHash(floorHash ^ 0x55ULL, worldX, y, worldZ) & 1U) != 0U
                                  ? Block::BrownMushroom
                                  : Block::RedMushroom);
                }
            }
        }
    }
}

// ----- dripstone caves (DRIPSTONE_CAVES) ----------------------------------------
//
// Big underground zones where cave floors and ceilings are covered with patches of
// dripstone, from which stalagmites and stalactites grow. Every decision uses only the
// column's own blocks (the block above and below), so chunk borders always agree.
namespace DripstoneCave {
constexpr float ZoneScale = 180.0f;    // size of a zone, in blocks
constexpr float ZoneThreshold = 0.22f; // zone where the 2D noise is above this
constexpr float ZoneRamp = 0.20f;      // full strength this far above the threshold
constexpr int MinDepth = 12;           // never closer than this to the surface
constexpr float CopperLimit = 0.60f;   // extra copper where the vein noise exceeds this
} // namespace DripstoneCave

// ----- dripstone tuning (DRIPSTONE_BOOST) ----------------------------------------
//
// The numbers that decide how big and how dense the dripstone zones are. Each generator version
// uses the table it was made with (a chunk is always generated with the table of its world), so old
// worlds do not change. Chosen from the version when a carving function starts
// (DripstoneTuningScope).
struct DripstoneTuning {
    float zoneScale;                // blocks per unit of the 2D zone noise
    float zoneThreshold;            // the noise must be above this to be in a zone
    float zoneRamp;                 // the strength goes from 0 to 1 over this much noise
    int openFrom;                   // air gap from which a floor or ceiling counts as open
    int openFull;                   // and where it is fully open
    int largeOpenGap;               // a large column outside a chamber needs this gap
    float patchBase;                // a floor/ceiling cell turns into dripstone where the
    float patchSlope;               // noise is above patchBase - patchSlope * strength
    bool wallPatches;               // cells next to air sideways count too
    std::uint32_t chamberShareByte; // of 256: grand chambers that are dripstone chambers
};

constexpr DripstoneTuning ClassicDripstone{180.0f, 0.22f, 0.20f, 5,     13,
                                           8,      0.35f, 0.55f, false, 180U};
constexpr DripstoneTuning BoostedDripstone{240.0f, 0.05f, 0.10f, 3, 8, 6, 0.30f, 1.00f, true, 200U};
constexpr DripstoneTuning CaveExpansionDripstone{205.0f, 0.12f, 0.18f, 4,    11,
                                                 7,      0.34f, 0.62f, true, 164U};

inline const DripstoneTuning*& activeDripstoneTuning() {
    static thread_local const DripstoneTuning* tuning = &ClassicDripstone;
    return tuning;
}

inline const DripstoneTuning& dripstoneTuning() {
    return *activeDripstoneTuning();
}

struct DripstoneTuningScope {
    explicit DripstoneTuningScope(std::uint32_t generatorVersion)
        : previous(activeDripstoneTuning()) {
        activeDripstoneTuning() =
            generatorVersion >= WorldSave::CaveExpansionGeneratorVersion ? &CaveExpansionDripstone
            : generatorVersion >= WorldSave::DripstoneBoostGeneratorVersion ? &BoostedDripstone
                                                                            : &ClassicDripstone;
    }
    ~DripstoneTuningScope() {
        activeDripstoneTuning() = previous;
    }
    DripstoneTuningScope(const DripstoneTuningScope&) = delete;
    DripstoneTuningScope& operator=(const DripstoneTuningScope&) = delete;

  private:
    const DripstoneTuning* previous;
};

// ----- dripstone zones that follow the caves (DRIPSTONE_ZONES) -------------------
//
// In Minecraft the dripstone caves are the big open caverns, not every tunnel under a patch of
// the map. For new worlds (generator version >= 27) the zones follow the caves:
//  * most of the grand chambers (7 in 10) are dripstone chambers: inside one, and a little
//    beyond its walls, everything dripstone works at full strength;
//  * the wide 2D zones stay, but only count where the cave is open: a floor or a ceiling is
//    decorated according to the air gap of its own column (nothing at 5 blocks or less, fully
//    from 13), so tunnels that cross a zone stay plain and halls get the dripstone;
//  * large columns also need a gap of 8 blocks outside the dripstone chambers.
// A chamber only comes from (seed, region), so chunks agree; the openness is a function of the
// blocks of the column itself.
namespace DripstoneZone {
constexpr std::uint32_t ChamberShareByte = 180U; // 180 / 256 = 7 chambers in 10
constexpr float FullInside = 1.1f; // normalised distance up to which a chamber is full strength
constexpr float FadeEnd = 1.45f;   // and where it is gone (the walls wobble outwards)
constexpr int OpenFrom = 5;        // air gap from which a column starts to count as open
constexpr int OpenFull = 13;       // and where it is fully open
constexpr int LargeOpenGap = 8;    // a large column needs this gap outside a chamber
constexpr int Reach = 70;          // a chamber can matter this far from the chunk
constexpr int MaxChambers = 6;
} // namespace DripstoneZone

// 0 for a closed cave, 1 for an open one, smooth in between.
float dripstoneOpenness(int gap) {
    const DripstoneTuning& tuning = dripstoneTuning();
    const float t = std::clamp(static_cast<float>(gap - tuning.openFrom) /
                                   static_cast<float>(tuning.openFull - tuning.openFrom),
                               0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

struct DripstoneChambers {
    std::array<GrandCave, DripstoneZone::MaxChambers> items{};
    int count = 0;

    // 1 inside a dripstone chamber, fading to 0 beyond its walls; 0 when none is near.
    float strengthAt(float x, float y, float z) const {
        float best = 0.0f;
        for (int i = 0; i < count; ++i) {
            const GrandCave& cave = items[static_cast<std::size_t>(i)];
            const float dx = (x - cave.cx) / cave.rx;
            const float dy = (y - cave.cy) / cave.ry;
            const float dz = (z - cave.cz) / cave.rz;
            const float q = std::sqrt(dx * dx + dy * dy + dz * dz);
            best =
                std::max(best, std::clamp((DripstoneZone::FadeEnd - q) /
                                              (DripstoneZone::FadeEnd - DripstoneZone::FullInside),
                                          0.0f, 1.0f));
        }
        return best;
    }
};

// The dripstone chambers that can touch the chunk at (minX, minZ) or the sites around it.
DripstoneChambers collectDripstoneChambers(std::uint64_t seed, int minX, int minZ,
                                           std::uint32_t generatorVersion) {
    DripstoneChambers result;
    const int reach = DripstoneZone::Reach;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            // The same cheap rejection as the grand caves, then the chance of being a dripstone
            // one.
            if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U)
                continue;
            if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU) >=
                dripstoneTuning().chamberShareByte) {
                continue;
            }
            const GrandCave cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
            if (!cave.valid)
                continue;
            const float rx = cave.rx * DripstoneZone::FadeEnd + 16.0f;
            const float rz = cave.rz * DripstoneZone::FadeEnd + 16.0f;
            if (cave.cx + rx < static_cast<float>(minX) ||
                cave.cx - rx > static_cast<float>(minX + ChunkSize) ||
                cave.cz + rz < static_cast<float>(minZ) ||
                cave.cz - rz > static_cast<float>(minZ + ChunkSize)) {
                continue;
            }
            if (result.count < DripstoneZone::MaxChambers) {
                result.items[static_cast<std::size_t>(result.count++)] = cave;
            }
        }
    }
    return result;
}

// Strength (0..1) of the dripstone at a floor or ceiling cell: the 2D zone times how open the
// cave is there (the air gap above a floor, below a ceiling), or the dripstone chamber, whichever
// is stronger.
float dripstoneCellZone(Chunk& chunk, const DripstoneChambers& chambers, int localX, int y,
                        int localZ, float zone2D) {
    float strength = 0.0f;
    if (zone2D > 0.0f) {
        const bool floorFace = chunk.get(localX, y + 1, localZ) == Block::Air;
        const bool ceilingFace = chunk.get(localX, y - 1, localZ) == Block::Air;
        if (!floorFace && !ceilingFace) { // DRIPSTONE_BOOST: a wall has no gap to measure
            strength = zone2D * 0.8f;
        } else {
            const int step = floorFace ? 1 : -1;
            int gap = 0;
            for (int yy = y + step;
                 gap < dripstoneTuning().openFull && yy > 0 && yy < ChunkHeight - 1 &&
                 chunk.get(localX, yy, localZ) == Block::Air;
                 yy += step) {
                ++gap;
            }
            strength = zone2D * dripstoneOpenness(gap);
        }
    }
    return std::max(strength,
                    chambers.strengthAt(static_cast<float>(chunk.x * ChunkSize + localX),
                                        static_cast<float>(y),
                                        static_cast<float>(chunk.z * ChunkSize + localZ)));
}

void carveDripstoneCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                         std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const DripstoneTuningScope tuningScope(generatorVersion); // DRIPSTONE_BOOST
    // DRIPSTONE_ZONES: new worlds also decorate the dripstone chambers and only the open
    // parts of the 2D zones.
    const bool tied = generatorVersion >= WorldSave::DripstoneZoneGeneratorVersion;
    DripstoneChambers chambers;
    if (tied)
        chambers = collectDripstoneChambers(seed, minX, minZ, generatorVersion);

    // Zone strength per column: negative = outside every zone.
    std::array<float, ChunkSize * ChunkSize> strength{};
    bool anyZone = false;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone =
                perlin2(fieldSeed(seed, 170),
                        static_cast<float>(minX + localX) / dripstoneTuning().zoneScale,
                        static_cast<float>(minZ + localZ) / dripstoneTuning().zoneScale);
            float& value = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone > dripstoneTuning().zoneThreshold) {
                value = std::clamp((zone - dripstoneTuning().zoneThreshold) /
                                       dripstoneTuning().zoneRamp,
                                   0.0f, 1.0f);
                anyZone = true;
            } else {
                value = -1.0f;
            }
        }
    }
    if (!anyZone && chambers.count == 0)
        return;

    const Perlin3Sampler patches(fieldSeed(seed, 171));
    const Perlin3Sampler copperVeins(fieldSeed(seed, 173));
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone < 0.0f && chambers.count == 0)
                continue;
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int top =
                std::min(grid.at(localX, localZ).height - DripstoneCave::MinDepth, ChunkHeight - 3);

            // 1. Dripstone on floors and ceilings (a block next to air above or below),
            //    and extra copper in the rock that stays solid.
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const Block block = chunk.get(localX, y, localZ);
                if (block != Block::Stone && block != Block::Deepslate)
                    continue;
                bool exposed = chunk.get(localX, y + 1, localZ) == Block::Air ||
                               chunk.get(localX, y - 1, localZ) == Block::Air;
                if (!exposed && dripstoneTuning().wallPatches) { // DRIPSTONE_BOOST: walls too
                    exposed =
                        (localX > 0 && chunk.get(localX - 1, y, localZ) == Block::Air) ||
                        (localX < ChunkSize - 1 &&
                         chunk.get(localX + 1, y, localZ) == Block::Air) ||
                        (localZ > 0 && chunk.get(localX, y, localZ - 1) == Block::Air) ||
                        (localZ < ChunkSize - 1 && chunk.get(localX, y, localZ + 1) == Block::Air);
                }
                if (exposed) {
                    // DRIPSTONE_ZONES: the strength follows the cave (see dripstoneCellZone).
                    const float cellZone = tied ? dripstoneCellZone(chunk, chambers, localX, y,
                                                                    localZ, std::max(zone, 0.0f))
                                                : zone;
                    if (tied && cellZone <= 0.0f)
                        continue;
                    const float patch = patches.sample(static_cast<float>(worldX) / 6.0f,
                                                       static_cast<float>(y) / 4.0f,
                                                       static_cast<float>(worldZ) / 6.0f);
                    if (patch >
                        dripstoneTuning().patchBase - dripstoneTuning().patchSlope * cellZone) {
                        chunk.set(localX, y, localZ, Block::DripstoneBlock);
                    }
                } else if (zone >= 0.0f && copperVeins.sample(static_cast<float>(worldX) / 7.0f,
                                                              static_cast<float>(y) / 7.0f,
                                                              static_cast<float>(worldZ) / 7.0f) >
                                               DripstoneCave::CopperLimit) {
                    chunk.set(localX, y, localZ,
                              block == Block::Deepslate ? Block::DeepslateCopperOre
                                                        : Block::CopperOre);
                }
            }

            // 2. Stalagmites on dripstone floors and stalactites under dripstone ceilings.
            //    DRIPSTONE_CLUSTERS: new worlds get clusters and small pointed dripstone
            //    instead (carveDripstoneClusters), so this loop does not run for them.
            const int spikeTop = generatorVersion >= WorldSave::DripstoneClusterGeneratorVersion
                                     ? CaveFloor + 1
                                     : top;
            for (int y = CaveFloor + 2; y <= spikeTop; ++y) {
                if (chunk.get(localX, y, localZ) != Block::DripstoneBlock)
                    continue;
                const std::uint32_t h = seededHash(fieldSeed(seed, 172), worldX, y, worldZ);
                const float roll = static_cast<float>(h & 0xffffU) / 65536.0f;
                const int lengthRoll = static_cast<int>((h >> 16U) % 100U);
                const float chance = 0.14f + 0.10f * zone;

                if (chunk.get(localX, y + 1, localZ) == Block::Air && roll < chance) {
                    // Stalagmite: 1-4 blocks, mostly short.
                    const int wanted = lengthRoll < 45   ? 1
                                       : lengthRoll < 75 ? 2
                                       : lengthRoll < 92 ? 3
                                                         : 4;
                    int length = 0;
                    while (length < wanted && y + 1 + length < ChunkHeight - 1 &&
                           chunk.get(localX, y + 1 + length, localZ) == Block::Air) {
                        ++length;
                    }
                    for (int k = 0; k < length; ++k) {
                        chunk.set(localX, y + 1 + k, localZ,
                                  k == length - 1 ? Block::PointedDripstoneUpTip
                                                  : Block::PointedDripstoneUpFrustum);
                    }
                } else if (chunk.get(localX, y - 1, localZ) == Block::Air &&
                           roll > 1.0f - (chance + 0.04f)) {
                    // Stalactite: 1-5 blocks hanging from the ceiling.
                    const int wanted = lengthRoll < 35   ? 1
                                       : lengthRoll < 62 ? 2
                                       : lengthRoll < 82 ? 3
                                       : lengthRoll < 94 ? 4
                                                         : 5;
                    int length = 0;
                    while (length < wanted && y - 1 - length > CaveFloor &&
                           chunk.get(localX, y - 1 - length, localZ) == Block::Air) {
                        ++length;
                    }
                    for (int k = 0; k < length; ++k) {
                        chunk.set(localX, y - 1 - k, localZ,
                                  k == length - 1 ? Block::PointedDripstoneDownTip
                                                  : Block::PointedDripstoneDownFrustum);
                    }
                }
            }
        }
    }
}

// ----- classic worm caves (CLASSIC_CAVES) ---------------------------------------
//
// Winding tunnels and round rooms, like the carver caves of Minecraft. Each chunk
// re-simulates the caves started in the 17 x 17 chunks around it (a worm never gets
// further than 128 blocks from its start) and carves only the part inside itself.
// The random numbers depend only on the seed and the start chunk, so every chunk sees
// exactly the same worms and the borders match.
namespace ClassicCave {
constexpr int SourceRadius = 8;       // chunks
constexpr float QuietChance = 0.05f;  // chance that a source chunk starts caves: quiet area
constexpr float BusyChance = 0.40f;   // ... and in a busy area
constexpr float RegionScale = 320.0f; // size of busy / quiet areas, in blocks
constexpr int RoofMargin = 3;         // rock left above a cave under dry land
constexpr int SeabedMargin = 10;      // rock left under the sea and river floors
constexpr float FlatFloor = -0.7f;    // the lowest part of a tunnel is left solid
} // namespace ClassicCave

struct CaveRandom {
    std::uint64_t state;
    CaveRandom(std::uint64_t base, int chunkX, int chunkZ)
        : state(base ^
                (static_cast<std::uint64_t>(static_cast<std::uint32_t>(chunkX)) *
                 0x9E3779B97F4A7C15ULL) ^
                (static_cast<std::uint64_t>(static_cast<std::uint32_t>(chunkZ)) *
                 0xC2B2AE3D27D4EB4FULL)) {
        next();
        next();
    }
    std::uint64_t next() {
        state += 0x9E3779B97F4A7C15ULL;
        std::uint64_t z = state;
        z = (z ^ (z >> 30U)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27U)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31U);
    }
    float unit() {
        return static_cast<float>(next() >> 40U) / 16777216.0f;
    } // [0, 1)
    int below(int count) {
        return static_cast<int>(unit() * static_cast<float>(count));
    }
};

// An ellipsoid of air: `radius` across, `radiusY` tall, never through the ground.
void carveClassicEllipsoid(Chunk& chunk, const ColumnGrid& grid, float x, float y, float z,
                           float radius, float radiusY) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ)
        return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - radiusY)));
    const int toY = std::min(ChunkHeight - 2, static_cast<int>(std::ceil(y + radiusY)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = (static_cast<float>(minX + localX) + 0.5f - x) / radius;
            const float dz = (static_cast<float>(minZ + localZ) + 0.5f - z) / radius;
            const float horizontal = dx * dx + dz * dz;
            if (horizontal >= 1.0f)
                continue;
            const int surface = grid.at(localX, localZ).height;
            const int limit = surface <= SeaY + 2 ? surface - ClassicCave::SeabedMargin
                                                  : surface - ClassicCave::RoofMargin;
            for (int yy = fromY; yy <= std::min(toY, limit); ++yy) {
                const float dy = (static_cast<float>(yy) + 0.5f - y) / radiusY;
                if (dy <= ClassicCave::FlatFloor)
                    continue;
                if (horizontal + dy * dy < 1.0f)
                    chunk.set(localX, yy, localZ, Block::Air);
            }
        }
    }
}

// One winding tunnel. The same random numbers are drawn in every chunk, whether or
// not the tunnel reaches it.
void carveClassicWorm(Chunk& chunk, const ColumnGrid& grid, CaveRandom& random, float x, float y,
                      float z, float width, float yaw, float pitch, int steps) {
    const float centerX = static_cast<float>(chunk.x * ChunkSize + ChunkSize / 2);
    const float centerZ = static_cast<float>(chunk.z * ChunkSize + ChunkSize / 2);
    float yawChange = 0.0f;
    float pitchChange = 0.0f;
    const bool steep = random.below(6) == 0;
    for (int step = 0; step < steps; ++step) {
        const float radius =
            1.5f +
            std::sin(3.14159265f * static_cast<float>(step) / static_cast<float>(steps)) * width;
        const float cosPitch = std::cos(pitch);
        x += std::cos(yaw) * cosPitch;
        y += std::sin(pitch);
        z += std::sin(yaw) * cosPitch;
        pitch *= steep ? 0.92f : 0.7f;
        pitch += pitchChange * 0.1f;
        yaw += yawChange * 0.1f;
        pitchChange *= 0.9f;
        yawChange *= 0.75f;
        pitchChange += (random.unit() - random.unit()) * random.unit() * 2.0f;
        yawChange += (random.unit() - random.unit()) * random.unit() * 4.0f;
        // Stay inside the rock: turn away from the bottom and from the high ground.
        if (y < 12.0f && pitch < 0.0f)
            pitch = -pitch * 0.5f;
        if (y > 140.0f && pitch > 0.0f)
            pitch = -pitch * 0.5f;

        const float reach = radius + 2.0f;
        if (std::abs(x - centerX) > ChunkSize / 2 + reach ||
            std::abs(z - centerZ) > ChunkSize / 2 + reach) {
            continue;
        }
        carveClassicEllipsoid(chunk, grid, x, y, z, radius, radius * 0.85f);
    }
}

void carveClassicCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const std::uint64_t base = fieldSeed(seed, 180);
    const std::uint64_t regionSeed = fieldSeed(seed, 181);
    for (int sourceZ = chunk.z - ClassicCave::SourceRadius;
         sourceZ <= chunk.z + ClassicCave::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - ClassicCave::SourceRadius;
             sourceX <= chunk.x + ClassicCave::SourceRadius; ++sourceX) {
            // Busy areas start many caves, quiet ones almost none.
            const float busy =
                std::clamp(0.5f + 1.4f * perlin2(regionSeed,
                                                 static_cast<float>(sourceX * ChunkSize + 8) /
                                                     ClassicCave::RegionScale,
                                                 static_cast<float>(sourceZ * ChunkSize + 8) /
                                                     ClassicCave::RegionScale),
                           0.0f, 1.0f);
            CaveRandom random(base, sourceX, sourceZ);
            const float chance = ClassicCave::QuietChance +
                                 (ClassicCave::BusyChance - ClassicCave::QuietChance) * busy * busy;
            if (random.unit() >= chance)
                continue;

            const int caves = 1 + (random.unit() < 0.35f ? 1 : 0) + (random.unit() < 0.12f ? 1 : 0);
            for (int cave = 0; cave < caves; ++cave) {
                const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
                const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
                const float y = 20.0f + std::pow(random.unit(), 1.3f) * 105.0f;
                int nodes = 1;
                if (random.unit() < 0.25f) {
                    // A big round room, then up to three tunnels leaving it.
                    const float roomRadius = 3.5f + random.unit() * 6.0f;
                    carveClassicEllipsoid(chunk, grid, x, y, z, roomRadius, roomRadius * 0.55f);
                    nodes += random.below(4);
                }
                for (int node = 0; node < nodes; ++node) {
                    const float yaw = random.unit() * 6.2831853f;
                    const float pitch = (random.unit() - 0.5f) * 0.25f;
                    float width = random.unit() * 2.0f + random.unit();
                    if (random.unit() < 0.10f)
                        width *= random.unit() * random.unit() * 3.0f + 1.0f;
                    const int steps = 64 + random.below(64);
                    carveClassicWorm(chunk, grid, random, x, y, z, width, yaw, pitch, steps);
                }
            }
        }
    }
}

// ----- branching caves (BRANCHING_CAVES) ----------------------------------------
//
// An improved version of the classic worm caves, written from what the carver of
// Minecraft does (the idea, not its code):
//  * a tunnel is a worm whose width follows a half sine wave (thin at both ends);
//  * a thick tunnel splits once, half way, into two thinner branches that leave at
//    right angles, so caves fork instead of being single ropes;
//  * about one step in four carves nothing, so walls pinch and bulge;
//  * rooms are flattened ellipsoids with tunnels leaving them;
//  * a worm only carves where the ground is solid, except the "shallow" caves, which
//    start just under the ground and may break through it: that makes cave mouths on
//    hillsides and in valleys.
// Every worm owns its random generator (seeded by its parent), so a chunk can stop
// following a worm as soon as it can no longer reach the chunk without changing what
// any other chunk sees. Only a function of (seed, position): the borders match.
namespace BranchCave {
constexpr float QuietChance = 0.07f;  // chance that a source chunk starts caves: quiet area
constexpr float BusyChance = 0.42f;   // ... and in a busy area
constexpr float ShallowShare = 0.35f; // caves that start just under the ground
constexpr float RoomChance = 0.22f;
constexpr int MouthClearance = 2;    // cells above the ground that must be free of trees
constexpr int SpawnSafeRadius = 12;  // no cave mouth this close to the spawn point
constexpr float ReachMargin = 14.0f; // half chunk diagonal + widest ball + slack
} // namespace BranchCave

// A flattened ball of air. With `open` the ball may also remove the top layers of the
// ground where nothing but air or small plants stands on it.
void carveWormEllipsoid(Chunk& chunk, const ColumnGrid& grid, float x, float y, float z,
                        float radius, float radiusY, bool open) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ)
        return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - radiusY)));
    const int toY = std::min(ChunkHeight - 2, static_cast<int>(std::ceil(y + radiusY)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = (static_cast<float>(minX + localX) + 0.5f - x) / radius;
            const float dz = (static_cast<float>(minZ + localZ) + 0.5f - z) / radius;
            const float horizontal = dx * dx + dz * dz;
            if (horizontal >= 1.0f)
                continue;
            const Column& column = grid.at(localX, localZ);
            const int surface = column.height;
            const bool land = surface > SeaY + 2 && column.river <= 0.0f;
            int limit = surface > SeaY + 2 ? surface - ClassicCave::RoofMargin
                                           : surface - ClassicCave::SeabedMargin;
            bool mouth = false;
            if (open && land &&
                !(std::abs(minX + localX - SpawnX) < BranchCave::SpawnSafeRadius &&
                  std::abs(minZ + localZ - SpawnZ) < BranchCave::SpawnSafeRadius)) {
                mouth = true;
                for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                    const Block above = chunk.get(localX, surface + k, localZ);
                    if (above != Block::Air && !isPlantBlock(above))
                        mouth = false;
                }
            }
            if (mouth)
                limit = surface;
            const auto inside = [&](int yy) {
                const float dy = (static_cast<float>(yy) + 0.5f - y) / radiusY;
                return dy > ClassicCave::FlatFloor && horizontal + dy * dy < 1.0f;
            };
            for (int yy = fromY; yy <= std::min(toY, limit); ++yy) {
                if (!inside(yy))
                    continue;
                // The top layer opens only together with the layer under it, so the
                // surface never gets a pit that leads nowhere.
                if (yy == surface && !inside(yy - 1))
                    continue;
                chunk.set(localX, yy, localZ, Block::Air);
                if (yy == surface) {
                    for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                        chunk.set(localX, surface + k, localZ, Block::Air);
                    }
                }
            }
        }
    }
}

// One tunnel, `steps` long, seeded by `wormSeed`. A worm wider than 1 forks once.
void carveBranchWorm(Chunk& chunk, const ColumnGrid& grid, std::uint64_t wormSeed, float x, float y,
                     float z, float thickness, float yaw, float pitch, int firstStep, int steps,
                     bool open) {
    CaveRandom random(wormSeed, 0, 0);
    const float centerX = static_cast<float>(chunk.x * ChunkSize + ChunkSize / 2);
    const float centerZ = static_cast<float>(chunk.z * ChunkSize + ChunkSize / 2);
    const int splitPoint = random.below(steps / 2) + steps / 4;
    const bool steep = random.below(6) == 0;
    float yawChange = 0.0f;
    float pitchChange = 0.0f;
    for (int step = firstStep; step < steps; ++step) {
        const float radius =
            1.5f + std::sin(3.14159265f * static_cast<float>(step) / static_cast<float>(steps)) *
                       thickness;
        const float cosPitch = std::cos(pitch);
        x += std::cos(yaw) * cosPitch;
        y += std::sin(pitch);
        z += std::sin(yaw) * cosPitch;
        pitch *= steep ? 0.92f : 0.7f;
        pitch += pitchChange * 0.1f;
        yaw += yawChange * 0.1f;
        pitchChange *= 0.9f;
        yawChange *= 0.75f;
        pitchChange += (random.unit() - random.unit()) * random.unit() * 2.0f;
        yawChange += (random.unit() - random.unit()) * random.unit() * 4.0f;
        // Stay inside the rock: turn away from the bottom and from the top of the world.
        if (y < 12.0f && pitch < 0.0f)
            pitch = -pitch * 0.5f;
        if (y > static_cast<float>(ChunkHeight - 14) && pitch > 0.0f)
            pitch = -pitch * 0.5f;

        if (step == splitPoint && thickness > 1.0f) {
            for (int side = -1; side <= 1; side += 2) {
                const std::uint64_t childSeed = random.next();
                const float childThickness = random.unit() * 0.5f + 0.5f;
                carveBranchWorm(chunk, grid, childSeed, x, y, z, childThickness,
                                yaw + static_cast<float>(side) * 1.5707964f, pitch / 3.0f, step,
                                steps, open);
            }
            return;
        }
        if (random.below(4) == 0)
            continue; // a gap: this ball is skipped
        // A worm moves one block per step, so it cannot come any closer than this.
        const float distance =
            std::sqrt((x - centerX) * (x - centerX) + (z - centerZ) * (z - centerZ));
        if (distance - static_cast<float>(steps - step) > thickness + BranchCave::ReachMargin)
            return;
        carveWormEllipsoid(chunk, grid, x, y, z, radius, radius * 0.85f, open);
    }
}

void carveBranchingCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                         std::uint32_t generatorVersion) {
    const std::uint64_t base = fieldSeed(seed, 190);
    const std::uint64_t regionSeed =
        fieldSeed(seed, 181); // same busy / quiet map as the classic caves
    for (int sourceZ = chunk.z - ClassicCave::SourceRadius;
         sourceZ <= chunk.z + ClassicCave::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - ClassicCave::SourceRadius;
             sourceX <= chunk.x + ClassicCave::SourceRadius; ++sourceX) {
            const float busy =
                std::clamp(0.5f + 1.4f * perlin2(regionSeed,
                                                 static_cast<float>(sourceX * ChunkSize + 8) /
                                                     ClassicCave::RegionScale,
                                                 static_cast<float>(sourceZ * ChunkSize + 8) /
                                                     ClassicCave::RegionScale),
                           0.0f, 1.0f);
            CaveRandom random(base, sourceX, sourceZ);
            const float chance = BranchCave::QuietChance +
                                 (BranchCave::BusyChance - BranchCave::QuietChance) * busy * busy;
            if (random.unit() >= chance)
                continue;

            // Mostly one cave, now and then two to four.
            const int caves = 1 + random.below(1 + random.below(1 + random.below(4)));
            for (int cave = 0; cave < caves; ++cave) {
                // Every value is drawn whatever happens next, so the stream never depends
                // on the terrain.
                const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
                const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
                float y = 20.0f + std::pow(random.unit(), 1.3f) * 105.0f;
                const bool wantsShallow = random.unit() < BranchCave::ShallowShare;
                const float shallowDepth = 3.0f + random.unit() * 12.0f;
                const float roomDraw = random.unit();
                const float roomSize = random.unit();
                const float roomFlat = random.unit();
                const int extraTunnels = random.below(4);

                bool open = false;
                if (wantsShallow) {
                    const Column start =
                        sampleColumn(seed, static_cast<int>(std::floor(x)),
                                     static_cast<int>(std::floor(z)), generatorVersion);
                    if (start.height > SeaY + 4 && start.river <= 0.0f) {
                        y = std::max(static_cast<float>(start.height) - shallowDepth,
                                     static_cast<float>(CaveFloor + 12));
                        open = true;
                    }
                }

                int tunnels = 1;
                if (roomDraw < BranchCave::RoomChance) {
                    const float roomRadius = 2.5f + roomSize * 6.0f;
                    carveWormEllipsoid(chunk, grid, x + 1.0f, y, z, roomRadius,
                                       roomRadius * (0.4f + 0.5f * roomFlat), open);
                    tunnels += extraTunnels;
                }
                for (int tunnel = 0; tunnel < tunnels; ++tunnel) {
                    const float yaw = random.unit() * 6.2831853f;
                    const float pitch = (random.unit() - 0.5f) * 0.25f;
                    float width = random.unit() * 2.0f + random.unit();
                    if (random.unit() < 0.10f)
                        width *= random.unit() * random.unit() * 3.0f + 1.0f;
                    const int steps = 85 + random.below(28);
                    const std::uint64_t wormSeed = random.next();
                    carveBranchWorm(chunk, grid, wormSeed, x, y, z, width, yaw, pitch, 0, steps,
                                    open);
                }
            }
        }
    }
}

// ----- canyons (CANYONS) --------------------------------------------------------
//
// Rare, long, narrow and very tall cracks in the ground, written from what the canyon
// carver of Minecraft does (the idea, not its code):
//  * a canyon is a worm that walks almost straight and hardly climbs or dives;
//  * every step carves a tall, narrow ellipsoid: three times taller than wide, and the
//    ball is cut again so that it is ~2.4 times higher than that, which makes a crack;
//  * the walls are rough because the width is multiplied by a random factor that is
//    fixed for every few layers of height, so the wall steps in and out as it rises;
//  * the floor is cut flat, the ends are thin (half sine), the middle is the widest;
//  * under dry land the crack opens to the sky unless something stands on the ground
//    there (a tree); under the sea and rivers it never gets closer than the seabed margin.
// Only a function of (seed, position), like the other cave carvers: borders match.
namespace Canyon {
constexpr float Chance = 0.012f;                        // per source chunk (Minecraft: 1%)
constexpr int SourceRadius = ClassicCave::SourceRadius; // chunks
constexpr float VerticalScale = 3.0f;
constexpr float HeightFactor = 2.4494898f; // sqrt(6): the ball is cut at 1/6 of dy^2
constexpr float FlatFloor = -0.7f;
constexpr int StepsMin = 90;    // + below(30): at most 119, plus the
constexpr int StepsSpread = 30; // widest ball (~6.5), is below 8 chunks
constexpr float ReachMargin = 16.0f;
constexpr int SpawnSafeRadius = 24;
} // namespace Canyon

using CanyonWalls = std::array<float, ChunkHeight>;

void carveCanyonBall(Chunk& chunk, const ColumnGrid& grid, const CanyonWalls& walls, float x,
                     float y, float z, float radius) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ)
        return;
    const float radiusY = radius * Canyon::VerticalScale;
    const float reachY = radiusY * Canyon::HeightFactor;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - reachY)));
    const int toY = std::min(ChunkHeight - 2, static_cast<int>(std::ceil(y + reachY)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = (static_cast<float>(minX + localX) + 0.5f - x) / radius;
            const float dz = (static_cast<float>(minZ + localZ) + 0.5f - z) / radius;
            const float horizontal = dx * dx + dz * dz;
            if (horizontal >= 1.0f)
                continue; // the wall factor is never below 1
            const Column& column = grid.at(localX, localZ);
            const int surface = column.height;
            const bool land = surface > SeaY + 2 && column.river <= 0.0f;
            int limit = surface > SeaY + 2 ? surface - ClassicCave::RoofMargin
                                           : surface - ClassicCave::SeabedMargin;
            bool mouth = false;
            if (land && !(std::abs(minX + localX - SpawnX) < Canyon::SpawnSafeRadius &&
                          std::abs(minZ + localZ - SpawnZ) < Canyon::SpawnSafeRadius)) {
                mouth = true;
                for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                    const Block above = chunk.get(localX, surface + k, localZ);
                    if (above != Block::Air && !isPlantBlock(above))
                        mouth = false;
                }
            }
            if (mouth)
                limit = surface;
            const auto inside = [&](int yy) {
                const float dy = (static_cast<float>(yy) + 0.5f - y) / radiusY;
                return dy > Canyon::FlatFloor &&
                       horizontal * walls[static_cast<std::size_t>(yy)] + dy * dy / 6.0f < 1.0f;
            };
            for (int yy = fromY; yy <= std::min(toY, limit); ++yy) {
                if (!inside(yy))
                    continue;
                // The top layer opens only together with the layer under it: no pits.
                if (yy == surface && !inside(yy - 1))
                    continue;
                chunk.set(localX, yy, localZ, Block::Air);
                if (yy == surface) {
                    for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                        chunk.set(localX, surface + k, localZ, Block::Air);
                    }
                }
            }
        }
    }
}

void carveCanyonWorm(Chunk& chunk, const ColumnGrid& grid, std::uint64_t wormSeed, float x, float y,
                     float z, float thickness, float yaw, float pitch, int steps) {
    CaveRandom random(wormSeed, 0, 0);
    // The rough wall: a factor in [1, 2) per layer, kept for a few layers at a time.
    CanyonWalls walls{};
    float factor = 1.0f;
    for (int layer = 0; layer < ChunkHeight; ++layer) {
        if (layer == 0 || random.below(3) == 0) {
            const float u = random.unit();
            factor = 1.0f + u * u;
        }
        walls[static_cast<std::size_t>(layer)] = factor;
    }
    const float centerX = static_cast<float>(chunk.x * ChunkSize + ChunkSize / 2);
    const float centerZ = static_cast<float>(chunk.z * ChunkSize + ChunkSize / 2);
    float yawChange = 0.0f;
    float pitchChange = 0.0f;
    for (int step = 0; step < steps; ++step) {
        const float radius =
            1.5f + std::sin(3.14159265f * static_cast<float>(step) / static_cast<float>(steps)) *
                       thickness;
        const float cosPitch = std::cos(pitch);
        x += std::cos(yaw) * cosPitch;
        y += std::sin(pitch);
        z += std::sin(yaw) * cosPitch;
        pitch *= 0.7f;
        pitch += pitchChange * 0.05f;
        yaw += yawChange * 0.1f;
        pitchChange *= 0.8f;
        yawChange *= 0.5f;
        pitchChange += (random.unit() - random.unit()) * random.unit() * 2.0f;
        yawChange += (random.unit() - random.unit()) * random.unit() * 4.0f;
        const float distance =
            std::sqrt((x - centerX) * (x - centerX) + (z - centerZ) * (z - centerZ));
        if (distance - static_cast<float>(steps - step) > thickness + Canyon::ReachMargin)
            return;
        carveCanyonBall(chunk, grid, walls, x, y, z, radius);
    }
}

void carveCanyons(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                  std::uint32_t generatorVersion) {
    const std::uint64_t base = fieldSeed(seed, 191);
    for (int sourceZ = chunk.z - Canyon::SourceRadius; sourceZ <= chunk.z + Canyon::SourceRadius;
         ++sourceZ) {
        for (int sourceX = chunk.x - Canyon::SourceRadius;
             sourceX <= chunk.x + Canyon::SourceRadius; ++sourceX) {
            CaveRandom random(base, sourceX, sourceZ);
            if (random.unit() >= Canyon::Chance)
                continue;
            const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
            const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
            const float depthDraw = random.unit();
            const float yaw = random.unit() * 6.2831853f;
            const float pitch = (random.unit() - 0.5f) * 0.1f;
            const float thickness = 0.8f + (random.unit() + random.unit()) * 0.5f * 4.2f;
            const int steps = Canyon::StepsMin + random.below(Canyon::StepsSpread);
            const std::uint64_t wormSeed = random.next();
            // Start 12 to 34 blocks under the ground, so the crack reaches the sky where
            // the ground is not much higher than at the start.
            const Column start = sampleColumn(seed, static_cast<int>(std::floor(x)),
                                              static_cast<int>(std::floor(z)), generatorVersion);
            const float y = std::clamp(static_cast<float>(start.height) - 12.0f - depthDraw * 22.0f,
                                       28.0f, static_cast<float>(ChunkHeight - 30));
            carveCanyonWorm(chunk, grid, wormSeed, x, y, z, thickness, yaw, pitch, steps);
        }
    }
}

// ----- flat tunnels (FLAT_TUNNELS) ----------------------------------------------
//
// Long, low, winding galleries that stay at one height instead of climbing and diving,
// written from the "2D spaghetti" idea of Minecraft's noise caves (the idea, not its code):
//  * the path of a gallery is the zero line of a slow 2D noise field, so galleries follow
//    smooth curves, fork where lines meet and sometimes close into loops;
//  * the height of the gallery comes from another slow 2D field, so it rises and falls
//    gently over many blocks (there are two layers, a deep one and a shallow one);
//  * a third field changes the size of the gallery from place to place (thin passages
//    and wide halls), and a fourth one decides where galleries exist at all ("rarity");
//  * the wall is made rough by adding a little fine noise to the path field;
//  * the cross-section is a low ellipse with a flat floor.
// Galleries never come closer to the ground than a thick roof, so they only connect to
// the surface through other caves. Only a function of (seed, column): borders match.
namespace FlatTunnel {
constexpr int Layers = 2;
constexpr float PathScale = 42.0f; // blocks per unit of the path field
constexpr float ElevationScale = 150.0f;
constexpr float SizeScale = 80.0f;
constexpr float CountryScale = 240.0f;
constexpr float HalfWidthMin = 0.028f; // path-field units; ~3 to ~6 blocks wide
constexpr float HalfWidthMax = 0.070f;
constexpr float HalfHeightMin = 2.0f;
constexpr float HalfHeightMax = 4.0f;
constexpr float FlatFloor = -0.55f;
constexpr int RoofMargin = 9; // rock left over the gallery under dry land
constexpr int SeabedMargin = 14;
} // namespace FlatTunnel

void carveFlatTunnels(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int layer = 0; layer < FlatTunnel::Layers; ++layer) {
        const int salt = 200 + layer * 10;
        const std::uint64_t pathSeed = fieldSeed(seed, salt);
        const std::uint64_t roughSeed = fieldSeed(seed, salt + 1);
        const std::uint64_t elevationSeed = fieldSeed(seed, salt + 2);
        const std::uint64_t sizeSeed = fieldSeed(seed, salt + 3);
        const std::uint64_t countrySeed = fieldSeed(seed, salt + 4);
        for (int localZ = 0; localZ < ChunkSize; ++localZ) {
            for (int localX = 0; localX < ChunkSize; ++localX) {
                const float x = static_cast<float>(chunk.x * ChunkSize + localX);
                const float z = static_cast<float>(chunk.z * ChunkSize + localZ);
                const float country = perlin2(countrySeed, x / FlatTunnel::CountryScale,
                                              z / FlatTunnel::CountryScale);
                const float presence = smoothStep(-0.20f, 0.12f, country);
                if (presence <= 0.0f)
                    continue;
                const float size =
                    std::clamp(0.5f + 1.4f * perlin2(sizeSeed, x / FlatTunnel::SizeScale,
                                                     z / FlatTunnel::SizeScale),
                               0.0f, 1.0f);
                const float halfWidth =
                    (FlatTunnel::HalfWidthMin +
                     (FlatTunnel::HalfWidthMax - FlatTunnel::HalfWidthMin) * size) *
                    presence;
                const float path =
                    perlin2(pathSeed, x / FlatTunnel::PathScale, z / FlatTunnel::PathScale) +
                    0.03f * perlin2(roughSeed, x / 6.0f, z / 6.0f);
                if (std::abs(path) >= halfWidth)
                    continue;
                const float across = std::abs(path) / halfWidth;

                const Column& column = grid.at(localX, localZ);
                const int surface = column.height;
                const int limit = surface > SeaY + 2 ? surface - FlatTunnel::RoofMargin
                                                     : surface - FlatTunnel::SeabedMargin;
                const int low = layer == 0 ? CaveFloor + 14 : 60;
                const int high = std::max(low + 1, layer == 0 ? 70 : surface - 16);
                const float rise =
                    std::clamp(0.5f + 1.4f * perlin2(elevationSeed, x / FlatTunnel::ElevationScale,
                                                     z / FlatTunnel::ElevationScale),
                               0.0f, 1.0f);
                const float center =
                    static_cast<float>(low) + rise * static_cast<float>(high - low);
                const float halfHeight =
                    FlatTunnel::HalfHeightMin +
                    (FlatTunnel::HalfHeightMax - FlatTunnel::HalfHeightMin) * size;
                const int fromY =
                    std::max(CaveFloor + 3, static_cast<int>(std::floor(center - halfHeight)));
                const int toY = std::min(limit, static_cast<int>(std::ceil(center + halfHeight)));
                for (int y = fromY; y <= toY; ++y) {
                    const float dy = (static_cast<float>(y) + 0.5f - center) / halfHeight;
                    if (dy > FlatTunnel::FlatFloor && across * across + dy * dy < 1.0f) {
                        chunk.set(localX, y, localZ, Block::Air);
                    }
                }
            }
        }
    }
}

// ----- deep caves (DEEP_CAVES) --------------------------------------------------
//
// A second, independent set of branching worm caves that start only in the lower part
// of the world, like the "extra underground" caves of Minecraft (about 7% of chunks, only
// up to a limited height, no connection to the surface of their own). Together with the
// normal caves this makes the depths denser and more connected than the upper rock.
// They reuse the worm and ball carvers of the branching caves, with their own seed, and
// are never "open": they cannot make mouths. A function of (seed, position) only.
namespace DeepCave {
constexpr float Chance = 0.09f;  // per source chunk
constexpr int HighestStart = 60; // the worm may still climb above this height
constexpr float RoomChance = 0.30f;
} // namespace DeepCave

void carveDeepCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const std::uint64_t base = fieldSeed(seed, 192);
    for (int sourceZ = chunk.z - ClassicCave::SourceRadius;
         sourceZ <= chunk.z + ClassicCave::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - ClassicCave::SourceRadius;
             sourceX <= chunk.x + ClassicCave::SourceRadius; ++sourceX) {
            CaveRandom random(base, sourceX, sourceZ);
            if (random.unit() >= DeepCave::Chance)
                continue;
            const int caves = 1 + random.below(1 + random.below(1 + random.below(3)));
            for (int cave = 0; cave < caves; ++cave) {
                const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
                const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
                const float y =
                    static_cast<float>(CaveFloor + 8) +
                    random.unit() * static_cast<float>(DeepCave::HighestStart - CaveFloor - 8);
                const float roomDraw = random.unit();
                const float roomSize = random.unit();
                const float roomFlat = random.unit();
                const int extraTunnels = random.below(4);
                int tunnels = 1;
                if (roomDraw < DeepCave::RoomChance) {
                    const float roomRadius = 3.0f + roomSize * 6.5f;
                    carveWormEllipsoid(chunk, grid, x + 1.0f, y, z, roomRadius,
                                       roomRadius * (0.4f + 0.5f * roomFlat), false);
                    tunnels += extraTunnels;
                }
                for (int tunnel = 0; tunnel < tunnels; ++tunnel) {
                    const float yaw = random.unit() * 6.2831853f;
                    const float pitch = (random.unit() - 0.5f) * 0.25f;
                    float width = random.unit() * 2.0f + random.unit();
                    if (random.unit() < 0.10f)
                        width *= random.unit() * random.unit() * 3.0f + 1.0f;
                    const int steps = 85 + random.below(28);
                    const std::uint64_t wormSeed = random.next();
                    carveBranchWorm(chunk, grid, wormSeed, x, y, z, width, yaw, pitch, 0, steps,
                                    false);
                }
            }
        }
    }
}

// ----- large dripstone (LARGE_DRIPSTONE) ----------------------------------------
//
// Thick dripstone columns that hang from the ceiling and rise from the floor of a cave,
// often meeting in the middle, written from what the large-dripstone feature of
// Minecraft does (the idea, not its code):
//  * inside a dripstone zone, pick a vertical air gap 4 to 30 blocks high; the root
//    radius is random but limited to a third of the gap, so low caves get thin columns;
//  * a stalactite (from the ceiling) and a stalagmite (from the floor) are built from
//    the same radius, each with its own height scale and "bluntness" (how wide the tip
//    stays: a blunt one ends flat, a sharp one ends in a point);
//  * the height at each distance from the axis follows a concave horn profile, so the
//    column is thick at the root and thin at the tip; a fifth of the cells are shortened;
//  * thick, blunt columns lean sideways with the height (a "wind" offset), so they are
//    not all plumb;
//  * a root is only built when most of the stone layer it grows from is really solid;
//    otherwise its radius is halved, and below radius 2 it is dropped.
// Every column lies completely inside its own chunk (a margin of the radius plus the
// lean), and only uses that chunk's blocks, so chunk borders always agree.
namespace LargeDripstone {
constexpr int BaseAttempts = 20;
constexpr int ExtraAttempts = 20;
constexpr float MinZone = 0.25f; // zone strength (0..1) needed here
constexpr int MinGap = 4;
constexpr int MaxGap = 30;
constexpr int MinRadius = 2;
constexpr int MaxRadius = 6;
constexpr float RadiusToGap = 0.33f;
constexpr int MaxLean = 3;
constexpr float MinRadiusForLean = 4.0f;
constexpr float MinBluntnessForLean = 0.6f;
constexpr float EmbeddedShare = 0.7f;
} // namespace LargeDripstone

namespace large_dripstone_detail {
bool isEmpty(Block block) {
    return block == Block::Air || isPointedDripstone(block) || isAnyWater(block);
}
bool isRock(Block block) {
    return !isEmpty(block) && !isPlantBlock(block) && !isSeagrassBlock(block);
}

struct Lean {
    float x = 0.0f;
    float z = 0.0f;
    int originY = 0;
    int limit = 0;
    int dx(int y) const {
        return std::clamp(static_cast<int>(std::floor(x * static_cast<float>(originY - y))), -limit,
                          limit);
    }
    int dz(int y) const {
        return std::clamp(static_cast<int>(std::floor(z * static_cast<float>(originY - y))), -limit,
                          limit);
    }
};

struct Horn {
    int rootY; // first cell of the column, next to the rock it grows from
    bool up;   // stalagmite when true
    int radius;
    float bluntness;
    float scale;

    // Height of the horn at distance `distance` from its axis: tall in the middle,
    // zero at the root radius. A blunt horn stops growing taller inside its tip radius.
    int heightAt(float distance) const {
        const float effective = std::max(distance, bluntness * 0.7f);
        const float t = effective / static_cast<float>(radius);
        if (t >= 1.0f)
            return 0;
        return static_cast<int>(scale * static_cast<float>(radius) * 2.2f *
                                std::pow(1.0f - t, 1.8f));
    }
    bool suitableForLean() const {
        return static_cast<float>(radius) >= LargeDripstone::MinRadiusForLean &&
               bluntness >= LargeDripstone::MinBluntnessForLean;
    }
};

// Most of the stone layer under the root (over a stalagmite) or over it (under a
// stalactite) must be solid, or the column would stand on air.
bool embedded(const Chunk& chunk, const Horn& horn, int centerX, int centerZ, const Lean& lean) {
    const int layer = horn.up ? horn.rootY - 1 : horn.rootY + 1;
    int solid = 0;
    int total = 0;
    for (int dz = -horn.radius; dz <= horn.radius; ++dz) {
        for (int dx = -horn.radius; dx <= horn.radius; ++dx) {
            if (dx * dx + dz * dz > horn.radius * horn.radius)
                continue;
            ++total;
            if (isRock(chunk.get(centerX + dx + lean.dx(horn.rootY), layer,
                                 centerZ + dz + lean.dz(horn.rootY)))) {
                ++solid;
            }
        }
    }
    return static_cast<float>(solid) >= LargeDripstone::EmbeddedShare * static_cast<float>(total);
}

void build(Chunk& chunk, const Horn& horn, int centerX, int centerZ, const Lean& lean, int highest,
           CaveRandom& random) {
    for (int dz = -horn.radius; dz <= horn.radius; ++dz) {
        for (int dx = -horn.radius; dx <= horn.radius; ++dx) {
            const float distance = std::sqrt(static_cast<float>(dx * dx + dz * dz));
            if (distance > static_cast<float>(horn.radius))
                continue;
            int height = horn.heightAt(distance);
            if (height <= 0)
                continue;
            if (random.unit() < 0.2f) {
                height =
                    static_cast<int>(static_cast<float>(height) * (0.8f + 0.2f * random.unit()));
            }
            bool leftRock = false;
            for (int i = 0; i < height; ++i) {
                const int y = horn.up ? horn.rootY + i : horn.rootY - i;
                if (y < CaveFloor + 1 || y > highest)
                    break;
                const int x = centerX + dx + lean.dx(y);
                const int z = centerZ + dz + lean.dz(y);
                const Block block = chunk.get(x, y, z);
                if (isEmpty(block)) {
                    chunk.set(x, y, z, Block::DripstoneBlock);
                    leftRock = true;
                } else if (leftRock && isRock(block)) {
                    break; // ran into the far wall
                }
            }
        }
    }
}
} // namespace large_dripstone_detail

void carveLargeDripstone(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    using namespace large_dripstone_detail;
    CaveRandom random(fieldSeed(seed, 193), chunk.x, chunk.z);
    const std::uint64_t zoneSeed = fieldSeed(seed, 170); // the zones of the dripstone caves
    const int attempts =
        LargeDripstone::BaseAttempts + random.below(LargeDripstone::ExtraAttempts + 1);
    for (int attempt = 0; attempt < attempts; ++attempt) {
        const int radiusWanted =
            LargeDripstone::MinRadius +
            random.below(LargeDripstone::MaxRadius - LargeDripstone::MinRadius + 1);
        const int low = radiusWanted;
        const int high = ChunkSize - 1 - radiusWanted;
        const int lean = std::min(LargeDripstone::MaxLean, (high - low) / 2);
        const int centerX = low + lean + random.below(high - low - 2 * lean + 1);
        const int centerZ = low + lean + random.below(high - low - 2 * lean + 1);
        const float gapDraw = random.unit();
        const float scaleDraw[2] = {random.unit(), random.unit()};
        const float bluntDraw[2] = {random.unit(), random.unit()};
        const float windSpeed = random.unit() * 0.3f;
        const float windAngle = random.unit() * 3.14159265f;

        const float zone = perlin2(
            zoneSeed, static_cast<float>(chunk.x * ChunkSize + centerX) / DripstoneCave::ZoneScale,
            static_cast<float>(chunk.z * ChunkSize + centerZ) / DripstoneCave::ZoneScale);
        const float strength =
            std::clamp((zone - DripstoneCave::ZoneThreshold) / DripstoneCave::ZoneRamp, 0.0f, 1.0f);
        if (strength < LargeDripstone::MinZone)
            continue;

        // Vertical air gaps of the centre column: rock below, rock above.
        const int top =
            std::min(grid.at(centerX, centerZ).height - DripstoneCave::MinDepth, ChunkHeight - 3);
        struct Gap {
            int floor;
            int ceiling;
        };
        std::array<Gap, 16> gaps{};
        int gapCount = 0;
        int floorY = -1;
        for (int y = CaveFloor + 2; y <= top && gapCount < 16; ++y) {
            const Block block = chunk.get(centerX, y, centerZ);
            if (isRock(block)) {
                if (floorY >= 0) {
                    const int height = y - floorY - 1;
                    if (height >= LargeDripstone::MinGap && height <= LargeDripstone::MaxGap) {
                        gaps[static_cast<std::size_t>(gapCount++)] = {floorY, y};
                    }
                }
                floorY = y;
            } else if (!isEmpty(block)) {
                floorY = -1; // a plant or something else: not a clean gap
            }
        }
        if (gapCount == 0)
            continue;
        const Gap gap = gaps[static_cast<std::size_t>(
            std::min(gapCount - 1, static_cast<int>(gapDraw * static_cast<float>(gapCount))))];
        const int gapHeight = gap.ceiling - gap.floor - 1;

        const int byHeight =
            static_cast<int>(static_cast<float>(gapHeight) * LargeDripstone::RadiusToGap);
        const int radius = std::min(radiusWanted, std::max(LargeDripstone::MinRadius, byHeight));

        Horn stalactite{gap.ceiling - 1, false, radius, 0.3f + 0.6f * bluntDraw[0],
                        0.4f + 1.6f * scaleDraw[0]};
        Horn stalagmite{gap.floor + 1, true, radius, 0.4f + 0.6f * bluntDraw[1],
                        0.4f + 1.6f * scaleDraw[1]};
        Lean wind;
        if (stalactite.suitableForLean() && stalagmite.suitableForLean() && lean > 0) {
            wind.x = std::cos(windAngle) * windSpeed;
            wind.z = std::sin(windAngle) * windSpeed;
            wind.originY = (gap.floor + gap.ceiling) / 2;
            wind.limit = lean;
        }
        for (Horn* horn : {&stalactite, &stalagmite}) {
            while (horn->radius > 1 && !embedded(chunk, *horn, centerX, centerZ, wind)) {
                horn->radius /= 2;
            }
            if (horn->radius <= 1)
                continue;
            build(chunk, *horn, centerX, centerZ, wind, top, random);
        }
    }
}

// ----- dripstone clusters (DRIPSTONE_CLUSTERS) ----------------------------------
//
// Written from what the dripstone features of Minecraft do (the idea, not its code):
//  * a cluster is a rectangle, 2 to 8 blocks from its middle, in a dripstone zone. A column
//    of it is decorated with a chance of 10% at the very edge, 100% from 3 blocks inside.
//    Around the height of the cluster the column is scanned, 12 blocks up and down, for the
//    ceiling and the floor of the cave;
//  * with the wetness of the cluster a pool of water replaces the floor block (when stone
//    surrounds it); a layer of dripstone, 2 to 4 blocks thick, replaces the rock under the
//    ceiling and over the floor; from these layers a stalactite and a stalagmite grow, taller
//    near the middle of the cluster; where they would cross they meet exactly, and when
//    together they fill the whole gap their tips merge (half of the time);
//  * small pointed dripstone: spots scattered in groups; each puts a patch of dripstone (a
//    plus that may spread) on a ceiling or a floor and a spike of 1, sometimes 2 blocks on it.
// Clusters cross chunk borders. A cluster only comes from (seed, source chunk, number), the
// random numbers of a column are hashes of its position, and a column looks only at its own
// blocks, so every chunk builds the part that lies inside itself and the borders match. (The
// one look at a neighbour column, the rim of a pool, treats a column outside the chunk as
// "not stone": a pool never touches a chunk border.)
namespace DripstoneCluster {
constexpr int SourceRadius = 1;  // chunks: a cluster reaches at most 8 blocks, a spot 13
constexpr int BaseAttempts = 48; // clusters tried per chunk: 48 to 96
constexpr int ExtraAttempts = 48;
constexpr int LowestY = CaveFloor + 2;
constexpr int HighestY = Depth + SeaLevel + 24;
constexpr int SearchRange = 12; // blocks up and down to the ceiling and the floor
constexpr int MinHeight = 3;
constexpr int MaxHeight = 6;
constexpr int MinRadius = 2;
constexpr int MaxRadius = 8;
constexpr int MaxHeightDiff = 1; // stalagmite height = stalactite height +- this
constexpr float HeightDeviation = 3.0f;
constexpr int MinLayer = 2; // thickness of the dripstone layer
constexpr int MaxLayer = 4;
constexpr float MinDensity = 0.3f; // share of the columns that grow a spike
constexpr float MaxDensity = 0.7f;
constexpr float WetnessMean = 0.1f; // chance of a pool in a column
constexpr float WetnessDeviation = 0.3f;
constexpr float WetnessMin = 0.1f;
constexpr float WetnessMax = 0.9f;
constexpr float ChanceAtEdge = 0.1f;
constexpr int EdgeDistance = 3;
constexpr int CenterBiasDistance = 8; // spikes are taller within this distance of the middle
constexpr float MinZone = 0.25f;      // zone strength (0..1) needed at the middle
constexpr int PointedBaseCount = 192; // spots per chunk: 192 to 256
constexpr int PointedExtraCount = 64;
constexpr int PointedMaxRepeats = 5; // each spot is used 1 to 5 times around itself
constexpr float PointedSpread = 0.7f;
constexpr float PointedSpread2 = 0.5f;
constexpr float PointedSpread3 = 0.5f;
constexpr float PointedTaller = 0.2f;
} // namespace DripstoneCluster

namespace dripstone_cluster_detail {
// Salts of the random numbers of one column.
enum Salt : int {
    SaltPool = 1,
    SaltWantStalactite,
    SaltWantStalagmite,
    SaltCeilingLayer,
    SaltFloorLayer,
    SaltStalactiteRoll,
    SaltStalactiteA,
    SaltStalactiteB,
    SaltStalagmiteRoll,
    SaltStalagmiteA,
    SaltStalagmiteB,
    SaltHeightDiff,
    SaltOverlap,
    SaltMerge,
    SaltPointedDirection,
    SaltTaller,
    SaltPatch = 20
};

struct DripCluster {
    int centerX;
    int centerZ;
    int y;
    int height;
    int xRadius;
    int zRadius;
    float wetness;
    float density;
    std::uint64_t key;
    bool openOnly; // DRIPSTONE_ZONES: only the open parts of the cave count
};

bool emptyOrWater(Block block) {
    return block == Block::Air || isAnyWater(block);
}
bool replaceable(Block block) {
    return block == Block::Stone || block == Block::Deepslate || block == Block::Dirt;
}
bool baseBlock(Block block) {
    return block == Block::DripstoneBlock || replaceable(block);
}
bool baseStone(Block block) {
    return block == Block::Stone || block == Block::Deepslate;
}
bool inColumn(int localX, int localZ) {
    return localX >= 0 && localX < ChunkSize && localZ >= 0 && localZ < ChunkSize;
}
bool inHeight(int y) {
    return y >= 1 && y < ChunkHeight - 1;
}

float unitAt(std::uint64_t key, int x, int salt, int z) {
    return static_cast<float>(seededHash(key, x, salt, z) & 0x00ffffffU) / 16777216.0f;
}

// A normal-distributed number from two uniform numbers in [0, 1), clamped.
float clampedNormal(float u1, float u2, float mean, float deviation, float low, float high) {
    const float radius = std::sqrt(-2.0f * std::log(std::max(u1, 1.0e-6f)));
    const float gauss = radius * std::cos(6.2831853f * u2);
    return std::clamp(mean + deviation * gauss, low, high);
}

float clampedMap(float value, float inLow, float inHigh, float outLow, float outHigh) {
    const float t = std::clamp((value - inLow) / (inHigh - inLow), 0.0f, 1.0f);
    return outLow + (outHigh - outLow) * t;
}

// low..high, both included, from a number in [0, 1).
int betweenInclusive(float unit, int low, int high) {
    if (high <= low)
        return low;
    return low + std::min(high - low, static_cast<int>(unit * static_cast<float>(high - low + 1)));
}

float zoneAt(std::uint64_t zoneSeed, int worldX, int worldZ) {
    const DripstoneTuning& tuning = dripstoneTuning();
    const float zone = perlin2(zoneSeed, static_cast<float>(worldX) / tuning.zoneScale,
                               static_cast<float>(worldZ) / tuning.zoneScale);
    return std::clamp((zone - tuning.zoneThreshold) / tuning.zoneRamp, 0.0f, 1.0f);
}

int clusterTop(const ColumnGrid& grid, int localX, int localZ) {
    return std::min(grid.at(localX, localZ).height - DripstoneCave::MinDepth, ChunkHeight - 3);
}

// A pool needs stone all around and below, and no water above.
bool canPlacePool(Chunk& chunk, int localX, int floorY, int localZ) {
    const Block floorBlock = chunk.get(localX, floorY, localZ);
    if (isAnyWater(floorBlock) || floorBlock == Block::DripstoneBlock ||
        isPointedDripstone(floorBlock)) {
        return false;
    }
    if (isAnyWater(chunk.get(localX, floorY + 1, localZ)))
        return false;
    constexpr int steps[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    for (const auto& step : steps) {
        const int x = localX + step[0];
        const int z = localZ + step[1];
        if (!inColumn(x, z))
            return false;
        const Block side = chunk.get(x, floorY, z);
        if (!baseStone(side) && !isAnyWater(side))
            return false;
    }
    const Block below = chunk.get(localX, floorY - 1, localZ);
    return baseStone(below) || isAnyWater(below);
}

// Turns up to `count` blocks of rock into dripstone, from y in direction `step`.
void replaceWithBase(Chunk& chunk, int localX, int y, int localZ, int count, int step) {
    for (int i = 0; i < count; ++i, y += step) {
        if (!inHeight(y))
            return;
        const Block block = chunk.get(localX, y, localZ);
        if (block == Block::DripstoneBlock)
            continue; // already dripstone: one layer done
        if (!replaceable(block))
            return;
        chunk.set(localX, y, localZ, Block::DripstoneBlock);
    }
}

// A column of pointed dripstone from `startY` (next to its root) in the direction of its
// tip. It only grows from dripstone or from rock it may replace.
void growColumn(Chunk& chunk, int localX, int startY, int localZ, bool up, int height,
                bool merged) {
    if (height <= 0)
        return;
    const int step = up ? 1 : -1;
    if (!baseBlock(chunk.get(localX, startY - step, localZ)))
        return;
    int room = 0;
    while (room < height && inHeight(startY + step * room) &&
           emptyOrWater(chunk.get(localX, startY + step * room, localZ))) {
        ++room;
    }
    if (room == 0)
        return;
    const bool mergedTip = merged && room == height; // a column cut short is not a merged one
    for (int i = 0; i < room; ++i) {
        chunk.set(localX, startY + step * i, localZ, pointedDripstoneAt(up, room, i, mergedTip));
    }
}

// How tall a spike of the cluster is in this column: none with the chance 1 - density,
// else a normal number around half of `maxHeight` in the middle of the cluster and around 0
// from 8 blocks away.
int speleothemHeight(const DripCluster& cluster, int dx, int dz, int maxHeight, float densityRoll,
                     float u1, float u2) {
    if (maxHeight <= 0 || densityRoll > cluster.density)
        return 0;
    const int distance = std::abs(dx) + std::abs(dz);
    const float mean = clampedMap(static_cast<float>(distance), 0.0f,
                                  static_cast<float>(DripstoneCluster::CenterBiasDistance),
                                  static_cast<float>(maxHeight) / 2.0f, 0.0f);
    return static_cast<int>(clampedNormal(u1, u2, mean, DripstoneCluster::HeightDeviation, 0.0f,
                                          static_cast<float>(maxHeight)));
}

void placeClusterColumn(Chunk& chunk, const DripCluster& cluster, int localX, int localZ, int dx,
                        int dz, int top) {
    using namespace DripstoneCluster;
    const int worldX = chunk.x * ChunkSize + localX;
    const int worldZ = chunk.z * ChunkSize + localZ;
    const auto draw = [&](int salt) { return unitAt(cluster.key, worldX, salt, worldZ); };

    // The cluster only works where its height is inside the cave.
    const int y0 = cluster.y;
    if (y0 < CaveFloor + 1 || y0 > top || !emptyOrWater(chunk.get(localX, y0, localZ)))
        return;

    int ceilingY = -1;
    for (int y = y0 + 1; y <= y0 + SearchRange && y <= top; ++y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            ceilingY = y;
            break;
        }
    }
    int floorY = -1;
    for (int y = y0 - 1; y >= y0 - SearchRange && y >= CaveFloor; --y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            floorY = y;
            break;
        }
    }
    if (ceilingY < 0 && floorY < 0)
        return;
    const bool hasCeiling = ceilingY >= 0;
    const bool hasFloor = floorY >= 0;

    // DRIPSTONE_ZONES: outside a dripstone chamber a column counts according to its gap.
    if (cluster.openOnly) {
        const int gap = hasCeiling && hasFloor ? ceilingY - floorY - 1 : dripstoneTuning().openFull;
        if (draw(60) >= dripstoneOpenness(gap))
            return;
    }

    const int fromEdge = std::min(cluster.xRadius - std::abs(dx), cluster.zRadius - std::abs(dz));
    const float chance = clampedMap(static_cast<float>(fromEdge), 0.0f,
                                    static_cast<float>(EdgeDistance), ChanceAtEdge, 1.0f);

    // A pool: the floor block becomes water and the floor moves one block down.
    if (hasFloor && draw(SaltPool) < cluster.wetness &&
        canPlacePool(chunk, localX, floorY, localZ)) {
        chunk.set(localX, floorY, localZ, Block::Water);
        --floorY;
    }

    const auto layer = [&](float unit) { return betweenInclusive(unit, MinLayer, MaxLayer); };
    int stalactiteHeight = 0;
    if (hasCeiling && draw(SaltWantStalactite) < chance) {
        replaceWithBase(chunk, localX, ceilingY, localZ, layer(draw(SaltCeilingLayer)), 1);
        const int maxHeight =
            hasFloor ? std::min(cluster.height, ceilingY - floorY) : cluster.height;
        stalactiteHeight = speleothemHeight(cluster, dx, dz, maxHeight, draw(SaltStalactiteRoll),
                                            draw(SaltStalactiteA), draw(SaltStalactiteB));
    }
    int stalagmiteHeight = 0;
    if (hasFloor && draw(SaltWantStalagmite) < chance) {
        replaceWithBase(chunk, localX, floorY, localZ, layer(draw(SaltFloorLayer)), -1);
        stalagmiteHeight =
            hasCeiling
                ? std::max(0, stalactiteHeight + betweenInclusive(draw(SaltHeightDiff),
                                                                  -MaxHeightDiff, MaxHeightDiff))
                : speleothemHeight(cluster, dx, dz, cluster.height, draw(SaltStalagmiteRoll),
                                   draw(SaltStalagmiteA), draw(SaltStalagmiteB));
    }

    // Where the two would cross, they meet exactly.
    int actualStalactite = stalactiteHeight;
    int actualStalagmite = stalagmiteHeight;
    if (hasCeiling && hasFloor && ceilingY - stalactiteHeight <= floorY + stalagmiteHeight) {
        const int lowestBottom = std::max(ceilingY - stalactiteHeight, floorY + 1);
        const int highestTop = std::min(floorY + stalagmiteHeight, ceilingY - 1);
        const int bottom = betweenInclusive(draw(SaltOverlap), lowestBottom, highestTop + 1);
        actualStalactite = ceilingY - bottom;
        actualStalagmite = bottom - 1 - floorY;
    }
    const bool merged = draw(SaltMerge) < 0.5f && hasCeiling && hasFloor && actualStalactite > 0 &&
                        actualStalagmite > 0 &&
                        actualStalactite + actualStalagmite == ceilingY - floorY - 1;

    if (hasCeiling)
        growColumn(chunk, localX, ceilingY - 1, localZ, false, actualStalactite, merged);
    if (hasFloor)
        growColumn(chunk, localX, floorY + 1, localZ, true, actualStalagmite, merged);
}

// One spot of small pointed dripstone: looks (up or down, 12 blocks) for rock, puts a patch of
// dripstone on it and a spike of 1, sometimes 2 blocks.
void placeSmallPointed(Chunk& chunk, int localX, int y, int localZ, int top, bool scanDown,
                       std::uint64_t key, bool openOnly) {
    using namespace DripstoneCluster;
    if (y < CaveFloor + 1 || y > top || !emptyOrWater(chunk.get(localX, y, localZ)))
        return;
    const int worldX = chunk.x * ChunkSize + localX;
    const int worldZ = chunk.z * ChunkSize + localZ;
    const auto draw = [&](int salt) { return unitAt(key, worldX, salt, worldZ); };

    const int scanStep = scanDown ? -1 : 1;
    int solidY = -1;
    int scanY = y;
    for (int i = 0; i < SearchRange; ++i, scanY += scanStep) {
        if (scanY < CaveFloor || scanY > top)
            break;
        if (!emptyOrWater(chunk.get(localX, scanY, localZ))) {
            solidY = scanY;
            break;
        }
    }
    if (solidY < 0)
        return;
    const int cellY = solidY - scanStep; // the free cell next to the rock

    const bool above = baseBlock(chunk.get(localX, cellY + 1, localZ));
    const bool below = baseBlock(chunk.get(localX, cellY - 1, localZ));
    bool up = false;
    if (above && below) {
        up = draw(SaltPointedDirection) >= 0.5f;
    } else if (below) {
        up = true;
    } else if (!above) {
        return;
    }
    const int tipStep = up ? 1 : -1;
    const int rootY = cellY - tipStep;

    // DRIPSTONE_ZONES: outside a dripstone chamber the spike needs an open cave.
    if (openOnly) {
        int gap = 1;
        for (int yy = cellY + tipStep; gap < dripstoneTuning().openFull && inHeight(yy) &&
                                       emptyOrWater(chunk.get(localX, yy, localZ));
             yy += tipStep) {
            ++gap;
        }
        if (draw(61) >= dripstoneOpenness(gap))
            return;
    }

    const auto putBase = [&](int x, int py, int z) {
        if (!inColumn(x, z) || !inHeight(py))
            return;
        if (replaceable(chunk.get(x, py, z)))
            chunk.set(x, py, z, Block::DripstoneBlock);
    };
    constexpr int dirs4[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
    constexpr int dirs6[6][3] = {{1, 0, 0},  {-1, 0, 0}, {0, 1, 0},
                                 {0, -1, 0}, {0, 0, 1},  {0, 0, -1}};
    putBase(localX, rootY, localZ);
    for (int d = 0; d < 4; ++d) {
        const int salt = SaltPatch + d * 5;
        if (draw(salt) > PointedSpread)
            continue;
        const int x1 = localX + dirs4[d][0];
        const int z1 = localZ + dirs4[d][1];
        putBase(x1, rootY, z1);
        if (draw(salt + 1) > PointedSpread2)
            continue;
        const int* dir2 = dirs6[std::min(5, static_cast<int>(draw(salt + 2) * 6.0f))];
        const int x2 = x1 + dir2[0];
        const int y2 = rootY + dir2[1];
        const int z2 = z1 + dir2[2];
        putBase(x2, y2, z2);
        if (draw(salt + 3) > PointedSpread3)
            continue;
        const int* dir3 = dirs6[std::min(5, static_cast<int>(draw(salt + 4) * 6.0f))];
        putBase(x2 + dir3[0], y2 + dir3[1], z2 + dir3[2]);
    }

    const bool taller = draw(SaltTaller) < PointedTaller &&
                        emptyOrWater(chunk.get(localX, cellY + tipStep, localZ));
    growColumn(chunk, localX, cellY, localZ, up, taller ? 2 : 1, false);
}
} // namespace dripstone_cluster_detail

void carveDripstoneClusters(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                            std::uint32_t generatorVersion) {
    const DripstoneTuningScope tuningScope(generatorVersion); // DRIPSTONE_BOOST
    using namespace DripstoneCluster;
    using namespace dripstone_cluster_detail;
    const std::uint64_t zoneSeed = fieldSeed(seed, 170); // the zones of the dripstone caves
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const bool tied =
        generatorVersion >= WorldSave::DripstoneZoneGeneratorVersion; // DRIPSTONE_ZONES
    DripstoneChambers chambers;
    if (tied)
        chambers = collectDripstoneChambers(seed, minX, minZ, generatorVersion);
    const auto sourceKey = [](std::uint64_t base, int sourceX, int sourceZ, int a, int b) {
        return base +
               static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceX)) *
                   0x9E3779B97F4A7C15ULL +
               static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceZ)) *
                   0xC2B2AE3D27D4EB4FULL +
               static_cast<std::uint64_t>(a) * 0x165667B19E3779F9ULL +
               static_cast<std::uint64_t>(b) * 0x27D4EB2F165667C5ULL;
    };

    // 1. Clusters.
    for (int sourceZ = chunk.z - SourceRadius; sourceZ <= chunk.z + SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - SourceRadius; sourceX <= chunk.x + SourceRadius; ++sourceX) {
            CaveRandom random(fieldSeed(seed, 196), sourceX, sourceZ);
            const int attempts = BaseAttempts + random.below(ExtraAttempts + 1);
            for (int attempt = 0; attempt < attempts; ++attempt) {
                // The same numbers in the same order for every chunk, whatever happens next.
                DripCluster cluster{};
                cluster.centerX = sourceX * ChunkSize + random.below(ChunkSize);
                cluster.centerZ = sourceZ * ChunkSize + random.below(ChunkSize);
                cluster.y = LowestY + random.below(HighestY - LowestY + 1);
                cluster.height = MinHeight + random.below(MaxHeight - MinHeight + 1);
                cluster.xRadius = MinRadius + random.below(MaxRadius - MinRadius + 1);
                cluster.zRadius = MinRadius + random.below(MaxRadius - MinRadius + 1);
                const float wetA = random.unit();
                const float wetB = random.unit();
                cluster.wetness = clampedNormal(wetA, wetB, WetnessMean, WetnessDeviation,
                                                WetnessMin, WetnessMax);
                cluster.density = MinDensity + (MaxDensity - MinDensity) * random.unit();

                if (cluster.centerX + cluster.xRadius < minX ||
                    cluster.centerX - cluster.xRadius >= minX + ChunkSize ||
                    cluster.centerZ + cluster.zRadius < minZ ||
                    cluster.centerZ - cluster.zRadius >= minZ + ChunkSize) {
                    continue;
                }
                const bool inChamber =
                    tied && chambers.strengthAt(static_cast<float>(cluster.centerX),
                                                static_cast<float>(cluster.y),
                                                static_cast<float>(cluster.centerZ)) >= MinZone;
                if (!inChamber && zoneAt(zoneSeed, cluster.centerX, cluster.centerZ) < MinZone)
                    continue;
                cluster.openOnly = tied && !inChamber;
                cluster.key = sourceKey(fieldSeed(seed, 197), sourceX, sourceZ, attempt, 0);

                const int fromDx = std::max(-cluster.xRadius, minX - cluster.centerX);
                const int toDx = std::min(cluster.xRadius, minX + ChunkSize - 1 - cluster.centerX);
                const int fromDz = std::max(-cluster.zRadius, minZ - cluster.centerZ);
                const int toDz = std::min(cluster.zRadius, minZ + ChunkSize - 1 - cluster.centerZ);
                for (int dz = fromDz; dz <= toDz; ++dz) {
                    for (int dx = fromDx; dx <= toDx; ++dx) {
                        const int localX = cluster.centerX + dx - minX;
                        const int localZ = cluster.centerZ + dz - minZ;
                        placeClusterColumn(chunk, cluster, localX, localZ, dx, dz,
                                           clusterTop(grid, localX, localZ));
                    }
                }
            }
        }
    }

    // 2. Small pointed dripstone: spots in groups.
    for (int sourceZ = chunk.z - SourceRadius; sourceZ <= chunk.z + SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - SourceRadius; sourceX <= chunk.x + SourceRadius; ++sourceX) {
            CaveRandom random(fieldSeed(seed, 198), sourceX, sourceZ);
            const int spots = PointedBaseCount + random.below(PointedExtraCount + 1);
            for (int spot = 0; spot < spots; ++spot) {
                const int baseX = sourceX * ChunkSize + random.below(ChunkSize);
                const int baseZ = sourceZ * ChunkSize + random.below(ChunkSize);
                const int baseY = LowestY + random.below(HighestY - LowestY + 1);
                const int repeats = 1 + random.below(PointedMaxRepeats);
                int zoneKnown = 0; // 0 = not looked at yet, 1 = in a zone, -1 = outside
                bool spotOpenOnly = false;
                for (int repeat = 0; repeat < repeats; ++repeat) {
                    float u[7];
                    for (float& value : u)
                        value = random.unit();
                    const int x = baseX + static_cast<int>(std::lround(clampedNormal(
                                              u[0], u[1], 0.0f, 3.0f, -10.0f, 10.0f)));
                    const int z = baseZ + static_cast<int>(std::lround(clampedNormal(
                                              u[2], u[3], 0.0f, 3.0f, -10.0f, 10.0f)));
                    const int y = baseY + static_cast<int>(std::lround(
                                              clampedNormal(u[4], u[5], 0.0f, 0.6f, -2.0f, 2.0f)));
                    const int localX = x - minX;
                    const int localZ = z - minZ;
                    if (!inColumn(localX, localZ))
                        continue;
                    if (zoneKnown == 0) {
                        zoneKnown = zoneAt(zoneSeed, baseX, baseZ) >= MinZone ? 1 : -1;
                        spotOpenOnly = tied;
                        if (tied && chambers.strengthAt(static_cast<float>(baseX),
                                                        static_cast<float>(baseY),
                                                        static_cast<float>(baseZ)) >= MinZone) {
                            zoneKnown = 1; // DRIPSTONE_ZONES: a dripstone chamber
                            spotOpenOnly = false;
                        }
                    }
                    if (zoneKnown < 0)
                        continue;
                    placeSmallPointed(
                        chunk, localX, y, localZ, clusterTop(grid, localX, localZ), u[6] < 0.5f,
                        sourceKey(fieldSeed(seed, 199), sourceX, sourceZ, spot, repeat),
                        spotOpenOnly);
                }
            }
        }
    }
}

// ----- large dripstone, version 2 (LARGE_DRIPSTONE_V2) ---------------------------
//
// The big columns of the dripstone caves at their real size, written from what the
// large-dripstone feature of Minecraft does (the idea, not its code):
//  * a site has a position and a height to look from, a stalactite and a stalagmite (each with
//    its own height scale and bluntness) and a wind that makes thick, blunt columns lean;
//  * every column of the footprint looks 30 blocks up and down from the height of the site
//    for the floor and the ceiling of the cave (at least 4 blocks apart); the radius is random
//    between 3 and a third of that gap (at most 16);
//  * the height at a distance from the axis follows the profile of Minecraft: a thick root
//    and a thin needle in the middle (a sharp column ends in a point, a blunt one flat); a
//    fifth of the cells are shortened by up to 20%;
//  * both columns grow from the floor and the ceiling of every column they cover, so they
//    follow an uneven floor and meet in the middle when the cave is low; only air and water
//    are filled and a column stops where it reaches the far wall.
// A site only comes from (seed, source chunk, number); a column of its footprint only looks at
// its own blocks and at hashes of its position, so every chunk builds the part of every site
// that lies inside itself and the borders match.
namespace LargeDripstone2 {
constexpr int SourceRadius = 1; // chunks: radius + lean never goes beyond 16 blocks
constexpr int Reach = 16;
constexpr int BaseAttempts = 10; // sites per chunk: 10 to 48
constexpr int ExtraAttempts = 38;
constexpr int SearchRange = 30; // blocks up and down to the floor and the ceiling
constexpr int MinGap = 4;
constexpr int MinRadius = 3;
constexpr int MaxRadius = 16;
constexpr float RadiusToGap = 0.33f;
constexpr float MinScale = 0.4f;
constexpr float MaxScale = 2.0f;
constexpr float StalactiteMinBluntness = 0.3f;
constexpr float StalactiteMaxBluntness = 0.9f;
constexpr float StalagmiteMinBluntness = 0.4f;
constexpr float StalagmiteMaxBluntness = 1.0f;
constexpr float MaxWindSpeed = 0.3f;
constexpr int MinRadiusForWind = 4;
constexpr float MinBluntnessForWind = 0.6f;
constexpr float ShortenedShare = 0.2f; // of the cells, shortened by 0 to 20%
constexpr float MinZone = 0.25f;       // zone strength (0..1) needed at the site
} // namespace LargeDripstone2

namespace large_dripstone2_detail {
struct Site {
    int centerX;
    int centerZ;
    int y;
    float radiusUnit;
    float scale[2]; // [0] stalactite, [1] stalagmite
    float bluntness[2];
    float windX;
    float windZ;
    std::uint64_t key;
    bool openOnly; // DRIPSTONE_ZONES: needs a gap of LargeOpenGap blocks
};

// Height of a column of the given radius at `distance` from its axis. Zero at the root radius,
// very tall in the middle; below `bluntness` the profile is cut flat.
int hornHeight(float distance, int radius, float scale, float bluntness) {
    const double d = std::max(static_cast<double>(distance), static_cast<double>(bluntness));
    const double r = d / static_cast<double>(radius) * 0.384;
    const double h =
        scale * (0.75 * std::pow(r, 4.0 / 3.0) - std::pow(r, 2.0 / 3.0) - std::log(r) / 3.0);
    if (h <= 0.0)
        return 0;
    return static_cast<int>(h / 0.384 * static_cast<double>(radius));
}

int windOffset(float speed, int heightAboveSite, int limit) {
    return std::clamp(static_cast<int>(std::floor(speed * static_cast<float>(heightAboveSite))),
                      -limit, limit);
}

void placeLargeColumn(Chunk& chunk, const Site& site, int localX, int localZ, int top) {
    using namespace LargeDripstone2;
    using dripstone_cluster_detail::betweenInclusive;
    using dripstone_cluster_detail::emptyOrWater;
    using dripstone_cluster_detail::unitAt;
    const int y0 = site.y;
    if (y0 < CaveFloor + 2 || y0 > top || !emptyOrWater(chunk.get(localX, y0, localZ)))
        return;

    int ceilingY = -1;
    for (int y = y0 + 1; y <= y0 + SearchRange && y <= top; ++y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            ceilingY = y;
            break;
        }
    }
    if (ceilingY < 0)
        return;
    int floorY = -1;
    for (int y = y0 - 1; y >= y0 - SearchRange && y >= CaveFloor; --y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            floorY = y;
            break;
        }
    }
    if (floorY < 0)
        return;
    const int gap = ceilingY - floorY - 1;
    if (gap < MinGap)
        return;
    if (site.openOnly && gap < dripstoneTuning().largeOpenGap)
        return; // DRIPSTONE_ZONES

    const int maxRadius =
        std::clamp(static_cast<int>(static_cast<float>(gap) * RadiusToGap), MinRadius, MaxRadius);
    const int radius = betweenInclusive(site.radiusUnit, MinRadius, maxRadius);
    const bool leaning = radius >= MinRadiusForWind && site.bluntness[0] >= MinBluntnessForWind &&
                         site.bluntness[1] >= MinBluntnessForWind;
    const int limit = 16 - radius;
    const int worldX = chunk.x * ChunkSize + localX;
    const int worldZ = chunk.z * ChunkSize + localZ;

    // k = 0: the stalactite, from the ceiling down; k = 1: the stalagmite, from the floor up.
    for (int k = 0; k < 2; ++k) {
        const bool up = k == 1;
        const int startY = up ? floorY + 1 : ceilingY - 1;
        const int step = up ? 1 : -1;
        int cachedDx = 0;
        int cachedDz = 0;
        int cachedHeight = -1;
        for (int rel = 0;; ++rel) {
            const int y = startY + step * rel;
            if (y <= floorY || y >= ceilingY)
                break; // the far wall
            const int dx =
                worldX - site.centerX - (leaning ? windOffset(site.windX, y0 - y, limit) : 0);
            const int dz =
                worldZ - site.centerZ - (leaning ? windOffset(site.windZ, y0 - y, limit) : 0);
            if (dx * dx + dz * dz > radius * radius)
                break;
            if (cachedHeight < 0 || dx != cachedDx || dz != cachedDz) {
                cachedDx = dx;
                cachedDz = dz;
                cachedHeight = hornHeight(std::sqrt(static_cast<float>(dx * dx + dz * dz)), radius,
                                          site.scale[k], site.bluntness[k]);
                if (unitAt(site.key, dx, 31 + k, dz) < ShortenedShare) {
                    cachedHeight =
                        static_cast<int>(static_cast<float>(cachedHeight) *
                                         (0.8f + 0.2f * unitAt(site.key, dx, 33 + k, dz)));
                }
            }
            if (rel >= cachedHeight)
                break;
            if (!emptyOrWater(chunk.get(localX, y, localZ)))
                break;
            chunk.set(localX, y, localZ, Block::DripstoneBlock);
        }
    }
}
} // namespace large_dripstone2_detail

void carveLargeDripstoneV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                           std::uint32_t generatorVersion) {
    const DripstoneTuningScope tuningScope(generatorVersion); // DRIPSTONE_BOOST
    using namespace LargeDripstone2;
    using namespace large_dripstone2_detail;
    const std::uint64_t zoneSeed = fieldSeed(seed, 170); // the zones of the dripstone caves
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const bool tied =
        generatorVersion >= WorldSave::DripstoneZoneGeneratorVersion; // DRIPSTONE_ZONES
    DripstoneChambers chambers;
    if (tied)
        chambers = collectDripstoneChambers(seed, minX, minZ, generatorVersion);
    for (int sourceZ = chunk.z - SourceRadius; sourceZ <= chunk.z + SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - SourceRadius; sourceX <= chunk.x + SourceRadius; ++sourceX) {
            CaveRandom random(fieldSeed(seed, 200), sourceX, sourceZ);
            const int attempts = BaseAttempts + random.below(ExtraAttempts + 1);
            for (int attempt = 0; attempt < attempts; ++attempt) {
                // The same numbers in the same order for every chunk, whatever happens next.
                Site site{};
                site.centerX = sourceX * ChunkSize + random.below(ChunkSize);
                site.centerZ = sourceZ * ChunkSize + random.below(ChunkSize);
                site.y = DripstoneCluster::LowestY +
                         random.below(DripstoneCluster::HighestY - DripstoneCluster::LowestY + 1);
                site.radiusUnit = random.unit();
                for (float& scale : site.scale)
                    scale = MinScale + (MaxScale - MinScale) * random.unit();
                site.bluntness[0] =
                    StalactiteMinBluntness +
                    (StalactiteMaxBluntness - StalactiteMinBluntness) * random.unit();
                site.bluntness[1] =
                    StalagmiteMinBluntness +
                    (StalagmiteMaxBluntness - StalagmiteMinBluntness) * random.unit();
                const float windSpeed = random.unit() * MaxWindSpeed;
                const float windAngle = random.unit() * 3.14159265f;
                site.windX = std::cos(windAngle) * windSpeed;
                site.windZ = std::sin(windAngle) * windSpeed;

                if (site.centerX + Reach < minX || site.centerX - Reach >= minX + ChunkSize ||
                    site.centerZ + Reach < minZ || site.centerZ - Reach >= minZ + ChunkSize) {
                    continue;
                }
                const bool inChamber =
                    tied && chambers.strengthAt(static_cast<float>(site.centerX),
                                                static_cast<float>(site.y),
                                                static_cast<float>(site.centerZ)) >= MinZone;
                if (!inChamber && dripstone_cluster_detail::zoneAt(zoneSeed, site.centerX,
                                                                   site.centerZ) < MinZone) {
                    continue;
                }
                site.openOnly = tied && !inChamber;
                site.key = fieldSeed(seed, 201) +
                           static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceX)) *
                               0x9E3779B97F4A7C15ULL +
                           static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceZ)) *
                               0xC2B2AE3D27D4EB4FULL +
                           static_cast<std::uint64_t>(attempt) * 0x165667B19E3779F9ULL;

                const int fromX = std::max(0, site.centerX - Reach - minX);
                const int toX = std::min(ChunkSize - 1, site.centerX + Reach - minX);
                const int fromZ = std::max(0, site.centerZ - Reach - minZ);
                const int toZ = std::min(ChunkSize - 1, site.centerZ + Reach - minZ);
                for (int localZ = fromZ; localZ <= toZ; ++localZ) {
                    for (int localX = fromX; localX <= toX; ++localX) {
                        const int dx = minX + localX - site.centerX;
                        const int dz = minZ + localZ - site.centerZ;
                        if (dx * dx + dz * dz > Reach * Reach)
                            continue;
                        placeLargeColumn(
                            chunk, site, localX, localZ,
                            dripstone_cluster_detail::clusterTop(grid, localX, localZ));
                    }
                }
            }
        }
    }
}

// ----- geodes (GEODES) ----------------------------------------------------------
//
// Amethyst geodes: a hollow ball of crystal inside the rock, wrapped in layers. Written
// from what the geode feature of Minecraft does (the idea, not its code):
//  * a geode is a handful (3 to 4) of "points" a few blocks apart; for every block we add
//    up 1 / sqrt(distance^2 + offset) over the points, plus a little slow noise, and read
//    the sum as a depth: the higher it is, the nearer to the middle. Thresholds on that
//    sum give the layers, from the middle outwards: air, amethyst, calcite, smooth basalt;
//  * a few of the amethyst blocks are "budding" blocks, and crystal buds grow in the air
//    next to some of them;
//  * most geodes have a crack: a second group of 3 points whose own sum, where it is high
//    enough inside the shell, turns the layers into air, so the cave inside is open;
//  * a geode is rare (about one in 24 chunks), lies deep in solid rock and is skipped
//    when its points would be too close to the surface.
// A geode crosses chunk borders, so nothing here depends on the order of anything: the
// geode only comes from (seed, source chunk), every block is a function of its position
// (random choices are hashes of the position), and every chunk builds the part of every
// geode that lies inside it. Buds only grow on top of a budding block (there are no
// facing directions for blocks in this game).
namespace Geode {
constexpr int SourceRadius = 1;        // chunks: a geode reaches at most 16 blocks
constexpr float Rarity = 1.0f / 24.0f; // per source chunk
constexpr int LowestY = CaveFloor + 6;
constexpr int HighestY = Depth + SeaLevel - 33;
constexpr int SurfaceMargin = 12; // points stay this far under the ground
constexpr int Reach = 13;         // blocks beyond the outer points that can change
constexpr float Filling = 1.7f;   // layer sizes: smaller = bigger layer
constexpr float InnerLayer = 2.2f;
constexpr float MiddleLayer = 3.2f;
constexpr float OuterLayer = 4.2f;
constexpr float BaseCrack = 2.0f;
constexpr float CrackChance = 0.95f;
constexpr float CrackPointOffset = 2.0f;
constexpr float NoiseScale = 0.05f;
constexpr float BuddingChance = 0.083f; // of the amethyst layer
constexpr float BudChance = 0.6f;       // of the budding blocks that have air above
} // namespace Geode

struct GeodeShape {
    int count = 0;
    std::array<int, 4> px{}, py{}, pz{}, offset{};
    bool crack = false;
    std::array<int, 3> cx{}, cy{}, cz{};
    double innerAir = 0.0, innermost = 0.0, innerCrust = 0.0, outerCrust = 0.0, crackSize = 0.0;
    int minX = 0, maxX = 0, minY = 0, maxY = 0, minZ = 0, maxZ = 0;
};

enum class GeodeCell { Outside, Air, Amethyst, Budding, Calcite, Basalt };

namespace geode_detail {
// Where a geode starts; false when this source chunk has none or the spot is bad.
bool makeGeode(std::uint64_t seed, int sourceX, int sourceZ, std::uint32_t generatorVersion,
               GeodeShape& shape) {
    CaveRandom random(fieldSeed(seed, 195), sourceX, sourceZ);
    if (random.unit() >= Geode::Rarity)
        return false;
    const int originX = sourceX * ChunkSize + random.below(ChunkSize);
    const int originZ = sourceZ * ChunkSize + random.below(ChunkSize);
    const int originY = Geode::LowestY + random.below(Geode::HighestY - Geode::LowestY + 1);
    shape.count = 3 + random.below(2);
    for (int i = 0; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        shape.px[at] = originX + 4 + random.below(3);
        shape.py[at] = originY + 4 + random.below(3);
        shape.pz[at] = originZ + 4 + random.below(3);
        shape.offset[at] = 1 + random.below(2);
    }
    const double adjustment = static_cast<double>(shape.count) / 6.0;
    shape.innerAir = 1.0 / std::sqrt(static_cast<double>(Geode::Filling));
    shape.innermost = 1.0 / std::sqrt(static_cast<double>(Geode::InnerLayer) + adjustment);
    shape.innerCrust = 1.0 / std::sqrt(static_cast<double>(Geode::MiddleLayer) + adjustment);
    shape.outerCrust = 1.0 / std::sqrt(static_cast<double>(Geode::OuterLayer) + adjustment);
    shape.crackSize = 1.0 / std::sqrt(static_cast<double>(Geode::BaseCrack) +
                                      static_cast<double>(random.unit()) / 2.0 +
                                      (shape.count > 3 ? adjustment : 0.0));
    shape.crack = random.unit() < Geode::CrackChance;
    const int crackCorner = random.below(4);
    const int crackOffset = shape.count * 2 + 1;
    const int crackX = (crackCorner == 0 || crackCorner == 2) ? crackOffset : 0;
    const int crackZ = (crackCorner == 1 || crackCorner == 2) ? crackOffset : 0;
    for (int i = 0; i < 3; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        shape.cx[at] = originX + crackX;
        shape.cz[at] = originZ + crackZ;
        shape.cy[at] = originY + (i == 0 ? 7 : i == 1 ? 5 : 1);
    }

    // The ground must stay far above every point, and the points must be in rock.
    for (int i = 0; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        const Column column = sampleColumn(seed, shape.px[at], shape.pz[at], generatorVersion);
        if (shape.py[at] + Geode::SurfaceMargin > column.height)
            return false;
        if (shape.py[at] < CaveFloor + 4)
            return false;
    }
    shape.minX = shape.maxX = shape.px[0];
    shape.minY = shape.maxY = shape.py[0];
    shape.minZ = shape.maxZ = shape.pz[0];
    for (int i = 1; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        shape.minX = std::min(shape.minX, shape.px[at]);
        shape.maxX = std::max(shape.maxX, shape.px[at]);
        shape.minY = std::min(shape.minY, shape.py[at]);
        shape.maxY = std::max(shape.maxY, shape.py[at]);
        shape.minZ = std::min(shape.minZ, shape.pz[at]);
        shape.maxZ = std::max(shape.maxZ, shape.pz[at]);
    }
    shape.minX -= Geode::Reach;
    shape.maxX += Geode::Reach;
    shape.minY -= Geode::Reach;
    shape.maxY += Geode::Reach;
    shape.minZ -= Geode::Reach;
    shape.maxZ += Geode::Reach;
    return true;
}

float hash01(std::uint64_t salt, int x, int y, int z) {
    return static_cast<float>(seededHash(salt, x, y, z) & 0xffffffU) / 16777216.0f;
}

// What lies at one position of a geode. Only a function of the position.
GeodeCell classify(const GeodeShape& shape, const Perlin3Sampler& noise, std::uint64_t salt, int x,
                   int y, int z) {
    const double slow = static_cast<double>(noise.sample(static_cast<float>(x) / 16.0f,
                                                         static_cast<float>(y) / 16.0f,
                                                         static_cast<float>(z) / 16.0f)) *
                        static_cast<double>(Geode::NoiseScale);
    double shell = 0.0;
    for (int i = 0; i < shape.count; ++i) {
        const std::size_t at = static_cast<std::size_t>(i);
        const double dx = static_cast<double>(x - shape.px[at]);
        const double dy = static_cast<double>(y - shape.py[at]);
        const double dz = static_cast<double>(z - shape.pz[at]);
        shell +=
            1.0 / std::sqrt(dx * dx + dy * dy + dz * dz + static_cast<double>(shape.offset[at])) +
            slow;
    }
    if (shell < shape.outerCrust)
        return GeodeCell::Outside;
    if (shape.crack && shell < shape.innerAir) {
        double crackSum = 0.0;
        for (int i = 0; i < 3; ++i) {
            const std::size_t at = static_cast<std::size_t>(i);
            const double dx = static_cast<double>(x - shape.cx[at]);
            const double dy = static_cast<double>(y - shape.cy[at]);
            const double dz = static_cast<double>(z - shape.cz[at]);
            crackSum += 1.0 / std::sqrt(dx * dx + dy * dy + dz * dz +
                                        static_cast<double>(Geode::CrackPointOffset)) +
                        slow;
        }
        if (crackSum >= shape.crackSize)
            return GeodeCell::Air;
    }
    if (shell >= shape.innerAir)
        return GeodeCell::Air;
    if (shell >= shape.innermost) {
        return hash01(salt, x, y, z) < Geode::BuddingChance ? GeodeCell::Budding
                                                            : GeodeCell::Amethyst;
    }
    if (shell >= shape.innerCrust)
        return GeodeCell::Calcite;
    return GeodeCell::Basalt;
}

Block budFor(std::uint64_t salt, int x, int y, int z) {
    const std::uint32_t pick = seededHash(salt + 1, x, y, z) % 4U;
    return pick == 0   ? Block::SmallAmethystBud
           : pick == 1 ? Block::MediumAmethystBud
           : pick == 2 ? Block::LargeAmethystBud
                       : Block::AmethystCluster;
}
} // namespace geode_detail

// ----- lush caves (LUSH_CAVES) ----------------------------------------------------------
//
// Moss-covered caves like Minecraft's lush caves. Two kinds of place:
//  * the grand chambers that are NOT dripstone chambers (a thinned-out share of the other
//    3 in 10), and
//  * wide 2D zones, which only count where the cave is open (the same openness rule as the
//    dripstone zones, see dripstoneCellZone).
// Inside: moss on floors, ceilings and a little on walls, clay pools with water, moss carpet,
// grass, azalea bushes and dripleaf on the floor; cave vines (some with glow berries), spore
// blossoms and rooted dirt with hanging roots under the ceiling. Every cell is a function of
// (seed, position) and of the blocks of its own column, so neighbouring chunks agree.
namespace LushCave {
constexpr float ZoneScale = 150.0f;             // blocks per unit of the 2D zone noise
constexpr float ZoneThreshold = 0.28f;          // the noise must be above this to be in a zone
constexpr float ZoneRamp = 0.14f;               // strength goes from 0 to 1 over this much noise
constexpr std::uint32_t ChamberKeepByte = 150U; // of 256: lush share of non-dripstone chambers
constexpr int Reach = 70;                       // a chamber can matter this far from the chunk
constexpr int MaxFree = 6;                      // how many free cells above/below a cell we look at

// LUSH_BIGGER: the numbers that decide how big the lush caves are. Newer worlds use the big
// set, older worlds keep the small one so their chunks still match. Change the big set to taste:
//   zoneScale      bigger = wider lush zones          zoneThreshold  lower = zones start earlier
//   zoneRamp       bigger = softer zone edges         chamberKeepByte 256 = every chamber, 0 = none
//   reach          how far a chamber's lush area can matter   mossBase/mossSlope: lower = more moss
struct Tuning {
    float zoneScale;
    float zoneThreshold;
    float zoneRamp;
    std::uint32_t chamberKeepByte;
    int reach;
    float mossBase;
    float mossSlope;
};
inline Tuning tuning(std::uint32_t generatorVersion) {
    if (generatorVersion >= WorldSave::BigLushCavesGeneratorVersion) {
        return {230.0f, 0.13f, 0.18f, 256U, 110, 0.30f, 0.80f};
    }
    return {ZoneScale, ZoneThreshold, ZoneRamp, ChamberKeepByte, Reach, 0.45f, 0.65f};
}
} // namespace LushCave

bool lushReplaceable(Block block) {
    return block == Block::Stone || block == Block::Deepslate || block == Block::Dirt ||
           block == Block::Gravel || block == Block::Andesite || block == Block::Granite ||
           block == Block::Diorite || block == Block::Tuff;
}

// The lush chambers that can touch the chunk at (minX, minZ): grand caves that the dripstone
// chambers did not take (same hash and share as collectDripstoneChambers, inverted).
DripstoneChambers collectLushChambers(std::uint64_t seed, int minX, int minZ,
                                      std::uint32_t generatorVersion) {
    DripstoneChambers result;
    const int reach = LushCave::tuning(generatorVersion).reach;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U)
                continue;
            if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU) <
                dripstoneTuning().chamberShareByte) {
                continue; // a dripstone chamber
            }
            if ((seededHash(fieldSeed(seed, 300), regionX, 3, regionZ) & 0xffU) >=
                LushCave::tuning(generatorVersion).chamberKeepByte) {
                continue;
            }
            const GrandCave cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
            if (!cave.valid)
                continue;
            const float rx = cave.rx * DripstoneZone::FadeEnd + 16.0f;
            const float rz = cave.rz * DripstoneZone::FadeEnd + 16.0f;
            if (cave.cx + rx < static_cast<float>(minX) ||
                cave.cx - rx > static_cast<float>(minX + ChunkSize) ||
                cave.cz + rz < static_cast<float>(minZ) ||
                cave.cz - rz > static_cast<float>(minZ + ChunkSize)) {
                continue;
            }
            if (result.count < DripstoneZone::MaxChambers) {
                result.items[static_cast<std::size_t>(result.count++)] = cave;
            }
        }
    }
    return result;
}

// How many cells above (step = 1) or below (step = -1) the cell (localX, y, localZ) are air.
int lushFreeCells(Chunk& chunk, int localX, int y, int localZ, int step) {
    int free = 0;
    for (int yy = y + step; free < LushCave::MaxFree && yy > 0 && yy < ChunkHeight - 1 &&
                            chunk.get(localX, yy, localZ) == Block::Air;
         yy += step) {
        ++free;
    }
    return free;
}

// Plants that stand on a moss or clay floor cell at y (the cells above it are free).
using geode_detail::hash01; // lush caves call hash01 without the geode_detail prefix

void decorateLushFloor(Chunk& chunk, std::uint64_t plantSalt, int localX, int y, int localZ,
                       int worldX, int worldZ, bool clay, float zone, bool moreGrass = false) {
    const int free = lushFreeCells(chunk, localX, y, localZ, 1);
    if (free < 1)
        return;
    const float roll = hash01(plantSalt, worldX, y, worldZ);
    const std::uint32_t pick = seededHash(plantSalt, worldX, y + 977, worldZ);
    if (clay) {
        // The rim of a clay pool: dripleaf.
        if (roll < 0.11f && free >= 3) {
            chunk.set(localX, y + 1, localZ, Block::SmallDripleaf);
            chunk.set(localX, y + 2, localZ, Block::SmallDripleafTop);
        } else if (roll < 0.19f && free >= 4) {
            const int stem = 1 + static_cast<int>(pick % 2U);
            for (int i = 1; i <= stem; ++i) {
                chunk.set(localX, y + i, localZ, Block::BigDripleafStem);
            }
            chunk.set(localX, y + stem + 1, localZ, Block::BigDripleaf);
        } else if (moreGrass && roll < 0.45f) {
            chunk.set(localX, y + 1, localZ, Block::ShortGrass); // LUSH_PHASE3
        }
        return;
    }
    const float scaled = roll / std::max(zone, 0.25f);
    // LUSH_PHASE3: with moreGrass the moss floor is grassier (carpet 34% -> 26%, grass 12% -> 40%).
    const float carpetEnd = moreGrass ? 0.26f : 0.34f;
    const float grassEnd = moreGrass ? 0.66f : 0.46f;
    const float shift = grassEnd - 0.46f; // everything after the grass moves along
    if (scaled < carpetEnd) {
        chunk.set(localX, y + 1, localZ, Block::MossCarpet);
    } else if (scaled < grassEnd) {
        chunk.set(localX, y + 1, localZ,
                  (moreGrass && pick % 4U == 0U) ? Block::Fern : Block::ShortGrass);
    } else if (scaled < 0.485f + shift) {
        chunk.set(localX, y + 1, localZ, Block::Azalea);
    } else if (scaled < 0.50f + shift) {
        chunk.set(localX, y + 1, localZ, Block::FloweringAzalea);
    } else if (scaled < 0.515f + shift && free >= 4) {
        const int stem = 1 + static_cast<int>(pick % 2U);
        for (int i = 1; i <= stem; ++i) {
            chunk.set(localX, y + i, localZ, Block::BigDripleafStem);
        }
        chunk.set(localX, y + stem + 1, localZ, Block::BigDripleaf);
    }
}

// What hangs under a ceiling cell at y: cave vines (some with glow berries), a spore blossom,
// or hanging roots under rooted dirt.
void decorateLushCeiling(Chunk& chunk, std::uint64_t vineSalt, int localX, int y, int localZ,
                         int worldX, int worldZ, bool rooted, float zone) {
    const int free = lushFreeCells(chunk, localX, y, localZ, -1);
    if (free < 1)
        return;
    const float roll = hash01(vineSalt, worldX, y, worldZ);
    const std::uint32_t pick = seededHash(vineSalt, worldX, y + 977, worldZ);
    if (rooted) {
        if (roll < 0.60f) {
            chunk.set(localX, y - 1, localZ, Block::HangingRoots);
            if (free >= 2 && (pick & 1U) != 0U)
                chunk.set(localX, y - 2, localZ, Block::HangingRoots);
        }
        return;
    }
    const float scaled = roll / std::max(zone, 0.25f);
    if (scaled < 0.16f && free >= 2) {
        const int length = std::min(free, 2 + static_cast<int>(pick % 6U));
        for (int i = 1; i <= length; ++i) {
            const bool tip = i == length;
            const bool berries =
                hash01(vineSalt ^ 0x5bd1e995ULL, worldX, y - i, worldZ) < (tip ? 0.50f : 0.28f);
            Block cell;
            if (tip)
                cell = berries ? Block::CaveVinesLit : Block::CaveVines;
            else
                cell = berries ? Block::CaveVinesPlantLit : Block::CaveVinesPlant;
            chunk.set(localX, y - i, localZ, cell);
        }
    } else if (scaled < 0.21f && free >= 2) {
        chunk.set(localX, y - 1, localZ, Block::SporeBlossom);
    }
}

void carveLushCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                    std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const DripstoneTuningScope tuningScope(generatorVersion); // chamber share + openness
    const DripstoneChambers chambers = collectLushChambers(seed, minX, minZ, generatorVersion);
    const LushCave::Tuning lush = LushCave::tuning(generatorVersion); // LUSH_BIGGER

    // Zone strength per column: negative = outside every zone.
    std::array<float, ChunkSize * ChunkSize> strength{};
    bool anyZone = false;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone =
                perlin2(fieldSeed(seed, 301), static_cast<float>(minX + localX) / lush.zoneScale,
                        static_cast<float>(minZ + localZ) / lush.zoneScale);
            float& value = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone > lush.zoneThreshold) {
                value = std::clamp((zone - lush.zoneThreshold) / lush.zoneRamp, 0.0f, 1.0f);
                anyZone = true;
            } else {
                value = -1.0f;
            }
        }
    }
    if (!anyZone && chambers.count == 0)
        return;

    const std::uint64_t mossSalt = fieldSeed(seed, 302);
    const std::uint64_t plantSalt = fieldSeed(seed, 303);
    const std::uint64_t poolSeed = fieldSeed(seed, 304);
    const std::uint64_t vineSalt = fieldSeed(seed, 306);
    const Perlin3Sampler patches(fieldSeed(seed, 305));
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone < 0.0f && chambers.count == 0)
                continue;
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const bool inside =
                localX > 0 && localX < ChunkSize - 1 && localZ > 0 && localZ < ChunkSize - 1;
            const int top = std::min(grid.at(localX, localZ).height - 4, ChunkHeight - 3);
            const float poolNoise = perlin2(poolSeed, static_cast<float>(worldX) / 9.0f,
                                            static_cast<float>(worldZ) / 9.0f);
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const Block block = chunk.get(localX, y, localZ);
                if (!lushReplaceable(block))
                    continue;
                const bool floorFace = chunk.get(localX, y + 1, localZ) == Block::Air;
                const bool ceilingFace = chunk.get(localX, y - 1, localZ) == Block::Air;
                bool wallFace = false;
                if (!floorFace && !ceilingFace) {
                    wallFace =
                        (localX > 0 && chunk.get(localX - 1, y, localZ) == Block::Air) ||
                        (localX < ChunkSize - 1 &&
                         chunk.get(localX + 1, y, localZ) == Block::Air) ||
                        (localZ > 0 && chunk.get(localX, y, localZ - 1) == Block::Air) ||
                        (localZ < ChunkSize - 1 && chunk.get(localX, y, localZ + 1) == Block::Air);
                    if (!wallFace)
                        continue;
                }
                const float cellZone =
                    dripstoneCellZone(chunk, chambers, localX, y, localZ, std::max(zone, 0.0f));
                if (cellZone <= 0.0f)
                    continue;
                const float patch =
                    patches.sample(static_cast<float>(worldX) / 7.0f, static_cast<float>(y) / 5.0f,
                                   static_cast<float>(worldZ) / 7.0f);
                const bool mossy = patch > lush.mossBase - lush.mossSlope * cellZone;

                if (floorFace) {
                    // 1. Clay pool: a clay rim, and water in the middle where it is enclosed.
                    if (poolNoise > 0.30f && cellZone > 0.55f) {
                        // LUSH_FINISH: in newer worlds a pool is up to 3 blocks deep, deepest in
                        // its middle.
                        const int wanted =
                            generatorVersion >= WorldSave::LushFinishGeneratorVersion
                                ? std::clamp(1 + static_cast<int>((poolNoise - 0.42f) / 0.05f), 1,
                                             3)
                                : 1;
                        int depth = 0;
                        if (poolNoise > 0.42f && inside) {
                            // Every level needs rock under it (the next level or the clay) and
                            // walls around it.
                            for (int level = 0; level < wanted; ++level) {
                                const int levelY = y - level;
                                if (levelY - 1 <= CaveFloor ||
                                    !lushReplaceable(chunk.get(localX, levelY - 1, localZ)) ||
                                    chunk.get(localX - 1, levelY, localZ) == Block::Air ||
                                    chunk.get(localX + 1, levelY, localZ) == Block::Air ||
                                    chunk.get(localX, levelY, localZ - 1) == Block::Air ||
                                    chunk.get(localX, levelY, localZ + 1) == Block::Air) {
                                    break;
                                }
                                depth = level + 1;
                            }
                        }
                        const bool deep = depth >= 1;
                        if (deep) {
                            for (int level = 0; level < depth; ++level) {
                                chunk.set(localX, y - level, localZ, Block::Water);
                            }
                            chunk.set(localX, y - depth, localZ, Block::Clay);
                        } else {
                            chunk.set(localX, y, localZ, Block::Clay);
                            decorateLushFloor(
                                chunk, plantSalt, localX, y, localZ, worldX, worldZ, true, cellZone,
                                generatorVersion >= WorldSave::LushPhase3GeneratorVersion);
                        }
                        continue;
                    }
                    // 2. Moss floor with plants.
                    if (mossy) {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushFloor(
                            chunk, plantSalt, localX, y, localZ, worldX, worldZ, false, cellZone,
                            generatorVersion >= WorldSave::LushPhase3GeneratorVersion);
                    }
                    continue;
                }
                if (ceilingFace) {
                    // 3. Ceiling: moss or rooted dirt, with vines, blossoms and roots below.
                    const bool rooted = hash01(mossSalt, worldX, y, worldZ) < 0.07f * cellZone;
                    if (rooted) {
                        chunk.set(localX, y, localZ, Block::RootedDirt);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            true, cellZone);
                    } else if (mossy) {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            false, cellZone);
                    }
                    continue;
                }
                // 4. Walls: a little moss.
                if (wallFace && mossy && hash01(mossSalt, worldX, y + 313, worldZ) < 0.55f) {
                    chunk.set(localX, y, localZ, Block::MossBlock);
                }
            }
        }
    }
}

// ----- lush cave entrances (LUSH_ENTRANCES) -----------------------------------------------
//
// The tunnel from the surface down to a lush chamber looks lush as well: moss, carpet, grass,
// azaleas and hanging vines inside it, and at the surface a ring of moss around the mouth with
// a few small azalea trees. Everything is a function of (seed, position), so neighbouring
// chunks agree.
namespace LushEntrance {
constexpr float Rim = 3.0f; // blocks around the tunnel that still get a little moss
}

struct LushEntranceStep {
    float x;
    float y;
    float z;
    float radius;
};

// Where the tunnel of `cave` is at t (0 = at the surface, 1 = at the chamber) and how wide it
// is there. KEEP IN STEP with carveGrandEntrance.
LushEntranceStep lushEntranceStep(std::uint64_t seed, const GrandCave& cave, float t,
                                  std::uint32_t generatorVersion) {
    const float spanX = cave.ex - cave.sx;
    const float spanZ = cave.ez - cave.sz;
    const float spanY = cave.ey - cave.sy;
    const float flat = std::sqrt(spanX * spanX + spanZ * spanZ);
    const float perpX = -spanZ / flat;
    const float perpZ = spanX / flat;
    const float sway = std::sin(t * 3.14159265f);
    const float side =
        perlin2(fieldSeed(seed, 154), t * 4.5f + cave.phase, cave.phase * 0.37f) * 9.0f * sway;
    const float bob =
        perlin2(fieldSeed(seed, 155), t * 6.0f + cave.phase, cave.phase * 0.53f) * 2.5f * sway;
    float radius =
        (1.9f + 1.8f * t) *
            (generatorVersion >= WorldSave::CaveExpansionGeneratorVersion ? 1.25f : 1.0f) +
        0.5f * perlin2(fieldSeed(seed, 156), t * 7.0f + cave.phase, 1.7f);
    if (generatorVersion >= WorldSave::EntranceGeneratorVersion) {
        const float u = std::clamp(t / 0.20f, 0.0f, 1.0f);
        radius *= 1.0f + 1.15f * (1.0f - u * u * (3.0f - 2.0f * u)); // the wide mouth
    }
    return {cave.sx + spanX * t + perpX * side, cave.sy + spanY * t + bob,
            cave.sz + spanZ * t + perpZ * side, radius};
}

// The lush chamber of a grand-cave region, if it has one (the same tests as
// collectLushChambers).
bool lushEntranceCave(std::uint64_t seed, int regionX, int regionZ, std::uint32_t generatorVersion,
                      GrandCave& cave) {
    if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U)
        return false;
    if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU) <
        dripstoneTuning().chamberShareByte) {
        return false; // a dripstone chamber
    }
    if ((seededHash(fieldSeed(seed, 300), regionX, 3, regionZ) & 0xffU) >=
        LushCave::tuning(generatorVersion).chamberKeepByte) {
        return false;
    }
    cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
    return cave.valid;
}

// Cells a small azalea tree may grow through: air and the little plants of the moss patches.
bool lushTreeRoom(Block block) {
    return block == Block::Air || block == Block::ShortGrass || block == Block::MossCarpet ||
           block == Block::Azalea || block == Block::FloweringAzalea ||
           block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves;
}

bool lushEntranceGround(Block block) {
    return block == Block::Grass || block == Block::CoarseDirt || block == Block::Podzol;
}

void decorateLushEntrances(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                           std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const DripstoneTuningScope tuningScope(generatorVersion);
    const int reach = static_cast<int>(GrandMaxLength * 1.12f) + 70;
    const auto cellIndex = [](int localX, int y, int localZ) {
        return (static_cast<std::size_t>(localZ) * ChunkSize + static_cast<std::size_t>(localX)) *
                   ChunkHeight +
               static_cast<std::size_t>(y);
    };

    // 1. Mark how close every cell is to a lush tunnel (0 = far, 255 = inside it).
    std::vector<std::uint8_t> strength;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            GrandCave cave;
            if (!lushEntranceCave(seed, regionX, regionZ, generatorVersion, cave))
                continue;
            const float pad = 30.0f; // sway (9) + the widest part of the mouth + the rim
            if (std::max(cave.sx, cave.ex) + pad < static_cast<float>(minX) ||
                std::min(cave.sx, cave.ex) - pad > static_cast<float>(minX + ChunkSize) ||
                std::max(cave.sz, cave.ez) + pad < static_cast<float>(minZ) ||
                std::min(cave.sz, cave.ez) - pad > static_cast<float>(minZ + ChunkSize)) {
                continue;
            }
            const float spanX = cave.ex - cave.sx;
            const float spanZ = cave.ez - cave.sz;
            const float spanY = cave.ey - cave.sy;
            const float flat = std::sqrt(spanX * spanX + spanZ * spanZ);
            const int steps = static_cast<int>(std::sqrt(flat * flat + spanY * spanY)) + 1;
            for (int i = 0; i <= steps; ++i) {
                const float t = static_cast<float>(i) / static_cast<float>(steps);
                const LushEntranceStep step = lushEntranceStep(seed, cave, t, generatorVersion);
                const float outer = step.radius + LushEntrance::Rim;
                const int fromX = std::max(0, static_cast<int>(std::floor(step.x - outer)) - minX);
                const int toX =
                    std::min(ChunkSize - 1, static_cast<int>(std::ceil(step.x + outer)) - minX);
                const int fromZ = std::max(0, static_cast<int>(std::floor(step.z - outer)) - minZ);
                const int toZ =
                    std::min(ChunkSize - 1, static_cast<int>(std::ceil(step.z + outer)) - minZ);
                if (fromX > toX || fromZ > toZ)
                    continue;
                const int fromY =
                    std::max(CaveFloor + 2, static_cast<int>(std::floor(step.y - outer)));
                const int toY =
                    std::min(ChunkHeight - 3, static_cast<int>(std::ceil(step.y + outer)));
                if (fromY > toY)
                    continue;
                if (strength.empty()) {
                    strength.assign(static_cast<std::size_t>(ChunkSize) * ChunkSize * ChunkHeight,
                                    0);
                }
                for (int localZ = fromZ; localZ <= toZ; ++localZ) {
                    for (int localX = fromX; localX <= toX; ++localX) {
                        const float dx = static_cast<float>(minX + localX) - step.x;
                        const float dz = static_cast<float>(minZ + localZ) - step.z;
                        for (int y = fromY; y <= toY; ++y) {
                            const float dy = static_cast<float>(y) - step.y;
                            const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                            if (distance > outer)
                                continue;
                            const float value =
                                distance <= step.radius
                                    ? 1.0f
                                    : 1.0f - (distance - step.radius) / LushEntrance::Rim;
                            std::uint8_t& cell = strength[cellIndex(localX, y, localZ)];
                            cell = std::max(cell, static_cast<std::uint8_t>(value * 255.0f));
                        }
                    }
                }
            }
        }
    }
    if (strength.empty())
        return;

    // 2. Moss, carpet, plants and vines where the marks are.
    const std::uint64_t mossSalt = fieldSeed(seed, 302);
    const std::uint64_t plantSalt = fieldSeed(seed, 303);
    const std::uint64_t vineSalt = fieldSeed(seed, 306);
    const Perlin3Sampler patches(fieldSeed(seed, 305));
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int ground = grid.at(localX, localZ).height;
            const int top = std::min(ground, ChunkHeight - 4);
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const std::uint8_t mark = strength[cellIndex(localX, y, localZ)];
                if (mark < 26)
                    continue; // about 0.1
                const float cellZone = static_cast<float>(mark) / 255.0f;
                const Block block = chunk.get(localX, y, localZ);
                const bool surface = y == ground;
                if (!(lushReplaceable(block) || (surface && lushEntranceGround(block))))
                    continue;
                const bool floorFace = chunk.get(localX, y + 1, localZ) == Block::Air;
                const bool ceilingFace = !surface && chunk.get(localX, y - 1, localZ) == Block::Air;
                if (floorFace) {
                    // Around the mouth the moss thins out with the distance from the tunnel.
                    const float patch = patches.sample(static_cast<float>(worldX) / 6.0f,
                                                       static_cast<float>(y) / 5.0f,
                                                       static_cast<float>(worldZ) / 6.0f);
                    const bool mossy =
                        surface ? hash01(mossSalt, worldX, y + 521, worldZ) < 1.15f * cellZone
                                : patch > -0.50f;
                    if (mossy) {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushFloor(chunk, plantSalt, localX, y, localZ, worldX, worldZ,
                                          false, std::max(cellZone, 0.5f),
                                          generatorVersion >=
                                              WorldSave::LushPhase3GeneratorVersion);
                    }
                } else if (ceilingFace) {
                    const bool rooted = hash01(mossSalt, worldX, y, worldZ) < 0.06f;
                    if (rooted) {
                        chunk.set(localX, y, localZ, Block::RootedDirt);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            true, std::max(cellZone, 0.5f));
                    } else {
                        chunk.set(localX, y, localZ, Block::MossBlock);
                        decorateLushCeiling(chunk, vineSalt, localX, y, localZ, worldX, worldZ,
                                            false, std::max(cellZone, 0.5f));
                    }
                }
            }
        }
    }

    // 3. A few small azalea trees in the outer ring around the mouth. A tree is only built when
    //    its whole footprint is inside this chunk and free, so chunks never disagree.
    const std::uint64_t treeSalt = fieldSeed(seed, 307);
    for (int localZ = 2; localZ <= ChunkSize - 3; ++localZ) {
        for (int localX = 2; localX <= ChunkSize - 3; ++localX) {
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int ground = grid.at(localX, localZ).height;
            if (ground + 9 >= ChunkHeight || ground <= CaveFloor + 2)
                continue;
            const std::uint8_t mark = strength[cellIndex(localX, ground, localZ)];
            if (mark < 20 || mark > 230)
                continue; // the outer ring only (0.08 .. 0.9)
            if (hash01(treeSalt, worldX, 0, worldZ) >= 0.14f)
                continue;
            if (chunk.get(localX, ground, localZ) != Block::MossBlock)
                continue;
            const std::uint32_t pick = seededHash(treeSalt, worldX, 977, worldZ);
            const int height = 3 + static_cast<int>(pick % 2U);
            const int crown = ground + height;
            bool free = true;
            for (int dy = 1; dy <= height && free; ++dy) {
                free = lushTreeRoom(chunk.get(localX, ground + dy, localZ));
            }
            for (int dy = -1; dy <= 2 && free; ++dy) {
                for (int dz = -2; dz <= 2 && free; ++dz) {
                    for (int dx = -2; dx <= 2 && free; ++dx) {
                        if (dx * dx + dy * dy + dz * dz > 5)
                            continue;
                        free = lushTreeRoom(chunk.get(localX + dx, crown + dy, localZ + dz));
                    }
                }
            }
            if (!free)
                continue;
            chunk.set(localX, ground, localZ, Block::RootedDirt);
            for (int dy = 1; dy <= height; ++dy)
                chunk.set(localX, ground + dy, localZ, Block::Wood);
            for (int dy = -1; dy <= 2; ++dy) {
                for (int dz = -2; dz <= 2; ++dz) {
                    for (int dx = -2; dx <= 2; ++dx) {
                        if (dx * dx + dy * dy + dz * dz > 5)
                            continue;
                        if (dx == 0 && dz == 0 && dy <= 0)
                            continue; // the trunk
                        const bool flowering = hash01(treeSalt ^ 0x9e3779b9ULL, worldX + dx,
                                                      crown + dy, worldZ + dz) < 0.30f;
                        chunk.set(localX + dx, crown + dy, localZ + dz,
                                  flowering ? Block::FloweringAzaleaLeaves : Block::AzaleaLeaves);
                    }
                }
            }
        }
    }
}

void carveGeodes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& /*grid*/,
                 std::uint32_t generatorVersion) {
    using namespace geode_detail;
    const std::uint64_t salt = fieldSeed(seed, 196);
    const Perlin3Sampler noise(fieldSeed(seed, 197));
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int sourceZ = chunk.z - Geode::SourceRadius; sourceZ <= chunk.z + Geode::SourceRadius;
         ++sourceZ) {
        for (int sourceX = chunk.x - Geode::SourceRadius; sourceX <= chunk.x + Geode::SourceRadius;
             ++sourceX) {
            GeodeShape shape;
            if (!makeGeode(seed, sourceX, sourceZ, generatorVersion, shape))
                continue;
            const int fromX = std::max(minX, shape.minX);
            const int toX = std::min(minX + ChunkSize - 1, shape.maxX);
            const int fromZ = std::max(minZ, shape.minZ);
            const int toZ = std::min(minZ + ChunkSize - 1, shape.maxZ);
            if (fromX > toX || fromZ > toZ)
                continue;
            const int fromY = std::max(CaveFloor + 1, shape.minY);
            const int toY = std::min(ChunkHeight - 2, shape.maxY);
            for (int z = fromZ; z <= toZ; ++z) {
                for (int y = fromY; y <= toY; ++y) {
                    for (int x = fromX; x <= toX; ++x) {
                        const int localX = x - minX;
                        const int localZ = z - minZ;
                        const GeodeCell cell = classify(shape, noise, salt, x, y, z);
                        switch (cell) {
                        case GeodeCell::Outside:
                            break;
                        case GeodeCell::Air: {
                            // A bud stands on a budding block when it has air above it.
                            const bool grows =
                                classify(shape, noise, salt, x, y - 1, z) == GeodeCell::Budding &&
                                hash01(salt + 2, x, y - 1, z) < Geode::BudChance;
                            chunk.set(localX, y, localZ,
                                      grows ? budFor(salt, x, y, z) : Block::Air);
                            break;
                        }
                        case GeodeCell::Amethyst:
                            chunk.set(localX, y, localZ, Block::AmethystBlock);
                            break;
                        case GeodeCell::Budding:
                            chunk.set(localX, y, localZ, Block::BuddingAmethyst);
                            break;
                        case GeodeCell::Calcite:
                            chunk.set(localX, y, localZ, Block::Calcite);
                            break;
                        case GeodeCell::Basalt:
                            chunk.set(localX, y, localZ, Block::SmoothBasalt);
                            break;
                        }
                    }
                }
            }
        }
    }
}

} // namespace

World::World(std::filesystem::path saveDirectory, std::uint64_t requestedSeed) {
    worldSeed = requestedSeed;
    std::string saveError;
    if (!saveStore.initialize(saveDirectory, requestedSeed, Chunk::Size, Chunk::Height,
                              saveError)) {
        std::cerr << "World persistence disabled: " << saveError << '\n';
    } else {
        worldSeed = saveStore.seed();
        worldGeneratorVersion = saveStore.generatorVersion();
        std::cout << "Loaded world seed " << worldSeed << " from " << saveDirectory.string()
                  << '\n';
    }
    // WORKER_COUNT: leave a core for the main thread (rendering and meshing).
    {
        const unsigned hardware = std::thread::hardware_concurrency();
        const std::size_t workerCount = hardware > 2 ? std::min<std::size_t>(hardware - 1, 4) : 1;
        workers.resize(workerCount);
    }
    for (std::thread& worker : workers) {
        worker = std::thread(&World::workerLoop, this);
    }
    saveWorker = std::thread(&World::saveLoop, this);
}

World::~World() {
    clear();
}

std::size_t World::ChunkPosHash::operator()(const ChunkPos& pos) const {
    const std::size_t xHash = std::hash<int>{}(pos.x);
    const std::size_t zHash = std::hash<int>{}(pos.z);
    return xHash ^ (zHash + 0x9e3779b9U + (xHash << 6U) + (xHash >> 2U));
}

int World::floorDivide(int value, int divisor) {
    const int quotient = value / divisor;
    const int remainder = value % divisor;
    return remainder < 0 ? quotient - 1 : quotient;
}

int World::terrainHeightAt(int worldX, int worldZ) const {
    return sampleColumn(worldSeed, worldX, worldZ, worldGeneratorVersion).height;
}

BiomeType World::biomeAtWorld(int worldX, int worldZ) const {
    return sampleColumn(worldSeed, worldX, worldZ, worldGeneratorVersion).biome;
}

bool World::riverAtWorld(int worldX, int worldZ) const {
    return sampleColumn(worldSeed, worldX, worldZ, worldGeneratorVersion).river > 0.30f;
}

namespace {

// ----- biome colours and plants ---------------------------------------------

constexpr std::uint64_t PlantSalt = 21;
constexpr std::uint64_t PlantPatchSalt = 22;
constexpr std::uint64_t FlowerPatchSalt = 23;
constexpr std::uint64_t FlowerKindSalt = 24;
constexpr std::uint64_t FlowerRollSalt = 25;

struct Rgb {
    float r;
    float g;
    float b;
};

// WATER_TINT: multiplies the baked ocean blue (63, 118, 228) of the water texture, so the
// ordinary ocean and river look as before. Targets: vanilla water colours.
Rgb biomeWaterTint(BiomeType biome) {
    switch (biome) {
    case BiomeType::PaleGarden:
        return {1.87f, 1.15f, 0.69f}; // PALE_GARDEN #76889D
    case BiomeType::Swamp:
        return {1.54f, 1.04f, 0.44f}; // #617B64
    case BiomeType::MangroveSwamp:
        return {1.65f, 0.90f, 0.42f};
    case BiomeType::ColdOcean:
    case BiomeType::DeepColdOcean:
        return {0.97f, 0.74f, 0.94f}; // #3D57D6
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
    case BiomeType::FrozenRiver:
        return {0.90f, 0.47f, 0.88f}; // #3938C9
    case BiomeType::LukewarmOcean:
    case BiomeType::DeepLukewarmOcean:
        return {1.10f, 1.47f, 1.06f}; // #45ADF2
    case BiomeType::WarmOcean:
        return {1.06f, 1.80f, 1.04f}; // #43D5EE
    default:
        return {1.0f, 1.0f, 1.0f};
    }
}

// These multiply the grey grass / leaf textures.
Rgb biomeGrassTint(BiomeType biome) {
    switch (biome) {
    case BiomeType::PaleGarden:
        return {0.47f, 0.51f, 0.45f}; // PALE_GARDEN #778272
    case BiomeType::SunflowerPlains:
        return {0.57f, 0.74f, 0.35f}; // SUNFLOWER_PLAINS: as Plains
    case BiomeType::MushroomFields:
        return {0.33f, 0.79f, 0.25f}; // MUSHROOM_FIELDS #55C93F
    case BiomeType::Plains:
        return {0.57f, 0.74f, 0.35f};
    case BiomeType::Forest:
        return {0.47f, 0.73f, 0.33f};
    case BiomeType::Desert:
        return {0.75f, 0.72f, 0.33f};
    case BiomeType::Mountains:
    case BiomeType::StonyPeaks:
        return {0.54f, 0.71f, 0.54f}; // VANILLA_COLOR: #8AB689
    case BiomeType::WindsweptHills:
    case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS
    case BiomeType::WindsweptForest:
        return {0.54f, 0.71f, 0.54f}; // WINDSWEPT_HILLS
    case BiomeType::Jungle:
        return {0.35f, 0.80f, 0.22f};
    case BiomeType::BambooJungle:
        return {0.35f, 0.80f, 0.22f}; // BAMBOO_JUNGLE: as Jungle
    case BiomeType::SparseJungle:
        return {0.39f, 0.79f, 0.23f};
    case BiomeType::Savanna:
    case BiomeType::WindsweptSavanna:
    case BiomeType::SavannaPlateau:
        return {0.75f, 0.72f, 0.33f};
    case BiomeType::SnowyPlains:
    case BiomeType::IceSpikes:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
    case BiomeType::FrozenPeaks:
    case BiomeType::JaggedPeaks:
    case BiomeType::FrozenRiver:
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
        return {0.50f, 0.68f, 0.55f};
    case BiomeType::Taiga:
        return {0.53f, 0.70f, 0.48f};
    case BiomeType::BirchForest:
    case BiomeType::OldGrowthBirchForest:
        return {0.53f, 0.74f, 0.38f};
    case BiomeType::ErodedBadlands: // ERODED_BADLANDS: as Badlands
    case BiomeType::WoodedBadlands: // WOODED_BADLANDS: as Badlands
    case BiomeType::Badlands:
        return {0.56f, 0.51f, 0.30f};
    case BiomeType::CherryGrove:
        return {0.71f, 0.86f, 0.38f};
    case BiomeType::SnowyTaiga:
        return {0.50f, 0.68f, 0.55f};
    case BiomeType::FlowerForest:
        return {0.47f, 0.73f, 0.33f};
    case BiomeType::Meadow:
        return {0.51f, 0.75f, 0.43f};
    case BiomeType::OldGrowthTaiga:
        return {0.53f, 0.70f, 0.48f};
    case BiomeType::OldGrowthPineTaiga:
        return {0.53f, 0.70f, 0.48f};
    case BiomeType::DarkForest:
        return {0.31f, 0.48f, 0.20f};
    case BiomeType::Swamp:
    case BiomeType::MangroveSwamp:
        return {0.42f, 0.44f, 0.22f}; // SWAMP_BIOME
    case BiomeType::Beach:
    case BiomeType::River:
    case BiomeType::Ocean:
    case BiomeType::LukewarmOcean:
    case BiomeType::WarmOcean:
    case BiomeType::DeepOcean:
    case BiomeType::DeepLukewarmOcean:
        return {0.57f, 0.74f, 0.35f}; // SHORE_BIOMES
    case BiomeType::SnowyBeach:
        return {0.50f, 0.68f, 0.55f};
    case BiomeType::ColdOcean:
    case BiomeType::DeepColdOcean:
        return {0.53f, 0.70f, 0.48f};
    case BiomeType::StonyShore:
        return {0.54f, 0.71f, 0.54f}; // VANILLA_COLOR: #8AB689
    }
    return {0.57f, 0.74f, 0.35f};
}

Rgb biomeFoliageTint(BiomeType biome) {
    switch (biome) {
    case BiomeType::PaleGarden:
        return {0.53f, 0.55f, 0.46f}; // PALE_GARDEN #878D76
    case BiomeType::SunflowerPlains:
        return {0.47f, 0.67f, 0.18f}; // SUNFLOWER_PLAINS: as Plains
    case BiomeType::MushroomFields:
        return {0.17f, 0.73f, 0.06f}; // MUSHROOM_FIELDS #2BBB0F
    // VANILLA_COLOR: Vanilla foliage colours. The old values were ~10-15% brighter and
    // greener than Vanilla, which made leaves look neon.
    case BiomeType::Plains:
        return {0.47f, 0.67f, 0.18f}; // #77AB2F
    case BiomeType::Forest:
        return {0.35f, 0.68f, 0.19f}; // #59AE30
    case BiomeType::Desert:
        return {0.68f, 0.64f, 0.17f}; // #AEA42A
    case BiomeType::Mountains:
    case BiomeType::StonyPeaks:
        return {0.43f, 0.64f, 0.42f}; // #6DA36B
    case BiomeType::WindsweptHills:
    case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS
    case BiomeType::WindsweptForest:
        return {0.43f, 0.64f, 0.42f}; // WINDSWEPT_HILLS
    case BiomeType::Jungle:
        return {0.19f, 0.73f, 0.04f};
    case BiomeType::BambooJungle:
        return {0.19f, 0.73f, 0.04f}; // BAMBOO_JUNGLE: as Jungle
    case BiomeType::SparseJungle:
        return {0.30f, 0.80f, 0.12f}; // #30BB0B
    case BiomeType::Savanna:
    case BiomeType::WindsweptSavanna:
    case BiomeType::SavannaPlateau:
        return {0.68f, 0.64f, 0.17f}; // #AEA42A
    case BiomeType::SnowyPlains:
    case BiomeType::IceSpikes:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
    case BiomeType::FrozenPeaks:
    case BiomeType::JaggedPeaks:
    case BiomeType::FrozenRiver:
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
        return {0.38f, 0.63f, 0.48f}; // #60A17B
    case BiomeType::Taiga:
        return {0.38f, 0.64f, 0.40f};
    case BiomeType::BirchForest:
    case BiomeType::OldGrowthBirchForest:
        return {0.42f, 0.66f, 0.25f}; // #6BA941
    case BiomeType::ErodedBadlands:   // ERODED_BADLANDS: as Badlands
    case BiomeType::WoodedBadlands:   // WOODED_BADLANDS: as Badlands
    case BiomeType::Badlands:
        return {0.62f, 0.51f, 0.30f}; // #9E814D
    case BiomeType::CherryGrove:
        return {0.40f, 0.78f, 0.28f};
    case BiomeType::SnowyTaiga:
        return {0.38f, 0.63f, 0.48f}; // #60A17B
    case BiomeType::FlowerForest:
        return {0.35f, 0.68f, 0.19f}; // #59AE30
    case BiomeType::Meadow:
        return {0.39f, 0.66f, 0.28f}; // #63A948
    case BiomeType::OldGrowthTaiga:
        return {0.38f, 0.64f, 0.40f};
    case BiomeType::OldGrowthPineTaiga:
        return {0.38f, 0.64f, 0.40f};
    case BiomeType::DarkForest:
        return {0.35f, 0.68f, 0.19f};
    case BiomeType::Swamp:
    case BiomeType::MangroveSwamp:
        return {0.42f, 0.44f, 0.22f}; // SWAMP_BIOME
    case BiomeType::Beach:
    case BiomeType::River:
    case BiomeType::Ocean:
    case BiomeType::LukewarmOcean:
    case BiomeType::WarmOcean:
    case BiomeType::DeepOcean:
    case BiomeType::DeepLukewarmOcean:
        return {0.47f, 0.67f, 0.18f}; // SHORE_BIOMES (plains foliage)
    case BiomeType::SnowyBeach:
        return {0.38f, 0.63f, 0.48f};
    case BiomeType::ColdOcean:
    case BiomeType::DeepColdOcean:
        return {0.38f, 0.64f, 0.40f};
    case BiomeType::StonyShore:
        return {0.43f, 0.64f, 0.42f};
    }
    return {0.47f, 0.67f, 0.18f};
}

// Smoothly blends biome colours over a weighted 9x9 neighborhood. The tent
// weights keep each biome's own colour in its interior while easing across
// borders. Pure world-coordinate sampling keeps neighboring chunks seamless.
void fillBiomeTints(Chunk& chunk, const ColumnGrid& grid) {
    constexpr int Radius = 4;
    for (int localZ = -1; localZ <= ChunkSize; ++localZ) {
        for (int localX = -1; localX <= ChunkSize; ++localX) {
            float grass[3] = {0.0f, 0.0f, 0.0f};
            float foliage[3] = {0.0f, 0.0f, 0.0f};
            float water[3] = {0.0f, 0.0f, 0.0f}; // WATER_TINT
            for (int dz = -Radius; dz <= Radius; ++dz) {
                for (int dx = -Radius; dx <= Radius; ++dx) {
                    const float weight = static_cast<float>(Radius + 1 - std::abs(dx)) *
                                         static_cast<float>(Radius + 1 - std::abs(dz));
                    const BiomeType biome = grid.at(localX + dx, localZ + dz).biome;
                    Rgb g = biomeGrassTint(biome);
                    if (biome == BiomeType::Swamp || biome == BiomeType::MangroveSwamp) {
                        // SWAMP_GRASS: two colours in patches, like Minecraft's swamp modifier
                        const float worldX = static_cast<float>(chunk.x * ChunkSize + localX + dx);
                        const float worldZ = static_cast<float>(chunk.z * ChunkSize + localZ + dz);
                        g = perlin2(2345, worldX * 0.0225f, worldZ * 0.0225f) < -0.1f
                                ? Rgb{0.298f, 0.463f, 0.235f}  // #4C763C
                                : Rgb{0.416f, 0.439f, 0.224f}; // #6A7039
                    }
                    const Rgb f = biomeFoliageTint(biome);
                    grass[0] += g.r * weight;
                    grass[1] += g.g * weight;
                    grass[2] += g.b * weight;
                    foliage[0] += f.r * weight;
                    foliage[1] += f.g * weight;
                    foliage[2] += f.b * weight;
                    const Rgb w = biomeWaterTint(biome);
                    water[0] += w.r * weight;
                    water[1] += w.g * weight;
                    water[2] += w.b * weight;
                }
            }
            constexpr float WeightSum = static_cast<float>((Radius + 1) * (Radius + 1));
            const float inverse = 1.0f / (WeightSum * WeightSum);
            for (int i = 0; i < 3; ++i) {
                grass[i] *= inverse;
                foliage[i] *= inverse;
                water[i] *= inverse;
            }
            chunk.setTint(localX, localZ, grass, foliage);
            chunk.setWaterTint(localX, localZ, water);
        }
    }
}

struct PlantDensity {
    float shortGrass;
    float tallGrass;
    float flowers;
    float ferns;
};

PlantDensity plantDensity(BiomeType biome) {
    switch (biome) {
    case BiomeType::PaleGarden:
        return {0.06f, 0.0f, 0.0f, 0.0f}; // PALE_GARDEN
    // SUNFLOWER_PLAINS: Plains' grass, but 0.14 flowers (Plains 0.07): fields of sunflowers
    case BiomeType::SunflowerPlains:
        return {0.32f, 0.06f, 0.14f, 0.0f};
    case BiomeType::MushroomFields:
        return {0.0f, 0.0f, 0.0f, 0.0f}; // MUSHROOM_FIELDS
    case BiomeType::Plains:
        return {0.32f, 0.06f, 0.07f, 0.0f};
    case BiomeType::Forest:
        return {0.24f, 0.05f, 0.04f, 0.0f};
    case BiomeType::Jungle:
        return {0.30f, 0.16f, 0.0f, 0.0f};
    case BiomeType::BambooJungle:
        return {0.30f, 0.16f, 0.0f, 0.0f}; // BAMBOO_JUNGLE: as Jungle
    case BiomeType::SparseJungle:
        return {0.36f, 0.12f, 0.06f, 0.08f}; // SPARSE_JUNGLE_V2
    case BiomeType::Savanna:
    case BiomeType::SavannaPlateau:
        return {0.20f, 0.14f, 0.0f, 0.0f};
    case BiomeType::WindsweptSavanna:
        return {0.09f, 0.04f, 0.0f, 0.0f};
    case BiomeType::Mountains:
        return {0.08f, 0.0f, 0.0f, 0.0f};
    case BiomeType::StonyPeaks:
        return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::WindsweptHills:
        return {0.10f, 0.0f, 0.0f, 0.0f};   // WINDSWEPT_HILLS
    case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS: sparse tufts on gravel
        return {0.04f, 0.0f, 0.0f, 0.0f};
    case BiomeType::WindsweptForest: // WINDSWEPT_VARIANTS: grassier, a few ferns
        return {0.14f, 0.0f, 0.0f, 0.03f};
    case BiomeType::Desert:
        return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::SnowyPlains:
    case BiomeType::IceSpikes:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
    case BiomeType::FrozenPeaks:
    case BiomeType::JaggedPeaks:
    case BiomeType::FrozenRiver:
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
        return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::Taiga:
        return {0.06f, 0.0f, 0.0f, 0.30f};
    case BiomeType::BirchForest:
    case BiomeType::OldGrowthBirchForest:
        return {0.22f, 0.05f, 0.05f, 0.0f};
    case BiomeType::ErodedBadlands: // ERODED_BADLANDS: as Badlands
    case BiomeType::Badlands:
        return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::WoodedBadlands: // WOODED_BADLANDS: some tufts on the grass
        return {0.10f, 0.0f, 0.0f, 0.0f};
    case BiomeType::CherryGrove:
        return {0.26f, 0.04f, 0.14f, 0.0f};
    case BiomeType::SnowyTaiga:
        return {0.0f, 0.0f, 0.0f, 0.0f};
    case BiomeType::FlowerForest:
        return {0.20f, 0.05f, 0.12f, 0.0f};
    case BiomeType::Meadow:
        return {0.30f, 0.18f, 0.10f, 0.0f};
    case BiomeType::OldGrowthTaiga:
        return {0.05f, 0.0f, 0.0f, 0.34f};
    case BiomeType::OldGrowthPineTaiga:
        return {0.05f, 0.0f, 0.0f, 0.34f};
    case BiomeType::DarkForest:
        return {0.12f, 0.02f, 0.035f, 0.10f};
    case BiomeType::Swamp:
    case BiomeType::MangroveSwamp:
        return {0.22f, 0.04f, 0.0f, 0.0f}; // SWAMP_BIOME
    case BiomeType::River:
        return {0.20f, 0.03f, 0.0f, 0.0f}; // SHORE_BIOMES
    case BiomeType::Beach:
    case BiomeType::SnowyBeach:
    case BiomeType::StonyShore:
    case BiomeType::Ocean:
    case BiomeType::ColdOcean:
    case BiomeType::LukewarmOcean:
    case BiomeType::WarmOcean:
    case BiomeType::DeepOcean:
    case BiomeType::DeepColdOcean:
    case BiomeType::DeepLukewarmOcean:
        return {0.0f, 0.0f, 0.0f, 0.0f};
    }
    return {0.0f, 0.0f, 0.0f, 0.0f};
}

// BIOME_EXPANSION_V9: flowers made of two stacked blocks (top = bottom + 1).
bool isTallFlower(Block block) {
    return block == Block::Lilac || block == Block::Peony || block == Block::RoseBush ||
           block == Block::Sunflower;
}

// The flowers each biome picks from (generator version 8 and later). `noise`
// is the slow flower-kind noise, so a whole patch shares one kind.
Block flowerFor(BiomeType biome, float noise) {
    static constexpr Block Meadow[6] = {Block::Dandelion,  Block::Poppy,      Block::AzureBluet,
                                        Block::OxeyeDaisy, Block::Cornflower, Block::RedTulip};
    // Regular forests also have their characteristic lily-of-the-valley and
    // tall flowers; Flower Forest remains the biome with the much wider mix.
    static constexpr Block Woodland[8] = {Block::Dandelion,  Block::Poppy,           Block::Allium,
                                          Block::AzureBluet, Block::LilyOfTheValley, Block::Lilac,
                                          Block::Peony,      Block::RoseBush};
    static constexpr Block BirchSet[4] = {Block::Dandelion, Block::OxeyeDaisy, Block::Cornflower,
                                          Block::AzureBluet};
    static constexpr Block CherrySet[4] = {Block::Allium, Block::AzureBluet, Block::RedTulip,
                                           Block::OxeyeDaisy};
    static constexpr Block MeadowGrove[8] = {
        Block::Dandelion, Block::AzureBluet, Block::Cornflower, Block::Allium,
        Block::Poppy,     Block::OxeyeDaisy, Block::WhiteTulip, Block::PinkTulip};
    static constexpr Block FlowerForestSet[15] = {
        Block::Dandelion,  Block::Poppy,       Block::Allium,          Block::AzureBluet,
        Block::RedTulip,   Block::OrangeTulip, Block::WhiteTulip,      Block::PinkTulip,
        Block::OxeyeDaisy, Block::Cornflower,  Block::LilyOfTheValley, Block::Lilac,
        Block::Peony,      Block::RoseBush,    Block::Sunflower};
    static constexpr Block SunflowerOnly[1] = {Block::Sunflower}; // SUNFLOWER_PLAINS
    const Block* list = Meadow;
    std::size_t count = 6;
    switch (biome) {
    case BiomeType::Meadow:
        list = MeadowGrove;
        count = 8;
        break;
    case BiomeType::SunflowerPlains:
        list = SunflowerOnly;
        count = 1;
        break; // SUNFLOWER_PLAINS
    case BiomeType::FlowerForest:
        list = FlowerForestSet;
        count = 15;
        break;
    case BiomeType::Forest:
        list = Woodland;
        count = 8;
        break;
    case BiomeType::DarkForest:
        list = Woodland;
        count = 8;
        break;
    case BiomeType::BirchForest:
    case BiomeType::OldGrowthBirchForest:
        list = BirchSet;
        count = 4;
        break;
    case BiomeType::CherryGrove:
        list = CherrySet;
        count = 4;
        break;
    default:
        break;
    }
    const float t = std::clamp(noise * 0.7f + 0.5f, 0.0f, 0.999f);
    return list[static_cast<std::size_t>(t * static_cast<float>(count))];
}

constexpr std::uint64_t DeadBushSalt = 91;
constexpr std::uint64_t FernSizeSalt = 93;

// VANILLA_FLOWERS: rare, crowded patches, from Minecraft's flower_plains,
// flower_default and forest_flowers placed features.
void placeVanillaFlowers(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                         std::uint32_t generatorVersion) {
    const std::uint64_t salt = fieldSeed(seed, 330);
    for (int cz = chunk.z - 1; cz <= chunk.z + 1; ++cz) {
        for (int cx = chunk.x - 1; cx <= chunk.x + 1; ++cx) {
            int draw = 0;
            const auto random = [&](int count) { // 0 .. count-1
                return static_cast<int>(seededHash(salt, cx, draw++, cz) %
                                        static_cast<std::uint32_t>(count));
            };
            // One patch: `tries` spots around a random origin, denser in the middle.
            const auto patch = [&](BiomeType biome, int tries, int spread, auto&& flowerAt) {
                const int originX = cx * ChunkSize + random(ChunkSize);
                const int originZ = cz * ChunkSize + random(ChunkSize);
                for (int i = 0; i < tries; ++i) {
                    const int worldX = originX + random(spread + 1) - random(spread + 1);
                    const int worldZ = originZ + random(spread + 1) - random(spread + 1);
                    const Block flower = flowerAt(worldX, worldZ);
                    const int x = worldX - chunk.x * ChunkSize;
                    const int z = worldZ - chunk.z * ChunkSize;
                    if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize)
                        continue;
                    const Column& column = grid.at(x, z);
                    const int y = column.height + 1;
                    if (column.biome != biome || y + 1 >= ChunkHeight ||
                        chunk.get(x, column.height, z) != Block::Grass)
                        continue;
                    const Block here = chunk.get(x, y, z);
                    if (here != Block::Air && here != Block::ShortGrass)
                        continue;
                    if (!isTallFlower(flower)) {
                        chunk.set(x, y, z, flower);
                    } else if (chunk.get(x, y + 1, z) == Block::Air) {
                        chunk.set(x, y, z, flower);
                        chunk.set(x, y + 1, z,
                                  static_cast<Block>(static_cast<unsigned char>(flower) + 1U));
                    }
                }
            };

            // Plains: 4 or 15 chances of 1/32 each.
            const float density = perlin2(salt, cx * 16 / 200.0f, cz * 16 / 200.0f);
            const int chances = density < -0.4f ? 4 : 15;
            for (int i = 0; i < chances; ++i) {
                if (random(32) != 0)
                    continue;
                patch(BiomeType::Plains, 64, 6, [&](int x, int z) {
                    static constexpr Block Tulips[4] = {Block::OrangeTulip, Block::RedTulip,
                                                        Block::PinkTulip, Block::WhiteTulip};
                    static constexpr Block Common[4] = {Block::Poppy, Block::AzureBluet,
                                                        Block::OxeyeDaisy, Block::Cornflower};
                    const int pick = random(12);
                    if (perlin2(salt + 1, x / 200.0f, z / 200.0f) < -0.4f)
                        return Tulips[pick % 4];
                    return pick < 4 ? Common[pick] : Block::Dandelion;
                });
            }
            // VANILLA_FLOWER_FOREST
            if (generatorVersion >= WorldSave::FlowerForestGeneratorVersion) {
                // Three chances of 1/2: a slow noise picks the kind, so colours form bands.
                for (int i = 0; i < 3; ++i) {
                    if (random(2) != 0)
                        continue;
                    patch(BiomeType::FlowerForest, 96, 6, [&](int x, int z) {
                        static constexpr Block Kinds[11] = {
                            Block::Dandelion,  Block::Poppy,      Block::Allium,
                            Block::AzureBluet, Block::RedTulip,   Block::OrangeTulip,
                            Block::WhiteTulip, Block::PinkTulip,  Block::OxeyeDaisy,
                            Block::Cornflower, Block::LilyOfTheValley};
                        const float noise = perlin2(salt + 2, x / 48.0f, z / 48.0f);
                        const float t = std::clamp(noise * 0.9f + 0.5f, 0.0f, 0.999f);
                        return Kinds[static_cast<int>(t * 11.0f)];
                    });
                }
                // Tall flowers: 1 chunk in 7, up to three beds.
                if (random(7) == 0) {
                    const int beds = std::max(0, random(5) - 1);
                    for (int i = 0; i < beds; ++i) {
                        static constexpr Block Tall[3] = {Block::Lilac, Block::RoseBush,
                                                          Block::Peony};
                        const Block kind = Tall[random(3)];
                        patch(BiomeType::FlowerForest, 96, 7, [&](int, int) { return kind; });
                    }
                }
            }
            // Forest: poppies and dandelions.
            if (random(32) == 0)
                patch(BiomeType::Forest, 64, 7, [&](int, int) {
                    return random(3) == 0 ? Block::Dandelion : Block::Poppy;
                });
            // Forest: a rare bed of one tall flower.
            if (random(35) == 0) {
                static constexpr Block Tall[3] = {Block::Lilac, Block::RoseBush, Block::Peony};
                const Block kind = Tall[random(3)];
                patch(BiomeType::Forest, 96, 7, [&](int, int) { return kind; });
            }
        }
    }
}

// Runs after caves and sinkholes, so a plant only ever stands on a block that
// really exists and in a cell that is really empty.
void placePlants(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                 std::uint32_t generatorVersion) {
    const bool expanded = generatorVersion >= WorldSave::BiomeExpansionGeneratorVersion;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            const int y = column.height + 1;
            if (y + 1 >= ChunkHeight)
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;

            // Dead bushes on the dry sand of deserts and badlands.
            if (expanded &&
                (column.biome == BiomeType::Desert || column.biome == BiomeType::Badlands ||
                 column.biome == BiomeType::ErodedBadlands ||  // ERODED_BADLANDS
                 column.biome == BiomeType::WoodedBadlands)) { // WOODED_BADLANDS
                const Block sandGround = chunk.get(localX, column.height, localZ);
                if ((sandGround == Block::Sand || sandGround == Block::RedSand) &&
                    chunk.get(localX, y, localZ) == Block::Air) {
                    const float chance =
                        (column.biome == BiomeType::Badlands ||
                         column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS
                         column.biome == BiomeType::WoodedBadlands)   // WOODED_BADLANDS
                            ? 0.012f
                            : 0.005f;
                    if (coordinateRandom(seed, worldX, worldZ, DeadBushSalt) < chance) {
                        chunk.set(localX, y, localZ, Block::DeadBush);
                    }
                }
                continue;
            }

            const bool oldGrowthTaiga = column.biome == BiomeType::OldGrowthTaiga ||
                                        column.biome == BiomeType::OldGrowthPineTaiga;
            if (expanded && oldGrowthTaiga &&
                (column.top == Block::Grass || column.top == Block::Podzol ||
                 column.top == Block::CoarseDirt) &&
                chunk.get(localX, y, localZ) == Block::Air &&
                coordinateRandom(seed, worldX, worldZ, DeadBushSalt) < 0.006f) {
                chunk.set(localX, y, localZ, Block::DeadBush);
                continue;
            }

            const bool snowyPlainsGround =
                generatorVersion >= WorldSave::SnowyPlainsGeneratorVersion &&
                column.biome == BiomeType::SnowyPlains && column.top == Block::SnowyGrass;
            const Block ground =
                expanded && (column.top == Block::Podzol || column.top == Block::CoarseDirt)
                    ? column.top
                    : (snowyPlainsGround ? Block::SnowyGrass : Block::Grass);
            if (column.top != ground)
                continue;
            if (chunk.get(localX, column.height, localZ) != ground)
                continue;
            if (chunk.get(localX, y, localZ) != Block::Air)
                continue;

            PlantDensity density = plantDensity(column.biome);
            if (generatorVersion >= WorldSave::SwampExpansionGeneratorVersion &&
                (column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp)) {
                density.shortGrass = column.biome == BiomeType::MangroveSwamp ? 0.13f : 0.20f;
                density.ferns = column.biome == BiomeType::MangroveSwamp ? 0.035f : 0.07f;
            }
            if (snowyPlainsGround) {
                density.shortGrass = 0.025f;
            }
            // SAVANNA_GRASS: a much grassier savanna (new worlds only)
            if (generatorVersion >= WorldSave::SavannaGrassGeneratorVersion &&
                (column.biome == BiomeType::Savanna || column.biome == BiomeType::SavannaPlateau)) {
                density.shortGrass = 0.30f;
                density.tallGrass = 0.20f;
            }

            // BLUE_ORCHID: swamps grow blue orchids on their grass.
            const float orchidChance = column.biome == BiomeType::MangroveSwamp ? 0.012f : 0.04f;
            if ((column.biome == BiomeType::Swamp || column.biome == BiomeType::MangroveSwamp) &&
                coordinateRandom(seed, worldX, worldZ, 262) < orchidChance) {
                chunk.set(localX, y, localZ, Block::BlueOrchid);
                continue;
            }

            // Flowers grow in clusters of a single kind.
            // SUNFLOWER_PLAINS: wider flower patches, so the sunflowers form fields.
            const bool sunflowerField = column.biome == BiomeType::SunflowerPlains;
            const float flowerPatch = smoothStep(
                sunflowerField ? 0.00f : 0.10f, sunflowerField ? 0.35f : 0.45f,
                perlin2(fieldSeed(seed, FlowerPatchSalt), worldX / 13.0f, worldZ / 13.0f));
            const float flowerRoll = coordinateRandom(seed, worldX, worldZ, FlowerRollSalt);
            const bool patches = // VANILLA_FLOWERS: placed by placeVanillaFlowers
                generatorVersion >= WorldSave::VanillaFlowerGeneratorVersion &&
                (column.biome == BiomeType::Plains || column.biome == BiomeType::Forest ||
                 (column.biome == BiomeType::FlowerForest &&
                  generatorVersion >= WorldSave::FlowerForestGeneratorVersion));
            if (!patches && density.flowers > 0.0f && flowerRoll < density.flowers * flowerPatch * 6.0f) {
                const float kind =
                    perlin2(fieldSeed(seed, FlowerKindSalt), worldX / 17.0f, worldZ / 17.0f);
                if (expanded) {
                    const Block flower = flowerFor(column.biome, kind);
                    if (!isTallFlower(flower)) {
                        chunk.set(localX, y, localZ, flower);
                    } else if (chunk.get(localX, y + 1, localZ) == Block::Air) {
                        chunk.set(localX, y, localZ, flower);
                        chunk.set(localX, y + 1, localZ,
                                  static_cast<Block>(static_cast<unsigned char>(flower) + 1U));
                    }
                } else {
                    chunk.set(localX, y, localZ, kind > 0.0f ? Block::Dandelion : Block::Poppy);
                }
                continue;
            }

            // Grass grows in meadows: a slow noise decides how dense it is.
            const float meadow = smoothStep(
                -0.40f, 0.40f,
                perlin2(fieldSeed(seed, PlantPatchSalt), worldX / 10.0f, worldZ / 10.0f));
            const float roll = coordinateRandom(seed, worldX, worldZ, PlantSalt);
            if (roll < density.tallGrass * meadow &&
                chunk.get(localX, y + 1, localZ) == Block::Air) {
                chunk.set(localX, y, localZ, Block::TallGrass);
                chunk.set(localX, y + 1, localZ, Block::TallGrassTop);
            } else if (roll < (density.tallGrass + density.shortGrass) * meadow) {
                chunk.set(localX, y, localZ, Block::ShortGrass);
            } else if (roll < (density.tallGrass + density.shortGrass + density.ferns) * meadow) {
                const float largeFernChance = (column.biome == BiomeType::OldGrowthTaiga ||
                                               column.biome == BiomeType::OldGrowthPineTaiga)
                                                  ? 0.4f
                                              : column.biome == BiomeType::Taiga ? 0.22f
                                                                                 : 0.0f;
                const bool large =
                    largeFernChance > 0.0f &&
                    coordinateRandom(seed, worldX, worldZ, FernSizeSalt) < largeFernChance &&
                    chunk.get(localX, y + 1, localZ) == Block::Air;
                if (large) {
                    chunk.set(localX, y, localZ, Block::LargeFern);
                    chunk.set(localX, y + 1, localZ, Block::LargeFernTop);
                } else {
                    chunk.set(localX, y, localZ, Block::Fern);
                }
            }
        }
    }
}

} // namespace

namespace {

// BIOME_SNOW_LAYER: a layer of snow on every exposed surface of snowy biomes.
// Runs after terrain decoration, so it never covers a tree or a boulder.
void placeSnowLayers(Chunk& chunk, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::SnowyPlains && column.biome != BiomeType::IceSpikes &&
                column.biome != BiomeType::Grove && column.biome != BiomeType::SnowySlopes &&
                column.biome != BiomeType::FrozenPeaks && column.biome != BiomeType::JaggedPeaks &&
                column.biome != BiomeType::FrozenRiver && column.biome != BiomeType::SnowyTaiga)
                continue;
            if (column.top != Block::SnowyGrass && column.top != Block::Snow)
                continue;
            const int y = column.height + 1;
            if (y >= ChunkHeight)
                continue;
            if (chunk.get(localX, y - 1, localZ) != column.top)
                continue;
            if (chunk.get(localX, y, localZ) != Block::Air)
                continue;
            chunk.set(localX, y, localZ, Block::SnowLayer);
        }
    }
    // SNOW_LOOK: the crowns of snowy-taiga spruces are covered with snow, like in vanilla.
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::SnowyTaiga)
                continue;
            const int lowest = column.height + 1;
            const int highest = std::min(ChunkHeight - 2, column.height + 16);
            for (int y = highest; y >= lowest; --y) {
                const Block block = chunk.get(localX, y, localZ);
                if (block == Block::Air)
                    continue;
                if (block == Block::SpruceLeaves &&
                    chunk.get(localX, y + 1, localZ) == Block::Air) {
                    chunk.set(localX, y + 1, localZ, Block::SnowLayer);
                }
                break; // only the highest solid block of the column
            }
        }
    }
}

// NATURAL_WORLD_BLOCKS: powder snow forms in cold mountain biomes, replacing
// occasional thin snow covers without changing the underlying terrain.
void placePowderSnow(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    if (generatorVersion < WorldSave::NaturalWorldBlocksGeneratorVersion)
        return;
    for (int z = 0; z < ChunkSize; ++z) {
        for (int x = 0; x < ChunkSize; ++x) {
            const Column& column = grid.at(x, z);
            if (column.biome != BiomeType::Grove && column.biome != BiomeType::SnowySlopes)
                continue;
            const int y = column.height + 1;
            if (y >= ChunkHeight || chunk.get(x, y - 1, z) != column.top)
                continue;
            if (chunk.get(x, y, z) != Block::SnowLayer)
                continue;
            const int worldX = chunk.x * ChunkSize + x;
            const int worldZ = chunk.z * ChunkSize + z;
            if (coordinateRandom(seed, worldX, worldZ, 411) < 0.12f) {
                chunk.set(x, y, z, Block::PowderSnow);
            }
        }
    }
}

void freezeSnowyPlainsWater(Chunk& chunk, const ColumnGrid& grid) {
    if (SeaY < 0 || SeaY + 1 >= ChunkHeight)
        return;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const BiomeType biome = grid.at(localX, localZ).biome;
            if (biome != BiomeType::SnowyPlains && biome != BiomeType::IceSpikes &&
                biome != BiomeType::Grove && biome != BiomeType::SnowySlopes &&
                biome != BiomeType::FrozenPeaks && biome != BiomeType::JaggedPeaks &&
                biome != BiomeType::FrozenRiver && biome != BiomeType::FrozenOcean &&
                biome != BiomeType::DeepFrozenOcean)
                continue;
            if (chunk.get(localX, SeaY, localZ) != Block::Water ||
                chunk.get(localX, SeaY + 1, localZ) != Block::Air) {
                continue;
            }
            chunk.set(localX, SeaY, localZ, Block::Ice);
        }
    }
}

constexpr std::uint64_t FrozenOceanCellSalt = 201;
constexpr std::uint64_t FrozenOceanPositionSalt = 202;
constexpr std::uint64_t FrozenOceanHeightSalt = 203;
constexpr std::uint64_t FrozenOceanShapeSalt = 204;

void placeFrozenOceanIcebergs(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {
    constexpr int CellSize = 18;
    constexpr float CellChance = 0.45f;
    constexpr int MaxRadius = 3;
    if (SeaY < 3 || SeaY + 14 >= ChunkHeight)
        return;

    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int firstCellX = floorDiv(minX - MaxRadius, CellSize);
    const int lastCellX = floorDiv(minX + ChunkSize + MaxRadius - 1, CellSize);
    const int firstCellZ = floorDiv(minZ - MaxRadius, CellSize);
    const int lastCellZ = floorDiv(minZ + ChunkSize + MaxRadius - 1, CellSize);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            if (coordinateRandom(seed, cellX, cellZ, FrozenOceanCellSalt) >= CellChance) {
                continue;
            }
            const int centerX =
                cellX * CellSize +
                static_cast<int>(coordinateRandom(seed, cellX, cellZ, FrozenOceanPositionSalt) *
                                 CellSize);
            const int centerZ =
                cellZ * CellSize +
                static_cast<int>(coordinateRandom(seed, cellX, cellZ, FrozenOceanPositionSalt + 1) *
                                 CellSize);
            const Column center = sampleColumn(seed, centerX, centerZ, generatorVersion);
            const bool deepOcean = center.biome == BiomeType::DeepFrozenOcean;
            if ((!deepOcean && center.biome != BiomeType::FrozenOcean) || center.height > SeaY - 3)
                continue;
            const int height =
                (deepOcean ? 7 : 4) +
                static_cast<int>(coordinateRandom(seed, cellX, cellZ, FrozenOceanHeightSalt) *
                                 (deepOcean ? 7.0f : 6.0f));

            for (int dy = -2; dy <= height; ++dy) {
                const int radius = dy <= 0 ? 2 : std::max(0, 2 - (dy * 3 / height));
                for (int dz = -radius; dz <= radius; ++dz) {
                    for (int dx = -radius; dx <= radius; ++dx) {
                        if (dx * dx + dz * dz > radius * radius + 1)
                            continue;
                        const int worldX = centerX + dx;
                        const int worldZ = centerZ + dz;
                        const int localX = worldX - minX;
                        const int localZ = worldZ - minZ;
                        if (localX < 0 || localX >= ChunkSize || localZ < 0 || localZ >= ChunkSize)
                            continue;
                        const int y = SeaY + dy;
                        const Block current = chunk.get(localX, y, localZ);
                        if (dy < 0 && current != Block::Water)
                            continue;
                        if (dy == 0 && current != Block::Water && current != Block::Ice)
                            continue;
                        if (dy > 0 && current != Block::Air)
                            continue;
                        if (radius > 0 && dx * dx + dz * dz == radius * radius + 1 &&
                            coordinateRandom(seed, worldX, worldZ, FrozenOceanShapeSalt + dy) <
                                0.5f) {
                            continue;
                        }
                        Block icebergBlock = Block::Ice;
                        if (generatorVersion >= WorldSave::NaturalWorldBlocksGeneratorVersion &&
                            dy < 0) {
                            icebergBlock = Block::PackedIce;
                            if (dx * dx + dz * dz <= 1 &&
                                coordinateRandom(seed, worldX, worldZ,
                                                 FrozenOceanShapeSalt + 120 + dy) < 0.42f) {
                                icebergBlock = Block::BlueIce;
                            }
                        }
                        chunk.set(localX, y, localZ, icebergBlock);
                        if (dy == height && y + 1 < ChunkHeight &&
                            chunk.get(localX, y + 1, localZ) == Block::Air) {
                            chunk.set(localX, y + 1, localZ, Block::SnowLayer);
                        }
                    }
                }
            }
        }
    }
}

constexpr std::uint64_t IceSpikeCellSalt = 112;
constexpr std::uint64_t IceSpikePositionSalt = 113;
constexpr std::uint64_t IceSpikeHeightSalt = 114;
constexpr std::uint64_t IceSpikeShapeSalt = 200; // ICE_SPIKES_V2: + layer (200..250)

void placeIceSpikes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                    std::uint32_t generatorVersion) {
    // ICE_SPIKES_V3: vanilla numbers (see apply_ice_spikes_v3.py)
    constexpr int CellSize = 10;                // one candidate per 10x10 cells
    constexpr float CellChance = 0.75f;         // ~2 spikes per chunk
    constexpr float GiantChance = 1.0f / 30.0f; // vanilla: 1/60
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int firstCellX = floorDiv(minX - ColumnGrid::Margin, CellSize);
    const int lastCellX = floorDiv(minX + ChunkSize + ColumnGrid::Margin - 1, CellSize);
    const int firstCellZ = floorDiv(minZ - ColumnGrid::Margin, CellSize);
    const int lastCellZ = floorDiv(minZ + ChunkSize + ColumnGrid::Margin - 1, CellSize);

    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            if (coordinateRandom(seed, cellX, cellZ, IceSpikeCellSalt) >= CellChance)
                continue;
            const int worldX =
                cellX * CellSize +
                static_cast<int>(coordinateRandom(seed, cellX, cellZ, IceSpikePositionSalt) *
                                 CellSize);
            const int worldZ =
                cellZ * CellSize +
                static_cast<int>(coordinateRandom(seed, cellX, cellZ, IceSpikePositionSalt + 1) *
                                 CellSize);
            const int localCenterX = worldX - minX;
            const int localCenterZ = worldZ - minZ;
            if (localCenterX < -ColumnGrid::Margin ||
                localCenterX >= ChunkSize + ColumnGrid::Margin ||
                localCenterZ < -ColumnGrid::Margin ||
                localCenterZ >= ChunkSize + ColumnGrid::Margin) {
                continue;
            }
            const Column& center = grid.at(localCenterX, localCenterZ);
            if (center.biome != BiomeType::IceSpikes)
                continue;

            int height =
                7 + static_cast<int>(coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt) *
                                     4.0f); // 7..10
            const int radiusBase =
                height / 4 +
                static_cast<int>(coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 2) *
                                 2.0f); // 1..3
            if (radiusBase > 1 &&
                coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 1) < GiantChance) {
                height +=
                    10 + static_cast<int>(
                             coordinateRandom(seed, cellX, cellZ, IceSpikeHeightSalt + 3) * 30.0f);
            }
            const float footRadius = static_cast<float>(radiusBase);
            const int baseY = center.height + 1;
            for (int dy = 0; dy < height && baseY + dy < ChunkHeight; ++dy) {
                const float taper =
                    (1.0f - static_cast<float>(dy) / static_cast<float>(height)) * footRadius;
                const int radius = static_cast<int>(std::ceil(taper));
                for (int dz = -radius; dz <= radius; ++dz) {
                    for (int dx = -radius; dx <= radius; ++dx) {
                        const bool axis = dx == 0 && dz == 0;
                        const float offsetX = std::abs(static_cast<float>(dx)) - 0.25f;
                        const float offsetZ = std::abs(static_cast<float>(dz)) - 0.25f;
                        if (!axis && offsetX * offsetX + offsetZ * offsetZ > taper * taper)
                            continue;
                        const bool rim = std::abs(dx) == radius || std::abs(dz) == radius;
                        if (!axis && rim &&
                            coordinateRandom(seed, worldX + dx, worldZ + dz,
                                             IceSpikeShapeSalt + dy) < 0.25f) {
                            continue; // ragged rim: 75% of the rim blocks are kept
                        }
                        const int localX = localCenterX + dx;
                        const int localZ = localCenterZ + dz;
                        if (localX < 0 || localX >= ChunkSize || localZ < 0 ||
                            localZ >= ChunkSize) {
                            continue;
                        }
                        const int groundY = grid.at(localX, localZ).height;
                        // the foot reaches down to the ground (no floating spikes on slopes)
                        const int lowest = dy == 0 ? groundY + 1 : baseY + dy;
                        const int highest = baseY + dy;
                        for (int y = lowest; y <= highest; ++y) {
                            if (y >= ChunkHeight || y <= groundY)
                                continue;
                            const Block current = chunk.get(localX, y, localZ);
                            if (current != Block::Air && current != Block::SnowLayer)
                                continue;
                            chunk.set(localX, y, localZ,
                                      generatorVersion >=
                                              WorldSave::NaturalWorldBlocksGeneratorVersion
                                          ? Block::PackedIce
                                          : Block::Ice);
                        }
                    }
                }
            }
        }
    }
}

} // namespace

namespace {

constexpr std::uint64_t SeagrassSalt = 110;
constexpr std::uint64_t SeagrassTallSalt = 111;

// SEAGRASS: meadows on lake, river and sea beds. Short seagrass needs a water cell
// above it and tall seagrass two, so the water surface stays closed.
void placeSeagrass(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const int bed = grid.at(localX, localZ).height;
            if (bed + 2 > SeaY)
                continue;
            const Block ground = chunk.get(localX, bed, localZ);
            if (ground != Block::Sand && ground != Block::Gravel && ground != Block::Dirt) {
                continue;
            }
            if (chunk.get(localX, bed + 1, localZ) != Block::Water ||
                chunk.get(localX, bed + 2, localZ) != Block::Water) {
                continue;
            }
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const float patch =
                smoothStep(-0.15f, 0.45f,
                           perlin2(fieldSeed(seed, SeagrassSalt), worldX / 12.0f, worldZ / 12.0f));
            // A few single plants everywhere, dense meadows inside the patches.
            if (coordinateRandom(seed, worldX, worldZ, SeagrassSalt) >= 0.03f + 0.55f * patch) {
                continue;
            }
            const bool mangrove = grid.at(localX, localZ).biome == BiomeType::MangroveSwamp;
            const bool tall = bed + 3 <= SeaY &&
                              chunk.get(localX, bed + 3, localZ) == Block::Water &&
                              coordinateRandom(seed, worldX, worldZ, SeagrassTallSalt) <
                                  (mangrove ? 0.12f : 0.35f);
            if (tall) {
                chunk.set(localX, bed + 1, localZ, Block::TallSeagrass);
                chunk.set(localX, bed + 2, localZ, Block::TallSeagrassTop);
            } else {
                chunk.set(localX, bed + 1, localZ, Block::Seagrass);
            }
        }
    }
}

// SPARSE_JUNGLE_V2: jungle bushes (a jungle log wrapped in leaves) and vines under the jungle
// leaves, in jungle and sparse jungle.
constexpr std::uint64_t JungleBushSalt = 245;
constexpr std::uint64_t JungleVineSalt = 246;
constexpr std::uint64_t JungleVineLengthSalt = 247;
constexpr std::uint64_t JungleMelonSalt = 248;

bool isJungleLike(BiomeType biome) {
    return biome == BiomeType::Jungle || biome == BiomeType::SparseJungle ||
           biome == BiomeType::BambooJungle; // BAMBOO_JUNGLE
}

// ----- bamboo jungle (BAMBOO_JUNGLE) -----------------------------------------------------------
//
// In the patches of a jungle that are labelled Bamboo Jungle: podzol where the clumps are, and
// dense stands of bamboo 9-16 blocks tall (the top 3 blocks carry leaves). Every column decides on
// its own from (seed, position), so neighbouring chunks agree.
void placeBamboo(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const std::uint64_t clumpSeed = fieldSeed(seed, 311);
    const std::uint64_t stalkSalt = fieldSeed(seed, 312);
    const std::uint64_t heightSalt = fieldSeed(seed, 313);
    const std::uint64_t podzolSalt = fieldSeed(seed, 314);
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const auto& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::BambooJungle)
                continue;
            const int ground = column.height;
            if (ground <= SeaLevel || ground + 18 >= ChunkHeight)
                continue;
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            Block surface = chunk.get(localX, ground, localZ);
            if (surface != Block::Grass && surface != Block::Podzol && surface != Block::Dirt &&
                surface != Block::CoarseDirt) {
                continue;
            }
            // Clumps: podzol under them, and the bamboo is thickest in their middle.
            const float clump = perlin2(clumpSeed, static_cast<float>(worldX) / 9.0f,
                                        static_cast<float>(worldZ) / 9.0f);
            if (clump > 0.05f && surface == Block::Grass &&
                hash01(podzolSalt, worldX, 0, worldZ) < 0.85f) {
                chunk.set(localX, ground, localZ, Block::Podzol);
                surface = Block::Podzol;
            }
            const float chance = clump > 0.0f ? 0.16f + 0.55f * std::min(clump, 0.5f) : 0.03f;
            if (hash01(stalkSalt, worldX, 0, worldZ) >= chance)
                continue;
            const int wanted = 9 + static_cast<int>(seededHash(heightSalt, worldX, 0, worldZ) % 8U);
            int room = 0; // free cells above the ground (little plants do not count)
            while (room < wanted) {
                const Block cell = chunk.get(localX, ground + 1 + room, localZ);
                if (cell != Block::Air && !isPlantBlock(cell))
                    break;
                ++room;
            }
            const int height = std::min(wanted, room);
            if (height < 4)
                continue;
            for (int i = 0; i < height; ++i) {
                Block cell = Block::Bamboo;
                if (i == height - 1)
                    cell = Block::BambooLargeLeaves;
                else if (i >= height - 3)
                    cell = Block::BambooSmallLeaves;
                chunk.set(localX, ground + 1 + i, localZ, cell);
            }
        }
    }
}

void placeJungleBushes(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome) || column.top != Block::Grass)
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            if (std::abs(worldX - SpawnX) <= 4 && std::abs(worldZ - SpawnZ) <= 4)
                continue;
            const float chance = column.biome == BiomeType::SparseJungle ? 0.012f : 0.020f;
            if (coordinateRandom(seed, worldX, worldZ, JungleBushSalt) >= chance)
                continue;
            const int y = column.height + 1;
            if (y + 2 >= ChunkHeight || chunk.get(localX, y, localZ) != Block::Air)
                continue;
            chunk.set(localX, y, localZ, Block::JungleLog);
            for (int dz = -2; dz <= 2; ++dz) {
                for (int dx = -2; dx <= 2; ++dx) {
                    const int distance = std::abs(dx) + std::abs(dz);
                    const int x = localX + dx;
                    const int z = localZ + dz;
                    if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize)
                        continue;
                    if (distance <= 2 && !(dx == 0 && dz == 0) &&
                        chunk.get(x, y, z) == Block::Air) {
                        chunk.set(x, y, z, Block::Leaves);
                    }
                    if (distance <= 1 && chunk.get(x, y + 1, z) == Block::Air) {
                        chunk.set(x, y + 1, z, Block::Leaves);
                    }
                }
            }
        }
    }
}

void placeJungleMelons(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome) || column.top != Block::Grass)
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            if (std::abs(worldX - SpawnX) <= 4 && std::abs(worldZ - SpawnZ) <= 4)
                continue;
            const float chance = column.biome == BiomeType::SparseJungle ? 0.001f : 0.0025f;
            if (coordinateRandom(seed, worldX, worldZ, JungleMelonSalt) >= chance)
                continue;
            const int y = column.height + 1;
            if (y < ChunkHeight && chunk.get(localX, y, localZ) == Block::Air) {
                chunk.set(localX, y, localZ, Block::Melon);
            }
        }
    }
}

void placeJungleVines(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome))
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int top = std::min(ChunkHeight - 2, column.height + 40);
            for (int y = column.height + 3; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::JungleLeaves ||
                    chunk.get(localX, y - 1, localZ) != Block::Air) {
                    continue;
                }
                if (coordinateRandom(seed, worldX, worldZ + y * 4099, JungleVineSalt) >= 0.15f) {
                    continue;
                }
                const int length =
                    1 + static_cast<int>(
                            coordinateRandom(seed, worldX + y * 17, worldZ, JungleVineLengthSalt) *
                            4.0f);
                for (int step = 0; step < length; ++step) {
                    const int vineY = y - 1 - step;
                    if (vineY <= 0 || chunk.get(localX, vineY, localZ) != Block::Air)
                        break;
                    chunk.set(localX, vineY, localZ, Block::Vine);
                }
            }
        }
    }
}

// COCOA_V1_GEN: cocoa pods on the trunks of jungle trees. A pass after the trees, like the vines:
// it looks for jungle logs with air at their side, so it works for every jungle tree shape.
constexpr std::uint64_t JungleCocoaSalt = 4711;

void placeJungleCocoa(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    static const int podDirX[4] = {0, 1, 0, -1};
    static const int podDirZ[4] = {-1, 0, 1, 0};
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (!isJungleLike(column.biome))
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int top = std::min(ChunkHeight - 2, column.height + 40);
            // from 2 blocks above the ground: the one-block jungle bushes are left alone
            for (int y = column.height + 2; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::JungleLog)
                    continue;
                for (int facing = 0; facing < 4; ++facing) {
                    const int x = localX + podDirX[facing];
                    const int z = localZ + podDirZ[facing];
                    if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize)
                        continue;
                    if (chunk.get(x, y, z) != Block::Air)
                        continue;
                    if (coordinateRandom(seed, worldX * 4 + facing, worldZ + y * 4099,
                                         JungleCocoaSalt) >= 0.03f) {
                        continue;
                    }
                    const int stage = std::min(
                        2, static_cast<int>(coordinateRandom(seed, worldX + y * 31,
                                                             worldZ * 4 + facing,
                                                             JungleCocoaSalt + 1) *
                                            3.0f));
                    chunk.set(x, y, z, cocoaBlock(stage, facing));
                }
            }
        }
    }
}

// SWAMP_DECOR: lily pads replace the top water cell of swamp ponds (like Minecraft they
// grow in clusters), and vines hang under the leaves of swamp trees.
constexpr std::uint64_t SwampLilySalt = 242;
constexpr std::uint64_t SwampVineSalt = 243;
constexpr std::uint64_t SwampVineLengthSalt = 244;

void placeSwampLilyPads(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                        std::uint32_t generatorVersion) {
    if (SeaY < 1 || SeaY + 1 >= ChunkHeight)
        return;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            if (grid.at(localX, localZ).biome != BiomeType::Swamp &&
                grid.at(localX, localZ).biome != BiomeType::MangroveSwamp)
                continue;
            if (chunk.get(localX, SeaY, localZ) != Block::Water ||
                chunk.get(localX, SeaY + 1, localZ) != Block::Air) {
                continue;
            }
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const float patch =
                smoothStep(-0.10f, 0.40f,
                           perlin2(fieldSeed(seed, SwampLilySalt), worldX / 9.0f, worldZ / 9.0f));
            const bool mangroveBiome = grid.at(localX, localZ).biome == BiomeType::MangroveSwamp;
            const float lilyChance = mangroveBiome ? 0.015f + 0.10f * patch
                                     : generatorVersion >= WorldSave::SwampExpansionGeneratorVersion
                                         ? 0.08f + 0.42f * patch
                                         : 0.04f + 0.32f * patch;
            if (coordinateRandom(seed, worldX, worldZ, SwampLilySalt) < lilyChance) {
                chunk.set(localX, SeaY, localZ, Block::LilyPad);
            }
        }
    }
}

void placeSwampVines(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::Swamp)
                continue; // mangrove crowns use propagules, not swamp vines
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int top = std::min(ChunkHeight - 2, column.height + 24);
            for (int y = column.height + 2; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::Leaves ||
                    chunk.get(localX, y - 1, localZ) != Block::Air) {
                    continue;
                }
                if (coordinateRandom(seed, worldX, worldZ + y * 4099, SwampVineSalt) >= 0.20f) {
                    continue;
                }
                const int length =
                    1 + static_cast<int>(
                            coordinateRandom(seed, worldX + y * 17, worldZ, SwampVineLengthSalt) *
                            3.0f);
                for (int step = 0; step < length; ++step) {
                    const int vineY = y - 1 - step;
                    if (vineY <= 0 || chunk.get(localX, vineY, localZ) != Block::Air)
                        break;
                    chunk.set(localX, vineY, localZ, Block::Vine);
                }
            }
        }
    }
}

void placeMangroveSeagrass(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    if (SeaY < 2)
        return;
    constexpr std::uint64_t MangroveGrassSalt = 269;
    for (int z = 0; z < ChunkSize; ++z) {
        for (int x = 0; x < ChunkSize; ++x) {
            if (grid.at(x, z).biome != BiomeType::MangroveSwamp)
                continue;
            int bed = SeaY - 1;
            while (bed > 0 && chunk.get(x, bed, z) == Block::Air)
                --bed;
            if (chunk.get(x, bed + 1, z) != Block::Water)
                continue;
            const int depth = SeaY - bed;
            if (depth < 1 || depth > 4)
                continue;
            const int wx = chunk.x * ChunkSize + x;
            const int wz = chunk.z * ChunkSize + z;
            const float patch = smoothStep(
                -0.15f, 0.35f, fbm2(fieldSeed(seed, MangroveGrassSalt), wx / 12.0f, wz / 12.0f));
            const float chance = 0.18f + 0.42f * patch;
            if (coordinateRandom(seed, wx, wz, MangroveGrassSalt + 1) >= chance)
                continue;
            if (bed + 2 <= SeaY && chunk.get(x, bed + 2, z) == Block::Water &&
                coordinateRandom(seed, wx, wz, MangroveGrassSalt + 2) < 0.22f) {
                chunk.set(x, bed + 1, z, Block::TallSeagrass);
                chunk.set(x, bed + 2, z, Block::TallSeagrassTop);
            } else {
                chunk.set(x, bed + 1, z, Block::Seagrass);
            }
        }
    }
}

} // namespace

namespace {

constexpr std::uint64_t ClaySalt = 120;
constexpr std::uint64_t KelpSalt = 121;
constexpr std::uint64_t KelpHeightSalt = 122;
constexpr std::uint64_t ReefSalt = 123;
constexpr std::uint64_t ReefTypeSalt = 124;
constexpr std::uint64_t ReefDetailSalt = 125;
constexpr std::uint64_t PickleSalt = 126;

// SEA_FLOOR: the ocean has no biome of its own, so the climate of the column decides.
bool isWarmSea(BiomeType biome) {
    return biome == BiomeType::Desert || biome == BiomeType::Jungle ||
           biome == BiomeType::SparseJungle || biome == BiomeType::BambooJungle ||
           biome == BiomeType::Savanna || biome == BiomeType::WindsweptSavanna ||
           biome == BiomeType::SavannaPlateau || biome == BiomeType::Badlands ||
           biome == BiomeType::ErodedBadlands    // ERODED_BADLANDS
           || biome == BiomeType::WoodedBadlands // WOODED_BADLANDS
           || biome == BiomeType::WarmOcean;     // SWAMP_DECOR
}

// SEA_FLOOR: clay in shallow beds, kelp forests in cool seas, coral reefs and sea pickles in
// warm seas. Runs before the seagrass pass, which then fills the free sand with seagrass.
void placeSeaFloor(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    constexpr Block CoralBlocks[5] = {Block::TubeCoralBlock, Block::BrainCoralBlock,
                                      Block::BubbleCoralBlock, Block::FireCoralBlock,
                                      Block::HornCoralBlock};
    constexpr Block Corals[5] = {Block::TubeCoral, Block::BrainCoral, Block::BubbleCoral,
                                 Block::FireCoral, Block::HornCoral};
    constexpr Block Fans[5] = {Block::TubeCoralFan, Block::BrainCoralFan, Block::BubbleCoralFan,
                               Block::FireCoralFan, Block::HornCoralFan};
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            const int bed = column.height;
            if (bed + 2 > SeaY)
                continue;
            Block ground = chunk.get(localX, bed, localZ);
            if (ground != Block::Sand && ground != Block::Gravel && ground != Block::Dirt) {
                continue;
            }
            if (chunk.get(localX, bed + 1, localZ) != Block::Water)
                continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            const int depth = SeaY - bed; // water cells above the bed

            // Clay: patches on shallow lake, river and sea beds.
            if (depth <= 6) {
                const float clay = perlin2(fieldSeed(seed, ClaySalt), worldX / 6.0f, worldZ / 6.0f);
                const float clayThreshold =
                    column.biome == BiomeType::MangroveSwamp ? 0.58f : 0.42f;
                if (clay > clayThreshold) {
                    chunk.set(localX, bed, localZ, Block::Clay);
                    ground = Block::Clay;
                    const Block below = chunk.get(localX, bed - 1, localZ);
                    if (clay > 0.60f &&
                        (below == Block::Sand || below == Block::Gravel || below == Block::Dirt)) {
                        chunk.set(localX, bed - 1, localZ, Block::Clay);
                    }
                    continue;
                }
            }

            if (!isWarmSea(column.biome)) {
                // Kelp forests: columns of 2 .. 10 blocks that stop below the surface.
                if (depth < 4)
                    continue;
                const float patch = smoothStep(
                    0.0f, 0.5f, perlin2(fieldSeed(seed, KelpSalt), worldX / 14.0f, worldZ / 14.0f));
                if (coordinateRandom(seed, worldX, worldZ, KelpSalt) >= 0.02f + 0.30f * patch) {
                    continue;
                }
                const int most = std::min(depth - 1, 10);
                const int height =
                    2 + static_cast<int>(coordinateRandom(seed, worldX, worldZ, KelpHeightSalt) *
                                         static_cast<float>(most - 1));
                for (int i = 1; i <= height; ++i) {
                    if (chunk.get(localX, bed + i, localZ) != Block::Water)
                        break;
                    chunk.set(localX, bed + i, localZ,
                              i == height ? Block::Kelp : Block::KelpPlant);
                }
                continue;
            }

            // Warm sea: coral reefs, with a few lone sea pickles outside them.
            const float reef = perlin2(fieldSeed(seed, ReefSalt), worldX / 10.0f, worldZ / 10.0f);
            if (depth >= 3 && reef > 0.30f) {
                const float typeNoise =
                    perlin2(fieldSeed(seed, ReefTypeSalt), worldX / 5.0f, worldZ / 5.0f);
                int type =
                    static_cast<int>(std::clamp((typeNoise * 0.5f + 0.5f) * 5.0f, 0.0f, 4.999f));
                if (coordinateRandom(seed, worldX, worldZ, ReefTypeSalt) < 0.25f) {
                    type = static_cast<int>(coordinateRandom(seed, worldX, worldZ, ReefDetailSalt) *
                                            5.0f) %
                           5;
                }
                chunk.set(localX, bed, localZ, CoralBlocks[type]);
                int top = bed;
                if (reef > 0.50f && depth >= 4 &&
                    coordinateRandom(seed, worldX, worldZ, ReefDetailSalt + 1) < 0.45f) {
                    chunk.set(localX, bed + 1, localZ, CoralBlocks[type]);
                    top = bed + 1;
                    if (reef > 0.65f && depth >= 5 &&
                        coordinateRandom(seed, worldX, worldZ, ReefDetailSalt + 2) < 0.35f) {
                        chunk.set(localX, bed + 2, localZ, CoralBlocks[type]);
                        top = bed + 2;
                    }
                }
                if (top + 1 <= SeaY && chunk.get(localX, top + 1, localZ) == Block::Water) {
                    const float pick = coordinateRandom(seed, worldX, worldZ, ReefSalt);
                    if (pick < 0.45f)
                        chunk.set(localX, top + 1, localZ, Corals[type]);
                    else if (pick < 0.70f)
                        chunk.set(localX, top + 1, localZ, Fans[type]);
                    else if (pick < 0.78f)
                        chunk.set(localX, top + 1, localZ, Block::SeaPickle);
                }
            } else if (depth >= 2 && coordinateRandom(seed, worldX, worldZ, PickleSalt) < 0.012f) {
                chunk.set(localX, bed + 1, localZ, Block::SeaPickle);
            }
        }
    }
}

} // namespace

// ----- LUSH_TELEPORT -------------------------------------------------------------------
// The same three tests as collectLushChambers (keep them in step): the lush chamber of a
// grand-cave region, if the region has one.
static bool lushChamberInRegion(std::uint64_t seed, int regionX, int regionZ,
                                std::uint32_t generatorVersion, GrandCave& cave) {
    if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U)
        return false;
    if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU) <
        dripstoneTuning().chamberShareByte) {
        return false; // a dripstone chamber
    }
    if ((seededHash(fieldSeed(seed, 300), regionX, 3, regionZ) & 0xffU) >=
        LushCave::tuning(generatorVersion).chamberKeepByte) {
        return false;
    }
    cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
    return cave.valid;
}

// The nearest lush chamber that is at least `minDistance` blocks away and not near a place in
// `visited`. (outX, outZ) is the middle of the chamber and outY the height of its floor there.
// Worlds made before lush caves existed have none, so this returns false for them.
bool World::findNearestLushCave(int fromX, int fromZ, int minDistance, int searchRadius,
                                const std::vector<std::pair<int, int>>& visited, int& outX,
                                int& outY, int& outZ) const {
    if (worldGeneratorVersion < WorldSave::LushCavesGeneratorVersion)
        return false;
    const DripstoneTuningScope tuningScope(worldGeneratorVersion);
    const int originRegionX = floorDiv(fromX, GrandRegion);
    const int originRegionZ = floorDiv(fromZ, GrandRegion);
    const int maxRing = searchRadius / GrandRegion + 1;
    bool found = false;
    double bestDistance = 1.0e30;
    for (int ring = 0; ring <= maxRing; ++ring) {
        if (found && static_cast<double>((ring - 1) * GrandRegion) > bestDistance)
            break;
        for (int regionZ = originRegionZ - ring; regionZ <= originRegionZ + ring; ++regionZ) {
            for (int regionX = originRegionX - ring; regionX <= originRegionX + ring; ++regionX) {
                if (std::max(std::abs(regionX - originRegionX),
                             std::abs(regionZ - originRegionZ)) != ring) {
                    continue;
                }
                GrandCave cave;
                if (!lushChamberInRegion(worldSeed, regionX, regionZ, worldGeneratorVersion,
                                         cave)) {
                    continue;
                }
                const int centerX = static_cast<int>(std::lround(cave.cx));
                const int centerZ = static_cast<int>(std::lround(cave.cz));
                const double dx = static_cast<double>(centerX - fromX);
                const double dz = static_cast<double>(centerZ - fromZ);
                const double distance = std::sqrt(dx * dx + dz * dz);
                if (distance < static_cast<double>(minDistance) ||
                    distance > static_cast<double>(searchRadius)) {
                    continue;
                }
                bool seen = false;
                for (const std::pair<int, int>& old : visited) {
                    const int ox = centerX - old.first;
                    const int oz = centerZ - old.second;
                    if (ox * ox + oz * oz < 64 * 64) {
                        seen = true;
                        break;
                    }
                }
                if (seen || distance >= bestDistance)
                    continue;
                bestDistance = distance;
                outX = centerX;
                outZ = centerZ;
                outY = static_cast<int>(std::floor(cave.cy - cave.ry));
                found = true;
            }
        }
    }
    return found;
}

// STRUCTURES_V1: desert wells and pillager outposts. The blocks come from src/StructureData.cpp
// (made by tools/convert_structures.py). Every structure has one site per grid cell; the site is
// found again from the seed in every chunk it reaches, so it needs no neighbour chunk.
namespace {

const structures::Kind* lookupStructure(const char* name) { // VILLAGE_V1
    if (std::strcmp(name, "desert_temple") == 0) // DESERT_TEMPLE
        return structures::desertTempleKind();
    if (std::strcmp(name, "buried_treasure") == 0) // BURIED_TREASURE
        return structures::buriedTreasureKind();
    if (std::strcmp(name, "swamp_hut") == 0) // SWAMP_HUT
        return structures::swampHutKind();
    return std::strcmp(name, "village") == 0 ? village::kind() : structures::findKind(name);
}
// where the structure stands
enum class StructureGround { Land, Beach, SeaFloor, Swamp };

struct StructureRule {
    const char* kind;
    std::uint64_t salt; // hashing salt (also +1, +2)
    int cellSize;       // one site per cell of cellSize x cellSize blocks
    int margin;         // the site stays this far from the border of its cell
    float chance;       // chance that a cell has a site
    int spawnDistance;  // no site this close to the spawn
    int maxSpread;      // highest minus lowest ground under the footprint
    int reach;          // how far (blocks) from the site centre a structure may reach
    std::uint32_t since{WorldSave::StructuresGeneratorVersion}; // first generator with it
    StructureGround ground{StructureGround::Land};
    std::uint32_t until{UINT32_MAX}; // VILLAGE_SPACING: last generator with this rule
    bool javaSpread{false};          // VILLAGE_SPACING: cells are Java's regions
};

bool ruleActive(const StructureRule& rule, std::uint32_t generatorVersion) {
    return generatorVersion >= rule.since && generatorVersion <= rule.until;
}

constexpr StructureRule StructureRules[] = {
    {"desert_temple", 7201, 384, 32, 0.8f, 96, 6, 24,
     WorldSave::MoreStructuresGeneratorVersion}, // DESERT_TEMPLE
    {"buried_treasure", 7301, 192, 16, 0.9f, 48, 4, 8,
     WorldSave::MoreStructuresGeneratorVersion, StructureGround::Beach}, // BURIED_TREASURE
    {"swamp_hut", 7101, 384, 32, 0.8f, 48, 8, 16, WorldSave::MoreStructuresGeneratorVersion,
     StructureGround::Swamp}, // SWAMP_HUT
    {"desert_well", 6101, 64, 12, 0.14f, 48, 2, 12},
    {"pillager_outpost", 6201, 512, 48, 0.5f, 160, 7, 48}, // OUTPOSTS_WIKI: one per 512 x 512, 50%
    {"village", 6301, 384, 64, 0.7f, 96, 8, 48, WorldSave::StructuresGeneratorVersion,
     StructureGround::Land, WorldSave::MoreStructuresGeneratorVersion}, // VILLAGE_V1
    {"village", 6301, placement::VillageSpacing * ChunkSize, 0, 1.0f, 0, 8, 96,
     WorldSave::VillageSpacingGeneratorVersion, StructureGround::Land, UINT32_MAX, true},
    {"igloo", 6701, 384, 32, 0.6f, 48, 3, 16, WorldSave::MoreStructuresGeneratorVersion},
    {"ruined_portal", 6401, 320, 32, 0.6f, 48, 4, 20, WorldSave::MoreStructuresGeneratorVersion},
    {"shipwreck", 6501, 256, 32, 0.6f, 48, 6, 24, WorldSave::MoreStructuresGeneratorVersion,
     StructureGround::SeaFloor},
    {"shipwreck_beached", 6601, 192, 24, 1.0f, 48, 4, 24, WorldSave::MoreStructuresGeneratorVersion,
     StructureGround::Beach},
};

bool isMountainBiome(BiomeType biome) { // OUTPOSTS_WIKI
    return biome == BiomeType::Grove || biome == BiomeType::SnowySlopes ||
           biome == BiomeType::JaggedPeaks || biome == BiomeType::FrozenPeaks ||
           biome == BiomeType::StonyPeaks;
}

bool structureBiomeAllowed(const char* kind, BiomeType biome) {
    if (std::strcmp(kind, "desert_temple") == 0) // DESERT_TEMPLE
        return biome == BiomeType::Desert;
    if (std::strcmp(kind, "buried_treasure") == 0) // BURIED_TREASURE
        return biome == BiomeType::Beach;
    if (std::strcmp(kind, "desert_well") == 0)
        return biome == BiomeType::Desert;
    if (std::strcmp(kind, "village") == 0) // VILLAGE_V1
        return biome == BiomeType::Plains || biome == BiomeType::Meadow ||
               biome == BiomeType::Savanna || biome == BiomeType::Desert ||
               biome == BiomeType::Taiga || biome == BiomeType::SnowyPlains;
    if (std::strcmp(kind, "igloo") == 0)
        return biome == BiomeType::SnowyPlains || biome == BiomeType::SnowyTaiga ||
               biome == BiomeType::SnowySlopes;
    if (std::strcmp(kind, "ruined_portal") == 0)
        return true; // any dry land
    if (std::strcmp(kind, "shipwreck_beached") == 0)
        return biome == BiomeType::Beach || biome == BiomeType::SnowyBeach;
    if (std::strcmp(kind, "shipwreck") == 0)
        return biome == BiomeType::Ocean || biome == BiomeType::ColdOcean ||
               biome == BiomeType::LukewarmOcean || biome == BiomeType::WarmOcean ||
               biome == BiomeType::DeepOcean || biome == BiomeType::DeepColdOcean ||
               biome == BiomeType::DeepLukewarmOcean || biome == BiomeType::FrozenOcean ||
               biome == BiomeType::DeepFrozenOcean;
    switch (biome) { // pillager outpost: the Java Edition list of the wiki (OUTPOSTS_WIKI)
    case BiomeType::Plains:
    case BiomeType::Desert:
    case BiomeType::Savanna:
    case BiomeType::SnowyPlains:
    case BiomeType::Taiga:
    case BiomeType::Meadow:
    case BiomeType::CherryGrove:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
    case BiomeType::JaggedPeaks:
    case BiomeType::FrozenPeaks:
    case BiomeType::StonyPeaks:
        return true;
    default:
        return false;
    }
}

struct StructureSite {
    const structures::Variant* variant{nullptr};
    int turn{0};
    int minX{0};
    int minZ{0};
    int y0{0};
    int anchorX{0}; // OUTPOSTS_WIKI: the middle of the watchtower, at its top floor (the chest)
    int anchorY{0};
    int anchorZ{0};
    bool fillBelow{true}; // land only: carry the lowest blocks down to the ground
    std::uint64_t seed{0}; // VILLAGE_TERRAIN
    std::uint32_t generatorVersion{0};
    int centerHeight{0};
};

const structures::Kind* villageStyle(BiomeType biome, const structures::Kind& fallback) {
    const char* name = biome == BiomeType::Desert ? "village_desert"
                       : biome == BiomeType::Savanna ? "village_savanna"
                       : biome == BiomeType::SnowyPlains ? "village_snowy"
                       : biome == BiomeType::Taiga ? "village_taiga"
                                                   : "village_plains";
    const structures::Kind* data = structures::villageDataKind(name);
    return data != nullptr ? data : &fallback;
}

bool findStructureSite(std::uint64_t seed, std::uint32_t generatorVersion, const StructureRule& rule,
                       const structures::Kind& kind, int cellX, int cellZ, StructureSite& site) {
    if (!ruleActive(rule, generatorVersion))
        return false;
    const std::uint64_t base = fieldSeed(seed, rule.salt);
    const std::uint32_t h = seededHash(base, cellX, 0, cellZ);
    if (static_cast<float>(h & 0xFFFFU) / 65536.0f >= rule.chance)
        return false;
    const std::uint32_t hx = seededHash(base + 1, cellX, 1, cellZ);
    const std::uint32_t hz = seededHash(base + 2, cellX, 2, cellZ);
    const int span = rule.cellSize - 2 * rule.margin;
    int centerX = cellX * rule.cellSize + rule.margin + static_cast<int>(hx % static_cast<std::uint32_t>(span));
    int centerZ = cellZ * rule.cellSize + rule.margin + static_cast<int>(hz % static_cast<std::uint32_t>(span));
    if (rule.javaSpread) { // VILLAGE_SPACING: the position /locate shows in Java
        const placement::ChunkPos chunk = placement::randomSpreadChunk(
            seed, cellX, cellZ, placement::VillageSpacing, placement::VillageSeparation,
            placement::VillageSalt);
        centerX = chunk.x * ChunkSize;
        centerZ = chunk.z * ChunkSize;
    }
    const int turn = static_cast<int>((h >> 16U) & 3U);
    const structures::Kind* style = &kind;
    if (std::strcmp(rule.kind, "village") == 0) // VILLAGE_V1: the style follows the biome
        style = villageStyle(sampleColumn(seed, centerX, centerZ, generatorVersion).biome, kind);
    const structures::Variant& variant =
        style->variants[(h >> 18U) % static_cast<std::uint32_t>(style->variantCount)];
    if (std::abs(centerX - SpawnX) < rule.spawnDistance && std::abs(centerZ - SpawnZ) < rule.spawnDistance)
        return false;

    const int width = structures::footprintWidth(variant, turn);
    const int depth = structures::footprintDepth(variant, turn);
    const int minX = centerX - width / 2;
    const int minZ = centerZ - depth / 2;
    // The ground under the structure: five samples in its middle (STRUCTURES_V1_1: a big outpost
    // has feature plates far out, so the corners of its box say little about the ground).
    const int limit = rule.javaSpread ? 12 : 1 << 20; // VILLAGE_JIGSAW
    const int quarterX = std::clamp(width / 4, 1, limit);
    const int quarterZ = std::clamp(depth / 4, 1, limit);
    const int sampleX[5] = {centerX - quarterX, centerX + quarterX, centerX - quarterX,
                            centerX + quarterX, centerX};
    const int sampleZ[5] = {centerZ - quarterZ, centerZ - quarterZ, centerZ + quarterZ,
                            centerZ + quarterZ, centerZ};
    int lowest = 1 << 20;
    int highest = -(1 << 20);
    int centerHeight = 0;
    BiomeType centerBiome = BiomeType::Plains;
    for (int i = 0; i < 5; ++i) {
        const Column column = sampleColumn(seed, sampleX[i], sampleZ[i], generatorVersion);
        bool suitable = false;
        if (rule.ground == StructureGround::Land) {
            suitable = structureBiomeAllowed(rule.kind, column.biome) && column.river < 0.05f &&
                       // the two first rules keep their old test so that version 76 worlds do not change
                       column.height >
                           (rule.since >= WorldSave::MoreStructuresGeneratorVersion ? SeaY
                                                                                    : SeaLevel + 1);
        } else if (rule.ground == StructureGround::Swamp) { // SWAMP_HUT: may stand in water
            suitable = column.biome == BiomeType::Swamp && column.height >= SeaY - 5;
        } else if (rule.ground == StructureGround::SeaFloor) {
            suitable = structureBiomeAllowed(rule.kind, column.biome) &&
                       column.height <= SeaY - 6;
        } else { // a beach is narrow: only the middle has to be in the beach biome
            suitable = (i != 4 || structureBiomeAllowed(rule.kind, column.biome)) &&
                       column.height >= SeaY - 1 && column.height <= SeaY + 3;
        }
        if (!suitable)
            return false;
        lowest = std::min(lowest, column.height);
        highest = std::max(highest, column.height);
        if (i == 4) {
            centerHeight = column.height;
            centerBiome = column.biome;
        }
    }
    // OUTPOSTS_WIKI: the peaks are steep, so twice the height difference is accepted there
    if (highest - lowest > rule.maxSpread * (isMountainBiome(centerBiome) ? 2 : 1))
        return false;

    site.variant = &variant;
    site.seed = seed; // VILLAGE_TERRAIN
    site.generatorVersion = generatorVersion;
    site.centerHeight = centerHeight;
    site.fillBelow = rule.ground == StructureGround::Land;
    site.turn = turn;
    site.minX = minX;
    site.minZ = minZ;
    if (rule.ground == StructureGround::Swamp) // SWAMP_HUT: the floor stays above the water
        site.centerHeight = std::max(centerHeight, static_cast<int>(SeaY));
    site.y0 = site.centerHeight + 1 - variant.embed;
    int turnedAnchorX = 0; // OUTPOSTS_WIKI: where the watchtower stands after the turn
    int turnedAnchorZ = 0;
    structures::toTurned(variant, turn, variant.anchorX, variant.anchorZ, turnedAnchorX, turnedAnchorZ);
    site.anchorX = minX + turnedAnchorX;
    site.anchorZ = minZ + turnedAnchorZ;
    site.anchorY = site.y0 + variant.anchorY;
    return site.y0 >= 1 && site.y0 + variant.sizeY < ChunkHeight;
}

// VILLAGE_BEARD: for every column in and around a variant, the nearest column that has blocks.
constexpr int BeardRadius = 12;

struct BeardMap {
    int width = 0;
    std::vector<int> nearX, nearZ;
    std::vector<unsigned char> distance; // above BeardRadius: too far to matter
};

const BeardMap& beardMap(const structures::Variant& v) {
    static std::mutex mutex; // chunk workers share the maps
    static std::map<const structures::Variant*, BeardMap> maps;
    const std::lock_guard<std::mutex> lock(mutex);
    BeardMap& map = maps[&v];
    if (map.width != 0)
        return map;
    map.width = v.sizeX + 2 * BeardRadius;
    const int depth = v.sizeZ + 2 * BeardRadius;
    const std::size_t cells = static_cast<std::size_t>(map.width) * static_cast<std::size_t>(depth);
    map.nearX.assign(cells, 0);
    map.nearZ.assign(cells, 0);
    map.distance.assign(cells, 255);
    std::vector<std::pair<int, int>> queue; // padded coordinates
    for (int z = 0; z < v.sizeZ; ++z)
        for (int x = 0; x < v.sizeX; ++x)
            for (int y = 0; y < v.sizeY; ++y) {
                const Block block = structures::blockAt(v, 0, x, y, z);
                if (block == structures::IgnoreBlock || block == Block::Air)
                    continue;
                const int i = (z + BeardRadius) * map.width + x + BeardRadius;
                map.distance[i] = 0;
                map.nearX[i] = x;
                map.nearZ[i] = z;
                queue.emplace_back(x + BeardRadius, z + BeardRadius);
                break;
            }
    for (std::size_t head = 0; head < queue.size(); ++head) {
        const auto [x, z] = queue[head];
        const int from = z * map.width + x;
        if (map.distance[from] >= BeardRadius)
            continue;
        for (int dz = -1; dz <= 1; ++dz)
            for (int dx = -1; dx <= 1; ++dx) {
                const int nx = x + dx, nz = z + dz;
                if (nx < 0 || nz < 0 || nx >= map.width || nz >= depth)
                    continue;
                const int to = nz * map.width + nx;
                if (map.distance[to] != 255)
                    continue;
                map.distance[to] = static_cast<unsigned char>(map.distance[from] + 1);
                map.nearX[to] = map.nearX[from];
                map.nearZ[to] = map.nearZ[from];
                queue.emplace_back(nx, nz);
            }
    }
    return map;
}

// Runs before the village is stamped. The ground may differ by one block per block of distance.
void levelVillageGround(Chunk& chunk, const ColumnGrid& grid, const StructureSite& site) {
    const structures::Variant& v = *site.variant;
    const BeardMap& map = beardMap(v);
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            int cellX = 0;
            int cellZ = 0;
            structures::toLocal(v, site.turn, chunk.x * ChunkSize + localX - site.minX,
                                chunk.z * ChunkSize + localZ - site.minZ, cellX, cellZ);
            const int px = cellX + BeardRadius;
            const int pz = cellZ + BeardRadius;
            if (px < 0 || pz < 0 || px >= map.width || pz >= v.sizeZ + 2 * BeardRadius)
                continue;
            const int i = pz * map.width + px;
            const int distance = map.distance[i];
            const int ground = grid.at(localX, localZ).height;
            if (distance > BeardRadius || ground < SeaY) // rivers and lakes stay
                continue;
            int anchorX = map.nearX[i];
            int anchorZ = map.nearZ[i];
            if (!structures::villageGroundAnchor(v, map.nearX[i], map.nearZ[i], anchorX, anchorZ))
                return; // not a village from the .nbt files
            int turnedX = 0;
            int turnedZ = 0;
            structures::toTurned(v, site.turn, anchorX, anchorZ, turnedX, turnedZ);
            const int surface = sampleColumn(site.seed, site.minX + turnedX, site.minZ + turnedZ,
                                             site.generatorVersion).height;
            const int target = site.centerHeight +
                               std::clamp(std::max(surface, SeaY) - site.centerHeight, -10, 10);
            const int level = std::clamp(ground, target - distance, target + distance);
            if (ground < 2 || ground >= ChunkHeight || level < 1 || level >= ChunkHeight)
                continue;
            const Block top = chunk.get(localX, ground, localZ);
            const Block under = chunk.get(localX, ground - 1, localZ);
            // Plants and trees go; the columns the village stands on are cleared high up.
            const int clearTo = std::min(ChunkHeight - 1, std::max(ground, level) + 24);
            for (int y = level + 1; y <= clearTo; ++y)
                chunk.set(localX, y, localZ, Block::Air);
            if (distance <= 1) { // VILLAGE_FOUNDATION: down to the first solid block
                for (int y = std::min(level, ground) - 1; y >= std::max(1, level - 24); --y) {
                    const Block here = chunk.get(localX, y, localZ);
                    if (here != Block::Air && here != Block::Water)
                        break;
                    chunk.set(localX, y, localZ, under == Block::Air ? Block::Dirt : under);
                }
            }
            if (level != ground) {
                for (int y = ground; y < level; ++y)
                    chunk.set(localX, y, localZ, under);
                chunk.set(localX, level, localZ, top);
            }
        }
    }
}

void stampStructure(Chunk& chunk, const ColumnGrid& grid, const StructureSite& site) {
    const structures::Variant& v = *site.variant;
    const int chunkMinX = chunk.x * ChunkSize;
    const int chunkMinZ = chunk.z * ChunkSize;
    const int width = structures::footprintWidth(v, site.turn);
    const int depth = structures::footprintDepth(v, site.turn);
    const int fromX = std::max(site.minX, chunkMinX);
    const int toX = std::min(site.minX + width, chunkMinX + ChunkSize);
    const int fromZ = std::max(site.minZ, chunkMinZ);
    const int toZ = std::min(site.minZ + depth, chunkMinZ + ChunkSize);
    for (int worldZ = fromZ; worldZ < toZ; ++worldZ) {
        for (int worldX = fromX; worldX < toX; ++worldX) {
            int localCellX = 0;
            int localCellZ = 0;
            structures::toLocal(v, site.turn, worldX - site.minX, worldZ - site.minZ, localCellX, localCellZ);
            const int localX = worldX - chunkMinX;
            const int localZ = worldZ - chunkMinZ;
            // VILLAGE_TERRAIN: how far this column moves up or down with the ground
            int shift = 0;
            int anchorX = 0;
            int anchorZ = 0;
            const bool villageColumn = // VILLAGE_EAVES
                structures::villageGroundAnchor(v, localCellX, localCellZ, anchorX, anchorZ);
            if (villageColumn) {
                int turnedX = 0;
                int turnedZ = 0;
                structures::toTurned(v, site.turn, anchorX, anchorZ, turnedX, turnedZ);
                const int surface = sampleColumn(site.seed, site.minX + turnedX, site.minZ + turnedZ,
                                                 site.generatorVersion).height;
                shift = std::clamp(std::max(surface, SeaY) - site.centerHeight, -10, 10);
            }
            int bottomLayer = -1;
            Block bottom = Block::Air;
            for (int layer = 0; layer < v.sizeY; ++layer) {
                const Block block = structures::blockAt(v, site.turn, localCellX, layer, localCellZ);
                if (block == structures::IgnoreBlock)
                    continue;
                if (block == Block::Air && villageColumn && layer < v.embed) // VILLAGE_FOUNDATION
                    continue;
                if (bottomLayer < 0 && block != Block::Air && block != Block::Water) {
                    bottomLayer = layer;
                    bottom = block;
                }
                const int y = site.y0 + shift + layer;
                if (y >= 1 && y < ChunkHeight)
                    chunk.set(localX, y, localZ, // VILLAGE_BRIDGE
                              villageColumn && block == Block::DirtPath &&
                                      grid.at(localX, localZ).height < SeaY
                                  ? Block::OakPlanks
                                  : block);
            }
            // SWAMP_HUT: only the stilts go down to the bottom of the water
            if (!site.fillBelow && bottomLayer == 0 && bottom == Block::Wood) {
                for (int y = std::max(1, grid.at(localX, localZ).height + 1); y < site.y0; ++y)
                    chunk.set(localX, y, localZ, bottom);
            }
            // Ground lower than the structure: its lowest block goes down to the terrain.
            // A village floor is at most one block above the ground layer (embed - 1); anything
            // that starts higher (eaves, lantern arms) hangs free.
            if (site.fillBelow && bottomLayer >= 0 && (!villageColumn || bottomLayer <= v.embed)) {
                const int top = site.y0 + shift + bottomLayer - 1;
                const int ground = grid.at(localX, localZ).height;
                const Block fill = shapedBaseBlock(bottom);
                for (int y = std::max(ground + 1, top - 24); y <= top; ++y) {
                    if (y >= 1 && y < ChunkHeight)
                        chunk.set(localX, y, localZ, fill);
                }
            }
        }
    }
}

void placeStructures(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    const int chunkMinX = chunk.x * ChunkSize;
    const int chunkMinZ = chunk.z * ChunkSize;
    for (const StructureRule& rule : StructureRules) {
        const structures::Kind* kind = lookupStructure(rule.kind);
        if (kind == nullptr || kind->variantCount <= 0)
            continue;
        const int firstCellX = floorDiv(chunkMinX - rule.reach, rule.cellSize);
        const int lastCellX = floorDiv(chunkMinX + ChunkSize + rule.reach, rule.cellSize);
        const int firstCellZ = floorDiv(chunkMinZ - rule.reach, rule.cellSize);
        const int lastCellZ = floorDiv(chunkMinZ + ChunkSize + rule.reach, rule.cellSize);
        for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
            for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
                StructureSite site;
                if (findStructureSite(seed, generatorVersion, rule, *kind, cellX, cellZ, site)) {
                    if (rule.javaSpread) // VILLAGE_BEARD: older worlds keep their terrain
                        levelVillageGround(chunk, grid, site);
                    stampStructure(chunk, grid, site);
                }
            }
        }
    }
}

} // namespace

// STRUCTURE_TELEPORT: the nearest site of a structure, looked for ring by ring around `from`.
bool World::findNearestStructure(const char* kindName, int fromX, int fromZ, int minDistance,
                                 int searchRadius, const std::vector<std::pair<int, int>>& visited,
                                 int& outX, int& outY, int& outZ) const {
    if (worldGeneratorVersion < WorldSave::StructuresGeneratorVersion)
        return false; // a world made before the structures patch has none
    const StructureRule* rule = nullptr;
    for (const StructureRule& candidate : StructureRules) {
        if (std::strcmp(candidate.kind, kindName) == 0 &&
            ruleActive(candidate, worldGeneratorVersion))
            rule = &candidate;
    }
    const structures::Kind* kind = lookupStructure(kindName);
    if (rule == nullptr || kind == nullptr || kind->variantCount <= 0)
        return false;
    const int originCellX = floorDiv(fromX, rule->cellSize);
    const int originCellZ = floorDiv(fromZ, rule->cellSize);
    const int maxRing = searchRadius / rule->cellSize + 1;
    long long bestDistance = -1;
    int bestRing = 0;
    for (int ring = 0; ring <= maxRing; ++ring) {
        if (bestDistance >= 0 && ring > bestRing + 1)
            break; // a site two rings further out cannot be closer
        for (int dz = -ring; dz <= ring; ++dz) {
            for (int dx = -ring; dx <= ring; ++dx) {
                if (std::max(std::abs(dx), std::abs(dz)) != ring)
                    continue;
                StructureSite site;
                if (!findStructureSite(worldSeed, worldGeneratorVersion, *rule, *kind,
                                       originCellX + dx, originCellZ + dz, site)) {
                    continue;
                }
                const int centerX =
                    site.minX + structures::footprintWidth(*site.variant, site.turn) / 2;
                const int centerZ =
                    site.minZ + structures::footprintDepth(*site.variant, site.turn) / 2;
                const long long distX = centerX - fromX;
                const long long distZ = centerZ - fromZ;
                const long long distance = distX * distX + distZ * distZ;
                if (distance < static_cast<long long>(minDistance) * minDistance)
                    continue;
                if (distance > static_cast<long long>(searchRadius) * searchRadius)
                    continue;
                bool seen = false;
                for (const auto& entry : visited) {
                    if (entry.first == centerX && entry.second == centerZ)
                        seen = true;
                }
                if (seen)
                    continue;
                if (bestDistance < 0 || distance < bestDistance) {
                    bestDistance = distance;
                    bestRing = ring;
                    outX = centerX;
                    outZ = centerZ;
                    outY = site.y0 + site.variant->embed - 1; // the ground at the middle
                }
            }
        }
    }
    return bestDistance >= 0;
}

// OUTPOST_PILLAGERS: the sites of a structure kind around a point.
void World::findStructuresNear(const char* kindName, int centerX, int centerZ, int radius,
                               std::vector<std::array<int, 5>>& out) const {
    out.clear();
    if (worldGeneratorVersion < WorldSave::StructuresGeneratorVersion)
        return;
    const StructureRule* rule = nullptr;
    for (const StructureRule& candidate : StructureRules) {
        if (std::strcmp(candidate.kind, kindName) == 0 &&
            ruleActive(candidate, worldGeneratorVersion))
            rule = &candidate;
    }
    const structures::Kind* kind = lookupStructure(kindName);
    if (rule == nullptr || kind == nullptr || kind->variantCount <= 0)
        return;
    const int reach = radius + rule->reach;
    for (int cellZ = floorDiv(centerZ - reach, rule->cellSize);
         cellZ <= floorDiv(centerZ + reach, rule->cellSize); ++cellZ) {
        for (int cellX = floorDiv(centerX - reach, rule->cellSize);
             cellX <= floorDiv(centerX + reach, rule->cellSize); ++cellX) {
            StructureSite site;
            if (!findStructureSite(worldSeed, worldGeneratorVersion, *rule, *kind, cellX, cellZ, site))
                continue;
            const int width = structures::footprintWidth(*site.variant, site.turn);
            const int depth = structures::footprintDepth(*site.variant, site.turn);
            const long long dx = site.anchorX - centerX;
            const long long dz = site.anchorZ - centerZ;
            if (dx * dx + dz * dz <= static_cast<long long>(radius) * radius) {
                out.push_back({site.anchorX, site.anchorZ, site.anchorY,
                               site.y0 + site.variant->embed - 1, std::max(width, depth) / 2});
            }
        }
    }
}

// LOOT: the table of the structure chest at this place ("" = not a structure chest).
std::string World::structureLootTable(int x, int y, int z) const {
    if (worldGeneratorVersion < WorldSave::StructuresGeneratorVersion)
        return {};
    for (const StructureRule& rule : StructureRules) {
        const structures::Kind* kind = lookupStructure(rule.kind);
        if (kind == nullptr || kind->variantCount <= 0)
            continue;
        for (int cellZ = floorDiv(z - rule.reach, rule.cellSize);
             cellZ <= floorDiv(z + rule.reach, rule.cellSize); ++cellZ) {
            for (int cellX = floorDiv(x - rule.reach, rule.cellSize);
                 cellX <= floorDiv(x + rule.reach, rule.cellSize); ++cellX) {
                StructureSite site;
                if (!findStructureSite(worldSeed, worldGeneratorVersion, rule, *kind, cellX, cellZ,
                                       site))
                    continue;
                const structures::Variant& v = *site.variant;
                const int dx = x - site.minX;
                const int dz = z - site.minZ;
                int layer = y - site.y0;
                if (dx < 0 || dz < 0 ||
                    dx >= structures::footprintWidth(v, site.turn) ||
                    dz >= structures::footprintDepth(v, site.turn))
                    continue;
                int localX = 0;
                int localZ = 0;
                structures::toLocal(v, site.turn, dx, dz, localX, localZ);
                int anchorX = 0;
                int anchorZ = 0;
                if (structures::villageGroundAnchor(v, localX, localZ, anchorX, anchorZ)) { // VILLAGE_LOOT
                    int turnedX = 0;
                    int turnedZ = 0;
                    structures::toTurned(v, site.turn, anchorX, anchorZ, turnedX, turnedZ);
                    const int surface = sampleColumn(worldSeed, site.minX + turnedX, site.minZ + turnedZ,
                                                     worldGeneratorVersion).height;
                    layer -= std::clamp(std::max(surface, SeaY) - site.centerHeight, -10, 10);
                }
                if (layer < 0 || layer >= v.sizeY)
                    continue;
                if (structures::blockAt(v, site.turn, localX, layer, localZ) != Block::Chest)
                    continue;
                const std::string name = rule.kind;
                if (name == "desert_temple") // DESERT_TEMPLE
                    return "desert_pyramid";
                if (name == "buried_treasure") // BURIED_TREASURE
                    return name;
                if (name == "igloo")
                    return "igloo_chest";
                if (name == "ruined_portal" || name == "pillager_outpost")
                    return name;
                if (name == "village") {
                    if (const char* table = structures::villageChestTable(v, localX, layer, localZ))
                        return table;
                    switch (sampleColumn(worldSeed, x, z, worldGeneratorVersion).biome) {
                    case BiomeType::Desert: return "village/village_desert_house";
                    case BiomeType::Savanna: return "village/village_savanna_house";
                    case BiomeType::SnowyPlains: return "village/village_snowy_house";
                    case BiomeType::Taiga: return "village/village_taiga_house";
                    default: return "village/village_plains_house";
                    }
                }
                int file = static_cast<int>(site.variant - kind->variants);
                if (name == "shipwreck_beached")
                    file = BeachedShipwreckFile[file];
                for (const ShipwreckChest& chest : ShipwreckChests) {
                    if (chest.file == file && chest.x == localX && chest.y == layer &&
                        chest.z == localZ) {
                        return chest.kind == 'M'   ? "shipwreck_map"
                               : chest.kind == 'S' ? "shipwreck_supply"
                                                   : "shipwreck_treasure";
                    }
                }
            }
        }
    }
    return {};
}

void World::generateChunkData(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {
    const SinkholeVersionScope sinkholeScope(generatorVersion); // LUSH_SINKHOLES
    profile::ChunkScope chunkScope;                             // WORLD_PROFILE
    const ColumnGrid grid = [&] {
        profile::Timer timer(profile::Columns);
        return ColumnGrid(seed, chunk.x, chunk.z, generatorVersion);
    }();
    {
        profile::Timer timer(profile::Tints);
        fillBiomeTints(chunk, grid);
    }
    {
        profile::Timer timer(profile::Terrain);
        generateTerrain(chunk, seed, grid, generatorVersion);
    }
    {
        profile::Timer timer(profile::Trees);
        placeTrees(chunk, seed, grid, generatorVersion);
    }
    {
        profile::Timer timer(profile::Trees);
        placeBeeNest(chunk, seed, grid, generatorVersion);
    }
    {
        profile::Timer timer(profile::Bushes);
        placeBushes(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::PaleGardenGeneratorVersion) { // PALE_GARDEN
        placePaleGarden(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion) {
        {
            profile::Timer timer(profile::Boulders);
            placeBoulders(chunk, seed, grid);
        }
    }
    if (generatorVersion >= WorldSave::CactusGeneratorVersion) {
        {
            profile::Timer timer(profile::Cacti);
            placeCacti(chunk, seed, grid);
        }
    }
    {
        profile::Timer timer(profile::Ores);
        placeUnderground(chunk, seed, grid, generatorVersion);
    }
    {
        profile::Timer timer(profile::Caves);
        if (generatorVersion >= WorldSave::CaveGeneratorVersion) { // CAVE_V2
            carveCavesV2(chunk, seed, grid, generatorVersion);
        } else {
            carveCaves(chunk, seed, grid);
        }
    }
    if (generatorVersion >= WorldSave::GrandCaveGeneratorVersion) { // GRAND_CAVES
        carveGrandCaves(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::BranchingCaveGeneratorVersion) { // BRANCHING_CAVES
        carveBranchingCaves(chunk, seed, grid, generatorVersion);
    } else if (generatorVersion >= WorldSave::ClassicCaveGeneratorVersion) { // CLASSIC_CAVES
        carveClassicCaves(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::CanyonGeneratorVersion) { // CANYONS
        carveCanyons(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::FlatTunnelGeneratorVersion) { // FLAT_TUNNELS
        carveFlatTunnels(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::DeepCaveGeneratorVersion) { // DEEP_CAVES
        carveDeepCaves(chunk, seed, grid);
    }
    {
        profile::Timer timer(profile::Sinkholes);
        carveSinkholes(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::AquiferGeneratorVersion) { // AQUIFERS
        carveAquifers(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::LavaPoolsGeneratorVersion) { // LAVA_POOLS
        carveLavaPools(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::DripstoneGeneratorVersion) { // DRIPSTONE_CAVES
        carveDripstoneCaves(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::LargeDripstoneV2GeneratorVersion) { // LARGE_DRIPSTONE_V2
        carveLargeDripstoneV2(chunk, seed, grid, generatorVersion);
    } else if (generatorVersion >= WorldSave::LargeDripstoneGeneratorVersion) { // LARGE_DRIPSTONE
        carveLargeDripstone(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::DripstoneClusterGeneratorVersion) { // DRIPSTONE_CLUSTERS
        carveDripstoneClusters(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::GeodeGeneratorVersion) { // GEODES
        carveGeodes(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::LushCavesGeneratorVersion) { // LUSH_CAVES
        carveLushCaves(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::CaveDetailsGeneratorVersion) { // CAVE_DETAILS
        carveCaveDetails(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::EntranceGeneratorVersion) { // LUSH_ENTRANCES
        decorateLushEntrances(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::PlantGeneratorVersion) {
        {
            profile::Timer timer(profile::Plants);
            placePlants(chunk, seed, grid, generatorVersion);
            if (generatorVersion >= WorldSave::VanillaFlowerGeneratorVersion)
                placeVanillaFlowers(chunk, seed, grid, generatorVersion);
        }
        {
            profile::Timer timer(profile::Plants);
            placeSpringPlants(chunk, seed, grid, generatorVersion);
        }
        {
            profile::Timer timer(profile::Plants);
            placeTaigaDecor(chunk, seed, grid);
        }
        {
            profile::Timer timer(profile::Plants);
            placeDarkForestMushrooms(chunk, seed, grid);
        }
        if (generatorVersion >= WorldSave::MushroomFieldsGeneratorVersion) { // MUSHROOM_FIELDS
            profile::Timer timer(profile::Plants);
            placeDarkForestMushrooms(chunk, seed, grid, BiomeType::MushroomFields, Block::Mycelium,
                                     0.010f, 131);
        }
    }
    if (generatorVersion >= WorldSave::SeaFloorGeneratorVersion) { // SEA_FLOOR
        placeSeaFloor(chunk, seed, grid);
    }
    if (generatorVersion >= WorldSave::RiverGeneratorVersion) { // SEAGRASS
        {
            profile::Timer timer(profile::Seagrass);
            placeSeagrass(chunk, seed, grid);
        }
    }
    if (generatorVersion >= WorldSave::MangroveSwampFeatureGeneratorVersion) {
        {
            profile::Timer timer(profile::Seagrass);
            placeMangroveSeagrass(chunk, seed, grid);
        }
    }
    if (generatorVersion >= WorldSave::SparseJungleGeneratorVersion) { // SPARSE_JUNGLE_V2
        placeJungleBushes(chunk, seed, grid);
        placeJungleVines(chunk, seed, grid);
        placeJungleCocoa(chunk, seed, grid); // COCOA_V1_GEN
    }
    if (generatorVersion >= WorldSave::SwampGeneratorVersion) { // SWAMP_DECOR
        placeSwampLilyPads(chunk, seed, grid, generatorVersion);
        placeSwampVines(chunk, seed, grid);
    }
    // JUNGLE_MELONS: use low, deterministic density in both jungle variants.
    if (generatorVersion >= WorldSave::BambooJungleGeneratorVersion) { // BAMBOO_JUNGLE
        placeBamboo(chunk, seed, grid);
    }
    placeJungleMelons(chunk, seed, grid);
    if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion) {
        {
            profile::Timer timer(profile::Snow);
            placeSnowLayers(chunk, grid);
        }
    }
    if (generatorVersion >= WorldSave::NaturalWorldBlocksGeneratorVersion) {
        {
            profile::Timer timer(profile::Snow);
            placePowderSnow(chunk, seed, grid, generatorVersion);
        }
    }
    if (generatorVersion >= WorldSave::IceSpikesGeneratorVersion) {
        placeIceSpikes(chunk, seed, grid, generatorVersion);
    }
    if (generatorVersion >= WorldSave::FrozenWaterGeneratorVersion) {
        freezeSnowyPlainsWater(chunk, grid);
    }
    if (generatorVersion >= WorldSave::FrozenOceanGeneratorVersion) {
        placeFrozenOceanIcebergs(chunk, seed, generatorVersion);
    }
    if (generatorVersion >= WorldSave::StructuresGeneratorVersion) { // STRUCTURES_V1
        placeStructures(chunk, seed, grid, generatorVersion);
    }
}

void World::update(int playerWorldX, int playerWorldZ) {
    profile::UpdateSpike updateSpike; // WORLD_PROFILE
    // WORLD_PERF
    const int centerX = floorDivide(playerWorldX, Chunk::Size);
    const int centerZ = floorDivide(playerWorldZ, Chunk::Size);
    const bool centerMoved = !meshCenterValid || centerX != meshCenterX || centerZ != meshCenterZ;
    meshCenterValid = true;
    meshCenterX = centerX;
    meshCenterZ = centerZ;

    if (centerMoved) {
        // Far chunks are simply dropped; their neighbours need no remesh because
        // the hole is out of sight (inside the fog).
        for (auto it = chunks.begin(); it != chunks.end();) {
            if (!insideRenderDistance(it->first, centerX, centerZ)) {
                meshSequence.erase(it->first); // MESH_ASYNC
                lightEngine.chunkUnloaded(it->first.x, it->first.z); // LIGHT_ENGINE
                lightCacheChunk = nullptr;
                it = chunks.erase(it);
            } else {
                ++it;
            }
        }
        for (const auto& entry : chunks) {
            if (entry.second->simplifiedMesh != usesSimplifiedMesh(entry.first, centerX, centerZ)) {
                queueMesh(entry.first);
            }
        }
    }

    updateSpike.mark("evict"); // ASYNC_TUNING
    constexpr int neighborOffsets[4][2] = {{-1, 0}, {1, 0}, {0, -1}, {0, 1}};
    constexpr int MaxIntegratedPerFrame = 2; // LIGHT_ENGINE: each new chunk also needs its light
    for (int integrated = 0; integrated < MaxIntegratedPerFrame; ++integrated) {
        GeneratedChunk completed;
        bool haveCompleted = false;
        {
            std::lock_guard<std::mutex> lock(generationMutex);
            while (!completedChunks.empty()) {
                completed = std::move(completedChunks.front());
                completedChunks.pop_front();
                scheduledChunks.erase(completed.position);
                if (insideRenderDistance(completed.position, centerX, centerZ)) {
                    haveCompleted = true;
                    break;
                }
            }
        }
        if (!haveCompleted)
            break;
        if (completed.error)
            std::rethrow_exception(completed.error);

        const ChunkPos pos = completed.position;
        auto overrides = blockOverrides.find(pos);
        if (overrides == blockOverrides.end()) {
            std::vector<WorldSave::BlockEdit> savedEdits;
            std::string loadError;
            if (!saveStore.loadChunkEdits(pos.x, pos.z, savedEdits, loadError)) {
                std::cerr << "Could not load saved edits for chunk " << pos.x << ',' << pos.z
                          << ": " << loadError << '\n';
            } else if (!savedEdits.empty()) {
                auto& chunkEdits = blockOverrides[pos];
                for (const WorldSave::BlockEdit& edit : savedEdits) {
                    const Block savedBlock = static_cast<Block>(edit.block);
                    chunkEdits.emplace(edit.index,
                                       savedBlock == Block::TntFlashing ? Block::Tnt
                                       : isBellBlock(savedBlock) ? bellWithRinging(savedBlock, false)
                                                                 : savedBlock);
                }
                overrides = blockOverrides.find(pos);
            }
        }
        if (overrides != blockOverrides.end()) {
            for (const auto& overrideEntry : overrides->second) {
                const std::size_t index = overrideEntry.first;
                const int localX = static_cast<int>(index % Chunk::Size);
                const int localZ = static_cast<int>((index / Chunk::Size) % Chunk::Size);
                const int blockY = static_cast<int>(index / (Chunk::Size * Chunk::Size));
                completed.chunk->set(localX, blockY, localZ, overrideEntry.second);
            }
        }
        chunks.emplace(pos, std::move(completed.chunk));
        lightCacheChunk = nullptr; // LIGHT_ENGINE
        lightEngine.chunkLoaded(pos.x, pos.z);
        flushLightDirty();
        redstone.onChunkLoaded(
            pos.x, pos.z, Chunk::Height, [this](const redstone::BlockPosition& position) {
                Block block = Block::Air;
                return tryGetBlockAtWorld(position.x, position.y, position.z, block) &&
                       redstone::isRedstoneComponent(block);
            });
        if (overrides !=
            blockOverrides.end()) { // REDSTONE_NOTE_DAYLIGHT: daylight sensors of this chunk
            for (const auto& overrideEntry : overrides->second) {
                if (!redstone::isDaylightSensor(overrideEntry.second) &&
                    !redstone::isObserver(overrideEntry.second))
                    continue; // REDSTONE_OBSERVER_TARGET
                const std::size_t index = overrideEntry.first;
                redstone.registerWatcher(
                    overrideEntry.second,
                    {pos.x * Chunk::Size + static_cast<int>(index % Chunk::Size),
                     static_cast<int>(index / (Chunk::Size * Chunk::Size)),
                     pos.z * Chunk::Size + static_cast<int>((index / Chunk::Size) % Chunk::Size)});
            }
        }
        queueMesh(pos);
        for (const auto& offset : neighborOffsets) {
            queueMesh({pos.x + offset[0], pos.z + offset[1]});
        }
        // MESH_ASYNC: diagonal chunks that were waiting for this one can be meshed now.
        for (int diagonalZ = -1; diagonalZ <= 1; diagonalZ += 2) {
            for (int diagonalX = -1; diagonalX <= 1; diagonalX += 2) {
                const ChunkPos corner{pos.x + diagonalX, pos.z + diagonalZ};
                const Chunk* waiting = findChunk(corner.x, corner.z);
                if (waiting != nullptr && waiting->vao == 0 && !waiting->hasPendingUpload()) {
                    queueMesh(corner); // SLICED_UPLOAD
                }
            }
        }
    }

    updateSpike.mark("integrate"); // ASYNC_TUNING
    if (centerMoved) {
        std::vector<ChunkPos> desired;
        desired.reserve(static_cast<std::size_t>((RenderRadius * 2 + 1) * (RenderRadius * 2 + 1)));
        for (int z = centerZ - RenderRadius; z <= centerZ + RenderRadius; ++z) {
            for (int x = centerX - RenderRadius; x <= centerX + RenderRadius; ++x) {
                const ChunkPos pos{x, z};
                if (insideRenderDistance(pos, centerX, centerZ) &&
                    chunks.find(pos) == chunks.end()) {
                    desired.push_back(pos);
                }
            }
        }
        std::sort(desired.begin(), desired.end(),
                  [centerX, centerZ](const ChunkPos& left, const ChunkPos& right) {
                      const int leftDistance = (left.x - centerX) * (left.x - centerX) +
                                               (left.z - centerZ) * (left.z - centerZ);
                      const int rightDistance = (right.x - centerX) * (right.x - centerX) +
                                                (right.z - centerZ) * (right.z - centerZ);
                      return leftDistance < rightDistance;
                  });
        {
            std::lock_guard<std::mutex> lock(generationMutex);
            // Rebuild the queue so the chunks nearest to the new position go first.
            // Chunks already being generated stay in scheduledChunks and are skipped.
            for (const ChunkPos& queued : generationQueue)
                scheduledChunks.erase(queued);
            generationQueue.clear();
            for (const ChunkPos& pos : desired) {
                if (scheduledChunks.insert(pos).second)
                    generationQueue.push_back(pos);
            }
        }
        generationCondition.notify_all();
        // Chunks that were waiting for a neighbour that never arrived get another try.
        for (const auto& entry : chunks) {
            if (entry.second->vao == 0 && !entry.second->hasPendingUpload()) {
                queueMesh(entry.first); // SLICED_UPLOAD
            }
        }
    }

    updateSpike.mark("queue"); // ASYNC_TUNING
    // MESH_ASYNC: finished meshes are uploaded here (OpenGL); new meshes are built by the
    // worker threads from a copy of the blocks around the chunk.
    {
        // SLICED_UPLOAD: a mesh is copied to the GPU a slice at a time, so one big chunk never
        // freezes a frame. Each frame has a time budget; while the world around the player
        // is still filling in the budget is larger.
        constexpr std::size_t SliceFloats = 32768; // 128 KB
        const auto uploadStart = std::chrono::steady_clock::now();
        bool filling = false;
        {
            std::size_t meshed = 0;
            for (const auto& entry : chunks) {
                if (entry.second->vao != 0)
                    ++meshed;
            }
            filling = meshed < 25;
        }
        const auto budget = filling ? std::chrono::milliseconds(12) : std::chrono::milliseconds(3);
        while (true) {
            if (uploadQueue.empty()) {
                bool started = false;
                while (!started) {
                    MeshResult result;
                    {
                        std::lock_guard<std::mutex> lock(generationMutex);
                        if (meshResults.empty())
                            break;
                        result = std::move(meshResults.front());
                        meshResults.pop_front();
                    }
                    Chunk* chunk = findChunk(result.position.x, result.position.z);
                    const auto newest = meshSequence.find(result.position);
                    // A result is stale when its chunk is gone or a newer job was queued for it.
                    if (chunk == nullptr || newest == meshSequence.end() ||
                        newest->second != result.sequence) {
                        continue;
                    }
                    chunk->beginUpload(std::move(result.data), result.simplified);
                    uploadQueue.push_back({result.position, result.sequence});
                    started = true;
                }
                if (!started)
                    break;
            }
            const UploadEntry entry = uploadQueue.front();
            Chunk* current = findChunk(entry.position.x, entry.position.z);
            const auto newest = meshSequence.find(entry.position);
            // A newer mesh was asked for while this one was being sent: when the chunk already
            // has a mesh on screen, drop the half-sent one; a chunk with no mesh yet finishes it.
            const bool superseded =
                newest == meshSequence.end() || newest->second != entry.sequence;
            if (current == nullptr || !current->hasPendingUpload()) {
                uploadQueue.pop_front();
            } else if (superseded && current->vao != 0) {
                current->cancelPendingUpload();
                uploadQueue.pop_front();
            } else if (current->continueUpload(SliceFloats)) {
                uploadQueue.pop_front();
            }
            if (std::chrono::steady_clock::now() - uploadStart > budget)
                break;
        }
    }
    updateSpike.mark("upload"); // ASYNC_TUNING
    {
        constexpr std::size_t MaxQueuedMeshTasks = 6;
        constexpr int MaxJobsPerFrame = 2;
        const auto jobStart = std::chrono::steady_clock::now();
        int created = 0;
        while (!meshQueue.empty() && created < MaxJobsPerFrame) {
            if (created > 0 &&
                std::chrono::steady_clock::now() - jobStart > std::chrono::milliseconds(1)) {
                break;
            }
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                if (meshTasks.size() >= MaxQueuedMeshTasks)
                    break;
            }
            const ChunkPos pos = meshQueue.front();
            meshQueue.pop_front();
            dirtyMeshes.erase(pos);
            Chunk* chunk = findChunk(pos.x, pos.z);
            if (chunk == nullptr)
                continue;
            // A chunk that was never meshed waits until its in-range neighbours exist,
            // otherwise it would get a wall of useless faces and be rebuilt right away.
            if (chunk->vao == 0 && !chunk->hasPendingUpload() && !neighborsReady(pos)) {
                continue; // SLICED_UPLOAD
            }
            MeshTask task{pos, nextMeshSequence++, makeMeshJob(*chunk),
                          usesSimplifiedMesh(pos, centerX, centerZ)};
            meshSequence[pos] = task.sequence;
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                meshTasks.push_back(std::move(task));
            }
            generationCondition.notify_one();
            ++created;
        }
    }
}

void World::draw() const {
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, 0, chunk.vertexCount);
    }
}

void World::drawWater() const {
    // WATER_GEN
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        if (chunk.vao == 0 || chunk.waterCount == 0)
            continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, chunk.waterFirst, chunk.waterCount);
    }
}

// FRUSTUM_CULL: chunk box padded by 1 block (plants stick out of their cell).
bool World::chunkVisible(const Chunk& chunk, const Frustum& frustum) {
    const float minX = static_cast<float>(chunk.x * Chunk::Size);
    const float minZ = static_cast<float>(chunk.z * Chunk::Size);
    return frustum.intersectsBox({minX - 1.0f, 0.0f, minZ - 1.0f},
                                 {minX + static_cast<float>(Chunk::Size) + 1.0f,
                                  static_cast<float>(Chunk::Height),
                                  minZ + static_cast<float>(Chunk::Size) + 1.0f});
}

// CAVE_CULL-HELPERS-BEGIN
namespace {

// Blocks that stop the sky light: rock, dirt, sand... (not leaves, plants, water or glass).
bool blocksSkyLight(Block block) {
    return block != Block::Air && !isPlantBlock(block) && !isLeavesBlock(block) &&
           !isAnyWater(block) && block != Block::Glass && !isGlassPaneBlock(block) && block != Block::IronBars &&
           block != Block::IronChain && block != Block::BrewingStand             // BREWING_STAND
           && !(block >= Block::HopperState0 && block <= Block::HopperStateLast) // HOPPER_BLOCK
           && !isTurtleEgg(block)                                                // TURTLE_EGGS
           && !isThinGroundCover(block) && block != Block::Fire;
}

// Splits the solid vertices of a chunk mesh in two: the faces whose air cell has open sky
// above it come first, the cave faces (rock above the air cell) after them. Faces are 6
// vertices of 10 floats. Runs on the worker thread.
void partitionCaveFaces(const Chunk::MeshJob& job, Chunk::MeshData& data) {
    constexpr int Border = Chunk::MeshBorder;
    constexpr int Span = Chunk::MeshSpan;
    constexpr std::size_t FloatsPerVertex = 10;
    constexpr std::size_t FloatsPerFace = 6 * FloatsPerVertex;
    std::vector<float>& solid = data.solid;
    if (solid.empty() || solid.size() % FloatsPerFace != 0)
        return;

    // Highest sky-blocking block of every column of the 24x24 area around the chunk.
    std::vector<short> roof(static_cast<std::size_t>(Span) * Span, -1);
    for (int column = 0; column < Span * Span; ++column) {
        const std::size_t base = static_cast<std::size_t>(column) * Chunk::Height;
        for (int y = Chunk::Height - 1; y >= 0; --y) {
            if (blocksSkyLight(job.cache[base + static_cast<std::size_t>(y)])) {
                roof[static_cast<std::size_t>(column)] = static_cast<short>(y);
                break;
            }
        }
    }

    const int originX = job.chunkX * Chunk::Size;
    const int originZ = job.chunkZ * Chunk::Size;
    const std::size_t faceCount = solid.size() / FloatsPerFace;
    std::array<std::vector<float>, Chunk::MeshSectionCount> openSections;
    std::array<std::vector<float>, Chunk::MeshSectionCount> caveSections;
    for (std::size_t face = 0; face < faceCount; ++face) {
        const float* vertex = &solid[face * FloatsPerFace];
        // The mesher winds faces clockwise seen from outside: outward = -cross(B - A, C - A).
        const float abx = vertex[10] - vertex[0];
        const float aby = vertex[11] - vertex[1];
        const float abz = vertex[12] - vertex[2];
        const float acx = vertex[20] - vertex[0];
        const float acy = vertex[21] - vertex[1];
        const float acz = vertex[22] - vertex[2];
        float nx = -(aby * acz - abz * acy);
        float ny = -(abz * acx - abx * acz);
        float nz = -(abx * acy - aby * acx);
        const float length = std::sqrt(nx * nx + ny * ny + nz * nz);
        float minX = vertex[0];
        float maxX = vertex[0];
        float minY = vertex[1];
        float maxY = vertex[1];
        float minZ = vertex[2];
        float maxZ = vertex[2];
        for (int k = 1; k < 6; ++k) {
            const float* point = vertex + k * FloatsPerVertex;
            minX = std::min(minX, point[0]);
            maxX = std::max(maxX, point[0]);
            minY = std::min(minY, point[1]);
            maxY = std::max(maxY, point[1]);
            minZ = std::min(minZ, point[2]);
            maxZ = std::max(maxZ, point[2]);
        }
        float probeX = (minX + maxX) * 0.5f;
        float probeY = (minY + maxY) * 0.5f;
        float probeZ = (minZ + maxZ) * 0.5f;
        if (length > 1e-6f) {
            nx /= length;
            ny /= length;
            nz /= length;
            // A face on a block boundary looks at the middle of the next cell; plants and
            // other thin shapes use the cell they stand in.
            if (std::max(std::fabs(nx), std::max(std::fabs(ny), std::fabs(nz))) > 0.99f) {
                probeX += nx * 0.5f;
                probeY += ny * 0.5f;
                probeZ += nz * 0.5f;
            }
        }
        const int cellX = static_cast<int>(std::floor(probeX)) - originX;
        const int cellY = static_cast<int>(std::floor(probeY));
        const int cellZ = static_cast<int>(std::floor(probeZ)) - originZ;
        const int section = std::clamp(
            static_cast<int>(std::floor((minY + maxY) * 0.5f / Chunk::MeshSectionHeight)), 0,
            Chunk::MeshSectionCount - 1);
        bool covered = false;
        if (cellX >= -Border && cellX < Chunk::Size + Border && cellZ >= -Border &&
            cellZ < Chunk::Size + Border && cellY >= 0) {
            const short top =
                roof[static_cast<std::size_t>((cellZ + Border) * Span + cellX + Border)];
            covered = cellY <= top;
        }
        std::vector<float>& target = covered ? caveSections[section] : openSections[section];
        target.insert(target.end(),
                      solid.begin() + static_cast<std::ptrdiff_t>(face * FloatsPerFace),
                      solid.begin() + static_cast<std::ptrdiff_t>((face + 1) * FloatsPerFace));
    }
    std::vector<float> ordered;
    ordered.reserve(solid.size());
    data.hasVerticalSections = true;
    std::size_t openFloats = 0;
    for (int section = 0; section < Chunk::MeshSectionCount; ++section) {
        auto& range = data.sections[section];
        range.openFirst = static_cast<GLsizei>(ordered.size() / FloatsPerVertex);
        range.openCount = static_cast<GLsizei>(openSections[section].size() / FloatsPerVertex);
        ordered.insert(ordered.end(), openSections[section].begin(), openSections[section].end());
        openFloats += openSections[section].size();
        range.caveFirst = static_cast<GLsizei>(ordered.size() / FloatsPerVertex);
        range.caveCount = static_cast<GLsizei>(caveSections[section].size() / FloatsPerVertex);
        ordered.insert(ordered.end(), caveSections[section].begin(), caveSections[section].end());
    }
    data.openFloats = openFloats;
    solid.swap(ordered);
}

} // namespace
// CAVE_CULL-HELPERS-END

void World::draw(const Frustum& frustum) const {
    // CAVE_CULL: which parts of the chunk meshes can be seen from where the camera is.
    constexpr int SurfaceCaveChunks = 1; // on the surface: cave faces only this close (chunks)
    constexpr int DeepRoofBlocks = 12;   // this much rock above the head = deep underground
    constexpr int DeepSurfaceChunks = 1; // deep underground: surface faces only this close
    bool surfaceMode = false;
    bool deepMode = false;
    int viewerChunkX = 0;
    int viewerChunkZ = 0;
    if (viewerKnown) {
        const int blockX = static_cast<int>(std::floor(viewerX));
        const int blockZ = static_cast<int>(std::floor(viewerZ));
        viewerChunkX = floorDivide(blockX, Chunk::Size);
        viewerChunkZ = floorDivide(blockZ, Chunk::Size);
        int roofBlocks = 0;
        for (int y = static_cast<int>(std::floor(viewerY)) + 2; y < Chunk::Height; ++y) {
            if (blocksSkyLight(getBlock(blockX, y, blockZ)))
                ++roofBlocks;
        }
        surfaceMode = roofBlocks == 0;
        deepMode = roofBlocks >= DeepRoofBlocks;
    }
    int drawnChunks = 0; // DRAW_STATS
    long long drawnVertices = 0;
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        // Not meshed yet, or nothing solid to show (e.g. an entirely empty chunk).
        if (chunk.vao == 0 || chunk.vertexCount == 0)
            continue;
        if (!chunkVisible(chunk, frustum))
            continue;
        const int dx = chunk.x - viewerChunkX;
        const int dz = chunk.z - viewerChunkZ;
        const int distance = std::max(dx < 0 ? -dx : dx, dz < 0 ? -dz : dz);
        const bool restrictSurface = viewerKnown && surfaceMode && distance > SurfaceCaveChunks;
        const bool restrictCaves = viewerKnown && deepMode && distance > DeepSurfaceChunks;
        glBindVertexArray(chunk.vao);
        bool drewChunk = false;
        if (chunk.hasVerticalSections) {
            const float minX = static_cast<float>(chunk.x * Chunk::Size) - 1.0f;
            const float minZ = static_cast<float>(chunk.z * Chunk::Size) - 1.0f;
            const float maxX = static_cast<float>((chunk.x + 1) * Chunk::Size) + 1.0f;
            const float maxZ = static_cast<float>((chunk.z + 1) * Chunk::Size) + 1.0f;
            for (int section = 0; section < Chunk::MeshSectionCount; ++section) {
                const float sectionMinY =
                    std::max(0.0f, static_cast<float>(section * Chunk::MeshSectionHeight) - 1.0f);
                const float sectionMaxY =
                    std::min(static_cast<float>(Chunk::Height),
                             static_cast<float>((section + 1) * Chunk::MeshSectionHeight) + 1.0f);
                if (!frustum.intersectsBox({minX, sectionMinY, minZ}, {maxX, sectionMaxY, maxZ}))
                    continue;
                const auto& range = chunk.drawRanges[section];
                GLint first = 0;
                GLsizei count = 0;
                if (restrictSurface) {
                    first = range.openFirst;
                    count = range.openCount;
                } else if (restrictCaves) {
                    first = range.caveFirst;
                    count = range.caveCount;
                } else {
                    if (range.openCount > 0) {
                        glDrawArrays(GL_TRIANGLES, range.openFirst, range.openCount);
                        drawnVertices += range.openCount;
                        drewChunk = true;
                    }
                    first = range.caveFirst;
                    count = range.caveCount;
                }
                if (count > 0) {
                    glDrawArrays(GL_TRIANGLES, first, count);
                    drawnVertices += count;
                    drewChunk = true;
                }
            }
        } else {
            GLint first = 0;
            GLsizei count = chunk.vertexCount;
            if (chunk.openVertexCount < chunk.vertexCount) {
                if (restrictSurface)
                    count = chunk.openVertexCount;
                else if (restrictCaves) {
                    first = chunk.openVertexCount;
                    count = chunk.vertexCount - chunk.openVertexCount;
                }
            }
            if (count > 0) {
                glDrawArrays(GL_TRIANGLES, first, count);
                drawnVertices += count;
                drewChunk = true;
            }
        }
        if (drewChunk)
            ++drawnChunks;
    }
    drawnChunkCount = drawnChunks;
    loadedChunkCount = static_cast<int>(chunks.size());
    drawnVertexCount = drawnVertices;
}

void World::drawWater(const Frustum& frustum) const {
    for (const auto& entry : chunks) {
        const Chunk& chunk = *entry.second;
        if (chunk.vao == 0 || chunk.waterCount == 0)
            continue;
        if (!chunkVisible(chunk, frustum))
            continue;
        glBindVertexArray(chunk.vao);
        glDrawArrays(GL_TRIANGLES, chunk.waterFirst, chunk.waterCount);
    }
}

void World::clear() {
    if (cleared)
        return;
    cleared = true;
    lightCacheChunk = nullptr; // LIGHT_ENGINE
    lightEngine.clear();
    {
        std::lock_guard<std::mutex> lock(generationMutex);
        stopping = true;
        generationQueue.clear();
        meshTasks.clear(); // MESH_ASYNC
    }
    generationCondition.notify_all();
    for (std::thread& worker : workers) {
        if (worker.joinable())
            worker.join();
    }

    {
        std::lock_guard<std::mutex> lock(generationMutex);
        completedChunks.clear();
        scheduledChunks.clear();
        meshResults.clear(); // MESH_ASYNC
    }
    for (const ChunkPos& pos : modifiedChunks)
        queueChunkSave(pos);
    {
        std::lock_guard<std::mutex> lock(saveMutex);
        saveStopping = true;
    }
    saveCondition.notify_all();
    if (saveWorker.joinable())
        saveWorker.join();

    meshQueue.clear();
    dirtyMeshes.clear();
    chunks.clear();
}

bool World::isChunkLoadedAt(int worldX, int worldZ) const {
    const int chunkX = floorDivide(worldX, Chunk::Size);
    const int chunkZ = floorDivide(worldZ, Chunk::Size);
    return findChunk(chunkX, chunkZ) != nullptr;
}

bool World::isSolidAtBlock(int worldX, int blockY, int worldZ) const {
    if (blockY < 0)
        return true;
    if (blockY >= Chunk::Height)
        return false;

    Block block = Block::Air;
    return tryGetBlockAtWorld(worldX, blockY, worldZ, block) && block != Block::Air &&
           !isPlantBlock(block) &&
           (!isThinGroundCover(block) ||
            block == Block::BigDripleaf)              // LUSH_PHASE3: a leaf can be stood on
           && !isTurtleEgg(block)                     // TURTLE_EGGS: you walk over the eggs
           && !isAnyWater(block) && !isAnyLava(block) // LAVA
           && !(isOakDoorBlock(block) && isOakDoorOpen(block)) &&
           !(isOakTrapdoorBlock(block) && isOakTrapdoorOpen(block)); // WATER_GEN
}

bool World::tryGetBlockAtWorld(int worldX, int blockY, int worldZ, Block& block) const {
    if (blockY < 0 || blockY >= Chunk::Height) {
        block = Block::Air;
        return true;
    }

    const int chunkX = floorDivide(worldX, Chunk::Size);
    const int chunkZ = floorDivide(worldZ, Chunk::Size);
    const Chunk* chunk = findChunk(chunkX, chunkZ);
    if (chunk == nullptr)
        return false;
    block = chunk->get(worldX - chunkX * Chunk::Size, blockY, worldZ - chunkZ * Chunk::Size);
    return true;
}

std::array<float, 4> World::breakParticleTint(Block block, int worldX, int worldZ) const {
    std::array<float, 4> tint{1.0f, 1.0f, 1.0f, 0.0f};
    const int chunkX = floorDivide(worldX, Chunk::Size);
    const int chunkZ = floorDivide(worldZ, Chunk::Size);
    const Chunk* chunk = findChunk(chunkX, chunkZ);
    if (chunk == nullptr)
        return tint;
    const int localX = worldX - chunkX * Chunk::Size;
    const int localZ = worldZ - chunkZ * Chunk::Size;
    chunk->plantTint(block, localX, localZ, tint.data());
    if (tint[3] > 0.5f)
        return tint;
    chunk->faceCornerTint(block, static_cast<int>(BlockFace::Left), 0, localX, localZ, tint.data());
    return tint;
}

void World::updateCopperOxidation(float deltaTime) {
    constexpr float ChunkScanInterval = 0.5f;
    constexpr float BaseOxidationChance = 0.05f;
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f || chunks.empty())
        return;

    copperOxidationAccumulator += deltaTime;
    if (copperOxidationAccumulator < ChunkScanInterval)
        return;
    copperOxidationAccumulator -= ChunkScanInterval;

    copperOxidationChunkCursor %= chunks.size();
    auto chunkEntry = chunks.begin();
    std::advance(chunkEntry, static_cast<std::ptrdiff_t>(copperOxidationChunkCursor));
    copperOxidationChunkCursor = (copperOxidationChunkCursor + 1) % chunks.size();

    static thread_local std::mt19937 random{std::random_device{}()};
    std::uniform_real_distribution<float> chance(0.0f, 1.0f);
    const ChunkPos position = chunkEntry->first;
    for (int localZ = 0; localZ < Chunk::Size; ++localZ) {
        const int worldZ = position.z * Chunk::Size + localZ;
        for (int localX = 0; localX < Chunk::Size; ++localX) {
            const int worldX = position.x * Chunk::Size + localX;
            for (int y = 0; y < Chunk::Height; ++y) {
                const Block block = chunkEntry->second->get(localX, y, localZ);
                const Block next = nextCopperOxidationStage(block);
                if (next == block)
                    continue;

                int nearbySameStage = 0;
                constexpr int NeighborOffsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                                       {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
                const int stage =
                    (static_cast<int>(block) - static_cast<int>(Block::CopperBlock)) % 4;
                for (const auto& offset : NeighborOffsets) {
                    const Block neighbor =
                        getBlock(worldX + offset[0], y + offset[1], worldZ + offset[2]);
                    if (isCopperBlock(neighbor) &&
                        (static_cast<int>(neighbor) - static_cast<int>(Block::CopperBlock)) % 4 ==
                            stage) {
                        ++nearbySameStage;
                    }
                }
                const float oxidationChance =
                    BaseOxidationChance / static_cast<float>(nearbySameStage + 1);
                if (chance(random) < oxidationChance) {
                    setBlockAtWorld(worldX, y, worldZ, next);
                }
            }
        }
    }
}

bool World::setBlockAtWorld(int worldX, int blockY, int worldZ, Block block) {
    if (blockY < 0 || blockY >= Chunk::Height)
        return false;
    const int chunkX = floorDivide(worldX, Chunk::Size);
    const int chunkZ = floorDivide(worldZ, Chunk::Size);
    Chunk* chunk = findChunk(chunkX, chunkZ);
    if (chunk == nullptr)
        return false;

    const int localX = worldX - chunkX * Chunk::Size;
    const int localZ = worldZ - chunkZ * Chunk::Size;
    constexpr int Neighbors[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, -1, 0},
                                     {0, 1, 0},  {0, 0, -1}, {0, 0, 1}};
    if (isConcretePowderBlock(block)) {
        for (const auto& neighborOffset : Neighbors) {
            Block neighbor = Block::Air;
            if (tryGetBlockAtWorld(worldX + neighborOffset[0], blockY + neighborOffset[1],
                                   worldZ + neighborOffset[2], neighbor) &&
                isAnyWater(neighbor)) {
                block = concreteFromPowder(block);
                break;
            }
        }
    }
    const Block previous = chunk->get(localX, blockY, localZ);
    if (previous == block)
        return false;
    chunk->set(localX, blockY, localZ, block);
    lightEngine.blockChanged(worldX, blockY, worldZ); // LIGHT_ENGINE
    flushLightDirty();
    const std::size_t blockIndex =
        static_cast<std::size_t>(localX + Chunk::Size * (localZ + Chunk::Size * blockY));
    blockOverrides[{chunkX, chunkZ}][blockIndex] = block;
    const ChunkPos modified{chunkX, chunkZ};
    modifiedChunks.insert(modified);
    queueChunkSave(modified);
    queueMesh({chunkX, chunkZ});

    if (localX == 0)
        queueMesh({chunkX - 1, chunkZ});
    if (localX == Chunk::Size - 1)
        queueMesh({chunkX + 1, chunkZ});
    if (localZ == 0)
        queueMesh({chunkX, chunkZ - 1});
    if (localZ == Chunk::Size - 1)
        queueMesh({chunkX, chunkZ + 1});
    // Persistent block edits may affect a future Redstone component in an adjacent cell.
    // Transient edits use a different setter and intentionally do not enqueue simulation.
    redstone.notifyBlockAndNeighbors({worldX, blockY, worldZ});
    if (onBlockChanged)
        onBlockChanged(worldX, blockY, worldZ); // WATER_FLOW
    if (isAnyWater(block)) {
        for (const auto& neighborOffset : Neighbors) {
            Block neighbor = Block::Air;
            const int neighborX = worldX + neighborOffset[0];
            const int neighborY = blockY + neighborOffset[1];
            const int neighborZ = worldZ + neighborOffset[2];
            if (tryGetBlockAtWorld(neighborX, neighborY, neighborZ, neighbor) &&
                isConcretePowderBlock(neighbor)) {
                setBlockAtWorld(neighborX, neighborY, neighborZ, concreteFromPowder(neighbor));
            }
        }
    }

    auto settleConcretePowder = [this](int x, int y, int z, Block powder) {
        int landingY = y;
        bool hardensInWater = false;
        while (landingY > 0) {
            Block below = Block::Air;
            if (!tryGetBlockAtWorld(x, landingY - 1, z, below))
                break;
            if (below == Block::Air) {
                --landingY;
                continue;
            }
            hardensInWater = isAnyWater(below);
            break;
        }

        if (landingY == y && !hardensInWater)
            return;
        const Block settledBlock = hardensInWater ? concreteFromPowder(powder) : powder;
        if (setBlockAtWorld(x, landingY, z, settledBlock) && landingY != y) {
            setBlockAtWorld(x, y, z, Block::Air);
        }
    };

    if (isConcretePowderBlock(block)) {
        settleConcretePowder(worldX, blockY, worldZ, block);
    } else if (block == Block::Air && blockY + 1 < Chunk::Height) {
        Block above = Block::Air;
        if (tryGetBlockAtWorld(worldX, blockY + 1, worldZ, above) && isConcretePowderBlock(above)) {
            settleConcretePowder(worldX, blockY + 1, worldZ, above);
        }
    }
    return true;
}

void World::updateRedstone(
    double deltaTime, const std::vector<redstone::BlockPosition>& entityProbeCells,
    const std::function<int(const redstone::BlockPosition&, Block)>& entityCount,
    const redstone::Redstone::ComparatorInput& comparatorInput) {
    // Compare the occupied cell sets so stationary entities do not continually enqueue
    // circuit work. Only cells entered or left can change pressure plate occupancy.
    std::vector<redstone::BlockPosition> currentCells = entityProbeCells;
    const auto positionLess = [](const auto& a, const auto& b) {
        if (a.x != b.x)
            return a.x < b.x;
        if (a.y != b.y)
            return a.y < b.y;
        return a.z < b.z;
    };
    std::sort(currentCells.begin(), currentCells.end(), positionLess);
    currentCells.erase(std::unique(currentCells.begin(), currentCells.end()), currentCells.end());
    std::vector<redstone::BlockPosition> changedCells;
    std::set_symmetric_difference(
        previousRedstoneEntityCells.begin(), previousRedstoneEntityCells.end(),
        currentCells.begin(), currentCells.end(), std::back_inserter(changedCells), positionLess);
    for (const auto& position : changedCells)
        redstone.notifyBlockAndNeighbors(position);
    previousRedstoneEntityCells = std::move(currentCells);
    redstone.advance(
        deltaTime, [this](int chunkX, int chunkZ) { return findChunk(chunkX, chunkZ) != nullptr; },
        [this, &entityCount, &comparatorInput](const redstone::BlockPosition& position) {
            redstone.processNeighbor(
                position,
                [this](const redstone::BlockPosition& at, Block& block) {
                    return tryGetBlockAtWorld(at.x, at.y, at.z, block);
                },
                [this](const redstone::BlockPosition& at, Block block) {
                    return setBlockAtWorld(at.x, at.y, at.z, block);
                },
                entityCount, comparatorInput);
        },
        redstone::Redstone::DefaultTickBudget, redstone::Redstone::DefaultNeighborBudget,
        [this](const redstone::BlockPosition& position, Block expected, Block target) {
            Block current = Block::Air;
            if (!tryGetBlockAtWorld(position.x, position.y, position.z, current))
                return false;
            if (current != expected || current == target)
                return true;
            return setBlockAtWorld(position.x, position.y, position.z, target);
        });
}

bool World::activateRedstoneButton(int x, int y, int z) {
    Block block = Block::Air;
    if (!tryGetBlockAtWorld(x, y, z, block) || !redstone::isRedstoneButton(block) ||
        redstone::buttonPressed(block))
        return false;
    const Block pressed = redstone::redstoneButtonBlock(redstone::buttonVariant(block),
                                                        redstone::buttonMount(block), true);
    if (!setBlockAtWorld(x, y, z, pressed))
        return false;
    const bool wooden = static_cast<int>(redstone::buttonVariant(block)) < 12;
    redstone.scheduleBlockUpdate({x, y, z}, wooden ? 30 : 20, pressed,
                                 redstone::redstoneButtonBlock(redstone::buttonVariant(block),
                                                               redstone::buttonMount(block),
                                                               false));
    return true;
}

bool World::cycleRedstoneRepeater(int x, int y, int z) {
    Block block = Block::Air;
    if (!tryGetBlockAtWorld(x, y, z, block) || !redstone::isRepeater(block))
        return false;
    return setBlockAtWorld(x, y, z, redstone::cycleRepeaterDelay(block));
}

// REDSTONE_OBSERVER_TARGET
bool World::hitRedstoneTarget(int worldX, int blockY, int worldZ, int power, int holdTicks) {
    Block block = Block::Air;
    if (!tryGetBlockAtWorld(worldX, blockY, worldZ, block) || !redstone::isTargetBlock(block))
        return false;
    const Block hit = redstone::targetBlock(std::max(1, std::min(15, power)));
    setBlockAtWorld(worldX, blockY, worldZ, hit); // (false when it already had that power)
    redstone.scheduleBlockUpdate({worldX, blockY, worldZ},
                                 static_cast<std::uint64_t>(std::max(1, holdTicks)), hit,
                                 redstone::targetBlock(0));
    return true;
}

bool World::setTransientBlockAtWorld(int worldX, int blockY, int worldZ, Block block) {
    if (blockY < 0 || blockY >= Chunk::Height)
        return false;
    const int chunkX = floorDivide(worldX, Chunk::Size);
    const int chunkZ = floorDivide(worldZ, Chunk::Size);
    Chunk* chunk = findChunk(chunkX, chunkZ);
    if (chunk == nullptr)
        return false;

    const int localX = worldX - chunkX * Chunk::Size;
    const int localZ = worldZ - chunkZ * Chunk::Size;
    if (chunk->get(localX, blockY, localZ) == block)
        return false;
    chunk->set(localX, blockY, localZ, block);
    lightEngine.blockChanged(worldX, blockY, worldZ); // LIGHT_ENGINE
    flushLightDirty();
    queueMesh({chunkX, chunkZ});
    if (localX == 0)
        queueMesh({chunkX - 1, chunkZ});
    if (localX == Chunk::Size - 1)
        queueMesh({chunkX + 1, chunkZ});
    if (localZ == 0)
        queueMesh({chunkX, chunkZ - 1});
    if (localZ == Chunk::Size - 1)
        queueMesh({chunkX, chunkZ + 1});
    return true;
}

bool World::insideRenderDistance(const ChunkPos& pos, int centerX, int centerZ) {
    // WORLD_PERF: round load area; the square's corners lie beyond the fog.
    const int dx = pos.x - centerX;
    const int dz = pos.z - centerZ;
    return dx * dx + dz * dz <= RenderRadius * RenderRadius + RenderRadius;
}

bool World::usesSimplifiedMesh(const ChunkPos& pos, int centerX, int centerZ) {
    constexpr int SimplifiedMeshRadius = 4;
    const int dx = pos.x - centerX;
    const int dz = pos.z - centerZ;
    return dx * dx + dz * dz > SimplifiedMeshRadius * SimplifiedMeshRadius;
}

void World::workerLoop() {
    while (true) {
        ChunkPos pos{};
        MeshTask meshTask{};
        bool haveMeshTask = false;
        {
            std::unique_lock<std::mutex> lock(generationMutex);
            generationCondition.wait(lock, [this] {
                return stopping || !meshTasks.empty() || !generationQueue.empty();
            });
            if (stopping)
                return;
            // Alternate when both queues have work so stale/repeated mesh rebuilds cannot
            // starve generation of the chunks the player is moving toward.
            const bool takeMesh = !meshTasks.empty() && (generationQueue.empty() || preferMeshTask);
            if (takeMesh) {
                meshTask = std::move(meshTasks.front());
                meshTasks.pop_front();
                haveMeshTask = true;
                preferMeshTask = false;
            } else {
                pos = generationQueue.front();
                generationQueue.pop_front();
                if (!meshTasks.empty())
                    preferMeshTask = true;
            }
        }
        if (haveMeshTask) {
            MeshResult result;
            result.position = meshTask.position;
            result.sequence = meshTask.sequence;
            result.simplified = meshTask.simplified;
            try {
                profile::MeshTimer meshTimer; // WORLD_PROFILE
                Chunk::buildMesh(meshTask.job, result.data, meshTask.simplified);
                if (!meshTask.simplified)
                    partitionCaveFaces(meshTask.job, result.data); // CAVE_CULL
            } catch (...) {
                continue; // the chunk keeps its previous mesh
            }
            {
                std::lock_guard<std::mutex> lock(generationMutex);
                meshResults.push_back(std::move(result));
            }
            continue;
        }

        GeneratedChunk generated;
        generated.position = pos;
        try {
            generated.chunk = std::make_unique<Chunk>(pos.x, pos.z);
            generateChunkData(*generated.chunk, worldSeed, worldGeneratorVersion);
        } catch (...) {
            generated.chunk.reset();
            generated.error = std::current_exception();
        }

        {
            std::lock_guard<std::mutex> lock(generationMutex);
            completedChunks.push_back(std::move(generated));
        }
    }
}

void World::saveLoop() {
    while (true) {
        SaveJob job{};
        {
            std::unique_lock<std::mutex> lock(saveMutex);
            saveCondition.wait(lock, [this] { return saveStopping || !saveQueue.empty(); });
            if (saveQueue.empty() && saveStopping)
                return;
            job.position = saveQueue.front();
            saveQueue.pop_front();
            auto pending = pendingSaves.find(job.position);
            if (pending != pendingSaves.end()) {
                job.edits = std::move(pending->second);
                pendingSaves.erase(pending);
            }
        }

        std::string error;
        if (!saveStore.saveChunkEdits(job.position.x, job.position.z, job.edits, error)) {
            std::cerr << "Could not save edited chunk " << job.position.x << ',' << job.position.z
                      << ": " << error << '\n';
        }
    }
}

void World::queueChunkSave(const ChunkPos& pos) {
    const auto overrides = blockOverrides.find(pos);
    if (overrides == blockOverrides.end() || overrides->second.empty() || !saveStore.enabled()) {
        return;
    }

    SaveEdits snapshot;
    snapshot.reserve(overrides->second.size());
    for (const auto& edit : overrides->second) {
        snapshot.push_back(
            {static_cast<std::uint32_t>(edit.first), static_cast<std::uint16_t>(edit.second)});
    }

    {
        std::lock_guard<std::mutex> lock(saveMutex);
        const auto pending = pendingSaves.find(pos);
        if (pending == pendingSaves.end()) {
            saveQueue.push_back(pos);
        }
        // The save worker receives immutable block snapshots, never live chunk storage.
        pendingSaves[pos] = std::move(snapshot);
    }
    saveCondition.notify_one();
}

void World::queueMesh(const ChunkPos& pos) {
    if (dirtyMeshes.insert(pos).second)
        meshQueue.push_back(pos);
}

Chunk* World::findChunk(int chunkX, int chunkZ) const {
    const auto it = chunks.find({chunkX, chunkZ});
    return it == chunks.end() ? nullptr : it->second.get();
}

// LIGHT_ENGINE: block lookup for the light rules (remembers the last chunk it was in).
Block World::lightBlock(int worldX, int y, int worldZ) const {
    static_assert(Chunk::Size == 16, "the lookup below assumes 16-block chunks");
    const int chunkX = worldX >> 4;
    const int chunkZ = worldZ >> 4;
    if (lightCacheChunk == nullptr || chunkX != lightCacheX || chunkZ != lightCacheZ) {
        const Chunk* chunk = findChunk(chunkX, chunkZ);
        if (chunk == nullptr)
            return Block::Air;
        lightCacheChunk = chunk;
        lightCacheX = chunkX;
        lightCacheZ = chunkZ;
    }
    return lightCacheChunk->get(worldX & 15, y, worldZ & 15);
}

// LIGHT_ENGINE: a copy of the light around the chunk, laid out like job.cache.
void World::fillMeshLight(Chunk::MeshJob& job) const {
    constexpr int Height = Chunk::Height;
    int span = 1;
    while (static_cast<std::size_t>(span) * static_cast<std::size_t>(span) * Height <
           job.cache.size()) {
        ++span;
    }
    const int border = (span - Chunk::Size) / 2;
    job.skyLight.assign(job.cache.size(), 15);
    job.blockLight.assign(job.cache.size(), 0);
    for (int lz = -border; lz < Chunk::Size + border; ++lz) {
        for (int lx = -border; lx < Chunk::Size + border; ++lx) {
            const std::size_t base =
                (static_cast<std::size_t>(lz + border) * static_cast<std::size_t>(span) +
                 static_cast<std::size_t>(lx + border)) * Height;
            lightEngine.column(job.chunkX * Chunk::Size + lx, job.chunkZ * Chunk::Size + lz,
                               &job.skyLight[base], &job.blockLight[base], 15);
        }
    }
}

// LIGHT_ENGINE: remesh the chunks whose light changed.
void World::flushLightDirty() {
    for (const LightEngine::ChunkKey& key : lightEngine.takeDirtyChunks()) {
        if (findChunk(key.x, key.z) != nullptr)
            queueMesh({key.x, key.z});
    }
}

Block World::getBlock(int worldX, int y, int worldZ) const {
    const int chunkX = floorDivide(worldX, Chunk::Size);
    const int chunkZ = floorDivide(worldZ, Chunk::Size);
    const Chunk* chunk = findChunk(chunkX, chunkZ);
    if (chunk == nullptr)
        return Block::Air;
    return chunk->get(worldX - chunkX * Chunk::Size, y, worldZ - chunkZ * Chunk::Size);
}

bool World::neighborsReady(const ChunkPos& pos) const {
    // WORLD_PERF
    // MESH_ASYNC: the light grid reads 4 blocks around the chunk, so the diagonal
    // chunks matter as much as the side ones.
    constexpr int offsets[8][2] = {{-1, 0},  {1, 0},  {0, -1}, {0, 1},
                                   {-1, -1}, {1, -1}, {-1, 1}, {1, 1}};
    for (const auto& offset : offsets) {
        const ChunkPos other{pos.x + offset[0], pos.z + offset[1]};
        if (findChunk(other.x, other.z) != nullptr)
            continue;
        if (insideRenderDistance(other, meshCenterX, meshCenterZ))
            return false;
    }
    return true;
}

Chunk::MeshJob World::makeMeshJob(const Chunk& chunk) const {
    // MESH_ASYNC: look up the 3x3 chunks around once; the lookup only runs on the main thread.
    const Chunk* around[3][3];
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            around[dz + 1][dx + 1] =
                (dx == 0 && dz == 0) ? &chunk : findChunk(chunk.x + dx, chunk.z + dz);
        }
    }
    const int baseX = (chunk.x - 1) * Chunk::Size;
    const int baseZ = (chunk.z - 1) * Chunk::Size;
    static_assert(Chunk::Size == 16, "the lookup below assumes 16-block chunks");
    Chunk::MeshJob job = chunk.makeMeshJob([&around, baseX, baseZ](int worldX, int y, int worldZ) -> Block {
        const int relativeX = worldX - baseX;
        const int relativeZ = worldZ - baseZ;
        const int offsetX = relativeX >> 4;
        const int offsetZ = relativeZ >> 4;
        if (offsetX < 0 || offsetX > 2 || offsetZ < 0 || offsetZ > 2)
            return Block::Air;
        const Chunk* other = around[offsetZ][offsetX];
        if (other == nullptr)
            return Block::Air;
        return other->get(relativeX & 15, y, relativeZ & 15);
    });
    fillMeshLight(job); // LIGHT_ENGINE
    return job;
}

void World::rebuildMesh(Chunk& chunk) const {
    profile::MeshTimer meshTimer; // WORLD_PROFILE
    // WORLD_PERF: look up the 3x3 chunks around once, not once per block.
    const Chunk* around[3][3];
    for (int dz = -1; dz <= 1; ++dz) {
        for (int dx = -1; dx <= 1; ++dx) {
            around[dz + 1][dx + 1] =
                (dx == 0 && dz == 0) ? &chunk : findChunk(chunk.x + dx, chunk.z + dz);
        }
    }
    const int baseX = (chunk.x - 1) * Chunk::Size;
    const int baseZ = (chunk.z - 1) * Chunk::Size;
    chunk.rebuildMesh([&around, baseX, baseZ](int worldX, int y, int worldZ) -> Block {
        // MESH_FAST: Chunk::Size is 16, so a shift is a floor division by 16 and a mask is
        // the matching remainder (also for negative offsets).
        static_assert(Chunk::Size == 16, "the lookup below assumes 16-block chunks");
        const int relativeX = worldX - baseX;
        const int relativeZ = worldZ - baseZ;
        const int offsetX = relativeX >> 4;
        const int offsetZ = relativeZ >> 4;
        if (offsetX < 0 || offsetX > 2 || offsetZ < 0 || offsetZ > 2)
            return Block::Air;
        const Chunk* other = around[offsetZ][offsetX];
        if (other == nullptr)
            return Block::Air;
        return other->get(relativeX & 15, y, relativeZ & 15);
    });
}
