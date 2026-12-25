#pragma once

#include <cstddef>
#include <vector>

namespace nether {

enum class Block : unsigned char {
    Air = 0,
    Netherrack,
    NetherQuartzOre,
    SoulSand,
    Bedrock,
    SoulSoil,
    Glowstone,
    NetherGoldOre,
    Lava,
    Gravel,
    Basalt,
    Blackstone,
    WarpedNylium,
    WarpedStem,
    WarpedWartBlock,
    Shroomlight,
    WarpedFungus,
    WarpedRoots,
    NetherSprouts,
    TwistingVines,       // the growing tip of a twisting vine
    TwistingVinesPlant,  // the body below the tip
    CrimsonNylium,
    CrimsonStem,
    NetherWartBlock,
    CrimsonFungus,
    CrimsonRoots,
    AncientDebris,
    MagmaBlock,
    NetherBricks,
    BoneBlock,   // axis along y: end faces on top and bottom
    BoneBlockX,  // axis along x
    BoneBlockZ,  // axis along z
    SoulFire,    // blue flame standing on soul sand / soul soil
    BlazeSpawner, // iron cage on a pedestal in the towers of the Nether Fortress
    LavaFlow1,   // NETHER_LAVA_FLOW: flowing lava, 1 = strongest
    LavaFlow2,
    LavaFlow3,
    LavaFall     // falling lava
};

inline bool isFlowingLava(Block block) {   // NETHER_LAVA_FLOW
    return block == Block::LavaFlow1 || block == Block::LavaFlow2
        || block == Block::LavaFlow3 || block == Block::LavaFall;
}
inline bool isLiquid(Block block) { return block == Block::Lava || isFlowingLava(block); }
inline int lavaFlowLevel(Block block) {   // 1..3, 0 for anything else
    return block == Block::LavaFlow1 ? 1 : block == Block::LavaFlow2 ? 2
        : block == Block::LavaFlow3 ? 3 : 0;
}
inline Block makeLavaFlow(int level) {
    return level <= 1 ? Block::LavaFlow1 : level == 2 ? Block::LavaFlow2 : Block::LavaFlow3;
}
// Cross-shaped vegetation: no collision, breaks instantly, never hides a face.
inline bool isPlant(Block block) {
    return block == Block::WarpedFungus || block == Block::WarpedRoots
        || block == Block::NetherSprouts || block == Block::TwistingVines
        || block == Block::TwistingVinesPlant || block == Block::CrimsonFungus
        || block == Block::CrimsonRoots || block == Block::SoulFire;
}
// Full blocks that collide with the player and hide the faces next to them.
inline bool isSolidBlock(Block block) {
    return block != Block::Air && !isLiquid(block) && !isPlant(block);
}
// Anything the player can aim at and mine (everything except air and liquids).
inline bool isTargetable(Block block) {
    return block != Block::Air && !isLiquid(block);
}
inline bool emitsLight(Block block) {
    return block == Block::Glowstone || isLiquid(block)
        || block == Block::Shroomlight || block == Block::MagmaBlock
        || block == Block::SoulFire || block == Block::BlazeSpawner;
}
// Seconds it takes to mine a block by hand. Plants break instantly.
inline float breakDurationFor(Block block) {
    if (isPlant(block)) return 0.0f;
    if (block == Block::AncientDebris) return 3.5f;
    if (block == Block::BlazeSpawner) return 2.5f;
    return 0.9f;
}

class Chunk {
public:
    static constexpr int Size = 16;
    static constexpr int Height = 128;

    Chunk(int chunkX, int chunkZ);

    int chunkX() const { return x; }
    int chunkZ() const { return z; }

    Block get(int localX, int y, int localZ) const;
    bool set(int localX, int y, int localZ, Block block);

private:
    int x;
    int z;
    std::vector<Block> blocks;

    static bool inBounds(int localX, int y, int localZ);
    static std::size_t index(int localX, int y, int localZ);
};

}
