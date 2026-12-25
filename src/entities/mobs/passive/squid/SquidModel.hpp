#pragma once

#include "entities/render/SkinModel.hpp"

namespace SquidModel {

enum Part {
    Body,
    Tentacle0,
    Tentacle1,
    Tentacle2,
    Tentacle3,
    Tentacle4,
    Tentacle5,
    Tentacle6,
    Tentacle7,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get(bool baby, bool glow = false); // GLOW_SQUID

} // namespace SquidModel
