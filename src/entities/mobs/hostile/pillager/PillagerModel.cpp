#include "entities/mobs/hostile/pillager/PillagerModel.hpp"

#include "TextureAtlas.hpp"

#include <array>
#include <cstddef>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 0.9375f / 16.0f; // same as ZombieModel / VillagerModel
constexpr const char* SkinPath = "assets/textures/entity/illager/pillager.png";
constexpr const char* CrossbowPaths[PillagerModel::CrossbowFrameCount] = {
    "assets/textures/items/crossbow_standby.png", "assets/textures/items/crossbow_pulling_0.png",
    "assets/textures/items/crossbow_pulling_1.png", "assets/textures/items/crossbow_pulling_2.png",
    "assets/textures/items/crossbow_arrow.png"};

// Where the middle of the crossbow sits between the two hands (skin pixels, Y up, +Z forward),
// and how big one icon pixel is (Minecraft shows a held item at 0.9 of its size).
constexpr float CenterX = -1.3f;
constexpr float CenterY = 22.5f;
constexpr float CenterZ = 10.0f;
constexpr float CrossbowPixel = 0.9f;
constexpr float VoxelGap = 0.05f; // inflate -0.05 on each side: cubes of exactly 0.9 px

// Every cube gets a 4 x 2 px area of the skin (the box layout of a 1 x 1 x 1 cube) filled with
// its colour. The skin is made 64 x 128: the pillager on top, the cubes from v = 64 down.
constexpr int VoxelFirstV = 64;
constexpr int VoxelsPerRow = 16;
constexpr int MaxVoxels = ((128 - VoxelFirstV) / 2) * VoxelsPerRow;

struct Voxel {
    int column{0};
    int row{0};
    unsigned char rgba[4]{0, 0, 0, 0};
};

std::unique_ptr<SkinModel> plainModel; // no crossbow
std::unique_ptr<SkinModel> vindicatorModel;
std::unique_ptr<SkinModel> evokerModel;
std::array<std::unique_ptr<SkinModel>, PillagerModel::CrossbowFrameCount> crossbowModels;

// The opaque pixels of a 16 x 16 icon. False if the file cannot be read.
bool loadVoxels(const char* path, std::vector<Voxel>& out) {
    LoadedImage icon;
    if (!loadPngRgba(path, icon) || icon.width != 16 || icon.height != 16)
        return false;
    out.clear();
    for (int row = 0; row < 16; ++row) {
        for (int column = 0; column < 16; ++column) {
            const unsigned char* pixel =
                &icon.rgba[(static_cast<std::size_t>(row) * 16 + column) * 4];
            if (pixel[3] < 128)
                continue;
            if (static_cast<int>(out.size()) >= MaxVoxels)
                break;
            Voxel voxel;
            voxel.column = column;
            voxel.row = row;
            for (int c = 0; c < 4; ++c)
                voxel.rgba[c] = pixel[c];
            voxel.rgba[3] = 255;
            out.push_back(voxel);
        }
    }
    return !out.empty();
}

