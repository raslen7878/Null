#pragma once

#include "Enderman.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 64x32 enderman.png layout the model's texture coordinates follow.
constexpr SkinSheet EndermanSheet{64, 32};

// Appends the Enderman's boxes (head, jaw, body, arms, legs) in world space.
// With `textured` false the parts get a near-black colour instead of a skin.
void buildEndermanVertices(const Enderman& enderman, bool textured, std::vector<SkinVertex>& out);

}
