#include "entities/mobs/hostile/creaking/CreakingModel.hpp"

#include "TextureAtlas.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
// The Creaking is 2.7 blocks (43.2 pixels) tall: one pixel = 1/16 of a block.
constexpr float PixelScale = 1.0f / 16.0f;

// The numbers below are the vanilla ones: y down, feet at y = 24, front towards -z.
// This game's models use y up and look towards +z, so y and z are flipped here.
ModelPart part(Vec3 pivot, Vec3 boxMin, Vec3 boxSize, int u, int v, int parent = -1) {
    ModelPart result{};
    result.pivot = {pivot.x, 24.0f - pivot.y, -pivot.z};
    result.boxMin = {boxMin.x, -(boxMin.y + boxSize.y), -(boxMin.z + boxSize.z)};
    result.boxMax = {boxMin.x + boxSize.x, -boxMin.y, -boxMin.z};
    result.u = u;
    result.v = v;
    result.parent = parent;
    return result;
}

std::vector<ModelPart> creakingParts() {
    using namespace CreakingModel;
    std::vector<ModelPart> parts(PartCount);
    const Vec3 upperPivot{-1.0f, 5.0f, 0.0f};
    parts[UpperBody] = part(upperPivot, {0, 0, 0}, {0, 0, 0}, 0, 0);

    const Vec3 headPivot{-4.0f, -6.0f, 0.0f};
    parts[Head] = part(headPivot, {-3, -10, -3}, {6, 10, 6}, 0, 0, UpperBody);
    parts[HeadTop] = part(headPivot, {-3, -13, -3}, {6, 3, 6}, 28, 31, Head);
    parts[BranchRight] = part(headPivot, {3, -13, 0}, {9, 14, 0}, 12, 40, Head);
    parts[BranchLeft] = part(headPivot, {-12, -14, 0}, {9, 14, 0}, 34, 12, Head);

    const Vec3 bodyPivot{-1.0f, -2.0f, 1.0f};
    parts[Body] = part(bodyPivot, {0, -3, -3}, {6, 13, 5}, 0, 16, UpperBody);
    parts[BodyUpper] = part(bodyPivot, {-6, -4, -3}, {6, 7, 5}, 24, 0, Body);

    const Vec3 rightArmPivot{-8.0f, -4.5f, 1.5f};
    parts[RightArm] = part(rightArmPivot, {-2, -1.5f, -1.5f}, {3, 21, 3}, 22, 13, UpperBody);
    parts[RightArmTip] = part(rightArmPivot, {-2, 19.5f, -1.5f}, {3, 4, 3}, 46, 0, RightArm);

    const Vec3 leftArmPivot{5.0f, -4.0f, 0.5f};
    parts[LeftArm] = part(leftArmPivot, {0, -1, -1.5f}, {3, 16, 3}, 30, 40, UpperBody);
    parts[LeftArmShoulder] = part(leftArmPivot, {0, -5, -1.5f}, {3, 4, 3}, 52, 12, LeftArm);
    parts[LeftArmHand] = part(leftArmPivot, {2, 15, -1.5f}, {3, 4, 3}, 52, 40, LeftArm);

    // The legs are different lengths (16 and 19 pixels) and both reach the ground.
    parts[LeftLeg] = part({1.5f, 8.0f, 0.5f}, {-1.5f, 0, -1.5f}, {3, 16, 3}, 42, 40);
    parts[RightLeg] = part({-1.5f, 5.0f, 0.5f}, {-1.5f, 0, -1.5f}, {3, 19, 3}, 0, 34);
    return parts;
}

} // namespace

namespace CreakingModel {

bool initialize() {
    LoadedImage skin;
    if (!loadPngRgba("assets/textures/entity/creaking/creaking.png", skin)) {
        std::cerr << "Could not load the creaking skin\n";
        return false;
    }
    // The glowing eyes: draw creaking_eyes.png over the skin once, here (the skin is one picture).
    LoadedImage eyes;
    if (loadPngRgba("assets/textures/entity/creaking/creaking_eyes.png", eyes) &&
        eyes.width == skin.width && eyes.height == skin.height) {
        for (std::size_t pixel = 0; pixel < static_cast<std::size_t>(skin.width) * skin.height;
             ++pixel) {
            const unsigned char* over = &eyes.rgba[pixel * 4];
            if (over[3] == 0)
                continue;
            unsigned char* under = &skin.rgba[pixel * 4];
            const float alpha = static_cast<float>(over[3]) / 255.0f;
            for (int channel = 0; channel < 3; ++channel) {
                under[channel] =
                    static_cast<unsigned char>(static_cast<float>(over[channel]) * alpha +
                                               static_cast<float>(under[channel]) * (1.0f - alpha));
            }
            under[3] = 255;
        }
    } else {
        std::cerr << "Creaking eyes not applied (creaking_eyes.png missing or another size)\n";
    }
    model = std::make_unique<SkinModel>(skin, creakingParts(), PixelScale);
    if (!model->isValid()) {
        model.reset();
        return false;
    }
    return true;
}

void shutdown() {
    model.reset();
}

const SkinModel* get() {
    return model.get();
}

} // namespace CreakingModel
