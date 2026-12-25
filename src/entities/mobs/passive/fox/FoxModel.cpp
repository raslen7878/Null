#include "entities/mobs/passive/fox/FoxModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(FoxModel::Variant::Count);
using ModelSet = std::array<std::array<std::unique_ptr<SkinModel>, 2>, VariantCount>;
ModelSet adultModels; // [variant][0 = awake, 1 = sleeping]
ModelSet babyModels;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's fox model (skin 48x32) converted to this project's coordinates
// (y up, z forward). The body and the tail are stored un-rotated (long axis on Y);
// Fox::draw rotates them by about 90 degrees.
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(FoxModel::PartCount);
    parts[FoxModel::Head] = {{-1.0f, 7.5f, 3.0f}, {-3.0f, -4.0f, -1.0f}, {5.0f, 2.0f, 5.0f}, 1, 5};
    parts[FoxModel::EarA] = {{-1.0f, 7.5f, 3.0f}, {-3.0f, 2.0f, 3.0f}, {-1.0f, 4.0f, 4.0f}, 8, 1};
    parts[FoxModel::EarB] = {{-1.0f, 7.5f, 3.0f}, {3.0f, 2.0f, 3.0f}, {5.0f, 4.0f, 4.0f}, 15, 1};
    parts[FoxModel::Nose] = {
        {-1.0f, 7.5f, 3.0f}, {-1.0f, -4.01f, 5.0f}, {3.0f, -2.01f, 8.0f}, 6, 18};
    parts[FoxModel::Body] = {
        {0.0f, 8.0f, 6.0f}, {-3.0f, -14.999f, -2.5f}, {3.0f, -3.999f, 3.5f}, 24, 15};
    parts[FoxModel::RightHindLeg] = {
        {-5.0f, 6.5f, -7.0f}, {2.0f, -6.5f, -1.0f}, {4.0f, -0.5f, 1.0f}, 13, 24};
    parts[FoxModel::LeftHindLeg] = {
        {-1.0f, 6.5f, -7.0f}, {2.0f, -6.5f, -1.0f}, {4.0f, -0.5f, 1.0f}, 4, 24};
    parts[FoxModel::RightFrontLeg] = {
        {-5.0f, 6.5f, 0.0f}, {2.0f, -6.5f, -1.0f}, {4.0f, -0.5f, 1.0f}, 13, 24};
    parts[FoxModel::LeftFrontLeg] = {
        {-1.0f, 6.5f, 0.0f}, {2.0f, -6.5f, -1.0f}, {4.0f, -0.5f, 1.0f}, 4, 24};
    parts[FoxModel::Tail] = {
        {-4.0f, 7.0f, -9.0f}, {2.0f, -9.0f, -4.0f}, {6.0f, 0.0f, 1.0f}, 30, 0, 0.001f};
    return parts;
}

