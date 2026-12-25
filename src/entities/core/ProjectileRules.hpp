#pragma once

// PROJECTILE_RULES: who may hurt whom with a projectile. Used by main.cpp for arrows shot by
// MOBS (an arrow shot by the player hurts every mob, as before). Add a line to canHurt() to let
// another shooter hit another victim; add a line to arrowDamage() for its damage.

#include "entities/core/Entity.hpp"

namespace ProjectileRules {

// Monsters a snowman fights.
inline bool isMonster(MobType kind) {
    return kind == MobType::Zombie || kind == MobType::Skeleton || kind == MobType::Spider ||
           kind == MobType::Slime || kind == MobType::Witch || kind == MobType::Creeper ||
           kind == MobType::Pillager ||
           kind == MobType::CaveSpider ||
           kind == MobType::Silverfish ||
           kind == MobType::Endermite;
}

// May a projectile shot by `shooter` hurt a `victim`? (The player is handled separately: every
// hostile arrow that reaches the player still hurts him.)
inline bool canHurt(MobType shooter, MobType victim) {
    switch (shooter) {
    case MobType::Skeleton: // skeletons and strays
        return victim == MobType::IronGolem;
    case MobType::Pillager:
        return victim == MobType::IronGolem || victim == MobType::Villager;
    case MobType::Zombie: // a trident thrown by a drowned
        return victim == MobType::IronGolem;
    case MobType::Snowman: // a snowball knocks any monster back
        return isMonster(victim);
    default:
        return false;
    }
}

inline float arrowDamage(MobType shooter, bool trident) {
    if (trident)
        return 8.0f;
    switch (shooter) {
    case MobType::Pillager:
        return 4.0f;
    case MobType::Snowman: // snowballs only knock back
        return 0.0f;
    default:
        return 3.0f;
    }
}

} // namespace ProjectileRules
