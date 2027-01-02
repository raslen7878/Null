#include "NetherEntityRegistration.hpp"

#include "../entity/hostile/Piglin/NetherPiglin.hpp"
#include "../entity/hostile/Piglin/NetherPiglinModel.hpp"
#include "../entity/hostile/zombifiedpiglin/NetherZombifiedPiglin.hpp"
#include "../entity/hostile/magmacube/NetherMagmaCube.hpp"
#include "../entity/hostile/ghast/NetherGhast.hpp"
#include "../entity/hostile/ghast/NetherGhastModel.hpp"
#include "../entity/hostile/hoglin/NetherHoglin.hpp"
#include "../entity/environment/flame/NetherFlame.hpp"
#include "../entity/environment/flame/NetherFlameModel.hpp"
#include "../entity/hostile/hoglin/NetherHoglinModel.hpp"
#include "../entity/projectile/fireball/NetherFireball.hpp"
#include "../entity/projectile/fireball/NetherFireballModel.hpp"
#include "../entity/hostile/witherskeleton/NetherWitherSkeleton.hpp"
#include "../entity/hostile/witherskeleton/NetherWitherSkeletonModel.hpp"
#include "../entity/hostile/blaze/NetherBlaze.hpp"
#include "../entity/hostile/blaze/NetherBlazeModel.hpp"
#include "../entity/projectile/fireball/NetherBlazeFireball.hpp"
#include "../entity/hostile/blaze/NetherSpawnerBlaze.hpp"

#include <filesystem>
#include <memory>
#include <string>
#include <utility>

// Normally set by CMake next to NETHER_PIGLIN_TEXTURE_PATH; this fallback is
// relative to the working directory.
#ifndef NETHER_HOGLIN_TEXTURE_PATH
#define NETHER_HOGLIN_TEXTURE_PATH "nether/assets/textures/entity/hoglin/hoglin.png"
#endif

namespace nether {
namespace {

// The Ghast and Fireball textures sit next to the Hoglin's:
// <textures>/entity/<mob>/<file>.png
std::string entityTexture(const char* folder, const char* file) {
    const std::filesystem::path hoglin(NETHER_HOGLIN_TEXTURE_PATH);
    return (hoglin.parent_path().parent_path() / folder / file).string();
}

} // namespace

void registerNetherEntities(
    EntityRegistry& entityRegistry,
    EntityRenderRegistry& renderRegistry
) {
    entityRegistry.registerType(
        EntityType::Piglin,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherPiglin>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::Piglin,
        EntityRenderDefinition{
            NETHER_PIGLIN_TEXTURE_PATH,
            [](const NetherEntity& entity) {
                // The registry only hands Piglins to this renderer.
                return NetherPiglinModel::buildVertices(
                    static_cast<const NetherPiglin&>(entity).pose());
            },
            {}
        }
    );

    // ZOMBIFIED_PIGLIN
    entityRegistry.registerType(
        EntityType::ZombifiedPiglin,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherZombifiedPiglin>(position);
        }
    );

    {
        std::string skin = entityTexture("zombified_piglin", "zombified_piglin.png");
        if (!std::filesystem::exists(skin)) skin = NETHER_PIGLIN_TEXTURE_PATH;
        renderRegistry.registerRenderer(
            EntityType::ZombifiedPiglin,
            EntityRenderDefinition{
                skin,
                [](const NetherEntity& entity) {
                    return NetherPiglinModel::buildVertices(
                        static_cast<const NetherPiglin&>(entity).pose());
                },
                {}
            }
        );
    }

    // MAGMA_CUBE
    entityRegistry.registerType(
        EntityType::MagmaCube,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherMagmaCube>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::MagmaCube,
        EntityRenderDefinition{
            entityTexture("magma_cube", "magmacube.png"),
            [](const NetherEntity& entity) {
                return static_cast<const NetherMagmaCube&>(entity).vertices();
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::Hoglin,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherHoglin>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::Hoglin,
        EntityRenderDefinition{
            NETHER_HOGLIN_TEXTURE_PATH,
            [](const NetherEntity& entity) {
                return NetherHoglinModel::buildVertices(
                    static_cast<const NetherHoglin&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::Ghast,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherGhast>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::Ghast,
        EntityRenderDefinition{
            entityTexture("ghast", "ghast.png"),
            [](const NetherEntity& entity) {
                return NetherGhastModel::buildVertices(
                    static_cast<const NetherGhast&>(entity).pose());
            },
            // The mouth is open while it charges a fireball.
            [](const NetherEntity& entity) {
                return static_cast<const NetherGhast&>(entity).charging()
                    ? entityTexture("ghast", "ghast_shooting.png")
                    : entityTexture("ghast", "ghast.png");
            }
        }
    );

    entityRegistry.registerType(
        EntityType::Fireball,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherFireball>(position, Vec3{});
        }
    );

    renderRegistry.registerRenderer(
        EntityType::Fireball,
        EntityRenderDefinition{
            entityTexture("fireball", "fireball.png"),
            [](const NetherEntity& entity) {
                return NetherFireballModel::buildVertices(
                    static_cast<const NetherFireball&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::Flame,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherFlame>(position);
        }
    );

    // fire_sheet.png = fire_0.png and fire_1.png side by side (made by the install script):
    // two strips of 32 frames, 16x16 each.
    renderRegistry.registerRenderer(
        EntityType::Flame,
        EntityRenderDefinition{
            entityTexture("flame", "fire_sheet.png"),
            [](const NetherEntity& entity) {
                return NetherFlameModel::buildVertices(
                    static_cast<const NetherFlame&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::Blaze,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherBlaze>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::Blaze,
        EntityRenderDefinition{
            entityTexture("blaze", "blaze.png"),
            [](const NetherEntity& entity) {
                return NetherBlazeModel::buildVertices(
                    static_cast<const NetherBlaze&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::BlazeFireball,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherBlazeFireball>(position, Vec3{});
        }
    );

    // The small fireball uses the Ghast fireball's sprite, drawn smaller.
    renderRegistry.registerRenderer(
        EntityType::BlazeFireball,
        EntityRenderDefinition{
            entityTexture("fireball", "fireball.png"),
            [](const NetherEntity& entity) {
                return NetherFireballModel::buildVertices(
                    static_cast<const NetherBlazeFireball&>(entity).pose());
            },
            {}
        }
    );

    // The little blaze spinning inside a blaze spawner's cage.
    entityRegistry.registerType(
        EntityType::SpawnerBlaze,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherSpawnerBlaze>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::SpawnerBlaze,
        EntityRenderDefinition{
            entityTexture("blaze", "blaze.png"),
            [](const NetherEntity& entity) {
                return NetherBlazeModel::buildVertices(
                    static_cast<const NetherSpawnerBlaze&>(entity).pose());
            },
            {}
        }
    );

    entityRegistry.registerType(
        EntityType::WitherSkeleton,
        [](Vec3 position) -> std::unique_ptr<NetherEntity> {
            return std::make_unique<NetherWitherSkeleton>(position);
        }
    );

    renderRegistry.registerRenderer(
        EntityType::WitherSkeleton,
        EntityRenderDefinition{
            entityTexture("wither_skeleton", "wither_skeleton_armed.png"),
            [](const NetherEntity& entity) {
                return NetherWitherSkeletonModel::buildVertices(
                    static_cast<const NetherWitherSkeleton&>(entity).pose());
            },
            {}
        }
    );
}

} // namespace nether
