#pragma once

#include "entities/render/SkinModel.hpp"

// PILLAGER: the illager model (64 x 64 skin, assets/textures/entity/illager/pillager.png)
// with the crossbow built from one small cube per opaque pixel of the crossbow icon (like the
// skeleton's bow). The crossbow has five looks (CrossbowFrame), each its own model.
namespace PillagerModel {

// CrossbowAim: a node at the shoulders, pitched with the head like the arms.
// CrossbowTurn: a node in the middle of the crossbow that lays the icon flat and points it
// forward (the icon is seen from above). Both are invisible; the cubes follow them.
enum Part {
    Head,
    Nose,
    Body,
    Jacket,
    RightArm,
    LeftArm,
    RightLeg,
    LeftLeg,
    CrossbowAim,
    CrossbowTurn,
    PartCount
};

enum CrossbowFrame { Standby, Pulling0, Pulling1, Pulling2, Loaded, CrossbowFrameCount };

// Yaw of CrossbowTurn: the icon's muzzle points up-left, so it is turned 45 degrees to point
// forward. If it points diagonally the wrong way in game, flip the sign (45.0f).
// (a variable now: the [ key cycles it while playing, see main.cpp CROSSBOW_TURN_KEY)
inline float CrossbowTurnDegrees = -45.0f;
// The arms hold the crossbow 5.7 degrees below horizontal (Minecraft's hold pose).
constexpr float CrossbowTiltDegrees = 5.7f;

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
// A frame that could not be built falls back to the pillager without a crossbow.
const SkinModel* get(int crossbowFrame = Standby);
// RAID: the vindicator skin with the iron axe in the right hand.
const SkinModel* getVindicator();
const SkinModel* getEvoker();

} // namespace PillagerModel
