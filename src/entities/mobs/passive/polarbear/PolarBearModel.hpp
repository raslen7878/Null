#pragma once

#include "entities/render/SkinModel.hpp"

// POLAR_BEAR: models for the adult polar bear (polarbear.png, 128 x 64) and the cub
// (polarbear_baby.png, 64 x 64, its own box layout).
namespace PolarBearModel {

enum Part {
    BodyRear,  // 14 x 14 x 11 box, turned 90 degrees when drawn (see BodyRotation)
    BodyFront, // 12 x 12 x 10 box, turned 90 degrees when drawn
    Head,
    Mouth,
    LeftEar,
    RightEar,
    LeftHindLeg,
    RightHindLeg,
    LeftFrontLeg,
    RightFrontLeg,
    PartCount
};

enum CubPart {
    CubBody,
    CubHead,
    CubMuzzle,
    CubLeftEar,
    CubRightEar,
    CubLeftHindLeg,
    CubRightHindLeg,
    CubLeftFrontLeg,
    CubRightFrontLeg,
    CubPartCount
};

constexpr float BodyRotation = 90.0f;

bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getCub(); // nullptr when the cub skin could not be loaded

} // namespace PolarBearModel
