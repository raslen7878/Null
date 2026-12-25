#include "VeilChunk.hpp"

namespace veil_dim {

const char* textureFile(Block block) {
    switch (block) {
    case Block::Veilstone: return "Veilstone_Base.png";
    case Block::VeilSoil: return "Veil_Soil.png";
    case Block::AshenStone: return "Ashen_Stone.png";
    case Block::VeilGravel: return "Veil_Gravel.png";
    case Block::PaleVeilWater: return "Pale_Veil_Water.png";
    case Block::VeilWood: return "Veil_Wood.png";
    case Block::WitheredLeaves: return "Withered_Leaves.png";
    case Block::VeilRoots: return "Veil_Roots.png";
    case Block::HollowMossStone: return "Hollow_Moss_Stone.png";
    case Block::ForgottenBricks: return "Forgotten_Bricks.png";
    case Block::CrackedVeilstone: return "Cracked_Veilstone.png";
    case Block::VeilSeal: return "Veil_Seal.png";
    case Block::VeilStair: return "Veil_Stair.png";
    case Block::BrokenVeilstone: return "Broken_Veilstone.png";
    case Block::ScorchedVeilstone: return "Scorched_Veilstone.png";
    case Block::BlueVeinStone: return "Blue_Vein_Stone.png";
    case Block::FracturedVeilstone: return "Fractured_Veilstone.png";
    case Block::AncientFootprints: return "Ancient_Footprints.png";
    case Block::EchoStoneT: return "Echo_Stone_T.png";
    case Block::EchoStoneH: return "Echo_Stone_H.png";
    case Block::EchoStoneE: return "Echo_Stone_E.png";
    case Block::EchoStoneV: return "Echo_Stone_V.png";
    case Block::EchoStoneI: return "Echo_Stone_I.png";
    case Block::EchoStoneL: return "Echo_Stone_L.png";
    case Block::EchoStoneEVariant: return "Echo_Stone_E.png";
    case Block::Air: return "";
    }
    return "";
}

bool isEchoStone(Block block) {
    return block >= Block::EchoStoneT && block <= Block::EchoStoneEVariant;
}

Chunk::Chunk(int chunkX, int chunkZ)
    : x(chunkX), z(chunkZ),
      blocks(static_cast<std::size_t>(Size) * Height * Size, Block::Air) {}

bool Chunk::inBounds(int localX, int y, int localZ) {
    return localX >= 0 && localX < Size && y >= 0 && y < Height
        && localZ >= 0 && localZ < Size;
}

std::size_t Chunk::index(int localX, int y, int localZ) {
    return (static_cast<std::size_t>(y) * Size + localZ) * Size + localX;
}

Block Chunk::get(int localX, int y, int localZ) const {
    if (!inBounds(localX, y, localZ)) return Block::Air;
    return blocks[index(localX, y, localZ)];
}

bool Chunk::set(int localX, int y, int localZ, Block block) {
    if (!inBounds(localX, y, localZ)) return false;
    blocks[index(localX, y, localZ)] = block;
    return true;
}

}
