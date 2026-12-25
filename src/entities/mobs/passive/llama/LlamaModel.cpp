#include "entities/mobs/passive/llama/LlamaModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr std::size_t VariantCount = static_cast<std::size_t>(LlamaModel::Variant::Count);
std::array<std::unique_ptr<SkinModel>, VariantCount> models;
std::array<std::unique_ptr<SkinModel>, VariantCount> foalModels;
std::unique_ptr<SkinModel> spitModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Adult llama (128 x 64 skin), converted like HorseModel: y up with the feet on
// y = 0, front of the mob = +z (y' = 24 - y, z' = -z).
//   body 12x18x10 at (29,0)    neck 8x18x6 at (0,14)    muzzle 4x4x9 at (0,0)
//   ears 3x3x2 at (17,0)       legs 4x14x4 at (29,29)
// The body box is stored upright and turned by 90 degrees when drawn (see
// LlamaModel::BodyRotation). Its pivot is the centre of the box, so it ends up at
// y 12..22 and z -10..8 whichever way the rotation goes.
// Neck, muzzle and ears share one pivot (the base of the neck).
std::vector<ModelPart> makeParts() {
    using namespace LlamaModel;
    const Vec3 headBase{0.0f, 17.0f, 6.0f};
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = {{0.0f, 17.0f, -1.0f}, {-6.0f, -9.0f, -5.0f}, {6.0f, 9.0f, 5.0f}, 29, 0};
    parts[Neck] = {headBase, {-4.0f, -2.0f, 0.0f}, {4.0f, 16.0f, 6.0f}, 0, 14};
    parts[Muzzle] = {headBase, {-2.0f, 10.0f, 1.0f}, {2.0f, 14.0f, 10.0f}, 0, 0};
    parts[LeftEar] = {headBase, {1.0f, 16.0f, 2.0f}, {4.0f, 19.0f, 4.0f}, 17, 0};
    parts[RightEar] = {headBase, {-4.0f, 16.0f, 2.0f}, {-1.0f, 19.0f, 4.0f}, 17, 0};
    parts[LeftHindLeg] = {{3.5f, 14.0f, -6.0f}, {-2.0f, -14.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 29, 29};
    parts[RightHindLeg] = {
        {-3.5f, 14.0f, -6.0f}, {-2.0f, -14.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 29, 29};
    parts[LeftFrontLeg] = {{3.5f, 14.0f, 5.0f}, {-2.0f, -14.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 29, 29};
    parts[RightFrontLeg] = {
        {-3.5f, 14.0f, 5.0f}, {-2.0f, -14.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 29, 29};
    return parts;
}

// Foal skin layout (64 x 64), read from llama_*_baby.png (the baby body is not
// turned, and it has no separate head box):
//   neck+head 6x11x4 at (0,0)   muzzle 3x3x3 at (0,15)   body 8x6x13 at (0,15)
//   ears 4x2x2 at (20,0),(20,4)  legs 3x8x3 at (0,34),(12,34),(0,45),(12,45)
// Sizes and UVs come from the skin; where each box sits is my own design.
std::vector<ModelPart> makeFoalParts() {
    using namespace LlamaModel;
    const Vec3 neckBase{0.0f, 10.0f, 5.5f};
    std::vector<ModelPart> parts(FoalPartCount);
    parts[FoalBody] = {{0.0f, 11.0f, 0.0f}, {-4.0f, -3.0f, -6.5f}, {4.0f, 3.0f, 6.5f}, 0, 15};
    parts[FoalNeck] = {neckBase, {-3.0f, 0.0f, -2.0f}, {3.0f, 11.0f, 2.0f}, 0, 0};
    parts[FoalMuzzle] = {neckBase, {-1.5f, 6.0f, 2.0f}, {1.5f, 9.0f, 5.0f}, 0, 15};
    parts[FoalLeftEar] = {neckBase, {0.0f, 11.0f, -2.0f}, {4.0f, 13.0f, 0.0f}, 20, 0};
    parts[FoalRightEar] = {neckBase, {-4.0f, 11.0f, -2.0f}, {0.0f, 13.0f, 0.0f}, 20, 4};
    parts[FoalLeftHindLeg] = {
        {2.5f, 8.0f, -4.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 34};
    parts[FoalRightHindLeg] = {
        {-2.5f, 8.0f, -4.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 34};
    parts[FoalLeftFrontLeg] = {
        {2.5f, 8.0f, 4.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 45};
    parts[FoalRightFrontLeg] = {
        {-2.5f, 8.0f, 4.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 45};
    return parts;
}

// The spit (llama_spit.png): seven 2 x 2 x 2 cubes in a 3D cross, all using the skin
// area at (0,0), centred on the entity position.
std::vector<ModelPart> makeSpitParts() {
    constexpr float Offsets[LlamaModel::SpitPartCount][3] = {
        {-4, 0, 0}, {0, -4, 0}, {0, 0, -4}, {0, 0, 0}, {2, 0, 0}, {0, 2, 0}, {0, 0, 2}};
    std::vector<ModelPart> parts(LlamaModel::SpitPartCount);
    for (int i = 0; i < LlamaModel::SpitPartCount; ++i) {
        parts[static_cast<std::size_t>(i)] = {
            {0.0f, 0.0f, 0.0f},
            {Offsets[i][0], Offsets[i][1], Offsets[i][2]},
            {Offsets[i][0] + 2.0f, Offsets[i][1] + 2.0f, Offsets[i][2] + 2.0f},
            0,
            0};
    }
    return parts;
}

} // namespace

namespace LlamaModel {

bool initialize() {
    shutdown();
    constexpr std::array<const char*, VariantCount> SkinPaths{
        {"assets/textures/entity/llama/llama_creamy.png",
         "assets/textures/entity/llama/llama_white.png",
         "assets/textures/entity/llama/llama_brown.png",
         "assets/textures/entity/llama/llama_gray.png"}};
    constexpr std::array<const char*, VariantCount> FoalSkinPaths{
        {"assets/textures/entity/llama/llama_creamy_baby.png",
         "assets/textures/entity/llama/llama_white_baby.png",
         "assets/textures/entity/llama/llama_brown_baby.png",
         "assets/textures/entity/llama/llama_gray_baby.png"}};
    for (std::size_t i = 0; i < VariantCount; ++i) {
        models[i] = std::make_unique<SkinModel>(SkinPaths[i], makeParts(), PixelScale);
        if (!models[i]->isValid()) {
            std::cerr << "Could not load llama skin '" << SkinPaths[i] << "'\n";
            models[i].reset();
        }
        foalModels[i] = std::make_unique<SkinModel>(FoalSkinPaths[i], makeFoalParts(), PixelScale);
        if (!foalModels[i]->isValid()) {
            std::cerr << "Could not load llama foal skin '" << FoalSkinPaths[i] << "'\n";
            foalModels[i].reset();
        }
    }
    spitModel = std::make_unique<SkinModel>("assets/textures/entity/llama/llama_spit.png",
                                            makeSpitParts(), PixelScale);
    if (!spitModel->isValid()) {
        std::cerr << "Could not load the llama spit skin\n";
        spitModel.reset();
    }
    return models[static_cast<std::size_t>(Variant::White)] != nullptr;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
    for (auto& model : foalModels)
        model.reset();
    spitModel.reset();
}

const SkinModel* get(Variant variant) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < models.size() && models[index] != nullptr)
        return models[index].get();
    return models[static_cast<std::size_t>(Variant::White)].get();
}

const SkinModel* getSpit() {
    return spitModel.get();
}

const SkinModel* getFoal(Variant variant) {
    const std::size_t index = static_cast<std::size_t>(variant);
    if (index < foalModels.size() && foalModels[index] != nullptr) {
        return foalModels[index].get();
    }
    return foalModels[static_cast<std::size_t>(Variant::White)].get();
}

} // namespace LlamaModel
