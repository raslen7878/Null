#pragma once

// SNOWMAN model (header-only): an ORIGINAL design, built from boxes in a 64 x 64 skin that
// apply_snowman.py paints (assets/textures/entity/snowman/snowman.png). Skin layout (u, v):
//   lower snowball 10x8x10 at (0,0)    middle 8x7x8 at (0,18)     head 6x6x6 at (0,33)
//   nose 1x1x3 at (24,33)              hat brim 8x1x8 at (0,45)   hat 4x4x4 at (32,45)
//   right arm 1x9x1 at (48,0)          left arm 1x9x1 at (52,0)
// Coordinates: y up with the feet on y = 0, front = +z. Snowman::draw scales the model by 1.25.
// Paint your own skin over the same layout to change the look.

#include "entities/render/SkinModel.hpp"

#include <iostream>
#include <memory>
#include <vector>

namespace SnowmanModel {

enum Part { Lower, Middle, Head, Nose, Brim, HatTop, RightArm, LeftArm, PartCount };

inline constexpr float PixelScale = 1.0f / 16.0f;
inline std::unique_ptr<SkinModel> model;

inline std::vector<ModelPart> makeParts() {
    const Vec3 neck{0.0f, 15.0f, 0.0f};
    std::vector<ModelPart> p(PartCount);
    p[Lower] = {{0.0f, 0.0f, 0.0f}, {-5.0f, 0.0f, -5.0f}, {5.0f, 8.0f, 5.0f}, 0, 0};
    p[Middle] = {{0.0f, 0.0f, 0.0f}, {-4.0f, 8.0f, -4.0f}, {4.0f, 15.0f, 4.0f}, 0, 18};
    p[Head] = {neck, {-3.0f, 0.0f, -3.0f}, {3.0f, 6.0f, 3.0f}, 0, 33};
    // The nose and the hat follow the head (same pivot, parent = Head).
    p[Nose] = {neck, {-0.5f, 2.0f, 3.0f}, {0.5f, 3.0f, 6.0f}, 24, 33, 0.0f, false, 1.0f, Head};
    p[Brim] = {neck, {-4.0f, 6.0f, -4.0f}, {4.0f, 7.0f, 4.0f}, 0, 45, 0.0f, false, 1.0f, Head};
    p[HatTop] = {neck, {-2.0f, 7.0f, -2.0f}, {2.0f, 11.0f, 2.0f}, 32, 45, 0.0f, false, 1.0f, Head};
    p[RightArm] = {{-4.0f, 12.0f, 0.0f}, {-0.5f, -8.0f, -0.5f}, {0.5f, 1.0f, 0.5f}, 48, 0};
    p[LeftArm] = {{4.0f, 12.0f, 0.0f}, {-0.5f, -8.0f, -0.5f}, {0.5f, 1.0f, 0.5f}, 52, 0};
    return p;
}

inline void shutdown() {
    model.reset();
}

// Call while the OpenGL context is current.
inline bool initialize() {
    shutdown();
    constexpr const char* Path = "assets/textures/entity/snowman/snowman.png";
    model = std::make_unique<SkinModel>(Path, makeParts(), PixelScale);
    if (!model->isValid()) {
        std::cerr << "Could not load the snowman skin '" << Path << "'\n";
        model.reset();
        return false;
    }
    return true;
}

inline const SkinModel* get() {
    return model.get();
}

} // namespace SnowmanModel
