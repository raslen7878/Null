#include "entities/mobs/hostile/slime/SlimeModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::unique_ptr<SkinModel> innerModel;
std::unique_ptr<SkinModel> outerModel;

// y up, feet on y = 0, the face looks towards +z (the vanilla model with y' = 24 - y, z' = -z).
//   outer shell 8x8x8 at (0,0)      inner body 6x6x6 at (0,16)
//   eyes 2x2x2 at (32,0) and (32,4) mouth 1x1x1 at (32,8)
std::vector<ModelPart> innerParts() {
    const Vec3 origin{0.0f, 0.0f, 0.0f};
    std::vector<ModelPart> parts;
    parts.push_back({origin, {-3.0f, 1.0f, -3.0f}, {3.0f, 7.0f, 3.0f}, 0, 16});
    parts.push_back({origin, {-3.25f, 4.0f, 1.5f}, {-1.25f, 6.0f, 3.5f}, 32, 0});
    parts.push_back({origin, {1.25f, 4.0f, 1.5f}, {3.25f, 6.0f, 3.5f}, 32, 4});
    parts.push_back({origin, {0.0f, 2.0f, 2.5f}, {1.0f, 3.0f, 3.5f}, 32, 8});
    return parts;
}

std::vector<ModelPart> outerParts() {
    std::vector<ModelPart> parts;
    parts.push_back({{0.0f, 0.0f, 0.0f}, {-4.0f, 0.0f, -4.0f}, {4.0f, 8.0f, 4.0f}, 0, 0});
    return parts;
}

} // namespace

namespace SlimeModel {

bool initialize() {
    shutdown();
    const char* path = "assets/textures/entity/slime/slime.png";
    innerModel = std::make_unique<SkinModel>(path, innerParts(), PixelScale);
    outerModel = std::make_unique<SkinModel>(path, outerParts(), PixelScale);
    if (!innerModel->isValid() || !outerModel->isValid()) {
        std::cerr << "Could not load slime skin '" << path << "'\n";
        shutdown();
        return false;
    }
    return true;
}

void shutdown() {
    innerModel.reset();
    outerModel.reset();
}

const SkinModel* inner() {
    return innerModel.get();
}
const SkinModel* outer() {
    return outerModel.get();
}

} // namespace SlimeModel
