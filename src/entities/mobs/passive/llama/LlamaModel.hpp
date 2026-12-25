#pragma once

#include "entities/render/SkinModel.hpp"

#include <cstddef>

namespace LlamaModel {

enum class Variant : std::size_t { Creamy, White, Brown, Gray, Count };

enum Part {
    Body,
    Neck,
    Muzzle,
    LeftEar,
    RightEar,
    LeftHindLeg,
    RightHindLeg,
    LeftFrontLeg,
    RightFrontLeg,
    PartCount
};

// Foal (baby) model: its own proportions and skin layout (llama_*_baby.png).
enum FoalPart {
    FoalBody,
    FoalNeck,
    FoalMuzzle,
    FoalLeftEar,
    FoalRightEar,
    FoalLeftHindLeg,
    FoalRightHindLeg,
    FoalLeftFrontLeg,
    FoalRightFrontLeg,
    FoalPartCount
};

// The spit: seven small cubes forming a 3D cross.
constexpr int SpitPartCount = 7;

// The adult body is a 12 x 18 x 10 box that must be turned by 90 degrees around X
// (like the vanilla model): the caller sets angles[Body] to this value.
constexpr float BodyRotation = 90.0f;

bool initialize();
void shutdown();
const SkinModel* get(Variant variant);
// nullptr when the foal skin could not be loaded.
const SkinModel* getFoal(Variant variant);
// nullptr when llama_spit.png could not be loaded (the spit is then invisible).
const SkinModel* getSpit();

} // namespace LlamaModel
