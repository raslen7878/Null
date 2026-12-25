#include "entities/mobs/hostile/skeleton/SkeletonModel.hpp"

#include "TextureAtlas.hpp"

#include <cstddef>
#include <iostream>
#include <memory>
#include <vector>

// SKELETON_BOW + SKELETON_PULL + SKELETON_BOW_VOXEL
// The bow is built from one small cube per opaque pixel of the bow icon (like the dropped items),
// with the three drawing frames as three models of the same skeleton.
namespace {

constexpr float PixelScale = 0.9375f / 16.0f;   // same proportions as the zombie
constexpr float ArrowPixelScale = 1.0f / 12.0f; // the arrow box is 12 px long = 1 block
constexpr const char* SkinPath = "assets/textures/entity/skeleton/skeleton.png";
// REDSTONE_STRAY
constexpr const char* StraySkinPath = "assets/textures/entity/skeleton/stray.png";
constexpr const char* StrayOverlayPath = "assets/textures/entity/skeleton/stray_overlay.png";
constexpr const char* BowPath = "assets/textures/items/bow.png";
constexpr const char* PullPaths[3] = {"assets/textures/items/bow_pulling_0.png",
                                      "assets/textures/items/bow_pulling_1.png",
                                      "assets/textures/items/bow_pulling_2.png"};

// Where the bow sits in the right hand (from Minecraft's item transforms, SKELETON_BOW_MC) and how
// big one icon pixel is (Minecraft scales the held bow by 0.9).
constexpr float BowX = -4.0f;
constexpr float BowY = 14.5f;
constexpr float BowZ = 0.0f;
constexpr float BowPixel = 0.9f;
constexpr float VoxelGap = 0.05f; // inflate -0.05 on each side: cubes of exactly 0.9 px

// Every cube gets a 4 x 2 px area of the skin (the box layout of a 1 x 1 x 1 cube) filled with its
// colour. The skin is 64 x 64: the skeleton on top, the cubes from v = 34 down (the bow node uses u
// = 0, v = 32).
constexpr int VoxelFirstV = 34;
constexpr int VoxelsPerRow = 16;
constexpr int MaxVoxels = ((64 - VoxelFirstV) / 2) * VoxelsPerRow;

struct Voxel {
    int column{0};
    int row{0};
    unsigned char rgba[4]{0, 0, 0, 0};
};

std::unique_ptr<SkinModel> skeletonModel;
std::unique_ptr<SkinModel> pullModels[3];
std::unique_ptr<SkinModel> strayModel; // REDSTONE_STRAY
std::unique_ptr<SkinModel> strayPullModels[3];
std::unique_ptr<SkinModel> arrowModel;

// The opaque pixels of a 16 x 16 bow icon. False if the file cannot be read.
bool loadBowVoxels(const char* path, std::vector<Voxel>& out) {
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

std::vector<ModelPart> skeletonParts(const std::vector<Voxel>* voxels) {
    std::vector<ModelPart> parts(SkeletonModel::Bow);
    parts[SkeletonModel::Head] = {
        {0.0f, 24.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};
    parts[SkeletonModel::Body] = {
        {0.0f, 12.0f, 0.0f}, {-4.0f, 0.0f, -2.0f}, {4.0f, 12.0f, 2.0f}, 16, 16};
    parts[SkeletonModel::RightArm] = {
        {-5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 40, 16};
    parts[SkeletonModel::LeftArm] = {
        {5.0f, 22.0f, 0.0f}, {-1.0f, -10.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 40, 16};
    parts[SkeletonModel::RightLeg] = {
        {-2.0f, 12.0f, 0.0f}, {-1.0f, -12.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 16};
    parts[SkeletonModel::LeftLeg] = {
        {2.0f, 12.0f, 0.0f}, {-1.0f, -12.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 16};
    if (voxels == nullptr)
        return parts;

    // The bow node: nothing to see (zero size), it only carries the bow's rotation in the hand.
    ModelPart node = {{BowX, BowY, BowZ}, {-0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}, 0, 32};
    node.inflate = -0.5f;
    node.parent = SkeletonModel::RightArm;
    parts.push_back(node);
    // One cube per pixel. In the bow's own frame the icon's right is +Z and its up is +Y.
    for (std::size_t i = 0; i < voxels->size(); ++i) {
        const Voxel& voxel = (*voxels)[i];
        const int u = static_cast<int>(i % VoxelsPerRow) * 4;
        const int v = VoxelFirstV + static_cast<int>(i / VoxelsPerRow) * 2;
        ModelPart cube = {{BowX, BowY + BowPixel * (7.5f - static_cast<float>(voxel.row)),
                           BowZ + BowPixel * (static_cast<float>(voxel.column) - 7.5f)},
                          {-0.5f, -0.5f, -0.5f},
                          {0.5f, 0.5f, 0.5f},
                          u,
                          v};
        cube.inflate = -VoxelGap;
        cube.parent = SkeletonModel::Bow;
        parts.push_back(cube);
    }
    return parts;
}

std::vector<ModelPart> arrowParts() {
    std::vector<ModelPart> parts(1);
    // Centred on its pivot; the long side is +Z (the flight direction).
    parts[0] = {{0.0f, 0.0f, 0.0f}, {-0.5f, -0.5f, -6.0f}, {0.5f, 0.5f, 6.0f}, 0, 0};
    return parts;
}

// The skeleton skin on top, the colour of each cube below it. False if the skin cannot be read.
bool buildSkinWithVoxels(const std::vector<Voxel>& voxels, LoadedImage& out,
                         const char* skinPath = SkinPath, const char* overlayPath = nullptr) {
    LoadedImage skin;
    if (!loadPngRgba(skinPath, skin) || skin.width != 64 || skin.height != 32)
        return false;
    if (overlayPath != nullptr) { // REDSTONE_STRAY: paint the overlay (hood, clothes) onto the skin
        LoadedImage overlay;
        if (loadPngRgba(overlayPath, overlay) && overlay.width == 64 && overlay.height == 32) {
            for (std::size_t i = 0; i < static_cast<std::size_t>(64) * 32; ++i) {
                const float alpha = static_cast<float>(overlay.rgba[i * 4 + 3]) / 255.0f;
                if (alpha <= 0.0f)
                    continue;
                for (int c = 0; c < 3; ++c) {
                    skin.rgba[i * 4 + c] = static_cast<unsigned char>(
                        static_cast<float>(overlay.rgba[i * 4 + c]) * alpha +
                        static_cast<float>(skin.rgba[i * 4 + c]) * (1.0f - alpha) + 0.5f);
                }
                skin.rgba[i * 4 + 3] = 255;
            }
        }
    }
    out.width = 64;
    out.height = 64;
    out.rgba.assign(static_cast<std::size_t>(64) * 64 * 4, 0);
    for (std::size_t i = 0; i < static_cast<std::size_t>(64) * 32 * 4; ++i)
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

std::unique_ptr<SkinModel> makeVoxelModel(const char* bowPath, bool stray = false) {
    std::vector<Voxel> voxels;
    LoadedImage image;
    if (!loadBowVoxels(bowPath, voxels) ||
        !buildSkinWithVoxels(voxels, image, stray ? StraySkinPath : SkinPath,
                             stray ? StrayOverlayPath : nullptr))
        return nullptr; // REDSTONE_STRAY
    auto model = std::make_unique<SkinModel>(image, skeletonParts(&voxels), PixelScale);
    if (!model->isValid())
        return nullptr;
    return model;
}

} // namespace

namespace SkeletonModel {

bool initialize() {
    shutdown();
    skeletonModel = makeVoxelModel(BowPath);
    if (skeletonModel == nullptr) {
        std::cerr << "Skeleton bow texture unavailable: the skeleton has no bow in its hand\n";
        skeletonModel = std::make_unique<SkinModel>(SkinPath, skeletonParts(nullptr), PixelScale);
        if (!skeletonModel->isValid()) {
            std::cerr << "Could not load skeleton skin '" << SkinPath << "'\n";
            skeletonModel.reset();
        }
    } else {
        // The drawing frames; a missing file just keeps the plain bow.
        for (int frame = 0; frame < 3; ++frame)
            pullModels[frame] = makeVoxelModel(PullPaths[frame]);
    }
    // REDSTONE_STRAY: the stray; if its files are missing it simply stays a normal skeleton
    strayModel = makeVoxelModel(BowPath, true);
    if (strayModel != nullptr) {
        for (int frame = 0; frame < 3; ++frame)
            strayPullModels[frame] = makeVoxelModel(PullPaths[frame], true);
    }
    const char* arrowPath = "assets/textures/entity/arrow/arrow.png";
    arrowModel = std::make_unique<SkinModel>(arrowPath, arrowParts(), ArrowPixelScale);
    if (!arrowModel->isValid()) {
        std::cerr << "Could not load arrow skin '" << arrowPath << "'\n";
        arrowModel.reset();
    }
    return skeletonModel != nullptr;
}

void shutdown() {
    skeletonModel.reset();
    for (auto& model : pullModels)
        model.reset();
    strayModel.reset(); // REDSTONE_STRAY
    for (auto& model : strayPullModels)
        model.reset();
    arrowModel.reset();
}

const SkinModel* get(int bowFrame, bool stray) {
    if (stray && strayModel != nullptr) { // REDSTONE_STRAY
        if (bowFrame >= 1 && bowFrame <= 3 && strayPullModels[bowFrame - 1]) {
            return strayPullModels[bowFrame - 1].get();
        }
        return strayModel.get();
    }
    if (bowFrame >= 1 && bowFrame <= 3 && pullModels[bowFrame - 1])
        return pullModels[bowFrame - 1].get();
    return skeletonModel.get();
}
const SkinModel* getArrow() {
    return arrowModel.get();
}

} // namespace SkeletonModel
