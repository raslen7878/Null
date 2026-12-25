#include "Biome.hpp"

#include <array>
#include <limits>

namespace {

struct ClimateSignature {
    BiomeType biome;
    float temperature;
    float moisture;
    float continentalness;
    float relief;
    float regionalVariation;
    float preference;
};

constexpr std::array<ClimateSignature, 29> ClimateSignatures{
    {{BiomeType::Plains, -0.02f, -0.10f, 0.05f, 0.08f, -0.40f, -0.08f},
     {BiomeType::Forest, -0.03f, 0.16f, 0.12f, 0.12f, 0.10f, 0.00f},
     {BiomeType::Desert, 0.22f, -0.28f, 0.20f, 0.08f, -0.20f, 0.00f},
     {BiomeType::Mountains, -0.04f, 0.02f, 0.22f, 0.68f, 0.00f, 0.00f},
     {BiomeType::Jungle, 0.23f, 0.32f, 0.28f, 0.16f, 0.00f, 0.00f},
     {BiomeType::Savanna, 0.22f, -0.02f, 0.18f, 0.10f, -0.30f, -0.02f},
     {BiomeType::SnowyPlains, -0.34f, -0.16f, 0.00f, 0.08f, -0.40f, 0.00f},
     {BiomeType::Taiga, -0.23f, 0.20f, 0.16f, 0.18f, -0.20f, 0.00f},
     {BiomeType::BirchForest, -0.04f, 0.22f, 0.12f, 0.12f, 0.35f, 0.00f},
     {BiomeType::Badlands, 0.28f, -0.26f, 0.30f, 0.20f, 0.65f, 0.02f},
     {BiomeType::CherryGrove, 0.00f, 0.25f, 0.18f, 0.20f, 0.75f, 0.04f},
     {BiomeType::SnowyTaiga, -0.40f, 0.24f, 0.10f, 0.25f, 0.65f, 0.02f},
     {BiomeType::FlowerForest, -0.02f, 0.29f, 0.12f, 0.14f, -0.65f, 0.02f},
     {BiomeType::Meadow, -0.12f, 0.05f, 0.22f, 0.43f, 0.45f, 0.04f},
     {BiomeType::OldGrowthTaiga, -0.24f, 0.34f, 0.22f, 0.27f, 0.68f, 0.04f},
     {BiomeType::IceSpikes, -0.36f, -0.14f, 0.02f, 0.10f, 0.55f, 0.00f},
     {BiomeType::Grove, -0.30f, 0.16f, 0.10f, 0.50f, 0.35f, -0.02f},
     {BiomeType::SnowySlopes, -0.30f, 0.08f, 0.18f, 0.68f, 0.25f, -0.02f},
     // PEAKS_CLIMATE: relief 0.91 was out of reach of the mountain field (max ~0.69)
     {BiomeType::FrozenPeaks, -0.30f, 0.00f, 0.24f, 0.45f, -0.10f, -0.02f},
     {BiomeType::JaggedPeaks, -0.18f, 0.06f, 0.22f, 0.50f, 0.20f, -0.05f},
     {BiomeType::DeepFrozenOcean, -0.40f, 0.00f, 0.36f, 0.02f, -0.12f, -0.02f},
     // Old growth pine taiga occupies the same cold, wet climate band as its
     // spruce sibling, but on the opposite broad regional variation.
     {BiomeType::OldGrowthPineTaiga, -0.22f, 0.34f, 0.20f, 0.25f, -0.65f, 0.04f},
     {BiomeType::DarkForest, 0.05f, 0.36f, 0.16f, 0.14f, 0.45f, 0.03f},
     // WINDSWEPT_HILLS: hilly, temperate, a little moist; rarely reached relief values are
     // why it sits at 0.30 (the field rarely goes above 0.4).
     {BiomeType::WindsweptHills, 0.08f, 0.06f, 0.20f, 0.30f, -0.45f, -0.02f},
     // Old Growth Birch Forest: temperate and lush, with broader rolling terrain.
     {BiomeType::OldGrowthBirchForest, -0.02f, 0.28f, 0.16f, 0.18f, -0.55f, 0.04f},
     // PALE_GARDEN: temperate and very wet, on its own patch of the regional variation.
     {BiomeType::PaleGarden, 0.02f, 0.40f, 0.14f, 0.12f, -0.25f, 0.04f},
     {BiomeType::WindsweptSavanna, 0.27f, -0.03f, 0.28f, 0.62f, 0.15f, 0.06f},
     {BiomeType::SavannaPlateau, 0.24f, -0.04f, 0.25f, 0.38f, -0.20f, 0.05f},
     {BiomeType::StonyPeaks, 0.29f, -0.02f, 0.30f, 0.66f, 0.45f, 0.08f}}};

float normalizedDistance(float value, float center, float radius) {
    const float difference = (value - center) / radius;
    return difference * difference;
}

} // namespace

