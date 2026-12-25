#pragma once
// REDSTONE_PHANTOM
#include "entities/render/SkinModel.hpp"

namespace PhantomModel {

// The skin is the vanilla 64 x 64 phantom. Wing tips follow the wing bases, the tail tip the tail.
enum Part : std::size_t {
    Body,
    Head,
    TailBase,
    TailTip,
    LeftWingBase,
    LeftWingTip,
    RightWingBase,
    RightWingTip,
    PartCount
};

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();
const SkinModel* getEyes(); // the same parts with the glowing eyes picture (may be null)

} // namespace PhantomModel
