#pragma once

#include "Inventory.hpp"
#include "StatusEffects.hpp"

#include <functional>

// FOOD_EFFECTS: the status effects some foods give (Minecraft wiki, "Food effects").
// `roll` returns a random number in [0, 1) and is only asked for effects that can fail.
//
//   Rotten Flesh  80%  Hunger I   0:30
//   Raw Chicken   30%  Hunger I   0:30
//   Pufferfish   100%  Hunger III 0:15, Nausea 0:15, Poison II 1:00
//   Spider Eye   100%  Poison I   0:05
//
// To give another food an effect, add a case here.
inline void applyFoodEffects(CraftItem food, StatusEffects& effects,
                             const std::function<float()>& roll) {
    switch (food) {
    case CraftItem::RottenFlesh:
        if (roll() < 0.8f)
            effects.add(EffectType::Hunger, 30.0f, 0);
        break;
    case CraftItem::RawChicken:
        if (roll() < 0.3f)
            effects.add(EffectType::Hunger, 30.0f, 0);
        break;
    case CraftItem::SpiderEye: // SPIDER_LOOT
        effects.add(EffectType::Poison, 5.0f, 0);
        break;
    case CraftItem::Pufferfish:
        effects.add(EffectType::Hunger, 15.0f, 2);
        effects.add(EffectType::Nausea, 15.0f, 0);
        effects.add(EffectType::Poison, 60.0f, 1);
        break;
    case CraftItem::PoisonousPotato: // wiki: 60% chance
        if (roll() < 0.6f)
            effects.add(EffectType::Poison, 5.0f, 0);
        break;
    case CraftItem::GoldenApple:                        // GOLDEN_APPLE
        effects.add(EffectType::Regeneration, 5.0f, 1); // Regeneration II
        effects.add(EffectType::Absorption, 120.0f, 0); // Absorption I
        break;
    default:
        break;
    }
}
