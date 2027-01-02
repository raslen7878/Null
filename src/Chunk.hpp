#pragma once

#include <GL/glew.h>

#include "DyeColor.hpp"
#include "Math.hpp"
#include "NetherTextureAtlas.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <vector>

inline constexpr int ShapedFamilyCountForBlockIds = 40;
inline constexpr int ShapedStatesPerFamilyForBlockIds = 12;
inline constexpr int ShapedAppendedFamilyCountForBlockIds = 3;
inline constexpr int ShapedExtraFamilyCountForBlockIds = 2;

enum class Block : std::uint16_t {
    Air = 0,
    Grass = 1,
    Dirt = 2,
    Stone = 3,
    Sand = 4,
    Wood = 5,
    Leaves = 6,
    Deepslate = 7,
    CraftingTable = 8,
    JungleLog = 9,
    JungleLeaves = 10,
    AcaciaLog = 11,
    AcaciaLeaves = 12,
    Cobblestone = 13,
    CoalOre = 14,
    IronOre = 15,
    DeepslateCoalOre = 16,
    DeepslateIronOre = 17,
    Gravel = 18,
    Bedrock = 19,
    DiamondOre = 20,
    DeepslateDiamondOre = 21,
    Furnace = 22,
    LitFurnace = 23,
    Glass = 24,
    Chest = 25,
    DirtPath = 26,
    Cactus = 27,
    ShortGrass = 28,
    TallGrass = 29,    // lower half of a 2-block plant
    TallGrassTop = 30, // upper half
    Dandelion = 31,
    Poppy = 32,
    // BIOME_EXPANSION_V8: plants must stay contiguous (isPlantBlock is a range).
    Fern = 33,
    DeadBush = 34,
    AzureBluet = 35,
    OxeyeDaisy = 36,
    Cornflower = 37,
    RedTulip = 38,
    Allium = 39,
    Snow = 40,
    SnowyGrass = 41,
    Podzol = 42,
    CoarseDirt = 43,
    SpruceLog = 44,
    SpruceLeaves = 45,
    BirchLog = 46,
    BirchLeaves = 47,
    CherryLog = 48,
    CherryLeaves = 49,
    Sandstone = 50,
    RedSand = 51,
    Terracotta = 52,
    OrangeTerracotta = 53,
    YellowTerracotta = 54,
    WhiteTerracotta = 55,
    RedTerracotta = 56,
    BrownTerracotta = 57,
    LightGrayTerracotta = 58,
    // BIOME_EXPANSION_V9: these plants form a second contiguous range (see
    // isPlantBlock). Every tall plant keeps its top half at bottom + 1.
    MossyCobblestone = 59,
    LargeFern = 60,
    LargeFernTop = 61,
    LilyOfTheValley = 62,
    PinkTulip = 63,
    OrangeTulip = 64,
    WhiteTulip = 65,
    Lilac = 66,
    LilacTop = 67,
    Peony = 68,
    PeonyTop = 69,
    RoseBush = 70,
    RoseBushTop = 71,
    Sunflower = 72,
    SunflowerTop = 73,
    // BIOME_SNOW_LAYER: one layer of snow, 2/16 high, no collision.
    SnowLayer = 74,
    // WATER_TILE: inert until generation/meshing use it.
    Water = 75,
    // SEAGRASS: plants in water cells (ids must stay contiguous).
    Seagrass = 76,
    TallSeagrass = 77,    // bottom half
    TallSeagrassTop = 78, // top half, always bottom + 1
    // BED: foot / head x facing (the facing points from the foot to the head)
    BedFootNorth = 79,
    BedFootEast = 80,
    BedFootSouth = 81,
    BedFootWest = 82,
    BedHeadNorth = 83,
    BedHeadEast = 84,
    BedHeadSouth = 85,
    BedHeadWest = 86,
    // FIRE: drawn like a plant (see isPlantBlock)
    Fire = 87,
    CopperOre = 88,
    DeepslateCopperOre = 89,
    GoldOre = 90,
    DeepslateGoldOre = 91,
    // WATER_FLOW: flowing water (level 1 = strongest ... 7), then falling water.
    WaterFlow1,
    WaterFlow2,
    WaterFlow3,
    WaterFlow4,
    WaterFlow5,
    WaterFlow6,
    WaterFlow7,
    WaterFall,
    Farmland,
    MoistFarmland,
    WheatStage0,
    WheatStage1,
    WheatStage2,
    WheatStage3,
    WheatStage4,
    WheatStage5,
    WheatStage6,
    WheatStage7,
    CarrotStage0,
    CarrotStage1,
    CarrotStage2,
    CarrotStage3,
    CarrotStage4,
    CarrotStage5,
    CarrotStage6,
    CarrotStage7,
    PotatoStage0,
    PotatoStage1,
    PotatoStage2,
    PotatoStage3,
    PotatoStage4,
    PotatoStage5,
    PotatoStage6,
    PotatoStage7,
    // DRIPSTONE: appended last so saved worlds keep their block ids. The four
    // pointed blocks are drawn like plants (see isPointedDripstone / isPlantBlock).
    DripstoneBlock,
    PointedDripstoneUpTip,
    PointedDripstoneUpFrustum, // stalagmites
    PointedDripstoneDownTip,
    PointedDripstoneDownFrustum, // stalactites
    // GEODES: appended last so saved worlds keep their block ids. The four buds are
    // drawn like plants (see isAmethystBud / isPlantBlock).
    AmethystBlock,
    BuddingAmethyst,
    Calcite,
    SmoothBasalt,
    SmallAmethystBud,
    MediumAmethystBud,
    LargeAmethystBud,
    AmethystCluster,
    // SEA_FLOOR: appended last so saved worlds keep their block ids. Kelp .. HornCoralFan
    // are plants standing in water cells (see isSeaFloorPlant).
    Clay,
    TubeCoralBlock,
    BrainCoralBlock,
    BubbleCoralBlock,
    FireCoralBlock,
    HornCoralBlock,
    Kelp,
    KelpPlant,
    SeaPickle,
    TubeCoral,
    BrainCoral,
    BubbleCoral,
    FireCoral,
    HornCoral,
    TubeCoralFan,
    BrainCoralFan,
    BubbleCoralFan,
    FireCoralFan,
    HornCoralFan,
    // DRIPSTONE_V2: appended last so saved worlds keep their block ids. The other
    // five shapes of pointed dripstone, drawn like plants (see isPointedDripstone).
    PointedDripstoneUpTipMerge,
    PointedDripstoneUpMiddle,
    PointedDripstoneUpBase,
    PointedDripstoneDownTipMerge,
    PointedDripstoneDownMiddle,
    PointedDripstoneDownBase,
    // SWAMP: appended so saved block ids remain stable.
    LilyPad,
    Vine,
    // SNOWY_PLAINS: appended so saved block ids remain stable.
    Ice,
    // BIRCH_BUILDING: appended to keep saved block IDs stable.
    BirchPlanks,
    LeafLitter,
    Bush,
    // BEE: appended so saved block IDs stay stable.
    BeeNest,
    // SPRING_PLANTS: appended so saved block IDs stay stable.
    CactusFlower,
    FireflyBush,
    SugarCane,
    SweetBerryBush0,
    SweetBerryBush1,
    SweetBerryBush2,
    SweetBerryBush3,
    Wildflowers,
    // TAIGA_DECOR: appended so saved block IDs remain stable.
    RedMushroom,
    BrownMushroom,
    DarkOakLog,
    DarkOakLeaves,
    DarkOakPlanks,
    BrownMushroomBlock,
    RedMushroomBlock,
    MushroomStem,
    MushroomBlockInside,
    DriedKelpBlock,
    MudBlock,
    BrickBlock,
    FlowerPot,
    OakDoorBottomNorthClosed,
    OakDoorBottomEastClosed,
    OakDoorBottomSouthClosed,
    OakDoorBottomWestClosed,
    OakDoorBottomNorthOpen,
    OakDoorBottomEastOpen,
    OakDoorBottomSouthOpen,
    OakDoorBottomWestOpen,
    OakDoorTopNorthClosed,
    OakDoorTopEastClosed,
    OakDoorTopSouthClosed,
    OakDoorTopWestClosed,
    OakDoorTopNorthOpen,
    OakDoorTopEastOpen,
    OakDoorTopSouthOpen,
    OakDoorTopWestOpen,
    OakTrapdoorNorthClosed,
    OakTrapdoorEastClosed,
    OakTrapdoorSouthClosed,
    OakTrapdoorWestClosed,
    OakTrapdoorNorthOpen,
    OakTrapdoorEastOpen,
    OakTrapdoorSouthOpen,
    OakTrapdoorWestOpen,
    CopperBlock,
    ExposedCopperBlock,
    WeatheredCopperBlock,
    OxidizedCopperBlock,
    CutCopperBlock,
    ExposedCutCopperBlock,
    WeatheredCutCopperBlock,
    OxidizedCutCopperBlock,
    ChiseledCopperBlock,
    ExposedChiseledCopperBlock,
    WeatheredChiseledCopperBlock,
    OxidizedChiseledCopperBlock,
#define DYED_BED_STATES(name)                                                                      \
    name##BedFootNorth, name##BedFootEast, name##BedFootSouth, name##BedFootWest,                  \
        name##BedHeadNorth, name##BedHeadEast, name##BedHeadSouth, name##BedHeadWest,
    DYED_BED_STATES(White) DYED_BED_STATES(Orange) DYED_BED_STATES(Magenta)
        DYED_BED_STATES(LightBlue) DYED_BED_STATES(Yellow) DYED_BED_STATES(Lime)
            DYED_BED_STATES(Pink) DYED_BED_STATES(Gray) DYED_BED_STATES(LightGray)
                DYED_BED_STATES(Cyan) DYED_BED_STATES(Purple) DYED_BED_STATES(Blue)
                    DYED_BED_STATES(Brown) DYED_BED_STATES(Green) DYED_BED_STATES(Red)
                        DYED_BED_STATES(Black)
#undef DYED_BED_STATES
                            StrippedOakLog,
    StrippedJungleLog,
    StrippedAcaciaLog,
    StrippedSpruceLog,
    StrippedBirchLog,
    StrippedCherryLog,
    StrippedDarkOakLog,
    DiamondBlock,
    CoalBlock,
    IronBlock,
    RawIronBlock,
    IronBars,
    IronChain,
    WhiteConcrete,
    OrangeConcrete,
    MagentaConcrete,
    LightBlueConcrete,
    YellowConcrete,
    LimeConcrete,
    PinkConcrete,
    GrayConcrete,
    LightGrayConcrete,
    CyanConcrete,
    PurpleConcrete,
    BlueConcrete,
    BrownConcrete,
    GreenConcrete,
    RedConcrete,
    BlackConcrete,
    WhiteConcretePowder,
    OrangeConcretePowder,
    MagentaConcretePowder,
    LightBlueConcretePowder,
    YellowConcretePowder,
    LimeConcretePowder,
    PinkConcretePowder,
    GrayConcretePowder,
    LightGrayConcretePowder,
    CyanConcretePowder,
    PurpleConcretePowder,
    BlueConcretePowder,
    BrownConcretePowder,
    GreenConcretePowder,
    RedConcretePowder,
    BlackConcretePowder,
    // WOOD_DOORS: appended after the last block so saved block ids stay valid.
    SprucePlanks,
    MangrovePlanks,
    CherryPlanks,
    PaleOakPlanks,
    BambooPlanks,
    CrimsonPlanks,
    WarpedPlanks,
    PoplarPlanks,
#define WOOD_DOOR_STATES(name)                                                                     \
    name##DoorBottomNorthClosed, name##DoorBottomEastClosed, name##DoorBottomSouthClosed,          \
        name##DoorBottomWestClosed, name##DoorBottomNorthOpen, name##DoorBottomEastOpen,           \
        name##DoorBottomSouthOpen, name##DoorBottomWestOpen, name##DoorTopNorthClosed,             \
        name##DoorTopEastClosed, name##DoorTopSouthClosed, name##DoorTopWestClosed,                \
        name##DoorTopNorthOpen, name##DoorTopEastOpen, name##DoorTopSouthOpen,                     \
        name##DoorTopWestOpen,
#define WOOD_TRAPDOOR_STATES(name)                                                                 \
    name##TrapdoorNorthClosed, name##TrapdoorEastClosed, name##TrapdoorSouthClosed,                \
        name##TrapdoorWestClosed, name##TrapdoorNorthOpen, name##TrapdoorEastOpen,                 \
        name##TrapdoorSouthOpen, name##TrapdoorWestOpen,
    WOOD_DOOR_STATES(Spruce) WOOD_DOOR_STATES(Birch) WOOD_DOOR_STATES(Jungle)
        WOOD_DOOR_STATES(Acacia) WOOD_DOOR_STATES(DarkOak) WOOD_DOOR_STATES(Mangrove)
            WOOD_DOOR_STATES(Cherry) WOOD_DOOR_STATES(PaleOak) WOOD_DOOR_STATES(Bamboo)
                WOOD_DOOR_STATES(Crimson) WOOD_DOOR_STATES(Warped) WOOD_DOOR_STATES(Poplar)
                    WOOD_TRAPDOOR_STATES(Spruce) WOOD_TRAPDOOR_STATES(Birch)
                        WOOD_TRAPDOOR_STATES(Jungle) WOOD_TRAPDOOR_STATES(Acacia)
                            WOOD_TRAPDOOR_STATES(DarkOak) WOOD_TRAPDOOR_STATES(Mangrove)
                                WOOD_TRAPDOOR_STATES(Cherry) WOOD_TRAPDOOR_STATES(PaleOak)
                                    WOOD_TRAPDOOR_STATES(Bamboo) WOOD_TRAPDOOR_STATES(Crimson)
                                        WOOD_TRAPDOOR_STATES(Warped) WOOD_TRAPDOOR_STATES(Poplar)
#undef WOOD_DOOR_STATES
#undef WOOD_TRAPDOOR_STATES
    // BLUE_ORCHID: appended so saved block ids stay stable.
    BlueOrchid,
    // MUSHROOM_FIELDS: appended so saved block ids / tile numbers stay stable.
    Mycelium,
    // BREWING_STAND: appended so saved block ids stay stable.
    BrewingStand,
// METAL_DOORS: appended after the last block so saved block ids stay valid.
#define METAL_DOOR_STATES(name)                                                                    \
    name##DoorBottomNorthClosed, name##DoorBottomEastClosed, name##DoorBottomSouthClosed,          \
        name##DoorBottomWestClosed, name##DoorBottomNorthOpen, name##DoorBottomEastOpen,           \
        name##DoorBottomSouthOpen, name##DoorBottomWestOpen, name##DoorTopNorthClosed,             \
        name##DoorTopEastClosed, name##DoorTopSouthClosed, name##DoorTopWestClosed,                \
        name##DoorTopNorthOpen, name##DoorTopEastOpen, name##DoorTopSouthOpen,                     \
        name##DoorTopWestOpen,
#define METAL_TRAPDOOR_STATES(name)                                                                \
    name##TrapdoorNorthClosed, name##TrapdoorEastClosed, name##TrapdoorSouthClosed,                \
        name##TrapdoorWestClosed, name##TrapdoorNorthOpen, name##TrapdoorEastOpen,                 \
        name##TrapdoorSouthOpen, name##TrapdoorWestOpen,
    METAL_DOOR_STATES(Iron) METAL_DOOR_STATES(Copper) METAL_DOOR_STATES(ExposedCopper)
        METAL_DOOR_STATES(WeatheredCopper) METAL_DOOR_STATES(OxidizedCopper)
            METAL_TRAPDOOR_STATES(Iron) METAL_TRAPDOOR_STATES(Copper)
                METAL_TRAPDOOR_STATES(ExposedCopper) METAL_TRAPDOOR_STATES(WeatheredCopper)
                    METAL_TRAPDOOR_STATES(OxidizedCopper)
#undef METAL_DOOR_STATES
#undef METAL_TRAPDOOR_STATES

