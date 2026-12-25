#pragma once

#include "entities/render/SkinModel.hpp"

namespace ZombieModel {

enum Part { Head, Body, RightArm, LeftArm, RightLeg, LeftLeg, PartCount };
enum class Skin { Zombie, Husk, Drowned, Automatic };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel* get(Skin skin);

} // namespace ZombieModel
