#include "entities/mobs/passive/armadillo/ArmadilloModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::unique_ptr<SkinModel> model;
std::unique_ptr<SkinModel> ballModel;

// Convention of the engine (same as RabbitModel): y up, the front of the mob
// is +z, feet at y = 0. Vanilla values were converted with y' = 24 - y and
// z' = -z. Each part is {pivot, min, max, u, v} relative to its own pivot.
// If a texture looks wrong, only the u/v numbers below need to change.
std::vector<ModelPart> makeParts() {
    std::vector<ModelPart> parts(ArmadilloModel::PartCount);

    // Shell: 8 x 7 x 12 (texture offset 0,40). The soft-skin body (0,20) is
    // hidden inside the shell, so it is not drawn.
    parts[ArmadilloModel::Body] = {
        {0.0f, 6.5f, 0.0f}, {-4.0f, -3.5f, -6.0f}, {4.0f, 3.5f, 6.0f}, 0, 40};
    // Head: 3 x 5 x 2, hangs down in front of the shell.
    parts[ArmadilloModel::Head] = {
        {0.0f, 5.0f, 7.0f}, {-1.5f, -4.0f, -1.0f}, {1.5f, 1.0f, 1.0f}, 43, 15};
    // Ears are flat planes (depth 0) like in vanilla.
    parts[ArmadilloModel::LeftEar] = {
        {-1.0f, 5.0f, 8.0f}, {-2.0f, 1.0f, 0.0f}, {-1.0f, 3.0f, 0.0f}, 43, 10};
    parts[ArmadilloModel::RightEar] = {
        {1.0f, 5.0f, 8.0f}, {1.0f, 1.0f, 0.0f}, {2.0f, 3.0f, 0.0f}, 47, 10};
    // Tail: 1 x 1 x 5, points backwards (-z).
    parts[ArmadilloModel::Tail] = {
        {0.0f, 6.0f, -5.0f}, {-0.5f, -1.0f, -5.0f}, {0.5f, 0.0f, 0.0f}, 44, 53};
    // Legs: 2 x 3 x 2, feet on y = 0.
    parts[ArmadilloModel::LeftHindLeg] = {
        {-3.0f, 3.0f, -4.0f}, {-1.0f, -3.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 51, 31};
    parts[ArmadilloModel::RightHindLeg] = {
        {3.0f, 3.0f, -4.0f}, {-1.0f, -3.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 42, 31};
    parts[ArmadilloModel::LeftFrontLeg] = {
        {-3.0f, 3.0f, 4.0f}, {-1.0f, -3.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 51, 43};
    parts[ArmadilloModel::RightFrontLeg] = {
        {3.0f, 3.0f, 4.0f}, {-1.0f, -3.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 42, 43};
    return parts;
}

// Rolled-up ball: 10 x 10 x 10 (texture offset 0,0), sitting on the ground.
std::vector<ModelPart> makeBallParts() {
    std::vector<ModelPart> parts(ArmadilloModel::BallPartCount);
    parts[0] = {{0.0f, 5.0f, 0.0f}, {-5.0f, -5.0f, -5.0f}, {5.0f, 5.0f, 5.0f}, 0, 0};
    return parts;
}

} // namespace

namespace ArmadilloModel {

bool initialize() {
    shutdown();
    constexpr const char* SkinPath = "assets/textures/entity/armadillo/armadillo.png";
    model = std::make_unique<SkinModel>(SkinPath, makeParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load armadillo skin '" << SkinPath << "'\n";
        model.reset();
    }
    ballModel = std::make_unique<SkinModel>(SkinPath, makeBallParts(), PixelScale);
    if (!ballModel->isValid()) {
        std::cerr << "Could not load armadillo ball skin '" << SkinPath << "'\n";
        ballModel.reset();
    }
    return model != nullptr;
}

void shutdown() {
    model.reset();
    ballModel.reset();
}

const SkinModel* get() {
    return model.get();
}

const SkinModel* getBall() {
    return ballModel.get();
}

} // namespace ArmadilloModel
