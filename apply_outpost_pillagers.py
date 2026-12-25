#!/usr/bin/env python3
"""apply_outpost_pillagers.py  (OUTPOST_PILLAGERS v2) - pillagers live at the pillager outposts,
the way the Minecraft wiki describes it:

  * 8 pillagers appear when you come near an outpost (the wiki: "a total of eight pillagers, including
    one captain, spawn upon generation"; the game has no captain yet, so they are 8 plain pillagers)
  * they live around the WATCHTOWER: the wiki spawn box is 72 x 54 x 72 blocks centred on the top
    floor of the tower (the chest level). New pillagers keep coming (one every 20 s) while fewer than
    8 are in that box. If nobody is left, a whole new group of 8 comes after 2 minutes.
  * they appear on the top floor of the tower, on the platforms and on the ground around it, never
    within 24 blocks of you (the same distance Minecraft keeps), also when it is day: the wiki says only
    the block light matters
  * the iron golem and allays of the cages exist only when the outpost is generated: not added here

It needs the Pillager mob, the structures (apply_structures_v1.py) and tweak_outposts_wiki.py (the
tower position of every site). If an older apply_outpost_pillagers.py was applied, run this one with
--undo first. Patches (backup <file>.before_outpost_pillagers):
  src/World.hpp   findStructuresNear(): the outposts around a point
  src/World.cpp   its code
  src/main.cpp    the garrison block, right after MOB-DESPAWN-END, and the includes it needs

Run from the project root:    python3 apply_outpost_pillagers.py
Nothing is written unless every edit applies.
"""
import re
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
HPP_NEW = '''    // OUTPOST_PILLAGERS: every site of a structure kind whose tower is within `radius` blocks of
    // (centerX, centerZ), as {tower x, tower z, tower top floor y, ground y, half the width}.
    void findStructuresNear(const char* kind, int centerX, int centerZ, int radius,
                            std::vector<std::array<int, 5>>& out) const;
''' + HPP_ANCHOR

CPP_ANCHOR = "void World::generateChunkData(Chunk& chunk, std::uint64_t seed, std::uint32_t generatorVersion) {"
CPP_FUNCTION = '''// OUTPOST_PILLAGERS: the sites of a structure kind around a point.
void World::findStructuresNear(const char* kindName, int centerX, int centerZ, int radius,
                               std::vector<std::array<int, 5>>& out) const {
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
            const long long dx = site.anchorX - centerX;
            const long long dz = site.anchorZ - centerZ;
            if (dx * dx + dz * dz <= static_cast<long long>(radius) * radius) {
                out.push_back({site.anchorX, site.anchorZ, site.anchorY,
                               site.y0 + site.variant->embed - 1, std::max(width, depth) / 2});
            }
        }
    }
}

'''

