#pragma once

#include "EndChunk.hpp"

namespace end_dim {

// Must stay in the same order as TEXTURES in generate_atlas.py.
enum class TextureTile : int {
    None = -1,
    EndStone,
    Obsidian,
    Bedrock,
    ChorusPlant,
    ChorusFlower,
    ChorusFlowerDead,
    PurpurBlock,
    PurpurPillar,
    PurpurPillarTop,
    EndStoneBricks,
    MagentaGlass,
    EndRod,
    ChestLeftTop,
    ChestLeftSide,
    ChestLeftFront,
    ChestRightTop,
    ChestRightSide,
    ChestRightFront,
    DestroyStage0,
    DestroyStage1,
    DestroyStage2,
    DestroyStage3,
    DestroyStage4,
    DestroyStage5,
    DestroyStage6,
    DestroyStage7,
    DestroyStage8,
    DestroyStage9,
    Ladder,   // block/ladder.png (after the destroy stages: keeps every older tile number)
    Count
};

inline constexpr int TextureAtlasColumns = 5;
inline constexpr int TextureAtlasRows =
    (static_cast<int>(TextureTile::Count) + TextureAtlasColumns - 1)
    / TextureAtlasColumns;

inline TextureTile textureForBlock(Block block) {
    if (isLadder(block)) return TextureTile::Ladder;
    if (isStairs(block)) return isBrickStairs(block) ? TextureTile::EndStoneBricks : TextureTile::PurpurBlock;
    if (isSlab(block)) return block == Block::EndStoneBrickSlab ? TextureTile::EndStoneBricks : TextureTile::PurpurBlock;
    if (isRod(block)) return TextureTile::EndRod;
    switch (block) {
    case Block::EndStone: return TextureTile::EndStone;
    case Block::Obsidian: return TextureTile::Obsidian;
    case Block::Bedrock: return TextureTile::Bedrock;
    case Block::ChorusPlant: return TextureTile::ChorusPlant;
    case Block::ChorusFlower: return TextureTile::ChorusFlower;
    case Block::ChorusFlowerDead: return TextureTile::ChorusFlowerDead;
    case Block::PurpurBlock: return TextureTile::PurpurBlock;
    case Block::PurpurPillar: return TextureTile::PurpurPillar;
    case Block::EndStoneBricks: return TextureTile::EndStoneBricks;
    case Block::MagentaGlass: return TextureTile::MagentaGlass;
    case Block::EndRod: return TextureTile::EndRod;
    case Block::Chest: return TextureTile::ChestLeftSide;
    case Block::PurpurPillarX:
    case Block::PurpurPillarZ: return TextureTile::PurpurPillar;
    default: break;   // slabs, stairs and rods are decided above
    case Block::Air:
    case Block::EndGateway: return TextureTile::None;   // the game draws the portal itself
    }
    return TextureTile::None;
}

// Face order matches the mesher: 0 = -x, 1 = +x, 2 = top, 3 = bottom, 4 = -z, 5 = +z.
inline TextureTile textureForBlockFace(Block block, int face) {
    if ((block == Block::PurpurPillar && (face == 2 || face == 3))
        || (block == Block::PurpurPillarX && (face == 0 || face == 1))
        || (block == Block::PurpurPillarZ && (face == 4 || face == 5))) {
        return TextureTile::PurpurPillarTop;
    }
    return textureForBlock(block);
}

inline TextureTile destroyStageTexture(int stage) {
    if (stage < 0 || stage > 9) return TextureTile::None;
    return static_cast<TextureTile>(
        static_cast<int>(TextureTile::DestroyStage0) + stage);
}

}
