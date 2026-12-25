#pragma once

#include "entities/render/SkinModel.hpp"

#include <cstddef>
#include <random>

enum class BiomeType;

namespace FishModel {

enum class Variant : std::size_t {
    Cod,
    Salmon,
    Pufferfish,
    TropicalA1,
    TropicalA2,
    TropicalA3,
    TropicalA4,
    TropicalA5,
    TropicalA6,
    TropicalB1,
    TropicalB2,
    TropicalB3,
    TropicalB4,
    TropicalB5,
    TropicalB6,
    Count
};

// Order matters: a part's parent (ModelPart::parent) must come before it.
enum Part {
    Body,
    BodyBack,
    Head,
    Nose,
    Tail,
    DorsalFin,
    SideFinLeft,
    SideFinRight,
    BottomFin,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(Variant variant);
// Pufferfish come in three sizes: 0 = small, 1 = medium, 2 = fully puffed.
const SkinModel* getPuffer(int puffState);
Variant variantForBiome(BiomeType biome, std::mt19937& random, bool river = false);

} // namespace FishModel
