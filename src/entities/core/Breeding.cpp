#include "entities/core/Breeding.hpp"

#include "World.hpp"
#include "entities/mobs/passive/frog/Frog.hpp"
#include "entities/mobs/passive/frog/Frogspawn.hpp"
#include "entities/mobs/passive/turtle/Turtle.hpp" // TURTLE_EGGS
#include "entities/mobs/passive/wolf/Wolf.hpp"     // WOLF_TAME
#include "entities/mobs/passive/parrot/Parrot.hpp" // PARROT_V1
#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1
#include "entities/mobs/passive/cat/Cat.hpp"       // CAT

#include <algorithm>
#include <cmath>
#include <random> // TURTLE_EGGS
#include <vector>

namespace Breeding {

namespace {

constexpr float RadToDeg = 57.29577951f;

// MULE: a horse and a donkey can mate; their foal is a mule.
bool canMate(MobType a, MobType b) {
    return a == b || (a == MobType::Horse && b == MobType::Donkey) ||
           (a == MobType::Donkey && b == MobType::Horse);
}

MobType offspringType(MobType a, MobType b) {
    return a == b ? a : MobType::Mule;
}

float wrapDegrees(float degrees) {
    while (degrees > 180.0f)
        degrees -= 360.0f;
    while (degrees < -180.0f)
        degrees += 360.0f;
    return degrees;
}

float bearingTo(const Entity& from, Vec3 target) {
    return std::atan2(target.x - from.position.x, target.z - from.position.z) * RadToDeg;
}

// Nearest water surface (a water block with no water above it) within 16 blocks.
bool findWater(World& world, Vec3 from, Vec3& out) {
    const int centerX = static_cast<int>(std::floor(from.x));
    const int centerZ = static_cast<int>(std::floor(from.z));
    const int top = static_cast<int>(std::floor(from.y)) + 2;
    int best = 17 * 17 * 2;
    bool found = false;
    for (int dz = -16; dz <= 16; ++dz) {
        for (int dx = -16; dx <= 16; ++dx) {
            const int distance = dx * dx + dz * dz;
            if (distance >= best || !world.isChunkLoadedAt(centerX + dx, centerZ + dz))
                continue;
            for (int y = top; y >= top - 9; --y) {
                Block here = Block::Air;
                Block above = Block::Air;
                if (world.tryGetBlockAtWorld(centerX + dx, y, centerZ + dz, here) &&
                    isWaterBlock(here) &&
                    world.tryGetBlockAtWorld(centerX + dx, y + 1, centerZ + dz, above) &&
                    !isWaterBlock(above)) {
                    best = distance;
                    out = Vec3{static_cast<float>(centerX + dx) + 0.5f,
                               static_cast<float>(y) + 14.0f / 16.0f,
                               static_cast<float>(centerZ + dz) + 0.5f};
                    found = true;
                    break;
                }
            }
        }
    }
    return found;
}

// TURTLE_EGGS: a pregnant turtle walks to its home beach and digs 1-4 eggs into sand.
bool eggSpotAt(World& world, int x, int y, int z) {
    Block here = Block::Air;
    Block below = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, here) && here == Block::Air &&
           world.tryGetBlockAtWorld(x, y - 1, z, below) &&
           (below == Block::Sand || below == Block::RedSand);
}

bool findEggSpot(World& world, Vec3 around, int radius, Vec3& out) {
    static std::mt19937 engine{std::random_device{}()};
    const int centerX = static_cast<int>(std::floor(around.x));
    const int centerZ = static_cast<int>(std::floor(around.z));
    const int top = static_cast<int>(std::floor(around.y)) + 3;
    std::vector<Vec3> spots;
    for (int dz = -radius; dz <= radius; ++dz) {
        for (int dx = -radius; dx <= radius; ++dx) {
            if (!world.isChunkLoadedAt(centerX + dx, centerZ + dz))
                continue;
            for (int y = top; y >= top - 7; --y) {
                if (eggSpotAt(world, centerX + dx, y, centerZ + dz)) {
                    spots.push_back(Vec3{static_cast<float>(centerX + dx) + 0.5f,
                                         static_cast<float>(y),
                                         static_cast<float>(centerZ + dz) + 0.5f});
                    break;
                }
            }
        }
    }
    if (spots.empty())
        return false;
    out = spots[std::uniform_int_distribution<std::size_t>(0, spots.size() - 1)(engine)];
    return true;
}

void updatePregnantTurtle(Entity& entity, World& world) {
    if (!entity.hasSpawnTarget && entity.pregnantSearch <= 0.0f) {
        entity.pregnantSearch = 3.0f;
        const Vec3 home = static_cast<Turtle&>(entity).homePosition();
        entity.hasSpawnTarget = findEggSpot(world, home, 6, entity.spawnTarget) ||
                                findEggSpot(world, entity.position, 14, entity.spawnTarget);
    }
    if (!entity.hasSpawnTarget)
        return;
    const float dx = entity.spawnTarget.x - entity.position.x;
    const float dz = entity.spawnTarget.z - entity.position.z;
    if (dx * dx + dz * dz > 0.8f * 0.8f) {
        entity.hasMate = true; // Turtle::update walks towards matePosition
        entity.matePosition = entity.spawnTarget;
        return;
    }
    static std::mt19937 engine{std::random_device{}()};
    const int x = static_cast<int>(std::floor(entity.spawnTarget.x));
    const int y = static_cast<int>(std::floor(entity.spawnTarget.y + 0.01f));
    const int z = static_cast<int>(std::floor(entity.spawnTarget.z));
    if (eggSpotAt(world, x, y, z)) {
        const int count = std::uniform_int_distribution<int>(1, 4)(engine);
        world.setBlockAtWorld(x, y, z, turtleEggBlock(count, 0));
        entity.pendingSounds.push_back(MobSound::TurtleLayEgg);
        entity.heartBurst = 5;
        entity.pregnantTimer = 0.0f;
        entity.hasSpawnTarget = false;
    } else {
        entity.hasSpawnTarget = false; // somebody built there: look for another spot
        entity.pregnantSearch = 0.0f;
    }
}

} // namespace

