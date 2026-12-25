#include "Explosion.hpp"

#include "BlockInteraction.hpp"
#include "Tools.hpp"
#include "World.hpp"
#include "entities/ai/Vision.hpp"
#include "entities/core/EntityManager.hpp"

#include <algorithm>
#include <cmath>
#include <vector>

namespace {

constexpr int MaximumDrops = 30;
constexpr int MaximumParticleBursts = 20;
constexpr float DropChance = 0.3f;
constexpr float CoverExposure = 0.3f; // damage factor when a wall is in the way

// Containers keep their contents in separate data, so they are never destroyed.
bool isProtected(Block block) {
    return block == Block::Chest || isBarrelBlock(block) || block == Block::Furnace ||
           block == Block::LitFurnace;
}

// Vanilla formula: full damage next to the blast, nothing at 2 * power blocks.
float blastDamage(float distance, float power, float exposure) {
    const float radius = power * 2.0f;
    if (distance >= radius)
        return 0.0f;
    const float impact = (1.0f - distance / radius) * exposure;
    if (impact <= 0.0f)
        return 0.0f;
    return (impact * impact + impact) * 0.5f * 7.0f * radius + 1.0f;
}

void dropFor(DroppedItems& items, Block block, Vec3 position) {
    if (isPlantBlock(block))
        return;
    if (block == Block::CoalOre || block == Block::DeepslateCoalOre) {
        items.spawnCraftStack(CraftItem::Coal, 1, position);
    } else if (block == Block::IronOre || block == Block::DeepslateIronOre) {
        items.spawnCraftStack(CraftItem::RawIron, 1, position);
    } else if (block == Block::DiamondOre || block == Block::DeepslateDiamondOre) {
        items.spawnCraftStack(CraftItem::Diamond, 1, position);
    } else {
        const Block dropped = block == Block::Stone      ? Block::Cobblestone
                              : block == Block::DirtPath ? Block::Dirt
                                                         : block;
        if (Inventory::isValidBlock(dropped))
            items.spawn(dropped, position);
    }
}

struct Removed {
    int x;
    int y;
    int z;
    Block block;
};

} // namespace

ExplosionResult createExplosion(World& world, DroppedItems& droppedItems,
                                BlockBreakParticles& particles, EntityManager& entities,
                                Entity* source, Vec3 center, Vec3 playerFeet, std::mt19937& random,
                                float power) {
    ExplosionResult result;
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    const float damageRadius = power * 2.0f;

    // ---- 1. who gets hurt (checked BEFORE the blocks disappear, so walls give cover) ----
    const auto exposureTo = [&](Vec3 target) {
        return Vision::canSee(world, center, target) ? 1.0f : CoverExposure;
    };

    {
        const Vec3 body{playerFeet.x, playerFeet.y + 0.9f, playerFeet.z};
        const float dx = body.x - center.x;
        const float dy = body.y - center.y;
        const float dz = body.z - center.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        const float damage = blastDamage(distance, power, exposureTo(body));
        if (damage > 0.0f) {
            const float impact = 1.0f - distance / damageRadius;
            const float horizontal = std::sqrt(dx * dx + dz * dz);
            const float nx = horizontal > 0.001f ? dx / horizontal : 0.0f;
            const float nz = horizontal > 0.001f ? dz / horizontal : 0.0f;
            result.playerDamage = damage;
            result.playerImpulse = {nx * 18.0f * impact, 6.5f * impact, nz * 18.0f * impact};
        }
    }

    for (const auto& entity : entities.entities()) {
        if (entity.get() == source || entity->dying || entity->dead)
            continue;
        const Vec3 body{entity->position.x, entity->position.y + entity->height * 0.5f,
                        entity->position.z};
        const float dx = body.x - center.x;
        const float dy = body.y - center.y;
        const float dz = body.z - center.z;
        const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
        const float damage = blastDamage(distance, power, exposureTo(body));
        if (damage <= 0.0f)
            continue;
        const float impact = 1.0f - distance / damageRadius;
        const float horizontal = std::sqrt(dx * dx + dz * dz);
        const float nx = horizontal > 0.001f ? dx / horizontal : 0.0f;
        const float nz = horizontal > 0.001f ? dz / horizontal : 0.0f;
        entity->hurt(damage, {nx * 14.0f * impact, 5.0f * impact, nz * 14.0f * impact});
    }

    // ---- 2. blocks: a rough sphere, ragged at the rim ----
    const float radius = power * 1.3f;
    const int reach = static_cast<int>(std::ceil(radius));
    const int centerX = static_cast<int>(std::floor(center.x));
    const int centerY = static_cast<int>(std::floor(center.y));
    const int centerZ = static_cast<int>(std::floor(center.z));
    std::vector<Removed> removed;
    for (int x = centerX - reach; x <= centerX + reach; ++x) {
        for (int y = centerY - reach; y <= centerY + reach; ++y) {
            if (y < 1 || y >= Chunk::Height)
                continue; // never dig through the world floor
            for (int z = centerZ - reach; z <= centerZ + reach; ++z) {
                const float dx = static_cast<float>(x) + 0.5f - center.x;
                const float dy = static_cast<float>(y) + 0.5f - center.y;
                const float dz = static_cast<float>(z) + 0.5f - center.z;
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                if (distance > radius)
                    continue;
                // Always inside 65% of the radius, fewer and fewer blocks toward the rim.
                if (distance > radius * (0.65f + 0.35f * unit(random)))
                    continue;
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, block) || block == Block::Air ||
                    isProtected(block)) {
                    continue;
                }
                if (world.setBlockAtWorld(x, y, z, Block::Air)) {
                    removed.push_back({x, y, z, block});
                    if (isTntBlock(block) && distance > 0.75f) {
                        result.chainTnt.push_back({static_cast<float>(x) + 0.5f,
                                                   static_cast<float>(y) + 0.5f,
                                                   static_cast<float>(z) + 0.5f});
                    }
                }
            }
        }
    }

    // Plants cannot hang in the air once the block under them is gone.
    for (const Removed& cell : removed) {
        for (int y = cell.y + 1; y <= cell.y + 2; ++y) {
            Block above = Block::Air;
            if (!world.tryGetBlockAtWorld(cell.x, y, cell.z, above) || !isPlantBlock(above)) {
                break;
            }
            world.setBlockAtWorld(cell.x, y, cell.z, Block::Air);
        }
    }

    int drops = 0;
    const std::size_t burstStride =
        std::max<std::size_t>(1, removed.size() / static_cast<std::size_t>(MaximumParticleBursts));
    for (std::size_t index = 0; index < removed.size(); ++index) {
        const Removed& cell = removed[index];
        if (index % burstStride == 0) {
            particles.spawnBurst(cell.block,
                                 {static_cast<float>(cell.x), static_cast<float>(cell.y),
                                  static_cast<float>(cell.z)});
        }
        if (isTntBlock(cell.block))
            continue; // lit by this blast, then explodes in turn
        if (drops < MaximumDrops && unit(random) < DropChance) {
            dropFor(droppedItems, cell.block,
                    {static_cast<float>(cell.x) + 0.5f, static_cast<float>(cell.y) + 0.5f,
                     static_cast<float>(cell.z) + 0.5f});
            ++drops;
        }
    }

    if (source != nullptr)
        source->dead = true;
    return result;
}