    // CAVE_EXPANSION: append new underground blocks to preserve saved block IDs.
    Granite,
    Diorite,
    Andesite,
    Tuff,
    LapisOre,
    DeepslateLapisOre,
    RedstoneOre,
    DeepslateRedstoneOre,
    Melon,
    // SLIME_LOOT: appended so saved block ids stay stable.
    SlimeBlock,
    // SLIME_LOOT: appended so saved block ids stay stable.
    OchreFroglight,
    // SLIME_LOOT: appended so saved block ids stay stable.
    PearlescentFroglight,
    // SLIME_LOOT: appended so saved block ids stay stable.
    VerdantFroglight,
    // WOOD_FENCES: one fence per wood (the arms are worked out from the neighbours), then 8
    // states per fence gate: 4 directions x closed / open. Appended after BlueOrchid so
    // that saved block ids stay stable.
    OakFence,
    SpruceFence,
    BirchFence,
    JungleFence,
    AcaciaFence,
    DarkOakFence,
    MangroveFence,
    CherryFence,
    PaleOakFence,
    BambooFence,
    CrimsonFence,
    WarpedFence,
    PoplarFence,
    OakFenceGateNorthClosed,
    OakFenceGateEastClosed,
    OakFenceGateSouthClosed,
    OakFenceGateWestClosed,
    OakFenceGateNorthOpen,
    OakFenceGateEastOpen,
    OakFenceGateSouthOpen,
    OakFenceGateWestOpen,
    SpruceFenceGateNorthClosed,
    SpruceFenceGateEastClosed,
    SpruceFenceGateSouthClosed,
    SpruceFenceGateWestClosed,
    SpruceFenceGateNorthOpen,
    SpruceFenceGateEastOpen,
    SpruceFenceGateSouthOpen,
    SpruceFenceGateWestOpen,
    BirchFenceGateNorthClosed,
    BirchFenceGateEastClosed,
    BirchFenceGateSouthClosed,
    BirchFenceGateWestClosed,
    BirchFenceGateNorthOpen,
    BirchFenceGateEastOpen,
    BirchFenceGateSouthOpen,
    BirchFenceGateWestOpen,
    JungleFenceGateNorthClosed,
    JungleFenceGateEastClosed,
    JungleFenceGateSouthClosed,
    JungleFenceGateWestClosed,
    JungleFenceGateNorthOpen,
    JungleFenceGateEastOpen,
    JungleFenceGateSouthOpen,
    JungleFenceGateWestOpen,
    AcaciaFenceGateNorthClosed,
    AcaciaFenceGateEastClosed,
    AcaciaFenceGateSouthClosed,
    AcaciaFenceGateWestClosed,
    AcaciaFenceGateNorthOpen,
    AcaciaFenceGateEastOpen,
    AcaciaFenceGateSouthOpen,
    AcaciaFenceGateWestOpen,
    DarkOakFenceGateNorthClosed,
    DarkOakFenceGateEastClosed,
    DarkOakFenceGateSouthClosed,
    DarkOakFenceGateWestClosed,
    DarkOakFenceGateNorthOpen,
    DarkOakFenceGateEastOpen,
    DarkOakFenceGateSouthOpen,
    DarkOakFenceGateWestOpen,
    MangroveFenceGateNorthClosed,
    MangroveFenceGateEastClosed,
    MangroveFenceGateSouthClosed,
    MangroveFenceGateWestClosed,
    MangroveFenceGateNorthOpen,
    MangroveFenceGateEastOpen,
    MangroveFenceGateSouthOpen,
    MangroveFenceGateWestOpen,
    CherryFenceGateNorthClosed,
    CherryFenceGateEastClosed,
    CherryFenceGateSouthClosed,
    CherryFenceGateWestClosed,
    CherryFenceGateNorthOpen,
    CherryFenceGateEastOpen,
    CherryFenceGateSouthOpen,
    CherryFenceGateWestOpen,
    PaleOakFenceGateNorthClosed,
    PaleOakFenceGateEastClosed,
    PaleOakFenceGateSouthClosed,
    PaleOakFenceGateWestClosed,
    PaleOakFenceGateNorthOpen,
    PaleOakFenceGateEastOpen,
    PaleOakFenceGateSouthOpen,
    PaleOakFenceGateWestOpen,
    BambooFenceGateNorthClosed,
    BambooFenceGateEastClosed,
    BambooFenceGateSouthClosed,
    BambooFenceGateWestClosed,
    BambooFenceGateNorthOpen,
    BambooFenceGateEastOpen,
    BambooFenceGateSouthOpen,
    BambooFenceGateWestOpen,
    CrimsonFenceGateNorthClosed,
    CrimsonFenceGateEastClosed,
    CrimsonFenceGateSouthClosed,
    CrimsonFenceGateWestClosed,
    CrimsonFenceGateNorthOpen,
    CrimsonFenceGateEastOpen,
    CrimsonFenceGateSouthOpen,
    CrimsonFenceGateWestOpen,
    WarpedFenceGateNorthClosed,
    WarpedFenceGateEastClosed,
    WarpedFenceGateSouthClosed,
    WarpedFenceGateWestClosed,
    WarpedFenceGateNorthOpen,
    WarpedFenceGateEastOpen,
    WarpedFenceGateSouthOpen,
    WarpedFenceGateWestOpen,
    PoplarFenceGateNorthClosed,
    PoplarFenceGateEastClosed,
    PoplarFenceGateSouthClosed,
    PoplarFenceGateWestClosed,
    PoplarFenceGateNorthOpen,
    PoplarFenceGateEastOpen,
    PoplarFenceGateSouthOpen,
    PoplarFenceGateWestOpen,
    Stonecutter,
    // MANGROVE_WOOD: appended so saved block IDs stay stable.
    MangroveLog,
    StrippedMangroveLog,
    MangroveLeaves,
    MangroveRoots,
    MuddyMangroveRoots,
    MangrovePropagule,
    // HAY_BALE: appended so saved block ids stay stable.
    HayBlock,
    // STONECUTTER: appended so saved block IDs remain stable.
    StoneBricks,
    ChiseledStoneBricks,
    // COPPER_GRATE: appended so saved block IDs remain stable.
    CopperGrate,
    ExposedCopperGrate,
    WeatheredCopperGrate,
    OxidizedCopperGrate,
    // SANDSTONE_STONECUTTER: appended so saved block IDs remain stable.
    ChiseledSandstone,
    CutSandstone,
    SmoothSandstone,
    // RED_SANDSTONE_STONECUTTER: appended so saved block IDs remain stable.
    RedSandstone,
    ChiseledRedSandstone,
    CutRedSandstone,
    // DEEPSLATE_STONECUTTER: appended so saved block IDs stay stable.
    CobbledDeepslate,
    ChiseledDeepslate,
    PolishedDeepslate,
    DeepslateBricks,
    CrackedDeepslateBricks,
    DeepslateTiles,
    CrackedDeepslateTiles,
    // GRANITE_STONECUTTER: appended so saved block IDs stay stable.
    PolishedGranite,
    // POLISHED_ANDESITE_DIORITE_STONECUTTER: preserve existing block IDs.
    PolishedAndesite,
    PolishedDiorite,
    // TUFF_STONECUTTER: appended so saved block IDs stay stable.
    ChiseledTuff,
    PolishedTuff,
    TuffBricks,
    ChiseledTuffBricks,
    // NATURAL_WORLD_BLOCKS: appended to preserve saved block IDs.
    BlueIce,
    PackedIce,
    PowderSnow,
    RawCopperBlock,
    // TORCH_AND_STORAGE_BLOCKS: appended to preserve saved block IDs.
    Torch,
    RedstoneBlock,
    LapisBlock,
    // Keep colored terracotta after the existing shaped-block ID range.
    MagentaTerracotta = LapisBlock + 1 +
        ShapedFamilyCountForBlockIds * ShapedStatesPerFamilyForBlockIds,
    LightBlueTerracotta,
    LimeTerracotta,
    PinkTerracotta,
    GrayTerracotta,
    CyanTerracotta,
    PurpleTerracotta,
    BlueTerracotta,
    GreenTerracotta,
    BlackTerracotta,
    // GLAZED_TERRACOTTA: appended to preserve saved block IDs.
    WhiteGlazedTerracotta,
    OrangeGlazedTerracotta,
    MagentaGlazedTerracotta,
    LightBlueGlazedTerracotta,
    YellowGlazedTerracotta,
    LimeGlazedTerracotta,
    PinkGlazedTerracotta,
    GrayGlazedTerracotta,
    LightGrayGlazedTerracotta,
    CyanGlazedTerracotta,
    PurpleGlazedTerracotta,
    BlueGlazedTerracotta,
    BrownGlazedTerracotta,
    GreenGlazedTerracotta,
    RedGlazedTerracotta,
    BlackGlazedTerracotta,
    // PALE_GARDEN: appended so saved block IDs stay stable.
    PaleOakLog,
    StrippedPaleOakLog,
    PaleOakLeaves,
    PaleMossBlock,
    PaleMossCarpet,
    PaleHangingMoss,
    PaleHangingMossTip,
    ClosedEyeblossom,
    OpenEyeblossom,
    // CREAKING_HEART: appended so saved block IDs stay stable.
    CreakingHeart,
    CreakingHeartDormant,
    CreakingHeartAwake,
    // WOOD_SIGNS: standing signs (16 turns of 22.5 degrees per wood), then wall signs (4 per wood)
    OakSign0,
    OakSign1,
    OakSign2,
    OakSign3,
    OakSign4,
    OakSign5,
    OakSign6,
    OakSign7,
    OakSign8,
    OakSign9,
    OakSign10,
    OakSign11,
    OakSign12,
    OakSign13,
    OakSign14,
    OakSign15,
    SpruceSign0,
    SpruceSign1,
    SpruceSign2,
    SpruceSign3,
    SpruceSign4,
    SpruceSign5,
    SpruceSign6,
    SpruceSign7,
    SpruceSign8,
    SpruceSign9,
    SpruceSign10,
    SpruceSign11,
    SpruceSign12,
    SpruceSign13,
    SpruceSign14,
    SpruceSign15,
    BirchSign0,
    BirchSign1,
    BirchSign2,
    BirchSign3,
    BirchSign4,
    BirchSign5,
    BirchSign6,
    BirchSign7,
    BirchSign8,
    BirchSign9,
    BirchSign10,
    BirchSign11,
    BirchSign12,
    BirchSign13,
    BirchSign14,
    BirchSign15,
    JungleSign0,
    JungleSign1,
    JungleSign2,
    JungleSign3,
    JungleSign4,
    JungleSign5,
    JungleSign6,
    JungleSign7,
    JungleSign8,
    JungleSign9,
    JungleSign10,
    JungleSign11,
    JungleSign12,
    JungleSign13,
    JungleSign14,
    JungleSign15,
    AcaciaSign0,
    AcaciaSign1,
    AcaciaSign2,
    AcaciaSign3,
    AcaciaSign4,
    AcaciaSign5,
    AcaciaSign6,
    AcaciaSign7,
    AcaciaSign8,
    AcaciaSign9,
    AcaciaSign10,
    AcaciaSign11,
    AcaciaSign12,
    AcaciaSign13,
    AcaciaSign14,
    AcaciaSign15,
    DarkOakSign0,
    DarkOakSign1,
    DarkOakSign2,
    DarkOakSign3,
    DarkOakSign4,
    DarkOakSign5,
    DarkOakSign6,
    DarkOakSign7,
    DarkOakSign8,
    DarkOakSign9,
    DarkOakSign10,
    DarkOakSign11,
    DarkOakSign12,
    DarkOakSign13,
    DarkOakSign14,
    DarkOakSign15,
    MangroveSign0,
    MangroveSign1,
    MangroveSign2,
    MangroveSign3,
    MangroveSign4,
    MangroveSign5,
    MangroveSign6,
    MangroveSign7,
    MangroveSign8,
    MangroveSign9,
    MangroveSign10,
    MangroveSign11,
    MangroveSign12,
    MangroveSign13,
    MangroveSign14,
    MangroveSign15,
    CherrySign0,
    CherrySign1,
    CherrySign2,
    CherrySign3,
    CherrySign4,
    CherrySign5,
    CherrySign6,
    CherrySign7,
    CherrySign8,
    CherrySign9,
    CherrySign10,
    CherrySign11,
    CherrySign12,
    CherrySign13,
    CherrySign14,
    CherrySign15,
    PaleOakSign0,
    PaleOakSign1,
    PaleOakSign2,
    PaleOakSign3,
    PaleOakSign4,
    PaleOakSign5,
    PaleOakSign6,
    PaleOakSign7,
    PaleOakSign8,
    PaleOakSign9,
    PaleOakSign10,
    PaleOakSign11,
    PaleOakSign12,
    PaleOakSign13,
    PaleOakSign14,
    PaleOakSign15,
    BambooSign0,
    BambooSign1,
    BambooSign2,
    BambooSign3,
    BambooSign4,
    BambooSign5,
    BambooSign6,
    BambooSign7,
    BambooSign8,
    BambooSign9,
    BambooSign10,
    BambooSign11,
    BambooSign12,
    BambooSign13,
    BambooSign14,
    BambooSign15,
    CrimsonSign0,
    CrimsonSign1,
    CrimsonSign2,
    CrimsonSign3,
    CrimsonSign4,
    CrimsonSign5,
    CrimsonSign6,
    CrimsonSign7,
    CrimsonSign8,
    CrimsonSign9,
    CrimsonSign10,
    CrimsonSign11,
    CrimsonSign12,
    CrimsonSign13,
    CrimsonSign14,
    CrimsonSign15,
    WarpedSign0,
    WarpedSign1,
    WarpedSign2,
    WarpedSign3,
    WarpedSign4,
    WarpedSign5,
    WarpedSign6,
    WarpedSign7,
    WarpedSign8,
    WarpedSign9,
    WarpedSign10,
    WarpedSign11,
    WarpedSign12,
    WarpedSign13,
    WarpedSign14,
    WarpedSign15,
    PoplarSign0,
    PoplarSign1,
    PoplarSign2,
    PoplarSign3,
    PoplarSign4,
    PoplarSign5,
    PoplarSign6,
    PoplarSign7,
    PoplarSign8,
    PoplarSign9,
    PoplarSign10,
    PoplarSign11,
    PoplarSign12,
    PoplarSign13,
    PoplarSign14,
    PoplarSign15,
    OakWallSignSouth,
    OakWallSignEast,
    OakWallSignNorth,
    OakWallSignWest,
    SpruceWallSignSouth,
    SpruceWallSignEast,
    SpruceWallSignNorth,
    SpruceWallSignWest,
    BirchWallSignSouth,
    BirchWallSignEast,
    BirchWallSignNorth,
    BirchWallSignWest,
    JungleWallSignSouth,
    JungleWallSignEast,
    JungleWallSignNorth,
    JungleWallSignWest,
    AcaciaWallSignSouth,
    AcaciaWallSignEast,
    AcaciaWallSignNorth,
    AcaciaWallSignWest,
    DarkOakWallSignSouth,
    DarkOakWallSignEast,
    DarkOakWallSignNorth,
    DarkOakWallSignWest,
    MangroveWallSignSouth,
    MangroveWallSignEast,
    MangroveWallSignNorth,
    MangroveWallSignWest,
    CherryWallSignSouth,
    CherryWallSignEast,
    CherryWallSignNorth,
    CherryWallSignWest,
    PaleOakWallSignSouth,
    PaleOakWallSignEast,
    PaleOakWallSignNorth,
    PaleOakWallSignWest,
    BambooWallSignSouth,
    BambooWallSignEast,
    BambooWallSignNorth,
    BambooWallSignWest,
    CrimsonWallSignSouth,
    CrimsonWallSignEast,
    CrimsonWallSignNorth,
    CrimsonWallSignWest,
    WarpedWallSignSouth,
    WarpedWallSignEast,
    WarpedWallSignNorth,
    WarpedWallSignWest,
    PoplarWallSignSouth,
    PoplarWallSignEast,
    PoplarWallSignNorth,
    PoplarWallSignWest,
    // TURTLE_EGGS: appended so saved block IDs stay stable. count 1-4 x crack stage 0-2.
    TurtleEgg1,
    TurtleEgg1Cracked,
    TurtleEgg1VeryCracked,
    TurtleEgg2,
    TurtleEgg2Cracked,
    TurtleEgg2VeryCracked,
    TurtleEgg3,
    TurtleEgg3Cracked,
    TurtleEgg3VeryCracked,
    TurtleEgg4,
    TurtleEgg4Cracked,
    TurtleEgg4VeryCracked,
    // LUSH_CAVES: appended so saved block IDs stay stable.
    MossBlock,
    MossCarpet,
    RootedDirt,
    HangingRoots,
    Azalea,
    FloweringAzalea,
    AzaleaLeaves,
    FloweringAzaleaLeaves,
    CaveVines,         // tip of a cave vine, no berries
    CaveVinesLit,      // tip with glow berries (gives light)
    CaveVinesPlant,    // body of a cave vine
    CaveVinesPlantLit, // body with glow berries
    SporeBlossom,
    BigDripleaf, // the leaf (a flat plate)
    BigDripleafStem,
    SmallDripleaf,    // lower half
    SmallDripleafTop, // upper half
    // NETHER_PORTAL: appended to preserve saved block IDs.
    Obsidian,
    NetherPortalX,
    NetherPortalZ,
    Netherrack,
    Blackstone,
    // PALE_OAK_WOOD: appended so saved block IDs stay stable.
    PaleOakWood,
    StrippedPaleOakWood,
    // LAVA: appended so saved block ids stay stable.
    Lava,
    LavaFlow1,
    LavaFlow2,
    LavaFlow3,
    LavaFall,
    CartographyTable, // CARTOGRAPHY_TABLE (appended: block ids stay stable)
    // COMPOSTER: each fill level is a distinct block id so it survives world saves.
    Composter,
    ComposterLevel1,
    ComposterLevel2,
    ComposterLevel3,
    ComposterLevel4,
    ComposterLevel5,
    ComposterLevel6,
    ComposterReady,
    Barrel,
    BarrelOpen,
    // OVERWORLD_BLOCKS: appended to preserve saved block IDs.
    BlastFurnace,
    Smoker,
    FletchingTable,
    Grindstone,
    Loom,
    Lectern,
    Cauldron,
    Lantern,
    Bookshelf,
    JackOLantern,
    Pumpkin,
    CarvedPumpkin,
    BeetrootStage0,
    BeetrootStage1,
    BeetrootStage2,
    BeetrootStage3,
    SmoothStone,
    SmoothStoneSlab,
    WhiteWool,
    OrangeWool,
    MagentaWool,
    LightBlueWool,
    YellowWool,
    LimeWool,
    PinkWool,
    GrayWool,
    LightGrayWool,
    CyanWool,
    PurpleWool,
    BlueWool,
    BrownWool,
    GreenWool,
    RedWool,
    BlackWool,
    OakSapling,
    SpruceSapling,
    BirchSapling,
    DarkOakSapling,
    CherrySapling,
    PaleOakSapling,
    LitBlastFurnace,
    LitSmoker,
    BigDripleafTilted, // LUSH_PHASE3: a big dripleaf leaf that has tilted down (passable)
    // REDSTONE_CORE: appended states; existing numeric block IDs remain unchanged.
    RedstoneDust0,
    RedstoneDust1,
    RedstoneDust2,
    RedstoneDust3,
    RedstoneDust4,
    RedstoneDust5,
    RedstoneDust6,
    RedstoneDust7,
    RedstoneDust8,
    RedstoneDust9,
    RedstoneDust10,
    RedstoneDust11,
    RedstoneDust12,
    RedstoneDust13,
    RedstoneDust14,
    RedstoneDust15,
    RedstoneLeverFloorXOff,
    RedstoneLeverFloorXOn,
    RedstoneLeverFloorZOff,
    RedstoneLeverFloorZOn,
    RedstoneLeverCeilingXOff,
    RedstoneLeverCeilingXOn,
    RedstoneLeverCeilingZOff,
    RedstoneLeverCeilingZOn,
    RedstoneLeverWallNorthOff,
    RedstoneLeverWallNorthOn,
    RedstoneLeverWallEastOff,
    RedstoneLeverWallEastOn,
    RedstoneLeverWallSouthOff,
    RedstoneLeverWallSouthOn,
    RedstoneLeverWallWestOff,
    RedstoneLeverWallWestOn,
    RedstoneLamp,
    RedstoneLampLit,
    // REDSTONE_COMPONENTS_2: encoded variant/state ranges; all existing IDs stay fixed.
    RedstoneRepeaterState0,
    RedstoneRepeaterStateLast = RedstoneRepeaterState0 + 31,
    RedstoneTorchState0,
    RedstoneTorchStateLast = RedstoneTorchState0 + 9,
    RedstoneButtonState0,
    RedstoneButtonStateLast = RedstoneButtonState0 + 223,
    RedstonePressurePlateState0,
    RedstonePressurePlateStateLast = RedstonePressurePlateState0 + 255,
    // REDSTONE_PISTON: facing(6) x sticky(2) x extended(2) = 24 states, then the heads: facing(6) x
    // sticky(2) = 12
    PistonState0,
    PistonStateLast = PistonState0 + 23,
    PistonHeadState0,
    PistonHeadStateLast = PistonHeadState0 + 11,
    // HOPPER_BLOCK: facing(5) = down, north, east, south, west. Appended: saved ids stay valid.
    HopperState0,
    HopperStateLast = HopperState0 + 4,
    // REDSTONE_NOTE_DAYLIGHT: note block (note 0..24 x powered) and daylight sensor (inverted x
    // power 0..15)
    NoteBlockState0,
    NoteBlockStateLast = NoteBlockState0 + 49,
    DaylightSensorState0,
    DaylightSensorStateLast = DaylightSensorState0 + 31,
    // REDSTONE_OBSERVER_TARGET: observer (facing 0..5 x powered) and target block (power 0..15)
    ObserverState0,
    ObserverStateLast = ObserverState0 + 11,
    TargetState0,
    TargetStateLast = TargetState0 + 15,
    // REDSTONE_DISPENSER: dispenser / dropper = kind(2) x facing(6) x triggered(2); index = kind*12
    // + facing*2 + triggered
    DispenserState0,
    DispenserStateLast = DispenserState0 + 23,
    // TNT block for building structures; appended so all saved block IDs remain stable.
    Tnt,
    TntFlashing,
    Prismarine,
    PrismarineBricks,
    DarkPrismarine,
    SeaLantern,
    // PRISMARINE_SHAPES: new shaped-block IDs append after all existing block IDs.
    PrismarineShapeState0,
    PrismarineShapeStateLast = PrismarineShapeState0 +
        ShapedAppendedFamilyCountForBlockIds * ShapedStatesPerFamilyForBlockIds - 1,
    Bamboo,            // BAMBOO_JUNGLE: a bamboo stalk (a thin pole)
    BambooSmallLeaves, // stalk with small leaves
    BambooLargeLeaves, // stalk with large leaves (the top)
    BambooSapling,
    // SEA_FLOOR_CORAL_DEAD: appended to preserve saved block IDs; wall fans deferred.
    DeadTubeCoralBlock,
    DeadBrainCoralBlock,
    DeadBubbleCoralBlock,
    DeadFireCoralBlock,
    DeadHornCoralBlock,
    DeadTubeCoral,
    DeadBrainCoral,
    DeadBubbleCoral,
    DeadFireCoral,
    DeadHornCoral,
    DeadTubeCoralFan,
    DeadBrainCoralFan,
    DeadBubbleCoralFan,
    DeadFireCoralFan,
    DeadHornCoralFan,
    // REDSTONE_COMPARATOR: facing(4) x mode(2) x output strength(16).
    RedstoneComparatorState0,
    RedstoneComparatorStateLast = RedstoneComparatorState0 + 127,
    // REDSTONE_WALL_DUST: support face(4) x signal strength(16).
    RedstoneWallDustState0,
    RedstoneWallDustStateLast = RedstoneWallDustState0 + 63,
    CryingObsidian,
    QuartzBlock,
    // TRAPPED_CHEST: a chest that powers redstone while it is open; appended so saved ids stay
    // valid.
    TrappedChest,
    TrappedChestOpen,
    PolishedBlackstoneBricks,
    Basalt,
    MudBrick,
    // REDSTONE_NEW_SAPLINGS: appended so saved ids stay valid.
    JungleSapling,
    AcaciaSapling,
    EnchantingTable, // ENCHANTING: appended so existing saved block IDs remain stable.
    // TRIPWIRE: hook (facing x attached x powered = 16) and string (axis x powered = 4)
    TripwireHookState0,
    TripwireHookStateLast = TripwireHookState0 + 15,
    TripwireState0,
    TripwireStateLast = TripwireState0 + 3,
    // COPPER_BULB: oxidation(4) x lit(2) x powered(2) = 16 ids
    CopperBulbState0,
    CopperBulbStateLast = CopperBulbState0 + 15,
    // HONEY_BLOCK: sticky for pistons, but not to slime blocks
    HoneyBlock,
    // BEE_NEST_HONEY: nest honey levels 1..5 (level 0 is BeeNest)
    BeeNestHoney1,
    BeeNestHoney2,
    BeeNestHoney3,
    BeeNestHoney4,
    BeeNestHoney5,
    // CRAFTER: facing(6) x triggered(2) = 12 ids
    CrafterState0,
    CrafterStateLast = CrafterState0 + 11,
    // RAILS: keep these appended so existing saved block ids remain stable.
    RailState0,
    RailStateLast = RailState0 + 9,
    PoweredRailState0,
    PoweredRailStateLast = PoweredRailState0 + 11,
    DetectorRailState0,
    DetectorRailStateLast = DetectorRailState0 + 11,
    ActivatorRailState0,
    ActivatorRailStateLast = ActivatorRailState0 + 11,
    // MELON_STEMS: appended to keep saved block IDs.
    MelonStem0,
    MelonStem7 = MelonStem0 + 7,
    PumpkinStem0,
    PumpkinStem7 = PumpkinStem0 + 7,
    CrackedPolishedBlackStoneBrick,
    GoldBlock,
    BoneBlock,
    GildedBlackstone,
    SouldSand,
    PackedMud,
    ReinforcedDeepslate,
    glowstone,
    CrackedStoneBrick,
    MossyStoneBrick,
    PolishedBasalt,
    ChiseldPolishedBlackstone,
    // CARPETS: 16 ألوان، appended so saved block IDs stay stable
    WhiteCarpet,
    OrangeCarpet,
    MagentaCarpet,
    LightBlueCarpet,
    YellowCarpet,
    LimeCarpet,
    PinkCarpet,
    GrayCarpet,
    LightGrayCarpet,
    CyanCarpet,
    PurpleCarpet,
    BlueCarpet,
    BrownCarpet,
    GreenCarpet,
    RedCarpet,
    BlackCarpet,
    // STAINED_GLASS: appended so saved block IDs stay stable
    WhiteStainedGlass,
    LightGrayStainedGlass,
    BlackStainedGlass,
    BrownStainedGlass,
    WaxedCopperBlock,
    WaxedOxidizedCopper,
    WaxedOxidizedCutCopper,
    Sulfer,
    Cinnabar,
    GlassPane,
    WaxedOxidizedCutCopperStairs,
    AcaciaWood,
    WaxedChiseledCopper,
    WaxedOxidizedCopperTrapdoor,
    WaxedOxidizedCopperTrapdoorStateLast = WaxedOxidizedCopperTrapdoor + 7,
    Candle,
    CandleLit,
    WhiteCandle,
    WhiteCandleLit,
    OrangeCandle,
    OrangeCandleLit,
    MagentaCandle,
    MagentaCandleLit,
    LightBlueCandle,
    LightBlueCandleLit,
    YellowCandle,
    YellowCandleLit,
    LimeCandle,
    LimeCandleLit,
    PinkCandle,
    PinkCandleLit,
    GrayCandle,
    GrayCandleLit,
    LightGrayCandle,
    LightGrayCandleLit,
    CyanCandle,
    CyanCandleLit,
    PurpleCandle,
    PurpleCandleLit,
    BlueCandle,
    BlueCandleLit,
    BrownCandle,
    BrownCandleLit,
    GreenCandle,
    GreenCandleLit,
    RedCandle,
    RedCandleLit,
    BlackCandle,
    BlackCandleLit,
    RedPopularLeaves,
    PoplarLog,
    PotentSulfer,
    SmitingTable,
    SmoothQuartz,
    ShortDryGrass,
    TallDryGrass,
    TallDryGrassTop,
    WaxedOxidizedCopperDoorState0,
    WaxedOxidizedCopperDoorStateLast = WaxedOxidizedCopperDoorState0 + 15,
    WaxedOxidizedCutCopperShapeState0,
    WaxedOxidizedCutCopperShapeStateLast = WaxedOxidizedCutCopperShapeState0 +
        ShapedStatesPerFamilyForBlockIds - 1,
    // Append new block IDs after existing saved IDs.
    OxidizedCopperLantern,
    WaxedCutCopper,
    WaxedCutCopperShapeState0,
    WaxedCutCopperShapeStateLast = WaxedCutCopperShapeState0 + ShapedStatesPerFamilyForBlockIds - 1,
    WhiteStainedGlassPane,
    YellowStainedGlassPane,
    NetherWartStage0,
    NetherWartStage1,
    NetherWartStage2,
    NetherWartStage3,
    // OVERWORLD_FULL_BLOCKS: appended at the end to preserve saved world IDs.
    EmeraldOre,
    DeepslateEmeraldOre,
    EmeraldBlock,
    RawGoldBlock,
    SmoothRedSandstone,
    InfestedStone,
    InfestedCobblestone,
    InfestedStoneBricks,
    InfestedMossyStoneBricks,
    InfestedCrackedStoneBricks,
    InfestedChiseledStoneBricks,
    InfestedDeepslate,
    OakWood,
    SpruceWood,
    BirchWood,
    JungleWood,
    DarkOakWood,
    MangroveWood,
    CherryWood,
    BambooBlock,
    StrippedBambooBlock,
    StrippedOakWood,
    StrippedSpruceWood,
    StrippedBirchWood,
    StrippedJungleWood,
    StrippedDarkOakWood,
    StrippedMangroveWood,
    StrippedCherryWood,
    Jukebox,
    Lodestone,
    // COCOA (COCOA_V1): 3 stages x 4 facings, appended to keep saved block IDs
    CocoaState0,
    CocoaStateLast = CocoaState0 + 11,
    BellState0, // BELL: ringing (2) x floor/wall/ceiling (3) x facing (4)
    BellStateLast = BellState0 + 23,
    BannerState0, // BANNER: 16 colours x (16 standing turns + 4 wall sides)
    BannerStateLast = BannerState0 + 319,
    AnvilState0, // ANVIL: damage (3) x axis (2)
    AnvilStateLast = AnvilState0 + 5,
    SmithingTable, // SMITHING_TABLE
    // BANNER_DESIGNS: items only, one per painted design of this world
    BannerDesign0,
    BannerDesignLast = BannerDesign0 + 255,
    WaterCauldron1, // WATER_CAULDRON: 1 to 3 washes left
    WaterCauldron2,
    WaterCauldron3,
    OakPlanks, // OAK_PLANKS
    SoulSoil,
    WarpedNylium,
    WarpedWartBlock,
    Shroomlight,
    CrimsonNylium,
    NetherWartBlock,
    AncientDebris,
    NetherBricks,
    WallTorchNorth, // WALL_TORCH
    WallTorchEast,
    WallTorchSouth,
    WallTorchWest,
    LyingOakLogX, // LYING_LOGS: lying along x or z
    LyingOakLogZ,
    LyingBirchLogX,
    LyingBirchLogZ,
    // NETHER_PLANTS
    MagmaBlock,
    CrimsonFungus,
    WarpedFungus,
    CrimsonRoots,
    WarpedRoots,
    NetherSprouts,
    TwistingVines,
    LadderNorth, // LADDER
    LadderEast,
    LadderSouth,
    LadderWest,
};

inline bool isLadderBlock(Block block) {
    return block >= Block::LadderNorth && block <= Block::LadderWest;
}
inline bool isWallTorch(Block block) { // WALL_TORCH
    return block >= Block::WallTorchNorth && block <= Block::WallTorchWest;
}
#include "ShapedBlocks.hpp" // SHAPED_BLOCKS: ids after the last block of the enum
// COCOA: a pod on the side of a jungle log. 3 growth stages x 4 facings. facing = the way the
// pod looks away from its log: 0 north (-z), 1 east (+x), 2 south (+z), 3 west (-x).
inline bool isCocoaBlock(Block block) {
    return block >= Block::CocoaState0 && block <= Block::CocoaStateLast;
}
inline int cocoaStage(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::CocoaState0)) / 4;
}
inline int cocoaFacing(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::CocoaState0)) % 4;
}
inline Block cocoaBlock(int stage, int facing) {
    return static_cast<Block>(static_cast<int>(Block::CocoaState0) + stage * 4 + facing);
}
inline bool isCocoaLog(Block block) {
    return block == Block::JungleLog || block == Block::StrippedJungleLog;
}
// ANVIL
inline bool isAnvilBlock(Block block) {
    return block >= Block::AnvilState0 && block <= Block::AnvilStateLast;
}
inline int anvilDamage(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::AnvilState0)) / 2;
}
// 0 = long side along x, 1 = along z
inline int anvilAxis(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::AnvilState0)) % 2;
}
// BELL
enum BellAttach { BellFloor, BellWall, BellCeiling };
inline bool isBellBlock(Block block) {
    return block >= Block::BellState0 && block <= Block::BellStateLast;
}
inline int bellState(Block block) {
    return static_cast<int>(block) - static_cast<int>(Block::BellState0);
}
inline int bellFacing(Block block) { return bellState(block) % 4; }
inline int bellAttach(Block block) { return (bellState(block) / 4) % 3; }
inline bool isBellRinging(Block block) { return bellState(block) >= 12; }
inline Block bellBlock(int attach, int facing, bool ringing = false) {
    return static_cast<Block>(static_cast<int>(Block::BellState0) + (ringing ? 12 : 0) +
                              attach * 4 + facing);
}
inline Block bellWithRinging(Block block, bool ringing) {
    return bellBlock(bellAttach(block), bellFacing(block), ringing);
}
// BANNER
inline constexpr int BannerStates = 20;
inline bool isBannerDesign(Block block) {
    return block >= Block::BannerDesign0 && block <= Block::BannerDesignLast;
}
inline bool isBannerBlock(Block block) {
    // two ranges: the anvil and the smithing table sit between them
    return (block >= Block::BannerState0 && block <= Block::BannerStateLast) ||
           isBannerDesign(block);
}
inline int bannerDesignIndex(Block block) {
    return static_cast<int>(block) - static_cast<int>(Block::BannerDesign0);
}
// the cloth colour of each design, filled by BannerPatterns
inline std::array<unsigned char, 256> bannerDesignColors{};
inline int bannerColor(Block block) { // same order as the wool blocks
    if (isBannerDesign(block))
        return bannerDesignColors[static_cast<std::size_t>(bannerDesignIndex(block))];
    return (static_cast<int>(block) - static_cast<int>(Block::BannerState0)) / BannerStates;
}
inline int bannerState(Block block) {
    if (isBannerDesign(block))
        return 0;
    return (static_cast<int>(block) - static_cast<int>(Block::BannerState0)) % BannerStates;
}
inline bool isWallBanner(Block block) { return bannerState(block) >= 16; }
inline int bannerRotation(Block block) { // 0..15, like signs
    return isWallBanner(block) ? (bannerState(block) - 16) * 4 : bannerState(block);
}
inline Block bannerBlock(int color, int state = 0) {
    return static_cast<Block>(static_cast<int>(Block::BannerState0) + color * BannerStates + state);
}
inline bool isTntBlock(Block block) {
    return block == Block::Tnt || block == Block::TntFlashing;
}
static_assert(ShapedFamilyCount ==
                  ShapedFamilyCountForBlockIds + ShapedAppendedFamilyCountForBlockIds +
                      ShapedExtraFamilyCountForBlockIds,
              "Append shaped block states without shifting saved block IDs");
// WATER_CAULDRON
inline bool isWaterCauldron(Block block) {
    return block >= Block::WaterCauldron1 && block <= Block::WaterCauldron3;
}
inline bool isCauldron(Block block) {
    return block == Block::Cauldron || isWaterCauldron(block);
}
inline int cauldronWater(Block block) {
    return isWaterCauldron(block)
               ? static_cast<int>(block) - static_cast<int>(Block::WaterCauldron1) + 1
               : 0;
}
inline Block cauldronWithWater(int level) {
    return level <= 0 ? Block::Cauldron
                      : static_cast<Block>(static_cast<int>(Block::WaterCauldron1) + level - 1);
}

inline constexpr std::size_t BlockCount =
    static_cast<std::size_t>(Block::TwistingVines) + 1; // RAILS   // CRAFTER   // BEE_NEST_HONEY   // HONEY_BLOCK   // COPPER_BULB   // TRIPWIRE //
       // ENCHANTING
