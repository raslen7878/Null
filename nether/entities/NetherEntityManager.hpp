#pragma once

#include "NetherEntity.hpp"
#include "NetherEntityPhysics.hpp"

#include <cstddef>
#include <memory>
#include <vector>

namespace nether {

class NetherEntityManager {
public:
    NetherEntity& add(std::unique_ptr<NetherEntity> entity);

    void update(float deltaTime, Vec3 playerPosition);
    void update(float deltaTime, Vec3 playerPosition,
                const NetherEntityPhysics::SolidBlockQuery& solidAt);
    // Full update: AI gets the world and the player through the context.
    void update(float deltaTime, const EntityContext& context);
    void clear();

    std::size_t size() const { return entities.size(); }

    // REDSTONE_NETHER_MOBS: called for every entity just before it is removed (dead).
    std::function<void(const NetherEntity&)> onRemoved;

    NetherEntity* at(std::size_t index);
    const NetherEntity* at(std::size_t index) const;

private:
    void removeDead();
    int damageNear(Vec3 at, float radius, float damage, int skipType);

    // Spawned while the entities were being updated; they join afterwards.
    std::vector<std::unique_ptr<NetherEntity>> pendingSpawns;

    std::vector<std::unique_ptr<NetherEntity>> entities;
};

} // namespace nether
