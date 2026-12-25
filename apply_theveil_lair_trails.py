#!/usr/bin/env python3
"""Footprint trails from the lairs, and Alien_Roots going back to its lair.

World: every lair (shrine, stone circle, crypt, ruined fort) gets a winding
trail of Ancient Footprints leading toward the nearest other building.

Viewer: after three rushes the creature loses interest, burrows into the ground
where it stands (dust, creaking roots) and is back in its lair, dormant. If you
stay far away (75+ blocks for 6 s) it simply goes home unseen. When you come
close to the lair again the full breakout plays again. The creature is also no
longer drawn while its chunk is not loaded (it used to float in the void).

Needs: settlements v2, emergence v2 and apply_theveil_lair.py, in that order.
Backups: *.before_lair_trails
"""
import shutil
from pathlib import Path

ROOT = Path("custom/dimension/TheVeil")
SRC = ROOT / "src"
VIEWER = SRC / "VeilViewer.cpp"
WORLD = SRC / "VeilWorld.cpp"
TESTS = ROOT / "tests"
CMAKE = ROOT / "CMakeLists.txt"
TAG = "before_lair_trails"

TRAIL_MARK = "// ---------------------------------------------------------------- creature trails"
SETTLEMENT_MARK = "// ---------------------------------------------------------------- camps and buildings"
ANCHOR_FUNCTION = "void placeScatteredBlueOutcrops(Chunk& chunk, std::uint64_t seed,"
SETTLE_CALL = "    placeSettlements(chunk, seed, blueVeinMountain);\n"
TRAIL_CALL = "    placeCreatureTrails(chunk, seed, blueVeinMountain);\n"
INCLUDE_ANCHOR = "#include <mutex>\n"

