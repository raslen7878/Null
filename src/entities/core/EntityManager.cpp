#include "entities/core/EntityManager.hpp"
#include "World.hpp"                             // ENCHANT_FIRE
#include "entities/mobs/hostile/slime/Slime.hpp" // SLIME_FROG
#include "entities/mobs/hostile/creeper/Creeper.hpp" // CREEPER_FEAR
#include "entities/mobs/passive/fox/Fox.hpp"     // FOX_HUNT
#include "entities/mobs/passive/parrot/Parrot.hpp" // PARROT_V1
#include "entities/mobs/passive/ocelot/Ocelot.hpp" // OCELOT_V1
#include "entities/mobs/passive/frog/Frog.hpp"
#include "entities/mobs/passive/frog/Frogspawn.hpp" // TADPOLE
#include "entities/mobs/passive/frog/Tadpole.hpp"
#include "entities/mobs/passive/polarbear/PolarBear.hpp" // POLAR_BEAR

#include <algorithm>
#include <cmath>
#include <utility>

namespace {
constexpr float VoidY = -32.0f;
constexpr float HitPadding = 0.1f; // slightly generous hitbox

// ENCHANT_FIRE: a creature standing in water puts the fire out.
bool entityInWater(World& world, const Entity& entity) {
    const int x = static_cast<int>(std::floor(entity.position.x));
    const int z = static_cast<int>(std::floor(entity.position.z));
    const float fractions[2] = {0.1f, 0.5f};
    for (const float fraction : fractions) {
        Block block = Block::Air;
        const int y = static_cast<int>(std::floor(entity.position.y + entity.height * fraction));
        if (world.tryGetBlockAtWorld(x, y, z, block) && block == Block::Water)
            return true;
    }
    return false;
}

// HERD_FLEE: when an animal of a herd was hurt, the others of its kind nearby run away.
void spreadHerdAlarms(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float AlarmRange = 18.0f;
    for (const auto& source : list) {
        if (!source->herdAlarm)
            continue;
        source->herdAlarm = false;
        const MobType type = source->mobType();
        for (const auto& other : list) {
            if (other.get() == source.get() || other->mobType() != type || other->dying ||
                other->dead) {
                continue;
            }
            const float dx = other->position.x - source->position.x;
            const float dz = other->position.z - source->position.z;
            if (dx * dx + dz * dz <= AlarmRange * AlarmRange) {
                other->onHerdAlarm(source->herdAlarmDirection);
            }
        }
    }
}

// HERD: horses and donkeys learn where the nearest animal of their own kind is.
void updateHerdMates(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HerdRange = 24.0f;
    for (const auto& entity : list) {
        const MobType type = entity->mobType();
        if (type != MobType::Horse && type != MobType::Donkey && type != MobType::Llama &&
            type != MobType::Mule) {
            continue;
        }
        entity->hasHerdMate = false;
        float best = HerdRange * HerdRange;
        for (const auto& other : list) {
            if (other.get() == entity.get() || other->mobType() != type || other->dying ||
                other->dead) {
                continue;
            }
            const float dx = other->position.x - entity->position.x;
            const float dz = other->position.z - entity->position.z;
            const float distance = dx * dx + dz * dz;
            if (distance < best) {
                best = distance;
                entity->hasHerdMate = true;
                entity->herdMatePosition = other->position;
            }
        }
    }
}

// POLAR_BEAR: adults guard their cub (angry while the player is near a cub that is near
// them); cubs follow the nearest adult.
void updatePolarBearFamily(const std::vector<std::unique_ptr<Entity>>& list, Vec3 playerPosition) {
    constexpr float GuardRange = 8.0f;   // a cub this close to an adult counts as its cub
    constexpr float ThreatRange = 10.0f; // the player this close to that cub provokes the adult
    constexpr float MotherRange = 24.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::PolarBear)
            continue;
        PolarBear* bear = static_cast<PolarBear*>(entity.get());
        bool protecting = false;
        bool hasMother = false;
        Vec3 mother{0.0f, 0.0f, 0.0f};
        float bestMother = MotherRange * MotherRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                if (other.get() == entity.get() || other->mobType() != MobType::PolarBear ||
                    other->dying || other->dead) {
                    continue;
                }
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (entity->isBaby() && !other->isBaby()) {
                    if (distance < bestMother) {
                        bestMother = distance;
                        hasMother = true;
                        mother = other->position;
                    }
                } else if (!entity->isBaby() && other->isBaby() &&
                           distance <= GuardRange * GuardRange) {
                    const float px = playerPosition.x - other->position.x;
                    const float pz = playerPosition.z - other->position.z;
                    if (px * px + pz * pz <= ThreatRange * ThreatRange)
                        protecting = true;
                }
            }
        }
        bear->setProtectingCub(protecting);
        bear->setMother(hasMother, mother);
    }
}
// SLIME_FROG: a frog goes after the nearest small slime.
void updateFrogHunting(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HuntRange = 10.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Frog)
            continue;
        Entity* best = nullptr;
        float bestDistance = HuntRange * HuntRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                if (other->mobType() != MobType::Slime || other->dying || other->dead ||
                    static_cast<Slime*>(other.get())->size() != 1) {
                    continue;
                }
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < bestDistance) {
                    bestDistance = distance;
                    best = other.get();
                }
            }
        }
        static_cast<Frog*>(entity.get())->setPrey(best);
    }
}

