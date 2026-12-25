#include "entities/mobs/passive/frog/FrogModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <vector>

namespace {

constexpr float PixelScale = 1.0f / 16.0f;
std::array<std::unique_ptr<SkinModel>, 3> models;

ModelPart make(Vec3 pivot, Vec3 boxMin, Vec3 boxMax, int u, int v, int parent = -1,
               float inflate = 0.0f) {
    ModelPart part{pivot, boxMin, boxMax, u, v};
    part.parent = parent;
    part.inflate = inflate;
    return part;
}

// Converted from the vanilla model (y' = 24 - y, z' = 0.5 - z, x unchanged): y up, feet on
// y = 0, the face looks towards +z, the body is centred on the entity position.
//   body 7x3x9 (3,1)   head 7x3x9 (0,13)   eyes 3x2x3 (0,0) (0,5)
//   arms 2x3x3 (0,38) (0,32)   legs 3x3x4 (0,25) (14,25)
//   hand / foot pads 8x0x8: (2,40) (18,40) / (18,32) (2,32)
std::vector<ModelPart> makeParts() {
    using namespace FrogModel;
    constexpr float Pad = 0.02f; // the flat pads sit just above the ground
    std::vector<ModelPart> parts(PartCount);
    parts[Body] = make({0.0f, 2.0f, -3.5f}, {-3.5f, -1.0f, -1.0f}, {3.5f, 2.0f, 8.0f}, 3, 1);
    parts[Head] =
        make({0.0f, 4.0f, -2.5f}, {-3.5f, -1.0f, -2.0f}, {3.5f, 2.0f, 7.0f}, 0, 13, Body, 0.05f);
    parts[RightEye] =
        make({0.0f, 4.0f, -2.5f}, {-3.5f, 2.0f, 3.0f}, {-0.5f, 4.0f, 6.0f}, 0, 0, Head);
    parts[LeftEye] = make({0.0f, 4.0f, -2.5f}, {0.5f, 2.0f, 3.0f}, {3.5f, 4.0f, 6.0f}, 0, 5, Head);
    parts[RightArm] =
        make({-4.0f, 3.0f, 3.0f}, {-1.0f, -3.0f, -2.0f}, {1.0f, 0.0f, 1.0f}, 0, 38, Body);
    parts[LeftArm] =
        make({4.0f, 3.0f, 3.0f}, {-1.0f, -3.0f, -2.0f}, {1.0f, 0.0f, 1.0f}, 0, 32, Body);
    parts[RightHand] =
        make({-4.0f, 0.0f, 3.0f}, {-4.0f, Pad, -3.0f}, {4.0f, Pad, 5.0f}, 2, 40, RightArm);
    parts[LeftHand] =
        make({4.0f, 0.0f, 4.0f}, {-4.0f, Pad, -4.0f}, {4.0f, Pad, 4.0f}, 18, 40, LeftArm);
    parts[RightLeg] = make({-3.5f, 3.0f, -3.5f}, {-2.0f, -3.0f, -2.0f}, {1.0f, 0.0f, 2.0f}, 0, 25);
    parts[LeftLeg] = make({3.5f, 3.0f, -3.5f}, {-1.0f, -3.0f, -2.0f}, {2.0f, 0.0f, 2.0f}, 14, 25);
    parts[RightFoot] =
        make({-5.5f, 0.0f, -3.5f}, {-4.0f, Pad, -4.0f}, {4.0f, Pad, 4.0f}, 18, 32, RightLeg);
    parts[LeftFoot] =
        make({5.5f, 0.0f, -3.5f}, {-4.0f, Pad, -4.0f}, {4.0f, Pad, 4.0f}, 2, 32, LeftLeg);
    return parts;
}

} // namespace

namespace FrogModel {

bool initialize() {
    shutdown();
    const char* paths[3] = {
        "assets/textures/entity/frog/frog_temperate.png",
        "assets/textures/entity/frog/frog_warm.png",
        "assets/textures/entity/frog/frog_cold.png",
    };
    bool any = false;
    for (std::size_t index = 0; index < models.size(); ++index) {
        models[index] = std::make_unique<SkinModel>(paths[index], makeParts(), PixelScale);
        if (!models[index]->isValid()) {
            std::cerr << "Could not load frog skin '" << paths[index] << "'\n";
            models[index].reset();
        } else {
            any = true;
        }
    }
    return any;
}

void shutdown() {
    for (auto& model : models)
        model.reset();
}

const SkinModel* get(Variant variant) {
    const SkinModel* model = models[static_cast<std::size_t>(variant)].get();
    return model != nullptr ? model : models[0].get();
}

} // namespace FrogModel
