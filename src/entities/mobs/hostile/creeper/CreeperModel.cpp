#include "entities/mobs/hostile/creeper/CreeperModel.hpp"

#include <iostream>
#include <memory>
#include <utility>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// Vanilla creeper (skin 64x32). Everything is in pixels, +Z is forward, -X is its right.
//   legs 0..6   body 6..18   head 18..26 (pixels above the ground)
ModelPart leg(float x, float z) {
    return {{x, 6.0f, z}, {-2.0f, -6.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 0, 16};
}

} // namespace

namespace CreeperModel {

bool initialize() {
    std::vector<ModelPart> parts(PartCount);
    parts[Head] = {{0.0f, 18.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0};
    parts[Body] = {{0.0f, 18.0f, 0.0f}, {-4.0f, -12.0f, -2.0f}, {4.0f, 0.0f, 2.0f}, 16, 16};
    parts[FrontRightLeg] = leg(-2.0f, 4.0f);
    parts[FrontLeftLeg] = leg(2.0f, 4.0f);
    parts[BackRightLeg] = leg(-2.0f, -4.0f);
    parts[BackLeftLeg] = leg(2.0f, -4.0f);

    model = std::make_unique<SkinModel>("assets/textures/entity/creeper/creeper.png",
                                        std::move(parts), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the creeper skin\n";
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

} // namespace CreeperModel
