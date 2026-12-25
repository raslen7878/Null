#!/usr/bin/env python3
"""apply_glow_squid.py  (GLOW SQUID)

Run from the project root (after apply_axolotl.py):
    python3 apply_glow_squid.py

Adds the glow squid as a variant of the squid (same model, same swimming, same sounds):
  * skins: assets/textures/entity/squid/glow_squid.png and glow_squid_baby.png
  * it is a Squid with isGlowing() == true (so axolotls hunt it like a squid)
  * it drops nothing (this game has no glow ink sac)
  * natural spawn: 1-3 in water pockets deep UNDERGROUND (at least 3 blocks of water, at least
    6 blocks below the surface), at most 8 around you
  * test key F10: puts a glow squid 2.5 blocks in front of you (Left Shift: baby). Needs water.
    (F10 is free only after apply_key_f11.py removed the old snow-biome keys.)

Files: Squid.hpp, Squid.cpp, SquidModel.hpp, SquidModel.cpp (src/entities/mobs/passive/squid/)
and src/main.cpp. Each changed file first gets a copy named <file>.before_glow_squid. Nothing is
written unless ALL anchors are found. Running it twice is safe.

Limit: the skin is not "emissive" (it is lit like every other mob); the engine's model
drawing has no light override that I know of.
"""
import os
import shutil
import sys

ROOT = os.getcwd()
DIR = "src/entities/mobs/passive/squid/"

SPAWN_BLOCK = '''        // GLOW_SQUID: 1-3 glow squids in water pockets deep underground.
        glowSquidSpawnTimer -= deltaTime;
        if (glowSquidSpawnTimer <= 0.0f) {
            std::uniform_real_distribution<float> nextGlowSquidSpawnDelay(20.0f, 32.0f);
            glowSquidSpawnTimer = nextGlowSquidSpawnDelay(naturalMobSpawnRandom);

            constexpr int MaximumNaturalGlowSquids = 8;
            int glowSquidCount = 0;
            for (const auto& entity : entityManager.entities()) {
                if (entity->mobType() == MobType::Squid
                    && static_cast<Squid*>(entity.get())->isGlowing()) {
                    ++glowSquidCount;
                }
            }
            if (glowSquidCount < MaximumNaturalGlowSquids) {
                std::uniform_real_distribution<float> glowAngle(0.0f, 6.28318530718f);
                std::uniform_real_distribution<float> glowDistance(12.0f, 40.0f);
                std::uniform_int_distribution<int> glowOffset(-3, 3);
                std::uniform_int_distribution<int> glowGroupSize(1, 3);
                const Vec3 glowPlayer = player.position();
                // Water 3 blocks deep, at least 6 blocks under the terrain surface (no sky).
                const auto findDeepWater = [&](int x, int z, int& waterY) {
                    if (!world.isChunkLoadedAt(x, z)) return false;
                    const int surface = world.terrainHeightAt(x, z);
                    for (int y = surface - 6; y >= surface - 50; --y) {
                        Block w0 = Block::Air;
                        Block w1 = Block::Air;
                        Block w2 = Block::Air;
                        if (world.tryGetBlockAtWorld(x, y, z, w0)
                            && world.tryGetBlockAtWorld(x, y + 1, z, w1)
                            && world.tryGetBlockAtWorld(x, y + 2, z, w2)
                            && isWaterBlock(w0) && isWaterBlock(w1) && isWaterBlock(w2)) {
                            waterY = y;
                            return true;
                        }
                    }
                    return false;
                };
                for (int attempt = 0; attempt < 60 && glowSquidCount < MaximumNaturalGlowSquids;
                     ++attempt) {
                    const float angle = glowAngle(naturalMobSpawnRandom);
                    const float distance = glowDistance(naturalMobSpawnRandom);
                    const int centerX = static_cast<int>(std::floor(
                        glowPlayer.x + std::cos(angle) * distance));
                    const int centerZ = static_cast<int>(std::floor(
                        glowPlayer.z + std::sin(angle) * distance));
                    int centerY = 0;
                    if (!findDeepWater(centerX, centerZ, centerY)) continue;

                    const int groupSize = std::min(glowGroupSize(naturalMobSpawnRandom),
                                                   MaximumNaturalGlowSquids - glowSquidCount);
                    for (int member = 0; member < groupSize; ++member) {
                        const int x = centerX + glowOffset(naturalMobSpawnRandom);
                        const int z = centerZ + glowOffset(naturalMobSpawnRandom);
                        int y = 0;
                        if (!findDeepWater(x, z, y)) continue;
                        entityManager.spawn(std::make_unique<Squid>(
                            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.2f,
                                 static_cast<float>(z) + 0.5f},
                            false, true));
                        ++glowSquidCount;
                    }
                    break;
                }
            }
        }
'''

KEY_BLOCK = '''        // GLOW_SQUID: F10 puts a glow squid 2.5 blocks in front of the player (Left Shift: baby).
        // It needs water.
        {
            static bool spawnGlowSquidKeyWasDown = false;
            const bool spawnGlowSquidKeyDown = glfwGetKey(window, GLFW_KEY_F10) == GLFW_PRESS;
            if (spawnGlowSquidKeyDown && !spawnGlowSquidKeyWasDown && !inventoryOpen
                && !craftingOpen) {
                const Vec3 f = camera.forward();
                const float length = std::sqrt(f.x * f.x + f.z * f.z);
                const float fx = length > 0.001f ? f.x / length : 1.0f;
                const float fz = length > 0.001f ? f.z / length : 0.0f;
                const Vec3 feet = player.position();
                const bool babyGlowSquid = glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;
                entityManager.spawn(std::make_unique<Squid>(
                    Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f},
                    babyGlowSquid, true));
            }
            spawnGlowSquidKeyWasDown = spawnGlowSquidKeyDown;
        }
'''

