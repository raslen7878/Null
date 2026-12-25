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

inline constexpr int BannerPatternCount = 11;
inline constexpr std::size_t BannerMaxLayers = 6;
inline constexpr const char* BannerPatternNames[BannerPatternCount] = {
    "Top stripe", "Bottom stripe", "Left stripe",  "Right stripe",    "Vertical stripe",
    "Middle bar", "Cross",         "Border",       "Top half",        "Bottom half",
    "Top left square"};

struct BannerRect {
    float x0, y0, x1, y1; // fractions of the cloth; y from the bottom
};

inline std::vector<BannerRect> bannerPatternRects(int pattern) {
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
    default: return {{0, 0.67f, 0.5f, 1}};
    }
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
