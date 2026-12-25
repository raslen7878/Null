#include "entities/mobs/passive/goat/GoatModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Adult goat (skin 64x64), boxes as in Minecraft's goat model (y up, z forward).
// The head hangs from the top front of the chest: Head is tilted 55 degrees by
// Goat::draw; the horns, ears and goatee share its pivot so they follow its pitch.
std::vector<ModelPart> adultParts() {
    std::vector<ModelPart> parts(GoatModel::PartCount);
    parts[GoatModel::Body] = {{0.0f, 0.0f, 0.0f}, {-4.5f, 6.0f, -9.0f}, {4.5f, 17.0f, 7.0f}, 1, 1};
    parts[GoatModel::Chest] = {
        {0.0f, 0.0f, 0.0f}, {-5.5f, 4.0f, -3.0f}, {5.5f, 18.0f, 8.0f}, 0, 28};
    parts[GoatModel::Head] = {
        {0.0f, 16.0f, 7.0f}, {-2.5f, -3.5f, 0.0f}, {2.5f, 3.5f, 10.0f}, 34, 46};
    parts[GoatModel::HornL] = {{0.0f, 16.0f, 7.0f}, {0.5f, 2.0f, 0.0f}, {2.5f, 9.0f, 2.0f}, 12, 55};
    parts[GoatModel::HornR] = {
        {0.0f, 16.0f, 7.0f}, {-2.5f, 2.0f, 0.0f}, {-0.5f, 9.0f, 2.0f}, 12, 55};
    parts[GoatModel::EarL] = {{0.0f, 16.0f, 7.0f}, {2.5f, 0.5f, 0.5f}, {5.5f, 2.5f, 1.5f}, 2, 61};
    parts[GoatModel::EarR] = {{0.0f, 16.0f, 7.0f}, {-5.5f, 0.5f, 0.5f}, {-2.5f, 2.5f, 1.5f}, 2, 61};
    parts[GoatModel::Goatee] = {
        {0.0f, 16.0f, 7.0f}, {0.0f, -10.0f, 3.0f}, {0.0f, -3.0f, 8.0f}, 23, 52};
    parts[GoatModel::RightHindLeg] = {
        {-4.5f, 10.0f, -4.0f}, {0.0f, -10.0f, -3.0f}, {3.0f, -4.0f, 0.0f}, 49, 29};
    parts[GoatModel::LeftHindLeg] = {
        {1.5f, 10.0f, -4.0f}, {0.0f, -10.0f, -3.0f}, {3.0f, -4.0f, 0.0f}, 36, 29};
    parts[GoatModel::RightFrontLeg] = {
        {-4.5f, 10.0f, 6.0f}, {0.0f, -10.0f, -3.0f}, {3.0f, 0.0f, 0.0f}, 35, 2};
    parts[GoatModel::LeftFrontLeg] = {
        {1.5f, 10.0f, 6.0f}, {0.0f, -10.0f, -3.0f}, {3.0f, 0.0f, 0.0f}, 49, 2};
    return parts;
}

// Baby goat (skin 64x64), read from goat_baby.png: body 6x5x9 (0,10), head 4x4x6 (0,0),
// horns 1x2x1 (20,0)/(24,0), beard 0x4x3 (0,7), legs 2x5x2 at (21,5) (29,5) (21,12) (29,12).
// Nothing is rotated at rest.
std::vector<ModelPart> babyParts() {
    std::vector<ModelPart> parts(GoatModel::BabyPartCount);
    parts[GoatModel::BabyBody] = {
        {0.0f, 4.5f, 0.0f}, {-3.0f, -0.5f, -4.5f}, {3.0f, 4.5f, 4.5f}, 0, 10};
    parts[GoatModel::BabyHead] = {
        {0.0f, 8.0f, 4.0f}, {-2.0f, -2.0f, -1.5f}, {2.0f, 2.0f, 4.5f}, 0, 0};
    parts[GoatModel::BabyHornL] = {
        {0.0f, 8.0f, 4.0f}, {0.5f, 2.0f, -0.5f}, {1.5f, 4.0f, 0.5f}, 20, 0};
    parts[GoatModel::BabyHornR] = {
        {0.0f, 8.0f, 4.0f}, {-1.5f, 2.0f, -0.5f}, {-0.5f, 4.0f, 0.5f}, 24, 0};
    parts[GoatModel::BabyBeard] = {
        {0.0f, 8.0f, 4.0f}, {0.0f, -6.0f, 1.5f}, {0.0f, -2.0f, 4.5f}, 0, 7};
    parts[GoatModel::BabyRightHindLeg] = {
        {-2.0f, 5.0f, -3.0f}, {-1.0f, -5.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 21, 5};
    parts[GoatModel::BabyLeftHindLeg] = {
        {2.0f, 5.0f, -3.0f}, {-1.0f, -5.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 29, 5};
    parts[GoatModel::BabyRightFrontLeg] = {
        {-2.0f, 5.0f, 3.0f}, {-1.0f, -5.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 21, 12};
    parts[GoatModel::BabyLeftFrontLeg] = {
        {2.0f, 5.0f, 3.0f}, {-1.0f, -5.0f, -1.0f}, {1.0f, 0.0f, 1.0f}, 29, 12};
    return parts;
}

} // namespace

namespace GoatModel {

bool initialize() {
    shutdown();
    constexpr const char* AdultPath = "assets/textures/entity/goat/goat.png";
    constexpr const char* BabyPath = "assets/textures/entity/goat/goat_baby.png";
    bool ok = true;
    adultModel = std::make_unique<SkinModel>(AdultPath, adultParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load goat skin '" << AdultPath << "'\n";
        adultModel.reset();
        ok = false;
    }
    babyModel = std::make_unique<SkinModel>(BabyPath, babyParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby goat skin '" << BabyPath << "'\n";
        babyModel.reset();
    }
    return ok;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}

const SkinModel* get() {
    return adultModel.get();
}

const SkinModel* getBaby() {
    return babyModel.get();
}

} // namespace GoatModel
