#include "EntityManager.hpp"

#include <algorithm>

namespace end_dim {

void EntityManager::update(float deltaTime, const EntityContext& context) {
    std::vector<std::unique_ptr<Entity>> born;
    for (auto& entity : entities) {
        entity->update(deltaTime, context);
        for (auto& child : entity->takeSpawned()) born.push_back(std::move(child));
    }
    for (auto& child : born) entities.push_back(std::move(child));
}

void EntityManager::removeFinished() {
    entities.erase(std::remove_if(entities.begin(), entities.end(),
                                  [](const std::unique_ptr<Entity>& entity) {
                                      return entity->removable();
                                  }),
                   entities.end());
}

}