// Skin pixels, Y up, the model faces +Z (see ModelPart.hpp). Vanilla IllagerModel values
// (Y down, faces -Z) converted like VillagerModel: y' = -y, z' = -z.
std::vector<ModelPart> pillagerParts(const std::vector<Voxel>* voxels) {
    std::vector<ModelPart> parts(PillagerModel::PartCount);

    // Head  texOffs(0, 0)  8x10x8
    parts[PillagerModel::Head] = {
        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 10.0f, 4.0f}, 0, 0};

    // Nose  texOffs(24, 0)  2x4x2, child of the head (same as the villager)
    parts[PillagerModel::Nose] = {
        {0.0f, 26.0f, 0.0f}, {-1.0f, -3.0f, 4.0f}, {1.0f, 1.0f, 6.0f}, 24, 0, 0.0f, false, 1.0f,
        PillagerModel::Head};

    // Body  texOffs(16, 20)  8x12x6
    parts[PillagerModel::Body] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 16, 20};

    // Coat  texOffs(0, 38)  8x18x6, inflate 0.5: from the shoulders down to the knees
    parts[PillagerModel::Jacket] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, -6.0f, -3.0f}, {4.0f, 12.0f, 3.0f}, 0, 38, 0.5f};

    // Arms  texOffs(40, 46)  4x12x4 (vanilla mirrors the UV of the left one)
    parts[PillagerModel::RightArm] = {
        {-5.0f, 22.0f, 0.0f}, {-3.0f, -10.0f, -2.0f}, {1.0f, 2.0f, 2.0f}, 40, 46};
    parts[PillagerModel::LeftArm] = {
        {5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -2.0f}, {3.0f, 2.0f, 2.0f}, 40, 46};

    // Legs  texOffs(0, 22)  4x12x4
    parts[PillagerModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};
    parts[PillagerModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 22};

    // The two crossbow nodes: zero size (inflate -0.5 on a 1 px box); they only carry rotations.
    parts[PillagerModel::CrossbowAim] = {
        {0.0f, 22.0f, 0.0f}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0, -0.5f};
    parts[PillagerModel::CrossbowTurn] = {
        {CenterX, CenterY, CenterZ}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0, -0.5f,
        false, 1.0f, PillagerModel::CrossbowAim};
    if (voxels == nullptr)
        return parts;

    // One cube per pixel, laid out like the icon seen from above (the icon's right is the
    // model's right = -X, its up is forward = +Z), centred on the middle of the pixels.
    float centreU = 0.0f;
    float centreV = 0.0f;
    for (const Voxel& voxel : *voxels) {
        centreU += static_cast<float>(voxel.column) - 7.5f;
        centreV += 7.5f - static_cast<float>(voxel.row);
    }
    centreU /= static_cast<float>(voxels->size());
    centreV /= static_cast<float>(voxels->size());
    for (std::size_t i = 0; i < voxels->size(); ++i) {
        const Voxel& voxel = (*voxels)[i];
        const float u = static_cast<float>(voxel.column) - 7.5f - centreU;
        const float v = 7.5f - static_cast<float>(voxel.row) - centreV;
        const int skinU = static_cast<int>(i % VoxelsPerRow) * 4;
        const int skinV = VoxelFirstV + static_cast<int>(i / VoxelsPerRow) * 2;
        ModelPart cube = {{CenterX - u * CrossbowPixel, CenterY, CenterZ + v * CrossbowPixel},
                          {-0.5f, -0.5f, -0.5f},
                          {0.5f, 0.5f, 0.5f},
                          skinU,
                          skinV};
        cube.inflate = -VoxelGap;
        cube.parent = PillagerModel::CrossbowTurn;
        parts.push_back(cube);
    }
    return parts;
}

// The pillager skin on top (64 x 64), the colour of each cube below it (64 x 128).
bool buildSkinWithVoxels(const std::vector<Voxel>& voxels, LoadedImage& out,
                         const char* skinPath = SkinPath) {
    LoadedImage skin;
    if (!loadPngRgba(skinPath, skin) || skin.width != 64 || skin.height != 64)
        return false;
    out.width = 64;
    out.height = 128;
    out.rgba.assign(static_cast<std::size_t>(64) * 128 * 4, 0);
    for (std::size_t i = 0; i < static_cast<std::size_t>(64) * 64 * 4; ++i)
        out.rgba[i] = skin.rgba[i];
    for (std::size_t i = 0; i < voxels.size(); ++i) {
        const int u = static_cast<int>(i % VoxelsPerRow) * 4;
        const int v = VoxelFirstV + static_cast<int>(i / VoxelsPerRow) * 2;
        for (int y = 0; y < 2; ++y) {
            for (int x = 0; x < 4; ++x) {
                unsigned char* target =
                    &out.rgba[(static_cast<std::size_t>(v + y) * 64 + (u + x)) * 4];
                for (int c = 0; c < 4; ++c)
                    target[c] = voxels[i].rgba[c];
            }
        }
    }
    return true;
}

std::unique_ptr<SkinModel> makeCrossbowModel(const char* iconPath) {
    std::vector<Voxel> voxels;
    LoadedImage image;
    if (!loadVoxels(iconPath, voxels) || !buildSkinWithVoxels(voxels, image))
        return nullptr;
    auto model = std::make_unique<SkinModel>(image, pillagerParts(&voxels), PixelScale);
    if (!model->isValid())
        return nullptr;
    return model;
}

