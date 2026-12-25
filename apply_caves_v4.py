#!/usr/bin/env python3
"""CANYONS: rare, long, tall and narrow cracks in the ground (generator version +1).

Run it AFTER apply_caves_v3.py (branching caves). For NEW worlds only; saved worlds keep
the terrain they were made with.
  * Adds a canyon carver: a worm that walks almost straight, carving tall narrow
    ellipsoids (3x higher than wide), with rough walls (the width changes every few
    layers), a flat floor and thin ends. About 1 source chunk in 80 starts one; they are
    ~100 blocks long and open to the sky on dry land (never under a tree, in the sea or a
    river, or within 24 blocks of the spawn point).
  * Adds WorldSave::CanyonGeneratorVersion and makes it the current version.
  * WorldSave.cpp: every generator version declared in WorldSave.hpp stays accepted.

Usage: python3 tools/apply_caves_v4.py   (project root)
Idempotent. Makes <file>.before_canyons first, restores them if a check fails.
"""
import re
import shutil
import sys
from pathlib import Path

WORLD = Path("src/World.cpp")
HPP = Path("src/WorldSave.hpp")
SAVE = Path("src/WorldSave.cpp")
SUFFIX = ".before_canyons"
MARK = "CANYONS"

CPP_BLOCK = r'''// ----- canyons (CANYONS) --------------------------------------------------------
//
// Rare, long, narrow and very tall cracks in the ground, written from what the canyon
// carver of Minecraft does (the idea, not its code):
//  * a canyon is a worm that walks almost straight and hardly climbs or dives;
//  * every step carves a tall, narrow ellipsoid: three times taller than wide, and the
//    ball is cut again so that it is ~2.4 times higher than that, which makes a crack;
//  * the walls are rough because the width is multiplied by a random factor that is
//    fixed for every few layers of height, so the wall steps in and out as it rises;
//  * the floor is cut flat, the ends are thin (half sine), the middle is the widest;
//  * under dry land the crack opens to the sky unless something stands on the ground
//    there (a tree); under the sea and rivers it never gets closer than the seabed margin.
// Only a function of (seed, position), like the other cave carvers: borders match.
namespace Canyon {
constexpr float Chance = 0.012f;                         // per source chunk (Minecraft: 1%)
constexpr int SourceRadius = ClassicCave::SourceRadius;  // chunks
constexpr float VerticalScale = 3.0f;
constexpr float HeightFactor = 2.4494898f;               // sqrt(6): the ball is cut at 1/6 of dy^2
constexpr float FlatFloor = -0.7f;
constexpr int StepsMin = 90;                             // + below(30): at most 119, plus the
constexpr int StepsSpread = 30;                          // widest ball (~6.5), is below 8 chunks
constexpr float ReachMargin = 16.0f;
constexpr int SpawnSafeRadius = 24;
}

using CanyonWalls = std::array<float, ChunkHeight>;

void carveCanyonBall(Chunk& chunk, const ColumnGrid& grid, const CanyonWalls& walls,
                     float x, float y, float z, float radius) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ) return;
    const float radiusY = radius * Canyon::VerticalScale;
    const float reachY = radiusY * Canyon::HeightFactor;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - reachY)));
    const int toY = std::min(ChunkHeight - 2, static_cast<int>(std::ceil(y + reachY)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = (static_cast<float>(minX + localX) + 0.5f - x) / radius;
            const float dz = (static_cast<float>(minZ + localZ) + 0.5f - z) / radius;
            const float horizontal = dx * dx + dz * dz;
            if (horizontal >= 1.0f) continue;   // the wall factor is never below 1
            const Column& column = grid.at(localX, localZ);
            const int surface = column.height;
            const bool land = surface > SeaY + 2 && column.river <= 0.0f;
            int limit = surface > SeaY + 2 ? surface - ClassicCave::RoofMargin
                                           : surface - ClassicCave::SeabedMargin;
            bool mouth = false;
            if (land
                && !(std::abs(minX + localX - SpawnX) < Canyon::SpawnSafeRadius
                     && std::abs(minZ + localZ - SpawnZ) < Canyon::SpawnSafeRadius)) {
                mouth = true;
                for (int k = 1; k <= BranchCave::MouthClearance; ++k) {
                    const Block above = chunk.get(localX, surface + k, localZ);
                    if (above != Block::Air && !isPlantBlock(above)) mouth = false;
                }
            }
            if (mouth) limit = surface;
            const auto inside = [&](int yy) {
                const float dy = (static_cast<float>(yy) + 0.5f - y) / radiusY;
                return dy > Canyon::FlatFloor
                    && horizontal * walls[static_cast<std::size_t>(yy)] + dy * dy / 6.0f < 1.0f;
            };
            for (int yy = fromY; yy <= std::min(toY, limit); ++yy) {
                if (!inside(yy)) continue;
                // The top layer opens only together with the layer under it: no pits.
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

void carveCanyonWorm(Chunk& chunk, const ColumnGrid& grid, std::uint64_t wormSeed,
                     float x, float y, float z, float thickness, float yaw, float pitch,
                     int steps) {
    CaveRandom random(wormSeed, 0, 0);
    // The rough wall: a factor in [1, 2) per layer, kept for a few layers at a time.
    CanyonWalls walls{};
    float factor = 1.0f;
    for (int layer = 0; layer < ChunkHeight; ++layer) {
        if (layer == 0 || random.below(3) == 0) {
            const float u = random.unit();
            factor = 1.0f + u * u;
        }
        walls[static_cast<std::size_t>(layer)] = factor;
    }
    const float centerX = static_cast<float>(chunk.x * ChunkSize + ChunkSize / 2);
    const float centerZ = static_cast<float>(chunk.z * ChunkSize + ChunkSize / 2);
    float yawChange = 0.0f;
    float pitchChange = 0.0f;
    for (int step = 0; step < steps; ++step) {
        const float radius = 1.5f + std::sin(3.14159265f * static_cast<float>(step)
                                             / static_cast<float>(steps)) * thickness;
        const float cosPitch = std::cos(pitch);
        x += std::cos(yaw) * cosPitch;
        y += std::sin(pitch);
        z += std::sin(yaw) * cosPitch;
        pitch *= 0.7f;
        pitch += pitchChange * 0.05f;
        yaw += yawChange * 0.1f;
        pitchChange *= 0.8f;
        yawChange *= 0.5f;
        pitchChange += (random.unit() - random.unit()) * random.unit() * 2.0f;
        yawChange += (random.unit() - random.unit()) * random.unit() * 4.0f;
        const float distance = std::sqrt((x - centerX) * (x - centerX)
                                         + (z - centerZ) * (z - centerZ));
        if (distance - static_cast<float>(steps - step) > thickness + Canyon::ReachMargin) return;
        carveCanyonBall(chunk, grid, walls, x, y, z, radius);
    }
}

void carveCanyons(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                  std::uint32_t generatorVersion) {
    const std::uint64_t base = fieldSeed(seed, 191);
    for (int sourceZ = chunk.z - Canyon::SourceRadius;
         sourceZ <= chunk.z + Canyon::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - Canyon::SourceRadius;
             sourceX <= chunk.x + Canyon::SourceRadius; ++sourceX) {
            CaveRandom random(base, sourceX, sourceZ);
            if (random.unit() >= Canyon::Chance) continue;
            const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
            const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
            const float depthDraw = random.unit();
            const float yaw = random.unit() * 6.2831853f;
            const float pitch = (random.unit() - 0.5f) * 0.1f;
            const float thickness = 0.8f + (random.unit() + random.unit()) * 0.5f * 4.2f;
            const int steps = Canyon::StepsMin + random.below(Canyon::StepsSpread);
            const std::uint64_t wormSeed = random.next();
            // Start 12 to 34 blocks under the ground, so the crack reaches the sky where
            // the ground is not much higher than at the start.
            const Column start = sampleColumn(seed, static_cast<int>(std::floor(x)),
                                              static_cast<int>(std::floor(z)), generatorVersion);
            const float y = std::clamp(static_cast<float>(start.height) - 12.0f - depthDraw * 22.0f,
                                       28.0f, static_cast<float>(ChunkHeight - 30));
            carveCanyonWorm(chunk, grid, wormSeed, x, y, z, thickness, yaw, pitch, steps);
        }
    }
}
'''