enum class RailKind : unsigned char { Normal, Powered, Detector, Activator };
inline bool isRailBlock(Block block) {
    return (block >= Block::RailState0 && block <= Block::RailStateLast) ||
           (block >= Block::PoweredRailState0 && block <= Block::PoweredRailStateLast) ||
           (block >= Block::DetectorRailState0 && block <= Block::DetectorRailStateLast) ||
           (block >= Block::ActivatorRailState0 && block <= Block::ActivatorRailStateLast);
}
inline RailKind railKind(Block block) {
    if (block >= Block::PoweredRailState0 && block <= Block::PoweredRailStateLast)
        return RailKind::Powered;
    if (block >= Block::DetectorRailState0 && block <= Block::DetectorRailStateLast)
        return RailKind::Detector;
    if (block >= Block::ActivatorRailState0 && block <= Block::ActivatorRailStateLast)
        return RailKind::Activator;
    return RailKind::Normal;
}
inline int railStateIndex(Block block) {
    if (block >= Block::RailState0 && block <= Block::RailStateLast)
        return static_cast<int>(block) - static_cast<int>(Block::RailState0);
    if (block >= Block::PoweredRailState0 && block <= Block::PoweredRailStateLast)
        return static_cast<int>(block) - static_cast<int>(Block::PoweredRailState0);
    if (block >= Block::DetectorRailState0 && block <= Block::DetectorRailStateLast)
        return static_cast<int>(block) - static_cast<int>(Block::DetectorRailState0);
    if (block >= Block::ActivatorRailState0 && block <= Block::ActivatorRailStateLast)
        return static_cast<int>(block) - static_cast<int>(Block::ActivatorRailState0);
    return 0;
}
inline int railShape(Block block) {
    if (!isRailBlock(block))
        return 0;
    return railKind(block) == RailKind::Normal ? railStateIndex(block) : railStateIndex(block) / 2;
}
inline bool railPowered(Block block) {
    const RailKind kind = railKind(block);
    return (kind == RailKind::Powered || kind == RailKind::Detector ||
            kind == RailKind::Activator) &&
           (railStateIndex(block) & 1) != 0;
}
inline constexpr Block railBlock(RailKind kind, int shape, bool powered = false) {
    shape = (kind == RailKind::Normal) ? (shape % 10 + 10) % 10 : (shape % 6 + 6) % 6;
    switch (kind) {
    case RailKind::Normal:
        return static_cast<Block>(static_cast<int>(Block::RailState0) + shape);
    case RailKind::Powered:
        return static_cast<Block>(static_cast<int>(Block::PoweredRailState0) + shape * 2 +
                                  (powered ? 1 : 0));
    case RailKind::Detector:
        return static_cast<Block>(static_cast<int>(Block::DetectorRailState0) + shape * 2 +
                                  (powered ? 1 : 0));
    case RailKind::Activator:
        return static_cast<Block>(static_cast<int>(Block::ActivatorRailState0) + shape * 2 +
                                  (powered ? 1 : 0));
    }
    return Block::RailState0;
}
inline bool isAnySapling(Block block) { // REDSTONE_NEW_SAPLINGS
    return (block >= Block::OakSapling && block <= Block::PaleOakSapling) ||
           block == Block::JungleSapling || block == Block::AcaciaSapling;
}
#include "redstone/BlockStates.hpp"
inline bool isFurnaceLikeBlock(Block block) {
    return block == Block::Furnace || block == Block::LitFurnace || block == Block::BlastFurnace ||
           block == Block::LitBlastFurnace || block == Block::Smoker || block == Block::LitSmoker;
}
inline Block unlitFurnaceBlock(Block block) {
    if (block == Block::LitFurnace)
        return Block::Furnace;
    if (block == Block::LitBlastFurnace)
        return Block::BlastFurnace;
    if (block == Block::LitSmoker)
        return Block::Smoker;
    return block;
}
inline bool isComposterBlock(Block block) {
    return block >= Block::Composter && block <= Block::ComposterReady;
}
inline int composterLevel(Block block) {
    return isComposterBlock(block) ? static_cast<int>(block) - static_cast<int>(Block::Composter)
                                   : -1;
}
inline Block composterBlockForLevel(int level) {
    const int clamped = std::clamp(level, 0, 7);
    return static_cast<Block>(static_cast<int>(Block::Composter) + clamped);
}
inline bool isBarrelBlock(Block block) {
    return block == Block::Barrel || block == Block::BarrelOpen;
}
enum class BlockFace : int { Left, Right, Top, Bottom, Back, Front };
enum class TextureTile : int {
    GrassTop,
    GrassSide,
    Dirt,
    Stone,
    Sand,
    WoodSide,
    WoodTop,
    Leaves,
    Deepslate,
    CraftingTableTop,
    CraftingTableSide,
    CraftingTableFront,
    JungleLogSide,
    JungleLogTop,
    JungleLeaves,
    AcaciaLogSide,
    AcaciaLogTop,
    AcaciaLeaves,
    Cobblestone,
    CoalOre,
    IronOre,
    DeepslateCoalOre,
    DeepslateIronOre,
    Gravel,
    DiamondOre,
    DeepslateDiamondOre,
    Bedrock,
    FurnaceFront,
    FurnaceFrontOn,
    FurnaceSide,
    FurnaceTop,
    Glass,
    ChestTop,
    ChestSide,
    ChestFront,
    DirtPath,
    CactusSide,
    CactusTop,
    CactusBottom,
    ShortGrass,
    TallGrassBottom,
    TallGrassTop,
    Dandelion,
    Poppy,
    SnowBlock,
    SnowyGrassSide,
    PodzolTop,
    PodzolSide,
    CoarseDirt,
    SpruceLogSide,
    SpruceLogTop,
    SpruceLeaves,
    BirchLogSide,
    BirchLogTop,
    BirchLeaves,
    CherryLogSide,
    CherryLogTop,
    CherryLeaves,
    Sandstone,
    SandstoneTop,
    SandstoneBottom,
    RedSand,
    Terracotta,
    OrangeTerracotta,
    YellowTerracotta,
    WhiteTerracotta,
    RedTerracotta,
    BrownTerracotta,
    LightGrayTerracotta,
    Fern,
    DeadBush,
    AzureBluet,
    OxeyeDaisy,
    Cornflower,
    RedTulip,
    Allium,
    MossyCobblestone,
    LargeFernBottom,
    LargeFernTop,
    LilyOfTheValley,
    PinkTulip,
    OrangeTulip,
    WhiteTulip,
    LilacBottom,
    LilacTop,
    PeonyBottom,
    PeonyTop,
    RoseBushBottom,
    RoseBushTop,
    SunflowerBottom,
    SunflowerTop,
    Water,
    Seagrass,
    TallSeagrassBottom,
    TallSeagrassTop,
    BedHeadTop,
    BedFootTop,
    BedHeadEast,
    BedHeadWest,
    BedHeadEnd,
    BedFootEast,
    BedFootWest,
    BedFootEnd,
    BedBottom,
    Fire,
    Fire2,
    CopperOre,
    DeepslateCopperOre,
    GoldOre,
    DeepslateGoldOre,
    Farmland,
    MoistFarmland,
    WheatStage0,
    WheatStage1,
    WheatStage2,
    WheatStage3,
    WheatStage4,
    WheatStage5,
    WheatStage6,
    WheatStage7,
    CarrotStage0,
    CarrotStage1,
    CarrotStage2,
    CarrotStage3,
    PotatoStage0,
    PotatoStage1,
    PotatoStage2,
    PotatoStage3,
    // DRIPSTONE (same order as the tiles appended in generate_atlas.py)
    DripstoneBlock,
    PointedDripstoneUpTip,
    PointedDripstoneUpFrustum,
    PointedDripstoneDownTip,
    PointedDripstoneDownFrustum,
    // GEODES (same order as the tiles appended in generate_atlas.py)
    AmethystBlock,
    BuddingAmethyst,
    Calcite,
    SmoothBasalt,
    SmallAmethystBud,
    MediumAmethystBud,
    LargeAmethystBud,
    AmethystCluster,
    // SEA_FLOOR (same order as the Block enum and as generate_atlas.py)
    Clay,
    TubeCoralBlock,
    BrainCoralBlock,
    BubbleCoralBlock,
    FireCoralBlock,
    HornCoralBlock,
    Kelp,
    KelpPlant,
    SeaPickle,
    TubeCoral,
    BrainCoral,
    BubbleCoral,
    FireCoral,
    HornCoral,
    TubeCoralFan,
    BrainCoralFan,
    BubbleCoralFan,
    FireCoralFan,
    HornCoralFan,
    // DRIPSTONE_V2 (same order as the Block enum and as generate_atlas.py)
    PointedDripstoneUpTipMerge,
    PointedDripstoneUpMiddle,
    PointedDripstoneUpBase,
    PointedDripstoneDownTipMerge,
    PointedDripstoneDownMiddle,
    PointedDripstoneDownBase,
    // SWAMP (same order as generate_atlas.py)
    LilyPad,
    Vine,
    WaterFlow,
    Ice,
    BirchPlanks,
    LeafLitter,
    Bush,
    BeeNestTop,
    BeeNestBottom,
    BeeNestSide,
    BeeNestFront,
    BeeNestFrontHoney,
    CactusFlower,
    FireflyBush,
    SugarCane,
    SweetBerryBush0,
    SweetBerryBush1,
    SweetBerryBush2,
    SweetBerryBush3,
    Wildflowers,
    RedMushroom,
    BrownMushroom,
    DarkOakLogSide,
    DarkOakLogTop,
    DarkOakLeaves,
    DarkOakPlanks,
    BrownMushroomBlock,
    RedMushroomBlock,
    MushroomStem,
    MushroomBlockInside,
    DriedKelpTop,
    DriedKelpSide,
    DriedKelpBottom,
    Mud,
    Bricks,
    FlowerPot,
    OakDoorTop,
    OakDoorBottom,
    OakTrapdoor,
    CopperBlockTexture,
    ExposedCopperBlockTexture,
    WeatheredCopperBlockTexture,
    OxidizedCopperBlockTexture,
    CutCopperBlockTexture,
    ExposedCutCopperBlockTexture,
    WeatheredCutCopperBlockTexture,
    OxidizedCutCopperBlockTexture,
    ChiseledCopperBlockTexture,
    ExposedChiseledCopperBlockTexture,
    WeatheredChiseledCopperBlockTexture,
    OxidizedChiseledCopperBlockTexture,
    StrippedOakLogSide,
    StrippedOakLogTop,
    StrippedJungleLogSide,
    StrippedJungleLogTop,
    StrippedAcaciaLogSide,
    StrippedAcaciaLogTop,
    StrippedSpruceLogSide,
    StrippedSpruceLogTop,
    StrippedBirchLogSide,
    StrippedBirchLogTop,
    StrippedCherryLogSide,
    StrippedCherryLogTop,
    StrippedDarkOakLogSide,
    StrippedDarkOakLogTop,
    DiamondBlockTexture,
    CoalBlockTexture,
    IronBlockTexture,
    RawIronBlockTexture,
    IronBarsTexture,
    IronChainTexture,
    WhiteConcreteTexture,
    OrangeConcreteTexture,
    MagentaConcreteTexture,
    LightBlueConcreteTexture,
    YellowConcreteTexture,
    LimeConcreteTexture,
    PinkConcreteTexture,
    GrayConcreteTexture,
    LightGrayConcreteTexture,
    CyanConcreteTexture,
    PurpleConcreteTexture,
    BlueConcreteTexture,
    BrownConcreteTexture,
    GreenConcreteTexture,
    RedConcreteTexture,
    BlackConcreteTexture,
    WhiteConcretePowderTexture,
    OrangeConcretePowderTexture,
    MagentaConcretePowderTexture,
    LightBlueConcretePowderTexture,
    YellowConcretePowderTexture,
    LimeConcretePowderTexture,
    PinkConcretePowderTexture,
    GrayConcretePowderTexture,
    LightGrayConcretePowderTexture,
    CyanConcretePowderTexture,
    PurpleConcretePowderTexture,
    BlueConcretePowderTexture,
    BrownConcretePowderTexture,
    GreenConcretePowderTexture,
    RedConcretePowderTexture,
    BlackConcretePowderTexture,
    // WOOD_DOORS: planks of the new woods, then door top / door bottom / trapdoor per wood.
    // The order is the one patchBlockAtlas (TextureAtlas.cpp) loads the files in.
    SprucePlanks,
    MangrovePlanks,
    CherryPlanks,
    PaleOakPlanks,
    BambooPlanks,
    CrimsonPlanks,
    WarpedPlanks,
    PoplarPlanks,
    SpruceDoorTop,
    SpruceDoorBottom,
    SpruceTrapdoor,
    BirchDoorTop,
    BirchDoorBottom,
    BirchTrapdoor,
    JungleDoorTop,
    JungleDoorBottom,
    JungleTrapdoor,
    AcaciaDoorTop,
    AcaciaDoorBottom,
    AcaciaTrapdoor,
    DarkOakDoorTop,
    DarkOakDoorBottom,
    DarkOakTrapdoor,
    MangroveDoorTop,
    MangroveDoorBottom,
    MangroveTrapdoor,
    CherryDoorTop,
    CherryDoorBottom,
    CherryTrapdoor,
    PaleOakDoorTop,
    PaleOakDoorBottom,
    PaleOakTrapdoor,
    BambooDoorTop,
    BambooDoorBottom,
    BambooTrapdoor,
    CrimsonDoorTop,
    CrimsonDoorBottom,
    CrimsonTrapdoor,
    WarpedDoorTop,
    WarpedDoorBottom,
    WarpedTrapdoor,
    PoplarDoorTop,
    PoplarDoorBottom,
    PoplarTrapdoor,
    // BLUE_ORCHID: appended so saved block ids stay stable.
    BlueOrchid,
    // MUSHROOM_FIELDS: appended so saved block ids / tile numbers stay stable.
    MyceliumTop,
    MyceliumSide,
    // BREWING_STAND: rod texture, then plate texture (patchBlockAtlas loads them).
    BrewingStand,
    BrewingStandBase,
    // METAL_DOORS: door top / door bottom / trapdoor per metal (iron, copper, 3 oxidation stages).
    IronDoorTop,
    IronDoorBottom,
    IronTrapdoor,
    CopperDoorTop,
    CopperDoorBottom,
    CopperTrapdoor,
    ExposedCopperDoorTop,
    ExposedCopperDoorBottom,
    ExposedCopperTrapdoor,
    WeatheredCopperDoorTop,
    WeatheredCopperDoorBottom,
    WeatheredCopperTrapdoor,
    OxidizedCopperDoorTop,
    OxidizedCopperDoorBottom,
    OxidizedCopperTrapdoor,
    // CAVE_EXPANSION: TextureAtlas.cpp patches these after the existing tiles.
    Granite,
    Diorite,
    Andesite,
    Tuff,
    LapisOre,
    DeepslateLapisOre,
    RedstoneOre,
    DeepslateRedstoneOre,
    MelonSide,
    MelonTop,
    StonecutterTop,
    StonecutterSide,
    StonecutterBottom,
    StonecutterSaw,
    // SLIME_LOOT: appended so saved block ids stay stable.
    SlimeBlock,
    // SLIME_LOOT: appended so saved block ids stay stable.
    OchreFroglightSide,
    // SLIME_LOOT: appended so saved block ids stay stable.
    OchreFroglightTop,
    // SLIME_LOOT: appended so saved block ids stay stable.
    PearlescentFroglightSide,
    // SLIME_LOOT: appended so saved block ids stay stable.
    PearlescentFroglightTop,
    // SLIME_LOOT: appended so saved block ids stay stable.
    VerdantFroglightSide,
    // SLIME_LOOT: appended so saved block ids stay stable.
    VerdantFroglightTop,
    // WOOD_FENCES: block tiles for the planks of the woods that had none (fences and gates)
    OakPlanks,
    JunglePlanks,
    AcaciaPlanks,
    // MANGROVE_WOOD: appended so saved block IDs stay stable.
    MangroveLogSide,
    MangroveLogTop,
    StrippedMangroveLogSide,
    StrippedMangroveLogTop,
    MangroveLeaves,
    MangroveRootsSide,
    MangroveRootsTop,
    MuddyMangroveRootsSide,
    MuddyMangroveRootsTop,
    MangrovePropaguleHanging,
    // HAY_BALE: appended so saved block ids stay stable.
    HayBlockSide,
    // HAY_BALE: appended so saved block ids stay stable.
    HayBlockTop,
    // STONECUTTER: appended atlas tiles for stonecutter results.
    StoneBricks,
    ChiseledStoneBricks,
    // COPPER_GRATE: appended atlas tiles.
    CopperGrateTexture,
    ExposedCopperGrateTexture,
    WeatheredCopperGrateTexture,
    OxidizedCopperGrateTexture,
    // SANDSTONE_STONECUTTER: appended atlas tiles.
    ChiseledSandstoneTexture,
    CutSandstoneTexture,
    // RED_SANDSTONE_STONECUTTER: appended atlas tiles.
    RedSandstoneTexture,
    RedSandstoneTopTexture,
    RedSandstoneBottomTexture,
    ChiseledRedSandstoneTexture,
    CutRedSandstoneTexture,
    // DEEPSLATE_STONECUTTER: appended atlas tiles.
    CobbledDeepslateTexture,
    ChiseledDeepslateTexture,
    PolishedDeepslateTexture,
    DeepslateBricksTexture,
    CrackedDeepslateBricksTexture,
    DeepslateTilesTexture,
    CrackedDeepslateTilesTexture,
    PolishedGraniteTexture,
    PolishedAndesiteTexture,
    PolishedDioriteTexture,
    ChiseledTuffTexture,
    PolishedTuffTexture,
    TuffBricksTexture,
    ChiseledTuffBricksTexture,
    BlueIceTexture,
    PackedIceTexture,
    PowderSnowTexture,
    RawCopperBlockTexture,
    RedstoneBlockTexture,
    LapisBlockTexture,
    TorchTexture,
    // TERRACOTTA_COLORS: appended block atlas tiles.
    MagentaTerracottaTexture,
    LightBlueTerracottaTexture,
    LimeTerracottaTexture,
    PinkTerracottaTexture,
    GrayTerracottaTexture,
    CyanTerracottaTexture,
    PurpleTerracottaTexture,
    BlueTerracottaTexture,
    GreenTerracottaTexture,
    BlackTerracottaTexture,
    // GLAZED_TERRACOTTA: appended block atlas tiles.
    WhiteGlazedTerracottaTexture,
    OrangeGlazedTerracottaTexture,
    MagentaGlazedTerracottaTexture,
    LightBlueGlazedTerracottaTexture,
    YellowGlazedTerracottaTexture,
    LimeGlazedTerracottaTexture,
    PinkGlazedTerracottaTexture,
    GrayGlazedTerracottaTexture,
    LightGrayGlazedTerracottaTexture,
    CyanGlazedTerracottaTexture,
    PurpleGlazedTerracottaTexture,
    BlueGlazedTerracottaTexture,
    BrownGlazedTerracottaTexture,
    GreenGlazedTerracottaTexture,
    RedGlazedTerracottaTexture,
    BlackGlazedTerracottaTexture,
    // PALE_GARDEN: appended so saved block IDs stay stable.
    PaleOakLogSide,
    PaleOakLogTop,
    StrippedPaleOakLogSide,
    StrippedPaleOakLogTop,
    PaleOakLeaves,
    PaleMossBlock,
    PaleMossCarpet,
    PaleHangingMoss,
    PaleHangingMossTip,
    ClosedEyeblossom,
    OpenEyeblossom,
    // CREAKING_HEART: appended so saved block IDs stay stable.
    CreakingHeartSide,
    CreakingHeartTop,
    CreakingHeartDormantSide,
    CreakingHeartDormantTop,
    CreakingHeartAwakeSide,
    CreakingHeartAwakeTop,
    TurtleEgg, // TURTLE_EGGS: the 3 crack stages, in this order
    TurtleEggSlightlyCracked,
    TurtleEggVeryCracked,
    // LUSH_CAVES: block atlas cells 449..465 (PATCHED_BLOCK_TILES in generate_atlas.py)
    MossBlock,
    MossCarpet,
    RootedDirt,
    HangingRoots,
    AzaleaSide,
    FloweringAzaleaSide,
    AzaleaLeaves,
    FloweringAzaleaLeaves,
    CaveVines,
    CaveVinesLit,
    CaveVinesPlant,
    CaveVinesPlantLit,
    SporeBlossom,
    BigDripleafTop,
    BigDripleafStem,
    SmallDripleafStemBottom,
    SmallDripleafSide,
    // NETHER_PORTAL: appended atlas cells 466 and 467.
    ObsidianTexture,
    NetherPortalTexture,
    NetherrackTexture,
    BlackstoneTopTexture,
    BlackstoneSideTexture,
    // LAVA: appended so saved block ids stay stable.
    LavaStill,
    LavaFlowTile,        // LAVA_ANIM
    CartographyTableTop, // CARTOGRAPHY_TABLE
    CartographyTableSide1,
    CartographyTableSide2,
    CartographyTableSide3,
    // COMPOSTER: tiles 477..481, after Nether, lava, blackstone and cartography tiles.
    ComposterSide,
    ComposterTop,
    ComposterBottom,
    ComposterCompost,
    ComposterReady,
    BarrelSide,
    BarrelTop,
    BarrelBottom,
    BarrelTopOpen,
    BlastFurnaceFront,
    BlastFurnaceFrontOn,
    BlastFurnaceSide,
    BlastFurnaceTop,
    SmokerFront,
    SmokerFrontOn,
    SmokerSide,
    SmokerTop,
    SmokerBottom,
    FletchingTableFront,
    FletchingTableSide,
    FletchingTableTop,
    GrindstonePivot,
    GrindstoneRound,
    GrindstoneSide,
    LoomBottom,
    LoomFront,
    LoomSide,
    LoomTop,
    LecternBase,
    LecternFront,
    LecternSides,
    LecternTop,
    CauldronBottom,
    CauldronInner,
    CauldronSide,
    CauldronTop,
    LanternTexture,
    BookshelfTexture,
    JackOLanternTexture,
    PumpkinSide,
    PumpkinTop,
    CarvedPumpkinTexture,
    BeetrootStage0,
    BeetrootStage1,
    BeetrootStage2,
    BeetrootStage3,
    SmoothStoneTexture,
    SmoothStoneSlabSide,
    WhiteWoolTexture,
    OrangeWoolTexture,
    MagentaWoolTexture,
    LightBlueWoolTexture,
    YellowWoolTexture,
    LimeWoolTexture,
    PinkWoolTexture,
    GrayWoolTexture,
    LightGrayWoolTexture,
    CyanWoolTexture,
    PurpleWoolTexture,
    BlueWoolTexture,
    BrownWoolTexture,
    GreenWoolTexture,
    RedWoolTexture,
    BlackWoolTexture,
    OakSaplingTexture,
    SpruceSaplingTexture,
    BirchSaplingTexture,
    DarkOakSaplingTexture,
    CherrySaplingTexture,
    PaleOakSaplingTexture,
    MangrovePropaguleTexture,
    // REDSTONE_CORE: the atlas has four unused cells after tile 547.
    RedstoneDustTexture = 548,
    LeverTexture,
    RedstoneLampTexture,
    RedstoneLampLitTexture,
    // REDSTONE_COMPONENTS_2: appended atlas entries, after existing tiles 0..551.
    RepeaterTexture,
    RepeaterLitTexture,
    RedstoneTorchOffTexture,
    RedstoneTorchLitTexture,
    OakButtonTexture,
    SpruceButtonTexture,
    BirchButtonTexture,
    JungleButtonTexture,
    AcaciaButtonTexture,
    DarkOakButtonTexture,
    MangroveButtonTexture,
    CherryButtonTexture,
    PaleOakButtonTexture,
    BambooButtonTexture,
    CrimsonButtonTexture,
    WarpedButtonTexture,
    PolishedBlackstoneButtonTexture,
    StoneButtonTexture,
    OakPressurePlateTexture,
    SprucePressurePlateTexture,
    BirchPressurePlateTexture,
    JunglePressurePlateTexture,
    AcaciaPressurePlateTexture,
    DarkOakPressurePlateTexture,
    MangrovePressurePlateTexture,
    CherryPressurePlateTexture,
    PaleOakPressurePlateTexture,
    BambooPressurePlateTexture,
    CrimsonPressurePlateTexture,
    WarpedPressurePlateTexture,
    PolishedBlackstonePressurePlateTexture,
    StonePressurePlateTexture,
    LightWeightedPressurePlateTexture,
    HeavyWeightedPressurePlateTexture,
    // REDSTONE_PISTON_RENDER: tiles 586..590
    PistonTopTexture,
    PistonTopStickyTexture,
    PistonBottomTexture,
    PistonInnerTexture,
    PistonSideTexture,
    // LUSH_EXTRAS: block atlas cells 591..593
    AzaleaTop,
    FloweringAzaleaTop,
    AzaleaPlant,
    // HOPPER_BLOCK: tiles 594..596 (BlockRows raised from 99 to 100)
    HopperOutside,
    HopperInside,
    HopperTop,
    // REDSTONE_NOTE_DAYLIGHT: tiles 597..600
    NoteBlockTexture,
    DaylightSensorTopTexture,
    DaylightSensorSideTexture,
    DaylightSensorInvertedTopTexture,
    // REDSTONE_DUST_SHAPE: tiles 601..603
    DustDotTexture,
    DustLine0Texture,
    DustLine1Texture,
    // REDSTONE_OBSERVER_TARGET: tiles 604..610
    ObserverFrontTexture,
    ObserverBackTexture,
    ObserverBackOnTexture,
    ObserverSideTexture,
    ObserverTopTexture,
    TargetSideTexture,
    TargetTopTexture,
    TntSideTexture,
    TntTopTexture,
    TntBottomTexture,
    TntFlashSideTexture,
    TntFlashTopTexture,
    TntFlashBottomTexture,
    PrismarineTexture,
    PrismarineBricksTexture,
    DarkPrismarineTexture,
    SeaLanternTexture,
    // REDSTONE_DISPENSER: tiles 621..624
    DispenserFrontTexture,
    DispenserFrontVerticalTexture,
    DropperFrontTexture,
    DropperFrontVerticalTexture,
    BambooStalk,
    BambooSmallLeaves,
    BambooLargeLeaves,
    BambooSapling,
    // SEA_FLOOR_CORAL_DEAD (same order as the Block enum and generate_atlas.py)
    DeadTubeCoralBlock,
    DeadBrainCoralBlock,
    DeadBubbleCoralBlock,
    DeadFireCoralBlock,
    DeadHornCoralBlock,
    DeadTubeCoral,
    DeadBrainCoral,
    DeadBubbleCoral,
    DeadFireCoral,
    DeadHornCoral,
    DeadTubeCoralFan,
    DeadBrainCoralFan,
    DeadBubbleCoralFan,
    DeadFireCoralFan,
    DeadHornCoralFan,
    // REDSTONE_COMPARATOR: atlas tiles 644..645.
    ComparatorTexture,
    ComparatorOnTexture,
    // CryingObsidian
    CryingObsidian,
    QuartzBottom,
    QuartzSide,
    QuartzTop,
    // REDSTONE_NEW_SAPLINGS: atlas tiles 650..651
    JungleSaplingTexture,
    AcaciaSaplingTexture,
    EnchantingTableTop,
    EnchantingTableBottom,
    EnchantingTableSide,
    // TRAPPED_CHEST_TEXTURES: atlas tiles 655..657 (entity/chest/trapped.png)
    TrappedChestTop,
    TrappedChestSide,
    TrappedChestFront,
    // TRIPWIRE: atlas tiles 658..659 (blocks/tripwire_hook.png, blocks/tripwire.png)
    TripwireHookTexture,
    TripwireTexture,
    // COPPER_BULB: atlas tiles 660..675 (oxidation x lit x powered, in id order)
    CopperBulbTile0,
    CopperBulbTile1,
    CopperBulbTile2,
    CopperBulbTile3,
    CopperBulbTile4,
    CopperBulbTile5,
    CopperBulbTile6,
    CopperBulbTile7,
    CopperBulbTile8,
    CopperBulbTile9,
    CopperBulbTile10,
    CopperBulbTile11,
    CopperBulbTile12,
    CopperBulbTile13,
    CopperBulbTile14,
    CopperBulbTile15,
    // HONEY_BLOCK: atlas tiles 676..678
    HoneyBlockTop,
    HoneyBlockSide,
    HoneyBlockBottom,
    // CRAFTER: atlas tiles 679..688
    CrafterTop,
    CrafterTopTriggered,
    CrafterBottom,
    CrafterNorth,
    CrafterSouth,
    CrafterSouthTriggered,
    CrafterEast,
    CrafterEastTriggered,
    CrafterWest,
    CrafterWestTriggered,
    RailTexture,
    RailCornerTexture,
    PoweredRailTexture,
    PoweredRailOnTexture,
    DetectorRailTexture,
    DetectorRailOnTexture,
    ActivatorRailTexture,
    ActivatorRailOnTexture,
    StemTexture, // MELON_STEMS: tile 697
    PolishedBlackstoneBricks,
    BasaltTop,
    BasaltSide,
    MudBrick,
    CrackedPolishedBlackStoneBrick,
    GoldBlock,
    BoneBlockTop,
    BoneBlockSide,
    GildedBlackstone,
    PackedMud,
    SoulSand,
    ReinforcedDeepslateBottom,
    ReinforcedDeepslateTop,
    ReinforcedDeepslateSide,
    glowstone,
    CrakedStoneBrick,
    MossyStoneBrick,
    PolishedBasaltTop,
    PolishedBasaltSide,
    ChiseledPolishedBlackstone,
    // CARPETS: 16 تيكستر
    WhiteCarpetTexture,
    OrangeCarpetTexture,
    MagentaCarpetTexture,
    LightBlueCarpetTexture,
    YellowCarpetTexture,
    LimeCarpetTexture,
    PinkCarpetTexture,
    GrayCarpetTexture,
    LightGrayCarpetTexture,
    CyanCarpetTexture,
    PurpleCarpetTexture,
    BlueCarpetTexture,
    BrownCarpetTexture,
    GreenCarpetTexture,
    RedCarpetTexture,
    BlackCarpetTexture,
    // STAINED_GLASS
    WhiteStainedGlassTexture,
    LightGrayStainedGlassTexture,
    BlackStainedGlassTexture,
    BrownStainedGlassTexture,
    WaxedCopperBlock,
    WaxedOxidizedCopper,
    WaxedOxidizedCutCopper,
    Sulfer,
    Cinnebar,
    GlassPaneTexture,
    AcaciaWood,
    WaxedChiseledCopper,
    WaxedOxidizedCopperTrapdoor = 700,
    CandleTexture = 701,
    CandleLitTexture,
    WhiteCandleTexture,
    WhiteCandleLitTexture,
    OrangeCandleTexture,
    OrangeCandleLitTexture,
    MagentaCandleTexture,
    MagentaCandleLitTexture,
    LightBlueCandleTexture,
    LightBlueCandleLitTexture,
    YellowCandleTexture,
    YellowCandleLitTexture,
    LimeCandleTexture,
    LimeCandleLitTexture,
    PinkCandleTexture,
    PinkCandleLitTexture,
    GrayCandleTexture,
    GrayCandleLitTexture,
    LightGrayCandleTexture,
    LightGrayCandleLitTexture,
    CyanCandleTexture,
    CyanCandleLitTexture,
    PurpleCandleTexture,
    PurpleCandleLitTexture,
    BlueCandleTexture,
    BlueCandleLitTexture,
    BrownCandleTexture,
    BrownCandleLitTexture,
    GreenCandleTexture,
    GreenCandleLitTexture,
    RedCandleTexture,
    RedCandleLitTexture,
    BlackCandleTexture,
    BlackCandleLitTexture,
    RedPoplarLaeves,
    ShortDryGrassTexture,
    PoplarlLogTop,
    PoplarLog,
    PotentSulfer,
    SmitingTableSide,
    SmitingTableBottom,
    SmitingTableTop,
    SmitingTableFront,
    SmoothQuartz,
    OxidizedCopperLanternTexture,
    WaxedCutCopperTexture,
    WaxedCutCopperStairsTexture,
    WhiteStainedGlassPaneTexture,
    YellowStainedGlassPaneTexture,
    NetherWartStage0Texture,
    NetherWartStage1Texture,
    NetherWartStage2Texture,
    // OVERWORLD_FULL_BLOCKS_TILES: appended at the end to preserve atlas indices.
    EmeraldOreTexture,
    DeepslateEmeraldOreTexture,
    EmeraldBlockTexture,
    RawGoldBlockTexture,
    SmoothRedSandstoneTexture,
    InfestedStoneTexture,
    InfestedCobblestoneTexture,
    InfestedStoneBricksTexture,
    InfestedMossyStoneBricksTexture,
    InfestedCrackedStoneBricksTexture,
    InfestedChiseledStoneBricksTexture,
    InfestedDeepslateTexture,
    OakWoodSide,
    OakWoodTop,
    SpruceWoodSide,
    SpruceWoodTop,
    BirchWoodSide,
    BirchWoodTop,
    JungleWoodSide,
    JungleWoodTop,
    DarkOakWoodSide,
    DarkOakWoodTop,
    MangroveWoodSide,
    MangroveWoodTop,
    CherryWoodSide,
    CherryWoodTop,
    BambooBlockSide,
    BambooBlockTop,
    StrippedBambooBlockSide,
    StrippedBambooBlockTop,
    StrippedOakWoodSide,
    StrippedOakWoodTop,
    StrippedSpruceWoodSide,
    StrippedSpruceWoodTop,
    StrippedBirchWoodSide,
    StrippedBirchWoodTop,
    StrippedJungleWoodSide,
    StrippedJungleWoodTop,
    StrippedDarkOakWoodSide,
    StrippedDarkOakWoodTop,
    StrippedMangroveWoodSide,
    StrippedMangroveWoodTop,
    StrippedCherryWoodSide,
    StrippedCherryWoodTop,
    JukeboxSide,
    JukeboxTop,
    LodestoneSide,
    LodestoneTop,
    CocoaStage0Texture = 801, // COCOA_V1: tiles 801..803
    CocoaStage1Texture,
    CocoaStage2Texture,
    BellTop, // BELL: tiles 804..806
    BellSide,
    BellBottom,
    AnvilSide, // ANVIL: tiles 807..810
    AnvilTop,
    ChippedAnvilTop,
    DamagedAnvilTop,
    SmithingTableTop,    // SMITHING_TABLE
    SmithingTableBottom, // SMITHING_TABLE
    SmithingTableFront,  // SMITHING_TABLE
    SmithingTableSide,   // SMITHING_TABLE
    SoulSoil,
    WarpedNyliumSide,
    WarpedNylium,
    WarpedWartBlock,
    Shroomlight,
    CrimsonNyliumSide,
    CrimsonNylium,
    NetherWartBlock,
    AncientDebrisTop,
    AncientDebrisSide,
    NetherBricks,
    // NETHER_PLANTS
    MagmaBlock,
    CrimsonFungus,
    WarpedFungus,
    CrimsonRoots,
    WarpedRoots,
    NetherSprouts,
    TwistingVines,
    TwistingVinesPlant,
    Ladder, // LADDER
};

