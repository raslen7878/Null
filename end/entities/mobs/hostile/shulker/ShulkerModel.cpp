#include "ShulkerModel.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

// The original shulker model (y down, feet at y = 24).
constexpr SkinBox Base{-8, -8, -8, 16, 8, 16, 0, 28, false};
constexpr SkinBox Lid{-8, -16, -8, 16, 12, 16, 0, 0, false};
constexpr SkinBox Head{-3, 0, -3, 6, 6, 6, 0, 52, false};

}

void buildShulkerVertices(const Shulker& shulker, bool textured, std::vector<SkinVertex>& out) {
    float r = textured ? 1.0f : 0.59f;
    float g = textured ? 1.0f : 0.42f;
    float b = textured ? 1.0f : 0.61f;
    const float flash = shulker.hurtFlash();
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;

    const std::size_t firstVertex = out.size();
    const Vec3 centre = shulker.position();
    const Pose root = shulkerRootPose(shulker.attach(), centre);

    // The lid rises and turns as it opens, and bobs a little once it is wide open.
    const float peek = shulker.peek();
    const float f1 = (0.5f + peek) * Pi;
    const float f2 = -1.0f + std::sin(f1);
    const float bob = f1 > Pi ? std::sin(shulker.animationTime() * 2.0f) * 0.7f : 0.0f;
    const float lidY = 16.0f + std::sin(f1) * 8.0f + bob;
    const float lidTurn = peek > 0.3f ? f2 * f2 * f2 * f2 * Pi * 0.125f : 0.0f;

    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, ShulkerSheet, r, g, b);
    };
    put(root * Pose::part(Vec3{0.0f, 24.0f, 0.0f}, 0.0f, 0.0f, 0.0f), Base);
    put(root * Pose::part(Vec3{0.0f, lidY, 0.0f}, 0.0f, lidTurn, 0.0f), Lid);
    put(root * Pose::part(Vec3{0.0f, 12.0f, 0.0f}, shulker.headPitch(), shulker.headYaw(), 0.0f), Head);

    // Dying: it squashes down onto its wall.
    const float progress = shulker.dyingProgress();
    if (progress > 0.0f) {
        const float scale = std::max(0.0f, 1.0f - progress);
        const Vec3 lid = shulkerLidDirection(shulker.attach());
        const Vec3 wall{centre.x - lid.x * 0.5f, centre.y - lid.y * 0.5f, centre.z - lid.z * 0.5f};
        for (std::size_t i = firstVertex; i < out.size(); ++i) {
            out[i].x = wall.x + (out[i].x - wall.x) * scale;
            out[i].y = wall.y + (out[i].y - wall.y) * scale;
            out[i].z = wall.z + (out[i].z - wall.z) * scale;
        }
    }
}

void buildShulkerBulletVertices(const ShulkerBullet& bullet, bool textured, std::vector<SkinVertex>& out) {
    const float r = textured ? 1.0f : 0.85f;
    const float g = textured ? 1.0f : 0.8f;
    const float b = textured ? 1.0f : 0.95f;
    constexpr SkinBox PlaneZ{-4, -4, -1, 8, 8, 2, 0, 0, false};
    constexpr SkinBox PlaneX{-1, -4, -4, 2, 8, 8, 0, 10, false};
    constexpr SkinBox PlaneY{-4, -1, -4, 8, 2, 8, 20, 0, false};
    const std::size_t firstVertex = out.size();
    const Vec3 centre = bullet.position();
    const float spin = bullet.age();
    const Pose root = Pose::translation(centre) * Pose::rotationY(spin * 3.0f) * Pose::rotationX(spin * 2.2f);
    appendSkinBox(out, PlaneZ, root, ShulkerBulletSheet, r, g, b);
    appendSkinBox(out, PlaneX, root, ShulkerBulletSheet, r, g, b);
    appendSkinBox(out, PlaneY, root, ShulkerBulletSheet, r, g, b);
    // The original draws it at half size.
    for (std::size_t i = firstVertex; i < out.size(); ++i) {
        out[i].x = centre.x + (out[i].x - centre.x) * 0.6f;
        out[i].y = centre.y + (out[i].y - centre.y) * 0.6f;
        out[i].z = centre.z + (out[i].z - centre.z) * 0.6f;
    }
}

}
