#pragma once

#include "entities/core/Entity.hpp"

#include <functional>
#include <memory>
#include <vector>

class World;

// BREEDING: feed two adult animals of the same kind and they fall in love (hearts), walk to each
// other and a baby is born. Feeding a baby makes it grow faster.
//   cow, sheep, goat : wheat      pig : carrot or potato     chicken : wheat seeds
//   fox : sweet berries           rabbit : carrot
//   frog : slime ball - no baby: one of the pair becomes pregnant, walks to the nearest water
//          and lays frogspawn on its surface (which hatches into tadpoles)
namespace Breeding {

constexpr float LoveSeconds = 30.0f;        // vanilla: 600 ticks
constexpr float CooldownSeconds = 300.0f;   // vanilla: 6000 ticks
constexpr float GrowthBoostSeconds = 30.0f; // a fed baby grows 10 % of the baby time faster

using BabyFactory = std::function<std::unique_ptr<Entity>(MobType, Vec3, World&)>;

bool isBreedable(MobType type);
bool isBreedingFood(MobType type, CraftItem item);
// HAY_BALE: llama and camel eat hay bales (a block, not an item).
bool tryFeedBlock(Entity& animal, Block block);
// True (and the item must be used up) when `item` was accepted by the animal.
bool tryFeed(Entity& animal, CraftItem item);
// Puts a ready adult in love at once (used by the test key).
bool makeLove(Entity& animal);
// Call once per frame before the entities update.
// Afterwards call faceMates() so animals in love look at their partner.
void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,
            const BabyFactory& factory);

// Call once per frame after the entities updated: turns animals towards their partner / water.
void faceMates(const std::vector<std::unique_ptr<Entity>>& list);

} // namespace Breeding
