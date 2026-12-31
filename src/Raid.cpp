#include "Raid.hpp"

#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/hostile/pillager/Pillager.hpp"
#include "entities/mobs/hostile/ravager/Ravager.hpp"
#include "entities/mobs/hostile/witch/Witch.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <memory>

namespace {
// Minecraft Java's base raiders for waves 1..7
constexpr int Pillagers[Raid::MaxWaves] = {4, 3, 3, 4, 4, 4, 2};
constexpr int Witches[Raid::MaxWaves] = {0, 0, 0, 3, 0, 0, 1};
constexpr int Vindicators[Raid::MaxWaves] = {0, 2, 0, 1, 4, 2, 5};
constexpr int Ravagers[Raid::MaxWaves] = {0, 0, 1, 0, 1, 0, 2};
constexpr int Evokers[Raid::MaxWaves] = {0, 0, 0, 0, 1, 1, 2};
constexpr int WavesFor[3] = {3, 5, 7};

float flatDistance(Vec3 a, Vec3 b) {
    return std::hypot(a.x - b.x, a.z - b.z);
}
} // namespace

Raid::Events Raid::update(float deltaTime, World& world, EntityManager& entities,
                          Vec3 playerPosition) {
    Events events;
    badOmen = std::max(0.0f, badOmen - deltaTime);
    hero = std::max(0.0f, hero - deltaTime);
    revealSeconds = std::max(0.0f, revealSeconds - deltaTime);
    resultSeconds = std::max(0.0f, resultSeconds - deltaTime);

    Vec3 villagers{};
    int villagerCount = 0;
    int alive = 0;
    for (const auto& entity : entities.entities()) {
        // a captain killed near the player gives him Bad Omen
        if (entity->captain && entity->dying) {
            entity->captain = false;
            if (!running && flatDistance(entity->position, playerPosition) < 48.0f)
            {
                events.bottle = true;
                events.bottleAt = entity->position;
            }
        }
        if (entity->dead || entity->dying)
            continue;
        if (entity->raider)
            ++alive;
        const Vec3 around = running ? center : playerPosition;
        if (entity->mobType() == MobType::Villager &&
            flatDistance(entity->position, around) < 48.0f) {
            villagers.x += entity->position.x;
            villagers.y += entity->position.y;
            villagers.z += entity->position.z;
            ++villagerCount;
        }
    }

    if (!running) {
        if (badOmen <= 0.0f || villagerCount == 0)
            return events;
        const float share = 1.0f / static_cast<float>(villagerCount);
        center = {villagers.x * share, villagers.y * share, villagers.z * share};
        badOmen = 0.0f;
        running = true;
        totalWaves = WavesFor[difficulty];
        wave = 0;
        waveSize = 0;
        waveDelay = 5.0f;
        awaySeconds = 0.0f;
        progressValue = 0.0f;
        events.bell = true;
        return events;
    }

    // just loaded: wait for the villagers before judging the raid
    if (resumeSeconds > 0.0f) {
        resumeSeconds = villagerCount > 0 ? 0.0f : resumeSeconds - deltaTime;
        if (resumeSeconds > 0.0f)
            return events;
    }

    // the raid is lost when no villager is left, or the player stays away for a minute
    awaySeconds = flatDistance(playerPosition, center) > 96.0f ? awaySeconds + deltaTime : 0.0f;
    if (villagerCount == 0 || awaySeconds > 60.0f) {
        events.defeat = true;
        lastWon = false;
        resultSeconds = 6.0f;
        stop(entities);
        return events;
    }

    if (waveSize == 0 || alive == 0) { // between two waves
        if (wave >= totalWaves) {
            hero = HeroSeconds;
            events.victory = true;
            lastWon = true;
            resultSeconds = 6.0f;
            stop(entities);
            return events;
        }
        if (waveDelay <= 0.0f)
            waveDelay = 8.0f;
        waveSize = 0;
        progressValue = std::min(1.0f, progressValue + deltaTime / waveDelay);
        if ((waveDelay -= deltaTime) <= 0.0f) {
            waveSize = spawnWave(world, entities);
            if (waveSize > 0) {
                ++wave;
                events.horn = true;
            } else {
                waveDelay = 2.0f; // no room yet: try again
            }
        }
        return events;
    }

    progressValue = std::min(1.0f, static_cast<float>(alive) / static_cast<float>(waveSize));
    if ((thinkSeconds -= deltaTime) > 0.0f)
        return events;
    thinkSeconds = 2.0f;
    for (const auto& entity : entities.entities()) {
        if (!entity->raider || entity->dead || entity->dying)
            continue;
        const float away = flatDistance(entity->position, center);
        if (away > 128.0f) {
            entity->dead = true; // lost: do not block the wave
            continue;
        }
        auto* mob = dynamic_cast<Mob*>(entity.get());
        // march on the village while nothing else is going on
        if (mob != nullptr && away > 8.0f && mob->navigation.isDone() &&
            flatDistance(mob->position, playerPosition) > 24.0f) {
            const float step = std::min(1.0f, 12.0f / away);
            const int x = static_cast<int>(
                std::floor(mob->position.x + (center.x - mob->position.x) * step));
            const int z = static_cast<int>(
                std::floor(mob->position.z + (center.z - mob->position.z) * step));
            for (int y = static_cast<int>(mob->position.y) + 6;
                 y >= static_cast<int>(mob->position.y) - 8; --y) {
                if (world.isSolidAtBlock(x, y - 1, z) && !world.isSolidAtBlock(x, y, z) &&
                    !world.isSolidAtBlock(x, y + 1, z)) {
                    mob->navigation.moveTo({static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                            static_cast<float>(z) + 0.5f},
                                           0, 0.8f);
                    break;
                }
            }
        }
    }
    return events;
}

