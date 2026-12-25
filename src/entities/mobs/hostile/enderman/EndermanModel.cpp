#include "entities/mobs/hostile/enderman/EndermanModel.hpp"

// REDSTONE_ENDERMAN_VANILLA
#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
constexpr const char* SkinPath = "assets/textures/entity/enderman/enderman.png";
constexpr const char* EyesPath = "assets/textures/entity/enderman/enderman_eyes.png";

std::unique_ptr<SkinModel> bodyModel;
std::unique_ptr<SkinModel> eyesModel;

} // namespace

namespace EndermanModel {

bool initialize() {
    shutdown();
    // Heights are pixels above the feet (vanilla: the model origin is 24 px above the feet and
    // y grows downward; head pivot -13 -> 37, body -14 -> 38, arms -12 -> 36, legs -5 -> 29).
    std::vector<ModelPart> parts(PartCount);
    parts[Head] = {{0.0f, 37.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};
    parts[Hat] = {{0.0f, 37.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 16, -0.5f};
    parts[Body] = {{0.0f, 38.0f, 0.0f}, {-4.0f, -12.0f, -2.0f}, {4.0f, 0.0f, 2.0f}, 32, 16};
    parts[RightArm] = {{-5.0f, 36.0f, 0.0f}, {-1.0f, -28.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 56, 0};
    parts[LeftArm] = {{5.0f, 36.0f, 0.0f}, {-1.0f, -28.0f, -1.0f}, {1.0f, 2.0f, 1.0f}, 56, 0};
    parts[RightLeg] = {{-2.0f, 29.0f, 0.0f}, {-1.0f, -30.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 56, 0};
    parts[LeftLeg] = {{2.0f, 29.0f, 0.0f}, {-1.0f, -30.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 56, 0};
    bodyModel = std::make_unique<SkinModel>(SkinPath, std::move(parts), PixelScale);
    if (!bodyModel->isValid()) {
        std::cerr << "Could not load the enderman skin '" << SkinPath << "'\n";
        bodyModel.reset();
        return false;
    }
    // The eyes: the head again, a hair bigger, drawn with the picture that only has the eyes.
    std::vector<ModelPart> eyeParts(1);
    eyeParts[0] = {{0.0f, 37.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0, 0.05f};
    eyesModel = std::make_unique<SkinModel>(EyesPath, std::move(eyeParts), PixelScale);
    if (!eyesModel->isValid()) {
        std::cerr << "Enderman eyes unavailable ('" << EyesPath << "')\n";
        eyesModel.reset();
    }
    return true;
}

void shutdown() {
    bodyModel.reset();
    eyesModel.reset();
}

const SkinModel* get() {
    return bodyModel.get();
}
const SkinModel* getEyes() {
    return eyesModel.get();
}

} // namespace EndermanModel