// TURTLE_EGGS: 12 block ids = (number of eggs 1-4) x (crack stage 0-2).
inline bool isTurtleEgg(Block block) {
    return block >= Block::TurtleEgg1 && block <= Block::TurtleEgg4VeryCracked;
}
inline int turtleEggCount(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::TurtleEgg1)) / 3 + 1;
}
inline int turtleEggCrack(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::TurtleEgg1)) % 3;
}
inline Block turtleEggBlock(int count, int crack) {
    const int clampedCount = std::clamp(count, 1, 4);
    const int clampedCrack = std::clamp(crack, 0, 2);
    return static_cast<Block>(static_cast<int>(Block::TurtleEgg1) + (clampedCount - 1) * 3 +
                              clampedCrack);
}

inline bool isTerracottaBlock(Block block) {
    return (block >= Block::Terracotta && block <= Block::LightGrayTerracotta) ||
           (block >= Block::MagentaTerracotta && block <= Block::BlackTerracotta) ||
           (block >= Block::WhiteGlazedTerracotta && block <= Block::BlackGlazedTerracotta);
}

inline Block glazedTerracottaOf(Block block) {
    switch (block) {
    case Block::WhiteTerracotta:
        return Block::WhiteGlazedTerracotta;
    case Block::OrangeTerracotta:
        return Block::OrangeGlazedTerracotta;
    case Block::MagentaTerracotta:
        return Block::MagentaGlazedTerracotta;
    case Block::LightBlueTerracotta:
        return Block::LightBlueGlazedTerracotta;
    case Block::YellowTerracotta:
        return Block::YellowGlazedTerracotta;
    case Block::LimeTerracotta:
        return Block::LimeGlazedTerracotta;
    case Block::PinkTerracotta:
        return Block::PinkGlazedTerracotta;
    case Block::GrayTerracotta:
        return Block::GrayGlazedTerracotta;
    case Block::LightGrayTerracotta:
        return Block::LightGrayGlazedTerracotta;
    case Block::CyanTerracotta:
        return Block::CyanGlazedTerracotta;
    case Block::PurpleTerracotta:
        return Block::PurpleGlazedTerracotta;
    case Block::BlueTerracotta:
        return Block::BlueGlazedTerracotta;
    case Block::BrownTerracotta:
        return Block::BrownGlazedTerracotta;
    case Block::GreenTerracotta:
        return Block::GreenGlazedTerracotta;
    case Block::RedTerracotta:
        return Block::RedGlazedTerracotta;
    case Block::BlackTerracotta:
        return Block::BlackGlazedTerracotta;
    default:
        return Block::Air;
    }
}

inline bool isConcreteBlock(Block block) {
    return block >= Block::WhiteConcrete && block <= Block::BlackConcrete;
}

inline bool isConcretePowderBlock(Block block) {
    return block >= Block::WhiteConcretePowder && block <= Block::BlackConcretePowder;
}

// STAINED_GLASS
inline bool isStainedGlassBlock(Block block) {
    return block >= Block::WhiteStainedGlass && block <= Block::BrownStainedGlass;
}

inline int stainedGlassColorIndex(Block block) {
    if (!isStainedGlassBlock(block)) return -1;
    // white=0, light_gray=1, black=2, brown=3
    static const int indices[] = {0, 1, 2, 3};
    return indices[static_cast<int>(block) - static_cast<int>(Block::WhiteStainedGlass)];
}

// CARPETS
inline bool isCarpetBlock(Block block) {
    return block >= Block::WhiteCarpet && block <= Block::BlackCarpet;
}

inline int carpetColorIndex(Block block) {
    return isCarpetBlock(block) ?
        static_cast<int>(block) - static_cast<int>(Block::WhiteCarpet) : -1;
}

inline int concreteColorIndex(Block block) {
    if (isConcreteBlock(block)) {
        return static_cast<int>(block) - static_cast<int>(Block::WhiteConcrete);
    }
    if (isConcretePowderBlock(block)) {
        return static_cast<int>(block) - static_cast<int>(Block::WhiteConcretePowder);
    }
    return -1;
}

inline Block concreteFromPowder(Block powder) {
    if (!isConcretePowderBlock(powder))
        return Block::Air;
    return static_cast<Block>(static_cast<int>(Block::WhiteConcrete) + static_cast<int>(powder) -
                              static_cast<int>(Block::WhiteConcretePowder));
}

inline bool isStrippedLogBlock(Block block) {
    return (block >= Block::StrippedOakLog && block <= Block::StrippedDarkOakLog) ||
           block == Block::StrippedMangroveLog || block == Block::StrippedPaleOakLog ||
           block == Block::StrippedPaleOakWood;
}

inline Block unstrippedLogBlock(Block block) {
    switch (block) {
    case Block::StrippedOakLog:
        return Block::Wood;
    case Block::StrippedJungleLog:
        return Block::JungleLog;
    case Block::StrippedAcaciaLog:
        return Block::AcaciaLog;
    case Block::StrippedSpruceLog:
        return Block::SpruceLog;
    case Block::StrippedBirchLog:
        return Block::BirchLog;
    case Block::StrippedCherryLog:
        return Block::CherryLog;
    case Block::StrippedDarkOakLog:
        return Block::DarkOakLog;
    case Block::StrippedMangroveLog:
        return Block::MangroveLog;
    case Block::StrippedPaleOakLog:
        return Block::PaleOakLog; // PALE_GARDEN
    case Block::StrippedPaleOakWood:
        return Block::PaleOakWood; // PALE_OAK_WOOD
    default:
        return block;
    }
}

inline Block strippedLogBlock(Block block) {
    switch (block) {
    case Block::Wood:
        return Block::StrippedOakLog;
    case Block::JungleLog:
        return Block::StrippedJungleLog;
    case Block::AcaciaLog:
        return Block::StrippedAcaciaLog;
    case Block::SpruceLog:
        return Block::StrippedSpruceLog;
    case Block::BirchLog:
        return Block::StrippedBirchLog;
    case Block::CherryLog:
        return Block::StrippedCherryLog;
    case Block::DarkOakLog:
        return Block::StrippedDarkOakLog;
    case Block::MangroveLog:
        return Block::StrippedMangroveLog;
    case Block::PaleOakLog:
        return Block::StrippedPaleOakLog; // PALE_GARDEN
    case Block::PaleOakWood:
        return Block::StrippedPaleOakWood; // PALE_OAK_WOOD
    default:
        return Block::Air;
    }
}

// LYING_LOGS
inline bool isLyingLog(Block block) {
    return block >= Block::LyingOakLogX && block <= Block::LyingBirchLogZ;
}
inline bool lyingAlongX(Block block) {
    return block == Block::LyingOakLogX || block == Block::LyingBirchLogX;
}
inline Block uprightLog(Block block) {
    return block == Block::LyingOakLogX || block == Block::LyingOakLogZ ? Block::Wood : Block::BirchLog;
}
// Whether the bark on this face has to be turned by 90 degrees.
inline bool rotateBark(Block block, int face) {
    if (!isLyingLog(block))
        return false;
    return lyingAlongX(block) ? face >= 2 : face < 2;
}

inline bool isLogBlock(Block block) {
    if (isLyingLog(block))
        return true;
    const Block base = unstrippedLogBlock(block);
    return base == Block::Wood || base == Block::JungleLog || base == Block::AcaciaLog ||
           base == Block::SpruceLog || base == Block::BirchLog || base == Block::CherryLog ||
           base == Block::DarkOakLog || base == Block::MangroveLog || base == Block::PaleOakLog ||
           base == Block::PaleOakWood;
}

inline bool isCopperBlock(Block block) {
    return (block >= Block::CopperBlock && block <= Block::OxidizedChiseledCopperBlock) ||
           (block >= Block::CopperGrate && block <= Block::OxidizedCopperGrate);
}

inline Block nextCopperOxidationStage(Block block) {
    if (redstone::isCopperBulb(block)) { // COPPER_BULB: the next stage keeps lit / powered
        return redstone::copperBulbOxidation(block) >= 3
                   ? block
                   : static_cast<Block>(static_cast<int>(block) + 4);
    }
    if (!isCopperBlock(block))
        return block;
    if (block >= Block::CopperGrate && block <= Block::OxidizedCopperGrate) {
        return block == Block::OxidizedCopperGrate
                   ? block
                   : static_cast<Block>(static_cast<int>(block) + 1);
    }
    const int offset = static_cast<int>(block) - static_cast<int>(Block::CopperBlock);
    return offset % 4 == 3 ? block : static_cast<Block>(static_cast<int>(block) + 1);
}

inline int stonecutterBaseRecipeCount(Block input) {
    if (input == Block::Tuff)
        return 4;
    if (input == Block::Granite || input == Block::Andesite || input == Block::Diorite)
        return 1;
    if (input == Block::Deepslate)
        return 5;
    if (input == Block::CobbledDeepslate)
        return 4;
    if (input == Block::Stone)
        return 2;
    if (input == Block::Sandstone)
        return 2;
    if (input == Block::RedSandstone)
        return 2;
    if (input >= Block::CopperBlock && input <= Block::OxidizedCopperBlock)
        return 3;
    if (input >= Block::CutCopperBlock && input <= Block::OxidizedCutCopperBlock)
        return 1;
    return 0;
}

inline Block stonecutterBaseRecipeResult(Block input, int recipe) {
    if (input == Block::Tuff) {
        return recipe == 0   ? Block::ChiseledTuff
               : recipe == 1 ? Block::PolishedTuff
               : recipe == 2 ? Block::TuffBricks
               : recipe == 3 ? Block::ChiseledTuffBricks
                             : Block::Air;
    }
    if (input == Block::Granite && recipe == 0)
        return Block::PolishedGranite;
    if (input == Block::Andesite && recipe == 0)
        return Block::PolishedAndesite;
    if (input == Block::Diorite && recipe == 0)
        return Block::PolishedDiorite;
    if (input == Block::Deepslate) {
        return recipe == 0   ? Block::CobbledDeepslate
               : recipe == 1 ? Block::ChiseledDeepslate
               : recipe == 2 ? Block::PolishedDeepslate
               : recipe == 3 ? Block::DeepslateBricks
               : recipe == 4 ? Block::DeepslateTiles
                             : Block::Air;
    }
    if (input == Block::CobbledDeepslate) {
        return recipe == 0   ? Block::ChiseledDeepslate
               : recipe == 1 ? Block::PolishedDeepslate
               : recipe == 2 ? Block::DeepslateBricks
               : recipe == 3 ? Block::DeepslateTiles
                             : Block::Air;
    }
    if (input == Block::Stone) {
        return recipe == 0   ? Block::StoneBricks
               : recipe == 1 ? Block::ChiseledStoneBricks
                             : Block::Air;
    }
    if (input == Block::Sandstone) {
        return recipe == 0   ? Block::ChiseledSandstone
               : recipe == 1 ? Block::CutSandstone
                             : Block::Air;
    }
    if (input == Block::RedSandstone) {
        return recipe == 0   ? Block::ChiseledRedSandstone
               : recipe == 1 ? Block::CutRedSandstone
                             : Block::Air;
    }
    if (input >= Block::CopperBlock && input <= Block::OxidizedCopperBlock) {
        const int stage = static_cast<int>(input) - static_cast<int>(Block::CopperBlock);
        if (recipe == 0)
            return static_cast<Block>(static_cast<int>(Block::CutCopperBlock) + stage);
        if (recipe == 1)
            return static_cast<Block>(static_cast<int>(Block::ChiseledCopperBlock) + stage);
        if (recipe == 2)
            return static_cast<Block>(static_cast<int>(Block::CopperGrate) + stage);
    }
    if (input >= Block::CutCopperBlock && input <= Block::OxidizedCutCopperBlock && recipe == 0) {
        const int stage = static_cast<int>(input) - static_cast<int>(Block::CutCopperBlock);
        return static_cast<Block>(static_cast<int>(Block::ChiseledCopperBlock) + stage);
    }
    return Block::Air;
}

inline int stonecutterBaseRecipeOutputCount(Block input, int recipe) {
    if (stonecutterBaseRecipeResult(input, recipe) == Block::Air)
        return 0;
    if (input == Block::Granite || input == Block::Andesite || input == Block::Diorite ||
        input == Block::Tuff)
        return 1;
    if (input == Block::Deepslate || input == Block::CobbledDeepslate)
        return 1;
    if (input == Block::Sandstone || input == Block::RedSandstone)
        return 1;
    if (input == Block::Stone ||
        (input >= Block::CutCopperBlock && input <= Block::OxidizedCutCopperBlock)) {
        return 1;
    }
    return 4;
}

// SHAPED_BLOCKS: after the recipes above, every block that has a slab / stairs / wall can also be
// cut into them (see ShapedBlocks.hpp).
inline int stonecutterRecipeCount(Block input) {
    return stonecutterBaseRecipeCount(input) + shapedStonecutterCount(input);
}

inline Block stonecutterRecipeResult(Block input, int recipe) {
    const int baseCount = stonecutterBaseRecipeCount(input);
    return recipe < baseCount ? stonecutterBaseRecipeResult(input, recipe)
                              : shapedStonecutterResult(input, recipe - baseCount);
}

inline int stonecutterRecipeOutputCount(Block input, int recipe) {
    const int baseCount = stonecutterBaseRecipeCount(input);
    return recipe < baseCount ? stonecutterBaseRecipeOutputCount(input, recipe)
                              : shapedStonecutterOutputCount(input, recipe - baseCount);
}

// WOOD_DOORS / METAL_DOORS: door "types" 0 Oak, 1 Spruce, 2 Birch, 3 Jungle, 4 Acacia, 5 Dark Oak,
// 6 Mangrove, 7 Cherry, 8 Pale Oak, 9 Bamboo, 10 Crimson, 11 Warped, 12 Poplar, 13 Iron,
// 14 Copper, 15 Exposed Copper, 16 Weathered Copper, 17 Oxidized Copper. Every type has its own
// door (16 states) and trapdoor (8 states). Oak keeps the original block ids, the other woods
// and the metals are three separate runs of ids. The helpers keep their old "Oak" names and
// answer for every type, so code that only asks "is this a door?" works for all of them.
inline constexpr int WoodTypeCount = 19;
inline constexpr int FirstMetalDoorType = 13;
inline constexpr int DoorStateCount = 16;
inline constexpr int TrapdoorStateCount = 8;

inline bool isWoodDoorRange(Block block) {
    return block >= Block::SpruceDoorBottomNorthClosed && block <= Block::PoplarDoorTopWestOpen;
}

inline bool isMetalDoorRange(Block block) {
    return (block >= Block::IronDoorBottomNorthClosed &&
            block <= Block::OxidizedCopperDoorTopWestOpen) ||
           (block >= Block::WaxedOxidizedCopperDoorState0 &&
            block <= Block::WaxedOxidizedCopperDoorStateLast);
}

inline bool isOakDoorBlock(Block block) {
    return (block >= Block::OakDoorBottomNorthClosed && block <= Block::OakDoorTopWestOpen) ||
           isWoodDoorRange(block) || isMetalDoorRange(block);
}

// 0..15 inside the group of one type: bit 3 = top half, bit 2 = open, bits 0-1 = facing.
inline int woodDoorState(Block block) {
    const int id = static_cast<int>(block);
    if (block >= Block::WaxedOxidizedCopperDoorState0 &&
        block <= Block::WaxedOxidizedCopperDoorStateLast)
        return id - static_cast<int>(Block::WaxedOxidizedCopperDoorState0);
    if (isMetalDoorRange(block)) {
        return (id - static_cast<int>(Block::IronDoorBottomNorthClosed)) % DoorStateCount;
    }
    if (isWoodDoorRange(block)) {
        return (id - static_cast<int>(Block::SpruceDoorBottomNorthClosed)) % DoorStateCount;
    }
    return id - static_cast<int>(Block::OakDoorBottomNorthClosed);
}

inline int woodDoorType(Block block) {
    if (block >= Block::WaxedOxidizedCopperDoorState0 &&
        block <= Block::WaxedOxidizedCopperDoorStateLast)
        return FirstMetalDoorType + 5;
    if (isMetalDoorRange(block)) {
        return FirstMetalDoorType +
               (static_cast<int>(block) - static_cast<int>(Block::IronDoorBottomNorthClosed)) /
                   DoorStateCount;
    }
    if (isWoodDoorRange(block)) {
        return 1 +
               (static_cast<int>(block) - static_cast<int>(Block::SpruceDoorBottomNorthClosed)) /
                   DoorStateCount;
    }
    return 0;
}

inline bool isOakDoorTop(Block block) {
    return isOakDoorBlock(block) && woodDoorState(block) >= 8;
}

inline bool isOakDoorOpen(Block block) {
    return isOakDoorBlock(block) && woodDoorState(block) % 8 >= 4;
}

inline int oakDoorFacing(Block block) {
    return isOakDoorBlock(block) ? woodDoorState(block) % 4 : 0;
}

inline Block makeWoodDoorBlock(int woodType, bool top, int facing, bool open) {
    const int state = (top ? 8 : 0) + (open ? 4 : 0) + ((facing % 4 + 4) % 4);
    if (woodType == FirstMetalDoorType + 5)
        return static_cast<Block>(static_cast<int>(Block::WaxedOxidizedCopperDoorState0) + state);
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return static_cast<Block>(static_cast<int>(Block::OakDoorBottomNorthClosed) + state);
    }
    if (woodType >= FirstMetalDoorType) {
        return static_cast<Block>(static_cast<int>(Block::IronDoorBottomNorthClosed) +
                                  (woodType - FirstMetalDoorType) * DoorStateCount + state);
    }
    return static_cast<Block>(static_cast<int>(Block::SpruceDoorBottomNorthClosed) +
                              (woodType - 1) * DoorStateCount + state);
}

inline Block makeOakDoorBlock(bool top, int facing, bool open) {
    return makeWoodDoorBlock(0, top, facing, open);
}

