#!/usr/bin/env python3
"""Alien_Roots sleeps beneath a building and breaks out when you come close.

Lairs are the shrines, stone circles, crypts and ruined forts that the
settlements script generates. The creature is chosen a good walk away from the
spawn, stays buried and invisible, and the breakout sequence starts when the
player comes within 26 blocks. The crater now follows the building's own ground
level and destroys the altar or mound above it.

Needs, in this order: apply_theveil_settlements_v2.py and
apply_theveil_emergence_v2.py. Key G takes you to the edge of the trigger range.

Backups: *.before_lair
"""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
VIEWER = SRC / "VeilViewer.cpp"
WORLD = SRC / "VeilWorld.cpp"
WORLD_HPP = SRC / "VeilWorld.hpp"
TESTS = ROOT / "tests"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_lair"

# ------------------------------------------------------------------ world API
HPP_INCLUDE_OLD = "#include <optional>\n"
HPP_INCLUDE_NEW = "#include <optional>\n#include <vector>\n"
HPP_DECL_OLD = "    static FogColor skyColor();\n"
HPP_DECL_NEW = '''    // Buildings the Alien_Roots can sleep beneath (shrine, stone circle, crypt,
    // ruined fort). (x, y, z) is the centre; y is the top ground block.
    struct LairSite {
        int x;
        int y;
        int z;
        const char* kind;
    };
    static std::vector<LairSite> findCreatureLairs(int centerX, int centerZ,
                                                   int radius, std::uint64_t seed);
    static FogColor skyColor();
'''

WORLD_ANCHOR = "FogColor World::skyColor() {"
WORLD_CODE = '''std::vector<World::LairSite> World::findCreatureLairs(
    int centerX, int centerZ, int radius, std::uint64_t seed) {
    std::vector<LairSite> lairs;
    const std::optional<SpawnPoint> landmark = findBlueVeinMountain(seed);
    const int firstCellX = floorDivide(centerX - radius, SettlementCell);
    const int lastCellX = floorDivide(centerX + radius, SettlementCell);
    const int firstCellZ = floorDivide(centerZ - radius, SettlementCell);
    const int lastCellZ = floorDivide(centerZ + radius, SettlementCell);
    for (int cellZ = firstCellZ; cellZ <= lastCellZ; ++cellZ) {
        for (int cellX = firstCellX; cellX <= lastCellX; ++cellX) {
            const Settlement site = findSettlement(cellX, cellZ, seed, landmark);
            if (!site.found) continue;
            const char* kind = nullptr;
            switch (site.kind) {
            case SiteKind::Shrine: kind = "shrine"; break;
            case SiteKind::StoneCircle: kind = "stone circle"; break;
            case SiteKind::Crypt: kind = "crypt"; break;
            case SiteKind::Fort: kind = "ruined fort"; break;
            default: break;
            }
            if (kind != nullptr) lairs.push_back({site.x, site.baseY, site.z, kind});
        }
    }
    return lairs;
}

'''

TEST_CPP = r'''#include "VeilWorld.hpp"

#include <cmath>
#include <iostream>
#include <string>

using namespace veil_dim;

int main() {
    int failures = 0;
    auto check = [&](bool ok, const char* what) {
        if (!ok) { std::cerr << "FAIL: " << what << '\n'; ++failures; }
    };

    const std::uint64_t seed = 1337;
    const auto origin = World::findSpawnPointInBiome(Biome::FracturedPlains, seed);
    check(origin.has_value(), "the seed has a Fractured Plains area");
    if (!origin) return 1;

    const auto lairs = World::findCreatureLairs(origin->x, origin->z, 420, seed);
    check(lairs.size() >= 3, "there are several lairs within reach of the spawn");
    int far = 0;
    for (const auto& lair : lairs) {
        const std::string kind = lair.kind;
        check(kind == "shrine" || kind == "stone circle" || kind == "crypt"
              || kind == "ruined fort", "only the four lair kinds are listed");
        check(World::biomeAt(lair.x, lair.z, seed) == Biome::FracturedPlains,
              "lairs are in Fractured Plains");
        if (std::hypot(static_cast<float>(lair.x - origin->x),
                       static_cast<float>(lair.z - origin->z)) >= 70.0f) {
            ++far;
        }
        // The ground is really there, and the space above the building is open.
        const int chunkX = (lair.x >= 0 ? lair.x : lair.x - 15) / Chunk::Size;
        const int chunkZ = (lair.z >= 0 ? lair.z : lair.z - 15) / Chunk::Size;
        Chunk chunk(chunkX, chunkZ);
        World::generateChunkData(chunk, seed);
        const int lx = lair.x - chunkX * Chunk::Size;
        const int lz = lair.z - chunkZ * Chunk::Size;
        check(isSolidBlock(chunk.get(lx, lair.y - 5, lz)), "solid ground under the lair");
        check(chunk.get(lx, lair.y + 12, lz) == Block::Air, "open sky above the lair");
    }
    check(far >= 1, "at least one lair is a real walk from the spawn");

    // Deterministic.
    const auto again = World::findCreatureLairs(origin->x, origin->z, 420, seed);
    check(again.size() == lairs.size(), "the lair list is stable");

    if (failures == 0) {
        std::cout << "Lair tests passed (" << lairs.size() << " lairs, "
                  << far << " far from the spawn).\n";
    }
    return failures == 0 ? 0 : 1;
}
'''

