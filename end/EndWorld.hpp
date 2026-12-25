#pragma once

#include "EndChunk.hpp"

#include <array>
#include <cstdint>

namespace end_dim {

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

// One obsidian tower on the ring around the main island. The dragon fight
// will place an end crystal on top of each one (x, height + 1, z).
struct Pillar {
    int x;
    int z;
    int radius;
    int height;   // y of the topmost obsidian block; a bedrock cap sits on it
    // Block y where the end crystal stands (on the bedrock cap).
    int crystalY() const { return height + 2; }
};

// An end gateway: bedrock frame around a portal block. `x, y, z` is the portal block.
struct GatewayInfo {
    int x;
    int y;
    int z;
};

struct GatewayBlock {
    int x;
    int y;
    int z;
    Block block;
};

class World {
public:
    static constexpr int IslandTop = 64;           // y of the flat centre; hills rise/fall around it
    static constexpr int MainIslandRadius = 52;    // average radius in blocks
    static constexpr int PillarCount = 10;
    static constexpr int PillarRingRadius = 42;
    // Bedrock exit podium at 0,0 (where the dragon lands): every column with
    // x*x + z*z <= PodiumRadiusSquared belongs to it.
    static constexpr int PodiumRadiusSquared = 12;
    static constexpr int PodiumBasinRadiusSquared = 6;   // the sunken inner part
    static constexpr int OuterIslandStart = 1000;  // outer islands begin this far out
    // Twenty gateways float on a ring of this radius around the main island; each
    // leads to its own island out past OuterIslandStart, with a gateway back.
    static constexpr int GatewayCount = 20;
    static constexpr int GatewayRingRadius = 96;
    static constexpr int GatewayHeight = 75;
    static constexpr int GatewayIslandRadius = 26;

    explicit World(std::uint64_t seed = 1337) : worldSeed(seed) {}
    std::uint64_t seed() const { return worldSeed; }

    static std::array<Pillar, PillarCount> pillars();
    // gatewaysOpen: how many of the twenty gateways exist yet (the first opens
    // when the dragon dies); both ends of each one are built into the chunk.
    static void generateChunkData(Chunk& chunk, std::uint64_t seed, int gatewaysOpen = 0);
    static GatewayInfo gatewayMain(int index);                       // on the ring
    static GatewayInfo gatewayExit(int index, std::uint64_t seed);   // on its island
    // The eight blocks of one gateway: five bedrock (a plus) under the portal, two
    // portal blocks one above the other (so a player fits inside), and a bedrock cap.
    // `gateway` is the lower portal block; the upper one is at y + 1.
    static std::array<GatewayBlock, 8> gatewayBlocks(GatewayInfo gateway);
    // Where you arrive on the island when you step into gateway `index`...
    static SpawnPoint gatewayLanding(int index, std::uint64_t seed);
    // ...and where you come back to (on top of the ring gateway).
    static SpawnPoint gatewayReturn(int index);
    // y of the island surface in this column, or -1 when the column is void.
    static int surfaceHeightAt(int worldX, int worldZ, std::uint64_t seed);
    // A safe place to stand: y is the first air block above the island.
    static SpawnPoint findSpawnPoint(std::uint64_t seed);
    // The End has no day and night: one fixed dark purple sky.
    static FogColor skyColor();

private:
    std::uint64_t worldSeed;
};

}
