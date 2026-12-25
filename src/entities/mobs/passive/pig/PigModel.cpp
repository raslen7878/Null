#include "entities/mobs/passive/pig/PigModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(PigModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyModels;
constexpr float PixelScale = 0.9375f / 16.0f;

std::vector<ModelPart> pigParts(bool baby = false) {
    std::vector<ModelPart> parts(PigModel::PartCount);
    parts[PigModel::Head] = {{0.0f, 12.0f, 6.0f}, {-4.0f, -4.0f, 0.0f}, {4.0f, 4.0f, 8.0f}, 0, 0};
    parts[PigModel::Snout] = {
        {0.0f, 12.0f, 6.0f}, {-2.0f, -3.0f, 8.0f}, {2.0f, 0.0f, 9.0f}, 16, 16};
    parts[PigModel::Body] = {
        {0.0f, 13.0f, -2.0f}, {-5.0f, -6.0f, -1.0f}, {5.0f, 10.0f, 7.0f}, 28, 8};
    parts[PigModel::RightHindLeg] = {
        {-3.0f, 6.0f, -7.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[PigModel::LeftHindLeg] = {
        {3.0f, 6.0f, -7.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[PigModel::RightFrontLeg] = {
        {-3.0f, 6.0f, 5.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[PigModel::LeftFrontLeg] = {
        {3.0f, 6.0f, 5.0f}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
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

namespace PigModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{
        {"assets/textures/entity/pig/pig_temperate.png", "assets/textures/entity/pig/pig_warm.png",
         "assets/textures/entity/pig/pig_cold.png"}};
    constexpr std::array<const char*, VariantCount> BabySkinPaths{
        {"assets/textures/entity/pig/pig_temperate_baby.png",
         "assets/textures/entity/pig/pig_warm_baby.png",
         "assets/textures/entity/pig/pig_cold_baby.png"}};
    bool allLoaded = true;
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], pigParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load pig skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
            allLoaded = false;
        }
        babyModels[i] = std::make_unique<SkinModel>(BabySkinPaths[i], pigParts(true), PixelScale);
        if (!babyModels[i]->isValid()) {
            std::cerr << "Could not load baby pig skin '" << BabySkinPaths[i] << "'\n";
            babyModels[i].reset();
        }
    }
    return allLoaded;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
    for (auto& model : babyModels)
        model.reset();
}

const SkinModel* get(Variant variant, bool baby) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (baby && index < babyModels.size() && babyModels[index] != nullptr) {
        return babyModels[index].get();
    }
    if (index < models.size() && models[index] != nullptr)
        return models[index].get();
    return models[static_cast<std::size_t>(Variant::Temperate)].get();
}

Variant variantForBiome(BiomeType biome) {
    switch (biome) {
    case BiomeType::Jungle:
    case BiomeType::SparseJungle:
    case BiomeType::Savanna:
    case BiomeType::Badlands:
        return Variant::Warm;
    case BiomeType::Mountains:
    case BiomeType::SnowyPlains:
    case BiomeType::Taiga:
    case BiomeType::SnowyTaiga:
    case BiomeType::OldGrowthTaiga:
    case BiomeType::OldGrowthPineTaiga:
    case BiomeType::OldGrowthBirchForest:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
    case BiomeType::FrozenPeaks:
    case BiomeType::JaggedPeaks:
    case BiomeType::FrozenRiver:
    case BiomeType::FrozenOcean:
    case BiomeType::DeepFrozenOcean:
        return Variant::Cold;
    default:
        return Variant::Temperate;
    }
}

} // namespace PigModel
