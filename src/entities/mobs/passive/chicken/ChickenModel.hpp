#pragma once

#include "entities/render/SkinModel.hpp"

#include "biomes/Biome.hpp"

namespace ChickenModel {

enum class Variant { Temperate, Warm, Cold, Count };

enum Part { Head, Beak, Wattle, Body, RightLeg, LeftLeg, RightWing, LeftWing, PartCount };

// The baby has its own model (and 16x16 skin).
enum BabyPart { BabyBody, BabyBeak, BabyRightLeg, BabyLeftLeg, BabyPartCount };

bool initialize();
void shutdown();
// Adult model. The baby has its own model: getBaby().
const SkinModel* get(Variant variant = Variant::Temperate, bool baby = false);
Variant variantForBiome(BiomeType biome);

} // namespace ChickenModel
