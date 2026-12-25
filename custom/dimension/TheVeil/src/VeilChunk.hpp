#pragma once

#include <cstddef>
#include <vector>

namespace veil_dim {

enum class Block : unsigned char {
    Air = 0,
    Veilstone,
    VeilSoil,
    AshenStone,
    VeilGravel,
    PaleVeilWater,
    VeilWood,
    WitheredLeaves,
    VeilRoots,
    HollowMossStone,
    ForgottenBricks,
    CrackedVeilstone,
    VeilSeal,
    VeilStair,
    BrokenVeilstone,
    ScorchedVeilstone,
    BlueVeinStone,
    FracturedVeilstone,
    AncientFootprints,
    EchoStoneT,
    EchoStoneH,
    EchoStoneE,
    EchoStoneV,
    EchoStoneI,
    EchoStoneL,
    EchoStoneEVariant
};

inline bool isLiquid(Block block) { return block == Block::PaleVeilWater; }

inline bool isEmissive(Block block) { return block == Block::BlueVeinStone; }

inline bool isFracturedPlainsBlock(Block block) {
    return block >= Block::BrokenVeilstone
        && block <= Block::AncientFootprints;
}

inline bool isPlant(Block block) {
    return block == Block::VeilRoots;
}

inline bool isSolidBlock(Block block) {
    return block != Block::Air && !isLiquid(block) && !isPlant(block);
}

inline bool isTargetable(Block block) {
    return block != Block::Air && !isLiquid(block);
}

const char* textureFile(Block block);
bool isEchoStone(Block block);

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
