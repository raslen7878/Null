#include "NetherHoglinModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

// The vanilla Hoglin model on its 128x64 skin (pixels, y pointing down).
constexpr SkinSheet Sheet{128, 64};

constexpr SkinBox BodyBox{-8, -7, -13, 16, 14, 26, 1, 1, false};
constexpr SkinBox ManeBox{0, 0, -9, 0, 10, 19, 90, 33, false, 0.001f};
constexpr SkinBox HeadBox{-7, -3, -19, 14, 6, 19, 61, 1, false};
constexpr SkinBox RightEarBox{-6, -1, 0, 6, 1, 4, 1, 1, false};
constexpr SkinBox LeftEarBox{0, -1, 0, 6, 1, 4, 1, 6, false};
constexpr SkinBox RightHornBox{-1, -11, -1, 2, 11, 2, 10, 13, false};
constexpr SkinBox LeftHornBox{-1, -11, -1, 2, 11, 2, 1, 13, false};
constexpr SkinBox RightFrontLegBox{-3, 0, -3, 6, 14, 6, 66, 42, false};
constexpr SkinBox LeftFrontLegBox{-3, 0, -3, 6, 14, 6, 41, 42, false};
constexpr SkinBox RightHindLegBox{-2.5f, 0, -2.5f, 5, 11, 5, 21, 45, false};
constexpr SkinBox LeftHindLegBox{-2.5f, 0, -2.5f, 5, 11, 5, 0, 45, false};

constexpr float HeadTilt = 0.7f;   // the head hangs about 17 degrees down

} // namespace

std::vector<MobVertex> NetherHoglinModel::buildVertices(const HoglinPose& p) {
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

    // Feet are 24 px below the model origin and y points down.
    const Pose root = entityPose(p.position, p.heading, 0.0f,
                                 p.fall * ModelPi * 0.5f)
        * Pose::translation(Vec3{0.0f, 24.0f / 16.0f, 0.0f})
        * Pose::rotationZ(ModelPi);

    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, Sheet, r, g, b);
    };

    // --- body and mane --------------------------------------------------------
    const Pose body = root * Pose::part(Vec3{0.0f, 7.0f, 0.0f}, 0.0f, 0.0f, 0.0f);
    put(body, BodyBox);
    put(body * Pose::part(Vec3{0.0f, -14.0f, -7.0f}, 0.0f, 0.0f, 0.0f), ManeBox);

    // --- head: hangs down, tosses up when it attacks --------------------------
    const float attack = std::clamp(p.attackProgress, 0.0f, 1.0f);
    const float toss = std::sin(attack * ModelPi) * 1.0f;
    const Pose head = body * Pose::part(
        Vec3{0.0f, -2.0f, -12.0f},
        HeadTilt - p.headPitch * 0.6f - toss, p.headYaw, 0.0f);
    put(head, HeadBox);

    // Ears flop in the wind of the walk.
    const float flop = std::cos(p.time * 3.0f + p.walkPhase * 0.5f)
        * (0.04f + 0.12f * p.walkAmount);
    put(head * Pose::part(Vec3{-6.0f, -2.0f, -3.0f}, 0.0f, 0.0f, -0.6981317f - flop),
        RightEarBox);
    put(head * Pose::part(Vec3{6.0f, -2.0f, -3.0f}, 0.0f, 0.0f, 0.6981317f + flop),
        LeftEarBox);
    put(head * Pose::part(Vec3{-7.0f, 2.0f, -12.0f}, 0.0f, 0.0f, 0.0f), RightHornBox);
    put(head * Pose::part(Vec3{7.0f, 2.0f, -12.0f}, 0.0f, 0.0f, 0.0f), LeftHornBox);

    // --- legs: diagonal pairs swing together ------------------------------------
    const float swing = std::sin(p.walkPhase) * 0.9f * p.walkAmount;
    put(root * Pose::part(Vec3{-4.0f, 10.0f, -8.5f}, swing, 0.0f, 0.0f), RightFrontLegBox);
    put(root * Pose::part(Vec3{4.0f, 10.0f, -8.5f}, -swing, 0.0f, 0.0f), LeftFrontLegBox);
    put(root * Pose::part(Vec3{-5.0f, 13.0f, 10.0f}, -swing, 0.0f, 0.0f), RightHindLegBox);
    put(root * Pose::part(Vec3{5.0f, 13.0f, 10.0f}, swing, 0.0f, 0.0f), LeftHindLegBox);

    return out;
}

} // namespace nether