TRAIL_CODE = r'''// ---------------------------------------------------------------- creature trails
// Every lair (shrine, stone circle, crypt, ruined fort) has a winding trail of
// ancient footprints leading away from it toward the nearest other building,
// as if something walked there and came back.

Settlement trailSettlement(int cellX, int cellZ, std::uint64_t seed,
                           const std::optional<SpawnPoint>& landmark) {
    thread_local std::unordered_map<std::uint64_t, Settlement> cache;
    thread_local std::uint64_t cacheSeed = 0;
    thread_local bool cacheReady = false;
    if (!cacheReady || cacheSeed != seed) {
        cache.clear();
        cacheSeed = seed;
        cacheReady = true;
    }
    const std::uint64_t key =
        (static_cast<std::uint64_t>(static_cast<std::uint32_t>(cellX)) << 32U)
        | static_cast<std::uint32_t>(cellZ);
    const auto found = cache.find(key);
    if (found != cache.end()) return found->second;
    if (cache.size() > 600) cache.clear();
    const Settlement site = findSettlement(cellX, cellZ, seed, landmark);
    cache.emplace(key, site);
    return site;
}

bool isLairKind(SiteKind kind) {
    return kind == SiteKind::Shrine || kind == SiteKind::StoneCircle
        || kind == SiteKind::Crypt || kind == SiteKind::Fort;
}

void drawFootprintTrail(Chunk& chunk, const Settlement& lair, const Settlement& target,
                        std::uint64_t seed) {
    constexpr float StartOffset = 8.0f;   // clear of the building itself
    constexpr float EndOffset = 9.0f;
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    const float dx = static_cast<float>(target.x - lair.x);
    const float dz = static_cast<float>(target.z - lair.z);
    const float length = std::sqrt(dx * dx + dz * dz);
    if (length < StartOffset + EndOffset + 6.0f) return;
    constexpr float Slack = 8.0f;
    const float minX = static_cast<float>(std::min(lair.x, target.x)) - Slack;
    const float maxX = static_cast<float>(std::max(lair.x, target.x)) + Slack;
    const float minZ = static_cast<float>(std::min(lair.z, target.z)) - Slack;
    const float maxZ = static_cast<float>(std::max(lair.z, target.z)) + Slack;
    if (maxX < static_cast<float>(startX) || minX >= static_cast<float>(startX + Chunk::Size)
        || maxZ < static_cast<float>(startZ) || minZ >= static_cast<float>(startZ + Chunk::Size)) {
        return;
    }
    const std::uint64_t h = coordinateHash(seed, lair.x, lair.z,
                                           target.x ^ (target.z * 7919), 0x464f4f5450ULL);
    const float phase = static_cast<float>(h % 628U) / 100.0f;
    const float amplitude = 1.5f + static_cast<float>((h >> 10U) % 3U);
    const float dirX = dx / length;
    const float dirZ = dz / length;
    const float perpX = -dirZ;
    const float perpZ = dirX;
    const float usable = length - StartOffset - EndOffset;

    int step = 0;
    for (float s = StartOffset; s <= length - EndOffset; s += 2.1f, ++step) {
        const float grow = std::min(1.0f, (s - StartOffset) / 10.0f);
        const float lateral = std::sin(s * 0.11f + phase) * amplitude * grow;
        const float side = (step % 2 == 0 ? 0.75f : -0.75f);   // left, right, left...
        const int wx = static_cast<int>(std::lround(
            static_cast<float>(lair.x) + dirX * s + perpX * (lateral + side)));
        const int wz = static_cast<int>(std::lround(
            static_cast<float>(lair.z) + dirZ * s + perpZ * (lateral + side)));
        if (floorDivide(wx, Chunk::Size) != chunk.chunkX()
            || floorDivide(wz, Chunk::Size) != chunk.chunkZ()) {
            continue;
        }
        // Fainter the further from the lair.
        const int missing = static_cast<int>(60.0f * (s - StartOffset) / usable);
        if (static_cast<int>(coordinateHash(seed, wx, 0, wz, 0x464f4f5451ULL) % 100U)
            < missing) {
            continue;
        }
        if (!World::isLandAt(wx, wz, seed)
            || rawBiomeAt(wx, wz, seed) != Biome::FracturedPlains
            || fractureDistance(wx, wz, seed) < ValleyEdge + 0.3f) {
            continue;
        }
        const int ground = heightForBiome(wx, wz, seed, Biome::FracturedPlains);
        if (ground <= WaterLevel) continue;
        const int lx = localCoordinate(wx);
        const int lz = localCoordinate(wz);
        if (chunk.get(lx, ground, lz) == Block::Air
            || chunk.get(lx, ground + 1, lz) != Block::Air) {
            continue;
        }
        chunk.set(lx, ground, lz, Block::AncientFootprints);
    }
}

void placeCreatureTrails(Chunk& chunk, std::uint64_t seed,
                         const std::optional<SpawnPoint>& landmark) {
    const int startX = chunk.chunkX() * Chunk::Size;
    const int startZ = chunk.chunkZ() * Chunk::Size;
    // A trail can be 110 blocks long, so look two cells around the chunk.
    const int firstX = floorDivide(startX, SettlementCell) - 2;
    const int lastX = floorDivide(startX + Chunk::Size - 1, SettlementCell) + 2;
    const int firstZ = floorDivide(startZ, SettlementCell) - 2;
    const int lastZ = floorDivide(startZ + Chunk::Size - 1, SettlementCell) + 2;
    for (int cellZ = firstZ; cellZ <= lastZ; ++cellZ) {
        for (int cellX = firstX; cellX <= lastX; ++cellX) {
            const Settlement lair = trailSettlement(cellX, cellZ, seed, landmark);
            if (!lair.found || !isLairKind(lair.kind)) continue;
            Settlement nearest;
            float nearestDistance = 1.0e9f;
            for (int dz = -1; dz <= 1; ++dz) {
                for (int dx = -1; dx <= 1; ++dx) {
                    if (dx == 0 && dz == 0) continue;
                    const Settlement other = trailSettlement(cellX + dx, cellZ + dz,
                                                             seed, landmark);
                    if (!other.found) continue;
                    const float ox = static_cast<float>(other.x - lair.x);
                    const float oz = static_cast<float>(other.z - lair.z);
                    const float distance = std::sqrt(ox * ox + oz * oz);
                    if (distance < nearestDistance) {
                        nearestDistance = distance;
                        nearest = other;
                    }
                }
            }
            if (nearest.found) drawFootprintTrail(chunk, lair, nearest, seed);
        }
    }
}

'''

