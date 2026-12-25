#include "entities/mobs/passive/nautilus/NautilusModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
std::unique_ptr<SkinModel> saddleModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft's NautilusModel converted to this project's frame (y up, +z = the way it
// swims; vanilla is y down and front = -z). Pivots are relative to the feet and the
// centre of the model; boxes are relative to their pivot. The shell leads, the head and
// the mouth trail behind. The mouth boxes sit inside the rear end of the head box (as in
// the game) and are only seen through the open back while the mouth moves.

// Adult (skin 128x128).
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::ShellUpper] = {
        {0.0f, 8.0f, 5.65f}, {-7.0f, 0.0f, -9.0f}, {7.0f, 10.0f, 7.0f}, 0, 0};
    parts[NautilusModel::ShellLower] = {
        {0.0f, 8.0f, 5.65f}, {-7.0f, -8.0f, -13.0f}, {7.0f, 0.0f, 7.0f}, 0, 26};
    parts[NautilusModel::ShellPlane] = {
        {0.0f, 8.0f, 5.65f}, {-7.0f, -8.0f, -6.0f}, {7.0f, 0.0f, -6.0f}, 48, 26};
    parts[NautilusModel::Head] = {
        {0.0f, 3.5f, -1.65f}, {-5.0f, -3.49f, -11.0f}, {5.0f, 4.51f, 3.0f}, 0, 54};
    parts[NautilusModel::HeadPlane] = {
        {0.0f, 3.5f, -1.65f}, {-5.0f, -3.49f, -7.0f}, {5.0f, 4.51f, -7.0f}, 0, 76};
    parts[NautilusModel::UpperMouth] = {
        {0.0f, 6.01f, -8.65f}, {-5.0f, -2.0f, -4.0f}, {5.0f, 2.0f, 0.0f}, 54, 54, -0.001f};
    parts[NautilusModel::InnerMouth] = {
        {0.0f, 4.01f, -9.15f}, {-3.0f, -2.0f, -3.5f}, {3.0f, 2.0f, 0.5f}, 54, 70};
    parts[NautilusModel::LowerMouth] = {
        {0.0f, 2.01f, -8.65f}, {-5.0f, -2.02f, -4.0f}, {5.0f, 1.98f, 0.0f}, 54, 62, -0.001f};
    return parts;
}

// Baby (skin 64x64).
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(NautilusModel::PartCount);
    parts[NautilusModel::ShellUpper] = {
        {2.5f, 4.0f, 5.0f}, {-6.0f, 0.0f, -6.0f}, {1.0f, 4.0f, 1.0f}, 0, 0};
    parts[NautilusModel::ShellLower] = {
        {2.5f, 4.0f, 5.0f}, {-6.0f, -4.0f, -8.0f}, {1.0f, 0.0f, 1.0f}, 0, 11};
    parts[NautilusModel::ShellPlane] = {
        {2.5f, 4.0f, 5.0f}, {-6.0f, -4.0f, -5.0f}, {1.0f, 0.0f, -5.0f}, 23, 11};
    parts[NautilusModel::Head] = {
        {0.0f, 1.0f, 0.0f}, {-2.5f, -0.99f, -6.0f}, {2.5f, 3.01f, 1.0f}, 0, 24};
    parts[NautilusModel::HeadPlane] = {
        {0.0f, 1.0f, 0.0f}, {-2.5f, -0.99f, -4.1f}, {2.5f, 3.01f, -4.1f}, 0, 35};
    parts[NautilusModel::UpperMouth] = {
        {0.0f, 3.01f, -3.9f}, {-2.5f, -1.0f, -2.0f}, {2.5f, 1.0f, 0.0f}, 24, 24, -0.001f};
    parts[NautilusModel::InnerMouth] = {
        {0.0f, 2.01f, -4.9f}, {-1.5f, -1.0f, -1.0f}, {1.5f, 1.0f, 1.0f}, 24, 32};
    parts[NautilusModel::LowerMouth] = {
        {0.0f, 1.01f, -3.9f}, {-2.5f, -1.0f, -2.0f}, {2.5f, 1.0f, 0.0f}, 24, 28, -0.001f};
    return parts;
}

// The saddle is drawn with saddle.png on the same shell box, grown a little so it does not
// flicker against the shell (same UV layout: the pad is on top, the straps on the sides).
std::vector<ModelPart> saddleParts() {
    std::vector<ModelPart> parts(1);
    parts[0] = adultParts()[NautilusModel::ShellUpper];
    parts[0].inflate += 0.25f;
    return parts;
}

} // namespace

namespace NautilusModel {

bool initialize() {
    shutdown();
    constexpr const char* AdultPath = "assets/textures/entity/nautilus/nautilus.png";
    constexpr const char* BabyPath = "assets/textures/entity/nautilus/nautilus_baby.png";
    bool ok = true;
    adultModel = std::make_unique<SkinModel>(AdultPath, adultParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load nautilus skin '" << AdultPath << "'\n";
        adultModel.reset();
        ok = false;
    }
    babyModel = std::make_unique<SkinModel>(BabyPath, babyParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby nautilus skin '" << BabyPath << "'\n";
        babyModel.reset();
    }
    constexpr const char* SaddlePath = "assets/textures/entity/nautilus/saddle.png";
    saddleModel = std::make_unique<SkinModel>(SaddlePath, saddleParts(), PixelScale);
    if (!saddleModel->isValid()) {
        std::cerr << "Could not load nautilus saddle skin '" << SaddlePath << "'\n";
        saddleModel.reset();
    }
    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
    saddleModel.reset();
}

const SkinModel* getSaddle() {
    return saddleModel.get();
}

const SkinModel* get() {
    return adultModel.get();
}

const SkinModel* getBaby() {
    return babyModel.get();
}

} // namespace NautilusModel
