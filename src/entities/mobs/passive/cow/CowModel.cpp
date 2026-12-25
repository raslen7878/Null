#include "entities/mobs/passive/cow/CowModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(CowModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, VariantCount> babyModels;
constexpr float PixelScale = 0.9375f / 16.0f;

std::vector<ModelPart> cowParts() {
    std::vector<ModelPart> parts(CowModel::PartCount);
    parts[CowModel::Head] = {{0.0f, 20.0f, 8.0f}, {-4.0f, -4.0f, 0.0f}, {4.0f, 4.0f, 6.0f}, 0, 0};
    parts[CowModel::HornRight] = {
        {0.0f, 20.0f, 8.0f}, {-5.0f, 2.0f, 3.0f}, {-4.0f, 5.0f, 4.0f}, 22, 0};
    parts[CowModel::HornLeft] = {
        {0.0f, 20.0f, 8.0f}, {4.0f, 2.0f, 3.0f}, {5.0f, 5.0f, 4.0f}, 22, 0};
    parts[CowModel::Body] = {
        {0.0f, 19.0f, -2.0f}, {-6.0f, -8.0f, -3.0f}, {6.0f, 10.0f, 7.0f}, 18, 4};
    parts[CowModel::Udder] = {
        {0.0f, 19.0f, -2.0f}, {-2.0f, -8.0f, 7.0f}, {2.0f, -2.0f, 8.0f}, 52, 0};
    parts[CowModel::RightHindLeg] = {
        {-4.0f, 12.0f, -7.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[CowModel::LeftHindLeg] = {
        {4.0f, 12.0f, -7.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[CowModel::RightFrontLeg] = {
        {-4.0f, 12.0f, 5.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[CowModel::LeftFrontLeg] = {
        {4.0f, 12.0f, 5.0f}, {-2.0f, -12.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
    parts[CowModel::Snout] = {
        {0.0f, 20.0f, 8.0f}, {-3.0f, -4.0f, 6.0f}, {3.0f, -1.0f, 7.0f}, 1, 33};
    return parts;
}

// MOO_PLANTS: mushroom PLANTS on a Mooshroom's back. Each one is the plant sprite on two flat
// crossed planes (a plane is a box 0.1 px thick; its front/back faces carry the sprite). The
// parts are NOT rotated: model space has y up, z towards the head, and the body's top face is
// at y = 22 (the belly sits at 12, on top of the legs). The sprite is 16 px tall and its lower
// part sinks into the body, so only the cap and the top of the stem show.
//   texture (64x64), box unwrap (side faces start at v + depth): plane A (depth 0.1) reads the
// sprite at (0,0) and (16,0); plane B (depth 16) reads it at (0,16) and (16,16).
constexpr std::size_t MushroomCount = 3;
constexpr float BodyTop = 22.0f;
constexpr float SinkIntoBack = 1.0f; // pixels of the sprite hidden inside the body
std::array<std::unique_ptr<SkinModel>, 2> mushroomModels; // red, brown

std::vector<ModelPart> mushroomParts() {
    // x (across the back) and z (along the body, + is towards the head) of each mushroom
    constexpr float MushroomSpots[MushroomCount][2] = {
        {-2.0f, 4.0f}, {3.0f, -1.0f}, {-3.0f, -6.0f}};
    std::vector<ModelPart> parts(CowModel::MushroomPartCount);
    for (std::size_t i = 0; i < MushroomCount; ++i) {
        const float x = MushroomSpots[i][0];
        const float z = MushroomSpots[i][1];
        const float baseY = BodyTop - SinkIntoBack;
        // plane A: wide in x, thin in z
        parts[i * 2] = {{x, baseY, z}, {-8.0f, 0.0f, -0.05f}, {8.0f, 16.0f, 0.05f}, 0, 0};
        // plane B: wide in z, thin in x (crosses plane A)
        parts[i * 2 + 1] = {{x, baseY, z}, {-0.05f, 0.0f, -8.0f}, {0.05f, 16.0f, 8.0f}, 0, 0};
    }
    return parts;
}

} // namespace

namespace CowModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{
        {"assets/textures/entity/cow/cow_temperate.png", "assets/textures/entity/cow/cow_warm.png",
         "assets/textures/entity/cow/cow_cold.png",
         "assets/textures/entity/cow/mooshroom_red.png", // MOOSHROOM
         "assets/textures/entity/cow/mooshroom_brown.png"}};
    constexpr std::array<const char*, VariantCount> BabySkinPaths{
        {"assets/textures/entity/cow/cow_temperate_baby.png",
         "assets/textures/entity/cow/cow_warm_baby.png",
         "assets/textures/entity/cow/cow_cold_baby.png",
         "assets/textures/entity/cow/mooshroom_red_baby.png", // MOOSHROOM
         "assets/textures/entity/cow/mooshroom_brown_baby.png"}};
    bool allLoaded = true;
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], cowParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load cow skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
            allLoaded = false;
        }
        babyModels[i] = std::make_unique<SkinModel>(BabySkinPaths[i], cowParts(), PixelScale);
        if (!babyModels[i]->isValid()) {
            std::cerr << "Could not load baby cow skin '" << BabySkinPaths[i] << "'\n";
            babyModels[i].reset();
        }
    }
    // MOO_PLANTS: a missing texture only means no mushrooms on the back.
    constexpr std::array<const char*, 2> MushroomPaths{
        {"assets/textures/entity/cow/mooshroom_mushrooms_red.png",
         "assets/textures/entity/cow/mooshroom_mushrooms_brown.png"}};
    for (std::size_t i = 0; i < MushroomPaths.size(); ++i) {
        mushroomModels[i] =
            std::make_unique<SkinModel>(MushroomPaths[i], mushroomParts(), PixelScale);
        if (!mushroomModels[i]->isValid()) {
            std::cerr << "Could not load mooshroom mushrooms '" << MushroomPaths[i] << "'\n";
            mushroomModels[i].reset();
        }
    }
    return allLoaded;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
    for (auto& model : babyModels)
        model.reset();
    for (auto& model : mushroomModels)
        model.reset(); // MOO_PLANTS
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

const SkinModel* mushrooms(Variant variant) { // MOO_PLANTS
    if (variant == Variant::MooshroomRed)
        return mushroomModels[0].get();
    if (variant == Variant::MooshroomBrown)
        return mushroomModels[1].get();
    return nullptr;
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
    case BiomeType::MushroomFields: // MOOSHROOM
        return Variant::MooshroomRed;
    default:
        return Variant::Temperate;
    }
}

} // namespace CowModel
