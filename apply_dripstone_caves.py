#!/usr/bin/env python3
"""DRIPSTONE_CAVES: a dripstone cave biome (generator version 15).

Run first: apply_caves_v2.py, apply_grand_caves.py, apply_aquifers.py and
apply_dripstone_blocks.py. This adds, for new chunks only:
  * dripstone zones: huge irregular regions (about a quarter of the world, hundreds of
    blocks across) underground, at least 12 blocks below the surface
  * inside a zone the floor and ceiling of caves turn into patches of Dripstone block
    (denser towards the middle of the zone, fading out at its edge)
  * stalagmites (1-4 blocks, from the floor) and stalactites (1-5 blocks, from the
    ceiling) grow on the dripstone: the free end is a tip, the rest is the body
  * extra copper ore veins in the rock of the zone
  * works in every cave: tunnels, rooms, halls, the grand caves, the flooded ones
Only the blocks of the same column are looked at, so chunk borders always match.

Existing worlds (generator version <= 14) are not touched. Create a new world, or
delete worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_dripstone_caves)
Usage:   python3 apply_dripstone_caves.py [--dry-run | --revert]   (project root)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_CAVES"
BACKUP_SUFFIX = ".before_dripstone_caves"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


NEW_CODE = r'''// ----- dripstone caves (DRIPSTONE_CAVES) ----------------------------------------
//
// Big underground zones where cave floors and ceilings are covered with patches of
// dripstone, from which stalagmites and stalactites grow. Every decision uses only the
// column's own blocks (the block above and below), so chunk borders always agree.
namespace DripstoneCave {
constexpr float ZoneScale = 180.0f;       // size of a zone, in blocks
constexpr float ZoneThreshold = 0.22f;    // zone where the 2D noise is above this
constexpr float ZoneRamp = 0.20f;         // full strength this far above the threshold
constexpr int MinDepth = 12;              // never closer than this to the surface
constexpr float CopperLimit = 0.60f;      // extra copper where the vein noise exceeds this
}

void carveDripstoneCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;

    // Zone strength per column: negative = outside every zone.
    std::array<float, ChunkSize * ChunkSize> strength{};
    bool anyZone = false;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone = perlin2(fieldSeed(seed, 170),
                                       static_cast<float>(minX + localX) / DripstoneCave::ZoneScale,
                                       static_cast<float>(minZ + localZ) / DripstoneCave::ZoneScale);
            float& value = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone > DripstoneCave::ZoneThreshold) {
                value = std::clamp((zone - DripstoneCave::ZoneThreshold) / DripstoneCave::ZoneRamp,
                                   0.0f, 1.0f);
                anyZone = true;
            } else {
                value = -1.0f;
            }
        }
    }
    if (!anyZone) return;

    const Perlin3Sampler patches(fieldSeed(seed, 171));
    const Perlin3Sampler copperVeins(fieldSeed(seed, 173));
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const float zone = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];
            if (zone < 0.0f) continue;
            const int worldX = minX + localX;
            const int worldZ = minZ + localZ;
            const int top = std::min(grid.at(localX, localZ).height - DripstoneCave::MinDepth,
                                     ChunkHeight - 3);

            // 1. Dripstone on floors and ceilings (a block next to air above or below),
            //    and extra copper in the rock that stays solid.
            for (int y = CaveFloor + 2; y <= top; ++y) {
                const Block block = chunk.get(localX, y, localZ);
                if (block != Block::Stone && block != Block::Deepslate) continue;
                const bool exposed = chunk.get(localX, y + 1, localZ) == Block::Air
                    || chunk.get(localX, y - 1, localZ) == Block::Air;
                if (exposed) {
                    const float patch = patches.sample(static_cast<float>(worldX) / 6.0f,
                                                       static_cast<float>(y) / 4.0f,
                                                       static_cast<float>(worldZ) / 6.0f);
                    if (patch > 0.35f - 0.55f * zone) {
                        chunk.set(localX, y, localZ, Block::DripstoneBlock);
                    }
                } else if (copperVeins.sample(static_cast<float>(worldX) / 7.0f,
                                              static_cast<float>(y) / 7.0f,
                                              static_cast<float>(worldZ) / 7.0f)
                           > DripstoneCave::CopperLimit) {
                    chunk.set(localX, y, localZ, block == Block::Deepslate
                                                     ? Block::DeepslateCopperOre : Block::CopperOre);
                }
            }

            // 2. Stalagmites on dripstone floors and stalactites under dripstone ceilings.
            for (int y = CaveFloor + 2; y <= top; ++y) {
                if (chunk.get(localX, y, localZ) != Block::DripstoneBlock) continue;
                const std::uint32_t h = seededHash(fieldSeed(seed, 172), worldX, y, worldZ);
                const float roll = static_cast<float>(h & 0xffffU) / 65536.0f;
                const int lengthRoll = static_cast<int>((h >> 16U) % 100U);
                const float chance = 0.14f + 0.10f * zone;

                if (chunk.get(localX, y + 1, localZ) == Block::Air && roll < chance) {
                    // Stalagmite: 1-4 blocks, mostly short.
                    const int wanted = lengthRoll < 45 ? 1 : lengthRoll < 75 ? 2
                                       : lengthRoll < 92 ? 3 : 4;
                    int length = 0;
                    while (length < wanted && y + 1 + length < ChunkHeight - 1
                           && chunk.get(localX, y + 1 + length, localZ) == Block::Air) {
                        ++length;
                    }
                    for (int k = 0; k < length; ++k) {
                        chunk.set(localX, y + 1 + k, localZ,
                                  k == length - 1 ? Block::PointedDripstoneUpTip
                                                  : Block::PointedDripstoneUpFrustum);
                    }
                } else if (chunk.get(localX, y - 1, localZ) == Block::Air
                           && roll > 1.0f - (chance + 0.04f)) {
                    // Stalactite: 1-5 blocks hanging from the ceiling.
                    const int wanted = lengthRoll < 35 ? 1 : lengthRoll < 62 ? 2
                                       : lengthRoll < 82 ? 3 : lengthRoll < 94 ? 4 : 5;
                    int length = 0;
                    while (length < wanted && y - 1 - length > CaveFloor
                           && chunk.get(localX, y - 1 - length, localZ) == Block::Air) {
                        ++length;
                    }
                    for (int k = 0; k < length; ++k) {
                        chunk.set(localX, y - 1 - k, localZ,
                                  k == length - 1 ? Block::PointedDripstoneDownTip
                                                  : Block::PointedDripstoneDownFrustum);
                    }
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
    chunk_path = find("Chunk.hpp")
    for label, path in (("World.cpp", world_path), ("WorldSave.hpp", hpp_path),
                        ("WorldSave.cpp", cpp_path), ("Chunk.hpp", chunk_path)):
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

    world = Patch(world_path)
    hpp = Patch(hpp_path)
    cpp = Patch(cpp_path)
    if MARK in world.text and "DripstoneGeneratorVersion" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "AQUIFERS" not in world.text or "AquiferGeneratorVersion" not in hpp.text:
        print("ERROR: run apply_caves_v2.py, apply_grand_caves.py and apply_aquifers.py first.")
        return 1
    if "DripstoneBlock" not in chunk_path.read_text(encoding="utf-8"):
        print("ERROR: run apply_dripstone_blocks.py first (the blocks do not exist yet).")
        return 1

    try:
        world.replace("}\n\n}\n\nWorld::World(std::filesystem::path saveDirectory",
                      "}\n\n" + NEW_CODE + "\n}\n\nWorld::World(std::filesystem::path saveDirectory",
                      "end of the cave code")
        aquifer_call = ("    if (generatorVersion >= WorldSave::AquiferGeneratorVersion) {   // AQUIFERS\n"
                        "        carveAquifers(chunk, seed, grid);\n    }")
        world.replace(aquifer_call,
                      aquifer_call + "\n"
                      "    if (generatorVersion >= WorldSave::DripstoneGeneratorVersion) {   // DRIPSTONE_CAVES\n"
                      "        carveDripstoneCaves(chunk, seed, grid);\n    }",
                      "aquifer call")
        hpp.replace("    static constexpr std::uint32_t GeneratorVersion = AquiferGeneratorVersion;",
                    "    static constexpr std::uint32_t DripstoneGeneratorVersion = 15;   // DRIPSTONE_CAVES\n"
                    "    static constexpr std::uint32_t GeneratorVersion = DripstoneGeneratorVersion;",
                    "GeneratorVersion constant")
        cpp.replace("                && generator != WorldSave::GrandCaveGeneratorVersion   // AQUIFERS\n",
                    "                && generator != WorldSave::GrandCaveGeneratorVersion   // AQUIFERS\n"
                    "                && generator != WorldSave::AquiferGeneratorVersion   // DRIPSTONE_CAVES\n",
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
    ok = (MARK in world_path.read_text() and "DripstoneGeneratorVersion" in hpp_path.read_text()
          and "AquiferGeneratorVersion   // DRIPSTONE_CAVES" in cpp_path.read_text())
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Dripstone caves applied (generator version 15).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
