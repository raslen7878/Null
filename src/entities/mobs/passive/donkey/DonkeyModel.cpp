#include "entities/mobs/passive/donkey/DonkeyModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
std::unique_ptr<SkinModel> foalModel;
std::unique_ptr<SkinModel> muleModel;
std::unique_ptr<SkinModel> muleFoalModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Same conversion as HorseModel (y up, feet on y = 0, front = +z). Neck, head,
// mouth and ears share one pivot at the base of the neck.
std::vector<ModelPart> makeParts() {
    using namespace DonkeyModel;
    const Vec3 neckBase{0.0f, 20.0f, 12.0f};
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = {{0.0f, 16.0f, 1.0f}, {-5.0f, -5.0f, -11.0f}, {5.0f, 5.0f, 11.0f}, 0, 32};
    parts[Neck] = {neckBase, {-2.0f, -6.0f, -5.0f}, {2.0f, 6.0f, 2.0f}, 0, 35};
    parts[Head] = {neckBase, {-3.0f, 6.0f, -5.0f}, {3.0f, 11.0f, 2.0f}, 0, 13};
    parts[Mouth] = {neckBase, {-2.0f, 6.0f, 2.0f}, {2.0f, 11.0f, 7.0f}, 0, 25};
    // Long ears: 2 x 7 x 1, texture offset (0, 12). Moved slightly outward to
    // imitate the splay of the vanilla ears (rotations per part are not shared).
    parts[LeftEar] = {neckBase, {0.75f, 10.0f, -5.0f}, {2.75f, 17.0f, -4.0f}, 0, 12};
    parts[RightEar] = {neckBase, {-2.75f, 10.0f, -5.0f}, {-0.75f, 17.0f, -4.0f}, 0, 12};
    parts[Tail] = {{0.0f, 21.0f, -10.0f}, {-1.5f, -14.0f, -4.0f}, {1.5f, 0.0f, 0.0f}, 42, 36};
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

// Foal skin layout (64 x 64), read from donkey_baby.png. It differs a little from
// the horse foal: a lower body (8x6x14), shorter legs (3x8x3) and long ears (4x7x1).
//   head 6x4x9 at (0,0)       neck 8x8x4 at (30,9)      body 8x6x14 at (0,13)
//   ears 4x7x1 at (0,0),(22,0)  tail 3x3x8 at (24,33)
//   legs 3x8x3 at (0,33),(12,33),(0,44),(12,44)
// Sizes and UVs come from the skin; where each box sits is my own design.
std::vector<ModelPart> makeFoalParts() {
    using namespace DonkeyModel;
    const Vec3 neckBase{0.0f, 13.0f, 5.0f};
    std::vector<ModelPart> parts(FoalPartCount);
    parts[FoalBody] = {{0.0f, 11.0f, 0.0f}, {-4.0f, -3.0f, -7.0f}, {4.0f, 3.0f, 7.0f}, 0, 13};
    parts[FoalNeck] = {neckBase, {-4.0f, 0.0f, -2.0f}, {4.0f, 8.0f, 2.0f}, 30, 9};
    parts[FoalHead] = {neckBase, {-3.0f, 4.0f, -2.0f}, {3.0f, 8.0f, 7.0f}, 0, 0};
    parts[FoalLeftEar] = {neckBase, {0.5f, 8.0f, -2.0f}, {4.5f, 15.0f, -1.0f}, 0, 0};
    parts[FoalRightEar] = {neckBase, {-4.5f, 8.0f, -2.0f}, {-0.5f, 15.0f, -1.0f}, 22, 0};
    parts[FoalTail] = {{0.0f, 13.0f, -7.0f}, {-1.5f, -3.0f, -8.0f}, {1.5f, 0.0f, 0.0f}, 24, 33};
    parts[FoalLeftHindLeg] = {
        {2.5f, 8.0f, -5.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 33};
    parts[FoalRightHindLeg] = {
        {-2.5f, 8.0f, -5.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 33};
    parts[FoalLeftFrontLeg] = {
        {2.5f, 8.0f, 5.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 44};
    parts[FoalRightFrontLeg] = {
        {-2.5f, 8.0f, 5.0f}, {-1.5f, -8.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 44};
    return parts;
}

} // namespace

namespace DonkeyModel {

bool initialize() {
    shutdown();
    constexpr const char* SkinPath = "assets/textures/entity/horse/donkey.png";
    model = std::make_unique<SkinModel>(SkinPath, makeParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load donkey skin '" << SkinPath << "'\n";
        model.reset();
    }
    foalModel = std::make_unique<SkinModel>("assets/textures/entity/horse/donkey_baby.png",
                                            makeFoalParts(), PixelScale);
    if (!foalModel->isValid()) {
        std::cerr << "Could not load the donkey foal skin\n";
        foalModel.reset();
    }
    // The mule skins are optional: without them a mule is drawn with the donkey skin.
    muleModel = std::make_unique<SkinModel>("assets/textures/entity/horse/mule.png",
                                            makeParts(), PixelScale);
    if (!muleModel->isValid()) {
        std::cerr << "Could not load the mule skin\n";
        muleModel.reset();
    }
    muleFoalModel = std::make_unique<SkinModel>(
        "assets/textures/entity/horse/mule_baby.png", makeFoalParts(), PixelScale);
    if (!muleFoalModel->isValid()) {
        std::cerr << "Could not load the mule foal skin\n";
        muleFoalModel.reset();
    }
    return model != nullptr;
}

void shutdown() {
    model.reset();
    foalModel.reset();
    muleModel.reset();
    muleFoalModel.reset();
}

const SkinModel* get(bool mule) {
    return mule && muleModel != nullptr ? muleModel.get() : model.get();
}

const SkinModel* getFoal(bool mule) {
    return mule && muleFoalModel != nullptr ? muleFoalModel.get() : foalModel.get();
}

} // namespace DonkeyModel
