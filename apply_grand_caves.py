#!/usr/bin/env python3
"""GRAND_CAVES: huge caverns that you reach through a small winding entrance.

Run apply_caves_v2.py first. This adds generator version 13:
  * about 1 in 3 regions of 128x128 blocks holds a "grand cave": a huge irregular
    chamber (roughly 40-75 blocks wide, 18-45 tall) with rock pillars inside it
  * a tunnel leads to it from the surface: a small hole (about 4 blocks wide) that
    winds down and widens as it nears the chamber, entering it near floor level
  * never under oceans, never from rivers; the roof stays well below the ground
  * pure function of (seed, region): every chunk computes the same cave, so chunk
    borders match exactly and nothing needs to be stored

Existing worlds (generator version <= 12) are not touched. Create a new world, or
delete worlds/default, to see the grand caves.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp  (backups: .before_grand_caves)
Usage:   python3 apply_grand_caves.py     (project root; idempotent)
"""
import shutil
import sys
from pathlib import Path

MARK = "GRAND_CAVES"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


WORLD_CPP = find("World.cpp")
SAVE_HPP = find("WorldSave.hpp")
SAVE_CPP = find("WorldSave.cpp")

NEW_CODE = r'''// ----- grand caves (GRAND_CAVES) ---------------------------------------------
//
// A huge chamber deep under the ground, reached through a small winding tunnel that
// starts as a hole in the surface. Everything is derived from (seed, 128x128 region),
// so each chunk recomputes the same cave and only carves the part that touches it.
constexpr int GrandRegion = 128;
constexpr float GrandMaxLength = 108.0f;   // longest entrance tunnel (horizontal)

struct GrandCave {
    bool valid{false};
    float cx{0}, cy{0}, cz{0};      // chamber centre
    float rx{0}, ry{0}, rz{0};      // chamber radii
    float sx{0}, sy{0}, sz{0};      // tunnel start (a hole in the ground)
    float ex{0}, ey{0}, ez{0};      // tunnel end (inside the chamber, near its floor)
    float phase{0};                 // decorrelates the tunnel's windings between caves
};

GrandCave computeGrandCave(std::uint64_t seed, int regionX, int regionZ,
                           std::uint32_t generatorVersion) {
    GrandCave cave;
    const std::uint32_t h = seededHash(fieldSeed(seed, 150), regionX, 0, regionZ);
    if ((h & 0xffU) >= 85U) return cave;   // roughly one region in three
    const std::uint32_t g = seededHash(fieldSeed(seed, 151), regionX, 1, regionZ);

    const int centerX = regionX * GrandRegion + 36 + static_cast<int>((h >> 8U) % 56U);
    const int centerZ = regionZ * GrandRegion + 36 + static_cast<int>((h >> 14U) % 56U);
    if (std::abs(centerX - SpawnX) < 70 && std::abs(centerZ - SpawnZ) < 70) return cave;

    cave.cx = static_cast<float>(centerX);
    cave.cz = static_cast<float>(centerZ);
    cave.rx = 20.0f + static_cast<float>((h >> 20U) & 15U) * 1.1f;
    cave.rz = 20.0f + static_cast<float>((h >> 24U) & 15U) * 1.1f;
    cave.ry = 9.0f + static_cast<float>((h >> 28U) & 15U) * 0.9f;
    cave.phase = static_cast<float>(g >> 24U);
    const float length = 70.0f + static_cast<float>((g >> 10U) & 31U) * 1.2f;
    const int topDepth = 12 + static_cast<int>((g >> 15U) % 8U);

    // The roof must stay under the lowest ground above the chamber.
    int lowestGround = 1 << 20;
    for (int i = 0; i < 9; ++i) {
        const float angle = static_cast<float>(i) * 0.785398f;
        const float k = i == 8 ? 0.0f : 0.92f;
        const int px = static_cast<int>(std::lround(cave.cx + std::cos(angle) * cave.rx * k));
        const int pz = static_cast<int>(std::lround(cave.cz + std::sin(angle) * cave.rz * k));
        const Column column = sampleColumn(seed, px, pz, generatorVersion);
        if (column.height <= SeaY + 4) return cave;   // no giant caves under the sea
        lowestGround = std::min(lowestGround, column.height);
    }
    cave.cy = static_cast<float>(lowestGround - topDepth) - cave.ry;
    if (cave.cy - cave.ry < static_cast<float>(CaveFloor + 6)) return cave;

    // Entrance: try three directions, take the first that starts on dry land.
    const float baseAngle = static_cast<float>((g & 0x3ffU)) / 1024.0f * 6.2831853f;
    for (int attempt = 0; attempt < 3; ++attempt) {
        const float angle = baseAngle + static_cast<float>(attempt) * 2.0943951f;
        const int startX = static_cast<int>(std::lround(cave.cx + std::cos(angle) * length));
        const int startZ = static_cast<int>(std::lround(cave.cz + std::sin(angle) * length));
        if (std::abs(startX - SpawnX) < 14 && std::abs(startZ - SpawnZ) < 14) continue;
        const Column start = sampleColumn(seed, startX, startZ, generatorVersion);
        if (start.height <= SeaY + 3 || start.river > 0.0f) continue;
        cave.sx = static_cast<float>(startX);
        cave.sz = static_cast<float>(startZ);
        cave.sy = static_cast<float>(start.height) + 1.0f;
        cave.ex = cave.cx + std::cos(angle) * cave.rx * 0.45f;
        cave.ez = cave.cz + std::sin(angle) * cave.rz * 0.45f;
        cave.ey = cave.cy - cave.ry * 0.55f;
        cave.valid = true;
        return cave;
    }
    return cave;
}

// The same region is asked for by many chunks; remember the last few answers.
GrandCave grandCaveInRegion(std::uint64_t seed, int regionX, int regionZ,
                            std::uint32_t generatorVersion) {
    struct Entry {
        bool used{false};
        std::uint64_t seed{0};
        int regionX{0};
        int regionZ{0};
        GrandCave cave;
    };
    static thread_local std::array<Entry, 8> cache{};
    static thread_local std::size_t nextEntry = 0;
    for (const Entry& entry : cache) {
        if (entry.used && entry.seed == seed && entry.regionX == regionX
            && entry.regionZ == regionZ) {
            return entry.cave;
        }
    }
    Entry& entry = cache[nextEntry];
    nextEntry = (nextEntry + 1) % cache.size();
    entry.used = true;
    entry.seed = seed;
    entry.regionX = regionX;
    entry.regionZ = regionZ;
    entry.cave = computeGrandCave(seed, regionX, regionZ, generatorVersion);
    return entry.cave;
}

// Clears a ball of rock (never above the ground). `clearAbove` also removes anything
// standing on the ground over the ball: that is how the hole at the surface stays
// free of trees and plants.
void carveBall(Chunk& chunk, const ColumnGrid& grid, float x, float y, float z, float radius,
               bool clearAbove) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int fromX = std::max(0, static_cast<int>(std::floor(x - radius)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(x + radius)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(z - radius)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(z + radius)) - minZ);
    if (fromX > toX || fromZ > toZ) return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(y - radius)));
    const int toY = std::min(ChunkHeight - 1, static_cast<int>(std::ceil(y + radius)));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float dx = static_cast<float>(minX + localX) - x;
            const float dz = static_cast<float>(minZ + localZ) - z;
            const int ground = grid.at(localX, localZ).height;
            if (clearAbove && dx * dx + dz * dz <= (radius + 1.5f) * (radius + 1.5f)) {
                for (int yy = ground + 1; yy <= std::min(ChunkHeight - 1, ground + 14); ++yy) {
                    chunk.set(localX, yy, localZ, Block::Air);
                }
            }
            for (int yy = fromY; yy <= std::min(toY, ground); ++yy) {
                const float dy = static_cast<float>(yy) - y;
                if (dx * dx + dy * dy + dz * dz <= radius * radius) {
                    chunk.set(localX, yy, localZ, Block::Air);
                }
            }
        }
    }
}

void carveGrandChamber(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                       const GrandCave& cave) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const float margin = 1.3f;   // walls wobble outwards by up to ~25%
    const int fromX = std::max(0, static_cast<int>(std::floor(cave.cx - cave.rx * margin)) - minX);
    const int toX = std::min(ChunkSize - 1, static_cast<int>(std::ceil(cave.cx + cave.rx * margin)) - minX);
    const int fromZ = std::max(0, static_cast<int>(std::floor(cave.cz - cave.rz * margin)) - minZ);
    const int toZ = std::min(ChunkSize - 1, static_cast<int>(std::ceil(cave.cz + cave.rz * margin)) - minZ);
    if (fromX > toX || fromZ > toZ) return;
    const int fromY = std::max(CaveFloor, static_cast<int>(std::floor(cave.cy - cave.ry * margin)));
    const int toY = std::min(ChunkHeight - 1, static_cast<int>(std::ceil(cave.cy + cave.ry * margin)));

    const Perlin3Sampler wall(fieldSeed(seed, 152));
    for (int localZ = fromZ; localZ <= toZ; ++localZ) {
        for (int localX = fromX; localX <= toX; ++localX) {
            const float worldX = static_cast<float>(minX + localX);
            const float worldZ = static_cast<float>(minZ + localZ);
            const float dx = (worldX - cave.cx) / cave.rx;
            const float dz = (worldZ - cave.cz) / cave.rz;
            if (dx * dx + dz * dz > margin * margin) continue;
            // Columns of rock left standing between floor and ceiling.
            const bool pillar = perlin2(fieldSeed(seed, 153), worldX / 9.0f, worldZ / 9.0f) > 0.42f
                && dx * dx + dz * dz < 0.55f;
            const int ceiling = grid.at(localX, localZ).height - 6;   // never breach the ground
            for (int y = fromY; y <= std::min(toY, ceiling); ++y) {
                float dy = (static_cast<float>(y) - cave.cy) / cave.ry;
                if (dy < 0.0f) dy *= 1.25f;   // flatter floor than ceiling
                const float distance = std::sqrt(dx * dx + dy * dy + dz * dz);
                if (distance > margin) continue;
                const float bumps = wall.sample(worldX / 11.0f, static_cast<float>(y) / 8.0f,
                                                worldZ / 11.0f);
                if (distance >= 1.0f + 0.22f * bumps) continue;
                if (pillar && dy > -0.85f && dy < 0.9f) continue;
                chunk.set(localX, y, localZ, Block::Air);
            }
        }
    }
}

void carveGrandEntrance(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                        const GrandCave& cave) {
    const float spanX = cave.ex - cave.sx;
    const float spanZ = cave.ez - cave.sz;
    const float spanY = cave.ey - cave.sy;
    const float flat = std::sqrt(spanX * spanX + spanZ * spanZ);
    const float perpX = -spanZ / flat;
    const float perpZ = spanX / flat;
    const int steps = static_cast<int>(std::sqrt(flat * flat + spanY * spanY)) + 1;
    for (int i = 0; i <= steps; ++i) {
        const float t = static_cast<float>(i) / static_cast<float>(steps);
        const float sway = std::sin(t * 3.14159265f);
        const float side = perlin2(fieldSeed(seed, 154), t * 4.5f + cave.phase, cave.phase * 0.37f)
            * 9.0f * sway;
        const float bob = perlin2(fieldSeed(seed, 155), t * 6.0f + cave.phase, cave.phase * 0.53f)
            * 2.5f * sway;
        const float x = cave.sx + spanX * t + perpX * side;
        const float z = cave.sz + spanZ * t + perpZ * side;
        const float y = cave.sy + spanY * t + bob;
        // A narrow hole at the surface that widens towards the chamber.
        const float radius = 1.9f + 1.8f * t
            + 0.5f * perlin2(fieldSeed(seed, 156), t * 7.0f + cave.phase, 1.7f);
        carveBall(chunk, grid, x, y, z, radius, t < 0.08f);
    }
}

void carveGrandCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,
                     std::uint32_t generatorVersion) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    const int reach = static_cast<int>(GrandMaxLength) + 70;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            // Cheap rejection before the (cached) terrain lookups.
            const std::uint32_t h = seededHash(fieldSeed(seed, 150), regionX, 0, regionZ);
            if ((h & 0xffU) >= 85U) continue;
            const GrandCave cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
            if (!cave.valid) continue;
            carveGrandChamber(chunk, seed, grid, cave);
            carveGrandEntrance(chunk, seed, grid, cave);
        }
    }
}
'''


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit("ERROR: anchor for %s not found exactly once (found %d). "
                         "Nothing was changed." % (label, text.count(old)))
    return text.replace(old, new)


