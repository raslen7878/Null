#pragma once

#include "entities/render/SkinModel.hpp"

// TADPOLE: the tadpole (16 x 16 skin: a 3x2x3 body and a flat 0x2x7 tail, as in the vanilla model)
// and the flat frogspawn mat that floats on the water.
namespace TadpoleModel {

enum Part { Body, Tail, PartCount };

bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getSpawn();

} // namespace TadpoleModel