inline bool isWoodTrapdoorRange(Block block) {
    return block >= Block::SpruceTrapdoorNorthClosed && block <= Block::PoplarTrapdoorWestOpen;
}

inline bool isMetalTrapdoorRange(Block block) {
    return (block >= Block::IronTrapdoorNorthClosed &&
            block <= Block::OxidizedCopperTrapdoorWestOpen) ||
           (block >= Block::WaxedOxidizedCopperTrapdoor &&
            block <= Block::WaxedOxidizedCopperTrapdoorStateLast);
}

inline bool isOakTrapdoorBlock(Block block) {
    return (block >= Block::OakTrapdoorNorthClosed && block <= Block::OakTrapdoorWestOpen) ||
           isWoodTrapdoorRange(block) || isMetalTrapdoorRange(block);
}

// 0..7: bit 2 = open, bits 0-1 = facing.
inline int woodTrapdoorState(Block block) {
    const int id = static_cast<int>(block);
    if (id >= static_cast<int>(Block::WaxedOxidizedCopperTrapdoor) &&
        id <= static_cast<int>(Block::WaxedOxidizedCopperTrapdoorStateLast))
        return id - static_cast<int>(Block::WaxedOxidizedCopperTrapdoor);
    if (isMetalTrapdoorRange(block)) {
        return (id - static_cast<int>(Block::IronTrapdoorNorthClosed)) % TrapdoorStateCount;
    }
    if (isWoodTrapdoorRange(block)) {
        return (id - static_cast<int>(Block::SpruceTrapdoorNorthClosed)) % TrapdoorStateCount;
    }
    return id - static_cast<int>(Block::OakTrapdoorNorthClosed);
}

inline int woodTrapdoorType(Block block) {
    if (block >= Block::WaxedOxidizedCopperTrapdoor &&
        block <= Block::WaxedOxidizedCopperTrapdoorStateLast)
        return FirstMetalDoorType + 5;
    if (isMetalTrapdoorRange(block)) {
        return FirstMetalDoorType +
               (static_cast<int>(block) - static_cast<int>(Block::IronTrapdoorNorthClosed)) /
                   TrapdoorStateCount;
    }
    if (isWoodTrapdoorRange(block)) {
        return 1 + (static_cast<int>(block) - static_cast<int>(Block::SpruceTrapdoorNorthClosed)) /
                       TrapdoorStateCount;
    }
    return 0;
}

inline bool isOakTrapdoorOpen(Block block) {
    return isOakTrapdoorBlock(block) && woodTrapdoorState(block) >= 4;
}

inline int oakTrapdoorFacing(Block block) {
    return isOakTrapdoorBlock(block) ? woodTrapdoorState(block) % 4 : 0;
}

inline Block makeWoodTrapdoorBlock(int woodType, int facing, bool open) {
    const int state = (open ? 4 : 0) + ((facing % 4 + 4) % 4);
    if (woodType == FirstMetalDoorType + 5)
        return static_cast<Block>(static_cast<int>(Block::WaxedOxidizedCopperTrapdoor) + state);
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return static_cast<Block>(static_cast<int>(Block::OakTrapdoorNorthClosed) + state);
    }
    if (woodType >= FirstMetalDoorType) {
        return static_cast<Block>(static_cast<int>(Block::IronTrapdoorNorthClosed) +
                                  (woodType - FirstMetalDoorType) * TrapdoorStateCount + state);
    }
    return static_cast<Block>(static_cast<int>(Block::SpruceTrapdoorNorthClosed) +
                              (woodType - 1) * TrapdoorStateCount + state);
}

inline Block makeOakTrapdoorBlock(int facing, bool open) {
    return makeWoodTrapdoorBlock(0, facing, open);
}

// The trapdoor that is kept in the inventory (north, closed) for every type.
// WOOD_FENCES: fences and fence gates. Wood type numbers are the same as for the doors
// (0 oak .. 12 poplar); the metal door types that come after them have no fences.
inline constexpr int FenceWoodCount = 13;
// One fence block per wood. A fence gate has 8 states: (open ? 4 : 0) + facing, where facing is
// 0 north, 1 east, 2 south, 3 west (the way the player looked when placing it).
inline bool isFenceBlock(Block block) {
    return block >= Block::OakFence && block <= Block::PoplarFence;
}
inline int fenceWoodType(Block block) {
    return isFenceBlock(block) ? static_cast<int>(block) - static_cast<int>(Block::OakFence) : 0;
}
inline Block makeFenceBlock(int woodType) {
    const int type =
        woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakFence) + type);
}
inline bool isFenceGateBlock(Block block) {
    return block >= Block::OakFenceGateNorthClosed && block <= Block::PoplarFenceGateWestOpen;
}
inline int fenceGateIndex(Block block) {
    return static_cast<int>(block) - static_cast<int>(Block::OakFenceGateNorthClosed);
}
inline int fenceGateWoodType(Block block) {
    return isFenceGateBlock(block) ? fenceGateIndex(block) / 8 : 0;
}
inline int fenceGateFacing(Block block) {
    return isFenceGateBlock(block) ? fenceGateIndex(block) % 4 : 0;
}
inline bool isFenceGateOpen(Block block) {
    return isFenceGateBlock(block) && (fenceGateIndex(block) % 8) >= 4;
}
inline Block makeFenceGateBlock(int woodType, int facing, bool open) {
    const int type =
        woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakFenceGateNorthClosed) + type * 8 +
                              (open ? 4 : 0) + ((facing % 4) + 4) % 4);
}
// The gate that is kept in the inventory and dropped: north, closed.
inline bool isFenceGateItemBlock(Block block) {
    return isFenceGateBlock(block) && (fenceGateIndex(block) % 8) == 0;
}
// Crimson and Warped are nether woods: their fences only join each other.
inline bool isNetherWood(int woodType) {
    return woodType == 10 || woodType == 11;
}

inline TextureTile woodPlanksTile(int woodType) {
    switch (woodType) {
    case 0:
        return TextureTile::OakPlanks;
    case 2:
        return TextureTile::BirchPlanks;
    case 3:
        return TextureTile::JunglePlanks;
    case 4:
        return TextureTile::AcaciaPlanks;
    case 5:
        return TextureTile::DarkOakPlanks;
    default:
        break;
    }
    // Spruce (1), Mangrove (6) ... Poplar (12): their planks tiles follow each other.
    constexpr int order[FenceWoodCount] = {-1, 0, -1, -1, -1, -1, 1, 2, 3, 4, 5, 6, 7};
    const int index = (woodType >= 0 && woodType < FenceWoodCount) ? order[woodType] : -1;
    if (index < 0)
        return TextureTile::OakPlanks;
    return static_cast<TextureTile>(static_cast<int>(TextureTile::SprucePlanks) + index);
}

// WOOD_SIGNS: signs. Wood type numbers are the same as for the doors (0 oak .. 12 poplar).
// Standing signs: 16 per wood, one for every 22.5 degrees. The rotation is the way the front of
// the sign looks: 0 south (+z), 4 east (+x), 8 north (-z), 12 west (-x). Wall signs: 4 per wood,
// facing 0 south, 1 east, 2 north, 3 west (the way the front looks; the wall is behind it).
inline bool isStandingSignBlock(Block block) {
    return block >= Block::OakSign0 && block <= Block::PoplarSign15;
}
inline bool isWallSignBlock(Block block) {
    return block >= Block::OakWallSignSouth && block <= Block::PoplarWallSignWest;
}
inline bool isSignBlock(Block block) {
    return isStandingSignBlock(block) || isWallSignBlock(block);
}
inline int signWoodType(Block block) {
    if (isStandingSignBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::OakSign0)) / 16;
    }
    if (isWallSignBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::OakWallSignSouth)) / 4;
    }
    return 0;
}
// 0..15: the way the front looks, in steps of 22.5 degrees (a wall sign: 0, 4, 8 or 12).
inline int signRotation(Block block) {
    if (isStandingSignBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::OakSign0)) % 16;
    }
    if (isWallSignBlock(block)) {
        return ((static_cast<int>(block) - static_cast<int>(Block::OakWallSignSouth)) % 4) * 4;
    }
    return 0;
}
inline Block makeStandingSign(int woodType, int rotation) {
    const int type =
        woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakSign0) + type * 16 +
                              ((rotation % 16) + 16) % 16);
}
inline Block makeWallSign(int woodType, int facing) {
    const int type =
        woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakWallSignSouth) + type * 4 +
                              ((facing % 4) + 4) % 4);
}
// The sign that is kept in the inventory and dropped: standing, turn 0.
inline bool isSignItemBlock(Block block) {
    return isStandingSignBlock(block) && signRotation(block) == 0;
}

inline bool isTrapdoorItemBlock(Block block) {
    return isOakTrapdoorBlock(block) && woodTrapdoorState(block) == 0;
}

// Iron and copper (all oxidation stages): mined with a pickaxe, metal sounds.
inline bool isMetalDoorBlock(Block block) {
    return isMetalDoorRange(block);
}

inline bool isMetalTrapdoorBlock(Block block) {
    return isMetalTrapdoorRange(block);
}

// Planks blocks of the new woods (Birch / Dark Oak planks have their own older ids).
inline bool isExtraPlanksBlock(Block block) {
    return block >= Block::SprucePlanks && block <= Block::PoplarPlanks;
}

inline TextureTile woodDoorTile(int woodType, bool top) {
    if (woodType == FirstMetalDoorType + 5)
        return top ? TextureTile::OxidizedCopperDoorTop : TextureTile::OxidizedCopperDoorBottom;
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return top ? TextureTile::OakDoorTop : TextureTile::OakDoorBottom;
    }
    const int base =
        woodType >= FirstMetalDoorType
            ? static_cast<int>(TextureTile::IronDoorTop) + (woodType - FirstMetalDoorType) * 3
            : static_cast<int>(TextureTile::SpruceDoorTop) + (woodType - 1) * 3;
    return static_cast<TextureTile>(base + (top ? 0 : 1));
}

inline TextureTile woodTrapdoorTile(int woodType) {
    if (woodType == FirstMetalDoorType + 5)
        return TextureTile::WaxedOxidizedCopperTrapdoor;
    if (woodType <= 0 || woodType >= WoodTypeCount)
        return TextureTile::OakTrapdoor;
    const int base =
        woodType >= FirstMetalDoorType
            ? static_cast<int>(TextureTile::IronDoorTop) + (woodType - FirstMetalDoorType) * 3
            : static_cast<int>(TextureTile::SpruceDoorTop) + (woodType - 1) * 3;
    return static_cast<TextureTile>(base + 2);
}

// Plants are drawn as crossed quads: no collision, no shadow, light passes.
// SEAGRASS: plants that stand in a water cell; the cell still counts as water.
// SEA_FLOOR: kelp, sea pickles, corals and coral fans stand in water cells like seagrass.
inline bool isSeaFloorPlant(Block block) {
    return (block >= Block::Kelp && block <= Block::HornCoralFan) ||
           (block >= Block::DeadTubeCoral && block <= Block::DeadHornCoralFan);
}
inline bool isCoralFan(Block block) {
    return (block >= Block::TubeCoralFan && block <= Block::HornCoralFan) ||
           (block >= Block::DeadTubeCoralFan && block <= Block::DeadHornCoralFan);
}
inline bool isLivingCoralPlant(Block block) {
    return (block >= Block::TubeCoral && block <= Block::HornCoralFan);
}
// SEA_FLOOR: simple block light (0 = none, 1 = brightest) that a block gives off.
inline bool isCandleLit(Block block);
inline float blockLightEmission(Block block) {
    if (block == Block::MagmaBlock)
        return 0.2f;
    if (isCandleLit(block))
        return 0.2f; // CANDLES: one lit candle emits light level 3.
    if (block == Block::SeaLantern)
        return 1.0f; // PRISMARINE
    if (block == Block::OxidizedCopperLantern)
        return 1.0f; // COPPER_LANTERN
    if (block == Block::RedstoneLampLit)
        return 1.0f; // REDSTONE_CORE
    if (redstone::isCopperBulb(block) &&
        redstone::copperBulbLit(block)) { // COPPER_BULB: 15 / 12 / 8 / 4
        constexpr float stages[4] = {1.0f, 0.8f, 0.55f, 0.3f};
        return stages[redstone::copperBulbOxidation(block)];
    }
    if (redstone::isRedstoneTorch(block) && redstone::redstoneTorchLit(block))
        return 0.95f;
    if (block == Block::CaveVinesLit || block == Block::CaveVinesPlantLit)
        return 0.85f; // LUSH_CAVES: glow berries
    if (block == Block::OchreFroglight || block == Block::PearlescentFroglight ||
        block == Block::VerdantFroglight)
        return 1.0f; // SLIME_LOOT
    if (block == Block::Torch || isWallTorch(block))
        return 0.95f;
    if (block >= Block::Lava && block <= Block::LavaFall)
        return 1.0f; // LAVA: lava glows
    if (block == Block::OpenEyeblossom)
        return 0.3f; // EYEBLOSSOM_NIGHT: an open eyeblossom glows a little
    return block == Block::SeaPickle ? 1.0f : 0.0f;
}
inline bool isSeagrassBlock(Block block) {
    return (block >= Block::Seagrass && block <= Block::TallSeagrassTop) || isSeaFloorPlant(block);
}

// Aquatic plants replace a water cell but leave water behind when broken.
inline bool isWaterPlantBlock(Block block) {
    return isSeagrassBlock(block) || block == Block::LilyPad;
}

// WATER_FLOW: Water is the source block; flowing water has 7 levels (1 = strongest) and
// WaterFall is falling water. Seagrass cells count as water for swimming (isWaterBlock).
inline bool isFlowingWater(Block block) {
    return block >= Block::WaterFlow1 && block <= Block::WaterFall;
}
inline bool isAnyWater(Block block) { // source or flowing, not seagrass
    return block == Block::Water || isFlowingWater(block);
}
inline int waterFlowLevel(Block block) { // 1..7, 0 for the source / falling water
    return block >= Block::WaterFlow1 && block <= Block::WaterFlow7
               ? static_cast<int>(block) - static_cast<int>(Block::WaterFlow1) + 1
               : 0;
}
inline Block makeWaterFlow(int level) {
    const int clamped = level < 1 ? 1 : (level > 7 ? 7 : level);
    return static_cast<Block>(static_cast<int>(Block::WaterFlow1) + clamped - 1);
}
inline float waterSurfaceHeight(Block block) {
    if (block == Block::Water)
        return 14.0f / 16.0f;
    if (block == Block::WaterFall)
        return 1.0f;
    return (14.0f / 16.0f) * static_cast<float>(8 - waterFlowLevel(block)) / 8.0f;
}
inline bool isWaterBlock(Block block) {
    return isAnyWater(block) || isWaterPlantBlock(block);
}

// LAVA: lava. Lava is the source block, LavaFlow1..3 flowing lava (1 = strongest), LavaFall falling
// lava.
inline bool isFlowingLava(Block block) {
    return block >= Block::LavaFlow1 && block <= Block::LavaFall;
}
inline bool isAnyLava(Block block) {
    return block == Block::Lava || isFlowingLava(block);
}
inline int lavaFlowLevel(Block block) { // 1..3, 0 for the source / falling lava
    return block >= Block::LavaFlow1 && block <= Block::LavaFlow3
               ? static_cast<int>(block) - static_cast<int>(Block::LavaFlow1) + 1
               : 0;
}
inline Block makeLavaFlow(int level) {
    const int clamped = level < 1 ? 1 : (level > 3 ? 3 : level);
    return static_cast<Block>(static_cast<int>(Block::LavaFlow1) + clamped - 1);
}
// Surface height of a water or lava cell (the water mesher draws both).
inline float fluidSurfaceHeight(Block block) {
    if (block == Block::Lava)
        return 14.0f / 16.0f;
    if (block == Block::LavaFall)
        return 1.0f;
    if (isFlowingLava(block))
        return (14.0f / 16.0f) * static_cast<float>(4 - lavaFlowLevel(block)) / 4.0f;
    return waterSurfaceHeight(block);
}

inline bool isFarmlandBlock(Block block) {
    return block == Block::Farmland || block == Block::MoistFarmland;
}

inline bool isWheatCrop(Block block) {
    return block >= Block::WheatStage0 && block <= Block::WheatStage7;
}

inline bool isCarrotCrop(Block block) {
    return block >= Block::CarrotStage0 && block <= Block::CarrotStage7;
}

inline bool isPotatoCrop(Block block) {
    return block >= Block::PotatoStage0 && block <= Block::PotatoStage7;
}

inline bool isNetherWartCrop(Block block) {
    return block >= Block::NetherWartStage0 && block <= Block::NetherWartStage3;
}

inline bool isStemBlock(Block block) { // MELON_STEMS
    return block >= Block::MelonStem0 && block <= Block::PumpkinStem7;
}

inline bool isCropBlock(Block block) {
    return isStemBlock(block) || isWheatCrop(block) || isCarrotCrop(block) || isPotatoCrop(block) ||
           (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3) ||
           isNetherWartCrop(block);
}

inline int cropMaxGrowthStage(Block block) {
    return (isNetherWartCrop(block) ||
            (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3))
               ? 3
               : 7;
}

inline int cropGrowthStage(Block block) {
    if (isStemBlock(block)) // MELON_STEMS
        return (static_cast<int>(block) - static_cast<int>(Block::MelonStem0)) % 8;
    if (isWheatCrop(block))
        return static_cast<int>(block) - static_cast<int>(Block::WheatStage0);
    if (isCarrotCrop(block))
        return static_cast<int>(block) - static_cast<int>(Block::CarrotStage0);
    if (isPotatoCrop(block))
        return static_cast<int>(block) - static_cast<int>(Block::PotatoStage0);
    if (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3)
        return static_cast<int>(block) - static_cast<int>(Block::BeetrootStage0);
    if (isNetherWartCrop(block))
        return static_cast<int>(block) - static_cast<int>(Block::NetherWartStage0);
    return -1;
}

inline Block withCropGrowthStage(Block crop, int stage) {
    const int clamped = std::clamp(stage, 0, 7);
    if (isStemBlock(crop)) // MELON_STEMS
        return static_cast<Block>(static_cast<int>(crop) - cropGrowthStage(crop) + clamped);
    if (isWheatCrop(crop)) {
        return static_cast<Block>(static_cast<int>(Block::WheatStage0) + clamped);
    }
    if (isCarrotCrop(crop)) {
        return static_cast<Block>(static_cast<int>(Block::CarrotStage0) + clamped);
    }
    if (isPotatoCrop(crop)) {
        return static_cast<Block>(static_cast<int>(Block::PotatoStage0) + clamped);
    }
    if (crop >= Block::BeetrootStage0 && crop <= Block::BeetrootStage3)
        return static_cast<Block>(static_cast<int>(Block::BeetrootStage0) + std::min(clamped, 3));
    if (isNetherWartCrop(crop))
        return static_cast<Block>(static_cast<int>(Block::NetherWartStage0) +
                                  std::min(clamped, 3));
    return crop;
}

// BED: 8 block ids = part (foot / head) x facing. The facing is the direction that
// points from the foot to the head: 0 = north (-z), 1 = east (+x), 2 = south (+z), 3 = west (-x).
inline bool isBedBlock(Block block) {
    return (block >= Block::BedFootNorth && block <= Block::BedHeadWest) ||
           (block >= Block::WhiteBedFootNorth && block <= Block::BlackBedHeadWest);
}
inline bool isDyedBedBlock(Block block) {
    return block >= Block::WhiteBedFootNorth && block <= Block::BlackBedHeadWest;
}
inline bool isBedHead(Block block) {
    if (isDyedBedBlock(block)) {
        return ((static_cast<int>(block) - static_cast<int>(Block::WhiteBedFootNorth)) % 8) >= 4;
    }
    return block >= Block::BedHeadNorth;
}
inline int bedFacing(Block block) {
    if (isDyedBedBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::WhiteBedFootNorth)) % 8 % 4;
    }
    return (static_cast<int>(block) - static_cast<int>(Block::BedFootNorth)) % 4;
}
inline Block makeBedBlock(bool head, int facing) {
    return static_cast<Block>(static_cast<int>(head ? Block::BedHeadNorth : Block::BedFootNorth) +
                              (facing & 3));
}
inline Block makeDyedBedBlock(DyeColor color, bool head, int facing) {
    const int colorIndex = std::clamp(static_cast<int>(color), 0, 15);
    const int start = static_cast<int>(Block::WhiteBedFootNorth) + colorIndex * 8;
    return static_cast<Block>(start + (head ? 4 : 0) + (facing & 3));
}
inline DyeColor dyedBedColor(Block block) {
    if (!isDyedBedBlock(block))
        return DyeColor::White;
    const int offset = static_cast<int>(block) - static_cast<int>(Block::WhiteBedFootNorth);
    return static_cast<DyeColor>(std::clamp(offset / 8, 0, 15));
}
inline int bedDx(int facing) {
    return facing == 1 ? 1 : facing == 3 ? -1 : 0;
}
inline int bedDz(int facing) {
    return facing == 0 ? -1 : facing == 2 ? 1 : 0;
}
// The tile of one face. The textures are laid out for a bed facing north (head at the
// north end); other facings turn the faces round.
inline TextureTile bedFaceTile(Block block, int face) {
    const bool head = isBedHead(block);
    if (face == static_cast<int>(BlockFace::Top)) {
        return head ? TextureTile::BedHeadTop : TextureTile::BedFootTop;
    }
    if (face == static_cast<int>(BlockFace::Bottom))
        return TextureTile::BedBottom;
    const int worldDirection = face == static_cast<int>(BlockFace::Back)    ? 0
                               : face == static_cast<int>(BlockFace::Right) ? 1
                               : face == static_cast<int>(BlockFace::Front) ? 2
                                                                            : 3;
    const int local = (worldDirection - bedFacing(block) + 4) % 4;
    if (head) {
        if (local == 0)
            return TextureTile::BedHeadEnd;
        return local == 3 ? TextureTile::BedHeadWest : TextureTile::BedHeadEast;
    }
    if (local == 2)
        return TextureTile::BedFootEnd;
    return local == 3 ? TextureTile::BedFootWest : TextureTile::BedFootEast;
}

// DRIPSTONE: stalagmites (growing up) and stalactites (hanging down).
// DRIPSTONE_V2: five shapes per direction. The first four ids (UpTip .. DownFrustum) come
// from the first version, the other six are appended at the end of the Block enum.
enum class PointedThickness : int { TipMerge, Tip, Frustum, Middle, Base };

inline bool isPointedDripstone(Block block) {
    return (block >= Block::PointedDripstoneUpTip && block <= Block::PointedDripstoneDownFrustum) ||
           (block >= Block::PointedDripstoneUpTipMerge && block <= Block::PointedDripstoneDownBase);
}

// A stalagmite: the tip points up and the root is below.
inline bool isStalagmiteBlock(Block block) {
    return block == Block::PointedDripstoneUpTip || block == Block::PointedDripstoneUpFrustum ||
           block == Block::PointedDripstoneUpTipMerge || block == Block::PointedDripstoneUpMiddle ||
           block == Block::PointedDripstoneUpBase;
}

inline PointedThickness pointedThickness(Block block) {
    switch (block) {
    case Block::PointedDripstoneUpTipMerge:
    case Block::PointedDripstoneDownTipMerge:
        return PointedThickness::TipMerge;
    case Block::PointedDripstoneUpFrustum:
    case Block::PointedDripstoneDownFrustum:
        return PointedThickness::Frustum;
    case Block::PointedDripstoneUpMiddle:
    case Block::PointedDripstoneDownMiddle:
        return PointedThickness::Middle;
    case Block::PointedDripstoneUpBase:
    case Block::PointedDripstoneDownBase:
        return PointedThickness::Base;
    default:
        return PointedThickness::Tip;
    }
}

inline Block makePointedDripstone(bool up, PointedThickness thickness) {
    switch (thickness) {
    case PointedThickness::TipMerge:
        return up ? Block::PointedDripstoneUpTipMerge : Block::PointedDripstoneDownTipMerge;
    case PointedThickness::Frustum:
        return up ? Block::PointedDripstoneUpFrustum : Block::PointedDripstoneDownFrustum;
    case PointedThickness::Middle:
        return up ? Block::PointedDripstoneUpMiddle : Block::PointedDripstoneDownMiddle;
    case PointedThickness::Base:
        return up ? Block::PointedDripstoneUpBase : Block::PointedDripstoneDownBase;
    default:
        return up ? Block::PointedDripstoneUpTip : Block::PointedDripstoneDownTip;
    }
}

// How a column of `length` cells is built, from the root (index 0) to the tip: a base,
// then middles, then a frustum, then the tip (a merged tip when it touches the opposite
// column). One cell is only a tip, two cells are a frustum and a tip.
inline Block pointedDripstoneAt(bool up, int length, int indexFromRoot, bool mergedTip) {
    if (indexFromRoot >= length - 1) {
        return makePointedDripstone(up,
                                    mergedTip ? PointedThickness::TipMerge : PointedThickness::Tip);
    }
    if (indexFromRoot == length - 2)
        return makePointedDripstone(up, PointedThickness::Frustum);
    if (indexFromRoot == 0)
        return makePointedDripstone(up, PointedThickness::Base);
    return makePointedDripstone(up, PointedThickness::Middle);
}

// GEODES: crystal buds (small, medium, large, cluster).
inline bool isAmethystBud(Block block) {
    return block >= Block::SmallAmethystBud && block <= Block::AmethystCluster;
}

// LUSH_CAVES: plants of the lush caves (crossed quads, no collision).
inline bool isLushPlantBlock(Block block) {
    return block == Block::HangingRoots || block == Block::Azalea ||
           block == Block::FloweringAzalea ||
           (block >= Block::CaveVines && block <= Block::SporeBlossom) ||
           block == Block::BigDripleafStem || block == Block::SmallDripleaf ||
           block == Block::SmallDripleafTop || block == Block::NetherPortalX ||
           block == Block::NetherPortalZ;
}

// BAMBOO_JUNGLE: bamboo blocks (a thin stalk, with leaves on the upper ones), drawn as plants.
inline bool isBambooBlock(Block block) {
    return block >= Block::Bamboo && block <= Block::BambooSapling;
}