// SLIME_FROG: a slime that just died splits into 2-4 slimes of half its size.
void spawnSlimeSplits(std::vector<std::unique_ptr<Entity>>& list) {
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Slime)
            continue;
        Slime* slime = static_cast<Slime*>(entity.get());
        const int count = slime->takeSplitCount();
        for (int index = 0; index < count; ++index) {
            const float angle =
                6.28318530718f * (static_cast<float>(index) + 0.5f) / static_cast<float>(count);
            const float offset = 0.22f * static_cast<float>(slime->size());
            const float cosine = std::cos(angle);
            const float sine = std::sin(angle);
            auto child = std::make_unique<Slime>(Vec3{entity->position.x + cosine * offset,
                                                      entity->position.y + 0.1f,
                                                      entity->position.z + sine * offset},
                                                 slime->size() / 2);
            child->knockback = Vec3{cosine * 3.0f, 0.0f, sine * 3.0f};
            born.push_back(std::move(child));
        }
    }
    for (auto& child : born)
        list.push_back(std::move(child));
}
// TADPOLE: frogspawn hatches into tadpoles, a grown tadpole becomes a frog.
void spawnTadpoleLife(std::vector<std::unique_ptr<Entity>>& list) {
    std::vector<std::unique_ptr<Entity>> born;
    for (const auto& entity : list) {
        if (entity->mobType() == MobType::Frogspawn) {
            const int count = static_cast<Frogspawn*>(entity.get())->takeHatchCount();
            for (int index = 0; index < count; ++index) {
                const float angle =
                    6.28318530718f * (static_cast<float>(index) + 0.5f) / static_cast<float>(count);
                born.push_back(std::make_unique<Tadpole>(
                    Vec3{entity->position.x + std::cos(angle) * 0.3f, entity->position.y - 0.5f,
                         entity->position.z + std::sin(angle) * 0.3f},
                    static_cast<Frogspawn*>(entity.get())->variant()));
            }
        } else if (entity->mobType() == MobType::Tadpole) {
            Tadpole* tadpole = static_cast<Tadpole*>(entity.get());
            if (tadpole->takeGrowth()) {
                auto frog = std::make_unique<Frog>(
                    Vec3{entity->position.x, entity->position.y + 0.2f, entity->position.z},
                    tadpole->variant());
                frog->yaw = entity->yaw;
                born.push_back(std::move(frog));
            }
        }
    }
    for (auto& child : born)
        list.push_back(std::move(child));
}

// FOX_HUNT: adult foxes go after the nearest chicken or rabbit.
void updateFoxHunting(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HuntRange = 14.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Fox)
            continue;
        Fox* fox = static_cast<Fox*>(entity.get());
        Entity* best = nullptr;
        float bestDistance = HuntRange * HuntRange;
        if (!entity->dying && !entity->dead && !entity->isBaby()) {
            for (const auto& other : list) {
                const MobType type = other->mobType();
                if ((type != MobType::Chicken && type != MobType::Rabbit) || other->dying ||
                    other->dead) {
                    continue;
                }
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < bestDistance) {
                    bestDistance = distance;
                    best = other.get();
                }
            }
        }
        fox->setPrey(best);
    }
}
// OCELOT_V1: ocelots go after the nearest chicken.
void updateOcelotHunting(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float HuntRange = 12.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Ocelot) continue;
        Entity* best = nullptr;
        float bestDistance = HuntRange * HuntRange;
        if (!entity->dying && !entity->dead && !entity->isBaby()) {
            for (const auto& other : list) {
                if (other->mobType() != MobType::Chicken || other->dying || other->dead) continue;
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < bestDistance) {
                    bestDistance = distance;
                    best = other.get();
                }
            }
        }
        static_cast<Ocelot*>(entity.get())->setPrey(best);
    }
}
// CREEPER_FEAR: creepers keep away from ocelots within 6 blocks.
void updateCreeperFear(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float FearRange = 6.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Creeper) continue;
        Entity* nearest = nullptr;
        float best = FearRange * FearRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                if ((other->mobType() != MobType::Ocelot && other->mobType() != MobType::Cat) ||
                    other->dying || other->dead) // CAT: creepers fear cats too
                    continue;
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < best) {
                    best = distance;
                    nearest = other.get();
                }
            }
        }
        static_cast<Creeper*>(entity.get())
            ->setFearSource(nearest != nullptr,
                            nearest != nullptr ? nearest->position : Vec3{0.0f, 0.0f, 0.0f});
    }
}
// PARROT_V1: a parrot copies the voice of the nearest hostile mob within 20 blocks.
void updateParrotMimic(const std::vector<std::unique_ptr<Entity>>& list) {
    constexpr float MimicRange = 20.0f;
    for (const auto& entity : list) {
        if (entity->mobType() != MobType::Parrot) continue;
        MobType found = MobType::Unknown;
        float best = MimicRange * MimicRange;
        if (!entity->dying && !entity->dead) {
            for (const auto& other : list) {
                const MobType type = other->mobType();
                const bool copyable = type == MobType::Zombie || type == MobType::Skeleton ||
                                      type == MobType::Spider || type == MobType::Creeper ||
                                      type == MobType::Phantom || type == MobType::Enderman ||
                                      type == MobType::Slime || type == MobType::Creaking;
                if (!copyable || other->dying || other->dead) continue;
                const float dx = other->position.x - entity->position.x;
                const float dz = other->position.z - entity->position.z;
                const float distance = dx * dx + dz * dz;
                if (distance < best) {
                    best = distance;
                    found = type;
                }
            }
        }
        static_cast<Parrot*>(entity.get())->setMimic(found);
    }
}
} // namespace

