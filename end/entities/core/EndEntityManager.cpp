#include "EndEntityManager.hpp"

#include <algorithm>
#include <cmath>
#include <utility>

namespace end_dim {
namespace {

constexpr float VoidY = 0.0f;
constexpr float HitPadding = 0.1f;

}

Entity* EntityManager::spawn(std::unique_ptr<Entity> entity) {
    if (!entity) return nullptr;
    list.push_back(std::move(entity));
    return list.back().get();
}

Entity* EntityManager::spawn(EntityType type, Vec3 position,
                             const EntityRegistry& registry) {
    return spawn(registry.create(type, position));
}

void EntityManager::update(EntityWorldView& world, Vec3 playerPosition, float deltaTime) {
    for (auto& entity : list) {
        entity->tickTimers(deltaTime);
        entity->update(world, playerPosition, deltaTime);
        if (entity->position.y < VoidY) entity->dead = true;
    }
    list.erase(std::remove_if(list.begin(), list.end(),
                              [](const std::unique_ptr<Entity>& entity) {
                                  return entity->dead;
                              }),
               list.end());
}

void EntityManager::draw(unsigned int shaderProgram) const {
    for (const auto& entity : list) entity->draw(shaderProgram);
}

void EntityManager::clear() { list.clear(); }

bool EntityManager::rayBox(Vec3 origin, Vec3 direction, Vec3 minimum, Vec3 maximum,
                           float& distance) {
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    const float low[3] = {minimum.x, minimum.y, minimum.z};
    const float high[3] = {maximum.x, maximum.y, maximum.z};
    float nearDistance = 0.0f;
    float farDistance = 1.0e9f;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::abs(d[axis]) < 1.0e-8f) {
            if (o[axis] < low[axis] || o[axis] > high[axis]) return false;
            continue;
        }
        float first = (low[axis] - o[axis]) / d[axis];
        float second = (high[axis] - o[axis]) / d[axis];
        if (first > second) std::swap(first, second);
        nearDistance = std::max(nearDistance, first);
        farDistance = std::min(farDistance, second);
        if (nearDistance > farDistance) return false;
    }
    distance = nearDistance;
    return true;
}

bool EntityManager::raycast(Vec3 origin, Vec3 direction, float maxDistance,
                            Entity*& hit, float& distance) const {
    hit = nullptr;
    float bestDistance = maxDistance;
    for (const auto& entity : list) {
        if (entity->dying || entity->dead) continue;
        const float half = entity->width * 0.5f + HitPadding;
        const Vec3 minimum{entity->position.x - half, entity->position.y,
                           entity->position.z - half};
        const Vec3 maximum{entity->position.x + half,
                           entity->position.y + entity->height,
                           entity->position.z + half};
        float candidateDistance = 0.0f;
        if (rayBox(origin, direction, minimum, maximum, candidateDistance)
            && candidateDistance <= bestDistance) {
            bestDistance = candidateDistance;
            hit = entity.get();
        }
    }
    distance = bestDistance;
    return hit != nullptr;
}

}