OLD_GET = '''const SkinModel* get(bool baby) {
    if (baby && babyModel != nullptr) return babyModel.get();
    return adultModel.get();
}
'''
NEW_GET = '''const SkinModel* get(bool baby, bool glow) {   // GLOW_SQUID
    if (glow) {
        if (baby && glowBabyModel != nullptr) return glowBabyModel.get();
        if (glowAdultModel != nullptr) return glowAdultModel.get();
    }
    if (baby && babyModel != nullptr) return babyModel.get();
    return adultModel.get();
}
'''

OLD_INIT_END = "    return adultModel != nullptr;\n"
NEW_INIT_END = '''    // GLOW_SQUID: same model, other skins (a missing skin falls back to the normal squid).
    glowAdultModel = std::make_unique<SkinModel>(
        "assets/textures/entity/squid/glow_squid.png", makeParts(false), PixelScale);
    if (!glowAdultModel->isValid()) {
        std::cerr << "Could not load glow squid skin 'assets/textures/entity/squid/glow_squid.png'\\n";
        glowAdultModel.reset();
    }
    glowBabyModel = std::make_unique<SkinModel>(
        "assets/textures/entity/squid/glow_squid_baby.png", makeParts(true), PixelScale);
    if (!glowBabyModel->isValid()) {
        std::cerr << "Could not load baby glow squid skin "
                     "'assets/textures/entity/squid/glow_squid_baby.png'\\n";
        glowBabyModel.reset();
    }
    return adultModel != nullptr;
'''

PATCHES = [
    (DIR + "SquidModel.hpp",
     "const SkinModel* get(bool baby);\n",
     "const SkinModel* get(bool baby, bool glow = false);   // GLOW_SQUID\n"),

    (DIR + "SquidModel.cpp",
     "std::unique_ptr<SkinModel> babyModel;\n",
     "std::unique_ptr<SkinModel> babyModel;\n"
     "std::unique_ptr<SkinModel> glowAdultModel;   // GLOW_SQUID\n"
     "std::unique_ptr<SkinModel> glowBabyModel;\n"),

    (DIR + "SquidModel.cpp", OLD_INIT_END, NEW_INIT_END),

    (DIR + "SquidModel.cpp",
     "    babyModel.reset();\n}\n",
     "    babyModel.reset();\n    glowAdultModel.reset();   // GLOW_SQUID\n    glowBabyModel.reset();\n}\n"),

    (DIR + "SquidModel.cpp", OLD_GET, NEW_GET),

    (DIR + "Squid.hpp",
     "    explicit Squid(Vec3 feetPosition, bool baby = false);\n",
     "    explicit Squid(Vec3 feetPosition, bool baby = false, bool glow = false);   // GLOW_SQUID\n"),

    (DIR + "Squid.hpp",
     "    MobType mobType() const override { return MobType::Squid; }\n",
     "    MobType mobType() const override { return MobType::Squid; }\n"
     "    bool isGlowing() const { return glowing; }   // GLOW_SQUID\n"),

    (DIR + "Squid.hpp",
     "    float bodyPitch{0.0f};         // degrees\n",
     "    float bodyPitch{0.0f};         // degrees\n    bool glowing{false};           // GLOW_SQUID\n"),

    (DIR + "Squid.cpp",
     "Squid::Squid(Vec3 feetPosition, bool baby)\n",
     "Squid::Squid(Vec3 feetPosition, bool baby, bool glow)   // GLOW_SQUID\n"),

    (DIR + "Squid.cpp",
     "    if (baby) startAsBaby();\n",
     "    glowing = glow;   // GLOW_SQUID\n    if (baby) startAsBaby();\n"),

    (DIR + "Squid.cpp",
     "    if (died && !isBaby()) {   // FISH_ITEMS: 1-3 ink sacs\n",
     "    if (died && !isBaby() && !glowing) {   // FISH_ITEMS: 1-3 ink sacs (GLOW_SQUID: none)\n"),

    (DIR + "Squid.cpp",
     "    const SkinModel* model = SquidModel::get(isBaby());\n",
     "    const SkinModel* model = SquidModel::get(isBaby(), glowing);   // GLOW_SQUID\n"),

    ("src/main.cpp",
     "    float axolotlSpawnTimer = 20.0f;   // AXOLOTL\n",
     "    float axolotlSpawnTimer = 20.0f;   // AXOLOTL\n    float glowSquidSpawnTimer = 25.0f;   // GLOW_SQUID\n"),

    ("src/main.cpp",
     "        // AXOLOTL: 1-3 axolotls in water over clay (like the pools of the lush caves).\n",
     SPAWN_BLOCK
     + "        // AXOLOTL: 1-3 axolotls in water over clay (like the pools of the lush caves).\n"),

    ("src/main.cpp",
     "            spawnAxolotlKeyWasDown = spawnAxolotlKeyDown;\n        }\n",
     "            spawnAxolotlKeyWasDown = spawnAxolotlKeyDown;\n        }\n" + KEY_BLOCK),
]


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    for png in ("glow_squid.png", "glow_squid_baby.png"):
        if not os.path.exists(os.path.join(ROOT, "assets/textures/entity/squid/" + png)):
            print("warning: missing assets/textures/entity/squid/%s" % png)
    texts = {}
    errors = []
    for path, old, new in PATCHES:
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text:
            continue
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1
    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_glow_squid"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)
    print("Glow squid applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
