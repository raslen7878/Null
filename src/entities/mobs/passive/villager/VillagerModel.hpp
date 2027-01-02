#pragma once

#include "entities/render/SkinModel.hpp"

namespace VillagerModel {

enum Part {
    Head,
    Nose,
    Hat,
    Body,
    Jacket,
    Arms,
    RightArm,
    LeftArm,
    RightLeg,
    LeftLeg,
    HatRim, // vanilla "hat_rim": only painted by profession skins (straw hat...)
    PartCount
};

enum class Profession {
    None,
    Armorer,
    Butcher,
    Cartographer,
    Cleric,
    Farmer,
    Fisherman,
    Fletcher,
    Leatherworker,
    Librarian,
    Mason,
    Nitwit,
    Shepherd,
    Toolsmith,
    Weaponsmith,
    Count
};

// File stem of the skin in assets/textures/entity/villager/profession/ ("farmer").
const char* professionName(Profession profession);

// Call while the OpenGL context is current.
bool initialize();
void shutdown();
// level 1..5 picks the badge (stone, iron, gold, emerald, diamond)
const SkinModel* get(Profession profession = Profession::None, int level = 1);
const SkinModel* getBaby();
// WANDERING_TRADER: the villager boxes with the trader skin; loaded on first use.
const SkinModel* getTrader();

} // namespace VillagerModel
