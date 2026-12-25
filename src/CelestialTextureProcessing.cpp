#include "CelestialTextureProcessing.hpp"

#include <algorithm>
#include <cstddef>
#include <deque>
#include <vector>

namespace {

constexpr unsigned char DarkBackgroundThreshold = 32;

bool isDarkBackgroundPixel(const LoadedImage& image, std::size_t pixel) {
    const std::size_t offset = pixel * 4;
    return std::max({image.rgba[offset], image.rgba[offset + 1], image.rgba[offset + 2]}) <=
           DarkBackgroundThreshold;
}

} // namespace

bool removeDarkBorderBackground(LoadedImage& image) {
    if (image.width <= 0 || image.height <= 0 ||
        image.rgba.size() != static_cast<std::size_t>(image.width) * image.height * 4) {
        return false;
    }
    for (std::size_t offset = 3; offset < image.rgba.size(); offset += 4) {
        if (image.rgba[offset] != 255)
            return false;
    }

    const auto pixelIndex = [&image](int x, int y) {
        return static_cast<std::size_t>(y) * image.width + x;
    };
    std::deque<std::size_t> pending;
    std::vector<unsigned char> visited(static_cast<std::size_t>(image.width) * image.height, 0);
    const auto enqueue = [&](int x, int y) {
        if (x < 0 || y < 0 || x >= image.width || y >= image.height)
            return;
        const std::size_t pixel = pixelIndex(x, y);
        if (visited[pixel] != 0 || !isDarkBackgroundPixel(image, pixel))
            return;
        visited[pixel] = 1;
        pending.push_back(pixel);
    };
    for (int x = 0; x < image.width; ++x) {
        enqueue(x, 0);
        enqueue(x, image.height - 1);
    }
    for (int y = 0; y < image.height; ++y) {
        enqueue(0, y);
        enqueue(image.width - 1, y);
    }

    while (!pending.empty()) {
        const std::size_t pixel = pending.front();
        pending.pop_front();
        const int x = static_cast<int>(pixel % static_cast<std::size_t>(image.width));
        const int y = static_cast<int>(pixel / static_cast<std::size_t>(image.width));
        enqueue(x - 1, y);
        enqueue(x + 1, y);
        enqueue(x, y - 1);
        enqueue(x, y + 1);
    }

    bool removed = false;
    for (std::size_t pixel = 0; pixel < visited.size(); ++pixel) {
        if (visited[pixel] == 0)
            continue;
        const std::size_t offset = pixel * 4;
        image.rgba[offset] = 0;
        image.rgba[offset + 1] = 0;
        image.rgba[offset + 2] = 0;
        image.rgba[offset + 3] = 0;
        removed = true;
    }
    return removed;
}
