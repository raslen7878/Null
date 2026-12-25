#include "EnderDragonModel.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

struct Tint {
    float r;
    float g;
    float b;
};

float blend(float from, float to, float amount) { return from + (to - from) * amount; }

// ---- texture layout (one place to fix if a part looks wrong) -------------
constexpr SkinBox NeckBox{-5, -5, -5, 10, 10, 10, 192, 104, false};
constexpr SkinBox NeckScale{-1, -9, -3, 2, 4, 6, 48, 0, false};

constexpr SkinBox UpperLip{-6, -1, -24, 12, 5, 16, 176, 44, false};
constexpr SkinBox UpperHead{-8, -8, -10, 16, 16, 16, 112, 30, false};
constexpr SkinBox ScaleLeft{3, -12, -4, 2, 4, 6, 0, 0, true};
constexpr SkinBox ScaleRight{-5, -12, -4, 2, 4, 6, 0, 0, true};
constexpr SkinBox NostrilLeft{3, -3, -22, 2, 2, 4, 112, 0, false};
constexpr SkinBox NostrilRight{-5, -3, -22, 2, 2, 4, 112, 0, false};
constexpr SkinBox Jaw{-6, 0, -16, 12, 4, 16, 176, 65, false};

constexpr SkinBox Body{-12, 0, -16, 24, 24, 64, 0, 0, false};
constexpr SkinBox Fin0{-1, -6, -10, 2, 6, 12, 220, 53, false};
constexpr SkinBox Fin1{-1, -6, 10, 2, 6, 12, 220, 53, false};
constexpr SkinBox Fin2{-1, -6, 30, 2, 6, 12, 220, 53, false};

constexpr SkinBox FrontLeg{-4, -8, -4, 8, 24, 8, 112, 104, false};
constexpr SkinBox FrontLegTip{-3, -1, -3, 6, 24, 6, 226, 138, false};
constexpr SkinBox FrontFoot{-4, 0, -12, 8, 4, 16, 144, 104, false};
constexpr SkinBox RearLeg{-8, -4, -8, 16, 32, 16, 0, 0, false};
constexpr SkinBox RearLegTip{-6, -4, 0, 12, 32, 12, 196, 0, false};
constexpr SkinBox RearFoot{-9, 0, -20, 18, 6, 24, 112, 0, false};

SkinBox mirrored(SkinBox box, bool mirror) {
    box.mirror = mirror;
    return box;
}

class Builder {
public:
    Builder(std::vector<SkinVertex>& output, Tint colour) : out(output), tint(colour) {}

    void box(const Pose& pose, const SkinBox& skinBox) {
        appendSkinBox(out, skinBox, pose, EnderDragonSheet, tint.r, tint.g, tint.b);
    }

private:
    std::vector<SkinVertex>& out;
    Tint tint;
};

Pose segmentPose(const DragonSegment& segment) {
    return entityPose(segment.position, segment.yaw, segment.pitch, 0.0f) * Pose::rotationZ(Pi);
}

}

