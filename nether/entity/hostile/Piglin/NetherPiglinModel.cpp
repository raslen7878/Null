#include "NetherPiglinModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

// The vanilla Piglin model on its 64x64 skin (pixels, y pointing down).
constexpr SkinSheet Sheet{64, 64};

constexpr SkinBox HeadBox{-5, -8, -4, 10, 8, 8, 0, 0, false};
constexpr SkinBox SnoutBox{-2, -4, -5, 4, 4, 1, 31, 1, false};
constexpr SkinBox LeftTuskBox{2, -2, -5, 1, 2, 1, 2, 4, false};
constexpr SkinBox RightTuskBox{-3, -2, -5, 1, 2, 1, 2, 0, false};
constexpr SkinBox LeftEarBox{0, 0, -2, 1, 5, 4, 51, 6, false};
constexpr SkinBox RightEarBox{-1, 0, -2, 1, 5, 4, 39, 6, false};
constexpr SkinBox BodyBox{-4, 0, -2, 8, 12, 4, 16, 16, false};
constexpr SkinBox RightArmBox{-3, -2, -2, 4, 12, 4, 40, 16, false};
constexpr SkinBox LeftArmBox{-1, -2, -2, 4, 12, 4, 32, 48, false};
constexpr SkinBox RightLegBox{-2, 0, -2, 4, 12, 4, 0, 16, false};
constexpr SkinBox LeftLegBox{-2, 0, -2, 4, 12, 4, 16, 48, false};

} // namespace

std::vector<MobVertex> NetherPiglinModel::buildVertices(const PiglinPose& p) {
    std::vector<MobVertex> out;
    out.reserve(11 * 36);

    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    const float flash = std::clamp(p.hurtFlash, 0.0f, 1.0f);
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    if (p.dying) {
        g *= 0.6f;
        b *= 0.6f;
    }

    // Feet are 24 px below the model origin and y points down: lift the model
    // and flip it upright, then lay it on its side when it dies.
    const Pose root = entityPose(p.position, p.heading, 0.0f,
                                 p.fall * ModelPi * 0.5f)
        * Pose::translation(Vec3{0.0f, 24.0f / 16.0f, 0.0f})
        * Pose::rotationZ(ModelPi);

    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, Sheet, r, g, b);
    };

    // --- head: follows the player, ears wiggle -------------------------------
    const float earTime = p.time * 2.0f + p.walkPhase * 0.5f;
    const float earWiggle = 0.08f + p.walkAmount * 0.4f;
    const Pose head = root * Pose::part(Vec3{0.0f, 0.0f, 0.0f},
                                        -p.headPitch, p.headYaw, 0.0f);
    put(head, HeadBox);
    put(head, SnoutBox);
    put(head, LeftTuskBox);
    put(head, RightTuskBox);
    put(head * Pose::part(Vec3{4.5f, -6.0f, 0.0f}, 0.0f, 0.0f,
                          -ModelPi / 6.0f - std::cos(earTime * 1.2f) * earWiggle),
        LeftEarBox);
    put(head * Pose::part(Vec3{-4.5f, -6.0f, 0.0f}, 0.0f, 0.0f,
                          ModelPi / 6.0f + std::cos(earTime) * earWiggle),
        RightEarBox);

    // --- body ---------------------------------------------------------------
    put(root, BodyBox);

    // --- limbs: arms swing against the legs ------------------------------------
    const float stride = std::sin(p.walkPhase) * p.walkAmount;
    const float legSwing = 0.9f * stride;
    const float armSwing = 0.7f * stride;

    // A swing with the right arm: it goes up and forward, then comes back.
    const float attack = std::clamp(p.attackProgress, 0.0f, 1.0f);
    const float lunge = std::sin(attack * ModelPi) * 2.1f;

    // Arms hang with a slow breathing sway.
    const float sway = std::cos(p.time * 1.8f) * 0.05f + 0.05f;

    put(root * Pose::part(Vec3{-5.0f, 2.0f, 0.0f},
                          -armSwing - lunge, 0.0f, sway),
        RightArmBox);
    put(root * Pose::part(Vec3{5.0f, 2.0f, 0.0f},
                          armSwing - lunge * 0.4f, 0.0f, -sway),
        LeftArmBox);
    put(root * Pose::part(Vec3{-1.9f, 12.0f, 0.0f}, legSwing, 0.0f, 0.0f),
        RightLegBox);
    put(root * Pose::part(Vec3{1.9f, 12.0f, 0.0f}, -legSwing, 0.0f, 0.0f),
        LeftLegBox);

    return out;
}

std::vector<MobVertex> NetherPiglinModel::buildVertices(
    Vec3 feetPosition, float yawDegrees, float walkPhase) {
    PiglinPose pose;
    pose.position = feetPosition;
    pose.heading = yawDegrees * ModelPi / 180.0f;
    pose.walkPhase = walkPhase;
    pose.walkAmount = walkPhase != 0.0f ? 1.0f : 0.0f;
    return buildVertices(pose);
}

} // namespace nether