TEST_CPP = r'''#include "VeilWorld.hpp"

#include <cmath>
#include <iostream>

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
    check(!lairs.empty(), "there is a lair to look at");
    if (lairs.empty()) return 1;

    // Count footprints that are not part of the natural terrain, in a wide area
    // around the first lair.
    const auto& lair = lairs.front();
    constexpr int Radius = 8;  // chunks
    const int centerX = lair.x / Chunk::Size;
    const int centerZ = lair.z / Chunk::Size;
    long trailBlocks = 0;
    for (int cz = centerZ - Radius; cz <= centerZ + Radius; ++cz) {
        for (int cx = centerX - Radius; cx <= centerX + Radius; ++cx) {
            Chunk chunk(cx, cz);
            World::generateChunkData(chunk, seed);
            for (int z = 0; z < Chunk::Size; ++z) {
                for (int x = 0; x < Chunk::Size; ++x) {
                    const int wx = cx * Chunk::Size + x;
                    const int wz = cz * Chunk::Size + z;
                    if (World::biomeAt(wx, wz, seed) != Biome::FracturedPlains) continue;
                    const int ground = World::surfaceHeightAt(wx, wz, seed);
                    if (chunk.get(x, ground, z) == Block::AncientFootprints
                        && World::surfaceMaterialAt(wx, wz, seed) != Block::AncientFootprints) {
                        ++trailBlocks;
                    }
                }
            }
        }
    }
    check(trailBlocks >= 8, "a footprint trail leads away from the lair");

    Chunk a(centerX, centerZ);
    Chunk b(centerX, centerZ);
    World::generateChunkData(a, seed);
    World::generateChunkData(b, seed);
    bool same = true;
    for (int y = 0; y < Chunk::Height && same; ++y)
        for (int z = 0; z < Chunk::Size && same; ++z)
            for (int x = 0; x < Chunk::Size; ++x)
                if (a.get(x, y, z) != b.get(x, y, z)) { same = false; break; }
    check(same, "chunks generate identically every time");

    if (failures == 0) {
        std::cout << "Trail tests passed (" << trailBlocks << " trail footprints).\n";
    }
    return failures == 0 ? 0 : 1;
}
'''

CMAKE_APPEND = '''
add_executable(the_veil_trail_tests tests/VeilTrailTests.cpp)
target_link_libraries(the_veil_trail_tests PRIVATE the_veil)
target_compile_options(the_veil_trail_tests PRIVATE -Wall -Wextra -Wpedantic)
add_test(NAME the_veil_trail_tests COMMAND the_veil_trail_tests)
'''

# ------------------------------------------------------------------ viewer
STATE_ANCHOR = "    // Starts the breakout. With a lair the player is not touched"
STATE_NEW = '''    // Going back to the lair: after a few rushes it burrows away where it stands;
    // if the player stays far away it simply goes home unseen.
    constexpr int SleepAfterRushes = 3;
    constexpr float AbandonRange = 75.0f;
    constexpr float AbandonDelay = 6.0f;
    constexpr float SinkDuration = 2.4f;
    float farFromPlayerTime = 0.0f;
    float sinkTime = -1.0f;
    float sinkStartY = 0.0f;
    float sinkDustCarry = 0.0f;
    float sinkRootsTimer = 0.0f;

    // Dormant again, buried in the lair, ready to break out the next time.
    auto sendHome = [&]() {
        emergenceBegun = false;
        emergence = veil_dim::CreatureEmergence{};
        emergenceFrame = veil_dim::EmergenceFrame{};
        emergenceShake = 0.0f;
        emergenceFov = 0.0f;
        emergenceDustCarry = 0.0f;
        emergencePebbleCarry = 0.0f;
        craterOpened = false;
        emergenceEffects.chips.clear();
        emergenceEffects.puffs.clear();
        creatureBody.x = static_cast<float>(creatureX) + 0.5f;
        creatureBody.z = static_cast<float>(creatureZ) + 0.5f;
        creatureBody.y = static_cast<float>(creatureSpawn->y)
            - veil_dim::CreatureEmergence::Depth;
        creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
        creatureBody.grounded = false;
        creatureBody.blocked = false;
        creatureBrain.moveBlend = 0.0f;
        creatureBrain.walkPhase = 0.0f;
        stalker = veil_dim::StalkerBrain{};
        sinkTime = -1.0f;
        farFromPlayerTime = 0.0f;
        audio.setWhisper(0.0f);
    };

''' + STATE_ANCHOR

