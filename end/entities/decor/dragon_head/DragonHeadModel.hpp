#pragma once

#include "DragonHeadBlock.hpp"
#include "SkinModel.hpp"

#include <vector>

namespace end_dim {

// The 256x256 dragon.png layout the head's texture coordinates follow.
constexpr SkinSheet DragonHeadSheet{256, 256};

// Appends the head (snout, head, horns, nostrils, jaw a little open) in world space.
// With `textured` false the parts get a dark grey colour instead of a skin.
void buildDragonHeadVertices(const DragonHeadBlock& head, bool textured, std::vector<SkinVertex>& out);

}
