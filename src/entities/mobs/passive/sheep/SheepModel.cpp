#include "entities/mobs/passive/sheep/SheepModel.hpp"

#include "TextureAtlas.hpp" // DYES: loadPngRgba / LoadedImage

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> skinModel;
std::unique_ptr<SkinModel> babySkinModel;
constexpr float PixelScale = 0.9375f / 16.0f;

// DYES: one model per dye color for each wool layer.
using TintedModels = std::array<std::unique_ptr<SkinModel>, DyeColorCount>;
TintedModels woolModels;
TintedModels babyWoolModels;
TintedModels undercoatModels;

// Loads a grayscale wool texture and builds a model per dye color by multiplying the
// texture by the dye color. White keeps the original pixels. All or nothing.
bool buildTinted(TintedModels& models, const char* path, const std::vector<ModelPart>& parts) {
    LoadedImage base;
    if (!loadPngRgba(path, base))
        return false;
    for (std::size_t index = 0; index < DyeColorCount; ++index) {
        LoadedImage image = base;
        if (index != static_cast<std::size_t>(DyeColor::White)) {
            const DyeRgb color = dyeColorRgb(static_cast<DyeColor>(index));
            for (std::size_t pixel = 0; pixel + 3 < image.rgba.size(); pixel += 4) {
                image.rgba[pixel] = static_cast<unsigned char>(image.rgba[pixel] * color.r + 0.5f);
                image.rgba[pixel + 1] =
                    static_cast<unsigned char>(image.rgba[pixel + 1] * color.g + 0.5f);
                image.rgba[pixel + 2] =
                    static_cast<unsigned char>(image.rgba[pixel + 2] * color.b + 0.5f);
            }
        }
        auto model = std::make_unique<SkinModel>(image, parts, PixelScale);
        if (!model->isValid()) {
            for (auto& built : models)
                built.reset();
            return false;
        }
        models[index] = std::move(model);
    }
    return true;
}

// The body is a 8x16x6 box rotated 90 degrees around X at draw time (see Sheep::draw),
// so its long side lies along the animal's length.
std::vector<ModelPart> makeParts(bool wool, bool baby = false, bool undercoat = false) {
    std::vector<ModelPart> parts(SheepModel::PartCount);
    // pivot (feet-relative px), box min/max (pivot-relative px), skin origin u,v, inflate
    if (!wool) {
        parts[SheepModel::Head] = {
            {0.0f, 18.0f, 8.0f}, {-3.0f, -2.0f, -2.0f}, {3.0f, 4.0f, 6.0f}, 0, 0};
        parts[SheepModel::Body] = {
            {0.0f, 19.0f, -2.0f}, {-4.0f, -6.0f, 1.0f}, {4.0f, 10.0f, 7.0f}, 28, 8};
        parts[SheepModel::RightHindLeg] = {
            {-3.0f, 12.0f, -7.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
        parts[SheepModel::LeftHindLeg] = {
            {3.0f, 12.0f, -7.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
        parts[SheepModel::RightFrontLeg] = {
            {-3.0f, 12.0f, 5.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
        parts[SheepModel::LeftFrontLeg] = {
            {3.0f, 12.0f, 5.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    } else {
        parts[SheepModel::Head] = {
            {0.0f, 18.0f, 8.0f}, {-3.0f, -2.0f, -2.0f}, {3.0f, 4.0f, 4.0f}, 0, 0, 0.6f};
        parts[SheepModel::Body] = {
            {0.0f, 19.0f, -2.0f}, {-4.0f, -6.0f, 1.0f}, {4.0f, 10.0f, 7.0f}, 28, 8, 1.75f};
        parts[SheepModel::RightHindLeg] = {
            {-3.0f, 12.0f, -7.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16, 0.5f};
        parts[SheepModel::LeftHindLeg] = {
            {3.0f, 12.0f, -7.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16, 0.5f};
        parts[SheepModel::RightFrontLeg] = {
            {-3.0f, 12.0f, 5.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16, 0.5f};
        parts[SheepModel::LeftFrontLeg] = {
            {3.0f, 12.0f, 5.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16, 0.5f};
    }
    if (undercoat) {
        parts[SheepModel::Head].inflate = 0.3f;
        parts[SheepModel::Body].inflate = 0.75f;
        parts[SheepModel::RightHindLeg].inflate = 0.2f;
        parts[SheepModel::LeftHindLeg].inflate = 0.2f;
        parts[SheepModel::RightFrontLeg].inflate = 0.2f;
        parts[SheepModel::LeftFrontLeg].inflate = 0.2f;
    }
    if (baby) {
        for (ModelPart& part : parts) {
            part.u /= 2;
            part.v /= 2;
            part.uvScale = 0.5f;
        }
    }
    return parts;
}

} // namespace

namespace SheepModel {

bool initialize() {
    skinModel = std::make_unique<SkinModel>("assets/textures/entity/sheep/sheep.png",
                                            makeParts(false), PixelScale);
    if (!skinModel->isValid()) {
        std::cerr << "Could not load the sheep skin\n";
        skinModel.reset();
        return false;
    }
    babySkinModel = std::make_unique<SkinModel>("assets/textures/entity/sheep/sheep_baby.png",
                                                makeParts(false, true), PixelScale);
    if (!babySkinModel->isValid()) {
        std::cerr << "Could not load the baby sheep skin\n";
        babySkinModel.reset();
    }
    // DYES: tinted copies of each wool layer, one per dye color.
    if (!buildTinted(woolModels, "assets/textures/entity/sheep/sheep_wool.png", makeParts(true))) {
        std::cerr << "Could not load the sheep wool; drawing the bare sheep\n";
    }
    if (!buildTinted(babyWoolModels, "assets/textures/entity/sheep/sheep_wool_baby.png",
                     makeParts(true, true))) {
        std::cerr << "Could not load the baby sheep wool\n";
    }
    if (!buildTinted(undercoatModels, "assets/textures/entity/sheep/sheep_wool_undercoat.png",
                     makeParts(true, false, true))) {
        std::cerr << "Could not load the sheep wool undercoat\n";
    }
    return true;
}

void shutdown() {
    skinModel.reset();
    babySkinModel.reset();
    for (auto& model : woolModels)
        model.reset(); // DYES
    for (auto& model : babyWoolModels)
        model.reset();
    for (auto& model : undercoatModels)
        model.reset();
}

const SkinModel* skin(bool baby) {
    return baby && babySkinModel != nullptr ? babySkinModel.get() : skinModel.get();
}

// DYES
namespace {
std::size_t colorIndex(DyeColor color) {
    const std::size_t index = static_cast<std::size_t>(color);
    return index < DyeColorCount ? index : 0;
}
} // namespace

const SkinModel* wool(bool baby, DyeColor color) {
    const std::size_t index = colorIndex(color);
    if (baby && babyWoolModels[index] != nullptr)
        return babyWoolModels[index].get();
    return woolModels[index].get();
}

const SkinModel* undercoat(DyeColor color) {
    return undercoatModels[colorIndex(color)].get();
}

} // namespace SheepModel
