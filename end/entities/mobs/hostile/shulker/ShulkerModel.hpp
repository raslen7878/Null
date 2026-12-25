#pragma once

#include "Shulker.hpp"
#include "ShulkerBullet.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 64x64 shulker.png layout the model's texture coordinates follow.
constexpr SkinSheet ShulkerSheet{64, 64};
// The 64x32 spark.png layout of the bullet.
constexpr SkinSheet ShulkerBulletSheet{64, 32};

// Appends the shell (base, lid, head) in world space. With `textured` false the parts get a purple colour.
void buildShulkerVertices(const Shulker& shulker, bool textured, std::vector<SkinVertex>& out);
// Appends the bullet: three crossed boxes that spin.
void buildShulkerBulletVertices(const ShulkerBullet& bullet, bool textured, std::vector<SkinVertex>& out);

}
