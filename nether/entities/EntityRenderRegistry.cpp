#include "EntityRenderRegistry.hpp"

#include "NetherEntity.hpp"

#include <utility>

namespace nether {

bool EntityRenderRegistry::registerRenderer(
    EntityType type,
    EntityRenderDefinition definition
) {
    if (definition.texturePath.empty() || !definition.buildVertices) {
        return false;
    }

    return renderers.emplace(type, std::move(definition)).second;
}

const EntityRenderDefinition* EntityRenderRegistry::find(
    EntityType type
) const {
    const auto it = renderers.find(type);

    if (it == renderers.end()) {
        return nullptr;
    }

    return &it->second;
}

} // namespace nether
