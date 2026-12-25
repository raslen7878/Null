#include "DragonHeadModel.hpp"

#include <cmath>

namespace end_dim {
namespace {

// The head of the original dragon model (y down, the snout points to -z).
constexpr SkinBox UpperLip{-6, -1, -24, 12, 5, 16, 176, 44, false};
constexpr SkinBox UpperHead{-8, -8, -10, 16, 16, 16, 112, 30, false};
constexpr SkinBox ScaleRight{-5, -12, -4, 2, 4, 6, 0, 0, true};
constexpr SkinBox ScaleLeft{3, -12, -4, 2, 4, 6, 0, 0, false};
constexpr SkinBox NostrilRight{-5, -3, -22, 2, 2, 4, 112, 0, true};
constexpr SkinBox NostrilLeft{3, -3, -22, 2, 2, 4, 112, 0, false};
constexpr SkinBox Jaw{-6, 0, -16, 12, 4, 16, 176, 65, false};

constexpr float SkullScale = 0.75f;   // a dragon head block is drawn smaller than the model

}

void buildDragonHeadVertices(const DragonHeadBlock& head, bool textured, std::vector<SkinVertex>& out) {
    const float shade = textured ? 1.0f : 0.25f;
    const Vec3 anchor = head.anchor();
    const int facing = head.facing();
    const float dx = facing == 0 ? 1.0f : (facing == 1 ? -1.0f : 0.0f);
    const float dz = facing == 2 ? 1.0f : (facing == 3 ? -1.0f : 0.0f);
    // The model looks along -z: turn it to look along (dx, dz), and stand it up (y down -> y up).
    const Pose root = Pose::translation(anchor) * Pose::rotationY(std::atan2(-dx, -dz))
        * Pose::rotationZ(Pi);

    const std::size_t firstVertex = out.size();
    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, DragonHeadSheet, shade, shade, shade);
    };
    put(root, UpperLip);
    put(root, UpperHead);
    put(root, ScaleRight);
    put(root, ScaleLeft);
    put(root, NostrilRight);
    put(root, NostrilLeft);
    // The jaw hangs a little open, like a dragon head that is not powered.
    put(root * Pose::part(Vec3{0.0f, 4.0f, -8.0f}, 0.2f, 0.0f, 0.0f), Jaw);

    for (std::size_t i = firstVertex; i < out.size(); ++i) {
        out[i].x = anchor.x + (out[i].x - anchor.x) * SkullScale;
        out[i].y = anchor.y + (out[i].y - anchor.y) * SkullScale;
        out[i].z = anchor.z + (out[i].z - anchor.z) * SkullScale;
    }
}

}
