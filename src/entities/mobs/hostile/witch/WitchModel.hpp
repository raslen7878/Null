#pragma once

#include "entities/render/SkinModel.hpp"

// REDSTONE_WITCH: the vanilla witch = the villager body + a big pointed hat and a mole on the nose.
namespace WitchModel {

enum Part {
    Head,
    Nose,
    Mole,
    Hat,  // brim
    Hat2,
    Hat3,
    Hat4,
    Body,
    Jacket,
    Arms,
    RightArm,
    LeftArm,
    RightLeg,
    LeftLeg,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(int potion = 0); // REDSTONE_WITCH_POTION: 0 = bare hands, 1..4 = the potion being drunk

} // namespace WitchModel
