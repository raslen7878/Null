#!/usr/bin/env python3
"""apply_dripstone_boost.py - bigger, denser dripstone zones (generator version 28).

    python3 apply_dripstone_boost.py --dry-run     (checks every patch, writes nothing)
    python3 apply_dripstone_boost.py               (patches)
    python3 apply_dripstone_boost.py --revert

Run after apply_dripstone_zones.py.

Why the dripstone caves were hard to notice (measured on the real noise of the game):
  * the 2D zones cover about 25% of the map, but only 9% at full strength: most of a zone is its
    soft edge, where only 14-25% of the floor and ceiling cells become dripstone;
  * the "open cave" rule (nothing at 5 blocks or less, full at 13) then removed the dripstone from
    every ordinary cave;
  * only floors and ceilings were covered, never the walls.

For NEW worlds (generator version >= 28) the tuning becomes:

                              before (v27)   now (v28)
    zone size (noise scale)       180            240      bigger, calmer regions
    zone threshold               0.22           0.05      about 43% of the map is in a zone
    zone ramp (soft edge)        0.20           0.10      the edge is short: 32% is at 50%+ strength
    cave counts as open from      5              3        blocks of air gap (full from 8, was 13)
    large columns need a gap of   8              6
    dripstone patch threshold  0.35-0.55*s   0.30-1.00*s  edge: 19% of the cells, 0.5: 76%, full: all
    walls are covered too        no             yes       (the cells next to air sideways, inside the chunk)
    chambers that are dripstone  70%            78%

Everything older (versions <= 27) keeps exactly its old numbers: the numbers come from a small
table chosen by the generator version (checked: identical output for those versions).

Walls: a wall cell has no gap to measure, so it uses 80% of the zone strength. A wall cell right on a
chunk border is judged only from the neighbours inside its own chunk, so a wall that runs exactly
along a border may show a one block stripe without patches.

Existing worlds (generator version <= 27) are not touched. Create a new world, or delete
worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_dripstone_boost)
"""
import argparse
import shutil
import sys
from pathlib import Path

MARK = "DRIPSTONE_BOOST"
BACKUP_SUFFIX = ".before_dripstone_boost"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


