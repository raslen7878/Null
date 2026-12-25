#include "entities/mobs/passive/chicken/ChickenModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(ChickenModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyModels;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's chicken model converted to this project's coordinates (y up, z forward).
// The body box is stored un-rotated (long axis on Y); Chicken::draw rotates Body by 90.
std::vector<ModelPart> chickenParts() {
    std::vector<ModelPart> parts(ChickenModel::PartCount);
    parts[ChickenModel::Head] = {
        {0.0f, 9.0f, 4.0f}, {-2.0f, 0.0f, -1.0f}, {2.0f, 6.0f, 2.0f}, 0, 0};
    parts[ChickenModel::Beak] = {
        {0.0f, 9.0f, 4.0f}, {-2.0f, 2.0f, 2.0f}, {2.0f, 4.0f, 4.0f}, 14, 0};
    parts[ChickenModel::Wattle] = {
        {0.0f, 9.0f, 4.0f}, {-1.0f, 0.0f, 1.0f}, {1.0f, 2.0f, 3.0f}, 14, 4};
    parts[ChickenModel::Body] = {
        {0.0f, 8.0f, 0.0f}, {-3.0f, -4.0f, -3.0f}, {3.0f, 4.0f, 3.0f}, 0, 9};
    parts[ChickenModel::RightLeg] = {
        {-2.0f, 5.0f, -1.0f}, {-1.0f, -5.0f, 0.0f}, {2.0f, 0.0f, 3.0f}, 26, 0};
    parts[ChickenModel::LeftLeg] = {
        {1.0f, 5.0f, -1.0f}, {-1.0f, -5.0f, 0.0f}, {2.0f, 0.0f, 3.0f}, 26, 0};
    parts[ChickenModel::RightWing] = {
        {-4.0f, 11.0f, 0.0f}, {0.0f, -4.0f, -3.0f}, {1.0f, 0.0f, 3.0f}, 24, 13};
    parts[ChickenModel::LeftWing] = {
        {4.0f, 11.0f, 0.0f}, {-1.0f, -4.0f, -3.0f}, {0.0f, 0.0f, 3.0f}, 24, 13};
    return parts;
}

// Baby chicken (skin 16x16, 6 pixels tall: legs 2 + cube 4). The skin holds
// a 4x4x4 cube at (0,0), the beak (2x1x1) at (10,8) and the legs (1x2x1) at (5,7).
std::vector<ModelPart> babyChickenParts() {
    std::vector<ModelPart> parts(ChickenModel::BabyPartCount);
    parts[ChickenModel::BabyBody] = {
        {0.0f, 4.0f, 0.0f}, {-2.0f, -2.0f, -2.0f}, {2.0f, 2.0f, 2.0f}, 0, 0};
    parts[ChickenModel::BabyBeak] = {
        {0.0f, 3.0f, 2.0f}, {-1.0f, 0.0f, 0.0f}, {1.0f, 1.0f, 1.0f}, 10, 8};
    parts[ChickenModel::BabyRightLeg] = {
        {-1.0f, 2.0f, 0.0f}, {-0.5f, -2.0f, -0.5f}, {0.5f, 0.0f, 0.5f}, 5, 7};
    parts[ChickenModel::BabyLeftLeg] = {
        {1.0f, 2.0f, 0.0f}, {-0.5f, -2.0f, -0.5f}, {0.5f, 0.0f, 0.5f}, 5, 7};
    return parts;
}

} // namespace

namespace ChickenModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{
        {"assets/textures/entity/chicken/chicken_temperate.png",
         "assets/textures/entity/chicken/chicken_warm.png",
         "assets/textures/entity/chicken/chicken_cold.png"}};
    constexpr std::array<const char*, VariantCount> BabySkinPaths{
        {"assets/textures/entity/chicken/chicken_temperate_baby.png",
         "assets/textures/entity/chicken/chicken_warm_baby.png",
         "assets/textures/entity/chicken/chicken_cold_baby.png"}};
    bool loaded = true;
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], chickenParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load chicken skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
            loaded = false;
        }
        babyModels[i] =
            std::make_unique<SkinModel>(BabySkinPaths[i], babyChickenParts(), PixelScale);
        if (!babyModels[i]->isValid()) {
            std::cerr << "Could not load baby chicken skin '" << BabySkinPaths[i] << "'\n";
            babyModels[i].reset();
        }
    }
    return loaded;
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
    case BiomeType::IceSpikes:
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

} // namespace ChickenModel
