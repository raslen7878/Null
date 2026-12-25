#include "BitmapFont.hpp"

#include <algorithm>

namespace end_dim {
namespace {

constexpr float SpaceWidth = 4.0f;   // a blank glyph (the space) is this wide

}

bool BitmapFont::build(const std::vector<unsigned char>& rgba, int width, int height) {
    cell = 0;
    if (width <= 0 || height <= 0 || width % 16 != 0 || height % 16 != 0 || width != height
        || rgba.size() < static_cast<std::size_t>(width) * static_cast<std::size_t>(height) * 4U) {
        return false;
    }
    cell = width / 16;
    sheetWidth = width;
    sheetHeight = height;
    const float unit = static_cast<float>(cell) / 8.0f;   // picture pixels per font unit
    for (int code = 0; code < 256; ++code) {
        const int originX = (code % 16) * cell;
        const int originY = (code / 16) * cell;
        int rightmost = -1;
        for (int y = 0; y < cell; ++y) {
            for (int x = cell - 1; x > rightmost; --x) {
                const std::size_t index = (static_cast<std::size_t>(originY + y)
                                           * static_cast<std::size_t>(width)
                                           + static_cast<std::size_t>(originX + x)) * 4U;
                if (rgba[index + 3] > 0) {
                    rightmost = x;
                    break;
                }
            }
        }
        const std::size_t slot = static_cast<std::size_t>(code);
        if (rightmost < 0) {
            advances[slot] = SpaceWidth;
            inkWidths[slot] = 0.0f;
        } else {
            inkWidths[slot] = static_cast<float>(rightmost + 1) / unit;
            advances[slot] = inkWidths[slot] + 1.0f;
        }
    }
    return true;
}

float BitmapFont::advance(unsigned char character) const {
    return advances[character];
}

float BitmapFont::textWidth(const std::string& text) const {
    float total = 0.0f;
    for (unsigned char character : text) total += advances[character];
    // The last character has no gap after it.
    return text.empty() ? 0.0f : total - 1.0f;
}

void BitmapFont::appendText(std::vector<SkinVertex>& out, const std::string& text, float x,
                            float y, float pixelScale, int screenWidth, int screenHeight,
                            float r, float g, float b) const {
    if (cell <= 0 || screenWidth <= 0 || screenHeight <= 0) return;
    const float unit = static_cast<float>(cell) / 8.0f;
    const auto clipX = [screenWidth](float pixels) {
        return pixels * 2.0f / static_cast<float>(screenWidth) - 1.0f;
    };
    const auto clipY = [screenHeight](float pixels) {
        return 1.0f - pixels * 2.0f / static_cast<float>(screenHeight);
    };
    float cursor = x;
    for (unsigned char character : text) {
        const std::size_t slot = character;
        if (inkWidths[slot] > 0.0f) {
            const float left = clipX(cursor);
            const float right = clipX(cursor + inkWidths[slot] * pixelScale);
            const float top = clipY(y);
            const float bottom = clipY(y + 8.0f * pixelScale);
            const float u0 = static_cast<float>((character % 16) * cell) / static_cast<float>(sheetWidth);
            const float v0 = static_cast<float>((character / 16) * cell) / static_cast<float>(sheetHeight);
            const float u1 = u0 + inkWidths[slot] * unit / static_cast<float>(sheetWidth);
            const float v1 = v0 + static_cast<float>(cell) / static_cast<float>(sheetHeight);
            const float xs[4] = {left, right, right, left};
            const float ys[4] = {bottom, bottom, top, top};
            const float us[4] = {u0, u1, u1, u0};
            const float vs[4] = {v1, v1, v0, v0};
            for (int index : {0, 1, 2, 0, 2, 3}) {
                out.push_back({xs[index], ys[index], 0.0f, us[index], vs[index], r, g, b});
            }
        }
        cursor += advances[slot] * pixelScale;
    }
}

}
