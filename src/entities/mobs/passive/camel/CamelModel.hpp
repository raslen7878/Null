#pragma once

#include "entities/render/SkinModel.hpp"

namespace CamelModel {

enum Part : std::size_t {
    Body,
    Hump,
    Head,
    Neck,
    Muzzle,
    LeftEar,
    RightEar,
    RightFrontLeg,
    LeftFrontLeg,
    RightHindLeg,
    LeftHindLeg,
    Tail,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(bool baby = false);

} // namespace CamelModel
