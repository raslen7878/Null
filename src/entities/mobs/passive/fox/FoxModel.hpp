#pragma once

#include "biomes/Biome.hpp"
#include "entities/render/SkinModel.hpp"

namespace FoxModel {

enum class Variant { Red, Snow, Count };

// Adult and baby models use the same part order.
enum Part {
    Head,
    EarA,
    EarB,
    Nose,
    Body,
    RightHindLeg,
    LeftHindLeg,
    RightFrontLeg,
    LeftFrontLeg,
    Tail,
    PartCount
};

bool initialize();
void shutdown();
// Adult model. `sleeping` picks the eyes-closed skin.
const SkinModel* get(Variant variant = Variant::Red, bool sleeping = false);
// Baby model (nullptr if its skin is missing: the caller falls back to the adult).
const SkinModel* getBaby(Variant variant = Variant::Red, bool sleeping = false);
Variant variantForBiome(BiomeType biome);

} // namespace FoxModel