GATE = re.compile(r"([ \t]*)\} else if \(generatorVersion >= WorldSave::ClassicCaveGeneratorVersion\) \{[^\n]*\n"
                  r"[ \t]*carveClassicCaves\(chunk, seed, grid\);[ \t]*\n[ \t]*\}[ \t]*\n")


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
    if "BranchingCaveGeneratorVersion" not in text:
        return None, "BranchingCaveGeneratorVersion is missing: run apply_caves_v3.py first"
    number = re.search(r"static constexpr std::uint32_t %s = (\d+);" % current, text)
    if not number:
        return None, "the value of %s was not found (expected a plain number)" % current
    indent = match.group(1)
    new_lines = (
        "%sstatic constexpr std::uint32_t CanyonGeneratorVersion = %d;   // CANYONS\n"
        "%sstatic constexpr std::uint32_t GeneratorVersion = CanyonGeneratorVersion;\n"
        % (indent, int(number.group(1)) + 1, indent))
    return text[:match.start()] + new_lines + text[match.end():], None


def patch_save(text, header_text):
    anchor = "&& generator != GeneratorVersion)"
    if text.count(anchor) != 1:
        return None, "version list anchor not found exactly once in WorldSave.cpp"
    declared = re.findall(r"static constexpr std::uint32_t (\w+GeneratorVersion) =", header_text)
    missing = [name for name in declared
               if name != "CanyonGeneratorVersion"
               and ("generator != WorldSave::%s" % name) not in text]
    position = text.index(anchor)
    line_start = text.rfind("\n", 0, position) + 1
    indent = text[line_start:position]
    added = "".join("%s&& generator != WorldSave::%s\n" % (indent, name) for name in missing)
    return text[:line_start] + added + text[line_start:], missing


