#pragma once

#include "EndEntity.hpp"

#include <functional>
#include <memory>
#include <unordered_map>

namespace end_dim {

class EntityRegistry {
public:
    using Factory = std::function<std::unique_ptr<Entity>(Vec3)>;

    bool registerType(EntityType type, Factory factory);
    std::unique_ptr<Entity> create(EntityType type, Vec3 position) const;
    bool contains(EntityType type) const;

private:
    struct EntityTypeHash {
        std::size_t operator()(EntityType type) const noexcept {
            return static_cast<std::size_t>(type);
        }
    };

    std::unordered_map<EntityType, Factory, EntityTypeHash> factories;
};

}
