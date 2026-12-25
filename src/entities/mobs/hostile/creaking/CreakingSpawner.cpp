#include "entities/mobs/hostile/creaking/CreakingSpawner.hpp"

#include "World.hpp"

#include <algorithm>
#include <cmath>

namespace {

constexpr int ScanRadius = 24; // horizontal, 49 x 49 around the player
constexpr int ScanDown = 16;
constexpr int ScanUp = 16;
constexpr float WakeRange = 32.0f; // the player must be this close for a heart to wake
constexpr float ForgetRange = 64.0f;
constexpr float SpawnRadius = 16.0f;
constexpr float MinSpawnDistanceToPlayer = 10.0f;
constexpr std::size_t MaxHearts = 96;

bool isHeart(Block block) {
    return block == Block::CreakingHeartDormant || block == Block::CreakingHeartAwake;
}

bool isLogAt(const World& world, int x, int y, int z) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && isLogBlock(block);
}

} // namespace

Creaking* CreakingSpawner::aliveCreaking(const EntityManager& entities, Creaking* creaking) {
    if (creaking == nullptr)
        return nullptr;
    for (const auto& entity : entities.entities()) {
        if (entity.get() == creaking)
            return entity->dying || entity->dead ? nullptr : creaking;
    }
    return nullptr;
}

void CreakingSpawner::update(World& world, EntityManager& entities, Vec3 playerPosition, bool night,
                             float deltaTime) {
    scanTimer -= deltaTime;
    if (scanTimer <= 0.0f) {
        scanTimer = 0.2f;
        scanSlice(world, playerPosition);
    }
    tickTimer -= deltaTime;
    if (tickTimer <= 0.0f) {
        tickTimer = 0.5f;
        tickHearts(world, entities, playerPosition, night);
    }
}

// One vertical slice (49 x 33 cells) of the area around the player per call: the whole area is
// swept in about 10 seconds.
void CreakingSpawner::scanSlice(World& world, Vec3 playerPosition) {
    const int centerX = static_cast<int>(std::floor(playerPosition.x));
    const int centerY = static_cast<int>(std::floor(playerPosition.y));
    const int centerZ = static_cast<int>(std::floor(playerPosition.z));
    const int x = centerX - ScanRadius + slice;
    slice = (slice + 1) % (2 * ScanRadius + 1);
    for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
        for (int y = centerY - ScanDown; y <= centerY + ScanUp; ++y) {
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y, z, block) || !isHeart(block))
                continue;
            const bool known = std::any_of(hearts.begin(), hearts.end(), [&](const Heart& heart) {
                return heart.x == x && heart.y == y && heart.z == z;
            });
            if (!known && hearts.size() < MaxHearts)
                hearts.push_back({x, y, z});
        }
    }
}

void CreakingSpawner::tickHearts(World& world, EntityManager& entities, Vec3 playerPosition,
                                 bool night) {
    for (std::size_t index = 0; index < hearts.size();) {
        Heart& heart = hearts[index];
        heart.creaking = aliveCreaking(entities, heart.creaking);
        Block block = Block::Air;
        const bool loaded = world.tryGetBlockAtWorld(heart.x, heart.y, heart.z, block);
        const float dx = static_cast<float>(heart.x) + 0.5f - playerPosition.x;
        const float dy = static_cast<float>(heart.y) + 0.5f - playerPosition.y;
        const float dz = static_cast<float>(heart.z) + 0.5f - playerPosition.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);

        // Broken, unloaded or far away: forget it (its Creaking falls apart).
        if (!loaded || !isHeart(block) || distance > ForgetRange) {
            if (heart.creaking != nullptr)
                heart.creaking->collapse();
            hearts.erase(hearts.begin() + static_cast<std::ptrdiff_t>(index));
            continue;
        }

        heart.cooldown = std::max(0.0f, heart.cooldown - 0.5f);
        const bool betweenLogs = isLogAt(world, heart.x, heart.y + 1, heart.z) &&
                                 isLogAt(world, heart.x, heart.y - 1, heart.z);
        const bool active = night && betweenLogs && distance <= WakeRange;
        if (active) {
            if (block == Block::CreakingHeartDormant) {
                world.setTransientBlockAtWorld(heart.x, heart.y, heart.z,
                                               Block::CreakingHeartAwake);
            }
            if (heart.creaking == nullptr && heart.cooldown <= 0.0f) {
                heart.creaking = trySpawn(world, entities, heart, playerPosition);
                heart.cooldown = heart.creaking != nullptr ? 0.0f : 3.0f;
            }
        } else {
            if (block == Block::CreakingHeartAwake) {
                world.setTransientBlockAtWorld(heart.x, heart.y, heart.z,
                                               Block::CreakingHeartDormant);
            }
            if (heart.creaking != nullptr) {
                heart.creaking->collapse();
                heart.creaking = nullptr;
                heart.cooldown = 10.0f;
            }
        }
        ++index;
    }
}

// A random spot on the ground within 16 blocks of the heart: solid below, 3 free cells above, no
// water, not too close to the player.
Creaking* CreakingSpawner::trySpawn(World& world, EntityManager& entities, const Heart& heart,
                                    Vec3 playerPosition) {
    std::uniform_real_distribution<float> offset(-SpawnRadius, SpawnRadius);
    for (int attempt = 0; attempt < 30; ++attempt) {
        const int x = heart.x + static_cast<int>(std::floor(offset(random)));
        const int z = heart.z + static_cast<int>(std::floor(offset(random)));
        if (!world.isChunkLoadedAt(x, z))
            continue;
        const float ox = static_cast<float>(x) + 0.5f - playerPosition.x;
        const float oz = static_cast<float>(z) + 0.5f - playerPosition.z;
        if (ox * ox + oz * oz < MinSpawnDistanceToPlayer * MinSpawnDistanceToPlayer)
            continue;
        for (int y = heart.y + 8; y >= heart.y - 8; --y) {
            if (!world.isSolidAtBlock(x, y - 1, z))
                continue;
            Block ground = Block::Air; // not on a tree: leaves and logs are no ground
            if (world.tryGetBlockAtWorld(x, y - 1, z, ground) &&
                (isLeavesBlock(ground) || isLogBlock(ground)))
                continue;
            if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                world.isSolidAtBlock(x, y + 2, z)) {
                break; // no room here (the ground below is a ceiling of a cave, a tree ...)
            }
            Block feet = Block::Air;
            if (world.tryGetBlockAtWorld(x, y, z, feet) && isWaterBlock(feet))
                break;
            auto creaking = std::make_unique<Creaking>(Vec3{
                static_cast<float>(x) + 0.5f, static_cast<float>(y), static_cast<float>(z) + 0.5f});
            return static_cast<Creaking*>(entities.spawn(std::move(creaking)));
        }
    }
    return nullptr;
}
