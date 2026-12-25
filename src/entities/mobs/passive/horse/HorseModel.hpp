#pragma once

#include "entities/render/SkinModel.hpp"

#include <cstddef>

namespace HorseModel {

enum class Variant : std::size_t { Black, Brown, Chestnut, Creamy, DarkBrown, Gray, White, Count };

enum Part {
    Body,
    Neck,
    Head,
    Mouth,
    Mane,
    LeftEar,
    RightEar,
    Tail,
    LeftHindLeg,
    RightHindLeg,
    LeftFrontLeg,
    RightFrontLeg,
    PartCount
};

// Foal (baby) model. It has its own proportions and its own skin layout
// (horse_*_baby.png), found by analysing the baby skins.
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
const SkinModel* get(Variant variant);
// nullptr when the foal skin could not be loaded (the caller then falls back to
// the adult model drawn smaller).
const SkinModel* getFoal(Variant variant);

} // namespace HorseModel
