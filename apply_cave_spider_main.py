#!/usr/bin/env python3
"""apply_cave_spider_main.py - hooks the cave spider into src/main.cpp.
Run AFTER apply_cave_spider.py:   python3 apply_cave_spider_main.py [project_root]

  * bite: 2 damage + Poison for 7 s (vanilla "Normal"; the project has no difficulty setting)
  * loot: drops string / spider eye exactly like the normal spider (SPIDER_LOOT)
  * bed : a cave spider nearby also blocks sleeping
  * spawn: no mineshaft spawners exist yet, so up to 3 cave spiders appear in dark caves
           (at least 8 blocks below the surface) around a player who is underground.
Backup: main.cpp.bak_cave_spider
"""
import os
import shutil
import sys

ROOT = sys.argv[1] if len(sys.argv) > 1 else "."
path = os.path.join(ROOT, "src", "main.cpp")
if not os.path.exists(path):
    sys.exit(f"ERROR: {path} not found (run this from the project root)")
if os.path.exists(path + ".bak_cave_spider"):
    sys.exit("main.cpp already patched (backup exists)")

text = open(path, encoding="utf-8").read()

ATTACK_OLD = """            if (entity->mobType() == MobType::Spider &&
                static_cast<Spider*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 2.0f);
            }
"""
ATTACK_NEW = ATTACK_OLD + """            if (entity->mobType() == MobType::CaveSpider && // CAVE_SPIDER: the bite poisons
                static_cast<Spider*>(entity.get())->attackPlayer(player.position())) {
                hurtPlayerFrom(entity->position, 2.0f);
                statusEffects.add(EffectType::Poison, 7.0f);
            }
"""

LOOT_OLD = """                if (entity->mobType() != MobType::Spider)
                    continue;
                spidersNow.insert"""
LOOT_NEW = """                if (entity->mobType() != MobType::Spider &&
                    entity->mobType() != MobType::CaveSpider) // CAVE_SPIDER: same loot
                    continue;
                spidersNow.insert"""

BED_OLD = "if (kind != MobType::Zombie && kind != MobType::Spider &&\n"
BED_NEW = ("if (kind != MobType::Zombie && kind != MobType::Spider &&\n"
           "                                kind != MobType::CaveSpider &&\n")

SPAWN_ANCHOR = "        // ---- creepers: natural spawn at night, and the explosion when a fuse ends\n"
SPAWN_NEW = """        // CAVE_SPIDER: there are no mineshaft spawners yet, so cave spiders appear on their own
        // in caves far below the surface while the player is underground.
        {
            static float caveSpiderSpawnTimer = 10.0f;
            caveSpiderSpawnTimer -= deltaTime;
            const Vec3 caveCenter = player.position();
            const int caveColumnX = static_cast<int>(std::floor(caveCenter.x));
            const int caveColumnZ = static_cast<int>(std::floor(caveCenter.z));
            const bool playerUnderground =
                world.isChunkLoadedAt(caveColumnX, caveColumnZ) &&
                caveCenter.y <
                    static_cast<float>(world.terrainHeightAt(caveColumnX, caveColumnZ)) - 8.0f;
            if (playerUnderground && caveSpiderSpawnTimer <= 0.0f) {
                std::uniform_real_distribution<float> nextCaveSpiderDelay(12.0f, 25.0f);
                caveSpiderSpawnTimer = nextCaveSpiderDelay(naturalMobSpawnRandom);
                constexpr int MaximumCaveSpiders = 3;
                int caveSpiderCount = 0;
                for (const auto& entity : entityManager.entities()) {
                    if (entity->mobType() == MobType::CaveSpider)
                        ++caveSpiderCount;
                }
                if (caveSpiderCount < MaximumCaveSpiders) {
                    std::uniform_real_distribution<float> caveAngle(0.0f, 6.28318530718f);
                    std::uniform_real_distribution<float> caveDistance(12.0f, 24.0f);
                    std::uniform_int_distribution<int> caveHeight(-6, 6);
                    for (int attempt = 0; attempt < 30; ++attempt) {
                        const float angle = caveAngle(naturalMobSpawnRandom);
                        const float distance = caveDistance(naturalMobSpawnRandom);
                        const int x = static_cast<int>(std::floor(caveCenter.x + std::cos(angle) * distance));
                        const int z = static_cast<int>(std::floor(caveCenter.z + std::sin(angle) * distance));
                        const int y = static_cast<int>(std::floor(caveCenter.y)) +
                                      caveHeight(naturalMobSpawnRandom);
                        if (!world.isChunkLoadedAt(x, z))
                            continue;
                        if (static_cast<float>(y) >
                            static_cast<float>(world.terrainHeightAt(x, z)) - 8.0f)
                            continue; // too close to the surface: not a cave
                        if (world.isSolidAtBlock(x, y, z) || world.isSolidAtBlock(x, y + 1, z) ||
                            !world.isSolidAtBlock(x, y - 1, z))
                            continue; // needs two free blocks above solid ground
                        Block here = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, y, z, here) || isWaterBlock(here))
                            continue;
                        entityManager.spawn(std::make_unique<Spider>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y),
                                 static_cast<float>(z) + 0.5f},
                            true));
                        break;
                    }
                }
            }
        }
""" + SPAWN_ANCHOR

for old, new in ((ATTACK_OLD, ATTACK_NEW), (LOOT_OLD, LOOT_NEW), (BED_OLD, BED_NEW),
                 (SPAWN_ANCHOR, SPAWN_NEW)):
    if text.count(old) != 1:
        sys.exit(f"ERROR: expected 1 match, found {text.count(old)} for:\n{old}")
    text = text.replace(old, new)

shutil.copy2(path, path + ".bak_cave_spider")
open(path, "w", encoding="utf-8", newline="\n").write(text)
print("patched", path)
