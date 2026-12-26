#pragma once
// BANNER_PATTERNS: the layers of every placed banner, kept by position and saved in the world.
// The mesh threads read it, so every access is locked.
#include <array>
#include <filesystem>
#include <fstream>
#include <map>
#include <mutex>
#include <vector>

#include "Chunk.hpp"

struct BannerLayer {
    int pattern;
    int color; // same order as the wool blocks and the dyes
};

// Saved banners store these numbers: add new patterns at the end only.
inline constexpr int BannerPatternCount = 42;
inline constexpr std::size_t BannerMaxLayers = 6;
inline constexpr const char* BannerPatternNames[BannerPatternCount] = {
    "Top stripe",
    "Bottom stripe",
    "Left stripe",
    "Right stripe",
    "Vertical stripe",
    "Middle bar",
    "Cross",
    "Border",
    "Top half",
    "Bottom half",
    "Top left square",
    "Top right square",
    "Bottom left square",
    "Bottom right square",
    "Down right stripe",
    "Down left stripe",
    "Small stripes",
    "Saltire",
    "Left half",
    "Right half",
    "Left diagonal",
    "Right diagonal",
    "Upper left diagonal",
    "Upper right diagonal",
    "Bottom triangle",
    "Top triangle",
    "Bottom sawtooth",
    "Top sawtooth",
    "Circle",
    "Rhombus",
    "Curly border",
    "Bricks",
    "Gradient",
    "Gradient up",
    "Creeper", "Skull", "Flower", "Thing", "Globe", "Snout", "Flow", "Guster"};
// textures/entity/banner/<name>.png
inline constexpr const char* BannerPatternFiles[BannerPatternCount] = {
    "stripe_top",
    "stripe_bottom",
    "stripe_left",
    "stripe_right",
    "stripe_center",
    "stripe_middle",
    "straight_cross",
    "border",
    "half_horizontal",
    "half_horizontal_bottom",
    "square_top_left",
    "square_top_right",
    "square_bottom_left",
    "square_bottom_right",
    "stripe_downright",
    "stripe_downleft",
    "small_stripes",
    "cross",
    "half_vertical",
    "half_vertical_right",
    "diagonal_left",
    "diagonal_right",
    "diagonal_up_left",
    "diagonal_up_right",
    "triangle_bottom",
    "triangle_top",
    "triangles_bottom",
    "triangles_top",
    "circle",
    "rhombus",
    "curly_border",
    "bricks",
    "gradient",
    "gradient_up",
    "creeper", "skull", "flower", "mojang", "globe", "piglin", "flow", "guster"};

struct BannerRect {
    float x0, y0, x1, y1; // fractions of the cloth; y from the bottom
};

inline std::vector<BannerRect> bannerBuiltinRects(int pattern) {
    switch (pattern) {
    case 0: return {{0, 0.75f, 1, 1}};
    case 1: return {{0, 0, 1, 0.25f}};
    case 2: return {{0, 0, 0.33f, 1}};
    case 3: return {{0.67f, 0, 1, 1}};
    case 4: return {{0.35f, 0, 0.65f, 1}};
    case 5: return {{0, 0.42f, 1, 0.58f}};
    case 6: return {{0.38f, 0, 0.62f, 1}, {0, 0.44f, 1, 0.56f}};
    case 7: return {{0, 0, 0.12f, 1}, {0.88f, 0, 1, 1}, {0.12f, 0, 0.88f, 0.07f},
                    {0.12f, 0.93f, 0.88f, 1}};
    case 8: return {{0, 0.5f, 1, 1}};
    case 9: return {{0, 0, 1, 0.5f}};
    case 10: return {{0, 0.67f, 0.5f, 1}};
    default: return {}; // only known from its texture
    }
}

