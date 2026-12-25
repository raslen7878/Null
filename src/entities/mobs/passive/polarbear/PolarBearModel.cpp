#include "entities/mobs/passive/polarbear/PolarBearModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> cubModel;

// Adult (128 x 64), converted from the vanilla model like the llama: y up with the feet on
// y = 0, front of the mob = +z (y' = 24 - y, z' = -z). Boxes are relative to their pivot.
//   head 7x7x7 at (0,0)   mouth 5x3x3 at (0,44)   ears 2x2x1 at (26,0)
//   body 14x14x11 at (0,19) + 12x12x10 at (39,0), both stored upright and turned by 90
//   degrees when drawn (like the llama body)
//   hind legs 4x10x8 at (50,22)   front legs 4x10x6 at (50,40)
std::vector<ModelPart> makeParts() {
    using namespace PolarBearModel;
    const Vec3 headPivot{0.0f, 14.0f, 16.0f};
    std::vector<ModelPart> parts(PartCount);
    parts[BodyRear] = {{0.0f, 13.5f, -6.0f}, {-7.0f, -7.0f, -5.5f}, {7.0f, 7.0f, 5.5f}, 0, 19};
    parts[BodyFront] = {{0.0f, 13.0f, 7.0f}, {-6.0f, -6.0f, -5.0f}, {6.0f, 6.0f, 5.0f}, 39, 0};
    parts[Head] = {headPivot, {-3.5f, -4.0f, -4.0f}, {3.5f, 3.0f, 3.0f}, 0, 0};
    parts[Mouth] = {headPivot, {-2.5f, -4.0f, 3.0f}, {2.5f, -1.0f, 6.0f}, 0, 44};
    parts[LeftEar] = {headPivot, {2.5f, 2.0f, 0.0f}, {4.5f, 4.0f, 1.0f}, 26, 0};
    parts[RightEar] = {headPivot, {-4.5f, 2.0f, 0.0f}, {-2.5f, 4.0f, 1.0f}, 26, 0};
    parts[LeftHindLeg] = {{3.5f, 10.0f, -6.0f}, {-2.0f, -10.0f, -6.0f}, {2.0f, 0.0f, 2.0f}, 50, 22};
    parts[RightHindLeg] = {
        {-3.5f, 10.0f, -6.0f}, {-2.0f, -10.0f, -6.0f}, {2.0f, 0.0f, 2.0f}, 50, 22};
    parts[LeftFrontLeg] = {{2.5f, 10.0f, 7.0f}, {-2.0f, -10.0f, -4.0f}, {2.0f, 0.0f, 2.0f}, 50, 40};
    parts[RightFrontLeg] = {
        {-2.5f, 10.0f, 7.0f}, {-2.0f, -10.0f, -4.0f}, {2.0f, 0.0f, 2.0f}, 50, 40};
    return parts;
}

// Cub skin layout (64 x 64), read from polarbear_baby.png:
//   head 6x5x4 at (0,0)   ears 2x2x1 at (20,0) and (26,0)   muzzle 4x2x2 at (20,3)
//   body 8x7x12 at (0,9) (not turned)   legs 3x3x3 at (0,28), (12,28), (0,34), (12,34)
// Sizes and UVs come from the skin; where each box sits is my own design.
std::vector<ModelPart> makeCubParts() {
    using namespace PolarBearModel;
    const Vec3 headPivot{0.0f, 7.0f, 6.0f};
    std::vector<ModelPart> parts(CubPartCount);
    parts[CubBody] = {{0.0f, 6.5f, 0.0f}, {-4.0f, -3.5f, -6.0f}, {4.0f, 3.5f, 6.0f}, 0, 9};
    parts[CubHead] = {headPivot, {-3.0f, -2.5f, -1.0f}, {3.0f, 2.5f, 3.0f}, 0, 0};
    parts[CubMuzzle] = {headPivot, {-2.0f, -2.0f, 3.0f}, {2.0f, 0.0f, 5.0f}, 20, 3};
    parts[CubLeftEar] = {headPivot, {1.5f, 2.0f, 0.0f}, {3.5f, 4.0f, 1.0f}, 20, 0};
    parts[CubRightEar] = {headPivot, {-3.5f, 2.0f, 0.0f}, {-1.5f, 4.0f, 1.0f}, 26, 0};
    parts[CubLeftHindLeg] = {{2.5f, 3.0f, -4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 28};
    parts[CubRightHindLeg] = {
        {-2.5f, 3.0f, -4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 28};
    parts[CubLeftFrontLeg] = {{2.5f, 3.0f, 4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 0, 34};
    parts[CubRightFrontLeg] = {
        {-2.5f, 3.0f, 4.5f}, {-1.5f, -3.0f, -1.5f}, {1.5f, 0.0f, 1.5f}, 12, 34};
    return parts;
}

} // namespace

namespace PolarBearModel {

bool initialize() {
    shutdown();
    const char* adultPath = "assets/textures/entity/bear/polarbear.png";
    const char* cubPath = "assets/textures/entity/bear/polarbear_baby.png";
    adultModel = std::make_unique<SkinModel>(adultPath, makeParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load polar bear skin '" << adultPath << "'\n";
        adultModel.reset();
    }
    cubModel = std::make_unique<SkinModel>(cubPath, makeCubParts(), PixelScale);
    if (!cubModel->isValid()) {
        std::cerr << "Could not load polar bear cub skin '" << cubPath << "'\n";
        cubModel.reset();
    }
    return adultModel != nullptr;
}

void shutdown() {
    adultModel.reset();
    cubModel.reset();
}

const SkinModel* get() {
    return adultModel.get();
}
const SkinModel* getCub() {
    return cubModel.get();
}

} // namespace PolarBearModel