TUNING = '''// ----- dripstone tuning (DRIPSTONE_BOOST) ----------------------------------------
//
// The numbers that decide how big and how dense the dripstone zones are. Each generator version uses
// the table it was made with (a chunk is always generated with the table of its world), so old worlds
// do not change. Chosen from the version when a carving function starts (DripstoneTuningScope).
struct DripstoneTuning {
    float zoneScale;                  // blocks per unit of the 2D zone noise
    float zoneThreshold;              // the noise must be above this to be in a zone
    float zoneRamp;                   // the strength goes from 0 to 1 over this much noise
    int openFrom;                     // air gap from which a floor or ceiling counts as open
    int openFull;                     // and where it is fully open
    int largeOpenGap;                 // a large column outside a chamber needs this gap
    float patchBase;                  // a floor/ceiling cell turns into dripstone where the
    float patchSlope;                 // noise is above patchBase - patchSlope * strength
    bool wallPatches;                 // cells next to air sideways count too
    std::uint32_t chamberShareByte;   // of 256: grand chambers that are dripstone chambers
};

constexpr DripstoneTuning ClassicDripstone{180.0f, 0.22f, 0.20f, 5, 13, 8, 0.35f, 0.55f, false, 180U};
constexpr DripstoneTuning BoostedDripstone{240.0f, 0.05f, 0.10f, 3, 8, 6, 0.30f, 1.00f, true, 200U};

inline const DripstoneTuning*& activeDripstoneTuning() {
    static thread_local const DripstoneTuning* tuning = &ClassicDripstone;
    return tuning;
}

inline const DripstoneTuning& dripstoneTuning() { return *activeDripstoneTuning(); }

struct DripstoneTuningScope {
    explicit DripstoneTuningScope(std::uint32_t generatorVersion) : previous(activeDripstoneTuning()) {
        activeDripstoneTuning() = generatorVersion >= WorldSave::DripstoneBoostGeneratorVersion
            ? &BoostedDripstone : &ClassicDripstone;
    }
    ~DripstoneTuningScope() { activeDripstoneTuning() = previous; }
    DripstoneTuningScope(const DripstoneTuningScope&) = delete;
    DripstoneTuningScope& operator=(const DripstoneTuningScope&) = delete;

private:
    const DripstoneTuning* previous;
};

'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label, failures=None):
        count = self.text.count(old)
        if count != 1:
            message = ("%s: anchor '%s' found %d times (expected exactly 1)"
                       % (self.path.name, label, count))
            if failures is None:
                raise PatchError(message)
            failures.append(message)
            return
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def patch_world(world, failures):
    r = lambda old, new, label: world.replace(old, new, label, failures)
    # the table, before the zone helpers
    r("// ----- dripstone zones that follow the caves (DRIPSTONE_ZONES) -------------------\n",
      TUNING + "// ----- dripstone zones that follow the caves (DRIPSTONE_ZONES) -------------------\n",
      "zones comment")
    # openness, chambers, walls
    r("    const float t = std::clamp(static_cast<float>(gap - DripstoneZone::OpenFrom)\n"
      "                                   / static_cast<float>(DripstoneZone::OpenFull - DripstoneZone::OpenFrom),\n"
      "                               0.0f, 1.0f);\n",
      "    const DripstoneTuning& tuning = dripstoneTuning();\n"
      "    const float t = std::clamp(static_cast<float>(gap - tuning.openFrom)\n"
      "                                   / static_cast<float>(tuning.openFull - tuning.openFrom),\n"
      "                               0.0f, 1.0f);\n",
      "dripstoneOpenness")
    r("                >= DripstoneZone::ChamberShareByte) {\n",
      "                >= dripstoneTuning().chamberShareByte) {\n",
      "chamber share")
    r("        const int step = chunk.get(localX, y + 1, localZ) == Block::Air ? 1 : -1;\n"
      "        int gap = 0;\n"
      "        for (int yy = y + step; gap < DripstoneZone::OpenFull && yy > 0 && yy < ChunkHeight - 1\n"
      "                                && chunk.get(localX, yy, localZ) == Block::Air; yy += step) {\n"
      "            ++gap;\n"
      "        }\n"
      "        strength = zone2D * dripstoneOpenness(gap);\n",
      "        const bool floorFace = chunk.get(localX, y + 1, localZ) == Block::Air;\n"
      "        const bool ceilingFace = chunk.get(localX, y - 1, localZ) == Block::Air;\n"
      "        if (!floorFace && !ceilingFace) {   // DRIPSTONE_BOOST: a wall has no gap to measure\n"
      "            strength = zone2D * 0.8f;\n"
      "        } else {\n"
      "            const int step = floorFace ? 1 : -1;\n"
      "            int gap = 0;\n"
      "            for (int yy = y + step; gap < dripstoneTuning().openFull && yy > 0 && yy < ChunkHeight - 1\n"
      "                                    && chunk.get(localX, yy, localZ) == Block::Air; yy += step) {\n"
      "                ++gap;\n"
      "            }\n"
      "            strength = zone2D * dripstoneOpenness(gap);\n"
      "        }\n",
      "dripstoneCellZone")
    # the 2D zone of a column in carveDripstoneCaves
    r("            const float zone = perlin2(fieldSeed(seed, 170),\n"
      "                                       static_cast<float>(minX + localX) / DripstoneCave::ZoneScale,\n"
      "                                       static_cast<float>(minZ + localZ) / DripstoneCave::ZoneScale);\n"
      "            float& value = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];\n"
      "            if (zone > DripstoneCave::ZoneThreshold) {\n"
      "                value = std::clamp((zone - DripstoneCave::ZoneThreshold) / DripstoneCave::ZoneRamp,\n"
      "                                   0.0f, 1.0f);\n",
      "            const float zone = perlin2(fieldSeed(seed, 170),\n"
      "                                       static_cast<float>(minX + localX) / dripstoneTuning().zoneScale,\n"
      "                                       static_cast<float>(minZ + localZ) / dripstoneTuning().zoneScale);\n"
      "            float& value = strength[static_cast<std::size_t>(localZ * ChunkSize + localX)];\n"
      "            if (zone > dripstoneTuning().zoneThreshold) {\n"
      "                value = std::clamp((zone - dripstoneTuning().zoneThreshold) / dripstoneTuning().zoneRamp,\n"
      "                                   0.0f, 1.0f);\n",
      "zone of a column")
    # walls
    r("                const bool exposed = chunk.get(localX, y + 1, localZ) == Block::Air\n"
      "                    || chunk.get(localX, y - 1, localZ) == Block::Air;\n",
      "                bool exposed = chunk.get(localX, y + 1, localZ) == Block::Air\n"
      "                    || chunk.get(localX, y - 1, localZ) == Block::Air;\n"
      "                if (!exposed && dripstoneTuning().wallPatches) {   // DRIPSTONE_BOOST: walls too\n"
      "                    exposed = (localX > 0 && chunk.get(localX - 1, y, localZ) == Block::Air)\n"
      "                        || (localX < ChunkSize - 1 && chunk.get(localX + 1, y, localZ) == Block::Air)\n"
      "                        || (localZ > 0 && chunk.get(localX, y, localZ - 1) == Block::Air)\n"
      "                        || (localZ < ChunkSize - 1 && chunk.get(localX, y, localZ + 1) == Block::Air);\n"
      "                }\n",
      "exposed")
    r("                    if (patch > 0.35f - 0.55f * cellZone) {\n",
      "                    if (patch > dripstoneTuning().patchBase - dripstoneTuning().patchSlope * cellZone) {\n",
      "patch threshold")
    # the zone of a cluster / spot / site
    r("    const float zone = perlin2(zoneSeed, static_cast<float>(worldX) / DripstoneCave::ZoneScale,\n"
      "                               static_cast<float>(worldZ) / DripstoneCave::ZoneScale);\n"
      "    return std::clamp((zone - DripstoneCave::ZoneThreshold) / DripstoneCave::ZoneRamp, 0.0f, 1.0f);\n",
      "    const DripstoneTuning& tuning = dripstoneTuning();\n"
      "    const float zone = perlin2(zoneSeed, static_cast<float>(worldX) / tuning.zoneScale,\n"
      "                               static_cast<float>(worldZ) / tuning.zoneScale);\n"
      "    return std::clamp((zone - tuning.zoneThreshold) / tuning.zoneRamp, 0.0f, 1.0f);\n",
      "zoneAt")
    r("        const int gap = hasCeiling && hasFloor ? ceilingY - floorY - 1 : DripstoneZone::OpenFull;\n",
      "        const int gap = hasCeiling && hasFloor ? ceilingY - floorY - 1 : dripstoneTuning().openFull;\n",
      "cluster gap")
    r("        for (int yy = cellY + tipStep; gap < DripstoneZone::OpenFull && inHeight(yy)\n",
      "        for (int yy = cellY + tipStep; gap < dripstoneTuning().openFull && inHeight(yy)\n",
      "pointed gap")
    r("    if (site.openOnly && gap < DripstoneZone::LargeOpenGap) return;   // DRIPSTONE_ZONES\n",
      "    if (site.openOnly && gap < dripstoneTuning().largeOpenGap) return;   // DRIPSTONE_ZONES\n",
      "large gap")
    # the table is chosen when a carving function starts
    r("    // DRIPSTONE_ZONES: new worlds also decorate the dripstone chambers and only the open\n"
      "    // parts of the 2D zones.\n",
      "    const DripstoneTuningScope tuningScope(generatorVersion);   // DRIPSTONE_BOOST\n"
      "    // DRIPSTONE_ZONES: new worlds also decorate the dripstone chambers and only the open\n"
      "    // parts of the 2D zones.\n",
      "carveDripstoneCaves scope")
    r("void carveDripstoneClusters(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
      "                            std::uint32_t generatorVersion) {\n"
      "    using namespace DripstoneCluster;\n",
      "void carveDripstoneClusters(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
      "                            std::uint32_t generatorVersion) {\n"
      "    const DripstoneTuningScope tuningScope(generatorVersion);   // DRIPSTONE_BOOST\n"
      "    using namespace DripstoneCluster;\n",
      "carveDripstoneClusters scope")
    r("void carveLargeDripstoneV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
      "                           std::uint32_t generatorVersion) {\n"
      "    using namespace LargeDripstone2;\n",
      "void carveLargeDripstoneV2(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid,\n"
      "                           std::uint32_t generatorVersion) {\n"
      "    const DripstoneTuningScope tuningScope(generatorVersion);   // DRIPSTONE_BOOST\n"
      "    using namespace LargeDripstone2;\n",
      "carveLargeDripstoneV2 scope")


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
    if MARK in world.text and "DripstoneBoostGeneratorVersion" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    if "DripstoneZoneGeneratorVersion" not in hpp.text or "dripstoneCellZone" not in world.text:
        print("ERROR: run apply_dripstone_zones.py first.")
        return 1
    for name in ("DripstoneTuning", "dripstoneTuning"):
        if name in world.text:
            print("ERROR: '%s' already exists in World.cpp" % name)
            return 1

    failures = []
    patch_world(world, failures)
    hpp.replace("    static constexpr std::uint32_t GeneratorVersion = DripstoneZoneGeneratorVersion;",
                "    static constexpr std::uint32_t DripstoneBoostGeneratorVersion = 28;   // DRIPSTONE_BOOST\n"
                "    static constexpr std::uint32_t GeneratorVersion = DripstoneBoostGeneratorVersion;",
                "GeneratorVersion constant", failures)
    cpp.replace("                && generator != WorldSave::LargeDripstoneV2GeneratorVersion   // DRIPSTONE_ZONES\n",
                "                && generator != WorldSave::LargeDripstoneV2GeneratorVersion   // DRIPSTONE_ZONES\n"
                "                && generator != WorldSave::DripstoneZoneGeneratorVersion   // DRIPSTONE_BOOST\n",
                "accepted generator versions", failures)
    if failures:
        print("ERROR: these anchors do not match your files:\n    - " + "\n    - ".join(failures)
              + "\nNothing was written. Send me the output of:\n"
                "  grep -n \"DripstoneZone::\\|DripstoneCave::Zone\\|DripstoneZoneGeneratorVersion\" "
                "src/World.cpp src/WorldSave.hpp src/WorldSave.cpp")
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (world, hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in world_path.read_text(encoding="utf-8")
          and "DripstoneBoostGeneratorVersion = 28" in hpp_path.read_text(encoding="utf-8")
          and "DripstoneZoneGeneratorVersion   // DRIPSTONE_BOOST" in cpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Dripstone boost applied (generator version 28).")
    print("Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
