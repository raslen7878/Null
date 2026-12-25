#include "entities/mobs/passive/turtle/TurtleEggs.hpp"

#include "World.hpp"

#include <algorithm>
#include <cmath>
#include <random>

namespace TurtleEggs {

namespace {

constexpr int ScanRadius = 16; // blocks around the player (loaded chunks only)
constexpr int ScanUp = 8;
constexpr int ScanDown = 8;
constexpr float ScanInterval = 1.0f;               // seconds
constexpr float TrampleInterval = 0.5f;            // seconds
constexpr float TrampleChance = 0.34f;             // per check while something stands on an egg
constexpr float CrackChancePerScan = 1.0f / 90.0f; // about 90 s per stage: ~4.5 minutes to hatch

std::mt19937& generator() {
    static std::mt19937 engine{std::random_device{}()};
    return engine;
}

float chance() {
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(generator());
}

Vec3 centre(int x, int y, int z) {
    return Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.2f,
                static_cast<float>(z) + 0.5f};
}

void play(const Hooks& hooks, MobSound sound, Vec3 where) {
    if (hooks.playSound)
        hooks.playSound(sound, where);
}

bool eggAt(const World& world, int x, int y, int z, Block& egg) {
    return y >= 0 && y < Chunk::Height && world.tryGetBlockAtWorld(x, y, z, egg) &&
           isTurtleEgg(egg);
}

// One egg of the block is destroyed (the last one removes the block).
void breakOneEgg(World& world, int x, int y, int z, Block egg, const Hooks& hooks) {
    const int count = turtleEggCount(egg);
    if (count > 1) {
        world.setBlockAtWorld(x, y, z, turtleEggBlock(count - 1, turtleEggCrack(egg)));
        play(hooks, MobSound::TurtleEggCrack, centre(x, y, z));
    } else {
        world.setBlockAtWorld(x, y, z, Block::Air);
        play(hooks, MobSound::TurtleEggBreak, centre(x, y, z));
    }
}

} // namespace

void update(State& state, World& world, const std::vector<std::unique_ptr<Entity>>& entities,
            Vec3 playerFeet, float deltaTime, const Hooks& hooks) {
    state.trampleTimer -= deltaTime;
    state.scanTimer -= deltaTime;

    if (state.trampleTimer <= 0.0f) {
        state.trampleTimer = TrampleInterval;
        for (const auto& entity : entities) {
            if (entity->dying || entity->dead || !entity->grounded ||
                entity->mobType() == MobType::Turtle) {
                continue;
            }
            const int x = static_cast<int>(std::floor(entity->position.x));
            const int z = static_cast<int>(std::floor(entity->position.z));
            const int y = static_cast<int>(std::floor(entity->position.y + 0.05f));
            Block egg = Block::Air;
            if (eggAt(world, x, y, z, egg) && chance() < TrampleChance) {
                breakOneEgg(world, x, y, z, egg, hooks);
            }
        }
        const int px = static_cast<int>(std::floor(playerFeet.x));
        const int pz = static_cast<int>(std::floor(playerFeet.z));
        const int py = static_cast<int>(std::floor(playerFeet.y + 0.05f));
        Block egg = Block::Air;
        if (eggAt(world, px, py, pz, egg) && chance() < TrampleChance) {
            breakOneEgg(world, px, py, pz, egg, hooks);
        }
    }

    if (state.scanTimer > 0.0f)
        return;
    state.scanTimer = ScanInterval;

    std::vector<Vec3> babies;
    const int centerX = static_cast<int>(std::floor(playerFeet.x));
    const int centerZ = static_cast<int>(std::floor(playerFeet.z));
    const int centerY = static_cast<int>(std::floor(playerFeet.y));
    const int topY = std::min(centerY + ScanUp, Chunk::Height - 1);
    const int bottomY = std::max(centerY - ScanDown, 0);
    for (int dz = -ScanRadius; dz <= ScanRadius; ++dz) {
        for (int dx = -ScanRadius; dx <= ScanRadius; ++dx) {
            const int x = centerX + dx;
            const int z = centerZ + dz;
            if (!world.isChunkLoadedAt(x, z))
                continue;
            for (int y = topY; y >= bottomY; --y) {
                Block egg = Block::Air;
                if (!eggAt(world, x, y, z, egg))
                    continue;
                if (chance() >= CrackChancePerScan)
                    continue;
                const int crack = turtleEggCrack(egg);
                if (crack < 2) {
                    world.setBlockAtWorld(x, y, z, turtleEggBlock(turtleEggCount(egg), crack + 1));
                    play(hooks, MobSound::TurtleEggCrack, centre(x, y, z));
                    continue;
                }
                // Hatch: the whole block turns into baby turtles.
                const int count = turtleEggCount(egg);
                world.setBlockAtWorld(x, y, z, Block::Air);
                play(hooks, MobSound::TurtleEggHatch, centre(x, y, z));
                for (int index = 0; index < count; ++index) {
                    const float offsetX = (chance() - 0.5f) * 0.5f;
                    const float offsetZ = (chance() - 0.5f) * 0.5f;
                    babies.push_back(Vec3{static_cast<float>(x) + 0.5f + offsetX,
                                          static_cast<float>(y) + 0.05f,
                                          static_cast<float>(z) + 0.5f + offsetZ});
                }
            }
        }
    }
    if (hooks.spawnBaby) {
        for (const Vec3& baby : babies)
            hooks.spawnBaby(baby);
    }
}

} // namespace TurtleEggs
