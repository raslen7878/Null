#!/usr/bin/env python3
"""apply_dripstone_zones.py - dripstone zones that follow the caves (generator version 27).

    python3 apply_dripstone_zones.py --dry-run     (checks every patch, writes nothing)
    python3 apply_dripstone_zones.py               (patches)
    python3 apply_dripstone_zones.py --revert

Run after apply_large_dripstone_v2.py (it changes the functions of that script and of
apply_dripstone_clusters.py).

In Minecraft the dripstone caves are the big open caverns, not every tunnel under a patch of
the map. Until now a dripstone zone was only a 2D noise: every cave under it was decorated,
tunnels included. For NEW worlds (generator version >= 27):

  * most of the grand chambers (7 in 10, decided by a hash of the region) become DRIPSTONE
    CHAMBERS: inside one, and a little beyond its walls (the walls wobble outwards), the
    patches of dripstone, the clusters, the large columns and the small pointed dripstone
    all work at full strength, even where the 2D noise says "no zone";
  * the 2D zones stay, but only count where the cave is OPEN: a floor or a ceiling is
    decorated according to the air gap of its own column (nothing at 5 blocks or less,
    fully from 13), so a tunnel that crosses a zone stays plain and a hall gets dripstone;
      - dripstone block patches: the strength of the cell follows the gap;
      - clusters and small pointed dripstone: a column is decorated with the chance given
        by its gap;
      - large columns: a gap of at least 8 blocks is needed;
  * the old random spikes are already gone since version 25 (clusters replace them).

Everything is a function of (seed, region) and of the blocks of the column itself, so chunk
borders still agree. Chambers come from the same deterministic grand-cave function that
carves them (cached, so the cost is small).

Existing worlds (generator version <= 26) are not touched. Create a new world, or delete
worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_dripstone_zones)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_ZONES"
BACKUP_SUFFIX = ".before_dripstone_zones"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


HELPERS = r'''// ----- dripstone zones that follow the caves (DRIPSTONE_ZONES) -------------------
//
// In Minecraft the dripstone caves are the big open caverns, not every tunnel under a patch of
// the map. For new worlds (generator version >= 27) the zones follow the caves:
//  * most of the grand chambers (7 in 10) are dripstone chambers: inside one, and a little
//    beyond its walls, everything dripstone works at full strength;
//  * the wide 2D zones stay, but only count where the cave is open: a floor or a ceiling is
//    decorated according to the air gap of its own column (nothing at 5 blocks or less, fully
//    from 13), so tunnels that cross a zone stay plain and halls get the dripstone;
//  * large columns also need a gap of 8 blocks outside the dripstone chambers.
// A chamber only comes from (seed, region), so chunks agree; the openness is a function of the
// blocks of the column itself.
namespace DripstoneZone {
constexpr std::uint32_t ChamberShareByte = 180U;   // 180 / 256 = 7 chambers in 10
constexpr float FullInside = 1.1f;         // normalised distance up to which a chamber is full strength
constexpr float FadeEnd = 1.45f;           // and where it is gone (the walls wobble outwards)
constexpr int OpenFrom = 5;                // air gap from which a column starts to count as open
constexpr int OpenFull = 13;               // and where it is fully open
constexpr int LargeOpenGap = 8;            // a large column needs this gap outside a chamber
constexpr int Reach = 70;                  // a chamber can matter this far from the chunk
constexpr int MaxChambers = 6;
}

// 0 for a closed cave, 1 for an open one, smooth in between.
float dripstoneOpenness(int gap) {
    const float t = std::clamp(static_cast<float>(gap - DripstoneZone::OpenFrom)
                                   / static_cast<float>(DripstoneZone::OpenFull - DripstoneZone::OpenFrom),
                               0.0f, 1.0f);
    return t * t * (3.0f - 2.0f * t);
}

struct DripstoneChambers {
    std::array<GrandCave, DripstoneZone::MaxChambers> items{};
    int count = 0;

    // 1 inside a dripstone chamber, fading to 0 beyond its walls; 0 when none is near.
    float strengthAt(float x, float y, float z) const {
        float best = 0.0f;
        for (int i = 0; i < count; ++i) {
            const GrandCave& cave = items[static_cast<std::size_t>(i)];
            const float dx = (x - cave.cx) / cave.rx;
            const float dy = (y - cave.cy) / cave.ry;
            const float dz = (z - cave.cz) / cave.rz;
            const float q = std::sqrt(dx * dx + dy * dy + dz * dz);
            best = std::max(best, std::clamp((DripstoneZone::FadeEnd - q)
                                                 / (DripstoneZone::FadeEnd - DripstoneZone::FullInside),
                                             0.0f, 1.0f));
        }
        return best;
    }
};

// The dripstone chambers that can touch the chunk at (minX, minZ) or the sites around it.
DripstoneChambers collectDripstoneChambers(std::uint64_t seed, int minX, int minZ,
                                           std::uint32_t generatorVersion) {
    DripstoneChambers result;
    const int reach = DripstoneZone::Reach;
    for (int regionZ = floorDiv(minZ - reach, GrandRegion);
         regionZ <= floorDiv(minZ + ChunkSize + reach, GrandRegion); ++regionZ) {
        for (int regionX = floorDiv(minX - reach, GrandRegion);
             regionX <= floorDiv(minX + ChunkSize + reach, GrandRegion); ++regionX) {
            // The same cheap rejection as the grand caves, then the chance of being a dripstone one.
            if ((seededHash(fieldSeed(seed, 150), regionX, 0, regionZ) & 0xffU) >= 85U) continue;
            if ((seededHash(fieldSeed(seed, 202), regionX, 2, regionZ) & 0xffU)
                >= DripstoneZone::ChamberShareByte) {
                continue;
            }
            const GrandCave cave = grandCaveInRegion(seed, regionX, regionZ, generatorVersion);
            if (!cave.valid) continue;
            const float rx = cave.rx * DripstoneZone::FadeEnd + 16.0f;
            const float rz = cave.rz * DripstoneZone::FadeEnd + 16.0f;
            if (cave.cx + rx < static_cast<float>(minX) || cave.cx - rx > static_cast<float>(minX + ChunkSize)
                || cave.cz + rz < static_cast<float>(minZ) || cave.cz - rz > static_cast<float>(minZ + ChunkSize)) {
                continue;
            }
            if (result.count < DripstoneZone::MaxChambers) {
                result.items[static_cast<std::size_t>(result.count++)] = cave;
            }
        }
    }
    return result;
}

// Strength (0..1) of the dripstone at a floor or ceiling cell: the 2D zone times how open the
// cave is there (the air gap above a floor, below a ceiling), or the dripstone chamber, whichever
// is stronger.
float dripstoneCellZone(Chunk& chunk, const DripstoneChambers& chambers, int localX, int y,
                        int localZ, float zone2D) {
    float strength = 0.0f;
    if (zone2D > 0.0f) {
        const int step = chunk.get(localX, y + 1, localZ) == Block::Air ? 1 : -1;
        int gap = 0;
        for (int yy = y + step; gap < DripstoneZone::OpenFull && yy > 0 && yy < ChunkHeight - 1
                                && chunk.get(localX, yy, localZ) == Block::Air; yy += step) {
            ++gap;
        }
        strength = zone2D * dripstoneOpenness(gap);
    }
    return std::max(strength, chambers.strengthAt(static_cast<float>(chunk.x * ChunkSize + localX),
                                                  static_cast<float>(y),
                                                  static_cast<float>(chunk.z * ChunkSize + localZ)));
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


def patch_world(world):
    # ---- helpers, before carveDripstoneCaves
    world.replace(
        "void carveDripstoneCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                         std::uint32_t generatorVersion) {\n"
        "    const int minX = chunk.x * ChunkSize;\n"
        "    const int minZ = chunk.z * ChunkSize;\n",
        HELPERS +
        "void carveDripstoneCaves(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
        "                         std::uint32_t generatorVersion) {\n"
        "    const int minX = chunk.x * ChunkSize;\n"
        "    const int minZ = chunk.z * ChunkSize;\n"
        "    // DRIPSTONE_ZONES: new worlds also decorate the dripstone chambers and only the open\n"
        "    // parts of the 2D zones.\n"
        "    const bool tied = generatorVersion >= WorldSave::DripstoneZoneGeneratorVersion;\n"
        "    DripstoneChambers chambers;\n"
        "    if (tied) chambers = collectDripstoneChambers(seed, minX, minZ, generatorVersion);\n",
        "carveDripstoneCaves head")
    world.replace("    if (!anyZone) return;\n\n    const Perlin3Sampler patches(fieldSeed(seed, 171));",
                  "    if (!anyZone && chambers.count == 0) return;\n\n"
                  "    const Perlin3Sampler patches(fieldSeed(seed, 171));",
                  "anyZone")
    world.replace("            if (zone < 0.0f) continue;\n            const int worldX = minX + localX;",
                  "            if (zone < 0.0f && chambers.count == 0) continue;\n"
                  "            const int worldX = minX + localX;",
                  "column zone check")
    world.replace(
        "                if (exposed) {\n"
        "                    const float patch = patches.sample(static_cast<float>(worldX) / 6.0f,",
        "                if (exposed) {\n"
        "                    // DRIPSTONE_ZONES: the strength follows the cave (see dripstoneCellZone).\n"
        "                    const float cellZone = tied\n"
        "                        ? dripstoneCellZone(chunk, chambers, localX, y, localZ, std::max(zone, 0.0f))\n"
        "                        : zone;\n"
        "                    if (tied && cellZone <= 0.0f) continue;\n"
        "                    const float patch = patches.sample(static_cast<float>(worldX) / 6.0f,",
        "exposed branch")
    world.replace("                    if (patch > 0.35f - 0.55f * zone) {",
                  "                    if (patch > 0.35f - 0.55f * cellZone) {",
                  "patch threshold")
    world.replace("                } else if (copperVeins.sample(static_cast<float>(worldX) / 7.0f,",
                  "                } else if (zone >= 0.0f && copperVeins.sample(static_cast<float>(worldX) / 7.0f,",
                  "copper")

    # ---- clusters
    world.replace("    float density;\n    std::uint64_t key;\n};",
                  "    float density;\n    std::uint64_t key;\n"
                  "    bool openOnly;     // DRIPSTONE_ZONES: only the open parts of the cave count\n};",
                  "DripCluster struct")
    world.replace("    const bool hasFloor = floorY >= 0;\n\n    const int fromEdge",
                  "    const bool hasFloor = floorY >= 0;\n\n"
                  "    // DRIPSTONE_ZONES: outside a dripstone chamber a column counts according to its gap.\n"
                  "    if (cluster.openOnly) {\n"
                  "        const int gap = hasCeiling && hasFloor ? ceilingY - floorY - 1 : DripstoneZone::OpenFull;\n"
                  "        if (draw(60) >= dripstoneOpenness(gap)) return;\n"
                  "    }\n\n"
                  "    const int fromEdge",
                  "cluster openness")
    world.replace("void placeSmallPointed(Chunk& chunk, int localX, int y, int localZ, int top, bool scanDown,\n"
                  "                       std::uint64_t key) {",
                  "void placeSmallPointed(Chunk& chunk, int localX, int y, int localZ, int top, bool scanDown,\n"
                  "                       std::uint64_t key, bool openOnly) {",
                  "placeSmallPointed signature")
    world.replace("    const int rootY = cellY - tipStep;\n\n    const auto putBase",
                  "    const int rootY = cellY - tipStep;\n\n"
                  "    // DRIPSTONE_ZONES: outside a dripstone chamber the spike needs an open cave.\n"
                  "    if (openOnly) {\n"
                  "        int gap = 1;\n"
                  "        for (int yy = cellY + tipStep; gap < DripstoneZone::OpenFull && inHeight(yy)\n"
                  "                                       && emptyOrWater(chunk.get(localX, yy, localZ)); yy += tipStep) {\n"
                  "            ++gap;\n"
                  "        }\n"
                  "        if (draw(61) >= dripstoneOpenness(gap)) return;\n"
                  "    }\n\n"
                  "    const auto putBase",
                  "small pointed openness")
    world.replace("void carveDripstoneClusters(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n"
                  "    using namespace DripstoneCluster;\n"
                  "    using namespace dripstone_cluster_detail;\n"
                  "    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves\n"
                  "    const int minX = chunk.x * ChunkSize;\n"
                  "    const int minZ = chunk.z * ChunkSize;\n",
                  "void carveDripstoneClusters(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
                  "                            std::uint32_t generatorVersion) {\n"
                  "    using namespace DripstoneCluster;\n"
                  "    using namespace dripstone_cluster_detail;\n"
                  "    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves\n"
                  "    const int minX = chunk.x * ChunkSize;\n"
                  "    const int minZ = chunk.z * ChunkSize;\n"
                  "    const bool tied = generatorVersion >= WorldSave::DripstoneZoneGeneratorVersion;   // DRIPSTONE_ZONES\n"
                  "    DripstoneChambers chambers;\n"
                  "    if (tied) chambers = collectDripstoneChambers(seed, minX, minZ, generatorVersion);\n",
                  "carveDripstoneClusters head")
    world.replace("                if (zoneAt(zoneSeed, cluster.centerX, cluster.centerZ) < MinZone) continue;\n",
                  "                const bool inChamber = tied && chambers.strengthAt(\n"
                  "                    static_cast<float>(cluster.centerX), static_cast<float>(cluster.y),\n"
                  "                    static_cast<float>(cluster.centerZ)) >= MinZone;\n"
                  "                if (!inChamber && zoneAt(zoneSeed, cluster.centerX, cluster.centerZ) < MinZone) continue;\n"
                  "                cluster.openOnly = tied && !inChamber;\n",
                  "cluster zone gate")
    world.replace("                int zoneKnown = 0;   // 0 = not looked at yet, 1 = in a zone, -1 = outside\n",
                  "                int zoneKnown = 0;   // 0 = not looked at yet, 1 = in a zone, -1 = outside\n"
                  "                bool spotOpenOnly = false;\n",
                  "zoneKnown")
    world.replace("                        zoneKnown = zoneAt(zoneSeed, baseX, baseZ) >= MinZone ? 1 : -1;\n",
                  "                        zoneKnown = zoneAt(zoneSeed, baseX, baseZ) >= MinZone ? 1 : -1;\n"
                  "                        spotOpenOnly = tied;\n"
                  "                        if (tied && chambers.strengthAt(static_cast<float>(baseX), static_cast<float>(baseY),\n"
                  "                                                        static_cast<float>(baseZ)) >= MinZone) {\n"
                  "                            zoneKnown = 1;   // DRIPSTONE_ZONES: a dripstone chamber\n"
                  "                            spotOpenOnly = false;\n"
                  "                        }\n",
                  "spot zone")
    world.replace("                                      u[6] < 0.5f,\n"
                  "                                      sourceKey(fieldSeed(seed, 199), sourceX, sourceZ, spot, repeat));",
                  "                                      u[6] < 0.5f,\n"
                  "                                      sourceKey(fieldSeed(seed, 199), sourceX, sourceZ, spot, repeat),\n"
                  "                                      spotOpenOnly);",
                  "small pointed call")

    # ---- large dripstone v2
    world.replace("    float windZ;\n    std::uint64_t key;\n};",
                  "    float windZ;\n    std::uint64_t key;\n"
                  "    bool openOnly;         // DRIPSTONE_ZONES: needs a gap of LargeOpenGap blocks\n};",
                  "Site struct")
    world.replace("    if (gap < MinGap) return;\n\n    const int maxRadius",
                  "    if (gap < MinGap) return;\n"
                  "    if (site.openOnly && gap < DripstoneZone::LargeOpenGap) return;   // DRIPSTONE_ZONES\n\n"
                  "    const int maxRadius",
                  "large openness")
    world.replace("void carveLargeDripstoneV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {\n"
                  "    using namespace LargeDripstone2;\n"
                  "    using namespace large_dripstone2_detail;\n"
                  "    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves\n"
                  "    const int minX = chunk.x * ChunkSize;\n"
                  "    const int minZ = chunk.z * ChunkSize;\n",
                  "void carveLargeDripstoneV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
                  "                           std::uint32_t generatorVersion) {\n"
                  "    using namespace LargeDripstone2;\n"
                  "    using namespace large_dripstone2_detail;\n"
                  "    const std::uint64_t zoneSeed = fieldSeed(seed, 170);   // the zones of the dripstone caves\n"
                  "    const int minX = chunk.x * ChunkSize;\n"
                  "    const int minZ = chunk.z * ChunkSize;\n"
                  "    const bool tied = generatorVersion >= WorldSave::DripstoneZoneGeneratorVersion;   // DRIPSTONE_ZONES\n"
                  "    DripstoneChambers chambers;\n"
                  "    if (tied) chambers = collectDripstoneChambers(seed, minX, minZ, generatorVersion);\n",
                  "carveLargeDripstoneV2 head")
    world.replace("                if (dripstone_cluster_detail::zoneAt(zoneSeed, site.centerX, site.centerZ) < MinZone) continue;\n",
                  "                const bool inChamber = tied && chambers.strengthAt(\n"
                  "                    static_cast<float>(site.centerX), static_cast<float>(site.y),\n"
                  "                    static_cast<float>(site.centerZ)) >= MinZone;\n"
                  "                if (!inChamber\n"
                  "                    && dripstone_cluster_detail::zoneAt(zoneSeed, site.centerX, site.centerZ) < MinZone) {\n"
                  "                    continue;\n"
                  "                }\n"
                  "                site.openOnly = tied && !inChamber;\n",
                  "large zone gate")

    # ---- calls
    world.replace("        carveLargeDripstoneV2(chunk, seed, grid);\n",
                  "        carveLargeDripstoneV2(chunk, seed, grid, generatorVersion);\n",
                  "large call")
    world.replace("        carveDripstoneClusters(chunk, seed, grid);\n",
                  "        carveDripstoneClusters(chunk, seed, grid, generatorVersion);\n",
                  "clusters call")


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
    if MARK in world.text:
        print("Already applied, nothing to do.")
        return 0
    if "carveLargeDripstoneV2" not in world.text or "LargeDripstoneV2GeneratorVersion" not in hpp.text:
        print("ERROR: run apply_dripstone_clusters.py and apply_large_dripstone_v2.py first.")
        return 1
    for name in ("namespace DripstoneZone", "DripstoneChambers", "dripstoneOpenness"):
        if name in world.text:
            print("ERROR: '%s' already exists in World.cpp" % name)
            return 1

    try:
        patch_world(world)
        # The constant may already be there (the project is past version 27 and its
        # WorldSave.hpp can already define DripstoneZoneGeneratorVersion): then it is kept.
        if "DripstoneZoneGeneratorVersion" in hpp.text:
            print("note: WorldSave.hpp already defines DripstoneZoneGeneratorVersion - kept as it is")
        else:
            hpp.replace("    static constexpr std::uint32_t GeneratorVersion = LargeDripstoneV2GeneratorVersion;",
                        "    static constexpr std::uint32_t DripstoneZoneGeneratorVersion = 27;   // DRIPSTONE_ZONES\n"
                        "    static constexpr std::uint32_t GeneratorVersion = DripstoneZoneGeneratorVersion;",
                        "GeneratorVersion constant")
        cpp_anchor = ("                && generator != WorldSave::DripstoneClusterGeneratorVersion   // LARGE_DRIPSTONE_V2\n")
        if "DripstoneZoneGeneratorVersion" in cpp.text or "DRIPSTONE_ZONES" in cpp.text:
            print("note: WorldSave.cpp already accepts the dripstone zone version - kept as it is")
        elif cpp.text.count(cpp_anchor) == 1:
            cpp.replace(cpp_anchor,
                        cpp_anchor +
                        "                && generator != WorldSave::LargeDripstoneV2GeneratorVersion   // DRIPSTONE_ZONES\n",
                        "accepted generator versions")
        else:
            print("warning: the list of accepted generator versions in WorldSave.cpp was not found "
                  "(the file changed since this script was written); World.cpp is patched anyway. "
                  "If loading a NEW world says the generator version is unsupported, tell me.")
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (world, hpp, cpp):
        if patch.text == patch.path.read_text(encoding="utf-8"):
            continue   # nothing changed in this file
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in world_path.read_text(encoding="utf-8")
          and "DripstoneZoneGeneratorVersion" in hpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Dripstone zones applied (they use WorldSave::DripstoneZoneGeneratorVersion).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
