#pragma once

#include "biomes/Biome.hpp"
#include "entities/render/SkinModel.hpp"

namespace PigModel {

enum class Variant { Temperate, Warm, Cold, Count };

enum Part { Head, Snout, Body, RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg, PartCount };

bool initialize();
void shutdown();
const SkinModel* get(Variant variant = Variant::Temperate, bool baby = false);
Variant variantForBiome(BiomeType biome);

} // namespace PigModel
