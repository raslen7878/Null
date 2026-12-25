#include "NetherWitherSkeletonModel.hpp"

#include "../../../entities/NetherPose.hpp"
#include "../../../entities/NetherSkinModel.hpp"

#include <algorithm>
#include <cmath>

namespace nether {
namespace {

constexpr SkinSheet Sheet{64, 52};   // the skin (rows 0-31) and the stone sword below it

// The classic skeleton, in texture pixels with y pointing down.
constexpr SkinBox HeadBox{-4, -8, -4, 8, 8, 8, 0, 0, false};
constexpr SkinBox BodyBox{-4, 0, -2, 8, 12, 4, 16, 16, false};
constexpr SkinBox RightArmBox{-1, -2, -1, 2, 12, 2, 40, 16, false};
constexpr SkinBox LeftArmBox{-1, -2, -1, 2, 12, 2, 40, 16, true};
constexpr SkinBox RightLegBox{-1, 0, -1, 2, 12, 2, 0, 16, false};
constexpr SkinBox LeftLegBox{-1, 0, -1, 2, 12, 2, 0, 16, true};

float lerp(float a, float b, float t) { return a + (b - a) * t; }

// The stone sword: the flat 16x16 sprite from the lower left of the armed sheet, drawn as three
// thin layers that are visible from both sides, so that it has some thickness. The coordinates
// are in the arm's own space (pixels, y down along the arm, forward = -z): the hilt is at the hand
// and the blade points forward and up.
void appendSword(std::vector<MobVertex>& out, const Pose& arm, float scale,
                 float r, float g, float b) {
    constexpr float Size = 10.0f;                 // side of the sprite in model pixels
    constexpr float SpriteU = 0.0f;               // where the sprite lies in the sheet, in pixels
    constexpr float SpriteV = 34.0f;
    constexpr float SpritePixels = 16.0f;
    constexpr float Layers[3] = {-0.6f, 0.0f, 0.6f};
    constexpr float Shade = 0.9f;

    // Corners: hilt (bottom left of the sprite), bottom right, tip (top right), top left.
    const float cornerY[4] = {12.0f, 12.0f, 12.0f - Size, 12.0f - Size};
    const float cornerZ[4] = {2.0f, 2.0f - Size, 2.0f - Size, 2.0f};
    const float spriteX[4] = {0.0f, 1.0f, 1.0f, 0.0f};
    const float spriteY[4] = {1.0f, 1.0f, 0.0f, 0.0f};
    for (const float x : Layers) {
        Vec3 corner[4];
        for (int i = 0; i < 4; ++i) {
            corner[i] = arm.apply(Vec3{x * scale / 16.0f, cornerY[i] * scale / 16.0f,
                                       cornerZ[i] * scale / 16.0f});
        }
        const auto push = [&](int index) {
            out.push_back({corner[index].x, corner[index].y, corner[index].z,
                           (SpriteU + spriteX[index] * SpritePixels) / 64.0f,
                           (SpriteV + spriteY[index] * SpritePixels) / 52.0f,
                           r * Shade, g * Shade, b * Shade});
        };
        for (const int index : {0, 1, 2, 0, 2, 3}) push(index);   // one side
        for (const int index : {0, 2, 1, 0, 3, 2}) push(index);   // and the other
    }
}

} // namespace

std::vector<MobVertex> NetherWitherSkeletonModel::buildVertices(const WitherSkeletonPose& p) {
    std::vector<MobVertex> out;
    out.reserve(7 * 36);

    const float s = Scale;
    float r = 1.0f;
    float g = 1.0f;
    float b = 1.0f;
    const float flash = std::clamp(p.hurtFlash, 0.0f, 1.0f);
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    const float fall = std::clamp(p.fall, 0.0f, 1.0f);
    r *= 1.0f - 0.4f * fall;
    g *= 1.0f - 0.4f * fall;
    b *= 1.0f - 0.4f * fall;

    // It falls over sideways, turning about its feet, and is lifted by half the width of the
    // model (the arms at its sides, a little tilted) so that it lies on the ground and not in it.
    const Vec3 feet{p.position.x, p.position.y + (6.6f / 16.0f) * s * fall, p.position.z};
    const Pose root = entityPose(feet, p.heading, 0.0f, -fall * ModelPi * 0.5f)
        * Pose::translation(Vec3{0.0f, 1.5f * s, 0.0f})
        * Pose::rotationZ(ModelPi);   // the model's origin is 1.5 blocks up and y points down

    const auto part = [&](float x, float y, float z, float rx, float ry, float rz) {
        return root * Pose::part(Vec3{x * s, y * s, z * s}, rx, ry, rz);
    };

    // The stride: arms against legs, like the original.
    const float stride = std::cos(p.walkPhase) * std::clamp(p.walkAmount, 0.0f, 1.0f);
    const float aggression = std::clamp(p.aggression, 0.0f, 1.0f) * (1.0f - fall);
    float rightArm = -stride * (1.0f - 0.6f * aggression) - 1.15f * aggression;
    float leftArm = stride * (1.0f - 0.6f * aggression) - 1.15f * aggression;
    if (p.attackProgress > 0.0f && fall < 0.5f) {   // a chop: from over the head down in front
        const float phase = 1.0f - std::clamp(p.attackProgress, 0.0f, 1.0f);
        rightArm = lerp(-2.2f, -0.4f, phase);
        leftArm = rightArm * 0.7f;
    }
    // It breathes a little when it stands still.
    const float breathe = 0.03f * std::sin(p.time * 2.0f);

    appendSkinBox(out, HeadBox, part(0, 0, 0, p.headPitch, p.headYaw, 0.0f), Sheet, r, g, b, s);
    appendSkinBox(out, BodyBox, part(0, 0, 0, 0.0f, 0.0f, 0.0f), Sheet, r, g, b, s);
    const Pose rightArmPose = part(-5, 2, 0, rightArm, 0.0f, 0.05f + breathe);
    appendSkinBox(out, RightArmBox, rightArmPose, Sheet, r, g, b, s);
    appendSkinBox(out, LeftArmBox, part(5, 2, 0, leftArm, 0.0f, -0.05f - breathe), Sheet, r, g, b, s);
    appendSkinBox(out, RightLegBox, part(-2, 12, 0, stride * 1.4f, 0.0f, 0.0f), Sheet, r, g, b, s);
    appendSkinBox(out, LeftLegBox, part(2, 12, 0, -stride * 1.4f, 0.0f, 0.0f), Sheet, r, g, b, s);
    appendSword(out, rightArmPose, s, r, g, b);   // the stone sword, in the right hand
    return out;
}

} // namespace nether