BEGIN_OLD = "    auto beginEmergence = [&]() {\n        emergence.begin();"
BEGIN_NEW = '''    auto beginEmergence = [&]() {
        if (emergenceEffects.cracks.vao != 0) {   // the lair was opened before
            releaseEffectMesh(emergenceEffects.cracks);
            releaseEffectMesh(emergenceEffects.debris);
            releaseEffectMesh(emergenceEffects.dust);
            if (emergenceEffects.dustTexture != 0) {
                glDeleteTextures(1, &emergenceEffects.dustTexture);
                emergenceEffects.dustTexture = 0;
            }
        }
        emergence.begin();'''

INTRO_OLD = "            const bool introDone = emergenceBegun && !emergence.active();"
INTRO_NEW = "            bool introDone = emergenceBegun && !emergence.active();"

PHYSICS_OLD = "            // Physics: only while the chunk under the creature is loaded.\n            if (introDone) {"
PHYSICS_NEW = '''            if (introDone && creatureLair && sinkTime < 0.0f) {
                const float playerDx = input.camera.position.x - creatureBody.x;
                const float playerDz = input.camera.position.z - creatureBody.z;
                const float playerDistance = std::hypot(playerDx, playerDz);
                farFromPlayerTime = playerDistance > AbandonRange
                    ? farFromPlayerTime + deltaTime : 0.0f;
                if (farFromPlayerTime > AbandonDelay) {
                    sendHome();   // out of sight: it simply goes back
                    introDone = false;
                } else if (stalker.rushCount >= SleepAfterRushes
                           && stalker.phase == veil_dim::StalkerBrain::Phase::Stalk
                           && creatureBody.grounded) {
                    sinkTime = 0.0f;
                    sinkStartY = creatureBody.y;
                    sinkRootsTimer = 0.0f;
                    std::cout << "Alien_Roots loses interest and sinks back into the ground.\\n";
                }
            }
            if (introDone && sinkTime >= 0.0f) {
                sinkTime += deltaTime;
                const float u = std::min(sinkTime / SinkDuration, 1.0f);
                creatureBody.y = sinkStartY
                    - (veil_dim::CreatureEmergence::Depth + 0.6f) * (u * u);
                creatureBody.vx = creatureBody.vy = creatureBody.vz = 0.0f;
                creatureBody.grounded = false;
                creatureBrain.moveBlend = 0.7f * (1.0f - u);
                creatureBrain.walkPhase += deltaTime * 9.0f * (1.0f - u);
                sinkDustCarry += (1.0f - 0.6f * u) * 16.0f * deltaTime;
                while (sinkDustCarry >= 1.0f) {
                    sinkDustCarry -= 1.0f;
                    const float angle = emergenceRandom(emergenceEffects) * 2.0f * Pi;
                    const float radius = 0.4f + emergenceRandom(emergenceEffects) * 1.8f;
                    spawnEmergencePuff(
                        emergenceEffects,
                        {creatureBody.x + std::cos(angle) * radius, sinkStartY + 0.15f,
                         creatureBody.z + std::sin(angle) * radius},
                        {std::cos(angle) * 0.9f, 0.4f + emergenceRandom(emergenceEffects),
                         std::sin(angle) * 0.9f},
                        0.7f + emergenceRandom(emergenceEffects) * 0.7f,
                        2.0f + emergenceRandom(emergenceEffects) * 1.2f);
                }
                sinkRootsTimer -= deltaTime;
                if (sinkRootsTimer <= 0.0f) {
                    sinkRootsTimer = 0.4f;
                    const Vec3 look = input.camera.forward();
                    const Vec3 flat = normalize({look.x, 0.0f, look.z});
                    const veil_dim::Listener listener{
                        input.camera.position.x, input.camera.position.y,
                        input.camera.position.z, flat.x, flat.z};
                    audio.play(veil_dim::SoundId::Roots, creatureBody.x, sinkStartY,
                               creatureBody.z, listener, 1.3f);
                }
                if (sinkTime >= SinkDuration) {
                    sendHome();
                    introDone = false;
                }
            }

            // Physics: only while the chunk under the creature is loaded.
            if (introDone && sinkTime < 0.0f) {'''

