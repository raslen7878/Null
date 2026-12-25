#pragma once
// WOOD_SIGN_ITEMS: the flat icons of the signs (assets/textures/items/<wood>_sign.png), one per
// wood, in wood type order.
#include "Chunk.hpp"
#include "TextureAtlas.hpp"

inline constexpr int SignItemCount = 13;

// -1 when `block` is not the sign item.
inline int signItemIndex(Block block) {
    return isSignItemBlock(block) ? signWoodType(block) : -1;
}

// The tile of the icon in the UI atlas, or -1.
inline int signItemUiTile(Block block) {
    const int index = signItemIndex(block);
    return index < 0 ? -1 : static_cast<int>(UiTextureTile::OakSign) + index;
}

inline const char* signItemFileName(int index) {
    static const char* const names[SignItemCount] = {
        "oak_sign",      "spruce_sign",   "birch_sign",  "jungle_sign",   "acacia_sign",
        "dark_oak_sign", "mangrove_sign", "cherry_sign", "pale_oak_sign", "bamboo_sign",
        "crimson_sign",  "warped_sign",   "poplar_sign"};
    return names[index];
}
