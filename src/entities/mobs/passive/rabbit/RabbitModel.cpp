#include "entities/mobs/passive/rabbit/RabbitModel.hpp"

#include <algorithm>
#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(RabbitModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyModels;
constexpr float PixelScale = 1.0f / 16.0f;

std::vector<ModelPart> makeParts(bool baby) {
    std::vector<ModelPart> parts(RabbitModel::PartCount);
    parts[RabbitModel::Body] = {
        {0.0f, 6.0f, -1.0f}, {-3.0f, -2.0f, -5.0f}, {3.0f, 3.0f, 5.0f}, 0, 0};
    parts[RabbitModel::Head] = {
        {0.0f, 10.0f, 5.0f}, {-2.0f, -2.0f, -1.0f}, {2.0f, 2.0f, 4.0f}, 0, 24};
    parts[RabbitModel::LeftEar] = {
        {-1.0f, 12.0f, 7.0f}, {-1.0f, 0.0f, -0.5f}, {1.0f, 5.0f, 0.5f}, 24, 24};
    parts[RabbitModel::RightEar] = {
        {1.0f, 12.0f, 7.0f}, {-1.0f, 0.0f, -0.5f}, {1.0f, 5.0f, 0.5f}, 36, 24};
    parts[RabbitModel::Tail] = {
        {0.0f, 5.0f, -6.0f}, {-1.0f, -1.0f, -1.0f}, {1.0f, 1.0f, 1.0f}, 48, 24};
    parts[RabbitModel::LeftHindLeg] = {
        {-2.0f, 4.0f, -4.0f}, {-1.0f, -4.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 0, 40};
    parts[RabbitModel::RightHindLeg] = {
        {2.0f, 4.0f, -4.0f}, {-1.0f, -4.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 12, 40};
    parts[RabbitModel::LeftFrontLeg] = {
        {-2.0f, 4.0f, 3.0f}, {-1.0f, -4.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 24, 40};
    parts[RabbitModel::RightFrontLeg] = {
        {2.0f, 4.0f, 3.0f}, {-1.0f, -4.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 36, 40};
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

namespace RabbitModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{
        {"assets/textures/entity/rabbit/rabbit_brown.png",
         "assets/textures/entity/rabbit/rabbit_white.png",
         "assets/textures/entity/rabbit/rabbit_black.png",
         "assets/textures/entity/rabbit/rabbit_white_splotched.png",
         "assets/textures/entity/rabbit/rabbit_gold.png",
         "assets/textures/entity/rabbit/rabbit_salt.png",
         "assets/textures/entity/rabbit/rabbit_toast.png",
         "assets/textures/entity/rabbit/rabbit_caerbannog.png"}};
    constexpr std::array<const char*, VariantCount> BabySkinPaths{
        {"assets/textures/entity/rabbit/rabbit_brown_baby.png",
         "assets/textures/entity/rabbit/rabbit_white_baby.png",
         "assets/textures/entity/rabbit/rabbit_black_baby.png",
         "assets/textures/entity/rabbit/rabbit_white_splotched_baby.png",
         "assets/textures/entity/rabbit/rabbit_gold_baby.png",
         "assets/textures/entity/rabbit/rabbit_salt_baby.png",
         "assets/textures/entity/rabbit/rabbit_toast_baby.png",
         "assets/textures/entity/rabbit/rabbit_caerbannog_baby.png"}};
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], makeParts(false), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load rabbit skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
        }
        babyModels[i] = std::make_unique<SkinModel>(BabySkinPaths[i], makeParts(true), PixelScale);
        if (!babyModels[i]->isValid()) {
            std::cerr << "Could not load baby rabbit skin '" << BabySkinPaths[i] << "'\n";
            babyModels[i].reset();
        }
    }
    return models[static_cast<std::size_t>(Variant::Brown)] != nullptr;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
    for (auto& model : babyModels)
        model.reset();
}

const SkinModel* get(Variant variant, bool baby) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index >= models.size())
        return models[static_cast<std::size_t>(Variant::Brown)].get();
    if (baby && babyModels[index] != nullptr)
        return babyModels[index].get();
    if (models[index] != nullptr)
        return models[index].get();
    return models[static_cast<std::size_t>(Variant::Brown)].get();
}

Variant variantForBiome(BiomeType biome, float roll) {
    // Java Edition's natural palette: deserts are gold, snowy biomes are
    // 80% white / 20% white-splotched, and other biomes are
    // 50% brown / 40% salt / 10% black.
    roll = std::clamp(roll, 0.0f, 0.999999f);
    switch (biome) {
    case BiomeType::Desert:
        return Variant::Gold;
    case BiomeType::SnowyPlains:
    case BiomeType::OldGrowthBirchForest:
    case BiomeType::IceSpikes:
    case BiomeType::Grove:
    case BiomeType::SnowySlopes:
        return roll < 0.80f ? Variant::White : Variant::WhiteSplotched;
    default:
        if (roll < 0.50f)
            return Variant::Brown;
        if (roll < 0.90f)
            return Variant::Salt;
        return Variant::Black;
    }
}

} // namespace RabbitModel
