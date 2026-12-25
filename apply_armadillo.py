#!/usr/bin/env python3
"""Adds the armadillo (savanna + badlands) to main.cpp.

Usage (from the project root):
    python3 apply_armadillo.py path/to/main.cpp
A backup main.cpp.before_armadillo is written first.
"""
import shutil
import sys
from pathlib import Path

SPAWN_BLOCK = r'''        armadilloSpawnTimer -= deltaTime;
        if (armadilloSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextArmadilloSpawnDelay(18.0f, 28.0f);
            armadilloSpawnTimer = nextArmadilloSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalArmadillos = 5;
            int armadilloCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Armadillo) ++armadilloCount;
            }
            const auto armadilloGround = [](Block block) {
                return block == Block::Grass || block == Block::Dirt
                    || block == Block::CoarseDirt || block == Block::RedSand
                    || block == Block::Terracotta || block == Block::OrangeTerracotta
                    || block == Block::YellowTerracotta || block == Block::WhiteTerracotta
                    || block == Block::RedTerracotta || block == Block::BrownTerracotta
                    || block == Block::LightGrayTerracotta;
            };
            if (armadilloCount < MaximumNaturalArmadillos) {
                std::uniform_real_distribution<float> angleDistribution(
                    0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> distanceDistribution(12.0f, 34.0f);
                std::uniform_int_distribution<int> groupSizeDistribution(1, 2);
                std::uniform_int_distribution<int> groupOffsetDistribution(-3, 3);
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
                        MaximumNaturalArmadillos - armadilloCount);
                    int spawnedGroup = 0;
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + groupOffsetDistribution(naturalMobSpawnRandom);
                        const int z = centerZ + groupOffsetDistribution(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z)) continue;
                        const BiomeType biome = world.biomeAtWorld(x, z);
                        if (biome != BiomeType::Savanna && biome != BiomeType::Badlands) {
                            continue;
                        }
                        const int surface = world.terrainHeightAt(x, z);
                        Block ground = Block::Air;
                        Block lower = Block::Air;
                        Block upper = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, surface, z, ground)
                            || !armadilloGround(ground)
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
                            if (dx * dx + dz * dz < 25.0f) {
                                crowded = true;
                                break;
                            }
                        }
                        if (crowded) continue;
                        const bool baby = std::bernoulli_distribution(0.10)(
                            naturalMobSpawnRandom);
                        entityManager.spawn(std::make_unique<Armadillo>(
                            Vec3{static_cast<float>(x) + 0.5f,
                                 static_cast<float>(surface + 1),
                                 static_cast<float>(z) + 0.5f}, baby));
                        ++armadilloCount;
                        ++spawnedGroup;
                    }
                    if (spawnedGroup > 0) break;
                }
            }
        }
'''

DEBUG_KEY = r'''        const bool spawnArmadilloKeyDown = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;
        if (spawnArmadilloKeyDown && !spawnArmadilloKeyWasDown && hasTarget
            && !inventoryOpen && !craftingOpen) {
            entityManager.spawn(std::make_unique<Armadillo>(spawnPoint()));
        }
        spawnArmadilloKeyWasDown = spawnArmadilloKeyDown;
'''

# (anchor, replacement-builder, where)  anchor must occur exactly once
EDITS = [
    ('#include "entities/mobs/passive/rabbit/RabbitModel.hpp"\n',
     lambda a: a + '#include "entities/mobs/passive/armadillo/Armadillo.hpp"\n'
                   '#include "entities/mobs/passive/armadillo/ArmadilloModel.hpp"\n'),
    ('    if (!RabbitModel::initialize()) std::cerr << "Rabbit model unavailable\\n";\n',
     lambda a: a + '    if (!ArmadilloModel::initialize()) std::cerr << "Armadillo model unavailable\\n";\n'),
    ('    bool spawnRabbitKeyWasDown = false;\n',
     lambda a: a + '    bool spawnArmadilloKeyWasDown = false;\n'),
    ('    float camelSpawnTimer = 12.0f;\n',
     lambda a: a + '    float armadilloSpawnTimer = 10.0f;\n'),
    ('        passiveAnimalSpawnTimer -= deltaTime;\n',
     lambda a: SPAWN_BLOCK + a),
    ('        const bool spawnCowKeyDown = glfwGetKey(window, GLFW_KEY_X) == GLFW_PRESS;\n',
     lambda a: DEBUG_KEY + a),
    ('    RabbitModel::shutdown();\n',
     lambda a: a + '    ArmadilloModel::shutdown();\n'),
]


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    path = Path(sys.argv[1])
    text = path.read_text()
    if 'ArmadilloModel::initialize' in text:
        sys.exit('main.cpp already contains the armadillo patch.')
    for anchor, build in EDITS:
        count = text.count(anchor)
        if count != 1:
            sys.exit(f'Anchor found {count} times (expected 1): {anchor.strip()!r}')
        text = text.replace(anchor, build(anchor))
    shutil.copy2(path, str(path) + '.before_armadillo')
    path.write_text(text)
    print(f'Patched {path} (backup: {path}.before_armadillo)')


if __name__ == '__main__':
    main()