bool isBreedable(MobType type) {
    switch (type) {
    case MobType::Cow:
    case MobType::Sheep:
    case MobType::Goat:
    case MobType::Pig:
    case MobType::Chicken:
    case MobType::Fox:
    case MobType::Rabbit:
    case MobType::Frog:
    case MobType::Horse:
    case MobType::Donkey: // BREED_EQUINES
    case MobType::Llama:
    case MobType::Camel:     // HAY_BALE
    case MobType::Nautilus:  // BREED_NAUTILUS
    case MobType::PolarBear: // BREED_POLAR
    case MobType::Ocelot: // OCELOT_V1 (cod or salmon, once it trusts you)
    case MobType::Panda:     // PANDA_V1
    case MobType::Turtle:    // TURTLE_EGGS (seagrass; no baby: the mother lays eggs)
    case MobType::Cat:       // CAT (only tamed ones: Cat::breedingBlocked)
    case MobType::Wolf:      // WOLF_TAME (only tamed ones: Wolf::breedingBlocked)
        return true;
    default:
        return false;
    }
}

bool isBreedingFood(MobType type, CraftItem item) {
    switch (type) {
    case MobType::Cow:
    case MobType::Sheep:
    case MobType::Goat:
        return item == CraftItem::Wheat;
    case MobType::Pig:
        return item == CraftItem::Carrot || item == CraftItem::Potato;
    case MobType::Chicken:
        return item == CraftItem::WheatSeeds;
    case MobType::Fox:
        return item == CraftItem::SweetBerries;
    case MobType::Rabbit:
        return item == CraftItem::Carrot;
    case MobType::Frog:
        return item == CraftItem::SlimeBall;
    case MobType::Horse:
    case MobType::Donkey:
        return item == CraftItem::GoldenCarrot;
    case MobType::Nautilus:
        return item == CraftItem::Pufferfish; // BREED_NAUTILUS
    case MobType::Ocelot: // OCELOT_V1
    case MobType::PolarBear:                  // BREED_POLAR
        return item == CraftItem::RawCod || item == CraftItem::RawSalmon;
    case MobType::Cat: // CAT
        return item == CraftItem::RawCod || item == CraftItem::RawSalmon;
    case MobType::Wolf:
        return Wolf::isFood(item); // WOLF_TAME
    default:
        return false;
    }
}

