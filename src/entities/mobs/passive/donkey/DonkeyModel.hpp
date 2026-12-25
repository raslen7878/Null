#pragma once

#include "entities/render/SkinModel.hpp"

namespace DonkeyModel {

// Same body as the horse, but with long ears and no separate mane (the donkey
// skin paints the mane on the back of the neck).
enum Part {
    Body,
    Neck,
    Head,
    Mouth,
    LeftEar,
    RightEar,
    Tail,
    LeftHindLeg,
    RightHindLeg,
    LeftFrontLeg,
    RightFrontLeg,
    PartCount
};

// Foal (baby) model, from the layout of donkey_baby.png.
enum FoalPart {
    FoalBody,
    FoalNeck,
    FoalHead,
    FoalLeftEar,
    FoalRightEar,
    FoalTail,
    FoalLeftHindLeg,
    FoalRightHindLeg,
    FoalLeftFrontLeg,
    FoalRightFrontLeg,
    FoalPartCount
};

bool initialize();
void shutdown();
// mule = true: the mule skins (same shape; falls back to the donkey skin if missing).
const SkinModel* get(bool mule = false);
// nullptr when the foal skin could not be loaded.
const SkinModel* getFoal(bool mule = false);

} // namespace DonkeyModel
