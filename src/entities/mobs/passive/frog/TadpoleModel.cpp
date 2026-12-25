#include "entities/mobs/passive/frog/TadpoleModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::unique_ptr<SkinModel> tadpoleModel;
std::unique_ptr<SkinModel> spawnModel;

ModelPart make(Vec3 pivot, Vec3 boxMin, Vec3 boxMax, int u, int v) {
    return ModelPart{pivot, boxMin, boxMax, u, v};
}

// Vanilla: body pivot (0,22,-3) box (-1.5,-1,0)-(1.5,1,3), tail pivot (0,22,0) box
// (0,-1,0)-(0,1,7), both texOffs (0,0). Converted (y' = 24 - y, z' = -z): the head points to +z.
std::vector<ModelPart> tadpoleParts() {
    std::vector<ModelPart> parts(TadpoleModel::PartCount);
    parts[TadpoleModel::Body] =
        make({0.0f, 2.0f, 3.0f}, {-1.5f, -1.0f, -3.0f}, {1.5f, 1.0f, 0.0f}, 0, 0);
    parts[TadpoleModel::Tail] =
        make({0.0f, 2.0f, 0.0f}, {0.0f, -1.0f, -7.0f}, {0.0f, 1.0f, 0.0f}, 0, 0);
    return parts;
}

// A 16 x 16 mat lying on the water. The top face of a box reads its texture from (u + depth, v),
// so u = -16 puts the whole 16 x 16 texture on it. The box is a fifth of a pixel thick.
std::vector<ModelPart> spawnParts() {
    return {make({0.0f, 0.0f, 0.0f}, {-8.0f, 0.0f, -8.0f}, {8.0f, 0.2f, 8.0f}, -16, 0)};
}

} // namespace

namespace TadpoleModel {

bool initialize() {
    shutdown();
    const char* tadpolePath = "assets/textures/entity/tadpole/tadpole.png";
    const char* spawnPath = "assets/textures/blocks/frogspawn.png";
    tadpoleModel = std::make_unique<SkinModel>(tadpolePath, tadpoleParts(), PixelScale);
    if (!tadpoleModel->isValid()) {
        std::cerr << "Could not load tadpole skin '" << tadpolePath << "'\n";
        tadpoleModel.reset();
    }
    spawnModel = std::make_unique<SkinModel>(spawnPath, spawnParts(), PixelScale);
    if (!spawnModel->isValid()) {
        std::cerr << "Could not load frogspawn texture '" << spawnPath << "'\n";
        spawnModel.reset();
    }
    return tadpoleModel != nullptr || spawnModel != nullptr;
}

void shutdown() {
    tadpoleModel.reset();
    spawnModel.reset();
}

const SkinModel* get() {
    return tadpoleModel.get();
}
const SkinModel* getSpawn() {
    return spawnModel.get();
}

} // namespace TadpoleModel
