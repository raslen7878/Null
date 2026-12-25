#pragma once

#include "EntityType.hpp"
#include "NetherMobRenderer.hpp"

#include <functional>
#include <string>
#include <unordered_map>
#include <vector>

namespace nether {

class NetherEntity;

struct EntityRenderDefinition {
    std::string texturePath;
    std::function<std::vector<MobVertex>(const NetherEntity&)> buildVertices;
    // Optional: a different texture for some states (a Ghast with its mouth open).
    // texturePath above is always the default and the fallback.
    std::function<std::string(const NetherEntity&)> texturePathFor;
};

class EntityRenderRegistry {
public:
    bool registerRenderer(
        EntityType type,
        EntityRenderDefinition definition
    );

    const EntityRenderDefinition* find(EntityType type) const;

private:
    struct EntityTypeHash {
        std::size_t operator()(EntityType type) const noexcept {
            return static_cast<std::size_t>(type);
        }
    };

    std::unordered_map<EntityType, EntityRenderDefinition, EntityTypeHash>
        renderers;
};

} // namespace nether