// RAID: the same body, plus the axe icon standing in the right hand.
std::unique_ptr<SkinModel> makeVindicatorModel() {
    constexpr const char* skinPath = "assets/textures/entity/illager/vindicator.png";
    std::vector<Voxel> voxels;
    LoadedImage image;
    if (!loadVoxels("assets/textures/items/iron_axe.png", voxels))
        voxels.clear();
    if (!buildSkinWithVoxels(voxels, image, skinPath))
        return nullptr;
    std::vector<ModelPart> parts = pillagerParts(nullptr);
    // AXE_POSE: the unused CrossbowTurn node becomes the grip in the right hand. It is
    // pitched 45 degrees (drawVindicator), so the icon's diagonal handle points forward.
    parts[PillagerModel::CrossbowTurn] = {
        {-6.0f, 13.0f, 0.0f}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 0, -0.5f,
        false, 1.0f, PillagerModel::RightArm};
    for (std::size_t i = 0; i < voxels.size(); ++i) {
        // the handle's end (near the icon's bottom left) sits in the hand
        const float forward = static_cast<float>(voxels[i].column) - 4.0f;
        const float up = 11.0f - static_cast<float>(voxels[i].row);
        // mirrored along the handle (forward and up swapped): the blade leads the chop
        ModelPart cube = {{-6.0f, 13.0f + forward * CrossbowPixel, up * CrossbowPixel},
                          {-0.5f, -0.5f, -0.5f},
                          {0.5f, 0.5f, 0.5f},
                          static_cast<int>(i % VoxelsPerRow) * 4,
                          VoxelFirstV + static_cast<int>(i / VoxelsPerRow) * 2};
        cube.inflate = -VoxelGap;
        cube.parent = PillagerModel::CrossbowTurn;
        parts.push_back(cube);
    }
    auto model = std::make_unique<SkinModel>(image, parts, PixelScale);
    if (!model->isValid())
        return nullptr;
    return model;
}

} // namespace

namespace PillagerModel {

bool initialize() {
    shutdown();
    plainModel = std::make_unique<SkinModel>(SkinPath, pillagerParts(nullptr), PixelScale);
    if (!plainModel->isValid()) {
        std::cerr << "Could not load pillager skin '" << SkinPath << "'\n";
        plainModel.reset();
        return false;
    }
    for (int frame = 0; frame < CrossbowFrameCount; ++frame) {
        crossbowModels[static_cast<std::size_t>(frame)] = makeCrossbowModel(CrossbowPaths[frame]);
        if (crossbowModels[static_cast<std::size_t>(frame)] == nullptr) {
            std::cerr << "Pillager crossbow icon unavailable: '" << CrossbowPaths[frame]
                      << "' (the pillager has no crossbow in that state)\n";
        }
    }
    evokerModel = std::make_unique<SkinModel>("assets/textures/entity/illager/evoker.png",
                                              pillagerParts(nullptr), PixelScale);
    if (!evokerModel->isValid())
        evokerModel.reset();
    vindicatorModel = makeVindicatorModel();
    if (vindicatorModel == nullptr)
        std::cerr << "Vindicator skin unavailable (it looks like a pillager)\n";
    return true;
}

void shutdown() {
    vindicatorModel.reset();
    evokerModel.reset();
    plainModel.reset();
    for (auto& model : crossbowModels)
        model.reset();
}

const SkinModel* get(int crossbowFrame) {
    if (crossbowFrame >= 0 && crossbowFrame < CrossbowFrameCount) {
        const SkinModel* model = crossbowModels[static_cast<std::size_t>(crossbowFrame)].get();
        if (model != nullptr)
            return model;
    }
    return plainModel.get();
}

const SkinModel* getEvoker() {
    return evokerModel ? evokerModel.get() : plainModel.get();
}

const SkinModel* getVindicator() {
    return vindicatorModel ? vindicatorModel.get() : plainModel.get();
}

} // namespace PillagerModel
