#!/usr/bin/env python3
"""Adds the horse (AI only, no riding) with sounds and savanna/plains spawning.

Usage (from the project root; use your real paths):
    python3 apply_horse.py src/main.cpp src/entities/core/Entity.hpp \
        src/MobSound.hpp src/SoundManager.cpp

Patches:
  * Entity.hpp     - MobType::Horse
  * MobSound.hpp   - HorseSay / Hurt / Death / Step / Gallop / Eat
  * SoundManager.cpp - gains and the files in assets/audio/entities/horse
  * main.cpp       - init / shutdown, natural spawn in Savanna and Plains,
                     debug key M that spawns a horse where you look
Nothing is written unless every edit can be applied; backups *.before_horse
are written first.
"""
import shutil
import sys
from pathlib import Path

MARK = 'HORSE_MOB'

SPAWN_BLOCK = r'''        horseSpawnTimer -= deltaTime;
        if (horseSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextHorseSpawnDelay(22.0f, 34.0f);
            horseSpawnTimer = nextHorseSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalHorses = 8;
            int horseCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Horse) ++horseCount;
            }
            const auto horseGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt
                    || block == Block::DirtPath || block == Block::CoarseDirt;
            };
            if (horseCount < MaximumNaturalHorses) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 38.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 4);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                std::uniform_int_distribution<int> variantDistribution(
                    0, static_cast<int>(HorseModel::Variant::Count) - 1);
                const Vec3 playerPosition = player.position();
                for (int attempt = 0; attempt < 24; ++attempt) {
                    const float angle = angleDistribution(naturalMobSpawnRandom);
                    const float distance = distanceDistribution(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        playerPosition.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        playerPosition.z + std::sin(angle) * distance));
                    if (!world.isChunkLoadedAt(centerX, centerZ)) continue;
                    const int groupSize = std::min(
                        groupSizeDistribution(naturalMobSpawnRandom),
                        MaximumNaturalHorses - horseCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z)) continue;
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        if (biome != BiomeType::Savanna && biome != BiomeType::Plains) {
                            continue;
                        }
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                            || !horseGround(ground)
                            || !world.tryGetBlockAtWorld(x, surface + 1, z, lower)
                            || lower != Block::Air
                            || !world.tryGetBlockAtWorld(x, surface + 2, z, upper)
                            || upper != Block::Air) {
                            continue;
                        }
                        bool crowded = false;
                        for (const auto& entity : entityManager.entities()) {
                            const float dx = entity->position.x
                                - (static_cast<float>(x) + 0.5f);
                            const float dz = entity->position.z
                                - (static_cast<float>(z) + 0.5f);
                            if (dx * dx + dz * dz < 4.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded) continue;
                        const bool baby = std::bernoulli_distribution(0.12)(
                            naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Horse>(
                            Vec3{static_cast<float>(x) + 0.5f,
                                 static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f}, baby,
                            static_cast<HorseModel::Variant>(
                                variantDistribution(naturalMobSpawnRandom))));
                        ++horseCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

DEBUG_KEY = r'''        const bool spawnHorseKeyDown = glfwGetKey(window, GLFW_KEY_M) == GLFW_PRESS;
        if (spawnHorseKeyDown && !spawnHorseKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Horse>(spawnPoint()));
        }
        spawnHorseKeyWasDown = spawnHorseKeyDown;
'''

ENUM = '''    HorseSay,
    HorseHurt,
    HorseDeath,
    HorseStep,
    HorseGallop,
    HorseEat,
'''
GAIN = '''    case MobSound::HorseSay: return 0.8f;
    case MobSound::HorseHurt: return 1.0f;
    case MobSound::HorseDeath: return 1.0f;
    case MobSound::HorseStep: return 0.5f;
    case MobSound::HorseGallop: return 0.7f;
    case MobSound::HorseEat: return 0.6f;
'''
SOURCES = '''        {MobSound::HorseSay, "entities/horse", numberedNames("idle", 3)},
        {MobSound::HorseHurt, "entities/horse", numberedNames("hit", 4)},
        {MobSound::HorseDeath, "entities/horse", {"death.ogg"}},
        {MobSound::HorseStep, "entities/horse", numberedNames("soft", 6)},
        {MobSound::HorseGallop, "entities/horse", numberedNames("gallop", 4)},
        {MobSound::HorseEat, "entities/horse", numberedNames("eat", 5)},
'''

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('entity', '    Unknown\n};\n', lambda a: '    Horse,\n' + a),
    ('sound_h', '    WaterAmbient,\n', lambda a: a + ENUM),
    ('sound_cpp', '    case MobSound::WaterAmbient: return 0.5f;\n', lambda a: a + GAIN),
    ('sound_cpp',
     '        {MobSound::WaterAmbient, "environment/water", {"water.ogg"}},\n',
     lambda a: a + SOURCES),
    ('main', '#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/horse/Horse.hpp"\n'
                   '#include "entities/mobs/passive/horse/HorseModel.hpp"\n'),
    ('main', '    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\\n";\n',
     lambda a: a + '    if (!HorseModel::initialize()) std::cerr << "Horse model unavailable\\n";\n'),
    ('main', '    bool spawnRabbitKeyWasDown = false;\n',
     lambda a: a + '    bool spawnHorseKeyWasDown = false;\n'),
    ('main', '    float camelSpawnTimer = 12.0f;\n',
     lambda a: a + '    float horseSpawnTimer = 14.0f;\n'),
    ('main', '        passiveAnimalSpawnTimer -= deltaTime;\n', lambda a: SPAWN_BLOCK + a),
    ('main', '        const bool spawnCowKeyDown = glfwGetKey(window, GLFW_KEY_X) == GLFW_PRESS;\n',
     lambda a: DEBUG_KEY + a),
    ('main', '    RabbitModel::shutdown();\n', lambda a: a + '    HorseModel::shutdown();\n'),
]


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    paths = dict(zip(('main', 'entity', 'sound_h', 'sound_cpp'),
                     (Path(a) for a in sys.argv[1:])))
    texts = {key: path.read_text() for key, path in paths.items()}
    for key, text in texts.items():
        if 'Horse' in text:
            sys.exit(f'{paths[key]} already mentions Horse; nothing changed.')
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit(f'{paths[key]}: anchor found {count} times (expected 1):\n{anchor}')
        texts[key] = texts[key].replace(anchor, build(anchor))
    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_horse')
    for key, path in paths.items():
        path.write_text(texts[key])
    print('Patched:', *paths.values())


if __name__ == '__main__':
    main()
