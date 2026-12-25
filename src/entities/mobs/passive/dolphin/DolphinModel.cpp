#include "entities/mobs/passive/dolphin/DolphinModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace {

std::unique_ptr<SkinModel> adultModel;
std::unique_ptr<SkinModel> babyModel;
constexpr float PixelScale = 1.0f / 16.0f;

// Builds a part from Minecraft model coordinates (y down, model faces -Z), converted to
// this engine (y up, faces +Z): y' = 24 - y, z' = -z.
// (px, py, pz) is the ABSOLUTE pivot in Minecraft coordinates (the sum of the offsets of the
// part and of all its parents); (x, y, z, w, h, d) is the box relative to that pivot.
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

std::vector<ModelPart> dolphinParts() {
    std::vector<ModelPart> parts(DolphinModel::PartCount);
    using namespace DolphinModel;
    // body: pivot (0, 22, -5)
    parts[Body] = mcPart(0, 22, -5, -4, -7, 0, 8, 7, 13, 22, 0);
    // fins: back fin has no offset (hinge = body pivot), side fins are body + (+-2,-2,4)
    parts[BackFin] = mcPart(0, 22, -5, -0.5f, 0, 8, 1, 4, 5, 51, 0, Body);
    parts[LeftFin] = mcPart(2, 20, -1, -0.5f, -4, 0, 1, 4, 7, 48, 20, Body);
    parts[RightFin] = mcPart(-2, 20, -1, -0.5f, -4, 0, 1, 4, 7, 48, 20, Body);
    // tail: body + (0,-2.5,11); tail fin: tail + (0,0,9)
    parts[Tail] = mcPart(0, 19.5f, 6, -2, -2.5f, 0, 4, 5, 11, 0, 19, Body);
    parts[TailFin] = mcPart(0, 19.5f, 15, -5, -0.5f, 0, 10, 1, 6, 19, 20, Tail);
    // head: body + (0,-4,-3); nose shares the head pivot
    parts[Head] = mcPart(0, 18, -8, -4, -3, -3, 8, 7, 6, 0, 0, Body);
    parts[Nose] = mcPart(0, 18, -8, -1, 2, -7, 2, 2, 4, 0, 13, Head);
    return parts;
}

} // namespace

namespace DolphinModel {

bool initialize() {
    shutdown();
    adultModel = std::make_unique<SkinModel>("assets/textures/entity/dolphin/dolphin.png",
                                             dolphinParts(), PixelScale);
    if (!adultModel->isValid()) {
        std::cerr << "Could not load dolphin skin "
                     "'assets/textures/entity/dolphin/dolphin.png'\n";
        adultModel.reset();
    }
    babyModel = std::make_unique<SkinModel>("assets/textures/entity/dolphin/dolphin_baby.png",
                                            dolphinParts(), PixelScale);
    if (!babyModel->isValid()) {
        std::cerr << "Could not load baby dolphin skin "
                     "'assets/textures/entity/dolphin/dolphin_baby.png'\n";
        babyModel.reset();
    }
    return adultModel != nullptr;
}

void shutdown() {
    adultModel.reset();
    babyModel.reset();
}

const SkinModel* get(bool baby) {
    if (baby && babyModel != nullptr)
        return babyModel.get();
    return adultModel.get();
}

} // namespace DolphinModel
