#pragma once

#include "DyeColor.hpp" // DYES
#include "entities/render/SkinModel.hpp"

namespace SheepModel {

enum Part { Head, Body, RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* skin(bool baby = false); // bare sheep
// DYES: the wool layers come in every dye color (White = the original texture).
const SkinModel* wool(bool baby = false,
                      DyeColor color = DyeColor::White); // outer wool layer
const SkinModel*
undercoat(DyeColor color = DyeColor::White); // inner wool layer under the outer fleece

} // namespace SheepModel
