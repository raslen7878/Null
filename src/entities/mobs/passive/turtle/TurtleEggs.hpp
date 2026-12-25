#pragma once

#include "entities/core/Entity.hpp"

#include <functional>
#include <memory>
#include <vector>

class World;

// TURTLE_EGGS: the eggs are plain blocks (Block::TurtleEgg*), so this module looks at the blocks
// around the player once a second. It cracks and hatches them, and breaks them under walkers.
namespace TurtleEggs {

struct State {
    float scanTimer{0.0f};
    float trampleTimer{0.0f};
};

struct Hooks {
    std::function<void(MobSound, Vec3)> playSound; // sound at a world position
    std::function<void(Vec3)> spawnBaby;           // a baby turtle at a world position
};

// Call once per frame. `playerFeet` is the position of the player's feet.
void update(State& state, World& world, const std::vector<std::unique_ptr<Entity>>& entities,
            Vec3 playerFeet, float deltaTime, const Hooks& hooks);

} // namespace TurtleEggs
