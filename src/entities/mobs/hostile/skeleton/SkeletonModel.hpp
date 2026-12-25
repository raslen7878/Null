#pragma once

#include "entities/render/SkinModel.hpp"

// SKELETON: the skeleton skin (64 x 32, like the zombie's layout but with thin 2 px limbs)
// with the bow in its right hand (SKELETON_BOW), and the arrow
// (assets/textures/entity/arrow/arrow.png).
namespace SkeletonModel {

// Bow: a flat box that follows the right arm. It is missing when bow.png cannot be read.
enum Part { Head, Body, RightArm, LeftArm, RightLeg, LeftLeg, Bow, PartCount };

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
const SkinModel*
get(int bowFrame = 0,
    bool stray = false);     // 0 idle bow, 1..3 the drawing frames (SKELETON_PULL); REDSTONE_STRAY
const SkinModel* getArrow(); // one thin box, one part

} // namespace SkeletonModel
