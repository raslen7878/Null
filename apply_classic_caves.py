#!/usr/bin/env python3
"""CLASSIC_CAVES: Minecraft's winding "worm" caves (generator version 16).

Minecraft still carves long winding caves on top of its noise caves. This adds them:
  * worm tunnels: 64-128 blocks long, wandering left/right/up/down, widening in the
    middle and narrowing at the ends (1.5 to 4.5 blocks, sometimes much wider), with a
    flat floor so you can walk along them
  * about one cave in four starts with a big round room (7-19 blocks wide) and may
    continue as several tunnels from it
  * busy and quiet regions: some areas (hundreds of blocks across) are full of these
    caves, others have almost none, like in Minecraft
  * they are carved before water and dripstone, so they get lakes and dripstone zones too
  * they cannot break the ground (3 blocks of roof stay) and stay 10 blocks under the sea
    and river floors; the existing sinkholes, entrances and grand caves give the openings
Every chunk re-simulates the worms of the 17x17 chunks around it and carves only what
touches itself, so chunk borders always match and nothing is stored.

Run after apply_dripstone_caves.py. New chunks only (generator version <= 15 untouched):
create a new world, or delete worlds/default.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_classic_caves)
Usage:   python3 apply_classic_caves.py [--dry-run | --revert]     (project root)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "CLASSIC_CAVES"
BACKUP_SUFFIX = ".before_classic_caves"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


NEW_CODE = r'''// ----- classic worm caves (CLASSIC_CAVES) ---------------------------------------
//
// Winding tunnels and round rooms, like the carver caves of Minecraft. Each chunk
// re-simulates the caves started in the 17 x 17 chunks around it (a worm never gets
// further than 128 blocks from its start) and carves only the part inside itself.
// The random numbers depend only on the seed and the start chunk, so every chunk sees
// exactly the same worms and the borders match.
namespace ClassicCave {
constexpr int SourceRadius = 8;         // chunks
constexpr float QuietChance = 0.05f;    // chance that a source chunk starts caves: quiet area
constexpr float BusyChance = 0.40f;     // ... and in a busy area
constexpr float RegionScale = 320.0f;   // size of busy / quiet areas, in blocks
constexpr int RoofMargin = 3;           // rock left above a cave under dry land
constexpr int SeabedMargin = 10;        // rock left under the sea and river floors
constexpr float FlatFloor = -0.7f;      // the lowest part of a tunnel is left solid
}

struct CaveRandom {
    std::uint64_t state;
    CaveRandom(std::uint64_t base, int chunkX, int chunkZ)
        : state(base ^ (static_cast<std::uint64_t>(static_cast<std::uint32_t>(chunkX))
                        * 0x9E3779B97F4A7C15ULL)
                     ^ (static_cast<std::uint64_t>(static_cast<std::uint32_t>(chunkZ))
                        * 0xC2B2AE3D27D4EB4FULL)) {
        next();
        next();
    }
    std::uint64_t next() {
        state += 0x9E3779B97F4A7C15ULL;
        std::uint64_t z = state;
        z = (z ^ (z >> 30U)) * 0xBF58476D1CE4E5B9ULL;
        z = (z ^ (z >> 27U)) * 0x94D049BB133111EBULL;
        return z ^ (z >> 31U);
    }
    float unit() { return static_cast<float>(next() >> 40U) / 16777216.0f; }   // [0, 1)
    int below(int count) { return static_cast<int>(unit() * static_cast<float>(count)); }
};

// An ellipsoid of air: `radius` across, `radiusY` tall, never through the ground.
void carveClassicEllipsoid(Chunk& chunk, const ColumnGrid& grid, float x, float y, float z,
                           float radius, float radiusY) {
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
            const int surface = grid.at(localX, localZ).height;
            const int limit = surface <= SeaY + 2 ? surface - ClassicCave::SeabedMargin
                                                  : surface - ClassicCave::RoofMargin;
            for (int yy = fromY; yy <= std::min(toY, limit); ++yy) {
                const float dy = (static_cast<float>(yy) + 0.5f - y) / radiusY;
                if (dy <= ClassicCave::FlatFloor) continue;
                if (horizontal + dy * dy < 1.0f) chunk.set(localX, yy, localZ, Block::Air);
            }
        }
    }
}

// One winding tunnel. The same random numbers are drawn in every chunk, whether or
// not the tunnel reaches it.
void carveClassicWorm(Chunk& chunk, const ColumnGrid& grid, CaveRandom& random,
                      float x, float y, float z, float width, float yaw, float pitch,
                      int steps) {
    const float centerX = static_cast<float>(chunk.x * ChunkSize + ChunkSize / 2);
    const float centerZ = static_cast<float>(chunk.z * ChunkSize + ChunkSize / 2);
    float yawChange = 0.0f;
    float pitchChange = 0.0f;
    const bool steep = random.below(6) == 0;
    for (int step = 0; step < steps; ++step) {
        const float radius = 1.5f + std::sin(3.14159265f * static_cast<float>(step)
                                             / static_cast<float>(steps)) * width;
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
        // Stay inside the rock: turn away from the bottom and from the high ground.
        if (y < 12.0f && pitch < 0.0f) pitch = -pitch * 0.5f;
        if (y > 140.0f && pitch > 0.0f) pitch = -pitch * 0.5f;

        const float reach = radius + 2.0f;
        if (std::abs(x - centerX) > ChunkSize / 2 + reach
            || std::abs(z - centerZ) > ChunkSize / 2 + reach) {
            continue;
        }
        carveClassicEllipsoid(chunk, grid, x, y, z, radius, radius * 0.85f);
    }
}

void carveClassicCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const std::uint64_t base = fieldSeed(seed, 180);
    const std::uint64_t regionSeed = fieldSeed(seed, 181);
    for (int sourceZ = chunk.z - ClassicCave::SourceRadius;
         sourceZ <= chunk.z + ClassicCave::SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - ClassicCave::SourceRadius;
             sourceX <= chunk.x + ClassicCave::SourceRadius; ++sourceX) {
            // Busy areas start many caves, quiet ones almost none.
            const float busy = std::clamp(
                0.5f + 1.4f * perlin2(regionSeed,
                                      static_cast<float>(sourceX * ChunkSize + 8) / ClassicCave::RegionScale,
                                      static_cast<float>(sourceZ * ChunkSize + 8) / ClassicCave::RegionScale),
                0.0f, 1.0f);
            CaveRandom random(base, sourceX, sourceZ);
            const float chance = ClassicCave::QuietChance
                + (ClassicCave::BusyChance - ClassicCave::QuietChance) * busy * busy;
            if (random.unit() >= chance) continue;

            const int caves = 1 + (random.unit() < 0.35f ? 1 : 0) + (random.unit() < 0.12f ? 1 : 0);
            for (int cave = 0; cave < caves; ++cave) {
                const float x = static_cast<float>(sourceX * ChunkSize) + random.unit() * ChunkSize;
                const float z = static_cast<float>(sourceZ * ChunkSize) + random.unit() * ChunkSize;
                const float y = 20.0f + std::pow(random.unit(), 1.3f) * 105.0f;
                int nodes = 1;
                if (random.unit() < 0.25f) {
                    // A big round room, then up to three tunnels leaving it.
                    const float roomRadius = 3.5f + random.unit() * 6.0f;
                    carveClassicEllipsoid(chunk, grid, x, y, z, roomRadius, roomRadius * 0.55f);
                    nodes += random.below(4);
                }
                for (int node = 0; node < nodes; ++node) {
                    const float yaw = random.unit() * 6.2831853f;
                    const float pitch = (random.unit() - 0.5f) * 0.25f;
                    float width = random.unit() * 2.0f + random.unit();
                    if (random.unit() < 0.10f) width *= random.unit() * random.unit() * 3.0f + 1.0f;
                    const int steps = 64 + random.below(64);
                    carveClassicWorm(chunk, grid, random, x, y, z, width, yaw, pitch, steps);
                }
            }
        }
    }
}
'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label):
        count = self.text.count(old)
        if count != 1:
            raise PatchError("%s: anchor '%s' found %d times (expected exactly 1)"
                             % (self.path.name, label, count))
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    args = parser.parse_args()

    world_path, hpp_path, cpp_path = find("World.cpp"), find("WorldSave.hpp"), find("WorldSave.cpp")
    for label, path in (("World.cpp", world_path), ("WorldSave.hpp", hpp_path),
                        ("WorldSave.cpp", cpp_path)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1
    targets = [world_path, hpp_path, cpp_path]

    if args.revert:
        count = 0
        for path in targets:
            backup = path.with_name(path.name + BACKUP_SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                print("restored %s" % path)
                count += 1
        print("%d file(s) restored." % count)
        return 0

    world, hpp, cpp = Patch(world_path), Patch(hpp_path), Patch(cpp_path)
    if MARK in world.text and "ClassicCaveGeneratorVersion" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "DRIPSTONE_CAVES" not in world.text or "DripstoneGeneratorVersion" not in hpp.text:
        print("ERROR: run apply_dripstone_caves.py first (and the scripts before it).")
        return 1

    try:
        world.replace("}\n\n}\n\nWorld::World(std::filesystem::path saveDirectory",
                      "}\n\n" + NEW_CODE + "\n}\n\nWorld::World(std::filesystem::path saveDirectory",
                      "end of the cave code")
        grand = ("    if (generatorVersion >= WorldSave::GrandCaveGeneratorVersion) {   // GRAND_CAVES\n"
                 "        carveGrandCaves(chunk, seed, grid, generatorVersion);\n    }")
        world.replace(grand,
                      grand + "\n"
                      "    if (generatorVersion >= WorldSave::ClassicCaveGeneratorVersion) {   // CLASSIC_CAVES\n"
                      "        carveClassicCaves(chunk, seed, grid);\n    }",
                      "grand caves call")
        hpp.replace("    static constexpr std::uint32_t GeneratorVersion = DripstoneGeneratorVersion;",
                    "    static constexpr std::uint32_t ClassicCaveGeneratorVersion = 16;   // CLASSIC_CAVES\n"
                    "    static constexpr std::uint32_t GeneratorVersion = ClassicCaveGeneratorVersion;",
                    "GeneratorVersion constant")
        cpp.replace("                && generator != WorldSave::AquiferGeneratorVersion   // DRIPSTONE_CAVES\n",
                    "                && generator != WorldSave::AquiferGeneratorVersion   // DRIPSTONE_CAVES\n"
                    "                && generator != WorldSave::DripstoneGeneratorVersion   // CLASSIC_CAVES\n",
                    "accepted generator versions")
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (world, hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in world_path.read_text() and "ClassicCaveGeneratorVersion" in hpp_path.read_text()
          and "DripstoneGeneratorVersion   // CLASSIC_CAVES" in cpp_path.read_text())
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Classic caves applied (generator version 16).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
