#include "entities/mobs/hostile/witch/WitchModel.hpp"

#include "TextureAtlas.hpp"

#include <algorithm>
#include <array>
#include <cstddef>
#include <iostream>
#include <memory>
#include <vector>

// REDSTONE_WITCH, REDSTONE_WITCH_POTION, REDSTONE_WITCH_POTION_V2
namespace {

constexpr int PotionKinds = 4; // water breathing, fire resistance, healing, swiftness
std::unique_ptr<SkinModel> model;
std::array<std::unique_ptr<SkinModel>, PotionKinds> potionModels;
constexpr float PixelScale = 0.9375f / 16.0f; // same as the villager

// The potion in the hand: one small cube per opaque pixel of the potion icon (like the skeleton's
// bow). Every cube gets a 4 x 2 px area of the skin below the witch skin, filled with its colour.
constexpr const char* SkinPath = "assets/textures/entity/witch/witch.png";
constexpr const char* PotionPaths[PotionKinds] = {
    "assets/textures/items/water_breathing_potion.png",
    "assets/textures/items/fire_resistance_potion.png",
    "assets/textures/items/healing_potion.png",
    "assets/textures/items/speed_potion.png",
};
constexpr int SkinWidth = 64;
constexpr int SkinHeight = 128;
constexpr int VoxelsPerRow = 16;
constexpr int Layers = 2;      // cubes deep: the bottle has some thickness
constexpr int MaxVoxels = 768; // cubes in all (pixels x Layers)
// Where the bottle floats: just in front of the nose, like the vanilla witch holding it up.
constexpr float PotionX = 0.0f;       // a little to her right, like a hand holding it up
constexpr float PotionY = 18.5f;
constexpr float PotionZ = 7.5f;
constexpr float PotionPixel = 0.5f;   // skin pixels per icon pixel (the whole bottle is ~5 px)
constexpr float VoxelGap = 0.02f;

struct Voxel {
    int column{0};
    int row{0};
    unsigned char rgba[4]{0, 0, 0, 0};
};

// REDSTONE_WITCH_POTION_V3: the icon has many close shades (dither, outline). Cubes this small turn
// that into noise, so the colours are merged into a few flat ones (k-means, PaletteColors of them).
constexpr int PaletteColors = 8;
void simplifyColours(std::vector<Voxel>& voxels) {
    const int n = static_cast<int>(voxels.size());
    if (n <= PaletteColors)
        return;
    float centre[PaletteColors][3];
    float mean[3] = {0.0f, 0.0f, 0.0f};
    for (const Voxel& v : voxels)
        for (int c = 0; c < 3; ++c)
            mean[c] += static_cast<float>(v.rgba[c]) / static_cast<float>(n);
    const auto distance = [&](const Voxel& v, const float* p) {
        float sum = 0.0f;
        for (int c = 0; c < 3; ++c) {
            const float d = static_cast<float>(v.rgba[c]) - p[c];
            sum += d * d;
        }
        return sum;
    };
    // farthest-point start: deterministic and spreads the centres over the different colours
    for (int k = 0; k < PaletteColors; ++k) {
        int best = 0;
        float bestDistance = -1.0f;
        for (int i = 0; i < n; ++i) {
            float nearest = distance(voxels[i], mean);
            for (int j = 0; j < k; ++j)
                nearest = std::min(nearest, distance(voxels[i], centre[j]));
            if (k == 0)
                nearest = -nearest; // the first centre is the colour closest to the average
            if (nearest > bestDistance) {
                bestDistance = nearest;
                best = i;
            }
        }
        for (int c = 0; c < 3; ++c)
            centre[k][c] = static_cast<float>(voxels[best].rgba[c]);
    }
    std::vector<int> owner(static_cast<std::size_t>(n), 0);
    for (int pass = 0; pass < 12; ++pass) {
        float sum[PaletteColors][3] = {};
        int count[PaletteColors] = {};
        for (int i = 0; i < n; ++i) {
            int best = 0;
            float bestDistance = distance(voxels[i], centre[0]);
            for (int k = 1; k < PaletteColors; ++k) {
                const float d = distance(voxels[i], centre[k]);
                if (d < bestDistance) {
                    bestDistance = d;
                    best = k;
                }
            }
            owner[i] = best;
            ++count[best];
            for (int c = 0; c < 3; ++c)
                sum[best][c] += static_cast<float>(voxels[i].rgba[c]);
        }
        for (int k = 0; k < PaletteColors; ++k)
            if (count[k] > 0)
                for (int c = 0; c < 3; ++c)
                    centre[k][c] = sum[k][c] / static_cast<float>(count[k]);
    }
    for (int i = 0; i < n; ++i)
        for (int c = 0; c < 3; ++c)
            voxels[i].rgba[c] = static_cast<unsigned char>(centre[owner[i]][c] + 0.5f);
}

bool loadPotionVoxels(const char* path, std::vector<Voxel>& out) {
    LoadedImage icon;
    if (!loadPngRgba(path, icon) || icon.width != 16 || icon.height != 16)
        return false;
    out.clear();
    for (int row = 0; row < 16; ++row) {
        for (int column = 0; column < 16; ++column) {
            const unsigned char* pixel =
                &icon.rgba[(static_cast<std::size_t>(row) * 16 + column) * 4];
            if (pixel[3] < 128 || static_cast<int>(out.size()) >= MaxVoxels / Layers)
                continue;
            Voxel voxel;
            voxel.column = column;
            voxel.row = row;
            for (int c = 0; c < 3; ++c)
                voxel.rgba[c] = pixel[c];
            voxel.rgba[3] = 255;
            out.push_back(voxel);
        }
    }
    simplifyColours(out); // REDSTONE_WITCH_POTION_V3
    return !out.empty();
}

// Skin pixels, Y up, the model faces +Z. Vanilla values (Y down, faces -Z) were converted with
// y' = -y, z' = -z. Skin: 64 x 128 (assets/textures/entity/witch/witch.png).
std::vector<ModelPart> witchParts(const std::vector<Voxel>* voxels) {
    std::vector<ModelPart> parts(WitchModel::PartCount);

    parts[WitchModel::Head] = {{0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 10.0f, 4.0f}, 0, 0};
    // villager nose (texOffs 24,0), child of the head
    parts[WitchModel::Nose] = {{0.0f, 26.0f, 0.0f}, {-1.0f, -3.0f, 4.0f}, {1.0f, 1.0f, 6.0f},
                               24, 0, 0.0f, false, 1.0f, WitchModel::Head};
    // mole on the nose (texOffs 0,0, inflate -0.25)
    parts[WitchModel::Mole] = {{0.0f, 28.0f, 0.0f}, {0.0f, -4.0f, 5.75f}, {1.0f, -3.0f, 6.75f},
                               0, 0, -0.25f, false, 1.0f, WitchModel::Nose};

    // The hat: four stacked pieces, each a child of the one below (their static tilt is set in
    // Witch::draw). Pivots are the vanilla offsets added up and converted.
    parts[WitchModel::Hat] = {{-5.0f, 34.03125f, 5.0f}, {0.0f, -2.0f, -10.0f}, {10.0f, 0.0f, 0.0f},
                              0, 64, 0.0f, false, 1.0f, WitchModel::Head};
    parts[WitchModel::Hat2] = {{-3.25f, 38.03125f, 3.0f}, {0.0f, -4.0f, -7.0f}, {7.0f, 0.0f, 0.0f},
                               0, 76, 0.0f, false, 1.0f, WitchModel::Hat};
    parts[WitchModel::Hat3] = {{-1.5f, 42.03125f, 1.0f}, {0.0f, -4.0f, -4.0f}, {4.0f, 0.0f, 0.0f},
                               0, 87, 0.0f, false, 1.0f, WitchModel::Hat2};
    parts[WitchModel::Hat4] = {{0.25f, 44.03125f, -1.0f}, {0.0f, -2.0f, -1.0f}, {1.0f, 0.0f, 0.0f},
                               0, 95, 0.25f, false, 1.0f, WitchModel::Hat3};

    parts[WitchModel::Body] = {{0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 16, 20};
    parts[WitchModel::Jacket] = {{0.0f, 12.0f, 0.0f}, {-4.0f, -8.0f, -3.0f}, {4.0f, 12.0f, 3.0f},
                                 0, 38, 0.5f};
    parts[WitchModel::Arms] = {{0.0f, 21.0f, 1.0f}, {-4.0f, -6.0f, -2.0f}, {4.0f, -2.0f, 2.0f}, 40, 38};
    parts[WitchModel::RightArm] = {{0.0f, 21.0f, 1.0f}, {-8.0f, -6.0f, -2.0f}, {-4.0f, 2.0f, 2.0f}, 44, 22};
    parts[WitchModel::LeftArm] = {{0.0f, 21.0f, 1.0f}, {4.0f, -6.0f, -2.0f}, {8.0f, 2.0f, 2.0f}, 44, 22};
    parts[WitchModel::RightLeg] = {{-2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};
    parts[WitchModel::LeftLeg] = {{2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};

    if (voxels == nullptr)
        return parts;
    // The potion node follows the head; the cubes follow the node.
    ModelPart node = {{PotionX, PotionY, PotionZ}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0};
    node.inflate = -0.5f;
    node.parent = WitchModel::Head;
    const int nodeIndex = static_cast<int>(parts.size());
    parts.push_back(node);
    for (std::size_t i = 0; i < voxels->size() * Layers; ++i) {
        const Voxel& voxel = (*voxels)[i / Layers];
        const int layer = static_cast<int>(i % Layers);
        const int u = static_cast<int>(i % VoxelsPerRow) * 4;
        const int v = SkinHeight + static_cast<int>(i / VoxelsPerRow) * 2;
        ModelPart cube = {{PotionX + PotionPixel * (static_cast<float>(voxel.column) - 7.5f),
                           PotionY + PotionPixel * (7.5f - static_cast<float>(voxel.row)),
                           PotionZ + PotionPixel * static_cast<float>(layer - Layers / 2)},
                          {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, u, v};
        cube.inflate = -VoxelGap;
        cube.parent = nodeIndex;
        parts.push_back(cube);
    }
    return parts;
}

// The witch skin on top, the colour of each cube below it.
bool buildSkinWithVoxels(const std::vector<Voxel>& voxels, LoadedImage& out) {
    LoadedImage skin;
    if (!loadPngRgba(SkinPath, skin) || skin.width != SkinWidth || skin.height != SkinHeight)
        return false;
    const int cubes = static_cast<int>(voxels.size()) * Layers;
    const int rows = (cubes + VoxelsPerRow - 1) / VoxelsPerRow;
    out.width = SkinWidth;
    out.height = SkinHeight + rows * 2;
    out.rgba.assign(static_cast<std::size_t>(out.width) * out.height * 4, 0);
    for (std::size_t i = 0; i < static_cast<std::size_t>(SkinWidth) * SkinHeight * 4; ++i)
        out.rgba[i] = skin.rgba[i];
    for (std::size_t i = 0; i < voxels.size() * Layers; ++i) {
        const int u = static_cast<int>(i % VoxelsPerRow) * 4;
        const int v = SkinHeight + static_cast<int>(i / VoxelsPerRow) * 2;
        for (int y = 0; y < 2; ++y) {
            for (int x = 0; x < 4; ++x) {
                unsigned char* target =
                    &out.rgba[(static_cast<std::size_t>(v + y) * SkinWidth + (u + x)) * 4];
                for (int c = 0; c < 4; ++c)
                    target[c] = voxels[i / Layers].rgba[c];
            }
        }
    }
    return true;
}

std::unique_ptr<SkinModel> makePotionModel(const char* iconPath) {
    std::vector<Voxel> voxels;
    LoadedImage image;
    if (!loadPotionVoxels(iconPath, voxels) || !buildSkinWithVoxels(voxels, image))
        return nullptr;
    auto result = std::make_unique<SkinModel>(image, witchParts(&voxels), PixelScale);
    if (!result->isValid())
        return nullptr;
    return result;
}

} // namespace

namespace WitchModel {

bool initialize() {
    shutdown();
    model = std::make_unique<SkinModel>(std::string(SkinPath), witchParts(nullptr), PixelScale);
    if (!model || !model->isValid()) {
        std::cerr << "Could not create witch model from '" << SkinPath << "'\n";
        model.reset();
        return false;
    }
    for (int i = 0; i < PotionKinds; ++i)
        potionModels[i] = makePotionModel(PotionPaths[i]); // missing icon: no potion in hand
    return true;
}

void shutdown() {
    for (auto& potion : potionModels)
        potion.reset();
    model.reset();
}

// potion: 0 = nothing in hand, 1..4 = water breathing, fire resistance, healing, swiftness.
const SkinModel* get(int potion) {
    if (potion >= 1 && potion <= PotionKinds && potionModels[potion - 1])
        return potionModels[potion - 1].get();
    return model.get();
}

} // namespace WitchModel