// Baby fox (skin 32x32), read from fox_baby.png. Nothing is rotated: the body is
// 5 wide, 4 tall, 6 long; legs 2x2x2; head 6x5x5; tail 3x3x6; nose 2x2x2; ears 2x2x1.
// The ears and the nose share the head's pivot so they follow its tilt.
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(FoxModel::PartCount);
    parts[FoxModel::Head] = {{0.0f, 5.0f, 3.5f}, {-3.0f, -2.5f, -2.5f}, {3.0f, 2.5f, 2.5f}, 0, 0};
    parts[FoxModel::EarA] = {{0.0f, 5.0f, 3.5f}, {-3.0f, 2.5f, -1.0f}, {-1.0f, 4.5f, 0.0f}, 22, 8};
    parts[FoxModel::EarB] = {{0.0f, 5.0f, 3.5f}, {1.0f, 2.5f, -1.0f}, {3.0f, 4.5f, 0.0f}, 22, 11};
    parts[FoxModel::Nose] = {{0.0f, 5.0f, 3.5f}, {-1.0f, -2.0f, 2.5f}, {1.0f, 0.0f, 4.5f}, 18, 20};
    parts[FoxModel::Body] = {{0.0f, 4.0f, 0.0f}, {-2.5f, -2.0f, -3.0f}, {2.5f, 2.0f, 3.0f}, 0, 10};
    parts[FoxModel::RightHindLeg] = {
        {-1.5f, 2.0f, -2.0f}, {-1.0f, -2.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 22, 0};
    parts[FoxModel::LeftHindLeg] = {
        {1.5f, 2.0f, -2.0f}, {-1.0f, -2.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 22, 4};
    parts[FoxModel::RightFrontLeg] = {
        {-1.5f, 2.0f, 2.0f}, {-1.0f, -2.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 22, 0};
    parts[FoxModel::LeftFrontLeg] = {
        {1.5f, 2.0f, 2.0f}, {-1.0f, -2.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 22, 4};
    parts[FoxModel::Tail] = {{0.0f, 4.5f, -3.0f}, {-1.5f, -1.5f, -6.0f}, {1.5f, 1.5f, 0.0f}, 0, 20};
    return parts;
}

bool loadSet(ModelSet& set, const char* const (&paths)[VariantCount][2], bool baby,
             bool mandatory) {
    bool awakeLoaded = true;
    for (std::size_t v = 0; v < VariantCount; ++v) {
        for (std::size_t s = 0; s < 2; ++s) {
            set[v][s] = std::make_unique<SkinModel>(paths[v][s], baby ? babyParts() : adultParts(),
                                                    PixelScale);
            if (!set[v][s]->isValid()) {
                std::cerr << "Could not load " << (baby ? "baby " : "") << "fox skin '"
                          << paths[v][s] << "'\n";
                set[v][s].reset();
                if (s == 0)
                    awakeLoaded = false;
            }
        }
    }
    return mandatory ? awakeLoaded : true;
}

} // namespace

namespace FoxModel {

bool initialize() {
    shutdown();
    const char* const AdultPaths[VariantCount][2] = {
        {"assets/textures/entity/fox/fox.png", "assets/textures/entity/fox/fox_sleep.png"},
        {"assets/textures/entity/fox/fox_snow.png",
         "assets/textures/entity/fox/fox_snow_sleep.png"}};
    const char* const BabyPaths[VariantCount][2] = {
        {"assets/textures/entity/fox/fox_baby.png",
         "assets/textures/entity/fox/fox_sleep_baby.png"},
        {"assets/textures/entity/fox/fox_snow_baby.png",
         "assets/textures/entity/fox/fox_snow_sleep_baby.png"}};
    const bool adultOk = loadSet(adultModels, AdultPaths, false, true);
    loadSet(babyModels, BabyPaths, true, false);
    return adultOk;
}

void shutdown() {
    for (auto& row : adultModels)
        for (auto& model : row)
            model.reset();
    for (auto& row : babyModels)
        for (auto& model : row)
            model.reset();
}

const SkinModel* get(Variant variant, bool sleeping) {
    const std::size_t v = static_cast<std::size_t>(variant);
    const std::size_t s = sleeping ? 1 : 0;
    if (v < VariantCount) {
        if (adultModels[v][s] != nullptr)
            return adultModels[v][s].get();
        if (adultModels[v][0] != nullptr)
            return adultModels[v][0].get();
    }
    return adultModels[static_cast<std::size_t>(Variant::Red)][0].get();
}

const SkinModel* getBaby(Variant variant, bool sleeping) {
    const std::size_t v = static_cast<std::size_t>(variant);
    const std::size_t s = sleeping ? 1 : 0;
    if (v >= VariantCount)
        return nullptr;
    if (babyModels[v][s] != nullptr)
        return babyModels[v][s].get();
    return babyModels[v][0].get();
}

Variant variantForBiome(BiomeType biome) {
    return biome == BiomeType::SnowyTaiga ? Variant::Snow : Variant::Red;
}

} // namespace FoxModel
