#include "entities/mobs/passive/axolotl/AxolotlModel.hpp"

#include <array>
#include <iostream>
#include <memory>
#include <string>
#include <vector>

namespace {

std::array<std::unique_ptr<SkinModel>, AxolotlModel::VariantCount> models;
constexpr float PixelScale = 1.0f / 16.0f;

constexpr const char* SkinPaths[AxolotlModel::VariantCount] = {
    "assets/textures/entity/axolotl/axolotl_lucy.png",
    "assets/textures/entity/axolotl/axolotl_wild.png",
    "assets/textures/entity/axolotl/axolotl_gold.png",
    "assets/textures/entity/axolotl/axolotl_cyan.png",
    "assets/textures/entity/axolotl/axolotl_blue.png",
};

// Builds a part from Minecraft model coordinates (y down, model faces -Z), converted to
// this engine (y up, faces +Z): y' = 24 - y, z' = -z.
// (px, py, pz) is the ABSOLUTE pivot in Minecraft coordinates (the sum of the offsets of the
// part and of all its parents); (x, y, z, w, h, d) is the box relative to that pivot.
// Several boxes are flat (0 thick): both sides are drawn (no face culling) and the empty half of
// the skin region is cut away by the alpha test.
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

std::vector<ModelPart> axolotlParts() {
    std::vector<ModelPart> parts(AxolotlModel::PartCount);
    using namespace AxolotlModel;
    // body (0,20,5): 8x4x10 box + a flat dorsal fin on top
    parts[Body] = mcPart(0, 20, 5, -4, -2, -9, 8, 4, 10, 0, 11);
    parts[DorsalFin] = mcPart(0, 20, 5, 0, -3, -8, 0, 5, 9, 2, 17, Body);
    // tail: body + (0,0,1), flat 5 high x 12 long
    parts[Tail] = mcPart(0, 20, 6, 0, -3, 0, 0, 5, 12, 2, 19, Body);
    // head: body + (0,0,-9)
    parts[Head] = mcPart(0, 20, -4, -4, -3, -5, 8, 5, 5, 0, 1, Body);
    // gills: head + offsets (flat planes). "Left" / "right" are Mojang's names.
    parts[TopGills] = mcPart(0, 17, -5, -4, -3, 0, 8, 3, 0, 3, 37, Head);
    parts[LeftGills] = mcPart(-4, 20, -5, -3, -5, 0, 3, 7, 0, 0, 40, Head);
    parts[RightGills] = mcPart(4, 20, -5, 0, -5, 0, 3, 7, 0, 11, 40, Head);
    // legs: flat 3 wide x 5 long, body + (+-3.5, 1, -1) hind and (+-3.5, 1, -8) front
    parts[RightHindLeg] = mcPart(-3.5f, 21, 4, -1, 0, 0, 3, 5, 0, 2, 13, Body);
    parts[LeftHindLeg] = mcPart(3.5f, 21, 4, -2, 0, 0, 3, 5, 0, 2, 13, Body);
    parts[RightFrontLeg] = mcPart(-3.5f, 21, -3, -1, 0, 0, 3, 5, 0, 2, 13, Body);
    parts[LeftFrontLeg] = mcPart(3.5f, 21, -3, -2, 0, 0, 3, 5, 0, 2, 13, Body);
    return parts;
}

} // namespace

namespace AxolotlModel {

bool initialize() {
    shutdown();
    bool any = false;
    for (int index = 0; index < VariantCount; ++index) {
        models[static_cast<std::size_t>(index)] =
            std::make_unique<SkinModel>(SkinPaths[index], axolotlParts(), PixelScale);
        if (!models[static_cast<std::size_t>(index)]->isValid()) {
            std::cerr << "Could not load axolotl skin '" << SkinPaths[index] << "'\n";
            models[static_cast<std::size_t>(index)].reset();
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
    if (model != nullptr)
        return model;
    for (const auto& other : models) { // a missing skin falls back to any loaded one
        if (other != nullptr)
            return other.get();
    }
    return nullptr;
}

} // namespace AxolotlModel
