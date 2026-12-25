#pragma once

#include "entities/render/SkinModel.hpp"

// TURTLE: vanilla sea turtle model (128x64 skin).
namespace TurtleModel {

enum Part { Head, Shell, Belly, RightHindLeg, LeftHindLeg, RightFrontLeg, LeftFrontLeg, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get();

} // namespace TurtleModel
