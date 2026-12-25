#!/usr/bin/env python3
"""apply_large_dripstone_v2.py - large dripstone columns at their real size (generator version 26).

    python3 apply_large_dripstone_v2.py --dry-run     (checks every patch, writes nothing)
    python3 apply_large_dripstone_v2.py               (patches)
    python3 apply_large_dripstone_v2.py --revert

Run after apply_dripstone_clusters.py (it reuses its helpers and its zones).

For NEW chunks only (generator version >= 26) the old large dripstone, which had to fit
inside one chunk (radius 2-6, lean up to 3), is replaced by columns that cross chunk
borders, written from what the large-dripstone feature of Minecraft does (the idea, not
its code):

  * SITES: 10-48 per chunk, inside a dripstone zone. A site has a position and a height
    to look from, a stalactite and a stalagmite, each with its own height scale
    (0.4-2.0) and bluntness (0.3-0.9 / 0.4-1.0), and a "wind" that makes thick, blunt
    columns lean (speed 0-0.3 blocks per block of height, up to 16 minus the radius).
  * Every column of the footprint looks 30 blocks up and down from the site's height for
    the floor and the ceiling of the cave (at least 4 blocks apart). The radius is random
    between 3 and a third of that gap (at most 16), so low caves get thin columns.
  * The height at a distance from the axis follows the same profile as Minecraft (thick
    root, thin needle in the middle: a sharp one ends in a point, a blunt one flat); a
    fifth of the cells are shortened by up to 20%. Both columns are built from the same
    radius and grow from the floor and the ceiling of every column they cover, so they
    follow an uneven floor and meet in the middle when the cave is low.
  * Only air and water are filled; a column stops where it reaches the far wall.

Chunk borders: a site only comes from (seed, source chunk, number); a column of the
footprint only looks at its own blocks and at hashes of its position, so every chunk builds
the part that lies inside itself and the borders match.

Existing worlds (generator version <= 25) are not touched. Create a new world, or delete
worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_large_dripstone_v2)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "LARGE_DRIPSTONE_V2"
BACKUP_SUFFIX = ".before_large_dripstone_v2"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


NEW_CODE = r'''// ----- large dripstone, version 2 (LARGE_DRIPSTONE_V2) ---------------------------
//
// The big columns of the dripstone caves at their real size, written from what the
// large-dripstone feature of Minecraft does (the idea, not its code):
//  * a site has a position and a height to look from, a stalactite and a stalagmite (each with
//    its own height scale and bluntness) and a wind that makes thick, blunt columns lean;
//  * every column of the footprint looks 30 blocks up and down from the height of the site
//    for the floor and the ceiling of the cave (at least 4 blocks apart); the radius is random
//    between 3 and a third of that gap (at most 16);
//  * the height at a distance from the axis follows the profile of Minecraft: a thick root
//    and a thin needle in the middle (a sharp column ends in a point, a blunt one flat); a
//    fifth of the cells are shortened by up to 20%;
//  * both columns grow from the floor and the ceiling of every column they cover, so they
//    follow an uneven floor and meet in the middle when the cave is low; only air and water
//    are filled and a column stops where it reaches the far wall.
// A site only comes from (seed, source chunk, number); a column of its footprint only looks at
// its own blocks and at hashes of its position, so every chunk builds the part of every site
// that lies inside itself and the borders match.
namespace LargeDripstone2 {
constexpr int SourceRadius = 1;            // chunks: radius + lean never goes beyond 16 blocks
constexpr int Reach = 16;
constexpr int BaseAttempts = 10;           // sites per chunk: 10 to 48
constexpr int ExtraAttempts = 38;
constexpr int SearchRange = 30;            // blocks up and down to the floor and the ceiling
constexpr int MinGap = 4;
constexpr int MinRadius = 3;
constexpr int MaxRadius = 16;
constexpr float RadiusToGap = 0.33f;
constexpr float MinScale = 0.4f;
constexpr float MaxScale = 2.0f;
constexpr float StalactiteMinBluntness = 0.3f;
constexpr float StalactiteMaxBluntness = 0.9f;
constexpr float StalagmiteMinBluntness = 0.4f;
constexpr float StalagmiteMaxBluntness = 1.0f;
constexpr float MaxWindSpeed = 0.3f;
constexpr int MinRadiusForWind = 4;
constexpr float MinBluntnessForWind = 0.6f;
constexpr float ShortenedShare = 0.2f;     // of the cells, shortened by 0 to 20%
constexpr float MinZone = 0.25f;           // zone strength (0..1) needed at the site
}

namespace large_dripstone2_detail {
struct Site {
    int centerX;
    int centerZ;
    int y;
    float radiusUnit;
    float scale[2];        // [0] stalactite, [1] stalagmite
    float bluntness[2];
    float windX;
    float windZ;
    std::uint64_t key;
};

// Height of a column of the given radius at `distance` from its axis. Zero at the root radius,
// very tall in the middle; below `bluntness` the profile is cut flat.
int hornHeight(float distance, int radius, float scale, float bluntness) {
    const double d = std::max(static_cast<double>(distance), static_cast<double>(bluntness));
    const double r = d / static_cast<double>(radius) * 0.384;
    const double h = scale * (0.75 * std::pow(r, 4.0 / 3.0) - std::pow(r, 2.0 / 3.0)
                              - std::log(r) / 3.0);
    if (h <= 0.0) return 0;
    return static_cast<int>(h / 0.384 * static_cast<double>(radius));
}

int windOffset(float speed, int heightAboveSite, int limit) {
    return std::clamp(static_cast<int>(std::floor(speed * static_cast<float>(heightAboveSite))),
                      -limit, limit);
}

void placeLargeColumn(Chunk& chunk, const Site& site, int localX, int localZ, int top) {
    using namespace LargeDripstone2;
    using dripstone_cluster_detail::betweenInclusive;
    using dripstone_cluster_detail::emptyOrWater;
    using dripstone_cluster_detail::unitAt;
    const int y0 = site.y;
    if (y0 < CaveFloor + 2 || y0 > top || !emptyOrWater(chunk.get(localX, y0, localZ))) return;

    int ceilingY = -1;
    for (int y = y0 + 1; y <= y0 + SearchRange && y <= top; ++y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            ceilingY = y;
            break;
        }
    }
    if (ceilingY < 0) return;
    int floorY = -1;
    for (int y = y0 - 1; y >= y0 - SearchRange && y >= CaveFloor; --y) {
        if (!emptyOrWater(chunk.get(localX, y, localZ))) {
            floorY = y;
            break;
        }
    }
    if (floorY < 0) return;
    const int gap = ceilingY - floorY - 1;
    if (gap < MinGap) return;

    const int maxRadius = std::clamp(static_cast<int>(static_cast<float>(gap) * RadiusToGap),
                                     MinRadius, MaxRadius);
    const int radius = betweenInclusive(site.radiusUnit, MinRadius, maxRadius);
    const bool leaning = radius >= MinRadiusForWind
        && site.bluntness[0] >= MinBluntnessForWind && site.bluntness[1] >= MinBluntnessForWind;
    const int limit = 16 - radius;
    const int worldX = chunk.x * ChunkSize + localX;
    const int worldZ = chunk.z * ChunkSize + localZ;

    // k = 0: the stalactite, from the ceiling down; k = 1: the stalagmite, from the floor up.
    for (int k = 0; k < 2; ++k) {
        const bool up = k == 1;
        const int startY = up ? floorY + 1 : ceilingY - 1;
        const int step = up ? 1 : -1;
        int cachedDx = 0;
        int cachedDz = 0;
        int cachedHeight = -1;
        for (int rel = 0; ; ++rel) {
            const int y = startY + step * rel;
            if (y <= floorY || y >= ceilingY) break;   // the far wall
            const int dx = worldX - site.centerX - (leaning ? windOffset(site.windX, y0 - y, limit) : 0);
            const int dz = worldZ - site.centerZ - (leaning ? windOffset(site.windZ, y0 - y, limit) : 0);
            if (dx * dx + dz * dz > radius * radius) break;
            if (cachedHeight < 0 || dx != cachedDx || dz != cachedDz) {
                cachedDx = dx;
                cachedDz = dz;
                cachedHeight = hornHeight(std::sqrt(static_cast<float>(dx * dx + dz * dz)), radius,
                                          site.scale[k], site.bluntness[k]);
                if (unitAt(site.key, dx, 31 + k, dz) < ShortenedShare) {
                    cachedHeight = static_cast<int>(static_cast<float>(cachedHeight)
                                                    * (0.8f + 0.2f * unitAt(site.key, dx, 33 + k, dz)));
                }
            }
            if (rel >= cachedHeight) break;
            if (!emptyOrWater(chunk.get(localX, y, localZ))) break;
            chunk.set(localX, y, localZ, Block::DripstoneBlock);
        }
    }
}
}  // namespace large_dripstone2_detail

void carveLargeDripstoneV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    using namespace LargeDripstone2;
    using namespace large_dripstone2_detail;
    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves
    const int minX = chunk.x * ChunkSize;
    const int minZ = chunk.z * ChunkSize;
    for (int sourceZ = chunk.z - SourceRadius; sourceZ <= chunk.z + SourceRadius; ++sourceZ) {
        for (int sourceX = chunk.x - SourceRadius; sourceX <= chunk.x + SourceRadius; ++sourceX) {
            CaveRandom random(fieldSeed(seed, 200), sourceX, sourceZ);
            const int attempts = BaseAttempts + random.below(ExtraAttempts + 1);
            for (int attempt = 0; attempt < attempts; ++attempt) {
                // The same numbers in the same order for every chunk, whatever happens next.
                Site site{};
                site.centerX = sourceX * ChunkSize + random.below(ChunkSize);
                site.centerZ = sourceZ * ChunkSize + random.below(ChunkSize);
                site.y = DripstoneCluster::LowestY
                    + random.below(DripstoneCluster::HighestY - DripstoneCluster::LowestY + 1);
                site.radiusUnit = random.unit();
                for (float& scale : site.scale) scale = MinScale + (MaxScale - MinScale) * random.unit();
                site.bluntness[0] = StalactiteMinBluntness
                    + (StalactiteMaxBluntness - StalactiteMinBluntness) * random.unit();
                site.bluntness[1] = StalagmiteMinBluntness
                    + (StalagmiteMaxBluntness - StalagmiteMinBluntness) * random.unit();
                const float windSpeed = random.unit() * MaxWindSpeed;
                const float windAngle = random.unit() * 3.14159265f;
                site.windX = std::cos(windAngle) * windSpeed;
                site.windZ = std::sin(windAngle) * windSpeed;

                if (site.centerX + Reach < minX || site.centerX - Reach >= minX + ChunkSize
                    || site.centerZ + Reach < minZ || site.centerZ - Reach >= minZ + ChunkSize) {
                    continue;
                }
                if (dripstone_cluster_detail::zoneAt(zoneSeed, site.centerX, site.centerZ) < MinZone) continue;
                site.key = fieldSeed(seed, 201)
                    + static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceX)) * 0x9E3779B97F4A7C15ULL
                    + static_cast<std::uint64_t>(static_cast<std::uint32_t>(sourceZ)) * 0xC2B2AE3D27D4EB4FULL
                    + static_cast<std::uint64_t>(attempt) * 0x165667B19E3779F9ULL;

                const int fromX = std::max(0, site.centerX - Reach - minX);
                const int toX = std::min(ChunkSize - 1, site.centerX + Reach - minX);
                const int fromZ = std::max(0, site.centerZ - Reach - minZ);
                const int toZ = std::min(ChunkSize - 1, site.centerZ + Reach - minZ);
                for (int localZ = fromZ; localZ <= toZ; ++localZ) {
                    for (int localX = fromX; localX <= toX; ++localX) {
                        const int dx = minX + localX - site.centerX;
                        const int dz = minZ + localZ - site.centerZ;
                        if (dx * dx + dz * dz > Reach * Reach) continue;
                        placeLargeColumn(chunk, site, localX, localZ,
                                         dripstone_cluster_detail::clusterTop(grid, localX, localZ));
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

    world = Patch(world_path)
    hpp = Patch(hpp_path)
    cpp = Patch(cpp_path)
    if MARK in world.text and "LargeDripstoneV2GeneratorVersion" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "carveDripstoneClusters" not in world.text or "DripstoneClusterGeneratorVersion" not in hpp.text:
        print("ERROR: run apply_dripstone_clusters.py first (this reuses its helpers).")
        return 1
    for name in ("namespace LargeDripstone2", "carveLargeDripstoneV2", "large_dripstone2_detail"):
        if name in world.text:
            print("ERROR: '%s' already exists in World.cpp" % name)
            return 1

    try:
        world.replace(
            "// ----- geodes (GEODES) ----------------------------------------------------------\n",
            NEW_CODE + "// ----- geodes (GEODES) ----------------------------------------------------------\n",
            "geodes comment")
        world.replace(
            "    if (generatorVersion >= WorldSave::LargeDripstoneGeneratorVersion) {   // LARGE_DRIPSTONE\n"
            "        carveLargeDripstone(chunk, seed, grid);\n    }",
            "    if (generatorVersion >= WorldSave::LargeDripstoneV2GeneratorVersion) {   // LARGE_DRIPSTONE_V2\n"
            "        carveLargeDripstoneV2(chunk, seed, grid);\n"
            "    } else if (generatorVersion >= WorldSave::LargeDripstoneGeneratorVersion) {   // LARGE_DRIPSTONE\n"
            "        carveLargeDripstone(chunk, seed, grid);\n    }",
            "large dripstone call")
        hpp.replace("    static constexpr std::uint32_t GeneratorVersion = DripstoneClusterGeneratorVersion;",
                    "    static constexpr std::uint32_t LargeDripstoneV2GeneratorVersion = 26;   // LARGE_DRIPSTONE_V2\n"
                    "    static constexpr std::uint32_t GeneratorVersion = LargeDripstoneV2GeneratorVersion;",
                    "GeneratorVersion constant")
        cpp.replace("                && generator != WorldSave::SeaFloorGeneratorVersion   // DRIPSTONE_CLUSTERS\n",
                    "                && generator != WorldSave::SeaFloorGeneratorVersion   // DRIPSTONE_CLUSTERS\n"
                    "                && generator != WorldSave::DripstoneClusterGeneratorVersion   // LARGE_DRIPSTONE_V2\n",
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
    ok = (MARK in world_path.read_text(encoding="utf-8")
          and "LargeDripstoneV2GeneratorVersion = 26" in hpp_path.read_text(encoding="utf-8")
          and "DripstoneClusterGeneratorVersion   // LARGE_DRIPSTONE_V2" in cpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Large dripstone v2 applied (generator version 26).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