const BiomeProfile& biomeProfile(BiomeType biome) {
    static const BiomeProfile Profiles[] = {
        {0.006f, TreeKind::Oak, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Forest: dense mixed oak/birch canopy. The secondary threshold is
        // cumulative, giving a 70/30 oak-to-birch split.
        {0.028f, TreeKind::Oak, 0.040f, TreeKind::Birch, 1, 1, Block::Wood, Block::Leaves},
        {0.0015f, TreeKind::Dead, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        {0.015f, TreeKind::Giant, 0.045f, TreeKind::Oak, 2, 1, Block::JungleLog,
         Block::JungleLeaves},
        {0.008f, TreeKind::Acacia, 0.0f, TreeKind::None, 2, 2, Block::AcaciaLog,
         Block::AcaciaLeaves},
        // Snowy Plains: a few lone spruces
        {0.0015f, TreeKind::Spruce, 0.0f, TreeKind::None, 3, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // Taiga: dense spruce forest
        {0.050f, TreeKind::Spruce, 0.0f, TreeKind::None, 1, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // BirchForest
        {0.040f, TreeKind::Birch, 0.0f, TreeKind::None, 1, 1, Block::BirchLog, Block::BirchLeaves},
        // Badlands: no trees (cacti and dead bushes come from World.cpp)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // CherryGrove
        {0.035f, TreeKind::Cherry, 0.0f, TreeKind::None, 2, 1, Block::CherryLog,
         Block::CherryLeaves},
        // SnowyTaiga (v9): dense spruce on snowy ground
        {0.045f, TreeKind::Spruce, 0.0f, TreeKind::None, 1, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // FlowerForest (v9): sparse oak and birch (birch blocks are swapped in
        // by World.cpp, a profile only holds one log type)
        {0.012f, TreeKind::Oak, 0.028f, TreeKind::Birch, 1, 1, Block::Wood, Block::Leaves},
        // Meadow (v9): open flower meadow, no trees
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // OldGrowthTaiga (v9): giant 2x2 spruces among ordinary spruces
        {0.012f, TreeKind::GiantSpruce, 0.060f, TreeKind::Spruce, 3, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // Ice Spikes: open snowy terrain, no trees
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Grove: snowy mountain slopes with dense spruce
        {0.050f, TreeKind::Spruce, 0.0f, TreeKind::None, 1, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // Snowy Slopes: exposed alpine terrain without trees
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Frozen Peaks: high, snow- and ice-covered summits without trees
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Jagged Peaks: steep rocky summits with snow and no trees
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Frozen River: cold river banks are open and tree-free
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Frozen Ocean: cold ocean floor, no terrestrial vegetation
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Deep Frozen Ocean: deep cold ocean floor, no terrestrial vegetation
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // Old Growth Pine Taiga: 2x2 mega pines plus regular spruce/pine.
        {0.012f, TreeKind::GiantPine, 0.060f, TreeKind::Spruce, 3, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // Dark Forest: dense 2x2 dark oaks create the closed canopy.
        {0.052f, TreeKind::DarkOak, 0.065f, TreeKind::Oak, 2, 1, Block::DarkOakLog,
         Block::DarkOakLeaves},
        // SHORE_BIOMES: Beach: bare sand (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Snowy Beach: bare sand (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Stony Shore: bare rock (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: River (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Cold Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Lukewarm Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Warm Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Deep Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Deep Cold Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SHORE_BIOMES: Deep Lukewarm Ocean (no trees)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SWAMP_BIOME: Swamp: sparse oaks, with denser trees in expanded worlds
        {0.022f, TreeKind::Oak, 0.0f, TreeKind::None, 2, 1, Block::Wood, Block::Leaves},
        // SPARSE_JUNGLE_V2: Sparse Jungle: only small jungle trees (no giant ones), about the
        // density of a savanna
        {0.010f, TreeKind::Oak, 0.0f, TreeKind::None, 1, 1, Block::JungleLog, Block::JungleLeaves},
        // MUSHROOM_FIELDS: mycelium islands, no trees (huge mushrooms come from World.cpp)
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // WINDSWEPT_HILLS: a few spruces on the grassy parts
        {0.012f, TreeKind::Spruce, 0.0f, TreeKind::None, 3, 1, Block::SpruceLog,
         Block::SpruceLeaves},
        // OLD_GROWTH_BIRCH: dense stands of tall birch.
        {0.052f, TreeKind::TallBirch, 0.0f, TreeKind::None, 1, 1, Block::BirchLog,
         Block::BirchLeaves},
        // Mangrove Swamp shares swamp trees until dedicated mangrove log/leaves blocks exist.
        {0.065f, TreeKind::SwampOak, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // SUNFLOWER_PLAINS: the same sparse oaks as Plains
        {0.006f, TreeKind::Oak, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // PALE_GARDEN: big pale oaks with a 2x2 trunk (like the dark oak, a bit sparser).
        {0.050f, TreeKind::PaleOak, 0.0f, TreeKind::None, 2, 1, Block::PaleOakLog,
         Block::PaleOakLeaves},
        // ERODED_BADLANDS: no trees, like Badlands
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // BAMBOO_JUNGLE: a jungle with sparser big trees; the bamboo comes from World.cpp.
        {0.010f, TreeKind::Giant, 0.035f, TreeKind::Oak, 2, 1, Block::JungleLog,
         Block::JungleLeaves},
        // Windswept Savanna: sparse acacias on rugged terrain.
        {0.006f, TreeKind::Acacia, 0.0f, TreeKind::None, 3, 2, Block::AcaciaLog,
         Block::AcaciaLeaves},
        // Savanna Plateau: sparse acacias on elevated, mostly level terrain.
        {0.008f, TreeKind::Acacia, 0.0f, TreeKind::None, 3, 2, Block::AcaciaLog,
         Block::AcaciaLeaves},
        // Stony Peaks: bare, warm mountain summits.
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // WINDSWEPT_VARIANTS: Gravelly Hills: bare gravel and rock, no trees.
        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},
        // WINDSWEPT_VARIANTS: Windswept Forest: dense spruce with some oak (the secondary
        // threshold is cumulative: about 2/3 spruce, 1/3 oak). World.cpp swaps in oak wood.
        {0.040f, TreeKind::Spruce, 0.060f, TreeKind::Oak, 2, 2, Block::SpruceLog,
         Block::SpruceLeaves},
        // WOODED_BADLANDS: oaks on the grassy plateaus (selectBiomeTree only lets them
        // grow on grass / coarse dirt, never on the red sand or terracotta).
        {0.045f, TreeKind::Oak, 0.0f, TreeKind::None, 2, 1, Block::Wood, Block::Leaves}};
    return Profiles[static_cast<unsigned char>(biome)];
}

namespace {

// Ground a tree may stand on in the grass-like biomes.
bool isTreeGround(Block surface) {
    return surface == Block::Grass || surface == Block::SnowyGrass || surface == Block::Podzol ||
           surface == Block::CoarseDirt || surface == Block::MudBlock ||
           surface == Block::PaleMossBlock; // PALE_GARDEN
}

} // namespace

TreeKind selectBiomeTree(BiomeType biome, Block surface, float roll) {
    if (roll < 0.0f || roll >= 1.0f)
        return TreeKind::None;
    const BiomeProfile& profile = biomeProfile(biome);
    if (biome == BiomeType::Desert) {
        return surface == Block::Sand && roll < profile.primaryTreeChance ? profile.primaryTree
                                                                          : TreeKind::None;
    }
    if (biome == BiomeType::Savanna || biome == BiomeType::WindsweptSavanna ||
        biome == BiomeType::SavannaPlateau) {
        return (surface == Block::Grass || surface == Block::Dirt ||
                surface == Block::CoarseDirt) // SAVANNA_COARSE_DIRT
                       && roll < profile.primaryTreeChance
                   ? profile.primaryTree
                   : TreeKind::None;
    }
    if (biome == BiomeType::Badlands || biome == BiomeType::ErodedBadlands) { // ERODED_BADLANDS
        return TreeKind::None;
    }
    if (!isTreeGround(surface))
        return TreeKind::None;
    if (roll < profile.primaryTreeChance)
        return profile.primaryTree;
    if (profile.secondaryTree != TreeKind::None && roll < profile.secondaryTreeChance) {
        return profile.secondaryTree;
    }
    return TreeKind::None;
}

BiomeType selectBiomeForClimate(const BiomeClimateSample& climate, bool includeIceSpikes,
                                bool includeGrove, bool includeSnowySlopes, bool includeFrozenPeaks,
                                bool includeJaggedPeaks, bool includeWindsweptHills,
                                bool includePaleGarden, bool includeSavannaVariants,
                                bool includeStonyPeaks) {
    float closestScore = std::numeric_limits<float>::max();
    BiomeType selected = BiomeType::Plains;
    for (const ClimateSignature& signature : ClimateSignatures) {
        if (signature.biome == BiomeType::WindsweptHills && !includeWindsweptHills)
            continue;
        if (signature.biome == BiomeType::PaleGarden && !includePaleGarden)
            continue; // PALE_GARDEN
        if ((signature.biome == BiomeType::WindsweptSavanna ||
             signature.biome == BiomeType::SavannaPlateau) &&
            !includeSavannaVariants)
            continue;
        if (signature.biome == BiomeType::StonyPeaks && !includeStonyPeaks)
            continue;
        if (signature.biome == BiomeType::IceSpikes && !includeIceSpikes)
            continue;
        if (signature.biome == BiomeType::Grove && !includeGrove)
            continue;
        if (signature.biome == BiomeType::SnowySlopes && !includeSnowySlopes)
            continue;
        if (signature.biome == BiomeType::FrozenPeaks && !includeFrozenPeaks)
            continue;
        if (signature.biome == BiomeType::JaggedPeaks && !includeJaggedPeaks)
            continue;
        const float score =
            normalizedDistance(climate.temperature, signature.temperature, 0.30f) +
            normalizedDistance(climate.moisture, signature.moisture, 0.32f) +
            0.30f * normalizedDistance(climate.continentalness, signature.continentalness, 0.50f) +
            1.20f * normalizedDistance(climate.relief, signature.relief, 0.34f) +
            0.22f *
                normalizedDistance(climate.regionalVariation, signature.regionalVariation, 0.85f) +
            signature.preference;
        if (score < closestScore) {
            closestScore = score;
            selected = signature.biome;
        }
    }
    return selected;
}
