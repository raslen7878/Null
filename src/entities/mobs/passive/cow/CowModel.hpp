#pragma once

#include "biomes/Biome.hpp"
#include "entities/render/SkinModel.hpp"
#include <cstddef> // MOO_PLANTS

namespace CowModel {

enum class Variant {
    Temperate,
    Warm,
    Cold,
    MooshroomRed,
    MooshroomBrown, // MOOSHROOM
    Count
};

enum Part {
    Head,
    HornRight,
    HornLeft,
    Body,
    Udder,
    RightHindLeg,
    LeftHindLeg,
    RightFrontLeg,
    LeftFrontLeg,
    Snout,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(Variant variant = Variant::Temperate, bool baby = false);
Variant variantForBiome(BiomeType biome);

// MOO_PLANTS: the three mushroom plants on an adult Mooshroom's back (nullptr for other
// cows). Draw it right after the cow, same transform, with all angles 0.
constexpr std::size_t MushroomPartCount = 6;
const SkinModel* mushrooms(Variant variant);

} // namespace CowModel
