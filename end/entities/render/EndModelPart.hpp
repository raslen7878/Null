#pragma once

#include "EndPlayer.hpp"

namespace end_dim {

// One textured box of a model.
//
// `pivot`  : joint position. Relative to the parent part (or to the model
//            origin when parent == -1), expressed in model pixels.
// `boxMin/boxMax` : box corners relative to the pivot, in model pixels.
// `parent` : index of the parent part (must be smaller than this part's own
//            index) or -1. A child follows every rotation of its parent.
// `mirror` : mirrors the texture horizontally (same meaning as `mirror` in the
//            vanilla Minecraft model code, used for right-side limbs).
//
// Coordinate convention: +Y is up and the model faces +Z.
struct ModelPart {
    Vec3 pivot{};
    Vec3 boxMin{};
    Vec3 boxMax{};
    int u{0};
    int v{0};
    float inflate{0.0f};
    bool flipTopBottomV{false};
    int parent{-1};
    bool mirror{false};
};

// Rotation of a part around its own pivot, in degrees.
// Applied in the order X (pitch), then Y (yaw), then Z (roll).
struct PartPose {
    float pitch{0.0f};
    float yaw{0.0f};
    float roll{0.0f};
};

}
