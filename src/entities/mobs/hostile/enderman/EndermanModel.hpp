#pragma once
// REDSTONE_ENDERMAN_VANILLA
#include "entities/render/SkinModel.hpp"

namespace EndermanModel {

// Vanilla EndermanModel: 64 x 32 skin, arms and legs 2 x 30 x 2 pixels, a "hat" layer (the jaw).
enum Part : std::size_t { Head, Hat, Body, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getEyes(); // only the head, with the glowing eyes picture (may be null)

} // namespace EndermanModel
