#!/usr/bin/env python3
"""Adds the llama (adult and foal, AI only) with sounds and savanna spawning.

Usage (from the project root; use your real paths):
    python3 apply_llama.py src/main.cpp src/entities/core/Entity.hpp \
        src/entities/core/EntityManager.cpp src/MobSound.hpp src/SoundManager.cpp

Patches:
  * Entity.hpp        - MobType::Llama
  * MobSound.hpp      - LlamaSay / Hurt / Angry / Death / Step / Eat
  * SoundManager.cpp  - gains and the files of assets/audio/entities/llama
                        (vanilla names: ambient1-3, hurt1-3, angry1-4, death1,
                        step1-5, eat1-3; files that do not exist are skipped)
  * EntityManager.cpp - llamas herd together like horses (only if apply_herd.py ran)
  * main.cpp          - init / shutdown, natural spawn in the savanna in herds of
                        2 to 4 (one colour per herd), debug key O that spawns a llama
Nothing is written unless every edit can be applied; backups *.before_llama
are written first.
"""
import shutil
import sys
from pathlib import Path

MARK = 'Llama'

SPAWN_BLOCK = r'''        llamaSpawnTimer -= deltaTime;
        if (llamaSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextLlamaSpawnDelay(35.0f, 50.0f);
            llamaSpawnTimer = nextLlamaSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalLlamas = 6;
            int llamaCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Llama) ++llamaCount;
            }
            const auto llamaGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt
                    || block == Block::DirtPath || block == Block::CoarseDirt;
            };
            if (llamaCount < MaximumNaturalLlamas) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(14.0f, 38.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(2, 4);
                std::uniform_int_distribution<int> groupOffsetDistribution(-4, 4);
                std::uniform_int_distribution<int> variantDistribution(
                    0, static_cast<int>(LlamaModel::Variant::Count) - 1);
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
                        MaximumNaturalLlamas - llamaCount);
                    // One colour per herd.
                    const LlamaModel::Variant herdVariant = static_cast<LlamaModel::Variant>(
                        variantDistribution(naturalMobSpawnRandom));
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z)) continue;
                        if (world.biomeAtWorld(x, z) != BiomeType::Savanna) continue;
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                            || !llamaGround(ground)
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
                        entityManager.spawn(std::make_unique<Llama>(
                            Vec3{static_cast<float>(x) + 0.5f,
                                 static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f}, baby, herdVariant));
                        ++llamaCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

DEBUG_KEY = r'''        const bool spawnLlamaKeyDown = glfwGetKey(window, GLFW_KEY_O) == GLFW_PRESS;
        if (spawnLlamaKeyDown && !spawnLlamaKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Llama>(spawnPoint()));
        }
        spawnLlamaKeyWasDown = spawnLlamaKeyDown;
'''

ENUM = '''    LlamaSay,
    LlamaHurt,
    LlamaAngry,
    LlamaDeath,
    LlamaStep,
    LlamaEat,
'''
GAIN = '''    case MobSound::LlamaSay: return 0.8f;
    case MobSound::LlamaHurt: return 1.0f;
    case MobSound::LlamaAngry: return 0.9f;
    case MobSound::LlamaDeath: return 1.0f;
    case MobSound::LlamaStep: return 0.5f;
    case MobSound::LlamaEat: return 0.6f;
'''
SOURCES = '''        {MobSound::LlamaSay, "entities/llama", numberedNames("ambient", 3)},
        {MobSound::LlamaHurt, "entities/llama", numberedNames("hurt", 3)},
        {MobSound::LlamaAngry, "entities/llama", numberedNames("angry", 4)},
        {MobSound::LlamaDeath, "entities/llama", {"death1.ogg", "death.ogg"}},
        {MobSound::LlamaStep, "entities/llama", numberedNames("step", 5)},
        {MobSound::LlamaEat, "entities/llama", numberedNames("eat", 3)},
'''

HERD_OLD = ('        if (type != MobType::Horse && type != MobType::Donkey) continue;\n')
HERD_NEW = ('        if (type != MobType::Horse && type != MobType::Donkey\n'
            '            && type != MobType::Llama) {\n'
            '            continue;\n'
            '        }\n')

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('entity', '    Unknown\n};\n', lambda a: '    Llama,\n' + a),
    ('sound_h', '    WaterAmbient,\n', lambda a: a + ENUM),
    ('sound_cpp', '    case MobSound::WaterAmbient: return 0.5f;\n', lambda a: a + GAIN),
    ('sound_cpp',
     '        {MobSound::WaterAmbient, "environment/water", {"water.ogg"}},\n',
     lambda a: a + SOURCES),
    ('main', '#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/llama/Llama.hpp"\n'
                   '#include "entities/mobs/passive/llama/LlamaModel.hpp"\n'),
    ('main', '    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\\n";\n',
     lambda a: a + '    if (!LlamaModel::initialize()) std::cerr << "Llama model unavailable\\n";\n'),
    ('main', '    bool spawnRabbitKeyWasDown = false;\n',
     lambda a: a + '    bool spawnLlamaKeyWasDown = false;\n'),
    ('main', '    float camelSpawnTimer = 12.0f;\n',
     lambda a: a + '    float llamaSpawnTimer = 25.0f;\n'),
    ('main', '        passiveAnimalSpawnTimer -= deltaTime;\n', lambda a: SPAWN_BLOCK + a),
    ('main', '        const bool spawnCowKeyDown = glfwGetKey(window, GLFW_KEY_X) == GLFW_PRESS;\n',
     lambda a: DEBUG_KEY + a),
    ('main', '    RabbitModel::shutdown();\n', lambda a: a + '    LlamaModel::shutdown();\n'),
]


def main():
    if len(sys.argv) != 6:
        sys.exit(__doc__)
    paths = dict(zip(('main', 'entity', 'entity_manager', 'sound_h', 'sound_cpp'),
                     (Path(a) for a in sys.argv[1:])))
    texts = {key: path.read_text() for key, path in paths.items()}
    for key in ('main', 'entity', 'sound_h', 'sound_cpp'):
        if MARK in texts[key]:
            sys.exit(f'{paths[key]} already mentions Llama; nothing changed.')
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit(f'{paths[key]}: anchor found {count} times (expected 1):\n{anchor}')
        texts[key] = texts[key].replace(anchor, build(anchor))
    note = ''
    manager = texts['entity_manager']
    if 'updateHerdMates' in manager and HERD_OLD in manager and 'MobType::Llama' not in manager:
        texts['entity_manager'] = manager.replace(HERD_OLD, HERD_NEW)
    else:
        note = ('Note: herds are not set up in EntityManager.cpp (run apply_herd.py first), '
                'so llamas will wander on their own.')
    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_llama')
    for key, path in paths.items():
        path.write_text(texts[key])
    print('Patched:', *paths.values())
    if note:
        print(note)


if __name__ == '__main__':
    main()
