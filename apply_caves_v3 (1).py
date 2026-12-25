#!/usr/bin/env python3
"""BRANCHING_CAVES: forking worm caves and cave mouths on hillsides (generator version +1).

What it does (all of it only for NEW worlds; saved worlds keep the caves they have):
  * Replaces the classic worm caves with a branching version: a thick tunnel splits once
    into two thinner branches, walls pinch and bulge (about 1 step in 4 carves nothing),
    rooms are flattened with tunnels leaving them, caves come mostly alone and sometimes
    in groups of two to four.
  * Some caves start just under the ground ("shallow" caves) and may break through it,
    which makes cave mouths on hillsides and in valleys. A mouth never opens under a
    tree, never in the sea or a river, never near the spawn point, and never leaves a pit
    that leads nowhere.
  * Adds WorldSave::BranchingCaveGeneratorVersion and makes it the current version.
  * WorldSave.cpp: every generator version declared in WorldSave.hpp is accepted again
    (version 10, the river version, was missing, so such worlds were refused).
  * tests/WorldPersistenceTests.cpp (if found): the "surface above caves" check now
    accepts a cave mouth (surface air with air right under it) but still rejects a pit.

Usage: python3 tools/apply_caves_v3.py   (project root)
Idempotent. Makes <file>.before_branching_caves first, restores them if a check fails.
"""
import re
import shutil
import sys
from pathlib import Path

WORLD = Path("src/World.cpp")
HPP = Path("src/WorldSave.hpp")
SAVE = Path("src/WorldSave.cpp")
TEST = Path("tests/WorldPersistenceTests.cpp")
SUFFIX = ".before_branching_caves"
MARK = "BRANCHING_CAVES"