bool makeLove(Entity& animal) {
    if (!isBreedable(animal.mobType()) || animal.breedingBlocked() // WOLF_TAME
        || animal.dying || animal.dead || animal.isBaby() || animal.loveTimer > 0.0f ||
        animal.breedCooldown > 0.0f || animal.pregnantTimer > 0.0f) {
        return false;
    }
    animal.loveTimer = LoveSeconds;
    animal.heartBurst = 7;
    return true;
}

bool tryFeed(Entity& animal, CraftItem item) {
    // PARROT_V1: seeds tame a wild parrot (1 in 3, the seed is used up); a cookie kills it.
    if (animal.mobType() == MobType::Parrot && !animal.dying && !animal.dead) {
        Parrot& parrot = static_cast<Parrot&>(animal);
        if (Parrot::isSeed(item))
            return parrot.feedSeed();
        if (item == CraftItem::Cookie) {
            parrot.poison();
            return true;
        }
    }
    // OCELOT_V1: raw fish offered to a wild adult ocelot: 1 in 3 wins its trust.
    if (animal.mobType() == MobType::Ocelot && !animal.dying && !animal.dead &&
        !animal.isBaby() && isBreedingFood(MobType::Ocelot, item) &&
        !static_cast<Ocelot&>(animal).isTrusted()) {
        static_cast<Ocelot&>(animal).tryTrust();
        return true;
    }
    // CAT: raw cod or salmon offered to a wild adult cat: 1 in 3 tames it.
    if (animal.mobType() == MobType::Cat && !animal.dying && !animal.dead &&
        !animal.isBaby() && isBreedingFood(MobType::Cat, item) &&
        !static_cast<Cat&>(animal).isTamed()) {
        static_cast<Cat&>(animal).tryTame();
        return true;
    }
    if (animal.dying || animal.dead || animal.breedingBlocked() // WOLF_TAME
        || !isBreedingFood(animal.mobType(), item)) {
        return false;
    }
    if (animal.isBaby()) {
        animal.advanceGrowth(GrowthBoostSeconds);
        animal.heartBurst = 3;
        return true;
    }
    return makeLove(animal);
}

bool tryFeedBlock(Entity& animal, Block block) { // HAY_BALE
    const MobType type = animal.mobType();
    const bool hayFood =
        block == Block::HayBlock && (type == MobType::Llama || type == MobType::Camel);
    const bool seagrassFood =
        block == Block::Seagrass &&
        (type == MobType::Nautilus || type == MobType::Turtle); // BREED_NAUTILUS / TURTLE_EGGS
    const bool bambooFood = type == MobType::Panda && block == Block::Bamboo; // PANDA_V1
    if (!(hayFood || seagrassFood || bambooFood) || animal.dying || animal.dead) {
        return false;
    }
    if (animal.isBaby()) {
        animal.advanceGrowth(GrowthBoostSeconds);
        animal.heartBurst = 3;
        return true;
    }
    return makeLove(animal);
}

