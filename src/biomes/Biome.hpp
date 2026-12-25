#pragma once

#include "Chunk.hpp"

// BIOME_EXPANSION_V8: the order is the index into the profile table in Biome.cpp.
enum class BiomeType {
    Plains,
    Forest,
    Desert,
    Mountains,
    Jungle,
    Savanna,
    SnowyPlains,
    Taiga,
    BirchForest,
    Badlands,
    CherryGrove,
    // BIOME_EXPANSION_V9
    SnowyTaiga,
    FlowerForest,
    Meadow,
    OldGrowthTaiga,
    IceSpikes,
    Grove,
    SnowySlopes,
    FrozenPeaks,
    JaggedPeaks,
    FrozenRiver,
    FrozenOcean,
    DeepFrozenOcean,
    // OLD_GROWTH_PINE: appended to preserve saved biome IDs.
    OldGrowthPineTaiga,
    DarkForest,
    // SHORE_BIOMES: water and shore biomes (appended, order = profile table).
    Beach,
    SnowyBeach,
    StonyShore,
    River,
    Ocean,
    ColdOcean,
    LukewarmOcean,
    WarmOcean,
    DeepOcean,
    DeepColdOcean,
    DeepLukewarmOcean,
    // SWAMP_BIOME: appended, order = profile table.
    Swamp,
    // SPARSE_JUNGLE: appended, order = profile table.
    SparseJungle,
    // MUSHROOM_FIELDS: appended, order = profile table.
    MushroomFields,
    // WINDSWEPT_HILLS: appended, order = profile table.
    WindsweptHills,
    // OLD_GROWTH_BIRCH: appended, preserve all earlier biome IDs.
    OldGrowthBirchForest,
    // MANGROVE_SWAMP: appended to preserve saved biome IDs.
    MangroveSwamp,
    // SUNFLOWER_PLAINS: appended, order = profile table.
    SunflowerPlains,
    // PALE_GARDEN: appended to preserve saved biome IDs.
    PaleGarden,
    // ERODED_BADLANDS: appended, order = profile table.
    ErodedBadlands,
    // BAMBOO_JUNGLE: appended to preserve saved biome IDs.
    BambooJungle,
    // SAVANNA_VARIANTS: appended to preserve saved biome IDs.
    WindsweptSavanna,
    SavannaPlateau,
    StonyPeaks,
    // WINDSWEPT_VARIANTS: appended to preserve saved biome IDs.
    WindsweptGravellyHills,
    WindsweptForest,
    // WOODED_BADLANDS: appended to preserve saved biome IDs.
    WoodedBadlands,
    SnowyTundra = SnowyPlains
};
enum class TreeKind {
    None,
    Oak,
    Dead,
    Giant,
    Acacia,
    Spruce,
    Birch,
    Cherry,
    GiantSpruce,
    Pine,
    GiantPine,
    DarkOak,
    SwampOak,
    TallBirch,
    Mangrove,
    PaleOak
};

struct BiomeProfile {
    float primaryTreeChance;
    TreeKind primaryTree;
    float secondaryTreeChance;
    TreeKind secondaryTree;
    int primaryTreeSpacing;
    int secondaryTreeSpacing;
    Block logBlock;
    Block leavesBlock;
};

struct BiomeClimateSample {
    float temperature;
    float moisture;
    float continentalness;
    float relief;
    float regionalVariation;
};

const BiomeProfile& biomeProfile(BiomeType biome);
TreeKind selectBiomeTree(BiomeType biome, Block surface, float roll);
BiomeType selectBiomeForClimate(const BiomeClimateSample& climate, bool includeIceSpikes = false,
                                bool includeGrove = false, bool includeSnowySlopes = false,
                                bool includeFrozenPeaks = false, bool includeJaggedPeaks = false,
                                bool includeWindsweptHills = false, bool includePaleGarden = false,
                                bool includeSavannaVariants = false,
                                bool includeStonyPeaks = false);