CPP_BLOCK = r'''// ----- branching caves (BRANCHING_CAVES) ----------------------------------------
//
// An improved version of the classic worm caves, written from what the carver of
// Minecraft does (the idea, not its code):
//  * a tunnel is a worm whose width follows a half sine wave (thin at both ends);
//  * a thick tunnel splits once, half way, into two thinner branches that leave at
//    right angles, so caves fork instead of being single ropes;
//  * about one step in four carves nothing, so walls pinch and bulge;
//  * rooms are flattened ellipsoids with tunnels leaving them;
//  * a worm only carves where the ground is solid, except the "shallow" caves, which
//    start just under the ground and may break through it: that makes cave mouths on
//    hillsides and in valleys.
// Every worm owns its random generator (seeded by its parent), so a chunk can stop
// following a worm as soon as it can no longer reach the chunk without changing what
// any other chunk sees. Only a function of (seed, position): the borders match.
namespace BranchCave {
constexpr float QuietChance = 0.07f;     // chance that a source chunk starts caves: quiet area
constexpr float BusyChance = 0.42f;      // ... and in a busy area
constexpr float ShallowShare = 0.35f;    // caves that start just under the ground
constexpr float RoomChance = 0.22f;
constexpr int MouthClearance = 2;        // cells above the ground that must be free of trees
constexpr int SpawnSafeRadius = 12;      // no cave mouth this close to the spawn point
constexpr float ReachMargin = 14.0f;     // half chunk diagonal + widest ball + slack
}

// A flattened ball of air. With `open` the ball may also remove the top layers of the
// ground where nothing but air or small plants stands on it.
void carveWormEllipsoid(Chunk& chunk, const ColumnGrid& grid, float x, float y, float z,
                        float radius, float radiusY, bool open) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ) return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - radiusY)));
    const int toY = std::min(ChunkHeight - 2, static_cast<int>(std::ceil(y + radiusY)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = (static_cast<float>(minX + localX) + 0.5f - x) / radius;
            const float dz = (static_cast<float>(minZ + localZ) + 0.5f - z) / radius;
            const float horizontal = dx * dx + dz * dz;
            if (horizontal >= 1.0f) continue;
            const Column& column = grid.at(localX, localZ);
            const int surface = column.height;
            const bool land = surface > SeaY + 2 && column.river <= 0.0f;
            int limit = surface > SeaY + 2 ? surface - ClassicCave::RoofMargin
                                           : surface - ClassicCave::SeabedMargin;
            bool mouth = false;
            if (open && land
                && !(std::abs(minX + localX - SpawnX) < BranchCave::SpawnSafeRadius
                     && std::abs(minZ + localZ - SpawnZ) < BranchCave::SpawnSafeRadius)) {
                mouth = true;
                for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                    const Block above = chunk.get(localX, surface + k, localZ);
                    if (above != Block::Air && !isPlantBlock(above)) mouth = false;
                }
            }
            if (mouth) limit = surface;
            const auto inside = [&](int yy) {
                const float dy = (static_cast<float>(yy) + 0.5f - y) / radiusY;
                return dy > ClassicCave::FlatFloor && horizontal + dy * dy < 1.0f;
            };
            for (int yy = fromY; yy <= std::min(toY, limit); ++yy) {
                if (!inside(yy)) continue;
                // The top layer opens only together with the layer under it, so the
                // surface never gets a pit that leads nowhere.
                if (yy == surface && !inside(yy - 1)) continue;
                chunk.set(localX, yy, localZ, Block::Air);
                if (yy == surface) {
                    for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                        chunk.set(localX, surface + k, localZ, Block::Air);
                    }
                }
            }
        }
    }
}

// One tunnel, `steps` long, seeded by `wormSeed`. A worm wider than 1 forks once.
void carveBranchWorm(Chunk& chunk, const ColumnGrid& grid, std::uint64_t wormSeed,
                     float x, float y, float z, float thickness, float yaw, float pitch,
                     int firstStep, int steps, bool open) {
    CaveRandom random(wormSeed, 0, 0);
    const float centerX = static_cast<float>(chunk.x * ChunkSize + ChunkSize / 2);
    const float centerZ = static_cast<float>(chunk.z * ChunkSize + ChunkSize / 2);
    const int splitPoint = random.below(steps / 2) + steps / 4;
    const bool steep = random.below(6) == 0;
    float yawChange = 0.0f;
    float pitchChange = 0.0f;
    for (int step = firstStep; step < steps; ++step) {
        const float radius = 1.5f + std::sin(3.14159265f * static_cast<float>(step)
                                             / static_cast<float>(steps)) * thickness;
        const float cosPitch = std::cos(pitch);
        x += std::cos(yaw) * cosPitch;
        y += std::sin(pitch);
        z += std::sin(yaw) * cosPitch;
        pitch *= steep ? 0.92f : 0.7f;
        pitch += pitchChange * 0.1f;
        yaw += yawChange * 0.1f;
        pitchChange *= 0.9f;
        yawChange *= 0.75f;
        pitchChange += (random.unit() - random.unit()) * random.unit() * 2.0f;
        yawChange += (random.unit() - random.unit()) * random.unit() * 4.0f;
        // Stay inside the rock: turn away from the bottom and from the top of the world.
        if (y < 12.0f && pitch < 0.0f) pitch = -pitch * 0.5f;
        if (y > static_cast<float>(ChunkHeight - 14) && pitch > 0.0f) pitch = -pitch * 0.5f;

        if (step == splitPoint && thickness > 1.0f) {
            for (int side = -1; side <= 1; side += 2) {
                const std::uint64_t childSeed = random.next();
                const float childThickness = random.unit() * 0.5f + 0.5f;
                carveBranchWorm(chunk, grid, childSeed, x, y, z, childThickness,
                                yaw + static_cast<float>(side) * 1.5707964f, pitch / 3.0f,
                                step, steps, open);
            }
            return;
        }
        if (random.below(4) == 0) continue;   // a gap: this ball is skipped
        // A worm moves one block per step, so it cannot come any closer than this.
        const float distance = std::sqrt((x - centerX) * (x - centerX)
                                         + (z - centerZ) * (z - centerZ));
        if (distance - static_cast<float>(steps - step) > thickness + BranchCave::ReachMargin) return;
        carveWormEllipsoid(chunk, grid, x, y, z, radius, radius * 0.85f, open);
    }
}

void carveBranchingCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                         std::uint32_t generatorVersion) {
    const std::uint64_t base = fieldSeed(seed, 190);
    const std::uint64_t regionSeed = fieldSeed(seed, 181);   // same busy / quiet map as the classic caves
    for (int sourceZ = chunk.z - ClassicCave::SourceRadius;
         sourceZ <= chunk.z + ClassicCave::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - ClassicCave::SourceRadius;
             sourceX <= chunk.x + ClassicCave::SourceRadius; ++sourceX) {
            const float busy = std::clamp(
                0.5f + 1.4f * perlin2(regionSeed,
                                      static_cast<float>(sourceX * ChunkSize + 8) / ClassicCave::RegionScale,
                                      static_cast<float>(sourceZ * ChunkSize + 8) / ClassicCave::RegionScale),
                0.0f, 1.0f);
            CaveRandom random(base, sourceX, sourceZ);
            const float chance = BranchCave::QuietChance
                + (BranchCave::BusyChance - BranchCave::QuietChance) * busy * busy;
            if (random.unit() >= chance) continue;

            // Mostly one cave, now and then two to four.
            const int caves = 1 + random.below(1 + random.below(1 + random.below(4)));
            for (int cave = 0; cave < caves; ++cave) {
                // Every value is drawn whatever happens next, so the stream never depends
                // on the terrain.
                const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
                const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
                float y = 20.0f + std::pow(random.unit(), 1.3f) * 105.0f;
                const bool wantsShallow = random.unit() < BranchCave::ShallowShare;
                const float shallowDepth = 3.0f + random.unit() * 12.0f;
                const float roomDraw = random.unit();
                const float roomSize = random.unit();
                const float roomFlat = random.unit();
                const int extraTunnels = random.below(4);

                bool open = false;
                if (wantsShallow) {
                    const Column start = sampleColumn(seed, static_cast<int>(std::floor(x)),
                                                      static_cast<int>(std::floor(z)),
                                                      generatorVersion);
                    if (start.height > SeaY + 4 && start.river <= 0.0f) {
                        y = std::max(static_cast<float>(start.height) - shallowDepth,
                                     static_cast<float>(CaveFloor + 12));
                        open = true;
                    }
                }

                int tunnels = 1;
                if (roomDraw < BranchCave::RoomChance) {
                    const float roomRadius = 2.5f + roomSize * 6.0f;
                    carveWormEllipsoid(chunk, grid, x + 1.0f, y, z, roomRadius,
                                       roomRadius * (0.4f + 0.5f * roomFlat), open);
                    tunnels += extraTunnels;
                }
                for (int tunnel = 0; tunnel < tunnels; ++tunnel) {
                    const float yaw = random.unit() * 6.2831853f;
                    const float pitch = (random.unit() - 0.5f) * 0.25f;
                    float width = random.unit() * 2.0f + random.unit();
                    if (random.unit() < 0.10f) width *= random.unit() * random.unit() * 3.0f + 1.0f;
                    const int steps = 85 + random.below(28);
                    const std::uint64_t wormSeed = random.next();
                    carveBranchWorm(chunk, grid, wormSeed, x, y, z, width, yaw, pitch, 0, steps, open);
                }
            }
        }
    }
}
'''

