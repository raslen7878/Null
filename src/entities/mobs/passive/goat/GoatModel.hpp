#pragma once

#include "entities/render/SkinModel.hpp"

namespace GoatModel {

enum Part {
    Body,
    Chest,
    Head,
    HornL,
    HornR,
    EarL,
    EarR,
    Goatee,
    RightHindLeg,
    LeftHindLeg,
    RightFrontLeg,
    LeftFrontLeg,
    PartCount
};

enum BabyPart {
    BabyBody,
    BabyHead,
    BabyHornL,
    BabyHornR,
    BabyBeard,
    BabyRightHindLeg,
    BabyLeftHindLeg,
    BabyRightFrontLeg,
    BabyLeftFrontLeg,
    BabyPartCount
};

bool initialize();
void shutdown();
const SkinModel* get();
// nullptr if the baby skin is missing (the baby then uses the adult model, scaled down).
const SkinModel* getBaby();

} // namespace GoatModel
