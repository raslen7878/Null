#pragma once

#include "entities/render/SkinModel.hpp"

namespace CreeperModel {

enum Part : std::size_t {
    Head,
    Body,
    FrontRightLeg,
    FrontLeftLeg,
    BackRightLeg,
    BackLeftLeg,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get();

} // namespace CreeperModel