CMAKE_APPEND = '''
add_executable(the_veil_lair_tests tests/VeilLairTests.cpp)
target_link_libraries(the_veil_lair_tests PRIVATE the_veil)
target_compile_options(the_veil_lair_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_lair_tests COMMAND the_veil_lair_tests)
'''

# ------------------------------------------------------------------ viewer
LAIR_HELPER_ANCHOR = "std::optional<veil_dim::SpawnPoint> findNearbyFracturedPlainsCreatureSpawn("
LAIR_HELPER = r'''struct CreatureLair {
    veil_dim::SpawnPoint point{};   // y is the standing height (top block + 1)
    const char* kind{"ground"};
};

// The nearest shrine, stone circle, crypt or fort that is a real walk away.
std::optional<CreatureLair> findCreatureLair(const veil_dim::SpawnPoint& origin,
                                             std::uint64_t seed) {
    constexpr int SearchRadius = 420;
    constexpr float MinimumDistance = 70.0f;
    const auto lairs = veil_dim::World::findCreatureLairs(origin.x, origin.z,
                                                          SearchRadius, seed);
    const veil_dim::World::LairSite* best = nullptr;
    float bestDistance = 0.0f;
    for (const auto& lair : lairs) {
        const float distance = std::hypot(static_cast<float>(lair.x - origin.x),
                                          static_cast<float>(lair.z - origin.z));
        if (distance < MinimumDistance) continue;
        if (best == nullptr || distance < bestDistance) {
            best = &lair;
            bestDistance = distance;
        }
    }
    if (best == nullptr) return std::nullopt;
    return CreatureLair{veil_dim::SpawnPoint{best->x, best->y + 1, best->z}, best->kind};
}

'''

SPAWN_OLD = "    const auto creatureSpawn = findNearbyFracturedPlainsCreatureSpawn(spawn, seed);\n"
SPAWN_NEW = '''    const auto creatureLair = findCreatureLair(spawn, seed);
    const std::optional<veil_dim::SpawnPoint> creatureSpawn = creatureLair
        ? std::optional<veil_dim::SpawnPoint>(creatureLair->point)
        : findNearbyFracturedPlainsCreatureSpawn(spawn, seed);
'''

# helper signatures in the emergence code
INIT_SIG_OLD = ("void initializeEmergenceEffects(EmergenceEffects& effects, int centerX,\n"
                "                                int centerZ, std::uint64_t seed) {")
INIT_SIG_NEW = ("void initializeEmergenceEffects(EmergenceEffects& effects, int centerX,\n"
                "                                int centerZ, int anchorY, std::uint64_t seed) {")
INIT_LAMBDA_OLD = '''        return static_cast<float>(veil_dim::World::surfaceHeightAt(
            static_cast<int>(std::floor(x)), static_cast<int>(std::floor(z)), seed))
            + 1.025f;'''
INIT_LAMBDA_NEW = '''        return static_cast<float>(std::max(veil_dim::World::surfaceHeightAt(
            static_cast<int>(std::floor(x)), static_cast<int>(std::floor(z)), seed),
            anchorY)) + 1.025f;'''

