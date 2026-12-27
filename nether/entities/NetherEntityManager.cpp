#include "NetherEntityManager.hpp"
#include "NetherEntityPhysics.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace nether {

NetherEntity& NetherEntityManager::add(
    std::unique_ptr<NetherEntity> entity) {

    if (!entity) {
        throw std::invalid_argument(
            "NetherEntityManager cannot add a null entity");
    }

    entities.push_back(std::move(entity));
    return *entities.back();
}

void NetherEntityManager::removeDead() {
    if (onRemoved) {   // REDSTONE_NETHER_MOBS
        for (const auto& entity : entities)
            if (!entity->isAlive()) onRemoved(*entity);
    }
    entities.erase(
        std::remove_if(entities.begin(), entities.end(),
            [](const std::unique_ptr<NetherEntity>& entity) {
                return !entity->isAlive();
            }),
        entities.end());
}

void NetherEntityManager::update(float deltaTime, Vec3 playerPosition) {
    for (auto& entity : entities) {
        if (entity->isAlive()) {
            entity->update(deltaTime, playerPosition);
        }
    }
    removeDead();
}

void NetherEntityManager::update(
    float deltaTime, Vec3 playerPosition,
    const NetherEntityPhysics::SolidBlockQuery& solidAt) {

    EntityContext context;
    context.playerPosition = playerPosition;
    context.playerEye = {playerPosition.x,
                         playerPosition.y + Player::EyeHeight,
                         playerPosition.z};
    context.solidAt = solidAt;
    update(deltaTime, context);
}

void NetherEntityManager::update(float deltaTime,
                                 const EntityContext& context) {
    EntityContext local = context;
    local.spawn = [this](std::unique_ptr<NetherEntity> entity) {
        if (entity) pendingSpawns.push_back(std::move(entity));
    };
    local.damageMobsNear = [this](Vec3 at, float radius, float damage, int skipType) {
        return damageNear(at, radius, damage, skipType);
    };

    for (std::size_t i = 0; i < entities.size(); ++i) {
        NetherEntity& entity = *entities[i];
        if (!entity.isAlive()) continue;
        entity.think(deltaTime, local);
        if (local.solidAt && entity.usesPhysics()) {
            NetherEntityPhysics::step(entity, deltaTime, local.solidAt);
        }
    }

    for (auto& spawned : pendingSpawns) entities.push_back(std::move(spawned));
    pendingSpawns.clear();
    removeDead();
}

int NetherEntityManager::damageNear(Vec3 at, float radius, float damage, int skipType) {
    int hurt = 0;
    for (auto& entity : entities) {
        if (!entity->isAlive()) continue;
        const EntityType type = entity->type();
        if (type == EntityType::Fireball || type == EntityType::BlazeFireball
            || static_cast<int>(type) == skipType) continue;

        const Vec3 p = entity->position();
        const float half = entity->width() * 0.5f;
        const float height = entity->height();
        const float nearestX = std::min(std::max(at.x, p.x - half), p.x + half);
        const float nearestY = std::min(std::max(at.y, p.y), p.y + height);
        const float nearestZ = std::min(std::max(at.z, p.z - half), p.z + half);
        const float dx = at.x - nearestX;
        const float dy = at.y - nearestY;
        const float dz = at.z - nearestZ;
        if (dx * dx + dy * dy + dz * dz > radius * radius) continue;

        // Pushed away from the point.
        float ax = p.x - at.x;
        float ay = p.y + height * 0.5f - at.y;
        float az = p.z - at.z;
        const float length = std::sqrt(ax * ax + ay * ay + az * az);
        if (length > 0.001f) {
            ax /= length;
            ay /= length;
            az /= length;
        } else {
            ax = 0.0f;
            ay = 1.0f;
            az = 0.0f;
        }
        if (entity->hurt(damage, Vec3{ax * 6.0f, ay * 3.0f + 3.0f, az * 6.0f})) ++hurt;
    }
    return hurt;
}

void NetherEntityManager::clear() {
    entities.clear();
}

NetherEntity* NetherEntityManager::at(std::size_t index) {
    return index < entities.size() ? entities[index].get() : nullptr;
}

const NetherEntity* NetherEntityManager::at(std::size_t index) const {
    return index < entities.size() ? entities[index].get() : nullptr;
}

} // namespace nether
