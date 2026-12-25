#pragma once

#include "entities/render/SkinModel.hpp"

// DOLPHIN: vanilla dolphin model (64x64 skin).
namespace DolphinModel {

// Order matters: a part's parent comes before it.
enum Part { Body, BackFin, LeftFin, RightFin, Tail, TailFin, Head, Nose, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(bool baby);

} // namespace DolphinModel