PEBBLE_SIG_OLD = "void spawnEmergencePebble(EmergenceEffects& effects, std::uint64_t seed) {"
PEBBLE_SIG_NEW = "void spawnEmergencePebble(EmergenceEffects& effects, int anchorY, std::uint64_t seed) {"
PEBBLE_Y_OLD = '''    const float y = static_cast<float>(
        veil_dim::World::surfaceHeightAt(blockX, blockZ, seed)) + 1.1f;'''
PEBBLE_Y_NEW = '''    const float y = static_cast<float>(std::max(
        veil_dim::World::surfaceHeightAt(blockX, blockZ, seed), anchorY)) + 1.1f;'''

CRATER_SIG_OLD = ("void breakEmergenceCrater(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,\n"
                  "                          std::uint64_t seed, EmergenceEffects& effects) {")
CRATER_SIG_NEW = ("void breakEmergenceCrater(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,\n"
                  "                          int anchorY, std::uint64_t seed,\n"
                  "                          EmergenceEffects& effects) {")
CRATER_SURFACE_OLD = ("            const int surface = veil_dim::World::surfaceHeightAt(worldX, worldZ, seed);\n"
                      "            int depth = 0;")
CRATER_SURFACE_NEW = ("            const int surface = std::max(\n"
                      "                veil_dim::World::surfaceHeightAt(worldX, worldZ, seed), anchorY);\n"
                      "            int depth = 0;")
CRATER_CARVE_OLD = "            if (!carveColumn(chunks, worldX, worldZ, surface + 1, surface - depth, touched)) {"
CRATER_CARVE_NEW = ("            // Near the middle everything above the ground goes too: altar, mound, pillars.\n"
                    "            const int carveTop = r <= 3.0f ? anchorY + 8 : surface + 1;\n"
                    "            if (!carveColumn(chunks, worldX, worldZ, carveTop, surface - depth, touched)) {")
CRATER_TOP_OLD = '''    const float groundTop = static_cast<float>(
        veil_dim::World::surfaceHeightAt(centerX, centerZ, seed)) + 1.0f;
    for (int i = 0; i < 28; ++i)'''
CRATER_TOP_NEW = '''    const float groundTop = static_cast<float>(anchorY) + 1.0f;
    for (int i = 0; i < 28; ++i)'''

REFILL_SIG_OLD = ("void refillEmergenceShaft(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,\n"
                  "                          std::uint64_t seed) {")
REFILL_SIG_NEW = ("void refillEmergenceShaft(std::vector<ChunkEntry>& chunks, int centerX, int centerZ,\n"
                  "                          int anchorY, std::uint64_t seed) {")
REFILL_SURFACE_OLD = ("            const int surface = veil_dim::World::surfaceHeightAt(worldX, worldZ, seed);\n"
                      "            const veil_dim::Block material =")
REFILL_SURFACE_NEW = ("            const int surface = std::max(\n"
                      "                veil_dim::World::surfaceHeightAt(worldX, worldZ, seed), anchorY);\n"
                      "            const veil_dim::Block material =")

CALL_CRATER_OLD = ("breakEmergenceCrater(chunks, creatureX, creatureZ, seed,\n"
                   "                                         emergenceEffects);")
CALL_CRATER_NEW = ("breakEmergenceCrater(chunks, creatureX, creatureZ, creatureGround,\n"
                   "                                         seed, emergenceEffects);")
CALL_REFILL_OLD = "refillEmergenceShaft(chunks, creatureX, creatureZ, seed);"
CALL_REFILL_NEW = "refillEmergenceShaft(chunks, creatureX, creatureZ, creatureGround, seed);"
CALL_PEBBLE_OLD = "spawnEmergencePebble(emergenceEffects, seed);"
CALL_PEBBLE_NEW = "spawnEmergencePebble(emergenceEffects, creatureGround, seed);"