// The shapes in use. Filled with the simple ones; the game replaces them with the textures
// at start-up, before any chunk is meshed.
inline std::array<std::vector<BannerRect>, BannerPatternCount>& bannerShapes() {
    static std::array<std::vector<BannerRect>, BannerPatternCount> shapes = [] {
        std::array<std::vector<BannerRect>, BannerPatternCount> built;
        for (int i = 0; i < BannerPatternCount; ++i)
            built[static_cast<std::size_t>(i)] = bannerBuiltinRects(i);
        return built;
    }();
    return shapes;
}
inline const std::vector<BannerRect>& bannerPatternRects(int pattern) {
    return bannerShapes()[static_cast<std::size_t>(pattern)];
}

// The patterns that can be drawn (their texture was found, or they are simple ones).
inline std::vector<int> bannerAvailablePatterns() {
    std::vector<int> found;
    for (int i = 0; i < BannerPatternCount; ++i)
        if (!bannerPatternRects(i).empty())
            found.push_back(i);
    return found;
}

// Turns a 64x64 banner texture into rectangles. The front of the cloth is the 20x40 area at
// (1, 1). Half transparent pixels (the gradients) become a dot pattern.
inline void bannerSetShape(int pattern, const std::vector<unsigned char>& rgba, int width) {
    static constexpr int bayer[4][4] = {
        {0, 8, 2, 10}, {12, 4, 14, 6}, {3, 11, 1, 9}, {15, 7, 13, 5}};
    std::vector<BannerRect> rects;
    std::vector<std::array<int, 4>> open; // x0, x1, first row, last row (excluded)
    const auto close = [&](const std::array<int, 4>& r) {
        rects.push_back({r[0] / 20.0f, 1.0f - r[3] / 40.0f, r[1] / 20.0f, 1.0f - r[2] / 40.0f});
    };
    for (int row = 0; row <= 40; ++row) {
        std::vector<std::array<int, 4>> next;
        for (int x = 0; row < 40 && x < 20;) {
            const auto set = [&](int column) {
                const std::size_t at =
                    static_cast<std::size_t>(((row + 1) * width + column + 1) * 4 + 3);
                return rgba[at] * 16 > bayer[row % 4][column % 4] * 255 + 127;
            };
            if (!set(x)) {
                ++x;
                continue;
            }
            int end = x + 1;
            while (end < 20 && set(end))
                ++end;
            next.push_back({x, end, row, row + 1});
            x = end;
        }
        // equal runs of following rows grow into one rectangle
        for (const auto& above : open) {
            bool grown = false;
            for (auto& run : next) {
                if (run[0] == above[0] && run[1] == above[1]) {
                    run[2] = above[2];
                    grown = true;
                    break;
                }
            }
            if (!grown)
                close(above);
        }
        open = next;
    }
    bannerShapes()[static_cast<std::size_t>(pattern)] = rects;
}

class BannerPatterns {
  public:
    static BannerPatterns& instance() {
        static BannerPatterns patterns;
        return patterns;
    }

    void load(const std::filesystem::path& worldDirectory) {
        std::lock_guard<std::mutex> lock(mutex);
        file = worldDirectory / "banner_patterns.txt";
        banners.clear();
        std::ifstream in(file);
        int x, y, z;
        std::size_t count;
        while (in >> x >> y >> z >> count && count <= BannerMaxLayers) {
            std::vector<BannerLayer> layers;
            BannerLayer layer{};
            for (std::size_t i = 0; i < count && in >> layer.pattern >> layer.color; ++i)
                if (layer.pattern >= 0 && layer.pattern < BannerPatternCount &&
                    layer.color >= 0 && layer.color < 16)
                    layers.push_back(layer);
            banners[{x, y, z}] = layers;
        }
        designFile = worldDirectory / "banner_designs.txt";
        designs.clear();
        fresh.clear();
        bannerDesignColors.fill(0);
        std::ifstream saved(designFile);
        int color;
        while (designs.size() < bannerDesignColors.size() && saved >> color >> count &&
               count <= BannerMaxLayers) {
            Design design{color >= 0 && color < 16 ? color : 0, {}};
            BannerLayer layer{};
            for (std::size_t i = 0; i < count && saved >> layer.pattern >> layer.color; ++i)
                if (layer.pattern >= 0 && layer.pattern < BannerPatternCount &&
                    layer.color >= 0 && layer.color < 16)
                    design.layers.push_back(layer);
            bannerDesignColors[designs.size()] = static_cast<unsigned char>(design.color);
            designs.push_back(design);
        }
    }