DRAW_OLD = "            if (creatureInBiome && emergenceBegun) {\n                drawCreature(program, alienRoots,"
DRAW_NEW = '''            const ChunkEntry* creatureDrawChunk = findChunk(
                chunks, floorDivide(static_cast<int>(std::floor(creatureBody.x)),
                                    veil_dim::Chunk::Size),
                floorDivide(static_cast<int>(std::floor(creatureBody.z)),
                            veil_dim::Chunk::Size));
            if (creatureInBiome && emergenceBegun && creatureDrawChunk != nullptr
                && creatureDrawChunk->chunk != nullptr) {
                drawCreature(program, alienRoots,'''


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


def main():
    for p in (VIEWER, WORLD):
        if not p.exists():
            raise SystemExit(f"Run from the project root. Missing {p}")
    world = WORLD.read_text(encoding="utf-8")
    viewer = VIEWER.read_text(encoding="utf-8")
    if SETTLEMENT_MARK not in world:
        raise SystemExit("Run apply_theveil_settlements_v2.py first.")
    if "findCreatureLair(" not in viewer:
        raise SystemExit("Run apply_theveil_emergence_v2.py and apply_theveil_lair.py first.")

    # ---- world: footprint trails
    backup(WORLD)
    if "#include <unordered_map>" not in world:
        world = once(world, INCLUDE_ANCHOR, INCLUDE_ANCHOR + "#include <unordered_map>\n",
                     "includes")
    if TRAIL_MARK in world:
        a = world.index(TRAIL_MARK)
        b = world.index(ANCHOR_FUNCTION)
        world = world[:a] + TRAIL_CODE + world[b:]
        print("Replaced the earlier trail code.")
    else:
        world = once(world, ANCHOR_FUNCTION, TRAIL_CODE + ANCHOR_FUNCTION, "function")
    if TRAIL_CALL not in world:
        world = once(world, SETTLE_CALL, SETTLE_CALL + TRAIL_CALL, "settlement call")
    WORLD.write_text(world, encoding="utf-8")

    # ---- viewer: going back to the lair
    if "sendHome" in viewer:
        print("Viewer already patched.")
    else:
        backup(VIEWER)
        v = viewer
        v = once(v, STATE_ANCHOR, STATE_NEW, "state")
        v = once(v, BEGIN_OLD, BEGIN_NEW, "begin lambda")
        v = once(v, INTRO_OLD, INTRO_NEW, "introDone")
        v = once(v, PHYSICS_OLD, PHYSICS_NEW, "sink and abandon")
        v = once(v, DRAW_OLD, DRAW_NEW, "draw only when loaded")
        VIEWER.write_text(v, encoding="utf-8")

    TESTS.mkdir(exist_ok=True)
    (TESTS / "VeilTrailTests.cpp").write_text(TEST_CPP, encoding="utf-8")
    if CMAKE.exists():
        cmake = CMAKE.read_text(encoding="utf-8")
        if "the_veil_trail_tests" not in cmake:
            backup(CMAKE)
            CMAKE.write_text(cmake.rstrip("\n") + "\n" + CMAKE_APPEND, encoding="utf-8")

    print("Done. Rebuild and run the viewer.")


if __name__ == "__main__":
    main()