Entity* EntityManager::spawn(std::unique_ptr<Entity> entity) {
    if (!entity)
        return nullptr;
    list.push_back(std::move(entity));
    return list.back().get();
}

void EntityManager::update(World& world, Vec3 playerPosition, float deltaTime) {
    Breeding::update(list, world, deltaTime, babyFactory); // BREEDING
    updateHerdMates(list);                                 // HERD
    updateFoxHunting(list);                                // FOX_HUNT
    updateParrotMimic(list);   // PARROT_V1
    updateCreeperFear(list);   // CREEPER_FEAR
    updateOcelotHunting(list);   // OCELOT_V1
    updatePolarBearFamily(list, playerPosition);           // POLAR_BEAR
    updateFrogHunting(list);                               // SLIME_FROG
    spreadHerdAlarms(list);                                // HERD_FLEE
    for (auto& entity : list) {
        entity->tickTimers(deltaTime);
        if (entity->burning() && entityInWater(world, *entity))
            entity->burnTimer = 0.0f; // ENCHANT_FIRE
        entity->tickBurning(deltaTime);
        entity->update(world, playerPosition, deltaTime);
        if (entity->position.y < VoidY)
            entity->dead = true;
    }
    Breeding::faceMates(list); // FROG_BREED
    spawnSlimeSplits(list);    // SLIME_FROG
    spawnTadpoleLife(list);    // TADPOLE
    list.erase(std::remove_if(list.begin(), list.end(),
                              [](const std::unique_ptr<Entity>& e) { return e->dead; }),
               list.end());
}

void EntityManager::draw(GLuint shaderProgram) const {
    for (const auto& entity : list)
        entity->draw(shaderProgram);
}

void EntityManager::clear() {
    list.clear();
}

bool EntityManager::rayBox(Vec3 origin, Vec3 direction, Vec3 minimum, Vec3 maximum,
                           float& distance) {
    const float o[3] = {origin.x, origin.y, origin.z};
    const float d[3] = {direction.x, direction.y, direction.z};
    const float lo[3] = {minimum.x, minimum.y, minimum.z};
    const float hi[3] = {maximum.x, maximum.y, maximum.z};
    float tMin = 0.0f;
    float tMax = 1.0e9f;
    for (int axis = 0; axis < 3; ++axis) {
        if (std::abs(d[axis]) < 1.0e-8f) {
            if (o[axis] < lo[axis] || o[axis] > hi[axis])
                return false;
            continue;
        }
        float t1 = (lo[axis] - o[axis]) / d[axis];
        float t2 = (hi[axis] - o[axis]) / d[axis];
        if (t1 > t2)
            std::swap(t1, t2);
        tMin = std::max(tMin, t1);
        tMax = std::min(tMax, t2);
        if (tMin > tMax)
            return false;
    }
    distance = tMin;
    return true;
}

bool EntityManager::raycast(Vec3 origin, Vec3 direction, float maxDistance, Entity*& hit,
                            float& distance) const {
    hit = nullptr;
    float best = maxDistance;
    for (const auto& entity : list) {
        if (entity->dying || entity->dead ||
            entity->mobType() == MobType::LlamaSpit) { // LLAMA_SPIT
            continue;
        }
        const float half = entity->width * 0.5f + HitPadding;
        const Vec3 minimum{entity->position.x - half, entity->position.y,
                           entity->position.z - half};
        const Vec3 maximum{entity->position.x + half, entity->position.y + entity->height,
                           entity->position.z + half};
        float t = 0.0f;
        if (rayBox(origin, direction, minimum, maximum, t) && t <= best) {
            best = t;
            hit = entity.get();
        }
    }
    distance = best;
    return hit != nullptr;
}
