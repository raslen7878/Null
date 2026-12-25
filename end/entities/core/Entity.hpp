#pragma once

#include "EndPlayer.hpp"

#include <functional>
#include <memory>
#include <utility>
#include <vector>

namespace end_dim {

// What a creature may look at when it thinks. Filled by the game each frame.
struct EntityContext {
    Vec3 playerPosition;                 // the player's chest
    Vec3 playerEye;                      // where the player's eyes are
    Vec3 playerLook;                     // unit vector the player is looking along
    std::vector<Vec3> crystalPositions;  // living end crystals (their glowing core)
    Vec3 perchPoint;                     // where a big flyer can land
    Vec3 islandCentre;                   // the middle of the circling ring
    std::function<bool(int, int, int)> isSolid;   // blocks, for things that fly into walls
};

class Entity {
public:
    virtual ~Entity() = default;
    virtual void update(float deltaTime, const EntityContext& context) = 0;
    // True once the creature is completely finished and can be deleted.
    virtual bool removable() const { return false; }

    Vec3 position() const { return pos; }

    // Creatures born during the last update (a fireball, a cloud...). The
    // manager takes them over right after the update.
    std::vector<std::unique_ptr<Entity>> takeSpawned() { return std::move(spawned); }

protected:
    Vec3 pos;
    void emit(std::unique_ptr<Entity> entity) { spawned.push_back(std::move(entity)); }

private:
    std::vector<std::unique_ptr<Entity>> spawned;
};

}
