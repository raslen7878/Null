#include "entities/mobs/hostile/phantom/PhantomModel.hpp"

// REDSTONE_PHANTOM
#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
constexpr const char* SkinPath = "assets/textures/entity/phantom/phantom.png";
constexpr const char* EyesPath = "assets/textures/entity/phantom/phantom_eyes.png";

std::unique_ptr<SkinModel> bodyModel;
std::unique_ptr<SkinModel> eyesModel;

// Vanilla PhantomModel written in this game's axes (x stays, y up, z forward): a vanilla
// (x, y, z) box corner becomes (x, -y, -z). The model root is 3 px above the feet.
std::vector<ModelPart> makeParts(float inflate) {
    using namespace PhantomModel;
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = {{0.0f, 3.0f, 0.0f}, {-3.0f, -1.0f, -1.0f}, {2.0f, 2.0f, 8.0f}, 0, 8};
    parts[Head] = {{0.0f, 2.0f, 7.0f}, {-4.0f, -1.0f, 0.0f}, {3.0f, 2.0f, 5.0f}, 0, 0};
    parts[Head].parent = Body;
    parts[TailBase] = {{0.0f, 5.0f, -1.0f}, {-2.0f, -2.0f, -6.0f}, {1.0f, 0.0f, 0.0f}, 3, 20};
    parts[TailBase].parent = Body;
    parts[TailTip] = {{0.0f, 4.5f, -7.0f}, {-1.0f, -1.0f, -6.0f}, {0.0f, 0.0f, 0.0f}, 4, 29};
    parts[TailTip].parent = TailBase;
    parts[LeftWingBase] = {{2.0f, 5.0f, 8.0f}, {0.0f, -2.0f, -9.0f}, {6.0f, 0.0f, 0.0f}, 23, 12};
    parts[LeftWingBase].parent = Body;
    parts[LeftWingTip] = {{8.0f, 5.0f, 8.0f}, {0.0f, -1.0f, -9.0f}, {13.0f, 0.0f, 0.0f}, 16, 24};
    parts[LeftWingTip].parent = LeftWingBase;
    parts[RightWingBase] = {{-3.0f, 5.0f, 8.0f}, {-6.0f, -2.0f, -9.0f}, {0.0f, 0.0f, 0.0f}, 23, 12};
    parts[RightWingBase].parent = Body;
    parts[RightWingTip] = {{-9.0f, 5.0f, 8.0f}, {-13.0f, -1.0f, -9.0f}, {0.0f, 0.0f, 0.0f}, 16, 24};
    parts[RightWingTip].parent = RightWingBase;
    for (ModelPart& part : parts)
        part.inflate = inflate;
    return parts;
}

} // namespace

namespace PhantomModel {

bool initialize() {
    shutdown();
    bodyModel = std::make_unique<SkinModel>(SkinPath, makeParts(0.0f), PixelScale);
    if (!bodyModel->isValid()) {
        std::cerr << "Could not load the phantom skin '" << SkinPath << "'\n";
        bodyModel.reset();
        return false;
    }
    eyesModel = std::make_unique<SkinModel>(EyesPath, makeParts(0.03f), PixelScale);
    if (!eyesModel->isValid()) {
        std::cerr << "Phantom eyes unavailable ('" << EyesPath << "')\n";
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

} // namespace PhantomModel
