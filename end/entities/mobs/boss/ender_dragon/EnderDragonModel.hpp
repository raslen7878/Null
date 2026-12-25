#pragma once

#include "EnderDragon.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 256x256 dragon.png layout the model's texture coordinates follow.
constexpr SkinSheet EnderDragonSheet{256, 256};

// Appends every box of the dragon (head, neck, body, wings, legs, tail) in
// world space, posed from the dragon's current state. With `textured` false
// the parts get a dark purple colour instead of a skin.
void buildEnderDragonVertices(const EnderDragon& dragon, bool textured,
                              std::vector<SkinVertex>& out);

}
