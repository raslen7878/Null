#pragma once
// WOOD_FENCE_ITEMS: the flat icons of fences and fence gates
// (assets/textures/items/<wood>_fence.png and <wood>_fence_gate.png). Index 0..12 = the
// fences, 13..25 = the fence gates, in wood order.
#include "Chunk.hpp"
#include "FenceShape.hpp" // WOOD_FENCE_MODELS
#include "TextureAtlas.hpp"

inline constexpr int FenceItemCount = 26;

// -1 when `block` is not a fence or a gate item.
inline int fenceItemIndex(Block block) {
    if (isFenceBlock(block))
        return fenceWoodType(block);
    if (isFenceGateItemBlock(block))
        return FenceWoodCount + fenceGateWoodType(block);
    return -1;
}

// The tile of the icon in the UI atlas, or -1.
inline int fenceItemUiTile(Block block) {
    const int index = fenceItemIndex(block);
    return index < 0 ? -1 : static_cast<int>(UiTextureTile::OakFence) + index;
}

inline const char* fenceItemFileName(int index) {
    static const char* const names[FenceItemCount] = {
        "oak_fence",         "spruce_fence",        "birch_fence",         "jungle_fence",
        "acacia_fence",      "dark_oak_fence",      "mangrove_fence",      "cherry_fence",
        "pale_oak_fence",    "bamboo_fence",        "crimson_fence",       "warped_fence",
        "poplar_fence",      "oak_fence_gate",      "spruce_fence_gate",   "birch_fence_gate",
        "jungle_fence_gate", "acacia_fence_gate",   "dark_oak_fence_gate", "mangrove_fence_gate",
        "cherry_fence_gate", "pale_oak_fence_gate", "bamboo_fence_gate",   "crimson_fence_gate",
        "warped_fence_gate", "poplar_fence_gate"};
    return names[index];
}

// WOOD_FENCE_MODELS: the 3D shape of the fence / gate item (inventory, hand, ground), in block
// units 0..1: a post with a rail on the east and the west side, or the closed gate.
inline int fenceItemBoxes(Block block, BlockBox* out) {
    if (isFenceBlock(block))
        return fenceVisualBoxes(2 | 8, out);
    if (isFenceGateItemBlock(block))
        return gateVisualBoxes(0, false, out);
    return 0;
}

// Texture coordinates (0..1 inside the tile) of a point p (block units) on face `face`, the same
// mapping as Chunk::addTextureBox, so the item looks like the block in the world.
inline void fenceBoxFaceUv(int face, const float p[3], float& tu, float& tv) {
    switch (face) {
    case 0:
        tu = p[2];
        tv = p[1];
        break;
    case 1:
        tu = 1.0f - p[2];
        tv = p[1];
        break;
    case 2:
        tu = p[0];
        tv = 1.0f - p[2];
        break;
    case 3:
        tu = p[0];
        tv = p[2];
        break;
    case 4:
        tu = 1.0f - p[0];
        tv = p[1];
        break;
    default:
        tu = p[0];
        tv = p[1];
        break;
    }
}
