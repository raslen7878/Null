#!/usr/bin/env python3
"""apply_caves_bigger.py - bigger caves: wider and taller rooms, wider tunnels (a new generator version).

    python3 apply_caves_bigger.py --dry-run     (checks every patch, writes nothing)
    python3 apply_caves_bigger.py               (patches)
    python3 apply_caves_bigger.py --revert

Measured on the real cave noise of the game (CAVE_V2, the 30-96 blocks under the surface):

                          air     of the air, in spaces      rooms alone: air / tall (>= 20)
                                   >= 10   >= 20   >= 30
    before                 22%      31%     6%     1.7%          11.7%  /  8%
    this script (option c) 30%      43%    18%     5.3%          16.4%  / 24%

Until now the caves were many but LOW: only 6% of the air was in spaces 20 blocks tall or more, so
they felt like tunnels. Now the rooms are 45% wider and 30% taller (the scale of the room noise) and
a little more common, the tunnels and the thin "noodle" tunnels are wider.

    tunnel radius        0.075 + 0.03*depth + 0.05*width   ->  0.090 + 0.04*depth + 0.06*width
    noodle radius        0.055                              ->  0.060
    room threshold       0.36 - 0.05*depth                  ->  0.32 - 0.06*depth
    pillars              rooms where pillar noise < 0.30    ->  < 0.32 (fewer rock columns in rooms)
    hall threshold       0.37                               ->  0.33
    size of the rooms    noise scale 48 x 26, 20 x 12       ->  x 1.45 horizontally, x 1.30 vertically
    size of the halls    noise scale 46 x 6, 20 x 5         ->  the same factors

The numbers come from a small table chosen by the generator version when the caves of a chunk are
carved; every older version keeps its old table, so old worlds do not change (checked: identical
blocks for those versions). Grand caves, branching caves, canyons, flat tunnels, deep caves and
sinkholes are not touched. If it is too much or too little, edit the table (BiggerCaves) at the top
of the new code, or send me what you see.

Existing worlds are not touched. Create a new world, or delete worlds/default, to see it.

Touches: src/World.cpp, src/WorldSave.hpp, src/WorldSave.cpp (backups: .before_caves_bigger)
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "CAVES_BIGGER"
BACKUP_SUFFIX = ".before_caves_bigger"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


TUNING = '''// ----- cave tuning (CAVES_BIGGER) ---------------------------------------------------
//
// The numbers that decide how big the CAVE_V2 caves are. Each generator version uses the table it was
// made with (a chunk is always generated with the table of its world), so old worlds do not change.
// The table is chosen when the caves of a chunk are carved (CaveTuningScope).
struct CaveTuning {
    float tubeBase;       // tunnel radius (noise units) at the surface...
    float tubeDeepen;     // ...plus this at 96 blocks depth...
    float tubeWiden;      // ...plus up to this where tubeWidth is high
    float noodleRadius;
    float cavernBase;     // room threshold near the surface...
    float cavernDeepen;   // ...lowered by this at 96 blocks depth
    float pillarLimit;    // rooms are not carved where the pillar noise is above this
    float hallThreshold;
    float roomScaleXZ;    // the noise of the rooms and halls is stretched by these factors
    float roomScaleY;
};

constexpr CaveTuning ClassicCaves{CaveV2::TubeBase, CaveV2::TubeDeepen, CaveV2::TubeWiden,
    CaveV2::NoodleRadius, CaveV2::CavernBase, CaveV2::CavernDeepen, CaveV2::PillarLimit,
    CaveV2::HallThreshold, 1.0f, 1.0f};
constexpr CaveTuning BiggerCaves{0.090f, 0.04f, 0.06f, 0.060f, 0.32f, 0.06f, 0.32f, 0.33f, 1.45f, 1.3f};

inline const CaveTuning*& activeCaveTuning() {
    static thread_local const CaveTuning* tuning = &ClassicCaves;
    return tuning;
}

inline const CaveTuning& caveTuning() { return *activeCaveTuning(); }

struct CaveTuningScope {
    explicit CaveTuningScope(std::uint32_t generatorVersion) : previous(activeCaveTuning()) {
        activeCaveTuning() = generatorVersion >= WorldSave::BiggerCavesGeneratorVersion
            ? &BiggerCaves : &ClassicCaves;
    }
    ~CaveTuningScope() { activeCaveTuning() = previous; }
    CaveTuningScope(const CaveTuningScope&) = delete;
    CaveTuningScope& operator=(const CaveTuningScope&) = delete;

private:
    const CaveTuning* previous;
};

'''


class PatchError(Exception):
    pass


class Patch:
    def __init__(self, path):
        self.path = Path(path)
        self.text = self.path.read_text(encoding="utf-8")

    def replace(self, old, new, label, failures):
        count = self.text.count(old)
        if count != 1:
            failures.append("%s: anchor '%s' found %d times (expected exactly 1)"
                            % (self.path.name, label, count))
            return
        self.text = self.text.replace(old, new, 1)

    def write(self):
        backup = self.path.with_name(self.path.name + BACKUP_SUFFIX)
        if not backup.exists():
            shutil.copy2(self.path, backup)
        self.path.write_text(self.text, encoding="utf-8")


def bump_generator_version(hpp, cpp, new_name, minimum, comment, failures):
    """Adds `new_name` as the newest generator version, whatever the current one is: its number is
    the biggest existing one plus 1 (at least `minimum`), and the version that was current until now
    stays an accepted version of saved worlds."""
    match = re.search(r"^([ \t]*)static constexpr std::uint32_t GeneratorVersion = (\w+);[^\n]*\n",
                      hpp.text, re.MULTILINE)
    if match is None:
        failures.append("WorldSave.hpp: the line 'static constexpr std::uint32_t GeneratorVersion = ...;' "
                        "was not found")
        return
    indent, old_name = match.group(1), match.group(2)
    values = [int(value) for value in re.findall(r"static constexpr std::uint32_t \w+ = (\d+);", hpp.text)]
    value = max(minimum, (max(values) + 1) if values else minimum)
    replacement = ("%sstatic constexpr std::uint32_t %s = %d;   // %s\n"
                   "%sstatic constexpr std::uint32_t GeneratorVersion = %s;\n"
                   % (indent, new_name, value, comment, indent, new_name))
    hpp.text = hpp.text[:match.start()] + replacement + hpp.text[match.end():]
    accepted = re.search(r"\n([ \t]*)&& generator != GeneratorVersion\)", cpp.text)
    if accepted is None:
        failures.append("WorldSave.cpp: the line '&& generator != GeneratorVersion)' was not found")
        return
    cpp.text = (cpp.text[:accepted.start()]
                + "\n%s&& generator != WorldSave::%s   // %s" % (accepted.group(1), old_name, comment)
                + cpp.text[accepted.start():])


def patch_world(world, failures):
    r = lambda old, new, label: world.replace(old, new, label, failures)
    r("struct CaveLatticeV2 {\n", TUNING + "struct CaveLatticeV2 {\n", "CaveLatticeV2")
    # the carvers (they keep the "expanded" additions of CAVE_EXPANSION)
    r("    const float radius = CaveV2::TubeBase + CaveV2::TubeDeepen * context.depthFraction(y)\n"
      "        + CaveV2::TubeWiden * width + (context.expanded ? 0.025f : 0.0f);\n",
      "    const CaveTuning& tuning = caveTuning();\n"
      "    const float radius = tuning.tubeBase + tuning.tubeDeepen * context.depthFraction(y)\n"
      "        + tuning.tubeWiden * width + (context.expanded ? 0.025f : 0.0f);\n",
      "tunnel radius")
    r("    const float radius = CaveV2::NoodleRadius * (context.expanded ? 1.18f : 1.0f);\n"
      "    return a * a + b * b < radius * radius;\n",
      "    const float radius = caveTuning().noodleRadius * (context.expanded ? 1.18f : 1.0f);\n"
      "    return a * a + b * b < radius * radius;\n",
      "noodle radius")
    r("    const float threshold = CaveV2::CavernBase - CaveV2::CavernDeepen * context.depthFraction(y)\n"
      "        - (context.expanded ? 0.035f : 0.0f);\n"
      "    return context.sample(context.lattice.cavern, y) > threshold\n"
      "        && context.sample(context.lattice.pillar, y) < CaveV2::PillarLimit;\n",
      "    const CaveTuning& tuning = caveTuning();\n"
      "    const float threshold = tuning.cavernBase - tuning.cavernDeepen * context.depthFraction(y)\n"
      "        - (context.expanded ? 0.035f : 0.0f);\n"
      "    return context.sample(context.lattice.cavern, y) > threshold\n"
      "        && context.sample(context.lattice.pillar, y) < tuning.pillarLimit;\n",
      "cavern")
    r("        > CaveV2::HallThreshold - (context.expanded ? 0.025f : 0.0f);\n",
      "        > caveTuning().hallThreshold - (context.expanded ? 0.025f : 0.0f);\n",
      "hall")
    # the entry point
    r("                  std::uint32_t generatorVersion) {\n"
      "    const bool expanded = generatorVersion >= WorldSave::CaveExpansionGeneratorVersion;\n",
      "                  std::uint32_t generatorVersion) {\n"
      "    const bool expanded = generatorVersion >= WorldSave::CaveExpansionGeneratorVersion;\n"
      "    const CaveTuningScope tuningScope(generatorVersion);   // CAVES_BIGGER\n"
      "    const CaveTuning& tuning = caveTuning();\n",
      "carveCavesV2 signature")
    r("                lattice.cavern[at] =\n"
      "                    cavernLarge.sample(wx / 48.0f, wy / 26.0f, wz / 48.0f) * 0.8f\n"
      "                    + cavernDetail.sample(wx / 20.0f, wy / 12.0f, wz / 20.0f) * 0.2f;\n",
      "                lattice.cavern[at] =\n"
      "                    cavernLarge.sample(wx / (48.0f * tuning.roomScaleXZ), wy / (26.0f * tuning.roomScaleY),\n"
      "                                       wz / (48.0f * tuning.roomScaleXZ)) * 0.8f\n"
      "                    + cavernDetail.sample(wx / (20.0f * tuning.roomScaleXZ), wy / (12.0f * tuning.roomScaleY),\n"
      "                                          wz / (20.0f * tuning.roomScaleXZ)) * 0.2f;\n",
      "cavern lattice")
    # the same hall lines also exist in the old carveCaves(), so the noodle line above makes it unique
    r("                lattice.noodleB[at] = noodleB.sample(wx / 15.0f, wy / 10.0f, wz / 15.0f);\n"
      "                lattice.hall[at] =\n"
      "                    hallLarge.sample(wx / 46.0f, wy / 6.0f, wz / 46.0f) * 0.8f\n"
      "                    + hallDetail.sample(wx / 20.0f, wy / 5.0f, wz / 20.0f) * 0.2f;\n",
      "                lattice.noodleB[at] = noodleB.sample(wx / 15.0f, wy / 10.0f, wz / 15.0f);\n"
      "                lattice.hall[at] =\n"
      "                    hallLarge.sample(wx / (46.0f * tuning.roomScaleXZ), wy / (6.0f * tuning.roomScaleY),\n"
      "                                     wz / (46.0f * tuning.roomScaleXZ)) * 0.8f\n"
      "                    + hallDetail.sample(wx / (20.0f * tuning.roomScaleXZ), wy / (5.0f * tuning.roomScaleY),\n"
      "                                        wz / (20.0f * tuning.roomScaleXZ)) * 0.2f;\n",
      "hall lattice")
    r("                    CaveV2::TubeMax + (expanded ? 0.025f : 0.0f));\n"
      "                flags.noodle = tubeCanFire(lowNA, highNA, lowNB, highNB,\n"
      "                    CaveV2::NoodleRadius * (expanded ? 1.18f : 1.0f));\n"
      "                flags.cavern = highCavern > CaveV2::CavernBase - CaveV2::CavernDeepen\n"
      "                    - (expanded ? 0.035f : 0.0f) - Slack;\n"
      "                flags.hall = highHall > CaveV2::HallThreshold\n"
      "                    - (expanded ? 0.025f : 0.0f) - Slack;\n",
      "                    tuning.tubeBase + tuning.tubeDeepen + tuning.tubeWiden\n"
      "                        + (expanded ? 0.025f : 0.0f));\n"
      "                flags.noodle = tubeCanFire(lowNA, highNA, lowNB, highNB,\n"
      "                    tuning.noodleRadius * (expanded ? 1.18f : 1.0f));\n"
      "                flags.cavern = highCavern > tuning.cavernBase - tuning.cavernDeepen\n"
      "                    - (expanded ? 0.035f : 0.0f) - Slack;\n"
      "                flags.hall = highHall > tuning.hallThreshold\n"
      "                    - (expanded ? 0.025f : 0.0f) - Slack;\n",
      "cell flags")
    # (carveCavesV2 is already called with generatorVersion in this World.cpp)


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
    if MARK in world.text and "BiggerCavesGeneratorVersion" in hpp.text:
        print("Already applied, nothing to do.")
        return 0
    for name in ("CaveTuning", "caveTuning"):
        if name in world.text:
            print("ERROR: '%s' already exists in World.cpp" % name)
            return 1

    failures = []
    patch_world(world, failures)
    bump_generator_version(hpp, cpp, "BiggerCavesGeneratorVersion", 29, "CAVES_BIGGER", failures)
    if failures:
        print("ERROR: these anchors do not match your files:\n    - " + "\n    - ".join(failures)
              + "\nNothing was written. Send me the output of:\n"
                "  grep -n \"CaveV2::\\|carveCavesV2\" src/World.cpp")
        return 1

    if args.dry_run:
        print("All patches apply cleanly. Nothing was written.")
        return 0

    for patch in (world, hpp, cpp):
        patch.write()
        print("patched %s" % patch.path)
    ok = (MARK in world_path.read_text(encoding="utf-8")
          and "BiggerCavesGeneratorVersion = " in hpp_path.read_text(encoding="utf-8")
          and "// CAVES_BIGGER" in cpp_path.read_text(encoding="utf-8"))
    if not ok:
        for path in targets:
            shutil.copy2(path.with_name(path.name + BACKUP_SUFFIX), path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Bigger caves applied. Rebuild, then start a NEW world (or delete worlds/default).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
