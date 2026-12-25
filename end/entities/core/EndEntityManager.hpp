#pragma once

#include "EndEntity.hpp"
#include "EndEntityWorld.hpp"
#include "EndEntityRegistry.hpp"

#include <memory>
#include <vector>

namespace end_dim {

class EntityManager {
public:
    Entity* spawn(std::unique_ptr<Entity> entity);
    Entity* spawn(EntityType type, Vec3 position, const EntityRegistry& registry);
    void update(EntityWorldView& world, Vec3 playerPosition, float deltaTime);
    void draw(unsigned int shaderProgram) const;
    void clear();

    bool raycast(Vec3 origin, Vec3 direction, float maxDistance, Entity*& hit,
                 float& distance) const;
    static bool rayBox(Vec3 origin, Vec3 direction, Vec3 minimum, Vec3 maximum,
                       float& distance);

    const std::vector<std::unique_ptr<Entity>>& entities() const { return list; }

private:
    std::vector<std::unique_ptr<Entity>> list;
};

}