# state + begin lambda
STATE_OLD = "    float creatureTurnAmount = 0.0f;\n"
STATE_NEW = '''    float creatureTurnAmount = 0.0f;
    constexpr float LairTriggerRange = 26.0f;
    bool keyGWas = false;

    // Starts the breakout. With a lair the player is not touched: the ground
    // starts to shake wherever they happen to be looking.
    auto beginEmergence = [&]() {
        emergence.begin();
        emergenceBegun = true;
        creatureBody.y = static_cast<float>(creatureSpawn->y)
            - veil_dim::CreatureEmergence::Depth;
        creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
        initializeEmergenceEffects(emergenceEffects, creatureX, creatureZ,
                                   creatureGround, seed);
        if (!creatureLair) {
            const float towardX = creatureBody.x - input.camera.position.x;
            const float towardZ = creatureBody.z - input.camera.position.z;
            const float horizontalDistance = std::hypot(towardX, towardZ);
            input.camera.yaw = std::atan2(towardZ, towardX) * 180.0f / Pi;
            input.camera.pitch = std::clamp(
                std::atan2(static_cast<float>(creatureSpawn->y) + 1.4f
                               - input.camera.position.y,
                           std::max(horizontalDistance, 0.1f))
                    * 180.0f / Pi,
                -35.0f, 20.0f);
        }
    };
'''

BEGIN_START = "            emergence.begin();\n            emergenceBegun = true;\n            creatureBody.y = static_cast<float>(creatureSpawn->y)"
BEGIN_END = "                -35.0f, 20.0f);\n"
BEGIN_NEW = '''            if (creatureLair) {
                std::cout << "Alien_Roots sleeps beneath a " << creatureLair->kind
                          << " at " << creatureX << ", " << creatureGround << ", "
                          << creatureZ << ". Walk within " << LairTriggerRange
                          << " blocks of it, or press G to be taken to its edge.\\n";
            } else {
                beginEmergence();
            }
'''

TRIGGER_ANCHOR = "        int width = 0;\n        int height = 0;\n        glfwGetFramebufferSize(window, &width, &height);"
TRIGGER_NEW = '''        if (reportedReady && !emergenceBegun && creatureLair) {
            const float lairDx = input.camera.position.x - creatureBody.x;
            const float lairDz = input.camera.position.z - creatureBody.z;
            const int lairChunkX = floorDivide(creatureX, veil_dim::Chunk::Size);
            const int lairChunkZ = floorDivide(creatureZ, veil_dim::Chunk::Size);
            bool lairLoaded = true;
            for (int dz = -1; dz <= 1; ++dz) {
                for (int dx = -1; dx <= 1; ++dx) {
                    const ChunkEntry* entry = findChunk(chunks, lairChunkX + dx,
                                                        lairChunkZ + dz);
                    if (entry == nullptr || entry->chunk == nullptr) lairLoaded = false;
                }
            }
            if (lairLoaded && std::hypot(lairDx, lairDz) < LairTriggerRange) {
                beginEmergence();
            }
        }

''' + TRIGGER_ANCHOR

KEY_ANCHOR = ("                return fired;\n            };\n"
              "            if (emergenceBegun) {\n                updateEmergenceEffects")
KEY_NEW = '''                return fired;
            };
            if (creatureLair && !emergenceBegun && justPressed(GLFW_KEY_G, keyGWas)) {
                // To the edge of the trigger range, on the side of the spawn, facing the lair.
                float awayX = static_cast<float>(spawn.x - creatureX);
                float awayZ = static_cast<float>(spawn.z - creatureZ);
                const float awayLength = std::hypot(awayX, awayZ);
                if (awayLength < 1.0f) { awayX = 1.0f; awayZ = 0.0f; }
                else { awayX /= awayLength; awayZ /= awayLength; }
                const float standOff = LairTriggerRange + 9.0f;
                input.camera.position = {creatureBody.x + awayX * standOff,
                                         static_cast<float>(creatureGround) + 5.0f,
                                         creatureBody.z + awayZ * standOff};
                input.camera.yaw = std::atan2(-awayZ, -awayX) * 180.0f / Pi;
                input.camera.pitch = -9.0f;
                std::cout << "Moved to the edge of the " << creatureLair->kind
                          << "'s lair. Walk forward.\\n";
            }
            if (emergenceBegun) {
                updateEmergenceEffects'''

DRAW_OLD = "            if (creatureInBiome) {\n                drawCreature(program, alienRoots,"
DRAW_NEW = "            if (creatureInBiome && emergenceBegun) {\n                drawCreature(program, alienRoots,"


def backup(path):
    dst = path.with_name(path.name + "." + TAG)
    if not dst.exists():
        shutil.copy2(path, dst)


