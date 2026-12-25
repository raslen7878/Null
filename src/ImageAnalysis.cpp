#include "ImageAnalysis.hpp"

#include <algorithm>

namespace {

bool opaqueAt(const unsigned char* rgba, int width, int x, int y) {
    return rgba[(static_cast<std::size_t>(y) * static_cast<std::size_t>(width) +
                 static_cast<std::size_t>(x)) *
                    4 +
                3] > 0;
}

} // namespace

bool computeGlyphAdvances(const unsigned char* rgba, int width, int height,
                          std::array<float, 256>& advance) {
    if (rgba == nullptr || width <= 0 || width != height || width % 16 != 0)
        return false;
    const int cell = width / 16;
    const float unit = 8.0f / static_cast<float>(cell);
    advance.fill(0.0f);
    for (int code = 0; code < 256; ++code) {
        const int originX = (code % 16) * cell;
        const int originY = (code / 16) * cell;
        int rightmost = -1;
        for (int column = cell - 1; column >= 0 && rightmost < 0; --column) {
            for (int row = 0; row < cell; ++row) {
                if (opaqueAt(rgba, width, originX + column, originY + row)) {
                    rightmost = column;
                    break;
                }
            }
        }
        if (code == ' ')
            advance[static_cast<std::size_t>(code)] = 4.0f;
        else if (rightmost >= 0) {
            advance[static_cast<std::size_t>(code)] =
                static_cast<float>(rightmost + 1) * unit + 1.0f;
        }
    }
    return true;
}

bool findOpaqueOrigin(const unsigned char* rgba, int width, int height, PixelOrigin& origin) {
    if (rgba == nullptr || width <= 0 || height <= 0)
        return false;
    int minX = width;
    int minY = height;
    for (int y = 0; y < height; ++y) {
        for (int x = 0; x < width; ++x) {
            if (!opaqueAt(rgba, width, x, y))
                continue;
            minX = std::min(minX, x);
            minY = std::min(minY, y);
        }
    }
    if (minX == width)
        return false;
    origin = {minX, minY};
    return true;
}

float opaqueFraction(const unsigned char* rgba, int width, int height, int x, int y, int rectWidth,
                     int rectHeight) {
    if (rgba == nullptr || rectWidth <= 0 || rectHeight <= 0 || x < 0 || y < 0 ||
        x + rectWidth > width || y + rectHeight > height) {
        return 0.0f;
    }
    int opaque = 0;
    for (int row = y; row < y + rectHeight; ++row) {
        for (int column = x; column < x + rectWidth; ++column) {
            if (opaqueAt(rgba, width, column, row))
                ++opaque;
        }
    }
    return static_cast<float>(opaque) / static_cast<float>(rectWidth * rectHeight);
}
