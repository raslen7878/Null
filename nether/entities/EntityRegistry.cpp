#include "EntityRegistry.hpp"

#include <utility>

namespace nether {

bool EntityRegistry::registerType(EntityType type, Factory factory) {
    if (!factory) {
        return false;
    }

    return factories.emplace(type, std::move(factory)).second;
}

std::unique_ptr<NetherEntity> EntityRegistry::create(
    EntityType type,
    Vec3 position
) const {
    const auto it = factories.find(type);

    if (it == factories.end()) {
        return nullptr;
    }

    return it->second(position);
}

bool EntityRegistry::contains(EntityType type) const {
    return factories.find(type) != factories.end();
}

} // namespace nether