inline bool isCandleBlock(Block block);
inline bool isPlantBlock(Block block) {
    return isLadderBlock(block) || isWallTorch(block) || isRailBlock(block) // RAILS: thin track surface, passable to players
           || isBambooBlock(block) || redstone::isRedstoneDust(block) ||
           redstone::isRedstoneLever(block) || redstone::isRepeater(block) ||
           redstone::isRedstoneTorch(block) || redstone::isComparator(block) ||
           redstone::isRedstoneButton(block) || redstone::isRedstonePressurePlate(block) ||
           redstone::isDaylightSensor(block) // REDSTONE_NOTE_DAYLIGHT
           || redstone::isTripwireHook(block) ||
           redstone::isTripwire(block) // TRIPWIRE: no collision
           || isLushPlantBlock(block) || (block >= Block::ShortGrass && block <= Block::Allium) ||
           block == Block::BlueOrchid // BLUE_ORCHID
           || (block >= Block::LargeFern && block <= Block::SunflowerTop) || block == Block::Fire ||
           block == Block::Torch || isSeagrassBlock(block) || isCropBlock(block) ||
           isPointedDripstone(block) // DRIPSTONE
           || isAmethystBud(block)   // GEODES
           || block == Block::LilyPad || block == Block::Vine || block == Block::Bush ||
           block == Block::MangrovePropagule                                        // MANGROVE_WOOD
           || block == Block::PaleHangingMoss || block == Block::PaleHangingMossTip // PALE_GARDEN
           || (isAnySapling(block)) ||
           (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3) ||
           block == Block::ClosedEyeblossom || block == Block::OpenEyeblossom ||
           isCocoaBlock(block) || (block >= Block::CactusFlower && block <= Block::BrownMushroom) ||
           isCandleBlock(block) || block == Block::ShortDryGrass ||
           block == Block::TallDryGrass || block == Block::TallDryGrassTop
           || (block >= Block::CrimsonFungus && block <= Block::TwistingVines);
}

inline bool isGlassPaneBlock(Block block) {
    return block == Block::GlassPane || block == Block::WhiteStainedGlassPane ||
           block == Block::YellowStainedGlassPane;
}
inline bool isCandleBlock(Block block) {
    return block >= Block::Candle && block <= Block::BlackCandleLit;
}
inline bool isCandleLit(Block block) {
    return isCandleBlock(block) &&
           ((static_cast<int>(block) - static_cast<int>(Block::Candle)) & 1) != 0;
}
inline Block candleWithLit(Block block, bool lit) {
    if (!isCandleBlock(block))
        return block;
    const int offset = static_cast<int>(block) - static_cast<int>(Block::Candle);
    return static_cast<Block>(static_cast<int>(Block::Candle) + (offset & ~1) + (lit ? 1 : 0));
}

inline bool isThinGroundCover(Block block) {
    return block == Block::MossCarpet || block == Block::BigDripleaf ||
           block == Block::BigDripleafTilted ||
           block == Block::SnowLayer || block == Block::LeafLitter ||
           block == Block::PaleMossCarpet ||
           isCarpetBlock(block); // CARPETS
}

inline bool isLeavesBlock(Block block) {
    return block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves // LUSH_CAVES
           || block == Block::Leaves || block == Block::JungleLeaves ||
           block == Block::AcaciaLeaves || block == Block::SpruceLeaves ||
           block == Block::BirchLeaves || block == Block::CherryLeaves ||
           block == Block::DarkOakLeaves || block == Block::MangroveLeaves ||
           block == Block::PaleOakLeaves;
}

// WOOD_FENCES: does a fence of `woodType` join `other`, the block on its side in `direction`
// (0 north -z, 1 east +x, 2 south +z, 3 west -x)? It joins fences, gates lying along the arm and
// solid blocks. Not leaves, glass, bars, plants, beds, doors or trapdoors.
inline bool fenceJoins(int woodType, Block other, int direction) {
    if (isFenceBlock(other))
        return isNetherWood(fenceWoodType(other)) == isNetherWood(woodType);
    if (isFenceGateBlock(other))
        return (fenceGateFacing(other) % 2) != (direction % 2);
    if (other == Block::Air || isPlantBlock(other) || isLeavesBlock(other) || isAnyWater(other) ||
        isThinGroundCover(other) || isBedBlock(other) || other == Block::Glass ||
        other == Block::IronBars || other == Block::IronChain || other == Block::FlowerPot ||
        isTurtleEgg(other) // TURTLE_EGGS
        || isOakDoorBlock(other) || isOakTrapdoorBlock(other)) {
        return false;
    }
    return true;
}

// MANGROVE_WOOD: roots are see-through (their texture has holes), like glass.
inline bool isMangroveRootsBlock(Block block) {
    return block == Block::MangroveRoots || block == Block::MuddyMangroveRoots;
}

#include "ShapedNeighbours.hpp" // SHAPED_BLOCKS: wall arms

inline float skyLightAfterBlock(Block block, float incomingLight) {
    if (block == Block::Air || isPlantBlock(block) || isThinGroundCover(block) ||
        isBedBlock(block) || isTurtleEgg(block) || isBellBlock(block) || isCauldron(block) || isBannerBlock(block) || isAnvilBlock(block)) { // TURTLE_EGGS
        return incomingLight;
    }
    // DOOR_LIGHT: a door (or an open trapdoor) is a thin board; the light goes past it.
    if (isOakDoorBlock(block) || (isOakTrapdoorBlock(block) && isOakTrapdoorOpen(block))) {
        return incomingLight;
    }
    // WOOD_FENCES: a fence or a gate is thin; the light goes past it.
    if (isFenceBlock(block) || isFenceGateBlock(block) || isSignBlock(block)) { // WOOD_SIGNS
        return incomingLight;
    }
    if (isLeavesBlock(block)) {
        return incomingLight * 0.68f;
    }
    if (isGlassPaneBlock(block))
        return incomingLight * 0.9f;
    if (block == Block::Glass)
        return incomingLight * 0.9f;
if (block == Block::Glass || isStainedGlassBlock(block))
    return incomingLight * 0.9f;
if (isAnyWater(block) || isAnyLava(block))
    return incomingLight * 0.8f; // WATER_GEN / LAVA
return 0.0f;
}

// Same per-face brightness as Minecraft: top 1.0, bottom 0.5,
// X faces (Left/Right) 0.6, Z faces (Back/Front) 0.8.
inline float blockFaceLight(BlockFace face, float skyLight) {
    constexpr float FaceFactors[] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
    // There are no torch/block-light sources yet, so retain enough ambient light for
    // cave surfaces to remain readable instead of turning nearly black.
    constexpr float CaveFloor = 0.05f; // LIGHT_ENGINE: caves are dark now (was 0.56)
    const float ambientOcclusion = CaveFloor + (1.0f - CaveFloor) * skyLight;
    return FaceFactors[static_cast<int>(face)] * ambientOcclusion;
}

class Chunk {
  public:
    static constexpr int Size = 16;
    // The world is DepthBelowOrigin blocks deeper than the old 64-block world.
    // Stored y = 0 is the bottom, shown to the player as y = -DepthBelowOrigin;
    // terrain keeps its old heights relative to stored y = DepthBelowOrigin.
    // (HUD: displayed y = stored y - Chunk::DepthBelowOrigin.)
    static constexpr int DepthBelowOrigin = 128;
    static constexpr int SurfaceSpan = 64;
    static constexpr int Height = SurfaceSpan + DepthBelowOrigin;
    static constexpr int MeshSectionHeight = 16;
    static constexpr int MeshSectionCount = (Height + MeshSectionHeight - 1) / MeshSectionHeight;

    Chunk(int chunkX, int chunkZ);
    ~Chunk();

    Chunk(const Chunk&) = delete;
    Chunk& operator=(const Chunk&) = delete;

    Block get(int localX, int y, int localZ) const;
    void set(int localX, int y, int localZ, Block block);
    static TextureTile textureForBlock(Block block, int face);

    // Smoothed biome colours for this chunk's columns plus a 1-block border
    // (local coordinates -1 .. Size). Set by the world generator.
    static constexpr int TintSpan = Size + 2;
    static constexpr int TintCells = TintSpan * TintSpan;
    void setTint(int localX, int localZ, const float* grass, const float* foliage);
    void setWaterTint(int localX, int localZ, const float* water); // WATER_TINT

    // Corner positions of each face, in the same order addFace() uses.
    static constexpr float FaceCornerOffsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};

