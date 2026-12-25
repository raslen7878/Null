#pragma once

#include "NetherChunk.hpp"

namespace nether {

inline constexpr int LavaFrameCount = 40;   // NETHER_LAVA_ANIM

enum class TextureTile : int {
    None = -1,
    Netherrack,
    NetherQuartzOre,
    SoulSand,
    Bedrock,
    SoulSoil,
    Glowstone,
    NetherGoldOre,
    Lava,
    Gravel,
    BasaltSide,
    BasaltTop,
    Blackstone,
    BlackstoneTop,
    WarpedNyliumTop,
    WarpedNyliumSide,
    WarpedStem,
    WarpedStemTop,
    WarpedWartBlock,
    Shroomlight,
    WarpedFungus,
    WarpedRoots,
    NetherSprouts,
    TwistingVines,
    TwistingVinesPlant,
    CrimsonNyliumTop,
    CrimsonNyliumSide,
    CrimsonStem,
    CrimsonStemTop,
    NetherWartBlock,
    CrimsonFungus,
    CrimsonRoots,
    AncientDebrisSide,
    AncientDebrisTop,
    Magma,
    NetherBricks,
    BoneBlockSide,
    BoneBlockTop,
    SpawnerCage,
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
    SoulFireFrame0,
    SoulFire = SoulFireFrame0,
    SoulFireFrame1,
    SoulFireFrame2,
    SoulFireFrame3,
    SoulFireFrame4,
    SoulFireFrame5,
    SoulFireFrame6,
    SoulFireFrame7,
    SoulFireFrame8,
    SoulFireFrame9,
    SoulFireFrame10,
    SoulFireFrame11,
    SoulFireFrame12,
    SoulFireFrame13,
    SoulFireFrame14,
    SoulFireFrame15,
    SoulFireFrame16,
    SoulFireFrame17,
    SoulFireFrame18,
    SoulFireFrame19,
    SoulFireFrame20,
    SoulFireFrame21,
    SoulFireFrame22,
    SoulFireFrame23,
    SoulFireFrame24,
    SoulFireFrame25,
    SoulFireFrame26,
    SoulFireFrame27,
    SoulFireFrame28,
    SoulFireFrame29,
    SoulFireFrame30,
    SoulFireFrame31,
    LavaFrame0,   // NETHER_LAVA_ANIM: LavaFrameCount animation tiles start here
    Count = LavaFrame0 + LavaFrameCount
};

inline constexpr int TextureAtlasColumns = 5;
inline constexpr int TextureAtlasRows =
    (static_cast<int>(TextureTile::Count) + TextureAtlasColumns - 1)
    / TextureAtlasColumns;

// Soul fire is animated: its frames are consecutive tiles at the end of the atlas.
inline constexpr int SoulFireFrameCount = 32;
inline constexpr int SoulFireFrameBase =
    static_cast<int>(TextureTile::SoulFireFrame0);
inline constexpr float SoulFireFramesPerSecond = 20.00f;
inline constexpr int LavaFrameBase = static_cast<int>(TextureTile::LavaFrame0);   // NETHER_LAVA_ANIM
inline constexpr float LavaFramesPerSecond = 20.0f;

inline TextureTile textureForBlock(Block block) {
    switch (block) {
    case Block::Netherrack: return TextureTile::Netherrack;
    case Block::NetherQuartzOre: return TextureTile::NetherQuartzOre;
    case Block::SoulSand: return TextureTile::SoulSand;
    case Block::Bedrock: return TextureTile::Bedrock;
    case Block::SoulSoil: return TextureTile::SoulSoil;
    case Block::Glowstone: return TextureTile::Glowstone;
    case Block::NetherGoldOre: return TextureTile::NetherGoldOre;
    case Block::Lava: return TextureTile::Lava;
    case Block::LavaFlow1:   // NETHER_LAVA_FLOW
    case Block::LavaFlow2:
    case Block::LavaFlow3:
    case Block::LavaFall: return TextureTile::Lava;
    case Block::Gravel: return TextureTile::Gravel;
    case Block::Basalt: return TextureTile::BasaltSide;
    case Block::Blackstone: return TextureTile::Blackstone;
    case Block::WarpedNylium: return TextureTile::WarpedNyliumSide;
    case Block::WarpedStem: return TextureTile::WarpedStem;
    case Block::WarpedWartBlock: return TextureTile::WarpedWartBlock;
    case Block::Shroomlight: return TextureTile::Shroomlight;
    case Block::WarpedFungus: return TextureTile::WarpedFungus;
    case Block::WarpedRoots: return TextureTile::WarpedRoots;
    case Block::NetherSprouts: return TextureTile::NetherSprouts;
    case Block::TwistingVines: return TextureTile::TwistingVines;
    case Block::TwistingVinesPlant: return TextureTile::TwistingVinesPlant;
    case Block::CrimsonNylium: return TextureTile::CrimsonNyliumSide;
    case Block::CrimsonStem: return TextureTile::CrimsonStem;
    case Block::NetherWartBlock: return TextureTile::NetherWartBlock;
    case Block::CrimsonFungus: return TextureTile::CrimsonFungus;
    case Block::CrimsonRoots: return TextureTile::CrimsonRoots;
    case Block::AncientDebris: return TextureTile::AncientDebrisSide;
    case Block::MagmaBlock: return TextureTile::Magma;
    case Block::NetherBricks: return TextureTile::NetherBricks;
    case Block::BoneBlock:
    case Block::BoneBlockX:
    case Block::BoneBlockZ: return TextureTile::BoneBlockSide;
    case Block::SoulFire: return TextureTile::SoulFire;
    case Block::BlazeSpawner: return TextureTile::SpawnerCage;
    case Block::Air: return TextureTile::None;
    }
    return TextureTile::None;
}

// Face order matches the mesher: 0 = -x, 1 = +x, 2 = top, 3 = bottom, 4 = -z, 5 = +z.
inline TextureTile textureForBlockFace(Block block, int face) {
    const bool topOrBottom = face == 2 || face == 3;
    if (block == Block::Basalt && topOrBottom) return TextureTile::BasaltTop;
    if (block == Block::Blackstone && topOrBottom) return TextureTile::BlackstoneTop;
    if (block == Block::WarpedStem && topOrBottom) return TextureTile::WarpedStemTop;
    if (block == Block::CrimsonStem && topOrBottom) return TextureTile::CrimsonStemTop;
    if (block == Block::AncientDebris && topOrBottom) return TextureTile::AncientDebrisTop;
    // Bone blocks: the two end faces of the bone's axis show the top texture.
    if (block == Block::BoneBlock && topOrBottom) return TextureTile::BoneBlockTop;
    if (block == Block::BoneBlockX && (face == 0 || face == 1)) return TextureTile::BoneBlockTop;
    if (block == Block::BoneBlockZ && (face == 4 || face == 5)) return TextureTile::BoneBlockTop;
    if (block == Block::CrimsonNylium) {
        if (face == 2) return TextureTile::CrimsonNyliumTop;
        if (face == 3) return TextureTile::Netherrack;
    }
    if (block == Block::WarpedNylium) {
        if (face == 2) return TextureTile::WarpedNyliumTop;
        if (face == 3) return TextureTile::Netherrack;
    }
    return textureForBlock(block);
}

inline TextureTile destroyStageTexture(int stage) {
    if (stage < 0 || stage > 9) return TextureTile::None;
    return static_cast<TextureTile>(
        static_cast<int>(TextureTile::DestroyStage0) + stage);
}

}
