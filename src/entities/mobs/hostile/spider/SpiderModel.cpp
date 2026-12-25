#include "entities/mobs/hostile/spider/SpiderModel.hpp"

#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
std::unique_ptr<SkinModel> caveModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Vanilla spider proportions (skin 64x32; +Z is forward, -X is the spider's right).
// The body floats 9 pixels above the ground. Every leg is a 16x2x2 stick that starts
// at the body; Spider::draw tilts it down so that the tip touches the floor.
constexpr float BodyHeight = 9.0f;

ModelPart rightLeg(float z) {
    return {{-4.0f, BodyHeight, z}, {-15.0f, -1.0f, -1.0f}, {1.0f, 1.0f, 1.0f}, 18, 0};
}

ModelPart leftLeg(float z) {
    return {{4.0f, BodyHeight, z}, {-1.0f, -1.0f, -1.0f}, {15.0f, 1.0f, 1.0f}, 18, 0};
}

std::vector<ModelPart> buildParts() {
    std::vector<ModelPart> parts(SpiderModel::PartCount);
    using namespace SpiderModel;

    // Head in FRONT of the neck (z 3..11), abdomen BEHIND it (z -15..-3).
    parts[Head] = {{0.0f, BodyHeight, 3.0f}, {-4.0f, -4.0f, 0.0f}, {4.0f, 4.0f, 8.0f}, 32, 4};
    parts[Thorax] = {{0.0f, BodyHeight, 0.0f}, {-3.0f, -3.0f, -3.0f}, {3.0f, 3.0f, 3.0f}, 0, 0};
    parts[Abdomen] = {{0.0f, BodyHeight, -9.0f}, {-5.0f, -4.0f, -6.0f}, {5.0f, 4.0f, 6.0f}, 0, 12};

    parts[FrontRightLeg] = rightLeg(1.0f);
    parts[FrontLeftLeg] = leftLeg(1.0f);
    parts[MidFrontRightLeg] = rightLeg(0.0f);
    parts[MidFrontLeftLeg] = leftLeg(0.0f);
    parts[MidBackRightLeg] = rightLeg(-1.0f);
    parts[MidBackLeftLeg] = leftLeg(-1.0f);
    parts[BackRightLeg] = rightLeg(-2.0f);
    parts[BackLeftLeg] = leftLeg(-2.0f);
    return parts;
}

} // namespace

namespace SpiderModel {

bool initialize() {
    model = std::make_unique<SkinModel>("assets/textures/entity/spider/spider.png", buildParts(),
                                        PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the spider skin\n";
        model.reset();
        return false;
    }

    // The cave spider is optional: if its skin is missing the game still starts.
    caveModel = std::make_unique<SkinModel>("assets/textures/entity/spider/cave_spider.png",
                                            buildParts(), PixelScale);
    if (!caveModel->isValid()) {
        std::cerr << "Could not load the cave spider skin (cave spiders will be invisible)\n";
        caveModel.reset();
    }
    return true;
}

void shutdown() {
    model.reset();
    caveModel.reset();
}

const SkinModel* get(bool cave) {
    return cave ? caveModel.get() : model.get();
}

} // namespace SpiderModel