GATE_OLD = """    if (generatorVersion >= WorldSave::ClassicCaveGeneratorVersion) {   // CLASSIC_CAVES
        carveClassicCaves(chunk, seed, grid);
    }
"""
GATE_NEW = """    if (generatorVersion >= WorldSave::BranchingCaveGeneratorVersion) {   // BRANCHING_CAVES
        carveBranchingCaves(chunk, seed, grid, generatorVersion);
    } else if (generatorVersion >= WorldSave::ClassicCaveGeneratorVersion) {   // CLASSIC_CAVES
        carveClassicCaves(chunk, seed, grid);
    }
"""

TEST_OLD = """                passed &= expect(depthSample.get(x, surface, z) != Block::Air,
                                 "terrain generation preserves the surface above caves");"""
TEST_NEW = """                // BRANCHING_CAVES: a cave mouth is fine, a pit that leads nowhere is not.
                passed &= expect(depthSample.get(x, surface, z) != Block::Air
                                 || depthSample.get(x, surface - 1, z) == Block::Air,
                                 "terrain generation preserves the surface above caves");"""


def fail(message, restore=()):
    for path in restore:
        backup = Path(str(path) + SUFFIX)
        if backup.exists():
            shutil.copy2(backup, path)
    print("ERROR:", message)
    return 1


