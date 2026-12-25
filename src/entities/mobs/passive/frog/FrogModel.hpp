#pragma once

#include "entities/render/SkinModel.hpp"

// SLIME_FROG: the frog (48 x 48 skins frog_temperate / frog_warm / frog_cold), built from the
// vanilla FrogModel: a body box and a head box of the same size (the head is 2 pixels higher
// and carries the eyes), two arms, two hind legs under the back, and the flat hand / foot
// pads. The body carries the head, eyes and arms (tilts in a jump); the legs are separate.
namespace FrogModel {

enum class Variant { Temperate, Warm, Cold };

enum Part {
    Body,
    Head,
    RightEye,
    LeftEye,
    RightArm,
    LeftArm,
    RightHand,
    LeftHand,
    RightLeg,
    LeftLeg,
    RightFoot,
    LeftFoot,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(Variant variant);

} // namespace FrogModel
