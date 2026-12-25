#!/usr/bin/env python3
"""apply_outpost_pillagers.py  (OUTPOST_PILLAGERS) - pillagers live at the pillager outposts.

When you come within 72 blocks of an outpost, 3 pillagers appear on its platforms (4 to 14 blocks from
the middle, never within 16 blocks of you). While fewer than 4 are around the outpost, a new one
comes every 25 seconds. If they all disappeared (you left, the despawn system removed them, you
killed them) a new group of 3 comes back after 2 minutes.

It needs the Pillager mob (src/entities/mobs/hostile/pillager/Pillager.hpp) and the structures
(apply_structures_v1.py). Patches (backup <file>.before_outpost_pillagers, undo with --undo):
  src/World.hpp   findStructuresNear(): the outposts around a point
  src/World.cpp   its code (next to the structure code)
  src/main.cpp    the garrison block, right after MOB-DESPAWN-END, and the includes it needs

Run from the project root:    python3 apply_outpost_pillagers.py
Nothing is written unless every edit applies.
"""
import shutil
import sys
from pathlib import Path

TAG = "OUTPOST_PILLAGERS"
SUFFIX = ".before_outpost_pillagers"
ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "src").is_dir() else ROOT.parent


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        fail(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


HPP_ANCHOR = "    bool findNearestLushCave(int fromX, int fromZ, int minDistance, int searchRadius,"
HPP_NEW = '''    // OUTPOST_PILLAGERS: every site of a structure kind within `radius` blocks of (centerX, centerZ),
    // as {middle x, middle z, ground y, half the width}.
    void findStructuresNear(const char* kind, int centerX, int centerZ, int radius,
                            std::vector<std::array<int, 4>>& out) const;
''' + HPP_ANCHOR

CPP_ANCHOR = "void World::generateChunkData(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {"
CPP_FUNCTION = '''// OUTPOST_PILLAGERS: the sites of a structure kind around a point.
void World::findStructuresNear(const char* kindName, int centerX, int centerZ, int radius,
                               std::vector<std::array<int, 4>>& out) const {
    out.clear();
    if (worldGeneratorVersion < WorldSave::StructuresGeneratorVersion)
        return;
    const StructureRule* rule = nullptr;
    for (const StructureRule& candidate : StructureRules) {
        if (std::strcmp(candidate.kind, kindName) == 0)
            rule = &candidate;
    }
    const structures::Kind* kind = structures::findKind(kindName);
    if (rule == nullptr || kind == nullptr || kind->variantCount <= 0)
        return;
    const int reach = radius + rule->reach;
    for (int cellZ = floorDiv(centerZ - reach, rule->cellSize);
         cellZ <= floorDiv(centerZ + reach, rule->cellSize); ++cellZ) {
        for (int cellX = floorDiv(centerX - reach, rule->cellSize);
             cellX <= floorDiv(centerX + reach, rule->cellSize); ++cellX) {
            StructureSite site;
            if (!findStructureSite(worldSeed, worldGeneratorVersion, *rule, *kind, cellX, cellZ, site))
                continue;
            const int width = structures::footprintWidth(*site.variant, site.turn);
            const int depth = structures::footprintDepth(*site.variant, site.turn);
            const int middleX = site.minX + width / 2;
            const int middleZ = site.minZ + depth / 2;
            const long long dx = middleX - centerX;
            const long long dz = middleZ - centerZ;
            if (dx * dx + dz * dz <= static_cast<long long>(radius) * radius) {
                out.push_back({middleX, middleZ, site.y0 + site.variant->embed - 1,
                               std::max(width, depth) / 2});
            }
        }
    }
}

'''

MAIN_INCLUDE = '#include "entities/mobs/hostile/pillager/Pillager.hpp"\n'
MAIN_ANCHOR = "        // MOB-DESPAWN-END\n"
MAIN_BLOCK = MAIN_ANCHOR + '''        // OUTPOST_PILLAGERS: pillagers live at pillager outposts. Near an outpost a group appears;
        // while it has fewer than GuardCount pillagers around, a new one comes every few seconds.
        {
            constexpr float CheckSeconds = 1.0f;
            constexpr float ActiveRadius = 72.0f;      // outposts this close to the player are awake
            constexpr float GuardRadius = 40.0f;       // pillagers this close to the middle are its guards
            constexpr int GuardCount = 4;              // guards an outpost keeps
            constexpr int FirstGroup = 3;              // guards that appear together
            constexpr float RespawnSeconds = 25.0f;    // between two single new guards
            constexpr float GroupSeconds = 120.0f;     // before a whole new group (nobody left)
            constexpr float MinPlayerDistance = 16.0f; // never appear right in front of the player
            struct OutpostGarrison {
                int x;
                int z;
                float cooldown;
            };
            static std::vector<OutpostGarrison> outpostGarrisons;
            static float outpostCheckTimer = 0.0f;
            outpostCheckTimer += deltaTime;
            for (OutpostGarrison& garrison : outpostGarrisons)
                garrison.cooldown -= deltaTime;
            if (outpostCheckTimer >= CheckSeconds) {
                outpostCheckTimer = 0.0f;
                const Vec3 playerPoint = player.position();
                std::vector<std::array<int, 4>> outposts;
                world.findStructuresNear("pillager_outpost", static_cast<int>(std::floor(playerPoint.x)),
                                         static_cast<int>(std::floor(playerPoint.z)),
                                         static_cast<int>(ActiveRadius), outposts);
                for (const std::array<int, 4>& outpost : outposts) {
                    OutpostGarrison* garrison = nullptr;
                    for (OutpostGarrison& entry : outpostGarrisons) {
                        if (entry.x == outpost[0] && entry.z == outpost[1])
                            garrison = &entry;
                    }
                    if (garrison == nullptr) {
                        outpostGarrisons.push_back({outpost[0], outpost[1], 0.0f});
                        garrison = &outpostGarrisons.back();
                    }
                    int guards = 0;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity->dead || entity->dying || entity->mobType() != MobType::Pillager)
                            continue;
                        const float guardX = entity->position.x - static_cast<float>(outpost[0]);
                        const float guardZ = entity->position.z - static_cast<float>(outpost[1]);
                        if (guardX * guardX + guardZ * guardZ <= GuardRadius * GuardRadius)
                            ++guards;
                    }
                    int toSpawn = 0;
                    if (garrison->cooldown <= 0.0f) {
                        if (guards == 0)
                            toSpawn = FirstGroup;
                        else if (guards < GuardCount)
                            toSpawn = 1;
                    }
                    int spawned = 0;
                    for (int index = 0; index < toSpawn; ++index) {
                        // a place to stand 4-14 blocks from the middle (the platforms and the ground)
                        for (int attempt = 0; attempt < 14; ++attempt) {
                            const float angle =
                                std::uniform_real_distribution<float>(0.0f, 6.2831853f)(naturalMobSpawnRandom);
                            const float distance =
                                std::uniform_real_distribution<float>(4.0f, 14.0f)(naturalMobSpawnRandom);
                            const int wx = outpost[0] + static_cast<int>(std::lround(std::cos(angle) * distance));
                            const int wz = outpost[1] + static_cast<int>(std::lround(std::sin(angle) * distance));
                            if (!world.isChunkLoadedAt(wx, wz))
                                continue;
                            const float awayX = static_cast<float>(wx) + 0.5f - playerPoint.x;
                            const float awayZ = static_cast<float>(wz) + 0.5f - playerPoint.z;
                            if (awayX * awayX + awayZ * awayZ < MinPlayerDistance * MinPlayerDistance)
                                continue;
                            int standY = -1;
                            for (int y = outpost[2] + 6; y >= outpost[2] - 3; --y) {
                                Block floor = Block::Air;
                                Block above = Block::Air;
                                Block head = Block::Air;
                                if (!world.tryGetBlockAtWorld(wx, y, wz, floor) ||
                                    !world.tryGetBlockAtWorld(wx, y + 1, wz, above) ||
                                    !world.tryGetBlockAtWorld(wx, y + 2, wz, head)) {
                                    continue;
                                }
                                if (!world.isSolidAtBlock(wx, y, wz) || isAnyWater(floor) ||
                                    world.isSolidAtBlock(wx, y + 1, wz) ||
                                    world.isSolidAtBlock(wx, y + 2, wz) || isAnyWater(above) ||
                                    isAnyWater(head)) {
                                    continue;
                                }
                                standY = y;
                                break;
                            }
                            if (standY < 0)
                                continue;
                            entityManager.spawn(std::make_unique<Pillager>(
                                Vec3{static_cast<float>(wx) + 0.5f, static_cast<float>(standY + 1),
                                     static_cast<float>(wz) + 0.5f}));
                            ++spawned;
                            break;
                        }
                    }
                    if (spawned > 0)
                        garrison->cooldown = toSpawn > 1 ? GroupSeconds : RespawnSeconds;
                }
            }
        }
'''


def find(relative):
    path = ROOT / relative
    if not path.is_file():
        fail("cannot find " + relative)
    return path


def main():
    if "--undo" in sys.argv:
        restored = 0
        for backup in ROOT.rglob("*" + SUFFIX):
            original = backup.with_name(backup.name[: -len(SUFFIX)])
            shutil.copy2(backup, original)
            backup.unlink()
            restored += 1
            print("restored", original)
        print(f"{restored} file(s) restored.")
        return

    hpp, cpp, main_cpp = find("src/World.hpp"), find("src/World.cpp"), find("src/main.cpp")
    pillager_header = ROOT / "src" / "entities" / "mobs" / "hostile" / "pillager" / "Pillager.hpp"
    if not pillager_header.is_file():
        fail("src/entities/mobs/hostile/pillager/Pillager.hpp not found (the Pillager mob is needed).")
    staged = {}

    text = hpp.read_text(encoding="utf-8")
    if "findStructuresNear" in text:
        print("Already applied. Nothing to do.")
        return
    staged[hpp] = replace_once(text, HPP_ANCHOR, HPP_NEW, "World.hpp")

    text = cpp.read_text(encoding="utf-8")
    if "STRUCTURES_V1: desert wells" not in text:
        fail("run apply_structures_v1.py first (the structure code is not in World.cpp).")
    staged[cpp] = replace_once(text, CPP_ANCHOR, CPP_FUNCTION + CPP_ANCHOR, "World.cpp")

    text = main_cpp.read_text(encoding="utf-8")
    text = replace_once(text, MAIN_ANCHOR, MAIN_BLOCK, "main.cpp garrison (MOB-DESPAWN-END not found?)")
    extra = ""
    if "pillager/Pillager.hpp" not in text:
        extra += MAIN_INCLUDE
    if "#include <array>" not in text:
        extra += "#include <array>\n"
    if extra:
        anchor = '#include "entities/mobs/PassiveMobSpawnRules.hpp"\n'
        text = replace_once(text, anchor, anchor + extra, "main.cpp includes")
    staged[main_cpp] = text

    for path in staged:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
    for path, content in staged.items():
        path.write_text(content, encoding="utf-8")
        print("patched", path.relative_to(ROOT))
    print("\nDone. Rebuild and walk to an outpost (Shift+F12 takes you there).")
    print("Tune the numbers at the top of the OUTPOST_PILLAGERS block in main.cpp.")


if __name__ == "__main__":
    main()