MAIN_INCLUDE = '#include "entities/mobs/hostile/pillager/Pillager.hpp"\n'
MAIN_ANCHOR = "        // MOB-DESPAWN-END\n"
MAIN_BLOCK = MAIN_ANCHOR + '''        // OUTPOST_PILLAGERS: pillagers live at pillager outposts (numbers of the Minecraft wiki).
        // 8 appear when you come near; new ones keep coming while fewer than GuardCount are inside the
        // spawn box (72 x 54 x 72 blocks centred on the top floor of the watchtower).
        {
            constexpr float CheckSeconds = 1.0f;
            constexpr float ActiveRadius = 52.0f;      // outposts this close (to the tower) are awake
            constexpr float BoxHalfWidth = 36.0f;      // the wiki box: 72 wide ...
            constexpr float BoxHalfHeight = 27.0f;     // ... and 54 high, centred on the tower's top floor
            constexpr int GuardCount = 8;              // pillagers an outpost keeps
            constexpr int FirstGroup = 8;              // pillagers that appear together
            constexpr float RespawnSeconds = 20.0f;    // between two single new pillagers
            constexpr float GroupSeconds = 120.0f;     // before a whole new group (nobody left)
            constexpr float MinPlayerDistance = 24.0f; // Minecraft never spawns closer to the player
            constexpr float SpawnRadius = 26.0f;       // they appear this far from the tower at most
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
                // {tower x, tower z, top floor y, ground y, half width}
                std::vector<std::array<int, 5>> outposts;
                world.findStructuresNear("pillager_outpost", static_cast<int>(std::floor(playerPoint.x)),
                                         static_cast<int>(std::floor(playerPoint.z)),
                                         static_cast<int>(ActiveRadius), outposts);
                for (const std::array<int, 5>& outpost : outposts) {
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
                        const float guardY = entity->position.y - static_cast<float>(outpost[2]);
                        if (std::abs(guardX) <= BoxHalfWidth && std::abs(guardZ) <= BoxHalfWidth &&
                            std::abs(guardY) <= BoxHalfHeight) {
                            ++guards;
                        }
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
                        // a place to stand around the tower: its top floor, the platforms, the ground
                        for (int attempt = 0; attempt < 24; ++attempt) {
                            const float angle =
                                std::uniform_real_distribution<float>(0.0f, 6.2831853f)(naturalMobSpawnRandom);
                            const float distance =
                                std::uniform_real_distribution<float>(0.0f, SpawnRadius)(naturalMobSpawnRandom);
                            const int wx = outpost[0] + static_cast<int>(std::lround(std::cos(angle) * distance));
                            const int wz = outpost[1] + static_cast<int>(std::lround(std::sin(angle) * distance));
                            if (!world.isChunkLoadedAt(wx, wz))
                                continue;
                            const float awayX = static_cast<float>(wx) + 0.5f - playerPoint.x;
                            const float awayZ = static_cast<float>(wz) + 0.5f - playerPoint.z;
                            if (awayX * awayX + awayZ * awayZ < MinPlayerDistance * MinPlayerDistance)
                                continue;
                            // from just above the top floor down: inside the tower this finds its top
                            // floor, outside it finds the platform or the ground
                            int standY = -1;
                            for (int y = outpost[2] + 3; y >= outpost[3] - 3; --y) {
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

def strip_old_hpp(text):
    pattern = re.compile(r"    // OUTPOST_PILLAGERS: every site of a structure kind.*?std::vector<std::array<int, 4>>& out\) const;\n",
                         re.S)
    text, count = pattern.subn("", text)
    if count != 1:
        fail("could not find the old findStructuresNear declaration in World.hpp (edited by hand?)")
    return text


def strip_old_cpp(text):
    start = text.find("// OUTPOST_PILLAGERS: the sites of a structure kind around a point.\n")
    end = text.find("void World::generateChunkData(")
    if start < 0 or end < start:
        fail("could not find the old findStructuresNear code in World.cpp (edited by hand?)")
    return text[:start] + text[end:]


def strip_old_main(text):
    marker = "        // OUTPOST_PILLAGERS: pillagers live at pillager outposts."
    start = text.find(marker)
    if start < 0:
        return text            # the old block was never in main.cpp
    open_brace = text.find("        {\n", start)
    depth, index = 0, open_brace
    while index < len(text):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                break
        index += 1
    else:
        fail("could not find the end of the old pillager block in main.cpp")
    end = text.find("\n", index) + 1
    return text[:start] + text[end:]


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

    hpp_text = hpp.read_text(encoding="utf-8")
    cpp_text = cpp.read_text(encoding="utf-8")
    main_text = main_cpp.read_text(encoding="utf-8")
    clean = {}   # the text a backup should hold: without any pillager patch
    if "findStructuresNear" in hpp_text:
        if "std::array<int, 5>" in hpp_text:
            print("Already applied. Nothing to do.")
            return
        # an older version is in the files: take it out (its backups may be gone) and go on
        print("An older version of this patch is applied: removing it first.")
        hpp_text = strip_old_hpp(hpp_text)
        cpp_text = strip_old_cpp(cpp_text)
        main_text = strip_old_main(main_text)
        clean = {hpp: hpp_text, cpp: cpp_text, main_cpp: main_text}
    staged = {}

    staged[hpp] = replace_once(hpp_text, HPP_ANCHOR, HPP_NEW, "World.hpp")

    if "STRUCTURES_V1: desert wells" not in cpp_text:
        fail("run apply_structures_v1.py first (the structure code is not in World.cpp).")
    if "OUTPOSTS_WIKI" not in cpp_text:
        fail("run tweak_outposts_wiki.py first (it gives every site the position of its tower).")
    staged[cpp] = replace_once(cpp_text, CPP_ANCHOR, CPP_FUNCTION + CPP_ANCHOR, "World.cpp")

    text = replace_once(main_text, MAIN_ANCHOR, MAIN_BLOCK, "main.cpp garrison (MOB-DESPAWN-END not found?)")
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
            if path in clean:
                backup.write_text(clean[path], encoding="utf-8")
            else:
                shutil.copy2(path, backup)
    for path, content in staged.items():
        path.write_text(content, encoding="utf-8")
        print("patched", path.relative_to(ROOT))
    print("\nDone. Rebuild and walk to an outpost (Shift+F12 takes you there).")
    print("Tune the numbers at the top of the OUTPOST_PILLAGERS block in main.cpp.")


if __name__ == "__main__":
    main()
