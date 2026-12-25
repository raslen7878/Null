#pragma once

#include "entities/render/SkinModel.hpp"

namespace BeeModel {

enum Part { Body, Stinger, RightWing, LeftWing, PartCount };

bool initialize();
void shutdown();
const SkinModel* get(bool angry = false);

} // namespace BeeModel