def patch_world(text):
    if "carveBranchingCaves(chunk, seed, grid, generatorVersion)" not in text:
        return None, "the branching caves are missing: run apply_caves_v3.py first"
    if len(GATE.findall(text)) != 1:
        return None, "the branching / classic cave gate was not found exactly once in generateChunkData"
    marker = "World::World(std::filesystem::path saveDirectory"
    if text.count(marker) != 1:
        return None, "World::World constructor not found exactly once"
    head = text[:text.index(marker)].rstrip()
    if not head.endswith("}"):
        return None, "the anonymous namespace does not end right before World::World"
    cut = len(head) - 1
    text = text[:cut] + CPP_BLOCK.rstrip("\n") + "\n\n" + text[cut:]

    def add_canyons(match):
        indent = match.group(1)
        return (match.group(0)
                + indent + "if (generatorVersion >= WorldSave::CanyonGeneratorVersion) {   // CANYONS\n"
                + indent + "    carveCanyons(chunk, seed, grid, generatorVersion);\n"
                + indent + "}\n")
    return GATE.sub(add_canyons, text, count=1), None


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
    for path, _ in changes:
        backup = Path(str(path) + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
    for path, text in changes:
        path.write_text(text)
    ok = ("carveCanyons(chunk, seed, grid, generatorVersion);" in WORLD.read_text()
          and "void carveCanyons(" in WORLD.read_text()
          and "World::World(std::filesystem::path" in WORLD.read_text()
          and "CanyonGeneratorVersion" in HPP.read_text())
    if not ok:
        return fail("verification failed, backups restored", [p for p, _ in changes])
    print("Canyons applied.")
    if missing:
        print("WorldSave.cpp now also accepts:", ", ".join(missing))
    print("New worlds get canyons; saved worlds keep their old terrain.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