def patch_header(text):
    match = re.search(r"^([ \t]*)static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n",
                      text, re.M)
    if not match:
        return None, "GeneratorVersion line not found in WorldSave.hpp"
    current = match.group(2)
    if current == "BranchingCaveGeneratorVersion":
        return None, "already patched"
    number = re.search(r"static constexpr std::uint32_t %s = (\d+);" % current, text)
    if not number:
        return None, "the value of %s was not found (expected a plain number)" % current
    if "ClassicCaveGeneratorVersion" not in text:
        return None, "ClassicCaveGeneratorVersion is missing from WorldSave.hpp"
    indent = match.group(1)
    new_lines = (
        "%sstatic constexpr std::uint32_t BranchingCaveGeneratorVersion = %d;   // BRANCHING_CAVES\n"
        "%sstatic constexpr std::uint32_t GeneratorVersion = BranchingCaveGeneratorVersion;\n"
        % (indent, int(number.group(1)) + 1, indent))
    return text[:match.start()] + new_lines + text[match.end():], None


def patch_save(text, header_text):
    anchor = "&& generator != GeneratorVersion)"
    if text.count(anchor) != 1:
        return None, "version list anchor not found exactly once in WorldSave.cpp"
    declared = re.findall(r"static constexpr std::uint32_t (\w+GeneratorVersion) =", header_text)
    missing = [name for name in declared
               if name != "BranchingCaveGeneratorVersion"
               and ("generator != WorldSave::%s" % name) not in text]
    position = text.index(anchor)
    line_start = text.rfind("\n", 0, position) + 1
    indent = text[line_start:position]
    added = "".join("%s&& generator != WorldSave::%s\n" % (indent, name) for name in missing)
    return text[:line_start] + added + text[line_start:], missing


def patch_world(text):
    gate = re.compile(r"([ \t]*)if \(generatorVersion >= WorldSave::ClassicCaveGeneratorVersion\) \{[^\n]*\n"
                      r"[ \t]*carveClassicCaves\(chunk, seed, grid\);[ \t]*\n[ \t]*\}[ \t]*\n")
    if len(gate.findall(text)) != 1:
        return None, "the carveClassicCaves call was not found exactly once in generateChunkData"
    marker = "World::World(std::filesystem::path saveDirectory"
    if text.count(marker) != 1:
        return None, "World::World constructor not found exactly once"
    head = text[:text.index(marker)].rstrip()
    if not head.endswith("}"):
        return None, "the anonymous namespace does not end right before World::World"
    cut = len(head) - 1
    text = text[:cut] + CPP_BLOCK.rstrip("\n") + "\n\n" + text[cut:]
    return gate.sub(lambda m: GATE_NEW, text, count=1), None


def main():
    for path in (WORLD, HPP, SAVE):
        if not path.exists():
            return fail("%s not found: run from the project root" % path)
    world, header, save = WORLD.read_text(), HPP.read_text(), SAVE.read_text()
    if MARK in world and MARK in header:
        print("Already applied, nothing to do.")
        return 0
    if CPP_BLOCK.count("{") != CPP_BLOCK.count("}"):
        return fail("internal error: unbalanced braces in the new C++ block")

    new_header, error = patch_header(header)
    if error:
        return fail(error)
    new_save, missing = patch_save(save, new_header)
    if new_save is None:
        return fail(missing)
    new_world, error = patch_world(world)
    if error:
        return fail(error)
    changes = [(WORLD, new_world), (HPP, new_header), (SAVE, new_save)]
    if TEST.exists():
        test = TEST.read_text()
        if test.count(TEST_OLD) == 1:
            changes.append((TEST, test.replace(TEST_OLD, TEST_NEW)))
        elif "BRANCHING_CAVES" not in test:
            print("Note: the surface check in", TEST, "was not found; test left unchanged.")

    for path, _ in changes:
        backup = Path(str(path) + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    for path, text in changes:
        path.write_text(text)

    ok = ("carveBranchingCaves(chunk, seed, grid, generatorVersion)" in WORLD.read_text()
          and "World::World(std::filesystem::path" in WORLD.read_text()
          and "BranchingCaveGeneratorVersion" in HPP.read_text())
    if not ok:
        return fail("verification failed, backups restored", [p for p, _ in changes])
    print("Branching caves applied.")
    if missing:
        print("WorldSave.cpp now also accepts:", ", ".join(missing))
    print("New worlds use the new caves; saved worlds keep their old ones.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