void update(std::vector<std::unique_ptr<Entity>>& list, World& world, float deltaTime,
            const BabyFactory& factory) {
    constexpr float SeekRange = 10.0f;
    constexpr float MeetDistance = 1.3f;
    constexpr float WalkSpeed = 1.6f;
    constexpr float MeetSeconds = 2.5f;      // BREED_PAUSE: how long they look at each other
    constexpr float FacingTolerance = 45.0f; // degrees: heads must point at each other
    constexpr float PregnantSeconds = 120.0f;
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        entity->hasMate = false;
        entity->loveTimer = std::max(0.0f, entity->loveTimer - deltaTime);
        entity->breedCooldown = std::max(0.0f, entity->breedCooldown - deltaTime);
        if (entity->loveTimer <= 0.0f)
            entity->meetTimer = 0.0f;
        if (entity->pregnantTimer <= 0.0f)
            continue;
        // A pregnant frog walks to the nearest water and lays its frogspawn there.
        entity->pregnantTimer -= deltaTime;
        entity->pregnantSearch -= deltaTime;
        if (entity->dying || entity->dead) {
            entity->pregnantTimer = 0.0f;
            continue;
        }
        if (entity->mobType() == MobType::Turtle) { // TURTLE_EGGS
            updatePregnantTurtle(*entity, world);
            continue;
        }
        if (!entity->hasSpawnTarget && entity->pregnantSearch <= 0.0f) {
            entity->pregnantSearch = 3.0f;
            entity->hasSpawnTarget = findWater(world, entity->position, entity->spawnTarget);
        }
        if (entity->hasSpawnTarget) {
            const float dx = entity->spawnTarget.x - entity->position.x;
            const float dz = entity->spawnTarget.z - entity->position.z;
            const float distance = std::sqrt(dx * dx + dz * dz);
            if (distance <= 1.2f) {
                if (entity->mobType() == MobType::Frog) {
                    born.push_back(std::make_unique<Frogspawn>(
                        entity->spawnTarget, static_cast<Frog*>(entity.get())->variant()));
                }
                entity->pregnantTimer = 0.0f;
                entity->hasSpawnTarget = false;
                entity->heartBurst = 5;
            } else {
                entity->knockback.x = dx / distance * WalkSpeed;
                entity->knockback.z = dz / distance * WalkSpeed;
                entity->hasMate = true;
                entity->matePosition = entity->spawnTarget;
            }
        }
        if (entity->pregnantTimer <= 0.0f)
            entity->hasSpawnTarget = false;
    }
    for (const auto& entity : list) {
        if (entity->loveTimer <= 0.0f || entity->dying || entity->dead || entity->isBaby()) {
            continue;
        }
        Entity* partner = nullptr;
        float best = SeekRange * SeekRange;
        for (const auto& other : list) {
            if (other.get() == entity.get() || !canMate(entity->mobType(), other->mobType()) ||
                other->loveTimer <= 0.0f || other->dying || other->dead || other->isBaby()) {
                continue;
            }
            const float dx = other->position.x - entity->position.x;
            const float dz = other->position.z - entity->position.z;
            const float distance = dx * dx + dz * dz;
            if (distance < best) {
                best = distance;
                partner = other.get();
            }
        }
        if (partner == nullptr)
            continue;
        const float distance = std::sqrt(best);
        entity->hasMate = true;
        entity->matePosition = partner->position;
        const bool facing =
            std::fabs(wrapDegrees(bearingTo(*entity, partner->position) - entity->yaw)) <=
                FacingTolerance &&
            std::fabs(wrapDegrees(bearingTo(*partner, entity->position) - partner->yaw)) <=
                FacingTolerance;
        const bool meeting = distance <= MeetDistance && facing;
        entity->meetTimer = meeting ? entity->meetTimer + deltaTime : 0.0f;
        if (meeting && entity->meetTimer >= MeetSeconds) {
            const Vec3 middle{(entity->position.x + partner->position.x) * 0.5f,
                              std::max(entity->position.y, partner->position.y),
                              (entity->position.z + partner->position.z) * 0.5f};
            if (entity->mobType() == MobType::Frog ||
                entity->mobType() == MobType::Turtle) {  // TURTLE_EGGS
                entity->pregnantTimer = PregnantSeconds; // no baby: it will lay frogspawn / eggs
                entity->pregnantSearch = 0.0f;
                entity->hasSpawnTarget = false;
            } else if (factory) {
                std::unique_ptr<Entity> baby = factory(offspringType(entity->mobType(), partner->mobType()), middle, world);
                if (baby)
                    born.push_back(std::move(baby));
            }
            entity->loveTimer = partner->loveTimer = 0.0f;
            entity->meetTimer = partner->meetTimer = 0.0f;
            entity->breedCooldown = partner->breedCooldown = CooldownSeconds;
            entity->heartBurst = partner->heartBurst = 7;
        } else if (!meeting && distance > 1.0f) {
            const float dx = (partner->position.x - entity->position.x) / distance;
            const float dz = (partner->position.z - entity->position.z) / distance;
            entity->knockback.x = dx * WalkSpeed; // walks towards its partner
            entity->knockback.z = dz * WalkSpeed;
        }
    }
    for (auto& baby : born)
        list.push_back(std::move(baby));
}

void faceMates(const std::vector<std::unique_ptr<Entity>>& list) {
    for (const auto& entity : list) {
        if (entity->hasMate && !entity->dying && !entity->dead) {
            entity->yaw = bearingTo(*entity, entity->matePosition);
        }
    }
}

} // namespace Breeding
