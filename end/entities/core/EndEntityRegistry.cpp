#include "EndEntityRegistry.hpp"

#include <utility>

namespace end_dim {

bool EntityRegistry::registerType(EntityType type, Factory factory) {
    if (!factory) return false;
    return factories.emplace(type, std::move(factory)).second;
}

std::unique_ptr<Entity> EntityRegistry::create(EntityType type, Vec3 position) const {
    const auto found = factories.find(type);
    if (found == factories.end()) return nullptr;
    return found->second(position);
}

bool EntityRegistry::contains(EntityType type) const {
    return factories.find(type) != factories.end();
}

}
