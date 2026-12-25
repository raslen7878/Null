#pragma once

#include "biomes/Biome.hpp"
#include "entities/render/SkinModel.hpp"

namespace RabbitModel {

enum class Variant : std::size_t {
    Brown,
    White,
    Black,
    WhiteSplotched,
    Gold,
    Salt,
    Toast,
    Caerbannog,
    Count
};

enum Part {
    Body,
    Head,
    LeftEar,
    RightEar,
    Tail,
    LeftHindLeg,
    RightHindLeg,
    LeftFrontLeg,
    RightFrontLeg,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(Variant variant, bool baby = false);
// `roll` is a uniformly distributed value in [0, 1). Keeping it as an input
// makes the biome rule deterministic and lets the caller own the RNG.
Variant variantForBiome(BiomeType biome, float roll = 0.0f);

} // namespace RabbitModel