bool Raid::save(const std::filesystem::path& directory) const {
    std::error_code code;
    std::filesystem::create_directories(directory, code);
    std::ofstream file(directory / "raid.txt", std::ios::trunc);
    file.precision(9);
    // the raiders themselves are not saved, so a wave still being fought is not counted
    const int finished = running && waveSize > 0 ? wave - 1 : wave;
    file << badOmen << ' ' << hero << ' ' << running << ' ' << finished << ' ' << center.x << ' '
         << center.y << ' ' << center.z << ' ' << difficulty << ' ' << totalWaves << '\n';
    return static_cast<bool>(file.flush());
}

void Raid::load(const std::filesystem::path& directory) {
    std::ifstream file(directory / "raid.txt");
    float omen = 0.0f;
    float heroLeft = 0.0f;
    bool wasRunning = false;
    int finished = 0;
    Vec3 at{};
    if (!(file >> omen >> heroLeft >> wasRunning >> finished >> at.x >> at.y >> at.z))
        return; // no file yet, or a damaged one
    int level = 1;
    int total = 4; // a file from before this change: that raid had 4 waves
    if (file >> level >> total) {
        difficulty = std::clamp(level, 0, 2);
    }
    totalWaves = std::clamp(total, 1, MaxWaves);
    badOmen = std::clamp(omen, 0.0f, BadOmenSeconds);
    hero = std::clamp(heroLeft, 0.0f, HeroSeconds);
    running = wasRunning;
    wave = std::clamp(finished, 0, totalWaves);
    center = at;
    waveSize = 0;
    waveDelay = 0.0f;
    progressValue = 0.0f;
    resumeSeconds = running ? 30.0f : 0.0f;
}

int Raid::spawnWave(World& world, EntityManager& entities) {
    std::uniform_real_distribution<float> turn(0.0f, 6.2831853f);
    std::uniform_real_distribution<float> spread(-4.0f, 4.0f);
    std::uniform_real_distribution<float> range(24.0f, 36.0f);
    const float angle = turn(random);
    const float distance = range(random);
    const float baseX = center.x + std::cos(angle) * distance;
    const float baseZ = center.z + std::sin(angle) * distance;
    const int total = Pillagers[wave] + Vindicators[wave] + Witches[wave] + Ravagers[wave] + Evokers[wave];
    int spawned = 0;
    for (int attempt = 0; attempt < total * 8 && spawned < total; ++attempt) {
        const int x = static_cast<int>(std::floor(baseX + spread(random)));
        const int z = static_cast<int>(std::floor(baseZ + spread(random)));
        if (!world.isChunkLoadedAt(x, z))
            continue;
        for (int y = static_cast<int>(center.y) + 16; y >= static_cast<int>(center.y) - 12; --y) {
            if (!world.isSolidAtBlock(x, y - 1, z) || world.isSolidAtBlock(x, y, z) ||
                world.isSolidAtBlock(x, y + 1, z)) {
                continue;
            }
            const Vec3 feet{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                            static_cast<float>(z) + 0.5f};
            std::unique_ptr<Entity> raider;
            if (spawned < Pillagers[wave])
                raider = std::make_unique<Pillager>(feet);
            else if (spawned < Pillagers[wave] + Vindicators[wave])
                raider = std::make_unique<Pillager>(feet, true);
            else if (spawned < Pillagers[wave] + Vindicators[wave] + Witches[wave])
                raider = std::make_unique<Witch>(feet);
            else if (spawned <
                     Pillagers[wave] + Vindicators[wave] + Witches[wave] + Evokers[wave])
                raider = std::make_unique<Pillager>(feet, false, true);
            else if (world.isSolidAtBlock(x, y + 2, z))
                continue; // a ravager is taller than two blocks
            else
                raider = std::make_unique<Ravager>(feet);
            raider->raider = true;
            entities.spawn(std::move(raider));
            ++spawned;
            break;
        }
    }
    return spawned;
}

void Raid::stop(EntityManager& entities) {
    running = false;
    for (const auto& entity : entities.entities())
        entity->raider = false;
}