def main():
    for label, path in (("World.cpp", WORLD_CPP), ("WorldSave.hpp", SAVE_HPP),
                        ("WorldSave.cpp", SAVE_CPP)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1

    world = WORLD_CPP.read_text()
    save_hpp = SAVE_HPP.read_text()
    save_cpp = SAVE_CPP.read_text()
    if MARK in world and "GrandCaveGeneratorVersion" in save_hpp:
        print("Already applied, nothing to do.")
        return 0
    if "CAVE_V2" not in world or "CaveGeneratorVersion" not in save_hpp:
        print("ERROR: run apply_caves_v2.py first.")
        return 1

    world = replace_once(
        world,
        "}\n\n}\n\nWorld::World(std::filesystem::path saveDirectory",
        "}\n\n" + NEW_CODE + "\n}\n\nWorld::World(std::filesystem::path saveDirectory",
        "end of the cave code")
    world = replace_once(
        world,
        "    { profile::Timer timer(profile::Sinkholes); carveSinkholes(chunk, seed, grid, generatorVersion); }",
        "    if (generatorVersion >= WorldSave::GrandCaveGeneratorVersion) {   // GRAND_CAVES\n"
        "        carveGrandCaves(chunk, seed, grid, generatorVersion);\n"
        "    }\n"
        "    { profile::Timer timer(profile::Sinkholes); carveSinkholes(chunk, seed, grid, generatorVersion); }",
        "sinkhole call")
    save_hpp = replace_once(
        save_hpp,
        "    static constexpr std::uint32_t GeneratorVersion = CaveGeneratorVersion;",
        "    static constexpr std::uint32_t GrandCaveGeneratorVersion = 13;   // GRAND_CAVES\n"
        "    static constexpr std::uint32_t GeneratorVersion = GrandCaveGeneratorVersion;",
        "GeneratorVersion constant")
    save_cpp = replace_once(
        save_cpp,
        "                && generator != WorldSave::OceanGeneratorVersion   // CAVE_V2\n",
        "                && generator != WorldSave::OceanGeneratorVersion   // CAVE_V2\n"
        "                && generator != WorldSave::CaveGeneratorVersion   // GRAND_CAVES\n",
        "accepted generator versions")

    pairs = ((WORLD_CPP, world), (SAVE_HPP, save_hpp), (SAVE_CPP, save_cpp))
    backups = []
    for path, _ in pairs:
        backup = Path(str(path) + ".before_grand_caves")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
        backups.append(backup)
    for path, text in pairs:
        path.write_text(text)
    ok = (MARK in WORLD_CPP.read_text()
          and "carveGrandCaves(chunk, seed, grid, generatorVersion);" in WORLD_CPP.read_text()
          and "GrandCaveGeneratorVersion" in SAVE_HPP.read_text()
          and "CaveGeneratorVersion   // GRAND_CAVES" in SAVE_CPP.read_text())
    if not ok:
        for (path, _), backup in zip(pairs, backups):
            shutil.copy2(backup, path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Grand caves applied (generator version 13).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
