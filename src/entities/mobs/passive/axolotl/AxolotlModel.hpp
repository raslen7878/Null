#pragma once

#include "entities/render/SkinModel.hpp"

// AXOLOTL: vanilla axolotl model (64x64 skin).
namespace AxolotlModel {

// Order matters: a part's parent comes before it.
enum Part {
    Body,
    DorsalFin,
    Tail,
    Head,
    TopGills,
    LeftGills,
    RightGills,
    RightHindLeg,
    LeftHindLeg,
    RightFrontLeg,
    LeftFrontLeg,
    PartCount
};

enum class Variant { Lucy, Wild, Gold, Cyan, Blue };
constexpr int VariantCount = 5;

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(Variant variant);

} // namespace AxolotlModel
