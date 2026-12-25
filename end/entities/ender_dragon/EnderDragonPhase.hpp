#pragma once

#include <cstdint>

namespace end_dim {

// Behaviour states of the Ender Dragon (state machine lives in EnderDragon.cpp).
enum class DragonPhase : std::uint8_t {
    Holding,          // circles above the island
    Strafe,           // circles the player and spits fireballs
    Charge,           // dives straight at the player
    LandingApproach,  // heads for the exit portal
    Sitting,          // perched on the portal, fires fireballs at close range
    TakeOff,          // climbs back up
    Dying
};

}
