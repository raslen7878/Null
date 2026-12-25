#pragma once

#include "entities/render/SkinModel.hpp"

namespace NautilusModel {

// The same parts for the adult and the baby (see NautilusModel.java).
enum Part {
    ShellUpper,
    ShellLower,
    ShellPlane,
    Head,
    HeadPlane,
    UpperMouth,
    InnerMouth,
    LowerMouth,
    PartCount
};

bool initialize();
void shutdown();
const SkinModel* get();
// nullptr if the baby skin is missing (the baby then uses the adult model, scaled down).
const SkinModel* getBaby();
// The saddle layer (saddle.png on the shell); nullptr if the skin is missing.
const SkinModel* getSaddle();

} // namespace NautilusModel
