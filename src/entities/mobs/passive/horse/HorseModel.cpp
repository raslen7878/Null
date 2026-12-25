#include "entities/mobs/passive/horse/HorseModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(HorseModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, VariantCount> foalModels;
constexpr float PixelScale = 1.0f / 16.0f;

// Vanilla horse (64 x 64 skin) converted to the engine convention, like CamelModel:
// y up with the feet on y = 0, front of the mob = +z (y' = 24 - y, z' = -z).
// Every part is {pivot, min, max, u, v}, min/max relative to the pivot.
// Neck, head, mouth, mane and ears share one pivot (the base of the neck) so the
// whole head group can be pitched with the same angle.
std::vector<ModelPart> makeParts() {
    using namespace HorseModel;
    const Vec3 neckBase{0.0f, 20.0f, 12.0f};
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = {{0.0f, 16.0f, 1.0f}, {-5.0f, -5.0f, -11.0f}, {5.0f, 5.0f, 11.0f}, 0, 32};
    parts[Neck] = {neckBase, {-2.0f, -6.0f, -5.0f}, {2.0f, 6.0f, 2.0f}, 0, 35};
    parts[Head] = {neckBase, {-3.0f, 6.0f, -5.0f}, {3.0f, 11.0f, 2.0f}, 0, 13};
    parts[Mouth] = {neckBase, {-2.0f, 6.0f, 2.0f}, {2.0f, 11.0f, 7.0f}, 0, 25};
    parts[Mane] = {neckBase, {-1.0f, -5.0f, -7.01f}, {1.0f, 11.0f, -5.01f}, 56, 36};
    parts[LeftEar] = {neckBase, {0.55f, 10.0f, -5.0f}, {2.55f, 13.0f, -4.0f}, 19, 16};
    parts[RightEar] = {neckBase, {-2.55f, 10.0f, -5.0f}, {-0.55f, 13.0f, -4.0f}, 19, 16};
    parts[Tail] = {{0.0f, 21.0f, -10.0f}, {-1.5f, -14.0f, -4.0f}, {1.5f, 0.0f, 0.0f}, 42, 36};
    // Legs: 4 x 11 x 4, the pivot is at the hip. Left = +x (the vanilla left legs
    // use a mirrored skin, which is not reproduced here).
    parts[LeftHindLeg] = {
        {4.0f, 10.0f, -7.0f}, {-3.0f, -9.99f, -3.0f}, {1.0f, 1.01f, 1.0f}, 48, 21};
    parts[RightHindLeg] = {
        {-4.0f, 10.0f, -7.0f}, {-1.0f, -9.99f, -3.0f}, {3.0f, 1.01f, 1.0f}, 48, 21};
    parts[LeftFrontLeg] = {
        {4.0f, 10.0f, 12.0f}, {-3.0f, -9.99f, -2.1f}, {1.0f, 1.01f, 1.9f}, 48, 21};
    parts[RightFrontLeg] = {
        {-4.0f, 10.0f, 12.0f}, {-1.0f, -9.99f, -2.1f}, {3.0f, 1.01f, 1.9f}, 48, 21};
    return parts;
}

// Foal skin layout (64 x 64), read from horse_*_baby.png:
//   head 6x4x9 at (0,0)       neck 8x8x4 at (30,0)      body 8x7x14 at (0,13)
//   ears 4x3x1 at (0,0),(0,4)  tail 3x3x8 at (24,34)
//   legs 3x9x3 at (0,34),(12,34),(0,46),(12,46)
// Sizes and UVs come from the skin; where each box sits is my own design. The
// neck, head and ears share one pivot so the whole head group can be pitched.
std::vector<ModelPart> makeFoalParts() {
    using namespace HorseModel;
    const Vec3 neckBase{0.0f, 15.0f, 5.0f};
    std::vector<ModelPart> parts(FoalPartCount);
    parts[FoalBody] = {{0.0f, 12.5f, 0.0f}, {-4.0f, -3.5f, -7.0f}, {4.0f, 3.5f, 7.0f}, 0, 13};
    parts[FoalNeck] = {neckBase, {-4.0f, 0.0f, -2.0f}, {4.0f, 8.0f, 2.0f}, 30, 0};
    parts[FoalHead] = {neckBase, {-3.0f, 4.0f, -2.0f}, {3.0f, 8.0f, 7.0f}, 0, 0};
    parts[FoalLeftEar] = {neckBase, {0.5f, 8.0f, -2.0f}, {4.5f, 11.0f, -1.0f}, 0, 0};
    parts[FoalRightEar] = {neckBase, {-4.5f, 8.0f, -2.0f}, {-0.5f, 11.0f, -1.0f}, 0, 4};
    parts[FoalTail] = {{0.0f, 15.0f, -7.0f}, {-1.5f, -3.0f, -8.0f}, {1.5f, 0.0f, 0.0f}, 24, 34};
    parts[FoalLeftHindLeg] = {
        {2.5f, 9.0f, -5.0f}, {-1.5f, -9.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 34};
    parts[FoalRightHindLeg] = {
        {-2.5f, 9.0f, -5.0f}, {-1.5f, -9.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 34};
    parts[FoalLeftFrontLeg] = {
        {2.5f, 9.0f, 5.0f}, {-1.5f, -9.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 46};
    parts[FoalRightFrontLeg] = {
        {-2.5f, 9.0f, 5.0f}, {-1.5f, -9.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 46};
    return parts;
}

} // namespace

namespace HorseModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{
        {"assets/textures/entity/horse/horse_black.png",
         "assets/textures/entity/horse/horse_brown.png",
         "assets/textures/entity/horse/horse_chestnut.png",
         "assets/textures/entity/horse/horse_creamy.png",
         "assets/textures/entity/horse/horse_darkbrown.png",
         "assets/textures/entity/horse/horse_gray.png",
         "assets/textures/entity/horse/horse_white.png"}};
    constexpr std::array<const char*, VariantCount> FoalSkinPaths{
        {"assets/textures/entity/horse/horse_black_baby.png",
         "assets/textures/entity/horse/horse_brown_baby.png",
         "assets/textures/entity/horse/horse_chestnut_baby.png",
         "assets/textures/entity/horse/horse_creamy_baby.png",
         "assets/textures/entity/horse/horse_darkbrown_baby.png",
         "assets/textures/entity/horse/horse_gray_baby.png",
         "assets/textures/entity/horse/horse_white_baby.png"}};
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], makeParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load horse skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
        }
        foalModels[i] = std::make_unique<SkinModel>(FoalSkinPaths[i], makeFoalParts(), PixelScale);
        if (!foalModels[i]->isValid()) {
            std::cerr << "Could not load foal skin '" << FoalSkinPaths[i] << "'\n";
            foalModels[i].reset();
        }
    }
    return models[static_cast<std::size_t>(Variant::Brown)] != nullptr;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
    for (auto& model : foalModels)
        model.reset();
}

const SkinModel* getFoal(Variant variant) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < foalModels.size() && foalModels[index] != nullptr) {
        return foalModels[index].get();
    }
    return foalModels[static_cast<std::size_t>(Variant::Brown)].get();
}

const SkinModel* get(Variant variant) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < models.size() && models[index] != nullptr)
        return models[index].get();
    return models[static_cast<std::size_t>(Variant::Brown)].get();
}

} // namespace HorseModel
