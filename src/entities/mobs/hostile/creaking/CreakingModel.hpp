#pragma once

#include "entities/render/SkinModel.hpp"

// CREAKING: the model of the Creaking (a tall, lopsided wooden figure with two branches on its
// head). The skin is the vanilla 64x64 creaking.png with creaking_eyes.png drawn over it (the eyes
// glow).
namespace CreakingModel {

// One entry per box of the model. The "Upper body" has no box: it only holds the head, the
// torso and the arms together so they sway as one.
enum Part {
    UpperBody,
    Head,
    HeadTop,
    BranchRight,
    BranchLeft,
    Body,
    BodyUpper,
    RightArm,
    RightArmTip,
    LeftArm,
    LeftArmShoulder,
    LeftArmHand,
    LeftLeg,
    RightLeg,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();

} // namespace CreakingModel