def once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit(f"Anchor not found exactly once ({label}): {old.strip()[:70]!r}\n"
                         "The file changed since this script was written; "
                         "send it to me and I will adapt the script.")
    return text.replace(old, new)


def between(text, start, end, new, label):
    if text.count(start) != 1:
        raise SystemExit(f"Start marker not found exactly once ({label}).")
    a = text.index(start)
    b = text.index(end, a)
    return text[:a] + new + text[b + len(end):]


def main():
    for p in (VIEWER, WORLD, WORLD_HPP):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")

    world = WORLD.read_text(encoding="utf-8")
    viewer = VIEWER.read_text(encoding="utf-8")
    if "// ---------------------------------------------------------------- camps and buildings" not in world:
        raise SystemExit("Run apply_theveil_settlements_v2.py first (it makes the buildings).")
    if "updateEmergenceEffects" not in viewer:
        raise SystemExit("Run apply_theveil_emergence_v2.py first (the new breakout).")

    if "findCreatureLairs" not in world:
        backup(WORLD)
        backup(WORLD_HPP)
        world = once(world, WORLD_ANCHOR, WORLD_CODE + WORLD_ANCHOR, "world anchor")
        WORLD.write_text(world, encoding="utf-8")
        hpp = WORLD_HPP.read_text(encoding="utf-8")
        hpp = once(hpp, HPP_INCLUDE_OLD, HPP_INCLUDE_NEW, "hpp include")
        hpp = once(hpp, HPP_DECL_OLD, HPP_DECL_NEW, "hpp declaration")
        WORLD_HPP.write_text(hpp, encoding="utf-8")

    if "findCreatureLair(" in viewer:
        print("Viewer already patched.")
    else:
        backup(VIEWER)
        v = viewer
        v = once(v, LAIR_HELPER_ANCHOR, LAIR_HELPER + LAIR_HELPER_ANCHOR, "lair helper")
        v = once(v, SPAWN_OLD, SPAWN_NEW, "spawn choice")
        v = once(v, INIT_SIG_OLD, INIT_SIG_NEW, "init signature")
        v = once(v, INIT_LAMBDA_OLD, INIT_LAMBDA_NEW, "crack height")
        v = once(v, PEBBLE_SIG_OLD, PEBBLE_SIG_NEW, "pebble signature")
        v = once(v, PEBBLE_Y_OLD, PEBBLE_Y_NEW, "pebble height")
        v = once(v, CRATER_SIG_OLD, CRATER_SIG_NEW, "crater signature")
        v = once(v, CRATER_SURFACE_OLD, CRATER_SURFACE_NEW, "crater surface")
        v = once(v, CRATER_CARVE_OLD, CRATER_CARVE_NEW, "crater carve")
        v = once(v, CRATER_TOP_OLD, CRATER_TOP_NEW, "crater dust height")
        v = once(v, REFILL_SIG_OLD, REFILL_SIG_NEW, "refill signature")
        v = once(v, REFILL_SURFACE_OLD, REFILL_SURFACE_NEW, "refill surface")
        v = once(v, CALL_CRATER_OLD, CALL_CRATER_NEW, "crater call")
        v = once(v, CALL_REFILL_OLD, CALL_REFILL_NEW, "refill call")
        v = once(v, CALL_PEBBLE_OLD, CALL_PEBBLE_NEW, "pebble call")
        v = once(v, STATE_OLD, STATE_NEW, "state and begin")
        v = between(v, BEGIN_START, BEGIN_END, BEGIN_NEW, "begin block")
        v = once(v, TRIGGER_ANCHOR, TRIGGER_NEW, "trigger")
        v = once(v, KEY_ANCHOR, KEY_NEW, "G key")
        v = once(v, DRAW_OLD, DRAW_NEW, "creature draw")
        VIEWER.write_text(v, encoding="utf-8")

    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilLairTests.cpp").write_text(TEST_CPP, encoding="utf-8")
    if CMAKE.exists():
        cmake = CMAKE.read_text(encoding="utf-8")
        if "the_veil_lair_tests" not in cmake:
            backup(CMAKE)
            CMAKE.write_text(cmake.rstrip("\n") + "\n" + CMAKE_APPEND, encoding="utf-8")

    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
