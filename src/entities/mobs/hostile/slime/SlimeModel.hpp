#pragma once

#include "entities/render/SkinModel.hpp"

// SLIME_FROG: the slime skin (slime.png, 64 x 32) is drawn in two passes: the inner body with
// the eyes and mouth (opaque), then the outer 8 x 8 x 8 shell (semi transparent, alpha 180).
namespace SlimeModel {

bool initialize();
void shutdown();
const SkinModel* inner(); // body 6 x 6 x 6, eyes, mouth
const SkinModel* outer(); // translucent shell

} // namespace SlimeModel
