#pragma once

#include "entities/render/SkinModel.hpp"

namespace SpiderModel {

enum Part : std::size_t {
    Head,
    Thorax,
    Abdomen,
    FrontRightLeg,
    FrontLeftLeg,
    MidFrontRightLeg,
    MidFrontLeftLeg,
    MidBackRightLeg,
    MidBackLeftLeg,
    BackRightLeg,
    BackLeftLeg,
    PartCount
};

bool initialize();
void shutdown();
// cave = true: the cave spider skin (same shape; Spider::draw scales the body to 70 %).
const SkinModel* get(bool cave = false);

} // namespace SpiderModel