static bool occludesAmbientLight(Block block) {
        if (block == Block::Chest || redstone::isTrappedChest(block)) // CHEST_SHAPE
            return false;
return block != Block::Air && !isBellBlock(block) && !isCauldron(block) && !isAnvilBlock(block) && !isBannerBlock(block) && block != Block::Glass && !isStainedGlassBlock(block) && block != Block::IronBars && !isGlassPaneBlock(block) &&block != Block::BrewingStand // BREWING_STAND
               && !redstone::isHopper(block)                             // HOPPER_BLOCK
               && !redstone::isPistonHead(block)                         // REDSTONE_PISTON_SHAPE
               && !(redstone::isPiston(block) && redstone::pistonExtended(block)) &&
               !isComposterBlock(block) // COMPOSTER
               && !isTurtleEgg(block)   // TURTLE_EGGS
               && !isPlantBlock(block) && !isLeavesBlock(block) && block != Block::SnowLayer &&
               !isBedBlock(block) && !isAnyWater(block) && !isAnyLava(block) // LAVA
               && !(isOakDoorBlock(block) && isOakDoorOpen(block)) &&
               !(isOakTrapdoorBlock(block) && isOakTrapdoorOpen(block)) && !isFenceBlock(block) &&
               !isFenceGateBlock(block) &&
               !isSignBlock(block); // WATER_GEN / WOOD_FENCES / WOOD_SIGNS
    }

    // Minecraft-style smooth lighting: darken a face corner depending on how
    // many solid blocks touch it (two sides + the diagonal).
    template <typename BlockLookup>
    static float cornerOcclusion(const BlockLookup& lookup, int blockX, int blockY, int blockZ,
                                 int face, int corner) {
        constexpr int normals[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, 1, 0},
                                       {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        const int axis = face / 2;
        const int tangentA = (axis + 1) % 3;
        const int tangentB = (axis + 2) % 3;
        const int base[3] = {blockX + normals[face][0], blockY + normals[face][1],
                             blockZ + normals[face][2]};
        const int directionA = FaceCornerOffsets[face][corner][tangentA] > 0.5f ? 1 : -1;
        const int directionB = FaceCornerOffsets[face][corner][tangentB] > 0.5f ? 1 : -1;
        const auto solidAt = [&](int offsetA, int offsetB) {
            int cell[3] = {base[0], base[1], base[2]};
            cell[tangentA] += offsetA;
            cell[tangentB] += offsetB;
            return occludesAmbientLight(lookup(cell[0], cell[1], cell[2])) ? 1 : 0;
        };
        const int sideA = solidAt(directionA, 0);
        const int sideB = solidAt(0, directionB);
        const int diagonal = solidAt(directionA, directionB);
        const int level = (sideA && sideB) ? 0 : 3 - (sideA + sideB + diagonal);
        constexpr float Levels[4] = {0.50f, 0.68f, 0.84f, 1.0f};
        return Levels[level];
    }

    static constexpr int tintIndex(int localX, int localZ) {
        const int x = localX < -1 ? -1 : (localX > Size ? Size : localX);
        const int z = localZ < -1 ? -1 : (localZ > Size ? Size : localZ);
        return ((z + 1) * TintSpan + (x + 1)) * 3;
    }

    // Colour for one corner of a block face. out[3] tells the shader how to use it:
    // 0 = leave the texture alone, 1 = multiply, 2 = tint only the green fringe
    // of a grass side.
    void faceCornerTint(Block block, int face, int corner, int localX, int localZ,
                        float* out) const {
        out[0] = out[1] = out[2] = 1.0f;
        out[3] = 0.0f;
        const bool grass = block == Block::Grass && face != static_cast<int>(BlockFace::Bottom);
        const bool foliage =
            isLeavesBlock(block) && block != Block::PaleOakLeaves && block != Block::AzaleaLeaves &&
            block !=
                Block::FloweringAzaleaLeaves /* LUSH_CAVES: untinted */; // PALE_GARDEN: untinted
        if (!grass && !foliage)
            return;
        const std::array<float, TintCells * 3>& source = foliage ? foliageTint : grassTint;
        const int cornerX = localX + (FaceCornerOffsets[face][corner][0] > 0.5f ? 1 : 0);
        const int cornerZ = localZ + (FaceCornerOffsets[face][corner][2] > 0.5f ? 1 : 0);
        float sum[3] = {0.0f, 0.0f, 0.0f};
        for (int dz = -1; dz <= 0; ++dz) {
            for (int dx = -1; dx <= 0; ++dx) {
                const int at = tintIndex(cornerX + dx, cornerZ + dz);
                sum[0] += source[static_cast<std::size_t>(at)];
                sum[1] += source[static_cast<std::size_t>(at + 1)];
                sum[2] += source[static_cast<std::size_t>(at + 2)];
            }
        }
        out[0] = sum[0] * 0.25f;
        out[1] = sum[1] * 0.25f;
        out[2] = sum[2] * 0.25f;
        out[3] = (foliage || face == static_cast<int>(BlockFace::Top)) ? 1.0f : 2.0f;
    }

    void plantTint(Block block, int localX, int localZ, float* out) const {
        out[0] = out[1] = out[2] = 1.0f;
        out[3] = 0.0f;
        if (block != Block::ShortGrass && block != Block::TallGrass &&
            block != Block::TallGrassTop && block != Block::Fern && block != Block::LargeFern &&
            block != Block::LargeFernTop && block != Block::LilyPad && block != Block::Vine &&
            block != Block::Bush)
            return;
        const int at = tintIndex(localX, localZ);
        const auto& source =
            (block == Block::Bush || block == Block::Vine) ? foliageTint : grassTint;
        out[0] = source[static_cast<std::size_t>(at)];
        out[1] = source[static_cast<std::size_t>(at + 1)];
        out[2] = source[static_cast<std::size_t>(at + 2)];
        out[3] = 1.0f;
    }

    // MESH_ASYNC: everything a mesh needs, copied out of the world, so a worker thread can
    // build it while the game keeps changing blocks.
    static constexpr int MeshBorder = 4;
    static constexpr int MeshSpan = Size + 2 * MeshBorder;
    struct MeshJob {
        int chunkX{0};
        int chunkZ{0};
        std::vector<Block> cache; // MeshSpan x MeshSpan columns of Height blocks
        // LIGHT_ENGINE: 0..15, same layout as `cache`
        std::vector<unsigned char> skyLight;
        std::vector<unsigned char> blockLight;
        std::array<float, TintCells * 3> grassTint{};
        std::array<float, TintCells * 3> foliageTint{};
        std::array<float, TintCells * 3> waterTint{}; // WATER_TINT
    };
    struct MeshData {
        struct DrawRange {
            GLsizei openFirst{0};
            GLsizei openCount{0};
            GLsizei caveFirst{0};
            GLsizei caveCount{0};
        };
        std::vector<float> solid;
        std::vector<float> water;
        // CAVE_CULL: floats of the "open" faces at the start of `solid` (the rest are cave
        // faces). size_t(-1) = the mesh was not split.
        std::size_t openFloats{static_cast<std::size_t>(-1)};
        std::array<DrawRange, MeshSectionCount> sections{};
        bool hasVerticalSections{false};
    };

    // Same maths as faceCornerTint() / plantTint(), reading the colours of a MeshJob.
    static void faceCornerTintFrom(const std::array<float, TintCells * 3>& grassSource,
                                   const std::array<float, TintCells * 3>& foliageSource,
                                   Block block, int face, int corner, int localX, int localZ,
                                   float* out) {
        out[0] = out[1] = out[2] = 1.0f;
        out[3] = 0.0f;
        const bool grass = block == Block::Grass && face != static_cast<int>(BlockFace::Bottom);
        const bool foliage =
            isLeavesBlock(block) && block != Block::PaleOakLeaves && block != Block::AzaleaLeaves &&
            block !=
                Block::FloweringAzaleaLeaves /* LUSH_CAVES: untinted */; // PALE_GARDEN: untinted
        // COLOR_FIXES: cherry leaves are not tinted; spruce and birch leaves have a fixed colour.
        if (block == Block::CherryLeaves)
            return;
        if (block == Block::SpruceLeaves || block == Block::BirchLeaves) {
            const bool spruce = block == Block::SpruceLeaves;
            out[0] = spruce ? 0.380f : 0.502f; // #619961 / #80A755
            out[1] = spruce ? 0.600f : 0.655f;
            out[2] = spruce ? 0.380f : 0.333f;
            out[3] = 1.0f;
            return;
        }
        if (!grass && !foliage)
            return;
        const std::array<float, TintCells * 3>& source = foliage ? foliageSource : grassSource;
        const int cornerX = localX + (FaceCornerOffsets[face][corner][0] > 0.5f ? 1 : 0);
        const int cornerZ = localZ + (FaceCornerOffsets[face][corner][2] > 0.5f ? 1 : 0);
        float sum[3] = {0.0f, 0.0f, 0.0f};
        for (int dz = -1; dz <= 0; ++dz) {
            for (int dx = -1; dx <= 0; ++dx) {
                const int at = tintIndex(cornerX + dx, cornerZ + dz);
                sum[0] += source[static_cast<std::size_t>(at)];
                sum[1] += source[static_cast<std::size_t>(at + 1)];
                sum[2] += source[static_cast<std::size_t>(at + 2)];
            }
        }
        out[0] = sum[0] * 0.25f;
        out[1] = sum[1] * 0.25f;
        out[2] = sum[2] * 0.25f;
        out[3] = (foliage || face == static_cast<int>(BlockFace::Top)) ? 1.0f : 2.0f;
    }

    static void plantTintFrom(const std::array<float, TintCells * 3>& grassSource,
                              const std::array<float, TintCells * 3>& foliageSource, Block block,
                              int localX, int localZ, float* out) {
        out[0] = out[1] = out[2] = 1.0f;
        out[3] = 0.0f;
        if (isStemBlock(block)) { // STEM_TINT: (age*32, 255-age*8, age*4)
            const int age = cropGrowthStage(block);
            out[0] = static_cast<float>(age * 32) / 255.0f;
            out[1] = static_cast<float>(255 - age * 8) / 255.0f;
            out[2] = static_cast<float>(age * 4) / 255.0f;
            out[3] = 1.0f;
            return;
        }
        if (block == Block::LilyPad) { // COLOR_FIXES: a fixed colour in the world (#208030)
            out[0] = 0.125f;
            out[1] = 0.502f;
            out[2] = 0.188f;
            out[3] = 1.0f;
            return;
        }
        if (block == Block::SugarCane) { // COLOR_FIXES: tinted like grass
            const int cane = tintIndex(localX, localZ);
            out[0] = grassSource[static_cast<std::size_t>(cane)];
            out[1] = grassSource[static_cast<std::size_t>(cane + 1)];
            out[2] = grassSource[static_cast<std::size_t>(cane + 2)];
            out[3] = 1.0f;
            return;
        }
        if (block != Block::ShortGrass && block != Block::TallGrass &&
            block != Block::TallGrassTop && block != Block::Fern && block != Block::LargeFern &&
            block != Block::LargeFernTop && block != Block::LilyPad && block != Block::Vine &&
            block != Block::Bush)
            return;
        const int at = tintIndex(localX, localZ);
        const auto& source =
            (block == Block::Vine || block == Block::Bush) ? foliageSource : grassSource;
        out[0] = source[static_cast<std::size_t>(at)];
        out[1] = source[static_cast<std::size_t>(at + 1)];
        out[2] = source[static_cast<std::size_t>(at + 2)];
        out[3] = 1.0f;
    }

    // MESH_FAST: texture of a block face, read from a table built once.
    static TextureTile cachedTexture(Block block, int face) {
        static const std::array<TextureTile, BlockCount * 6> table = [] {
            std::array<TextureTile, BlockCount * 6> result{};
            for (std::size_t id = 0; id < BlockCount; ++id) {
                for (int faceIndex = 0; faceIndex < 6; ++faceIndex) {
                    result[id * 6 + static_cast<std::size_t>(faceIndex)] =
                        textureForBlock(static_cast<Block>(id), faceIndex);
                }
            }
            return result;
        }();
        return table[static_cast<std::size_t>(block) * 6 + static_cast<std::size_t>(face)];
    }

    // MESH_FAST: openTable()[block] is true when light can pass the block sideways.
    static const std::array<bool, BlockCount>& openTable() {
        static const std::array<bool, BlockCount> table = [] {
            std::array<bool, BlockCount> result{};
            for (std::size_t id = 0; id < BlockCount; ++id) {
                result[static_cast<std::size_t>(id)] =
                    !occludesAmbientLight(static_cast<Block>(id));
            }
            return result;
        }();
        return table;
    }

    // MESH_ASYNC: step 1 of a mesh, on the main thread: copy the surroundings.
    template <typename BlockLookup> MeshJob makeMeshJob(const BlockLookup& getWorldBlock) const {
        MeshJob job;
        job.chunkX = x;
        job.chunkZ = z;
        job.grassTint = grassTint;
        job.foliageTint = foliageTint;
        job.waterTint = waterTint; // WATER_TINT
        job.cache.resize(static_cast<std::size_t>(MeshSpan) * MeshSpan * Height);
        const auto skyIndex = [](int lx, int cellY, int lz) {
            return static_cast<std::size_t>(
                ((lz + MeshBorder) * MeshSpan + (lx + MeshBorder)) * Height + cellY);
        };
        // 1. Copy the surroundings once. Inside the chunk straight from the storage.
        for (int lz = -MeshBorder; lz < Size + MeshBorder; ++lz) {
            for (int lx = -MeshBorder; lx < Size + MeshBorder; ++lx) {
                Block* column = &job.cache[skyIndex(lx, 0, lz)];
                if (lx >= 0 && lx < Size && lz >= 0 && lz < Size) {
                    for (int cellY = 0; cellY < Height; ++cellY) {
                        column[cellY] = blocks[static_cast<std::size_t>(index(lx, cellY, lz))];
                    }
                } else {
                    const int borderX = x * Size + lx;
                    const int borderZ = z * Size + lz;
                    for (int cellY = 0; cellY < Height; ++cellY) {
                        column[cellY] = getWorldBlock(borderX, cellY, borderZ);
                    }
                }
            }
        }
        return job;
    }

    // MESH_ASYNC: step 2, safe on any thread: builds the vertices from the copy only.
    static void buildMesh(const MeshJob& job, MeshData& out, bool simplified = false) {
        std::vector<float>& vertices = out.solid;
        std::vector<float>& waterVertices = out.water; // WATER_GEN
        vertices.clear();
        waterVertices.clear();
        if (simplified) {
            buildSimplifiedMesh(job, out);
            return;
        }
        // MESH_FAST: reuse the size of the previous meshes to avoid regrowing the vectors.
        static thread_local std::size_t solidReserve = 0;
        static thread_local std::size_t waterReserve = 0;
        vertices.reserve(solidReserve);
        waterVertices.reserve(waterReserve);
        constexpr int directions[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, 1, 0},
                                          {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
        std::array<float, Height> columnSkyLight{};
        // SMOOTH_SKY_LIGHT / FLOOD_SKY_LIGHT: sky light for this chunk plus a LightBorder
        // wide margin; light spreads sideways (and into caves) losing LightFalloff per block.
        constexpr int LightBorder = MeshBorder;
        constexpr int LightSpan = Size + 2 * LightBorder;
        const std::size_t gridCells = static_cast<std::size_t>(LightSpan) * LightSpan * Height;
        // MESH_FAST: one padded copy of the blocks (cache) next to the light grid.
        const std::vector<Block>& cache = job.cache;
        static thread_local std::vector<float> skyGrid;
        skyGrid.assign(gridCells, 0.0f);
        const auto skyIndex = [](int lx, int cellY, int lz) {
            return static_cast<std::size_t>(
                ((lz + LightBorder) * LightSpan + (lx + LightBorder)) * Height + cellY);
        };
        const std::array<bool, BlockCount>& open = openTable();
        const auto isOpen = [&open](Block block) { return open[static_cast<std::size_t>(block)]; };

        // LIGHT_ENGINE: World's LightEngine worked the light out (15 levels, across chunk
        // borders); here it is only turned into the floats the rest of the mesher expects.
        static thread_local std::vector<float> blockGrid;
        bool hasBlockLight = false;
        if (job.skyLight.size() == gridCells && job.blockLight.size() == gridCells) {
            constexpr float PerLevel = 1.0f / 15.0f;
            for (std::size_t at = 0; at < gridCells; ++at)
                skyGrid[at] = static_cast<float>(job.skyLight[at]) * PerLevel;
            for (std::size_t at = 0; at < gridCells; ++at) {
                if (job.blockLight[at] != 0) {
                    hasBlockLight = true;
                    break;
                }
            }
            if (hasBlockLight) {
                blockGrid.resize(gridCells);
                for (std::size_t at = 0; at < gridCells; ++at)
                    blockGrid[at] = static_cast<float>(job.blockLight[at]) * PerLevel;
            }
        } else {
            skyGrid.assign(gridCells, 1.0f); // no light data: everything is lit
        }

        // SHAPED_LIGHT: a stairs / slab / wall cell stores no light, which made the faces next to it
        // black. It borrows the light beside or below it (not above, so roofs do not light rooms).
        if (job.skyLight.size() == gridCells && job.blockLight.size() == gridCells) {
            const std::ptrdiff_t column = static_cast<std::ptrdiff_t>(Height);
            const std::ptrdiff_t steps[5] = {-1, column, -column,
                                             static_cast<std::ptrdiff_t>(LightSpan) * column,
                                             -static_cast<std::ptrdiff_t>(LightSpan) * column};
            const std::ptrdiff_t cells = static_cast<std::ptrdiff_t>(gridCells);
            for (std::ptrdiff_t at = 0; at < cells; ++at) {
                if (!isShapedPartial(job.cache[static_cast<std::size_t>(at)]))
                    continue;
                for (const std::ptrdiff_t step : steps) {
                    const std::ptrdiff_t other = at + step;
                    if (other < 0 || other >= cells)
                        continue;
                    const std::size_t from = static_cast<std::size_t>(other);
                    const std::size_t to = static_cast<std::size_t>(at);
                    skyGrid[to] = std::max(skyGrid[to], job.skyLight[from] / 15.0f);
                    if (hasBlockLight)
                        blockGrid[to] = std::max(blockGrid[to], job.blockLight[from] / 15.0f);
                }
            }
        }

        const auto blockLightCode = [](float emitted) {
            return emitted > 0.0f ? 8.0f * std::floor(emitted * 15.0f + 0.5f) : 0.0f;
        };

        // MESH_FAST: cache index step of one block in each direction (x, y, z).
        const std::ptrdiff_t axisStep[3] = {static_cast<std::ptrdiff_t>(Height), 1,
                                            static_cast<std::ptrdiff_t>(LightSpan) * Height};
        const std::ptrdiff_t faceStep[6] = {-axisStep[0], axisStep[0],  axisStep[1],
                                            -axisStep[1], -axisStep[2], axisStep[2]};
        // For each face corner: the cell in front of it and the 3 cells that touch the
        // corner (two sides and the diagonal), as steps in the cache.
        struct CornerDelta {
            std::ptrdiff_t center;
            std::ptrdiff_t sideA;
            std::ptrdiff_t sideB;
            std::ptrdiff_t diagonal;
        };
        static const std::array<CornerDelta, 24> cornerDeltas = [&] {
            std::array<CornerDelta, 24> result{};
            for (int face = 0; face < 6; ++face) {
                for (int corner = 0; corner < 4; ++corner) {
                    const int axis = face / 2;
                    const int tangentA = (axis + 1) % 3;
                    const int tangentB = (axis + 2) % 3;
                    const std::ptrdiff_t directionA =
                        FaceCornerOffsets[face][corner][tangentA] > 0.5f ? 1 : -1;
                    const std::ptrdiff_t directionB =
                        FaceCornerOffsets[face][corner][tangentB] > 0.5f ? 1 : -1;
                    const std::ptrdiff_t stepA = directionA * axisStep[tangentA];
                    const std::ptrdiff_t stepB = directionB * axisStep[tangentB];
                    result[static_cast<std::size_t>(face * 4 + corner)] = {
                        faceStep[face], faceStep[face] + stepA, faceStep[face] + stepB,
                        faceStep[face] + stepA + stepB};
                }
            }
            return result;
        }();
        // MESH_FAST: how many layers from the bottom are blocks that hide the faces of their
        // neighbours, for every column of the chunk and its 1-block ring.
        static const std::array<bool, BlockCount> hidesFaces = [] {
            std::array<bool, BlockCount> result{};
            for (std::size_t id = 0; id < BlockCount; ++id) {
                const Block other = static_cast<Block>(id);
                result[id] =
                    !(other == Block::Air || isPlantBlock(other) || isAnyWater(other) ||
                      isAnyLava(other) // LAVA
                      || other == Block::Glass || isStainedGlassBlock(other) || other == Block::IronBars || isGlassPaneBlock(other) ||
                      other == Block::IronChain || other == Block::SnowLayer ||
                      other == Block::BrewingStand // BREWING_STAND
                      || redstone::isHopper(other) // HOPPER_BLOCK
                      || redstone::isPistonHead(other) ||
                      (redstone::isPiston(other) &&
                       redstone::pistonExtended(other)) // REDSTONE_PISTON_SHAPE
                      || isTurtleEgg(other)             // TURTLE_EGGS
                      || isBedBlock(other) || isFenceBlock(other) || isFenceGateBlock(other) ||
                      isSignBlock(other) /* WOOD_SIGNS */ // WOOD_FENCES
                      || isBellBlock(other) // BELL
                      || isCauldron(other)
                      || isAnvilBlock(other) // ANVIL
                      || isBannerBlock(other)
                      || isShapedPartial(
                             other)); // SHAPED_BLOCKS: they do not hide the faces next to them
            }
            return result;
        }();
        constexpr int PrefixSpan = Size + 2;
        std::array<int, PrefixSpan * PrefixSpan> solidPrefix{};
        for (int lz = -1; lz <= Size; ++lz) {
            for (int lx = -1; lx <= Size; ++lx) {
                const Block* column = &cache[skyIndex(lx, 0, lz)];
                int layers = 0;
                while (layers < Height &&
                       hidesFaces[static_cast<std::size_t>(static_cast<std::uint16_t>(
                           column[layers]))]) { // WOOD_DOORS: ids above 255
                    ++layers;
                }
                solidPrefix[static_cast<std::size_t>((lz + 1) * PrefixSpan + (lx + 1))] = layers;
            }
        }
        const auto prefixAt = [&solidPrefix](int lx, int lz) {
            return solidPrefix[static_cast<std::size_t>((lz + 1) * PrefixSpan + (lx + 1))];
        };

        // Block at world coordinates: from the copy; outside it (above or below the world,
        // or far from the chunk) there is air.
        const auto blockAt = [&](int worldX, int cellY, int worldZ) -> Block {
            const int lx = worldX - job.chunkX * Size;
            const int lz = worldZ - job.chunkZ * Size;
            if (cellY < 0 || cellY >= Height || lx < -LightBorder || lx >= Size + LightBorder ||
                lz < -LightBorder || lz >= Size + LightBorder) {
                return Block::Air;
            }
            return cache[skyIndex(lx, cellY, lz)];
        };
        const auto skyAt = [&](int lx, int cellY, int lz) -> float {
            if (cellY >= Height)
                return 1.0f;
            if (cellY < 0)
                return 0.0f;
            constexpr int lowest = -LightBorder;
            constexpr int highest = Size + LightBorder - 1;
            lx = lx < lowest ? lowest : (lx > highest ? highest : lx);
            lz = lz < lowest ? lowest : (lz > highest ? highest : lz);
            return skyGrid[skyIndex(lx, cellY, lz)];
        };
        // Average the sky light of the 4 cells in front of a face corner,
        // ignoring cells that are solid.
        const auto smoothSky = [&](int face, int corner, int lx, int cellY, int lz) {
            constexpr int faceNormals[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, 1, 0},
                                               {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
            const int axis = face / 2;
            const int tA = (axis + 1) % 3;
            const int tB = (axis + 2) % 3;
            const int base[3] = {lx + faceNormals[face][0], cellY + faceNormals[face][1],
                                 lz + faceNormals[face][2]};
            const int dA = FaceCornerOffsets[face][corner][tA] > 0.5f ? 1 : -1;
            const int dB = FaceCornerOffsets[face][corner][tB] > 0.5f ? 1 : -1;
            float sum = 0.0f;
            int count = 0;
            for (int a = 0; a <= 1; ++a) {
                for (int b = 0; b <= 1; ++b) {
                    int c[3] = {base[0], base[1], base[2]};
                    c[tA] += a * dA;
                    c[tB] += b * dB;
                    const bool center = (a == 0 && b == 0);
                    if (center || !occludesAmbientLight(blockAt(job.chunkX * Size + c[0], c[1],
                                                                job.chunkZ * Size + c[2]))) {
                        sum += skyAt(c[0], c[1], c[2]);
                        ++count;
                    }
                }
            }
            return sum / static_cast<float>(count);
        };

        for (int localZ = 0; localZ < Size; ++localZ) {
            for (int localX = 0; localX < Size; ++localX) {
                const int worldX = job.chunkX * Size + localX;
                const int worldZ = job.chunkZ * Size + localZ;
                const Block* column = &cache[skyIndex(localX, 0, localZ)];
                // LIGHT_ENGINE: the light of each cell, or of the cell above it (a slab or a
                // plant keeps the light of the air it stands in).
                {
                    const std::size_t columnStart = skyIndex(localX, 0, localZ);
                    for (int cellY = 0; cellY < Height; ++cellY) {
                        float here = skyGrid[columnStart + static_cast<std::size_t>(cellY)];
                        here = cellY + 1 < Height
                                   ? std::max(here, skyGrid[columnStart +
                                                            static_cast<std::size_t>(cellY) + 1])
                                   : 1.0f;
                        columnSkyLight[static_cast<std::size_t>(cellY)] = here;
                    }
                }
                int topCell = Height - 1;
                while (topCell >= 0 && column[topCell] == Block::Air)
                    --topCell;
                // Layers 1 .. minPrefix-2 are solid rock whose 6 neighbours are solid: no faces.
                const int minPrefix =
                    std::min({prefixAt(localX, localZ), prefixAt(localX - 1, localZ),
                              prefixAt(localX + 1, localZ), prefixAt(localX, localZ - 1),
                              prefixAt(localX, localZ + 1)});
                const int skipTo = std::max(1, minPrefix - 1);
                const std::size_t columnBase = skyIndex(localX, 0, localZ);
                for (int y = 0; y <= topCell; ++y) {
                    if (y == 1 && skipTo > 1) {
                        y = skipTo;
                        if (y > topCell)
                            break;
                    }
                    const Block block = column[y];
                    if (block == Block::Air)
                        continue;
                    if (isRailBlock(block)) {
                        addRail(vertices, worldX, y, worldZ, block,
                                blockFaceLight(BlockFace::Top,
                                               columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }
                    if (isPlantBlock(block)) {
                        if (redstone::isRedstoneDust(block)) {
                            if (redstone::isWallDust(block)) {
                                addWallRedstoneDust(vertices, worldX, y, worldZ, block);
                                continue;
                            }
                            int connections = 0;
                            constexpr int dx[4] = {0, 1, 0, -1};
                            constexpr int dz[4] = {-1, 0, 1, 0};
                            for (int side = 0; side < 4; ++side) {
                                const Block adjacent =
                                    blockAt(worldX + dx[side], y, worldZ + dz[side]);
                                if (redstone::isRedstoneComponent(adjacent))
                                    connections |= 1 << side;
                            }
                            addRedstoneDust(vertices, worldX, y, worldZ, connections,
                                            redstone::dustStrength(block));
                            continue;
                        }
                        if (redstone::isRedstoneLever(block)) {
                            addRedstoneLever(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isRepeater(block)) {
                            addRedstoneRepeater(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isComparator(block)) {
                            addRedstoneComparator(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (isLadderBlock(block)) { // LADDER
                            addLadder(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isRedstoneTorch(block) || isWallTorch(block)) {
                            addRedstoneTorch(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isRedstoneButton(block)) {
                            addRedstoneButton(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isRedstonePressurePlate(block)) {
                            addRedstonePressurePlate(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isDaylightSensor(block)) { // REDSTONE_NOTE_DAYLIGHT
                            addDaylightSensor(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isTripwireHook(block)) { // TRIPWIRE
                            addTripwireHook(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        if (redstone::isTripwire(block)) {
                            addTripwire(vertices, worldX, y, worldZ, block);
                            continue;
                        }
                        float tint[4];
                        plantTintFrom(job.grassTint, job.foliageTint, block, localX, localZ, tint);
                        const float plantEmission =
                            (block == Block::NetherPortalX || block == Block::NetherPortalZ) ? 1.0f
                            : hasBlockLight
                                ? blockLightCode(
                                      blockGrid[columnBase + static_cast<std::size_t>(y)])
                                : 0.0f; // SEA_FLOOR
                        if (block == Block::NetherPortalX || block == Block::NetherPortalZ) {
                            addNetherPortal(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                            plantEmission, tint, block == Block::NetherPortalX);
                            continue;
                        }
                        if (block == Block::LilyPad) {
                            addLilyPad(
                                vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                plantEmission +
                                    blockFaceLight(BlockFace::Top,
                                                   columnSkyLight[static_cast<std::size_t>(y)]),
                                tint);
                            continue;
                        }
                        if (isCocoaBlock(block)) { // COCOA
                            addCocoa(vertices, worldX, y, worldZ, block,
                                     plantEmission +
                                         blockFaceLight(
                                             BlockFace::Top,
                                             columnSkyLight[static_cast<std::size_t>(y)]));
                            continue;
                        }
                        if (block == Block::Bamboo || block == Block::BambooSmallLeaves ||
                            block == Block::BambooLargeLeaves) { // BAMBOO_JUNGLE: the stalk, then
                                                                 // the leaves
                            addBambooStalk(
                                vertices, worldX, y, worldZ,
                                plantEmission +
                                    blockFaceLight(BlockFace::Top,
                                                   columnSkyLight[static_cast<std::size_t>(y)]));
                            if (block == Block::Bamboo)
                                continue; // the leaf blocks go on as crossed quads
                        }
                        if (block == Block::Azalea ||
                            block == Block::FloweringAzalea) { // LUSH_EXTRAS: a real 3D bush
                            addAzalea(
                                vertices, worldX, y, worldZ, block == Block::FloweringAzalea,
                                plantEmission +
                                    blockFaceLight(BlockFace::Top,
                                                   columnSkyLight[static_cast<std::size_t>(y)]));
                            continue;
                        }
                        addPlant(
                            vertices, worldX, y, worldZ,
                            block == Block::Fire && ((worldX + worldZ) & 1) != 0
                                ? TextureTile::Fire2
                                :
                            block == Block::TwistingVines &&
                                    blockAt(worldX, y + 1, worldZ) == Block::TwistingVines
                                ? TextureTile::TwistingVinesPlant
                                : cachedTexture(block, 0),
                            plantEmission +
                                (block == Block::Fire
                                     ? 1.0f
                                     : blockFaceLight(BlockFace::Top,
                                                      columnSkyLight[static_cast<std::size_t>(y)])),
                            tint,
                            block == Block::Fire        ? FireHeight
                            : block == Block::Torch     ? 0.72f
                            : isCropBlock(block)        ? 0.15f + 0.1f * cropGrowthStage(block)
                            : isCoralFan(block)         ? 0.8f // SEA_FLOOR
                            : block == Block::SeaPickle ? 0.55f
                                                        : 1.0f);
                        continue;
                    }

                    if (isAnyWater(block) || isAnyLava(block)) { // LAVA: lava uses the water mesher
                        const bool lavaCell = isAnyLava(block);
                        // WATER_SMOOTH: like Minecraft, every corner of the water surface has its
                        // own height: the average of the (up to) 4 cells that share the corner.
                        // Neighbouring water cells therefore meet without steps, and no side wall
                        // is drawn between two water cells. A cell with water above it (or next to
                        // such a cell at the corner) is full height there.
                        const auto wetCell = [lavaCell](Block cell) {
                            return lavaCell ? isAnyLava(cell)
                                            : (isAnyWater(cell) || isSeagrassBlock(cell));
                        };
                        const float sourceHeight =
                            fluidSurfaceHeight(lavaCell ? Block::Lava : Block::Water);
                        const auto cornerHeight = [&](int cornerX, int cornerZ) -> float {
                            float sum = 0.0f;
                            float weight = 0.0f;
                            for (int i = 0; i < 4; ++i) {
                                const int sharedX = cornerX - (i & 1);
                                const int sharedZ = cornerZ - ((i >> 1) & 1);
                                if (wetCell(blockAt(sharedX, y + 1, sharedZ)))
                                    return 1.0f;
                                const Block shared = blockAt(sharedX, y, sharedZ);
                                if (wetCell(shared)) {
                                    const float h = (isAnyWater(shared) || isAnyLava(shared))
                                                        ? fluidSurfaceHeight(shared)
                                                        : sourceHeight;
                                    if (h >= 0.8f) {
                                        sum += h * 10.0f;
                                        weight += 10.0f;
                                    } else {
                                        sum += h;
                                        weight += 1.0f;
                                    }
                                } else if (!hidesFaces[static_cast<std::size_t>(
                                               static_cast<std::uint16_t>(
                                                   shared))]) { // WOOD_DOORS: ids above 255
                                    weight += 1.0f; // air or a plant: counts as height 0
                                }
                            }
                            return weight > 0.0f ? sum / weight : sourceHeight;
                        };
                        const float cornerHeights[4] = {
                            cornerHeight(worldX, worldZ), cornerHeight(worldX + 1, worldZ),
                            cornerHeight(worldX, worldZ + 1), cornerHeight(worldX + 1, worldZ + 1)};
                        // WATER_TINT: colour multiplier of this water cell (alpha 1 = multiply).
                        const std::size_t waterAt =
                            static_cast<std::size_t>(tintIndex(localX, localZ));
                        const float waterColor[4] = {lavaCell ? 1.0f : job.waterTint[waterAt],
                                                     lavaCell ? 1.0f : job.waterTint[waterAt + 1],
                                                     lavaCell ? 1.0f : job.waterTint[waterAt + 2],
                                                     1.0f};
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor =
                                blockAt(worldX + directions[face][0], y + directions[face][1],
                                        worldZ + directions[face][2]);
                            const bool visible =
                                neighbor == Block::Air ||
                                (isPlantBlock(neighbor) && !isSeagrassBlock(neighbor)) ||
                                neighbor == Block::SnowLayer;
                            if (!visible)
                                continue;
                            const bool flat = face == static_cast<int>(BlockFace::Top) ||
                                              face == static_cast<int>(BlockFace::Bottom);
                            addWaterFace(
                                waterVertices, static_cast<float>(worldX), static_cast<float>(y),
                                static_cast<float>(worldZ), face,
                                lavaCell ? (flat ? TextureTile::LavaStill
                                                 : TextureTile::LavaFlowTile) // LAVA_ANIM
                                         : (flat ? TextureTile::Water : TextureTile::WaterFlow),
                                lavaCell
                                    ? 1.0f
                                    : blockFaceLight(static_cast<BlockFace>(face),
                                                     columnSkyLight[static_cast<std::size_t>(y)]),
                                cornerHeights, waterColor);
                        }
                        continue;
                    }

                    if (isThinGroundCover(block)) {
                        // Ground cover is a thin box; the cell above it is empty air.
                        const auto seeThrough = [](Block other) {
                            return other == Block::Air || isPlantBlock(other) ||
                                   other == Block::Glass;
                        };
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor =
                                blockAt(worldX + directions[face][0], y + directions[face][1],
                                        worldZ + directions[face][2]);
                            const bool visible =
                                face == static_cast<int>(BlockFace::Top)
                                    ? (seeThrough(neighbor) || isLeavesBlock(neighbor) ||
                                       isThinGroundCover(neighbor))
                                    : seeThrough(neighbor);
                            if (!visible)
                                continue;
                            addLayerFace(
                                vertices, static_cast<float>(worldX),
                                static_cast<float>(y) + (block == Block::BigDripleaf
                                                             ? 1.0f - LeafLitterHeight
                                                             : 0.0f) /* LUSH_PHASE3 */,
                                static_cast<float>(worldZ), face, cachedTexture(block, face),
                                blockFaceLight(static_cast<BlockFace>(face),
                                               columnSkyLight[static_cast<std::size_t>(y)]),
                                block == Block::SnowLayer ? SnowLayerHeight : LeafLitterHeight);
                        }
                        continue;
                    }

                    if (block == Block::Chest || redstone::isTrappedChest(block)) { // CHEST_SHAPE
                        TextureTile tiles[6];
                        for (int face = 0; face < 6; ++face)
                            tiles[face] = cachedTexture(block, face);
                        addChest(vertices, worldX, y, worldZ, tiles,
                                 blockFaceLight(BlockFace::Top,
                                                columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (block == Block::FlowerPot) {
                        addFlowerPot(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                     blockFaceLight(BlockFace::Top,
                                                    columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isTurtleEgg(block)) { // TURTLE_EGGS
                        addTurtleEgg(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                     turtleEggCount(block),
                                     blockFaceLight(BlockFace::Top,
                                                    columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (redstone::isPistonHead(block) // REDSTONE_PISTON_SHAPE
                        || (redstone::isPiston(block) && redstone::pistonExtended(block))) {
                        addPiston(vertices, worldX, y, worldZ, block,
                                  blockFaceLight(BlockFace::Top,
                                                 columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (redstone::isHopper(block)) { // HOPPER_BLOCK
                        addHopper(vertices, worldX, y, worldZ, redstone::hopperFacing(block),
                                  blockFaceLight(BlockFace::Top,
                                                 columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (block == Block::BrewingStand) { // BREWING_STAND
                        addBrewingStand(
                            vertices, worldX, y, worldZ, TextureTile::BrewingStand,
                            TextureTile::BrewingStandBase,
                            blockFaceLight(BlockFace::Top,
                                           columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isComposterBlock(block)) { // COMPOSTER
                        addComposter(vertices, worldX, y, worldZ, composterLevel(block),
                                     blockFaceLight(BlockFace::Top,
                                                    columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isBannerBlock(block)) { // BANNER
                        addBanner(vertices, worldX, y, worldZ, block,
                                  blockFaceLight(BlockFace::Top,
                                                 columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isCauldron(block)) { // CAULDRON_SHAPE
                        addCauldron(vertices, worldX, y, worldZ, block,
                                    blockFaceLight(BlockFace::Top,
                                                   columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isBellBlock(block)) { // BELL
                        addBell(vertices, worldX, y, worldZ, block,
                                blockFaceLight(BlockFace::Top,
                                               columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isAnvilBlock(block)) { // ANVIL
                        addAnvil(vertices, worldX, y, worldZ, block,
                                 blockFaceLight(BlockFace::Top,
                                                columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (block == Block::Stonecutter) {
                        // STONECUTTER_SHAPE: low stone body with a raised, animated saw strip.
                        const float light = blockFaceLight(
                            BlockFace::Top, columnSkyLight[static_cast<std::size_t>(y)]);
                        addStonecutter(vertices, worldX, y, worldZ, light);
                        continue;
                    }

                    if (block == Block::IronBars || isGlassPaneBlock(block)) {
                        // BARS_CHAIN_FIX: a post in the middle plus one arm towards every
                        // neighbour the bars join: other bars, glass or a solid block.
                        const auto barsJoin = [](Block other) {
                            if (other == Block::IronBars || isGlassPaneBlock(other) ||
                                other == Block::Glass)
                                return true;
                            return Chunk::occludesAmbientLight(other) &&
                                   !isThinGroundCover(other) && other != Block::FlowerPot &&
                                   other != Block::BrewingStand  // BREWING_STAND
                                   && !redstone::isHopper(other) // HOPPER_BLOCK
                                   && !isOakDoorBlock(other) && !isOakTrapdoorBlock(other);
                        };
                        const int barConnections =
                            (barsJoin(blockAt(worldX, y, worldZ - 1)) ? 1 : 0) |
                            (barsJoin(blockAt(worldX + 1, y, worldZ)) ? 2 : 0) |
                            (barsJoin(blockAt(worldX, y, worldZ + 1)) ? 4 : 0) |
                            (barsJoin(blockAt(worldX - 1, y, worldZ)) ? 8 : 0);
                        addIronBars(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                    blockFaceLight(BlockFace::Top,
                                                   columnSkyLight[static_cast<std::size_t>(y)]),
                                    barConnections);
                        continue;
                    }

                    if (block == Block::IronChain) {
                        addIronChain(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                     blockFaceLight(BlockFace::Top,
                                                    columnSkyLight[static_cast<std::size_t>(y)]));
                        continue;
                    }

                    if (isSignBlock(block)) { // WOOD_SIGNS
                        addSign(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                blockFaceLight(BlockFace::Top, columnSkyLight[y]),
                                isStandingSignBlock(block), signRotation(block));
                        continue;
                    }
                    if (isFenceBlock(block)) { // WOOD_FENCES
                        const int woodType = fenceWoodType(block);
                        const int joins =
                            (fenceJoins(woodType, blockAt(worldX, y, worldZ - 1), 0) ? 1 : 0) |
                            (fenceJoins(woodType, blockAt(worldX + 1, y, worldZ), 1) ? 2 : 0) |
                            (fenceJoins(woodType, blockAt(worldX, y, worldZ + 1), 2) ? 4 : 0) |
                            (fenceJoins(woodType, blockAt(worldX - 1, y, worldZ), 3) ? 8 : 0);
                        { // SHAPE_GLOW: add the torch light of the cell to the new vertices
                            const std::size_t from = vertices.size();
                            addFence(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                 blockFaceLight(BlockFace::Top, columnSkyLight[y]), joins);
                            if (hasBlockLight)
                                for (std::size_t at = from + 5; at < vertices.size(); at += 10)
                                    vertices[at] += blockLightCode(
                                        blockGrid[columnBase + static_cast<std::size_t>(y)]);
                        }
                        continue;
                    }
                    if (isFenceGateBlock(block)) { // WOOD_FENCES
                        { // SHAPE_GLOW: add the torch light of the cell to the new vertices
                            const std::size_t from = vertices.size();
                            addFenceGate(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                     blockFaceLight(BlockFace::Top, columnSkyLight[y]),
                                     fenceGateFacing(block), isFenceGateOpen(block));
                            if (hasBlockLight)
                                for (std::size_t at = from + 5; at < vertices.size(); at += 10)
                                    vertices[at] += blockLightCode(
                                        blockGrid[columnBase + static_cast<std::size_t>(y)]);
                        }
                        continue;
                    }
                    if (isShapedPartial(block)) { // SHAPED_BLOCKS
                        const auto shapedAt = [&](int dx, int dy, int dz) {
                            return blockAt(worldX + dx, y + dy, worldZ + dz);
                        };
                        const int shapedCode = isShapedStairs(block)
                                                   ? stairsShapeAt(block, shapedAt)
                                               : isShapedWall(block) ? wallCodeAt(shapedAt)
                                                                     : 0;
                        unsigned shapedHidden = 0;
                        for (int shapedFace = 0; shapedFace < 6; ++shapedFace) {
                            const Block shapedNeighbour = blockAt(
                                worldX + directions[shapedFace][0], y + directions[shapedFace][1],
                                worldZ + directions[shapedFace][2]);
                            if (hidesFaces[static_cast<std::size_t>(
                                    static_cast<std::uint16_t>(shapedNeighbour))]) {
                                shapedHidden |= 1u << shapedFace;
                            }
                        }
                        { // SHAPE_GLOW: add the torch light of the cell to the new vertices
                            const std::size_t from = vertices.size();
                            addShaped(vertices, worldX, y, worldZ, block, shapedCode,
                                  columnSkyLight[static_cast<std::size_t>(y)], shapedHidden);
                            if (hasBlockLight)
                                for (std::size_t at = from + 5; at < vertices.size(); at += 10)
                                    vertices[at] += blockLightCode(
                                        blockGrid[columnBase + static_cast<std::size_t>(y)]);
                        }
                        continue;
                    }
                    if (isOakDoorBlock(block)) {
                        { // SHAPE_GLOW: add the torch light of the cell to the new vertices
                            const std::size_t from = vertices.size();
                            addOakDoor(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                   blockFaceLight(BlockFace::Front,
                                                  columnSkyLight[static_cast<std::size_t>(y)]),
                                   oakDoorFacing(block), isOakDoorOpen(block));
                            if (hasBlockLight)
                                for (std::size_t at = from + 5; at < vertices.size(); at += 10)
                                    vertices[at] += blockLightCode(
                                        blockGrid[columnBase + static_cast<std::size_t>(y)]);
                        }
                        continue;
                    }

                    if (isOakTrapdoorBlock(block)) {
                        { // SHAPE_GLOW: add the torch light of the cell to the new vertices
                            const std::size_t from = vertices.size();
                            addOakTrapdoor(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                       blockFaceLight(BlockFace::Top,
                                                      columnSkyLight[static_cast<std::size_t>(y)]),
                                       oakTrapdoorFacing(block), isOakTrapdoorOpen(block));
                            if (hasBlockLight)
                                for (std::size_t at = from + 5; at < vertices.size(); at += 10)
                                    vertices[at] += blockLightCode(
                                        blockGrid[columnBase + static_cast<std::size_t>(y)]);
                        }
                        continue;
                    }

                    if (isBedBlock(block)) {
                        // BED: a 9/16 high box with a different texture on every side.
                        const auto bedSeeThrough = [](Block other) {
                            return other == Block::Air || isPlantBlock(other) ||
                                   other == Block::Glass || isAnyWater(other) ||
                                   other == Block::SnowLayer || isOakDoorBlock(other) ||
                                   isOakTrapdoorBlock(other) || isFenceBlock(other) ||
                                   isFenceGateBlock(other) ||
                                   isSignBlock(other) /* WOOD_SIGNS */ // WOOD_FENCES
                      || isBellBlock(other) // BELL
                      || isCauldron(other)
                      || isAnvilBlock(other) // ANVIL
                      || isBannerBlock(other)
                                   || isShapedPartial(other);          // SHAPED_BLOCKS
                        };
                        for (int face = 0; face < 6; ++face) {
                            const Block neighbor =
                                blockAt(worldX + directions[face][0], y + directions[face][1],
                                        worldZ + directions[face][2]);
                            if (!bedSeeThrough(neighbor) &&
                                !(face == static_cast<int>(BlockFace::Top) &&
                                  isLeavesBlock(neighbor)))
                                continue;
                            const DyeRgb bedTint = dyedBedColor(block) == DyeColor::White
                                                       ? DyeRgb{1.0f, 1.0f, 1.0f}
                                                       : dyeColorRgb(dyedBedColor(block));
                            addBedFace(vertices, static_cast<float>(worldX), static_cast<float>(y),
                                       static_cast<float>(worldZ), face, bedFaceTile(block, face),
                                       blockFaceLight(static_cast<BlockFace>(face),
                                                      columnSkyLight[static_cast<std::size_t>(y)]),
                                       BedHeight, bedFacing(block), bedTint.r, bedTint.g,
                                       bedTint.b);
                        }
                        continue;
                    }

                    // Regular block. Away from the top and bottom layers the neighbours and the
                    // light are read straight from the cache.
                    const bool nearEdge = y < 1 || y > Height - 2;
                    const std::ptrdiff_t here =
                        static_cast<std::ptrdiff_t>(columnBase) + static_cast<std::ptrdiff_t>(y);
                    for (int face = 0; face < 6; ++face) {
                        const Block neighbor =
                            nearEdge
                                ? blockAt(worldX + directions[face][0], y + directions[face][1],
                                          worldZ + directions[face][2])
                                : cache[static_cast<std::size_t>(here + faceStep[face])];
                        // Glass is see-through: the faces behind it must be drawn.
                        if (neighbor == Block::Air || isPlantBlock(neighbor) ||
                            isAnyWater(neighbor) || isAnyLava(neighbor) // WATER_GEN / LAVA
                            || neighbor == Block::IronBars || neighbor == Block::IronChain ||
                            neighbor == Block::BrewingStand     // BREWING_STAND
                            || redstone::isHopper(neighbor)     // HOPPER_BLOCK
                            || redstone::isPistonHead(neighbor) // REDSTONE_PISTON_SHAPE
                            ||
                            (redstone::isPiston(neighbor) && redstone::pistonExtended(neighbor)) ||
                            isTurtleEgg(neighbor) // TURTLE_EGGS
                            || isBedBlock(neighbor) || isOakDoorBlock(neighbor) ||
                            isOakTrapdoorBlock(neighbor) || isFenceBlock(neighbor) ||
                            isFenceGateBlock(neighbor)   // WOOD_FENCES
                            || isSignBlock(neighbor)     // WOOD_SIGNS
                            || isShapedPartial(neighbor) // SHAPED_BLOCKS
                            || isBellBlock(neighbor)     // BELL
                            || neighbor == Block::Chest ||
                            redstone::isTrappedChest(neighbor) // CHEST_SHAPE
                            || isCauldron(neighbor)
                            || isBannerBlock(neighbor)
                            // FANCY_LEAVES: draw one quad on each plane shared by two
                            // leaf blocks (the one facing -X, -Y or -Z).
                            ||
                            (isLeavesBlock(block) && isLeavesBlock(neighbor) &&
                             directions[face][0] + directions[face][1] + directions[face][2] < 0) ||
                            ((neighbor == Block::Glass || isStainedGlassBlock(neighbor)) &&
 block != Block::Glass && !isStainedGlassBlock(block)) ||
                            (isMangroveRootsBlock(neighbor) && block != neighbor) // MANGROVE_WOOD
                            // LEAF_UNDERSIDE: leaves and leaf litter have holes in their picture,
                            // so the block they touch must draw the face that looks at them.
                            || (isLeavesBlock(neighbor) && !isLeavesBlock(block)) ||
                            (isThinGroundCover(neighbor) &&
                             (face != static_cast<int>(BlockFace::Top) ||
                              neighbor == Block::LeafLitter))) {
                            float cornerLight[4];
                            if (nearEdge) {
                                for (int corner = 0; corner < 4; ++corner) {
                                    cornerLight[corner] =
                                        blockFaceLight(static_cast<BlockFace>(face),
                                                       smoothSky(face, corner, localX, y, localZ)) *
                                        cornerOcclusion(blockAt, worldX, y, worldZ, face, corner);
                                }
                            } else {
                                // Same maths as smoothSky() and cornerOcclusion(), sharing the
                                // 3 neighbouring cells of each corner.
                                constexpr float Levels[4] = {0.50f, 0.68f, 0.84f, 1.0f};
                                for (int corner = 0; corner < 4; ++corner) {
                                    const CornerDelta& delta =
                                        cornerDeltas[static_cast<std::size_t>(face * 4 + corner)];
                                    const std::size_t sideA =
                                        static_cast<std::size_t>(here + delta.sideA);
                                    const std::size_t sideB =
                                        static_cast<std::size_t>(here + delta.sideB);
                                    const std::size_t diagonal =
                                        static_cast<std::size_t>(here + delta.diagonal);
                                    const bool solidA = !isOpen(cache[sideA]);
                                    const bool solidB = !isOpen(cache[sideB]);
                                    const bool solidDiagonal = !isOpen(cache[diagonal]);
                                    float sum =
                                        skyGrid[static_cast<std::size_t>(here + delta.center)];
                                    int count = 1;
                                    if (!solidB) {
                                        sum += skyGrid[sideB];
                                        ++count;
                                    }
                                    if (!solidA) {
                                        sum += skyGrid[sideA];
                                        ++count;
                                    }
                                    if (!solidDiagonal) {
                                        sum += skyGrid[diagonal];
                                        ++count;
                                    }
                                    const int level = (solidA && solidB)
                                                          ? 0
                                                          : 3 - (static_cast<int>(solidA) +
                                                                 static_cast<int>(solidB) +
                                                                 static_cast<int>(solidDiagonal));
                                    cornerLight[corner] =
                                        blockFaceLight(static_cast<BlockFace>(face),
                                                       sum / static_cast<float>(count)) *
                                        Levels[level];
                                }
                            }
                            if (hasBlockLight && !nearEdge) { // SEA_FLOOR
                                const float emitted =
                                    blockGrid[static_cast<std::size_t>(here + faceStep[face])];
                                const float code = blockLightCode(emitted);
                                if (code > 0.0f) {
                                    for (int corner = 0; corner < 4; ++corner) {
                                        cornerLight[corner] += code;
                                    }
                                }
                            }
                            float cornerTint[4][4];
                            for (int corner = 0; corner < 4; ++corner) {
                                faceCornerTintFrom(job.grassTint, job.foliageTint, block, face,
                                                   corner, localX, localZ, cornerTint[corner]);
                            }
                            addFace(vertices, static_cast<float>(worldX), static_cast<float>(y),
                                    static_cast<float>(worldZ), face, cachedTexture(block, face),
                                    cornerLight, cornerTint, rotateBark(block, face));
                        }
                    }
                }
            }
        }
        solidReserve = std::max(solidReserve, vertices.size());
        waterReserve = std::max(waterReserve, waterVertices.size());
    }

    // Builds and uploads in one go (tests, or when no worker thread is available).
    template <typename BlockLookup>
    void rebuildMesh(const BlockLookup& getWorldBlock, bool simplified = false) {
        const MeshJob job = makeMeshJob(getWorldBlock);
        MeshData data;
        buildMesh(job, data, simplified);
        upload(data.solid, data.water);
        drawRanges = data.sections;
        hasVerticalSections = data.hasVerticalSections;
        simplifiedMesh = simplified;
    }

    // MESH_ASYNC: step 3, main thread only (OpenGL).
    void applyMesh(MeshData&& data, bool simplified = false) {
        upload(data.solid, data.water);
        drawRanges = data.sections;
        hasVerticalSections = data.hasVerticalSections;
        simplifiedMesh = simplified;
        // CAVE_CULL
        if (data.openFloats / 10 < static_cast<std::size_t>(vertexCount)) {
            openVertexCount = static_cast<GLsizei>(data.openFloats / 10);
        }
        if (data.hasVerticalSections)
            openVertexCount = vertexCount;
    }

    int x;
    int z;
    bool simplifiedMesh{false};
    GLuint vao{0};
    GLuint vbo{0};
    GLsizei vertexCount{0};
    GLsizei openVertexCount{0}; // CAVE_CULL: open faces come first, cave faces after them
    std::array<MeshData::DrawRange, MeshSectionCount> drawRanges{};
    bool hasVerticalSections{false};
    GLsizei waterFirst{0}; // WATER_GEN
    GLsizei waterCount{0};

    // SLICED_UPLOAD: a mesh is copied into new GPU buffers a slice per call; the old mesh
    // stays visible until the last slice is in.
    void beginUpload(MeshData&& data, bool simplified);
    bool continueUpload(std::size_t maxFloats); // true when the mesh is complete
    void cancelPendingUpload();
    bool hasPendingUpload() const {
        return pendingVbo != 0;
    }
    GLuint pendingVao{0};
    GLuint pendingVbo{0};
    std::vector<float> pendingSolid;
    std::vector<float> pendingWater;
    std::size_t pendingUploaded{0};
    std::size_t pendingOpenFloats{static_cast<std::size_t>(-1)};
    std::array<MeshData::DrawRange, MeshSectionCount> pendingDrawRanges{};
    bool pendingHasVerticalSections{false};
    bool pendingSimplified{false};

  private:
    static void buildSimplifiedMesh(const MeshJob& job, MeshData& out) {
        constexpr int LodStep = 2;
        constexpr int SurfaceSpan = MeshSpan;
        struct Surface {
            int height{0};
            Block block{Block::Air};
            // LOD_TREES: when the top is a tree canopy, what is under it
            bool canopy{false};
            int leafBottom{0};     // y of the lowest cell of the top leaf layer
            int groundHeight{0};   // top of the ground under the canopy (0: none found)
            Block groundBlock{Block::Air};
            bool trunk{false};     // a log stands right under the leaves
            Block trunkBlock{Block::Air};
            int localX{0};
            int localZ{0};
        };
        std::array<Surface, SurfaceSpan * SurfaceSpan> surfaces{};
        const auto cacheIndex = [](int localX, int y, int localZ) {
            return static_cast<std::size_t>(
                ((localZ + MeshBorder) * MeshSpan + localX + MeshBorder) * Height + y);
        };
        const auto surfaceIndex = [](int localX, int localZ) {
            return static_cast<std::size_t>((localZ + MeshBorder) * MeshSpan + localX + MeshBorder);
        };
        const auto passesLight = [](Block block) {
            return block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer ||
                   isTurtleEgg(block); // TURTLE_EGGS
        };
        for (int localZ = -MeshBorder; localZ < Size + MeshBorder; ++localZ) {
            for (int localX = -MeshBorder; localX < Size + MeshBorder; ++localX) {
                Surface& surface = surfaces[surfaceIndex(localX, localZ)];
                for (int y = Height - 1; y >= 0; --y) {
                    const Block block = job.cache[cacheIndex(localX, y, localZ)];
                    if (passesLight(block))
                        continue;
                    surface.height = y + 1;
                    surface.block = block;
                    surface.localX = localX;
                    surface.localZ = localZ;
                    if (isLeavesBlock(block)) { // LOD_TREES: the leaf layer, the trunk and the ground
                        int bottom = y;
                        while (bottom > 0 && y - bottom < 4 &&
                               isLeavesBlock(job.cache[cacheIndex(localX, bottom - 1, localZ)])) {
                            --bottom;
                        }
                        surface.canopy = true;
                        surface.leafBottom = bottom;
                        for (int scan = bottom - 1; scan >= 0; --scan) {
                            const Block under = job.cache[cacheIndex(localX, scan, localZ)];
                            if (scan == bottom - 1 && isLogBlock(under)) {
                                surface.trunk = true;
                                surface.trunkBlock = under;
                            }
                            if (passesLight(under) || isLeavesBlock(under) || isLogBlock(under))
                                continue;
                            surface.groundHeight = scan + 1;
                            surface.groundBlock = under;
                            break;
                        }
                    }
                    break;
                }
            }
        }

        const auto groupSurface = [&surfaces, &surfaceIndex](int localX, int localZ) {
            Surface highest;
            for (int dz = 0; dz < LodStep; ++dz) {
                for (int dx = 0; dx < LodStep; ++dx) {
                    const Surface& surface = surfaces[surfaceIndex(localX + dx, localZ + dz)];
                    if (surface.height > highest.height)
                        highest = surface;
                }
            }
            return highest;
        };
        constexpr float topLight[6] = {0.82f, 0.82f, 0.95f, 0.82f, 0.82f, 0.82f};
        constexpr int faces[4] = {static_cast<int>(BlockFace::Left),
                                  static_cast<int>(BlockFace::Right),
                                  static_cast<int>(BlockFace::Back),
                                  static_cast<int>(BlockFace::Front)};
        constexpr int offsets[4][2] = {{-LodStep, 0}, {LodStep, 0}, {0, -LodStep}, {0, LodStep}};
        for (int localZ = 0; localZ < Size; localZ += LodStep) {
            for (int localX = 0; localX < Size; localX += LodStep) {
                const Surface surface = groupSurface(localX, localZ);
                if (surface.height == 0)
                    continue;
                const float worldX = static_cast<float>(job.chunkX * Size + localX);
                const float worldZ = static_cast<float>(job.chunkZ * Size + localZ);
                const int topY = surface.height;
                const int topFace = static_cast<int>(BlockFace::Top);
                // LOD_LIGHT: the light of the air above this group of columns
                float lodSky = 1.0f;
                float lodBlock = 0.0f;
                if (job.skyLight.size() == job.cache.size() &&
                    job.blockLight.size() == job.cache.size()) {
                    int bestSky = 0;
                    int bestBlock = 0;
                    const int lightY = std::min(topY, Height - 1);
                    for (int dz = 0; dz < LodStep; ++dz) {
                        for (int dx = 0; dx < LodStep; ++dx) {
                            const std::size_t at = cacheIndex(localX + dx, lightY, localZ + dz);
                            bestSky = std::max(bestSky, static_cast<int>(job.skyLight[at]));
                            bestBlock = std::max(bestBlock, static_cast<int>(job.blockLight[at]));
                        }
                    }
                    lodSky = static_cast<float>(bestSky) / 15.0f;
                    lodBlock = 8.0f * static_cast<float>(bestBlock);
                }
                const auto lodLight = [&](int face) {
                    constexpr float CaveFloor = 0.05f;
                    return topLight[face] * (CaveFloor + (1.0f - CaveFloor) * lodSky) + lodBlock;
                };
                const auto addBlockFace = [&](Block faceBlock, int face, float faceY,
                                              float faceHeight) {
                    std::vector<float>& target = faceBlock == Block::Water ? out.water : out.solid;
                    float tint[4][4] = {{1.0f, 1.0f, 1.0f, 0.0f},
                                        {1.0f, 1.0f, 1.0f, 0.0f},
                                        {1.0f, 1.0f, 1.0f, 0.0f},
                                        {1.0f, 1.0f, 1.0f, 0.0f}};
                    const bool grass = faceBlock == Block::Grass;
                    const bool foliage =
                        isLeavesBlock(faceBlock) && faceBlock != Block::PaleOakLeaves &&
                        faceBlock != Block::AzaleaLeaves &&
                        faceBlock !=
                            Block::FloweringAzaleaLeaves /* LUSH_CAVES: untinted */; // PALE_GARDEN
                    if (grass || foliage) {
                        const auto& source = foliage ? job.foliageTint : job.grassTint;
                        float average[3] = {0.0f, 0.0f, 0.0f};
                        for (int dz = 0; dz < LodStep; ++dz) {
                            for (int dx = 0; dx < LodStep; ++dx) {
                                const std::size_t at =
                                    static_cast<std::size_t>(tintIndex(localX + dx, localZ + dz));
                                for (int channel = 0; channel < 3; ++channel) {
                                    average[channel] += source[at + channel] * 0.25f;
                                }
                            }
                        }
                        const float tintMode = foliage || face == topFace ? 1.0f : 2.0f;
                        for (auto& corner : tint) {
                            corner[0] = average[0];
                            corner[1] = average[1];
                            corner[2] = average[2];
                            corner[3] = tintMode;
                        }
                    }
                    addLodFace(target, worldX, faceY, worldZ, face, cachedTexture(faceBlock, face),
                               LodStep, faceHeight, LodStep, lodLight(face), tint);
                };
                const auto addSurfaceFace = [&](int face, float faceY, float faceHeight) {
                    addBlockFace(surface.block, face, faceY, faceHeight);
                };
                // WATER_COLOR: far water sits at the same 14/16 height as the near water
                const bool lodWater = surface.block == Block::Water;
                const float lodWaterDrop =
                    lodWater ? 1.0f - waterSurfaceHeight(Block::Water) : 0.0f;
                addSurfaceFace(topFace, static_cast<float>(topY - 1), 1.0f - lodWaterDrop);

                const bool canopy = surface.canopy && isLeavesBlock(surface.block);
                if (canopy) {
                    // LOD_TREES: the underside of the leaves, the ground and the trunk below them
                    addSurfaceFace(static_cast<int>(BlockFace::Bottom),
                                   static_cast<float>(surface.leafBottom), 1.0f);
                    if (surface.groundHeight > 0 && surface.groundHeight < surface.leafBottom) {
                        addBlockFace(surface.groundBlock, topFace,
                                     static_cast<float>(surface.groundHeight - 1), 1.0f);
                        if (surface.trunk) {
                            const float trunkX =
                                static_cast<float>(job.chunkX * Size + surface.localX);
                            const float trunkZ =
                                static_cast<float>(job.chunkZ * Size + surface.localZ);
                            const float trunkHeight =
                                static_cast<float>(surface.leafBottom - surface.groundHeight);
                            const float white[4][4] = {{1.0f, 1.0f, 1.0f, 0.0f},
                                                       {1.0f, 1.0f, 1.0f, 0.0f},
                                                       {1.0f, 1.0f, 1.0f, 0.0f},
                                                       {1.0f, 1.0f, 1.0f, 0.0f}};
                            for (int side = 0; side < 4; ++side) {
                                addLodFace(out.solid, trunkX,
                                           static_cast<float>(surface.groundHeight), trunkZ,
                                           faces[side], cachedTexture(surface.trunkBlock, faces[side]),
                                           1.0f, trunkHeight, 1.0f, lodLight(faces[side]), white);
                            }
                        }
                    }
                }
                for (int side = 0; side < 4; ++side) {
                    const Surface neighbor =
                        groupSurface(localX + offsets[side][0], localZ + offsets[side][1]);
                    if (neighbor.height >= topY)
                        continue;
                    const int face = faces[side];
                    if (canopy) {
                        // one layer at a time, so the leaf texture is not stretched
                        for (int layer = std::max(surface.leafBottom, neighbor.height);
                             layer < topY; ++layer) {
                            addSurfaceFace(face, static_cast<float>(layer), 1.0f);
                        }
                    } else if (isLeavesBlock(surface.block)) {
                        // A tall LOD cliff can end in a leaf block. Stretching its cutout texture
                        // from the ground to the canopy turns the whole tree edge into a sheer,
                        // striped leaf curtain. Keep only the actual top leaf layer on the side.
                        addSurfaceFace(face, static_cast<float>(topY - 1), 1.0f);
                    } else {
                        addSurfaceFace(face, static_cast<float>(neighbor.height),
                                       static_cast<float>(topY - neighbor.height) - lodWaterDrop);
                    }
                }
            }
        }
    }

    static constexpr int index(int localX, int y, int localZ) {
        return localX + Size * (localZ + Size * y);
    }

    static void addFace(std::vector<float>& vertices, float x, float y, float z, int face,
                        TextureTile tile, const float* cornerLight, const float (*cornerTint)[4],
                        bool turned = false);
    static void addLodFace(std::vector<float>& vertices, float x, float y, float z, int face,
                           TextureTile tile, float width, float height, float depth, float light,
                           const float (*cornerTint)[4]);
    static void addPlant(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light, const float* tint, float height = 1.0f);
    static void addNetherPortal(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                TextureTile tile, float light, const float* tint, bool planeAlongX);
    static void addLilyPad(std::vector<float>& vertices, int worldX, int y, int worldZ,
                           TextureTile tile, float light, const float* tint);
    static void addBambooStalk(std::vector<float>& vertices, int worldX, int y, int worldZ,
                               float light); // BAMBOO_JUNGLE
    static void addCocoa(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         Block block, float light); // COCOA
    static void addAzalea(std::vector<float>& vertices, int worldX, int y, int worldZ,
                          bool flowering, float light); // LUSH_EXTRAS
    static void addChest(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         const TextureTile* tiles, float light); // CHEST_SHAPE
    static void addFlowerPot(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             TextureTile tile, float light);
    // TURTLE_EGGS: 1-4 small eggs.
    static void addTurtleEgg(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             TextureTile tile, int count, float light);
    // BREWING_STAND: a rod on three plates.
    static void addBrewingStand(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                TextureTile standTile, TextureTile baseTile, float light);
    // HOPPER_BLOCK: funnel + spout. facing: 0 down, 1 north, 2 east, 3 south, 4 west.
    static void addHopper(std::vector<float>& vertices, int worldX, int y, int worldZ, int facing,
                          float light);
    // REDSTONE_PISTON_SHAPE: piston head (plate + rod) and extended piston body (12/16 deep + rod).
    static void addPiston(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                          float light);
    static void addOakDoor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                           TextureTile tile, float light, int facing, bool open);
    static void addOakTrapdoor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                               TextureTile tile, float light, int facing, bool open);
    // WOOD_FENCES: joins = bit mask 1 north, 2 east, 4 south, 8 west.
    static void addFence(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light, int joins);
    static void addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             TextureTile tile, float light, int facing, bool open);
    // WOOD_SIGNS: rotation = 0..15 (22.5 degrees each)
    static void addSign(std::vector<float>& vertices, int worldX, int y, int worldZ,
                        TextureTile tile, float light, bool standing, int rotation);
    // SHAPED_BLOCKS: code = stairsShapeAt() / wallCodeAt(); hiddenFaces: bit per face.
    static void addShaped(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                          int code, float skyLight, unsigned hiddenFaces);
    // BARS_CHAIN_FIX: connections = bit mask 1 north(-z), 2 east(+x), 4 south(+z), 8 west(-x).
    static void addIronBars(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            TextureTile tile, float light, int connections);
    static void addIronChain(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             TextureTile tile, float light);
    static void addRedstoneDust(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                int connections, int strength);
    static void addWallRedstoneDust(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                    Block state);
    static void addRedstoneLever(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                 Block state);
    static void addRedstoneRepeater(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                    Block state);
    static void addRedstoneComparator(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                      Block state);
    static void addLadder(std::vector<float>& vertices, int worldX, int y, int worldZ,
                          Block block); // LADDER
    static void addRedstoneTorch(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                 Block state);
    static void addRedstoneButton(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                  Block state);
    static void addRedstonePressurePlate(std::vector<float>& vertices, int worldX, int y,
                                         int worldZ, Block state);
    // TRIPWIRE
    static void addTripwireHook(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                Block state);
    static void addTripwire(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            Block state);
    static void addRail(std::vector<float>& vertices, int worldX, int y, int worldZ, Block state,
                        float light); // RAILS
    static void addDaylightSensor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                  Block state); // REDSTONE_NOTE_DAYLIGHT
    static void addAnvil(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         Block block, float light); // ANVIL
    static void addStonecutter(std::vector<float>& vertices, int worldX, int y, int worldZ,
                               float light);
    // COMPOSTER: open wooden frame with a compost surface that rises by fill level.
    static void addBanner(std::vector<float>& vertices, int worldX, int y, int worldZ,
                          Block block, float light);
    static void addCauldron(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            Block block, float light);
    static void addBell(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                        float light);
    static void addComposter(std::vector<float>& vertices, int worldX, int y, int worldZ, int level,
                             float light);
    static constexpr float SnowLayerHeight = 2.0f / 16.0f;
    static constexpr float LeafLitterHeight = 1.0f / 16.0f;
    static constexpr float BedHeight = 9.0f / 16.0f;
    static constexpr float FireHeight = 1.0f; // FIRE: cells tall
    static void addBedFace(std::vector<float>& vertices, float x, float y, float z, int face,
                           TextureTile tile, float light, float height, int rotation,
                           float red = 1.0f, float green = 1.0f, float blue = 1.0f);
    static void addLayerFace(std::vector<float>& vertices, float x, float y, float z, int face,
                             TextureTile tile, float light, float height);
    // WATER_SMOOTH: a face of a water cell with its own height at each of the 4 corners
    // (cornerHeights = {x0z0, x1z0, x0z1, x1z1}).
    static void addWaterFace(std::vector<float>& vertices, float x, float y, float z, int face,
                             TextureTile tile, float light, const float* cornerHeights,
                             const float* tint);
    void upload(const std::vector<float>& solid, const std::vector<float>& water);

    std::array<Block, Size * Size * Height> blocks{};
    std::array<float, TintCells * 3> grassTint{};
    std::array<float, TintCells * 3> foliageTint{};
    std::array<float, TintCells * 3> waterTint{}; // WATER_TINT
};
