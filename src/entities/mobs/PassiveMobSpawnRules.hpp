#pragma once

#include "biomes/Biome.hpp"

#include <array>

namespace PassiveMobSpawnRules {

enum class Species : std::size_t {
    Cow,
    Sheep,
    Pig,
    Chicken,
    Rabbit,
    Horse,
    Donkey,
    Camel,
    Llama,
    Armadillo,
    Wolf,
    Count
};

struct GroupSize {
    int minimum;
    int maximum;
};

inline bool isLandCreatureBiome(BiomeType biome) {
    return biome != BiomeType::FrozenRiver && biome != BiomeType::FrozenOcean &&
           biome != BiomeType::DeepFrozenOcean;
}

inline float creaturePackChance(BiomeType biome) {
    if (biome == BiomeType::ErodedBadlands)
        biome = BiomeType::Badlands; // ERODED_BADLANDS: same animals
    if (biome == BiomeType::Badlands)
        return 0.03f;
    if (biome == BiomeType::SnowyPlains || biome == BiomeType::IceSpikes) {
        return 0.07f;
    }
    return isLandCreatureBiome(biome) ? 0.10f : 0.0f;
}

inline int weight(Species species, BiomeType biome) {
    if (biome == BiomeType::ErodedBadlands)
        biome = BiomeType::Badlands; // ERODED_BADLANDS: same animals
    if (biome == BiomeType::SunflowerPlains)
        biome = BiomeType::Plains; // SUNFLOWER_PLAINS: same animals
    // MOOSHROOM: a Mushroom Fields island only has Mooshrooms (cows with the red skin).
    if (biome == BiomeType::MushroomFields)
        return species == Species::Cow ? 8 : 0;
    switch (species) {
    case Species::Cow:
    case Species::Chicken:
        switch (biome) {
        case BiomeType::Plains:
        case BiomeType::Forest:
        case BiomeType::Jungle:
        case BiomeType::SparseJungle:
        case BiomeType::BambooJungle: // BAMBOO_JUNGLE: the jungle animals
        case BiomeType::Savanna:
        case BiomeType::WindsweptSavanna:
        case BiomeType::SavannaPlateau:
        case BiomeType::Taiga:
        case BiomeType::BirchForest:
        case BiomeType::OldGrowthBirchForest:
        case BiomeType::Badlands:
        case BiomeType::SnowyTaiga:
        case BiomeType::FlowerForest:
        case BiomeType::OldGrowthTaiga:
        case BiomeType::OldGrowthPineTaiga:
        case BiomeType::MangroveSwamp:
        case BiomeType::Mountains:
            if (species == Species::Cow)
                return 8;
            // SPARSE_JUNGLE_SPAWNS: wiki weight of the warm chicken in a sparse jungle
            return biome == BiomeType::SparseJungle ? 20 : 10;
        default:
            return 0;
        }
    case Species::Pig:
        switch (biome) {
        case BiomeType::Plains:
        case BiomeType::Forest:
        case BiomeType::Jungle:
        case BiomeType::SparseJungle:
        case BiomeType::BambooJungle: // BAMBOO_JUNGLE: the jungle animals
        case BiomeType::Savanna:
        case BiomeType::WindsweptSavanna:
        case BiomeType::SavannaPlateau:
        case BiomeType::Taiga:
        case BiomeType::BirchForest:
        case BiomeType::OldGrowthBirchForest:
        case BiomeType::Badlands:
        case BiomeType::CherryGrove:
        case BiomeType::SnowyTaiga:
        case BiomeType::FlowerForest:
        case BiomeType::OldGrowthTaiga:
        case BiomeType::OldGrowthPineTaiga:
        case BiomeType::MangroveSwamp:
        case BiomeType::Mountains:
            return 10;
        default:
            return 0;
        }
    case Species::Sheep:
        switch (biome) {
        case BiomeType::Plains:
        case BiomeType::Forest:
        case BiomeType::BirchForest:
        case BiomeType::OldGrowthBirchForest:
        case BiomeType::FlowerForest:
        case BiomeType::CherryGrove:
        case BiomeType::Meadow:
        case BiomeType::Jungle:
        case BiomeType::SparseJungle:
        case BiomeType::BambooJungle: // BAMBOO_JUNGLE: the jungle animals
        case BiomeType::Savanna:
        case BiomeType::WindsweptSavanna:
        case BiomeType::SavannaPlateau:
        case BiomeType::Badlands:
        case BiomeType::Taiga:
        case BiomeType::SnowyTaiga:
        case BiomeType::OldGrowthTaiga:
        case BiomeType::OldGrowthPineTaiga:
        case BiomeType::MangroveSwamp:
        case BiomeType::Mountains:
            return 12;
        default:
            return 0;
        }
    case Species::Rabbit:
        switch (biome) {
        case BiomeType::Desert:
        case BiomeType::FlowerForest:
        case BiomeType::Taiga:
        case BiomeType::SnowyTaiga:
        case BiomeType::OldGrowthTaiga:
        case BiomeType::OldGrowthPineTaiga:
        case BiomeType::SnowyPlains:
        case BiomeType::IceSpikes:
        case BiomeType::SnowySlopes:
        case BiomeType::CherryGrove:
            return 4;
        case BiomeType::Meadow:
            return 2;
        case BiomeType::Grove:
            return 8;
        default:
            return 0;
        }
    case Species::Horse:
        if (biome == BiomeType::Plains)
            return 5;
        if (biome == BiomeType::Savanna)
            return 1;
        return 0;
    case Species::Donkey:
        return biome == BiomeType::Plains || biome == BiomeType::Meadow ||
                       biome == BiomeType::Savanna
                   ? 1
                   : 0;
    case Species::Camel:
        return biome == BiomeType::Desert ? 1 : 0;
    case Species::Llama:
        return biome == BiomeType::Mountains ? 5 : 0;
    case Species::Armadillo:
        return biome == BiomeType::Savanna || biome == BiomeType::Badlands ? 10 : 0;
    case Species::Wolf:
        return (biome == BiomeType::Forest || biome == BiomeType::OldGrowthPineTaiga ||
                biome == BiomeType::OldGrowthTaiga || biome == BiomeType::SparseJungle)
                   ? 8
                   : 0; // SPARSE_JUNGLE_SPAWNS
    case Species::Count:
        return 0;
    }
    return 0;
}

inline int totalWeight(BiomeType biome) {
    int total = 0;
    for (std::size_t index = 0; index < static_cast<std::size_t>(Species::Count); ++index) {
        total += weight(static_cast<Species>(index), biome);
    }
    return total;
}

inline float probability(Species species, BiomeType biome) {
    const int total = totalWeight(biome);
    const int speciesWeight = weight(species, biome);
    if (total == 0 || speciesWeight == 0)
        return 0.0f;
    return creaturePackChance(biome) * static_cast<float>(speciesWeight) /
           static_cast<float>(total);
}

inline GroupSize groupSize(Species species, BiomeType biome) {
    if (biome == BiomeType::ErodedBadlands)
        biome = BiomeType::Badlands; // ERODED_BADLANDS: same animals
    if (biome == BiomeType::SunflowerPlains)
        biome = BiomeType::Plains; // SUNFLOWER_PLAINS: same groups
    switch (species) {
    case Species::Cow:
    case Species::Sheep:
    case Species::Pig:
    case Species::Chicken:
        return {4, 4};
    case Species::Rabbit:
        return biome == BiomeType::Meadow ? GroupSize{2, 6} : GroupSize{2, 3};
    case Species::Horse:
        return {2, 6};
    case Species::Donkey:
        if (biome == BiomeType::Plains)
            return {1, 3};
        if (biome == BiomeType::Meadow)
            return {1, 2};
        return {1, 1};
    case Species::Camel:
        return {1, 1};
    case Species::Llama:
        return {4, 6};
    case Species::Armadillo:
        return biome == BiomeType::Savanna ? GroupSize{2, 3} : GroupSize{1, 2};
    case Species::Wolf:
        return biome == BiomeType::SparseJungle ? GroupSize{2, 4} : GroupSize{4, 6};
    case Species::Count:
        return {0, 0};
    }
    return {0, 0};
}

} // namespace PassiveMobSpawnRules
