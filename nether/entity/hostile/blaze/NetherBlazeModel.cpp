#include "NetherBlazeModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

constexpr SkinSheet Sheet{64, 32};

constexpr SkinBox HeadBox{-4, -4, -4, 8, 8, 8, 0, 0, false};
constexpr SkinBox RodBox{0, 0, 0, 2, 8, 2, 0, 16, false};

} // namespace

std::vector<MobVertex> NetherBlazeModel::buildVertices(const BlazePose& p) {
    std::vector<MobVertex> out;
    out.reserve(13 * 36);

    const float s = p.scale > 0.0f ? p.scale : 1.0f;

    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    const float flash = std::clamp(p.hurtFlash, 0.0f, 1.0f);
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    const float dead = std::clamp(p.dying, 0.0f, 1.0f);
    r *= 1.0f - 0.5f * dead;
    g *= 1.0f - 0.5f * dead;
    b *= 1.0f - 0.5f * dead;
    // Heating up turns it red-orange.
    const float charge = std::clamp(p.charge, 0.0f, 1.0f);
    g *= 1.0f - 0.25f * charge;
    b *= 1.0f - 0.5f * charge;
    // A slow flicker: it glows.
    const float glow = 0.94f + 0.06f * std::sin(p.time * 11.0f);
    r *= glow;
    g *= glow;
    b *= glow;

    // The model's origin is 1.5 blocks above the feet and y points down.
    const Pose root = entityPose(p.position, p.heading, 0.0f, 0.0f)
        * Pose::translation(Vec3{0.0f, 1.5f * s, 0.0f})
        * Pose::rotationZ(ModelPi);

    appendSkinBox(out, HeadBox, root * Pose::part(Vec3{0.0f, 0.0f, 0.0f}, 0.0f, 0.0f, 0.0f),
                  Sheet, r, g, b, s);

    // Twelve rods orbit the head in three rings of four, like the original.
    const float ticks = p.spin * 20.0f;
    const float quarter = ModelPi * 0.5f;
    const float spread = 1.0f + 1.5f * dead;   // they drift apart while it dies
    const auto addRod = [&](float x, float y, float z) {
        appendSkinBox(out, RodBox,
                      root * Pose::part(Vec3{x * spread * s, y * s, z * spread * s}, 0.0f, 0.0f, 0.0f),
                      Sheet, r, g, b, s);
    };
    for (int i = 0; i < 4; ++i) {
        const float angle = ticks * ModelPi * -0.1f + static_cast<float>(i) * quarter;
        addRod(std::cos(angle) * 9.0f,
               -2.0f + std::cos(static_cast<float>(i * 2) + ticks * 0.25f),
               std::sin(angle) * 9.0f);
    }
    for (int j = 4; j < 8; ++j) {
        const float angle = ModelPi * 0.25f + ticks * ModelPi * 0.03f
            + static_cast<float>(j - 4) * quarter;
        addRod(std::cos(angle) * 7.0f,
               2.0f + std::cos(static_cast<float>(j * 2) + ticks * 0.25f),
               std::sin(angle) * 7.0f);
    }
    for (int k = 8; k < 12; ++k) {
        const float angle = 0.47123894f + ticks * ModelPi * -0.05f
            + static_cast<float>(k - 8) * quarter;
        addRod(std::cos(angle) * 5.0f,
               11.0f + std::cos(static_cast<float>(k) * 1.5f + ticks * 0.5f),
               std::sin(angle) * 5.0f);
    }

    // Self-lit: the same colour everywhere, no shading by face direction.
    for (MobVertex& vertex : out) {
        vertex.r = r;
        vertex.g = g;
        vertex.b = b;
    }
    return out;
}

} // namespace nether
