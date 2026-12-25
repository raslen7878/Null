#pragma once

#include "entities/render/SkinModel.hpp"

namespace ArmadilloModel {

enum Part {
    Body,
    Head,
    LeftEar,
    RightEar,
    Tail,
    LeftHindLeg,
    RightHindLeg,
    LeftFrontLeg,
    RightFrontLeg,
    PartCount
};

// The rolled-up ball is a separate one-part model (a 10 x 10 x 10 cube).
constexpr int BallPartCount = 1;

bool initialize();
void shutdown();
const SkinModel* get();     // walking armadillo
const SkinModel* getBall(); // rolled-up armadillo

} // namespace ArmadilloModel
