#include "EndermanModel.hpp"

#include <algorithm>
#include <cmath>

namespace end_dim {
namespace {

// ---- texture layout (the same as the original enderman.png) ---------------
constexpr SkinBox Head{-4, -8, -4, 8, 8, 8, 0, 0, false};
constexpr SkinBox Jaw{-4, -8, -4, 8, 8, 8, 0, 16, false, -0.5f};   // the lower half of the face
constexpr SkinBox Body{-4, 0, -2, 8, 12, 4, 32, 16, false};
constexpr SkinBox Arm{-1, -2, -1, 2, 30, 2, 56, 0, false};
constexpr SkinBox Leg{-1, 0, -1, 2, 30, 2, 56, 0, false};

SkinBox mirrored(SkinBox box) {
    box.mirror = true;
    return box;
}

}

void buildEndermanVertices(const Enderman& enderman, bool textured, std::vector<SkinVertex>& out) {
    float r = textured ? 1.0f : 0.07f;
    float g = textured ? 1.0f : 0.05f;
    float b = textured ? 1.0f : 0.1f;
    const float flash = enderman.hurtFlash();
    g *= 1.0f - 0.65f * flash;
    b *= 1.0f - 0.65f * flash;
    if (enderman.dying()) {
        g *= 0.55f;
        b *= 0.55f;
    }

    // Feet stand on `position`; the model is built with y down and its feet
    // at y = 25 (the original's proportions), so lift it and flip it upright.
    const std::size_t firstVertex = out.size();
    const Vec3 feet = enderman.position();
    const Vec3 shaken{feet.x + enderman.shakeX(), feet.y, feet.z + enderman.shakeZ()};
    const Pose root = entityPose(shaken, enderman.bodyYaw(), 0.0f,
                                 enderman.fallen() * Pi * 0.5f)
        * Pose::translation(Vec3{0.0f, 25.0f / 16.0f, 0.0f}) * Pose::rotationZ(Pi);

    const auto put = [&](const Pose& pose, const SkinBox& box) {
        appendSkinBox(out, box, pose, EndermanSheet, r, g, b);
    };

    // The head tips with the player; when it screams the top of the head lifts
    // 5 pixels and the jaw stays behind, which opens the mouth.
    const float tip = -enderman.headPitch();
    const float lift = enderman.mouthOpen() ? 5.0f : 0.0f;
    const float turn = enderman.lookAround();
    const float cock = enderman.headTilt();
    put(root * Pose::part(Vec3{0.0f, -13.0f - lift, 0.0f}, tip, turn, cock), Head);
    put(root * Pose::part(Vec3{0.0f, -13.0f, 0.0f}, tip, turn, cock), Jaw);

    put(root * Pose::part(Vec3{0.0f, -14.0f, 0.0f}, 0.0f, 0.0f, 0.0f), Body);

    // Arms and legs swing against each other, never more than 0.4 rad.
    const float swing = std::sin(enderman.walkPhase()) * 0.4f * enderman.walkAmount();
    const float breathe = 0.04f * std::sin(enderman.animationTime() * 1.3f);
    // On the attack the arms fly forward and flail.
    const float raise = enderman.armRaise()
        * (1.2f + 0.4f * std::sin(enderman.animationTime() * 9.0f));
    put(root * Pose::part(Vec3{-5.0f, -12.0f, 0.0f}, -swing + breathe - raise, 0.0f, 0.0f), Arm);
    put(root * Pose::part(Vec3{5.0f, -12.0f, 0.0f}, swing - breathe - raise, 0.0f, 0.0f),
        mirrored(Arm));
    put(root * Pose::part(Vec3{-2.0f, -5.0f, 0.0f}, swing, 0.0f, 0.0f), Leg);
    put(root * Pose::part(Vec3{2.0f, -5.0f, 0.0f}, -swing, 0.0f, 0.0f), mirrored(Leg));

    // Right after a teleport it is squashed flat and wide, then springs up.
    const float scale = enderman.appearScale();
    if (scale < 0.999f) {
        const float wide = 1.0f + (1.0f - scale) * 0.6f;
        for (std::size_t i = firstVertex; i < out.size(); ++i) {
            out[i].y = feet.y + (out[i].y - feet.y) * scale;
            out[i].x = feet.x + (out[i].x - feet.x) * wide;
            out[i].z = feet.z + (out[i].z - feet.z) * wide;
        }
    }
}

}
