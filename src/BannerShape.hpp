#pragma once
// BANNER: one model used by the world, the hand, the dropped item and the selection frame.
#include "BannerPatterns.hpp"
#include "Chunk.hpp"
#include "SignShape.hpp"
#include "TextureAtlasLayout.hpp"

// Described looking +z, in block units. A standing banner is taller than its cell; a wall
// banner hangs below it, against the wall behind (z = 0).
inline int bannerLocalBoxes(bool wall, BlockBox (&out)[3]) {
    const float u = 1.0f / 16.0f;
    if (wall) {
        out[0] = {1.33f * u, 13 * u, 0.0f, 14.67f * u, 14.33f * u, 1.33f * u};      // bar
        out[1] = {1.33f * u, -12.33f * u, 1.34f * u, 14.67f * u, 14.33f * u, 2 * u}; // cloth
        return 2;
    }
    out[0] = {7.33f * u, 0.0f, 7.33f * u, 8.67f * u, 28 * u, 8.67f * u};              // pole
    out[1] = {1.33f * u, 28 * u, 7.33f * u, 14.67f * u, 29.33f * u, 8.67f * u};       // bar
    out[2] = {1.33f * u, 2.67f * u, 8.68f * u, 14.67f * u, 29.33f * u, 9.34f * u};    // cloth
    return 3;
}

// emit(x, y, z, u, v, face, sway): triangles of the banner, x/y/z inside the cell.
// sway is 0 for wood and grows from the top of the cloth (0) to its bottom (1).
template <typename Emit>
inline void emitBannerModel(Block block, const Emit& emit,
                            const std::vector<BannerLayer>& layers = {}) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    BlockBox boxes[3];
    const int count = bannerLocalBoxes(isWallBanner(block), boxes);
    const AtlasUvRect wood =
        TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::BirchPlanks));
    const AtlasUvRect cloth = TextureAtlasLayout::blockTileUv(
        static_cast<int>(TextureTile::WhiteWoolTexture) + bannerColor(block));
    const auto box = [&](const BlockBox& b, const AtlasUvRect& uv, bool cloth_) {
        for (int face = 0; face < 6; ++face) {
            for (int corner : order) {
                const float* c = offsets[face][corner];
                const float tu = face == 0   ? c[2]
                                 : face == 1 ? 1.0f - c[2]
                                 : face == 4 ? 1.0f - c[0]
                                             : c[0];
                const float tv = face == 2 ? 1.0f - c[2] : face == 3 ? c[2] : c[1];
                float x = 0.0f, z = 0.0f;
                signRotatePoint(bannerRotation(block), c[0] > 0.5f ? b.maxX : b.minX,
                                c[2] > 0.5f ? b.maxZ : b.minZ, x, z);
                const float y = c[1] > 0.5f ? b.maxY : b.minY;
                const BlockBox& whole = boxes[count - 1];
                const float sway =
                    cloth_ ? (whole.maxY - y) / (whole.maxY - whole.minY) : 0.0f;
                emit(x, y, z, uv.u0 + (uv.u1 - uv.u0) * tu,
                     uv.vBottom + (uv.vTop - uv.vBottom) * tv, face, sway);
            }
        }
    };
    for (int i = 0; i < count; ++i)
        box(boxes[i], i == count - 1 ? cloth : wood, i == count - 1);
    // the patterns: thin slabs a hair thicker than the cloth, each layer over the one before
    const BlockBox& c = boxes[count - 1];
    const float w = c.maxX - c.minX, h = c.maxY - c.minY;
    for (std::size_t i = 0; i < layers.size(); ++i) {
        const float e = 0.0015f * static_cast<float>(i + 1);
        const AtlasUvRect dye = TextureAtlasLayout::blockTileUv(
            static_cast<int>(TextureTile::WhiteWoolTexture) + layers[i].color);
        for (const BannerRect& r : bannerPatternRects(layers[i].pattern)) {
            // the matching part of the wool tile, so the cloth grain stays the same size
            AtlasUvRect part = dye;
            part.u0 = dye.u0 + (dye.u1 - dye.u0) * r.x0;
            part.u1 = dye.u0 + (dye.u1 - dye.u0) * r.x1;
            part.vBottom = dye.vBottom + (dye.vTop - dye.vBottom) * r.y0;
            part.vTop = dye.vBottom + (dye.vTop - dye.vBottom) * r.y1;
            box({c.minX + w * r.x0, c.minY + h * r.y0, c.minZ - e, c.minX + w * r.x1,
                 c.minY + h * r.y1, c.maxZ + e},
                part, true);
        }
    }
}

// The layers painted on a banner item.
inline std::vector<BannerLayer> bannerItemLayers(Block item) {
    return isBannerDesign(item)
               ? BannerPatterns::instance().designLayers(bannerDesignIndex(item))
               : std::vector<BannerLayer>{};
}

// Selection frame: one box around the part that is inside (or near) the cell.
inline int bannerSelectBoxes(Block block, BlockBox* out) {
    const bool wall = isWallBanner(block);
    BlockBox local = wall ? BlockBox{0.08f, 0.0f, 0.0f, 0.92f, 0.9f, 0.13f}
                          : BlockBox{0.25f, 0.0f, 0.25f, 0.75f, 1.0f, 0.75f};
    float x0 = 0.0f, z0 = 0.0f, x1 = 0.0f, z1 = 0.0f;
    signRotatePoint(bannerRotation(block), local.minX, local.minZ, x0, z0);
    signRotatePoint(bannerRotation(block), local.maxX, local.maxZ, x1, z1);
    if (wall)
        out[0] = {std::fmin(x0, x1), local.minY, std::fmin(z0, z1),
                  std::fmax(x0, x1), local.maxY, std::fmax(z0, z1)};
    else
        out[0] = local;
    return 1;
}