void buildEnderDragonVertices(const EnderDragon& dragon, bool textured,
                              std::vector<SkinVertex>& out) {
    const DragonSkeleton skeleton = dragon.skeleton();

    // Colour: plain white shows the skin as is; hits flash red, death glows white.
    Tint tint = textured ? Tint{1.0f, 1.0f, 1.0f} : Tint{0.32f, 0.12f, 0.42f};
    const float flash = dragon.hurtFlash();
    tint.g = blend(tint.g, tint.g * 0.35f, flash);
    tint.b = blend(tint.b, tint.b * 0.35f, flash);
    if (dragon.deathAnimating()) {
        const float glow = std::min(1.0f, dragon.dyingProgress() * 1.4f) * 0.5f;
        tint = {blend(tint.r, 2.0f, glow), blend(tint.g, 2.0f, glow), blend(tint.b, 2.0f, glow)};
    }
    Builder builder(out, tint);

    // ---- neck and tail: the same ten-block link, twelve and five of them
    for (const DragonSegment& segment : skeleton.neck) {
        const Pose pose = segmentPose(segment);
        builder.box(pose, NeckBox);
        builder.box(pose, NeckScale);
    }
    for (const DragonSegment& segment : skeleton.tail) {
        const Pose pose = segmentPose(segment);
        builder.box(pose, NeckBox);
        builder.box(pose, NeckScale);
    }

    // ---- head and jaw
    const Pose head = segmentPose(skeleton.head);
    builder.box(head, UpperLip);
    builder.box(head, UpperHead);
    builder.box(head, ScaleLeft);
    builder.box(head, ScaleRight);
    builder.box(head, NostrilLeft);
    builder.box(head, NostrilRight);
    builder.box(head * Pose::part(Vec3{0.0f, 4.0f, -8.0f}, dragon.jawOpen() + dragon.roar() * 0.55f, 0.0f, 0.0f), Jaw);

    // ---- body with its three fins
    const Pose body = skeleton.model * Pose::part(Vec3{0.0f, 4.0f, 8.0f}, 0.0f, 0.0f, 0.0f);
    builder.box(body, Body);
    builder.box(body, Fin0);
    builder.box(body, Fin1);
    builder.box(body, Fin2);

    // ---- wings: flap with the phase, the tip lags a little behind
    const float flap = dragon.flapPhase();
    // Perched, the wings fold down and back instead of flapping.
    const float fold = dragon.wingFold();
    const float wingX = blend(0.125f - std::cos(flap) * 0.2f, 0.3f, fold);
    const float wingUp = blend((std::sin(flap) + 0.125f) * 0.8f, -0.8f, fold);
    const float tipUp = blend((std::sin(flap + 2.0f) + 0.5f) * 0.75f, 1.0f, fold);
    const float sweep = blend(0.25f, 0.8f, fold);
    const float legs = dragon.legsDown();

    for (const float side : {1.0f, -1.0f}) {
        const bool left = side > 0.0f;   // +x in model space
        const float reach = left ? 0.0f : -56.0f;

        const Pose wing = body * Pose::part(Vec3{12.0f * side, 5.0f, 2.0f}, wingX,
                                            -sweep * side, -side * wingUp);
        builder.box(wing, mirrored(SkinBox{reach, -4, -4, 56, 8, 8, 112, 88, false}, left));
        builder.box(wing, mirrored(SkinBox{reach, 0, 2, 56, 0, 56, -56, 88, false}, left));
        const Pose tip = wing * Pose::part(Vec3{56.0f * side, 0.0f, 0.0f}, 0.0f, 0.0f, side * tipUp);
        builder.box(tip, mirrored(SkinBox{reach, -2, -2, 56, 4, 4, 112, 136, false}, left));
        builder.box(tip, mirrored(SkinBox{reach, 0, 0, 56, 0, 56, -56, 144, false}, left));

        // Legs trail behind in flight and straighten when it lands.
        const Pose frontLeg = body * Pose::part(Vec3{12.0f * side, 20.0f, 2.0f},
                                                blend(0.9f, 0.2f, legs), 0.0f, 0.0f);
        builder.box(frontLeg, mirrored(FrontLeg, left));
        const Pose frontTip = frontLeg * Pose::part(Vec3{0.0f, 20.0f, -1.0f},
                                                    blend(-1.6f, -0.3f, legs), 0.0f, 0.0f);
        builder.box(frontTip, mirrored(FrontLegTip, left));
        const Pose frontFoot = frontTip * Pose::part(Vec3{0.0f, 23.0f, 0.0f},
                                                     blend(0.8f, 0.1f, legs), 0.0f, 0.0f);
        builder.box(frontFoot, mirrored(FrontFoot, left));

        const Pose rearLeg = body * Pose::part(Vec3{16.0f * side, 16.0f, 42.0f},
                                               blend(1.0f, 0.3f, legs), 0.0f, 0.0f);
        builder.box(rearLeg, mirrored(RearLeg, left));
        const Pose rearTip = rearLeg * Pose::part(Vec3{0.0f, 32.0f, -4.0f},
                                                  blend(-1.2f, -0.5f, legs), 0.0f, 0.0f);
        builder.box(rearTip, mirrored(RearLegTip, left));
        const Pose rearFoot = rearTip * Pose::part(Vec3{0.0f, 31.0f, 4.0f},
                                                   blend(0.8f, 0.2f, legs), 0.0f, 0.0f);
        builder.box(rearFoot, mirrored(RearFoot, left));
    }
}

}
