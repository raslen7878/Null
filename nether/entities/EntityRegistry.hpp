#pragma once

#include "EntityType.hpp"
#include "NetherEntity.hpp"

#include <functional>
#include <memory>
#include <unordered_map>

namespace nether {

class EntityRegistry {
public:
    using Factory = std::function<std::unique_ptr<NetherEntity>(Vec3)>;

    bool registerType(EntityType type, Factory factory);

    std::unique_ptr<NetherEntity> create(
        EntityType type,
        Vec3 position
    ) const;

    bool contains(EntityType type) const;

private:
    struct EntityTypeHash {
        std::size_t operator()(EntityType type) const noexcept {
            return static_cast<std::size_t>(type);
        }
    };

    std::unordered_map<EntityType, Factory, EntityTypeHash> factories;
};

} // namespace nether
