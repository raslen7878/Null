#pragma once

#include <cstdint>
#include <filesystem>
#include <mutex>
#include <string>
#include <vector>

class WorldSave {
  public:
    static constexpr std::uint32_t LegacyGeneratorVersion = 3;
    static constexpr std::uint32_t InitialBiomeGeneratorVersion = 4;
    static constexpr std::uint32_t PreviousGeneratorVersion = 5;
    static constexpr std::uint32_t CactusGeneratorVersion = 6;
    static constexpr std::uint32_t PlantGeneratorVersion = 7;
    static constexpr std::uint32_t BiomeExpansionGeneratorVersion = 8;
    static constexpr std::uint32_t BiomeExpansion2GeneratorVersion = 9;
    static constexpr std::uint32_t RiverGeneratorVersion = 10;               // RIVERS
    static constexpr std::uint32_t OceanGeneratorVersion = 11;               // OCEANS
    static constexpr std::uint32_t CaveGeneratorVersion = 12;                // CAVE_V2
    static constexpr std::uint32_t GrandCaveGeneratorVersion = 13;           // GRAND_CAVES
    static constexpr std::uint32_t AquiferGeneratorVersion = 14;             // AQUIFERS
    static constexpr std::uint32_t DripstoneGeneratorVersion = 15;           // DRIPSTONE_CAVES
    static constexpr std::uint32_t ClassicCaveGeneratorVersion = 16;         // CLASSIC_CAVES
    static constexpr std::uint32_t ClimateBiomeGeneratorVersion = 17;        // CLIMATE_BIOMES
    static constexpr std::uint32_t BranchingCaveGeneratorVersion = 18;       // BRANCHING_CAVES
    static constexpr std::uint32_t CanyonGeneratorVersion = 19;              // CANYONS
    static constexpr std::uint32_t FlatTunnelGeneratorVersion = 20;          // FLAT_TUNNELS
    static constexpr std::uint32_t DeepCaveGeneratorVersion = 21;            // DEEP_CAVES
    static constexpr std::uint32_t LargeDripstoneGeneratorVersion = 22;      // LARGE_DRIPSTONE
    static constexpr std::uint32_t GeodeGeneratorVersion = 23;               // GEODES
    static constexpr std::uint32_t SeaFloorGeneratorVersion = 24;            // SEA_FLOOR
    static constexpr std::uint32_t DripstoneClusterGeneratorVersion = 25;    // DRIPSTONE_CLUSTERS
    static constexpr std::uint32_t LargeDripstoneV2GeneratorVersion = 26;    // LARGE_DRIPSTONE_V2
    static constexpr std::uint32_t SavannaCoarseDirtGeneratorVersion = 27;   // SAVANNA_COARSE_DIRT
    static constexpr std::uint32_t SavannaOakGeneratorVersion = 28;          // SAVANNA_OAK
    static constexpr std::uint32_t SavannaTerrainGeneratorVersion = 29;      // SAVANNA_TERRAIN
    static constexpr std::uint32_t SavannaGrassGeneratorVersion = 30;        // SAVANNA_GRASS
    static constexpr std::uint32_t SnowyPlainsGeneratorVersion = 31;         // SNOWY_PLAINS
    static constexpr std::uint32_t FrozenWaterGeneratorVersion = 32;         // SNOWY_PLAINS_ICE
    static constexpr std::uint32_t IceSpikesGeneratorVersion = 33;           // ICE_SPIKES
    static constexpr std::uint32_t GroveGeneratorVersion = 34;               // GROVE
    static constexpr std::uint32_t SnowySlopesGeneratorVersion = 35;         // SNOWY_SLOPES
    static constexpr std::uint32_t FrozenPeaksGeneratorVersion = 36;         // FROZEN_PEAKS
    static constexpr std::uint32_t JaggedPeaksGeneratorVersion = 37;         // JAGGED_PEAKS
    static constexpr std::uint32_t FrozenRiverGeneratorVersion = 38;         // FROZEN_RIVER
    static constexpr std::uint32_t FrozenOceanGeneratorVersion = 39;         // FROZEN_OCEAN
    static constexpr std::uint32_t DeepFrozenOceanGeneratorVersion = 40;     // DEEP_FROZEN_OCEAN
    static constexpr std::uint32_t DripstoneZoneGeneratorVersion = 41;       // DRIPSTONE_ZONES
    static constexpr std::uint32_t ShoreBiomesGeneratorVersion = 42;         // SHORE_BIOMES
    static constexpr std::uint32_t SwampGeneratorVersion = 43;               // SWAMP_BIOME
    static constexpr std::uint32_t SwampExpansionGeneratorVersion = 44;      // SWAMP_EXPANSION
    static constexpr std::uint32_t MudGeneratorVersion = 45;                 // SWAMP_MUD
    static constexpr std::uint32_t SparseJungleGeneratorVersion = 46;        // SPARSE_JUNGLE
    static constexpr std::uint32_t DripstoneBoostGeneratorVersion = 28;      // DRIPSTONE_BOOST
    static constexpr std::uint32_t MushroomFieldsGeneratorVersion = 47;      // MUSHROOM_FIELDS
    static constexpr std::uint32_t WindsweptHillsGeneratorVersion = 48;      // WINDSWEPT_HILLS
    static constexpr std::uint32_t CaveExpansionGeneratorVersion = 49;       // CAVE_EXPANSION
    static constexpr std::uint32_t SwampTreesGeneratorVersion = 50;          // SWAMP_TREES
    static constexpr std::uint32_t OldGrowthBirchGeneratorVersion = 51;      // OLD_GROWTH_BIRCH
    static constexpr std::uint32_t OldGrowthTaigaGeneratorVersion = 52;      // OLD_GROWTH_TAIGA_V2
    static constexpr std::uint32_t MangroveSwampGeneratorVersion = 53;       // MANGROVE_SWAMP
    static constexpr std::uint32_t BiggerCavesGeneratorVersion = 54;         // CAVES_BIGGER
    static constexpr std::uint32_t MangroveWoodGeneratorVersion = 55;        // MANGROVE_WOOD
    static constexpr std::uint32_t MangroveSwampVisualGeneratorVersion = 56; // MANGROVE_SWAMP_V2
    static constexpr std::uint32_t MangroveSwampFeatureGeneratorVersion =
        57; // MANGROVE_SWAMP_FEATURES
    static constexpr std::uint32_t NaturalWorldBlocksGeneratorVersion = 58; // NATURAL_WORLD_BLOCKS
    static constexpr std::uint32_t SunflowerPlainsGeneratorVersion = 59;    // SUNFLOWER_PLAINS
    static constexpr std::uint32_t PaleGardenGeneratorVersion = 60;         // PALE_GARDEN
    static constexpr std::uint32_t LushCavesGeneratorVersion = 61;          // LUSH_CAVES
    static constexpr std::uint32_t LavaGeneratorVersion = 62;               // LAVA
    static constexpr std::uint32_t ErodedBadlandsGeneratorVersion = 63;     // ERODED_BADLANDS
    static constexpr std::uint32_t BigLushCavesGeneratorVersion = 64;       // LUSH_BIGGER
    static constexpr std::uint32_t EntranceGeneratorVersion = 65;           // LUSH_ENTRANCES
    static constexpr std::uint32_t BigSinkholeGeneratorVersion = 66;        // LUSH_SINKHOLES
    static constexpr std::uint32_t LavaPoolsGeneratorVersion = 67;          // LAVA_POOLS
    static constexpr std::uint32_t CaveDetailsGeneratorVersion = 68;        // CAVE_DETAILS
    static constexpr std::uint32_t LushPhase3GeneratorVersion = 69;         // LUSH_PHASE3
    static constexpr std::uint32_t LushFinishGeneratorVersion = 70;         // LUSH_FINISH
    static constexpr std::uint32_t BambooJungleGeneratorVersion = 71;       // BAMBOO_JUNGLE
    static constexpr std::uint32_t SavannaVariantsGeneratorVersion = 72;    // SAVANNA_VARIANTS
    static constexpr std::uint32_t StonyPeaksGeneratorVersion = 73;         // STONY_PEAKS
    static constexpr std::uint32_t WindsweptVariantsGeneratorVersion = 74;  // WINDSWEPT_VARIANTS
    static constexpr std::uint32_t WoodedBadlandsGeneratorVersion = 75;     // WOODED_BADLANDS
    static constexpr std::uint32_t StructuresGeneratorVersion = 76; // STRUCTURES_V1
    static constexpr std::uint32_t MoreStructuresGeneratorVersion = 77; // igloo, portal, ships
    static constexpr std::uint32_t VillageSpacingGeneratorVersion = 78; // VILLAGE_SPACING
    static constexpr std::uint32_t VanillaOreGeneratorVersion = 79; // VANILLA_ORES
    static constexpr std::uint32_t VanillaFlowerGeneratorVersion = 80; // VANILLA_FLOWERS
    static constexpr std::uint32_t FlowerForestGeneratorVersion = 81; // VANILLA_FLOWER_FOREST
    static constexpr std::uint32_t VanillaTreeGeneratorVersion = 82; // VANILLA_TREES
    static constexpr std::uint32_t FancyOakGeneratorVersion = 83; // FANCY_OAK
    static constexpr std::uint32_t BeeNestRateGeneratorVersion = 84; // BEE_RATES
    static constexpr std::uint32_t LyingLogGeneratorVersion = 85; // LYING_LOGS
    static constexpr std::uint32_t BirchTaigaGeneratorVersion = 86; // BIRCH_TAIGA
    static constexpr std::uint32_t GeneratorVersion = BirchTaigaGeneratorVersion;

    struct BlockEdit {
        std::uint32_t index;
        std::uint16_t block;
    };

    bool initialize(const std::filesystem::path& directory, std::uint64_t requestedSeed,
                    int chunkSize, int chunkHeight, std::string& error);

    std::uint64_t seed() const {
        return worldSeed;
    }
    std::uint32_t generatorVersion() const {
        return worldGeneratorVersion;
    }
    bool enabled() const {
        return isEnabled;
    }

    bool loadChunkEdits(int chunkX, int chunkZ, std::vector<BlockEdit>& edits,
                        std::string& error) const;
    bool saveChunkEdits(int chunkX, int chunkZ, const std::vector<BlockEdit>& edits,
                        std::string& error);

  private:
    std::filesystem::path worldDirectory;
    std::uint64_t worldSeed{0};
    std::uint32_t worldGeneratorVersion{GeneratorVersion};
    bool isEnabled{false};
    mutable std::mutex fileMutex;

    std::filesystem::path chunkPath(int chunkX, int chunkZ) const;
    bool writeAtomically(const std::filesystem::path& path, const std::vector<std::uint8_t>& bytes,
                         std::string& error) const;
};