    std::vector<BannerLayer> get(int x, int y, int z) {
        std::lock_guard<std::mutex> lock(mutex);
        const auto found = banners.find({x, y, z});
        return found == banners.end() ? std::vector<BannerLayer>{} : found->second;
    }

    void set(int x, int y, int z, const std::vector<BannerLayer>& layers) {
        std::lock_guard<std::mutex> lock(mutex);
        if (layers.empty())
            banners.erase({x, y, z});
        else
            banners[{x, y, z}] = layers;
        save();
    }

    // The design of an item: its index, made if new; -1 when all 256 are taken.
    int design(int color, const std::vector<BannerLayer>& layers) {
        std::lock_guard<std::mutex> lock(mutex);
        for (std::size_t i = 0; i < designs.size(); ++i)
            if (designs[i].color == color && same(designs[i].layers, layers))
                return static_cast<int>(i);
        if (designs.size() >= bannerDesignColors.size())
            return -1;
        bannerDesignColors[designs.size()] = static_cast<unsigned char>(color);
        designs.push_back({color, layers});
        const int index = static_cast<int>(designs.size()) - 1;
        fresh.push_back(index);
        saveDesigns();
        return index;
    }

    std::vector<BannerLayer> designLayers(int index) {
        std::lock_guard<std::mutex> lock(mutex);
        if (index < 0 || index >= static_cast<int>(designs.size()))
            return {};
        return designs[static_cast<std::size_t>(index)].layers;
    }

    // designs made since the last call: their item models must be rebuilt
    std::vector<int> takeFresh() {
        std::lock_guard<std::mutex> lock(mutex);
        std::vector<int> taken;
        taken.swap(fresh);
        return taken;
    }

    bool add(int x, int y, int z, BannerLayer layer) {
        std::lock_guard<std::mutex> lock(mutex);
        auto& layers = banners[{x, y, z}];
        if (layers.size() >= BannerMaxLayers)
            return false;
        layers.push_back(layer);
        save();
        return true;
    }

    void erase(int x, int y, int z) {
        std::lock_guard<std::mutex> lock(mutex);
        if (banners.erase({x, y, z}) != 0)
            save();
    }

  private:
    void save() const { // the caller holds the lock
        if (file.empty())
            return;
        std::ofstream out(file, std::ios::trunc);
        for (const auto& [at, layers] : banners) {
            out << at[0] << ' ' << at[1] << ' ' << at[2] << ' ' << layers.size();
            for (const BannerLayer& layer : layers)
                out << ' ' << layer.pattern << ' ' << layer.color;
            out << '\n';
        }
    }

    struct Design {
        int color;
        std::vector<BannerLayer> layers;
    };

    static bool same(const std::vector<BannerLayer>& a, const std::vector<BannerLayer>& b) {
        if (a.size() != b.size())
            return false;
        for (std::size_t i = 0; i < a.size(); ++i)
            if (a[i].pattern != b[i].pattern || a[i].color != b[i].color)
                return false;
        return true;
    }

    void saveDesigns() const { // the caller holds the lock
        if (designFile.empty())
            return;
        std::ofstream out(designFile, std::ios::trunc);
        for (const Design& design : designs) {
            out << design.color << ' ' << design.layers.size();
            for (const BannerLayer& layer : design.layers)
                out << ' ' << layer.pattern << ' ' << layer.color;
            out << '\n';
        }
    }

    std::mutex mutex;
    std::filesystem::path file;
    std::filesystem::path designFile;
    std::vector<Design> designs;
    std::vector<int> fresh;
    std::map<std::array<int, 3>, std::vector<BannerLayer>> banners;
};
