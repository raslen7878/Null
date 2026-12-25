#!/usr/bin/env python3
"""SUNFLOWER_PLAINS: a new biome, Sunflower Plains (Overworld only).

What it is
  * Rare patches of ordinary Plains (about a quarter of them, picked by a slow 300 block noise)
    become Sunflower Plains. It is applied at the very END of the column sampling, so swamps,
    beaches, rivers and seas have already claimed their own columns; the terrain height and the
    grass surface stay exactly those of Plains.
  * Fields of sunflowers: about 25% of the columns carry a sunflower (Plains has about 8% flowers
    of mixed kinds). Same grass, tall grass and sparse oaks as Plains.
  * It spawns the same animals as Plains and gets Plains' grass and leaf colours.
  * New generator version SunflowerPlainsGeneratorVersion: older worlds keep generating exactly
    as before and still load; make a NEW world to see it.
  * F3 shows "Sunflower Plains".

How to tune (numbers measured with your own noise functions):
  * how common: SunflowerPatchThreshold in World.cpp (0.15 = about 26% of Plains; 0.20 = 20%;
    0.10 = 33%).  Or: python3 apply_sunflower_plains.py --threshold 0.20  (works any time)
  * how dense the sunflowers are: the third number in the SunflowerPlains line of plantDensity().

Files changed (Overworld only): src/biomes/Biome.hpp, src/biomes/Biome.cpp, src/WorldSave.hpp,
src/WorldSave.cpp (only if the loader's version list needs the previous version),
src/World.cpp, src/entities/mobs/PassiveMobSpawnRules.hpp, src/main.cpp (F3 name),
tests/BiomeTests.cpp.

Usage (project root):
    python3 apply_sunflower_plains.py --dry-run     check that every edit point is found
    python3 apply_sunflower_plains.py               apply (backups: <file>.before_sunflower_plains)
    python3 apply_sunflower_plains.py --threshold 0.2   change how common it is (after applying)
    python3 apply_sunflower_plains.py --revert
Then rebuild:  cmake --build build      and start a NEW world.
Nothing is written unless EVERY edit point is found exactly once.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "SUNFLOWER_PLAINS"
SUFFIX = ".before_sunflower_plains"
DEFAULT_THRESHOLD = 0.15
THRESHOLD = DEFAULT_THRESHOLD


class PatchError(Exception):
    pass


def once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        raise PatchError("%s: expected exactly 1 match, found %d" % (label, n))
    return text.replace(old, new, 1)


def fmt(value):
    text = "%g" % value
    return text if ("." in text or "e" in text) else text + ".0"


# --------------------------------------------------------------------------------------
# Edits
# --------------------------------------------------------------------------------------

def edit_biome_hpp(t):
    m = re.search(r",[ \t]*\n([ \t]*)SnowyTundra = SnowyPlains \};", t)
    if not m or len(re.findall(r"SnowyTundra = SnowyPlains \};", t)) != 1:
        raise PatchError("enum end ('SnowyTundra = SnowyPlains };' after a comma) not found exactly once")
    indent = m.group(1)
    return (t[:m.end(0) - len(m.group(0)) + 1] + "\n" + indent
            + "// SUNFLOWER_PLAINS: appended, order = profile table.\n" + indent + "SunflowerPlains,\n"
            + indent + "SnowyTundra = SnowyPlains };" + t[m.end():])


def edit_biome_cpp(t):
    m = re.search(r"static const BiomeProfile Profiles\[\] = \{\s*(\{[^{}]*\})", t)
    if not m:
        raise PatchError("first (Plains) entry of the profile table not found")
    plains = m.group(1)
    t = once(t, "}\n    };\n    return Profiles[",
             "},\n        // SUNFLOWER_PLAINS: the same sparse oaks as Plains\n        " + plains
             + "\n    };\n    return Profiles[", "end of the profile table")
    return t


def edit_worldsave_hpp(t):
    versions = {n: int(v) for n, v in re.findall(
        r"static constexpr std::uint32_t (\w+GeneratorVersion) = (\d+);", t)}
    if not versions:
        raise PatchError("no generator version constants found")
    current = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", t)
    if not current or t.count(current.group(0)) != 1:
        raise PatchError("'GeneratorVersion = <name>;' not found exactly once")
    if "SunflowerPlainsGeneratorVersion" in t:
        raise PatchError("SunflowerPlainsGeneratorVersion already exists")
    new_value = max(versions.values()) + 1
    return t.replace(current.group(0),
        "static constexpr std::uint32_t SunflowerPlainsGeneratorVersion = %d; // SUNFLOWER_PLAINS\n"
        "    static constexpr std::uint32_t GeneratorVersion = SunflowerPlainsGeneratorVersion;" % new_value, 1)


def edit_worldsave_cpp_factory(hpp_text):
    """The version that is current NOW stops being 'GeneratorVersion', so the loader must list it."""
    current = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", hpp_text).group(1)

    def edit(t):
        if ("WorldSave::" + current) in t:
            return t                                  # already listed: nothing to do
        return once(t, "                && generator != GeneratorVersion)",
                    "                && generator != WorldSave::%s   // SUNFLOWER_PLAINS: older worlds keep loading\n"
                    "                && generator != GeneratorVersion)" % current, "loader version list")
    return edit


def edit_world_cpp(t):
    # 1. the biome itself, applied last (after swamps / beaches / rivers / seas / mushroom islands)
    t = once(t, "    return column;\n}\n\n// Columns of one chunk plus a",
        "    // SUNFLOWER_PLAINS: patches of ordinary Plains become Sunflower Plains. Done last, so\n"
        "    // swamps, beaches, rivers and seas have already claimed their columns; the terrain and\n"
        "    // the grass surface stay exactly those of Plains.\n"
        "    if (generatorVersion >= WorldSave::SunflowerPlainsGeneratorVersion\n"
        "        && column.biome == BiomeType::Plains) {\n"
        "        constexpr float SunflowerPatchScale = 300.0f;      // blocks across one patch region\n"
        "        constexpr float SunflowerPatchThreshold = %sf;   // higher = rarer (0.15 = ~26%% of Plains)\n"
        "        if (fbm2(fieldSeed(seed, 270), x / SunflowerPatchScale, z / SunflowerPatchScale)\n"
        "            > SunflowerPatchThreshold) {\n"
        "            column.biome = BiomeType::SunflowerPlains;\n"
        "        }\n"
        "    }\n"
        "    return column;\n}\n\n// Columns of one chunk plus a" % fmt(THRESHOLD), "sampleColumn end")
    # 2. fireflies by the water, like Plains
    t = once(t,
        "                              || column.biome == BiomeType::Plains\n"
        "                              || column.biome == BiomeType::Jungle",
        "                              || column.biome == BiomeType::Plains\n"
        "                              || column.biome == BiomeType::SunflowerPlains   // SUNFLOWER_PLAINS\n"
        "                              || column.biome == BiomeType::Jungle", "firefly bushes")
    # 3. colours like Plains, dense sunflowers
    t = once(t, "Rgb biomeGrassTint(BiomeType biome) {\n    switch (biome) {\n",
        "Rgb biomeGrassTint(BiomeType biome) {\n    switch (biome) {\n"
        "    case BiomeType::SunflowerPlains: return {0.57f, 0.74f, 0.35f};   // SUNFLOWER_PLAINS: as Plains\n",
        "grass tint")
    t = once(t, "Rgb biomeFoliageTint(BiomeType biome) {\n    switch (biome) {\n",
        "Rgb biomeFoliageTint(BiomeType biome) {\n    switch (biome) {\n"
        "    case BiomeType::SunflowerPlains: return {0.47f, 0.67f, 0.18f};   // SUNFLOWER_PLAINS: as Plains\n",
        "foliage tint")
    t = once(t, "PlantDensity plantDensity(BiomeType biome) {\n    switch (biome) {\n",
        "PlantDensity plantDensity(BiomeType biome) {\n    switch (biome) {\n"
        "    // SUNFLOWER_PLAINS: Plains' grass, but 0.14 flowers (Plains 0.07): fields of sunflowers\n"
        "    case BiomeType::SunflowerPlains: return {0.32f, 0.06f, 0.14f, 0.0f};\n", "plant density")
    # 4. only sunflowers, in wider patches
    t = once(t, "        Block::Sunflower};\n    const Block* list = Meadow;",
        "        Block::Sunflower};\n"
        "    static constexpr Block SunflowerOnly[1] = {Block::Sunflower};   // SUNFLOWER_PLAINS\n"
        "    const Block* list = Meadow;", "flower sets")
    t = once(t, "    case BiomeType::Meadow:       list = MeadowGrove; count = 8; break;\n",
        "    case BiomeType::Meadow:       list = MeadowGrove; count = 8; break;\n"
        "    case BiomeType::SunflowerPlains: list = SunflowerOnly; count = 1; break;   // SUNFLOWER_PLAINS\n",
        "flower list choice")
    t = once(t,
        "            const float flowerPatch = smoothStep(0.10f, 0.45f, perlin2(\n"
        "                fieldSeed(seed, FlowerPatchSalt), worldX / 13.0f, worldZ / 13.0f));",
        "            // SUNFLOWER_PLAINS: wider flower patches, so the sunflowers form fields.\n"
        "            const bool sunflowerField = column.biome == BiomeType::SunflowerPlains;\n"
        "            const float flowerPatch = smoothStep(sunflowerField ? 0.00f : 0.10f,\n"
        "                                                 sunflowerField ? 0.35f : 0.45f, perlin2(\n"
        "                fieldSeed(seed, FlowerPatchSalt), worldX / 13.0f, worldZ / 13.0f));", "flower patch")
    return t


def edit_spawn_rules(t):
    t = once(t, "inline int weight(Species species, BiomeType biome) {\n",
        "inline int weight(Species species, BiomeType biome) {\n"
        "    if (biome == BiomeType::SunflowerPlains) biome = BiomeType::Plains;   // SUNFLOWER_PLAINS: same animals\n",
        "weight()")
    t = once(t, "inline GroupSize groupSize(Species species, BiomeType biome) {\n",
        "inline GroupSize groupSize(Species species, BiomeType biome) {\n"
        "    if (biome == BiomeType::SunflowerPlains) biome = BiomeType::Plains;   // SUNFLOWER_PLAINS: same groups\n",
        "groupSize()")
    return t


def edit_main_cpp(t):
    return once(t, '                    case BiomeType::Plains: biomeName = "Plains"; break;\n',
        '                    case BiomeType::Plains: biomeName = "Plains"; break;\n'
        '                    case BiomeType::SunflowerPlains: biomeName = "Sunflower Plains"; break;   // SUNFLOWER_PLAINS\n',
        "F3 biome name")


def edit_biome_tests(t):
    return once(t, "    return passed ? 0 : 1;\n}",
        "    // SUNFLOWER_PLAINS: the same sparse oaks as Plains\n"
        "    passed &= expect(selectBiomeTree(BiomeType::SunflowerPlains, Block::Grass, 0.005f)\n"
        "                         == selectBiomeTree(BiomeType::Plains, Block::Grass, 0.005f)\n"
        "                     && selectBiomeTree(BiomeType::SunflowerPlains, Block::Grass, 0.02f)\n"
        "                         == selectBiomeTree(BiomeType::Plains, Block::Grass, 0.02f)\n"
        "                     && biomeProfile(BiomeType::SunflowerPlains).primaryTreeChance\n"
        "                         == biomeProfile(BiomeType::Plains).primaryTreeChance,\n"
        "                     \"sunflower plains grows the same sparse oaks as plains\");\n"
        "    return passed ? 0 : 1;\n}", "BiomeTests end")


EDITS = [
    ("src/biomes/Biome.hpp", edit_biome_hpp),
    ("src/biomes/Biome.cpp", edit_biome_cpp),
    ("src/WorldSave.hpp", edit_worldsave_hpp),
    ("src/World.cpp", edit_world_cpp),
    ("src/entities/mobs/PassiveMobSpawnRules.hpp", edit_spawn_rules),
    ("src/main.cpp", edit_main_cpp),
    ("tests/BiomeTests.cpp", edit_biome_tests),
]


def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / "src" / "World.cpp").exists():
            return candidate
    sys.exit("Run from the project root (src/World.cpp not found).")


def plan(root):
    errors, jobs = [], []
    for rel, fn in EDITS:
        path = root / rel
        if not path.exists():
            errors.append("%s: file not found" % rel)
            continue
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            continue
        try:
            jobs.append((path, old, fn(old)))
        except PatchError as error:
            errors.append("%s: %s" % (rel, error))
    ws_hpp, ws_cpp = root / "src/WorldSave.hpp", root / "src/WorldSave.cpp"
    if ws_hpp.exists() and ws_cpp.exists():
        hpp_text = ws_hpp.read_text(encoding="utf-8")
        cpp_text = ws_cpp.read_text(encoding="utf-8")
        if MARK not in hpp_text and MARK not in cpp_text:
            try:
                new_cpp = edit_worldsave_cpp_factory(hpp_text)(cpp_text)
                if new_cpp != cpp_text:
                    jobs.append((ws_cpp, cpp_text, new_cpp))
            except PatchError as error:
                errors.append("src/WorldSave.cpp: %s" % error)
    elif not ws_cpp.exists():
        errors.append("src/WorldSave.cpp: file not found")
    # the profile table must have one entry per biome, or the new entry would be misnumbered
    biome_hpp, biome_cpp = root / "src/biomes/Biome.hpp", root / "src/biomes/Biome.cpp"
    if biome_hpp.exists() and biome_cpp.exists():
        h, c = biome_hpp.read_text(encoding="utf-8"), biome_cpp.read_text(encoding="utf-8")
        if MARK not in h and MARK not in c:
            enum = re.sub(r"//.*", "", h[h.index("enum class BiomeType"):h.index("enum class TreeKind")])
            enum = enum[enum.index("{") + 1:enum.index("}")]
            names = [n for n in (x.strip().split("=")[0].strip() for x in enum.split(",")) if n and n != "SnowyTundra"]
            start = c.index("static const BiomeProfile Profiles[] = {")
            entries = len(re.findall(r"^\s*\{[0-9.]+f,", c[start:c.index("};", start)], re.M))
            if entries != len(names):
                errors.append("src/biomes: %d biomes but %d tree profiles; they must match before a biome "
                              "is appended" % (len(names), entries))
    if errors:
        raise PatchError("%d problem(s) found:\n  - %s\n\nSend me the files named above "
                         "(the current versions from your project)." % (len(errors), "\n  - ".join(errors)))
    return jobs


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    parser.add_argument("--threshold", type=float, default=None, metavar="T",
                        help="how common (default %s: ~26%% of Plains; 0.20 ~20%%; 0.10 ~33%%). "
                             "Works on an installed project too." % fmt(DEFAULT_THRESHOLD))
    args = parser.parse_args()
    root = find_root()
    global THRESHOLD
    if args.threshold is not None:
        if not (-0.5 <= args.threshold <= 0.9):
            print("ERROR: --threshold must be between -0.5 (very common) and 0.9 (almost never).")
            return 1
        THRESHOLD = args.threshold

    if args.revert:
        restored = 0
        for rel in [r for r, _ in EDITS] + ["src/WorldSave.cpp"]:
            path = root / rel
            backup = path.with_name(path.name + SUFFIX)
            if backup.exists():
                shutil.copy2(backup, path)
                backup.unlink()
                restored += 1
                print("restored", rel)
        print("revert done (%d files restored)" % restored)
        return 0

    world = root / "src" / "World.cpp"
    if world.exists() and MARK in world.read_text(encoding="utf-8") and args.threshold is not None:
        text = world.read_text(encoding="utf-8")
        found = re.search(r"(constexpr float SunflowerPatchThreshold = )(-?[0-9.]+)(f;)", text)
        if not found:
            print("ERROR: SunflowerPatchThreshold not found in World.cpp.")
            return 1
        if float(found.group(2)) == THRESHOLD:
            print("Already at --threshold %s, nothing to do." % fmt(THRESHOLD))
            return 0
        if args.dry_run:
            print("Would change SunflowerPatchThreshold %s -> %s. Nothing was written." % (found.group(2), fmt(THRESHOLD)))
            return 0
        world.write_text(text[:found.start(2)] + fmt(THRESHOLD) + text[found.end(2):], encoding="utf-8")
        print("World.cpp: SunflowerPatchThreshold %s -> %s (%s)" % (
            found.group(2), fmt(THRESHOLD), "rarer" if THRESHOLD > float(found.group(2)) else "more common"))
        print("Rebuild:  cmake --build build   (new worlds only)")
        return 0

    try:
        jobs = plan(root)
    except PatchError as error:
        print("ERROR: %s\nNothing was written." % error)
        return 1
    if not jobs:
        print("Already applied, nothing to do.")
        return 0
    if args.dry_run:
        print("All %d edit points were found exactly once. Nothing was written." % len(jobs))
        return 0
    for path, old, new in jobs:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(new, encoding="utf-8")
        print("patched", path.relative_to(root))
    print("\nDone. Rebuild:  cmake --build build")
    print("Sunflower Plains only appears in a NEW world (older worlds keep their generator).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
