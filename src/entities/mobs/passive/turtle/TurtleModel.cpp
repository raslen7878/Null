#include "entities/mobs/passive/turtle/TurtleModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> model;
constexpr float PixelScale = 1.0f / 16.0f;

// Minecraft model coordinates (y down, faces -Z) -> this engine (y up, faces +Z):
// y' = 24 - y, z' = -z. (px, py, pz) is the ABSOLUTE pivot, the box is relative to it.
// An X rotation keeps its sign (same as the pig body).
ModelPart mcPart(float px, float py, float pz, float x, float y, float z, float w, float h, float d,
                 int u, int v, int parent = -1) {
    ModelPart part{};
    part.pivot = Vec3{px, 24.0f - py, -pz};
    part.boxMin = Vec3{x, -(y + h), -(z + d)};
    part.boxMax = Vec3{x + w, -y, -z};
    part.u = u;
    part.v = v;
    part.parent = parent;
    return part;
}

std::vector<ModelPart> turtleParts() {
    std::vector<ModelPart> parts(TurtleModel::PartCount);
    using namespace TurtleModel;
    parts[Head] = mcPart(0, 19, -10, -3, -1, -3, 6, 5, 6, 3, 0);
    // The shell and the belly are two boxes of the same "body" part (pivot (0,11,-10),
    // rotated 90 degrees around X by the draw code).
    parts[Shell] = mcPart(0, 11, -10, -9.5f, 3, -10, 19, 20, 6, 7, 37);
    parts[Belly] = mcPart(0, 11, -10, -5.5f, 3, -13, 11, 18, 3, 31, 1);
    parts[RightHindLeg] = mcPart(-3.5f, 22, 11, -2, 0, 0, 4, 1, 10, 1, 23);
    parts[LeftHindLeg] = mcPart(3.5f, 22, 11, -2, 0, 0, 4, 1, 10, 1, 12);
    parts[RightFrontLeg] = mcPart(-5, 21, -4, -13, 0, -2, 13, 1, 5, 27, 30);
    parts[LeftFrontLeg] = mcPart(5, 21, -4, 0, 0, -2, 13, 1, 5, 27, 24);
    return parts;
}

} // namespace

namespace TurtleModel {

bool initialize() {
    shutdown();
    model = std::make_unique<SkinModel>("assets/textures/entity/turtle/turtle.png", turtleParts(),
                                        PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load turtle skin 'assets/textures/entity/turtle/turtle.png'\n";
        model.reset();
    }
    return model != nullptr;
}

void shutdown() {
    model.reset();
}

const SkinModel* get() {
    return model.get();
}

} // namespace TurtleModel
