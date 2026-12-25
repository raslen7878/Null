#!/usr/bin/env python3
"""ERODED_BADLANDS: a new biome, Eroded Badlands (Overworld only).

What it is
  * Patches of ordinary Badlands (about a quarter of them, picked by a slow 300 block noise)
    become Eroded Badlands. Done at the very END of the column sampling, so swamps, beaches,
    rivers and seas have already claimed their own columns.
  * The ground sprouts tall, thin pillars (hoodoos): about 23% of the columns, in clusters,
    up to 30 blocks tall, about 4 blocks wide, with tapering tops. They stay away from rivers
    and from the shore. The pillars are striped with the SAME colour bands as the Badlands
    plateau (badlandsBand(y)), and the band depth is raised for this biome so a tall pillar
    is striped all the way down instead of showing grey stone.
  * Everything else is Badlands': no trees, the same grass/leaf colours, the same animals
    (spawn probability too), the same cacti and dead bushes, the same warm sea floor.
  * New generator version ErodedBadlandsGeneratorVersion. Older worlds keep generating exactly
    as before and still load (the previous version is added to the loader's list if it was
    missing); make a NEW world to see it.
  * F3 shows "Eroded Badlands".

How to tune (numbers measured with your own noise functions):
  * how common:   python3 apply_eroded_badlands.py --threshold 0.20   (0.15 = ~26% of Badlands,
                  0.20 = ~20%, 0.10 = ~33%)
  * how tall:     python3 apply_eroded_badlands.py --height 24        (6 .. 36, default 30)
  Both work any time after installing. How dense the pillars are: the 0.15 / 0.65 edges and the
  6.5 scale in the pillar code in World.cpp.

Files changed (Overworld only): src/biomes/Biome.hpp, src/biomes/Biome.cpp, src/WorldSave.hpp,
src/WorldSave.cpp (loader list), src/World.cpp, src/entities/mobs/PassiveMobSpawnRules.hpp,
src/main.cpp, tests/BiomeTests.cpp.

Usage (project root):
    python3 apply_eroded_badlands.py --dry-run
    python3 apply_eroded_badlands.py
    python3 apply_eroded_badlands.py --threshold 0.2 --height 24   (after applying)
    python3 apply_eroded_badlands.py --revert
Then rebuild:  cmake --build build      and start a NEW world.
Nothing is written unless EVERY edit point is found exactly once.
"""
import argparse
import re
import shutil
import sys
from pathlib import Path

MARK = "ERODED_BADLANDS"
SUFFIX = ".before_eroded_badlands"
DEFAULT_THRESHOLD = 0.15
DEFAULT_HEIGHT = 30
THRESHOLD = DEFAULT_THRESHOLD
HEIGHT = DEFAULT_HEIGHT
BAND_EXTRA = 36           # extra band depth for the biome; must be >= the tallest pillar (<= 36)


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


def enum_names(biome_hpp_text):
    enum = re.sub(r"//.*", "", biome_hpp_text[biome_hpp_text.index("enum class BiomeType"):
                                                biome_hpp_text.index("enum class TreeKind")])
    enum = enum[enum.index("{") + 1:enum.index("}")]
    return [n for n in (x.strip().split("=")[0].strip() for x in enum.split(",")) if n and n != "SnowyTundra"]


def profile_entries(biome_cpp_text):
    """The top-level {...} entries of the Profiles[] table, as text."""
    start = biome_cpp_text.index("static const BiomeProfile Profiles[] = {")
    pos = biome_cpp_text.index("{", start) + 1
    entries, depth, begin = [], 0, None
    text = biome_cpp_text
    while pos < len(text):
        c = text[pos]
        if text.startswith("//", pos):
            pos = text.index("\n", pos)
            continue
        if c == "{":
            if depth == 0:
                begin = pos
            depth += 1
        elif c == "}":
            if depth == 0:
                break
            depth -= 1
            if depth == 0:
                entries.append(text[begin:pos + 1])
        pos += 1
    return entries


# --------------------------------------------------------------------------------------
# Edits
# --------------------------------------------------------------------------------------

def edit_biome_hpp(t):
    m = re.search(r",[ \t]*\n([ \t]*)SnowyTundra = SnowyPlains \};", t)
    if not m or len(re.findall(r"SnowyTundra = SnowyPlains \};", t)) != 1:
        raise PatchError("enum end ('SnowyTundra = SnowyPlains };' after a comma) not found exactly once")
    indent = m.group(1)
    return (t[:m.end(0) - len(m.group(0)) + 1] + "\n" + indent
            + "// ERODED_BADLANDS: appended, order = profile table.\n" + indent + "ErodedBadlands,\n"
            + indent + "SnowyTundra = SnowyPlains };" + t[m.end():])


def edit_biome_cpp_factory(biome_hpp_text):
    names = enum_names(biome_hpp_text)

    def edit(t):
        entries = profile_entries(t)
        if len(entries) != len(names):
            raise PatchError("%d biomes but %d tree profiles; they must match before a biome is appended"
                             % (len(names), len(entries)))
        badlands = entries[names.index("Badlands")]
        t = once(t, "}\n    };\n    return Profiles[",
                 "},\n        // ERODED_BADLANDS: no trees, like Badlands\n        " + badlands
                 + "\n    };\n    return Profiles[", "end of the profile table")
        t = once(t, "    if (biome == BiomeType::Badlands) return TreeKind::None;\n",
                 "    if (biome == BiomeType::Badlands || biome == BiomeType::ErodedBadlands) {   // ERODED_BADLANDS\n"
                 "        return TreeKind::None;\n    }\n", "selectBiomeTree")
        return t
    return edit


def edit_worldsave_hpp(t):
    versions = {n: int(v) for n, v in re.findall(
        r"static constexpr std::uint32_t (\w+GeneratorVersion) = (\d+);", t)}
    if not versions:
        raise PatchError("no generator version constants found")
    current = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", t)
    if not current or t.count(current.group(0)) != 1:
        raise PatchError("'GeneratorVersion = <name>;' not found exactly once")
    if "ErodedBadlandsGeneratorVersion" in t:
        raise PatchError("ErodedBadlandsGeneratorVersion already exists")
    new_value = max(versions.values()) + 1
    return t.replace(current.group(0),
        "static constexpr std::uint32_t ErodedBadlandsGeneratorVersion = %d; // ERODED_BADLANDS\n"
        "    static constexpr std::uint32_t GeneratorVersion = ErodedBadlandsGeneratorVersion;" % new_value, 1)


def edit_worldsave_cpp_factory(hpp_text):
    """The version that is current NOW stops being 'GeneratorVersion', so the loader must list it."""
    current = re.search(r"static constexpr std::uint32_t GeneratorVersion = (\w+);", hpp_text).group(1)

    def edit(t):
        if ("WorldSave::" + current) in t:
            return t                                  # already listed: nothing to do
        return once(t, "                && generator != GeneratorVersion)",
                    "                && generator != WorldSave::%s   // ERODED_BADLANDS: older worlds keep loading\n"
                    "                && generator != GeneratorVersion)" % current, "loader version list")
    return edit


def edit_world_cpp(t):
    # 1. the biome and its pillars, applied last
    t = once(t, "    return column;\n}\n\n// Columns of one chunk plus a",
        "    // ERODED_BADLANDS: patches of ordinary Badlands become Eroded Badlands, with tall thin\n"
        "    // pillars. Done last, so swamps, beaches, rivers and seas have already claimed their columns.\n"
        "    // The colour bands come from badlandsBand(y), so a pillar continues the plateau's stripes.\n"
        "    if (generatorVersion >= WorldSave::ErodedBadlandsGeneratorVersion\n"
        "        && column.biome == BiomeType::Badlands) {\n"
        "        constexpr float ErodedPatchScale = 300.0f;      // blocks across one patch region\n"
        "        constexpr float ErodedPatchThreshold = %sf;   // higher = rarer (0.15 = ~26%% of Badlands)\n"
        "        constexpr int MaxPillarHeight = %d;             // blocks above the plateau (6..36)\n"
        "        if (fbm2(fieldSeed(seed, 271), x / ErodedPatchScale, z / ErodedPatchScale)\n"
        "            > ErodedPatchThreshold) {\n"
        "            column.biome = BiomeType::ErodedBadlands;\n"
        "            const int ground = column.height - Depth;\n"
        "            // inland only: no pillars in river beds or on the shore line\n"
        "            if (column.river < 0.05f && ground > SeaLevel + 3) {\n"
        "                const float shape = perlin2(fieldSeed(seed, 272), x / 6.5f, z / 6.5f);\n"
        "                const float crowd = smoothStep(-0.35f, 0.25f,\n"
        "                    perlin2(fieldSeed(seed, 273), x / 38.0f, z / 38.0f));   // pillars come in clusters\n"
        "                const int extra = static_cast<int>(std::lround(\n"
        "                    smoothStep(0.15f, 0.65f, shape) * static_cast<float>(MaxPillarHeight)\n"
        "                    * (0.35f + 0.65f * crowd)));\n"
        "                if (extra > 0) {\n"
        "                    column.height = std::min(ground + extra, TerrainTop - 2) + Depth;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    return column;\n}\n\n// Columns of one chunk plus a" % (fmt(THRESHOLD), HEIGHT), "sampleColumn end")
    # 2. stripes all the way down a tall pillar (the default stops after 18 blocks, then grey rock)
    t = once(t,
        "    if (column.biome == BiomeType::Badlands) {\n"
        "        if (depth == 0 && column.top == Block::RedSand) block = Block::RedSand;\n"
        "        else if (depth <= 18) block = badlandsBand(y, bandShift);",
        "    if (column.biome == BiomeType::Badlands || column.biome == BiomeType::ErodedBadlands) {   // ERODED_BADLANDS\n"
        "        if (depth == 0 && column.top == Block::RedSand) block = Block::RedSand;\n"
        "        // Eroded Badlands: pillars are up to 36 blocks tall, so the bands go 36 deeper\n"
        "        else if (depth <= (column.biome == BiomeType::ErodedBadlands ? 18 + %d : 18)) {\n"
        "            block = badlandsBand(y, bandShift);\n"
        "        }" % BAND_EXTRA, "badlands strata")
    t = once(t, "            const int bandShift = expanded && column.biome == BiomeType::Badlands\n",
        "            const int bandShift = expanded && (column.biome == BiomeType::Badlands\n"
        "                                               || column.biome == BiomeType::ErodedBadlands)   // ERODED_BADLANDS\n",
        "band shift")
    # 3. cacti, dead bushes, warm sea floor: like Badlands
    t = once(t, "        || (column.biome == BiomeType::Badlands && column.top == Block::RedSand);",
        "        || ((column.biome == BiomeType::Badlands || column.biome == BiomeType::ErodedBadlands)   // ERODED_BADLANDS\n"
        "            && column.top == Block::RedSand);", "cactus ground")
    t = once(t, "                             || column.biome == BiomeType::Badlands)) {",
        "                             || column.biome == BiomeType::Badlands\n"
        "                             || column.biome == BiomeType::ErodedBadlands)) {   // ERODED_BADLANDS", "dead bush biomes")
    t = once(t, "                    const float chance = column.biome == BiomeType::Badlands\n"
                "                        ? 0.012f : 0.005f;",
        "                    const float chance = (column.biome == BiomeType::Badlands\n"
        "                                          || column.biome == BiomeType::ErodedBadlands)   // ERODED_BADLANDS\n"
        "                        ? 0.012f : 0.005f;", "dead bush chance")
    t = once(t, "        || biome == BiomeType::Savanna || biome == BiomeType::Badlands\n",
        "        || biome == BiomeType::Savanna || biome == BiomeType::Badlands\n"
        "        || biome == BiomeType::ErodedBadlands   // ERODED_BADLANDS\n", "warm sea")
    # 4. colours and plants exactly like Badlands (a label above the Badlands case)
    for line, label in (("    case BiomeType::Badlands:    return {0.56f, 0.51f, 0.30f};\n", "grass tint"),
                        ("    case BiomeType::Badlands:    return {0.62f, 0.51f, 0.30f};   // #9E814D\n", "foliage tint"),
                        ("    case BiomeType::Badlands:    return {0.0f, 0.0f, 0.0f, 0.0f};\n", "plant density")):
        t = once(t, line, "    case BiomeType::ErodedBadlands:   // ERODED_BADLANDS: as Badlands\n" + line, label)
    return t


def edit_spawn_rules(t):
    for head, label in (("inline float creaturePackChance(BiomeType biome) {\n", "creaturePackChance()"),
                        ("inline int weight(Species species, BiomeType biome) {\n", "weight()"),
                        ("inline GroupSize groupSize(Species species, BiomeType biome) {\n", "groupSize()")):
        t = once(t, head, head +
                 "    if (biome == BiomeType::ErodedBadlands) biome = BiomeType::Badlands;   // ERODED_BADLANDS: same animals\n",
                 label)
    return t


def edit_main_cpp(t):
    t = once(t, '                    case BiomeType::Badlands: biomeName = "Badlands"; break;\n',
        '                    case BiomeType::Badlands: biomeName = "Badlands"; break;\n'
        '                    case BiomeType::ErodedBadlands: biomeName = "Eroded Badlands"; break;   // ERODED_BADLANDS\n',
        "F3 biome name")
    t = once(t, "                case BiomeType::Badlands:       return {{1.08f, 0.98f, 0.88f}, {0.08f, 0.28f, 0.42f}};\n",
        "                case BiomeType::ErodedBadlands:   // ERODED_BADLANDS: same sky and water mood\n"
        "                case BiomeType::Badlands:       return {{1.08f, 0.98f, 0.88f}, {0.08f, 0.28f, 0.42f}};\n",
        "biome atmosphere")
    return t


def edit_biome_tests(t):
    return once(t, "    return passed ? 0 : 1;\n}",
        "    // ERODED_BADLANDS: no trees either\n"
        "    passed &= expect(selectBiomeTree(BiomeType::ErodedBadlands, Block::RedSand, 0.0f) == TreeKind::None\n"
        "                     && selectBiomeTree(BiomeType::ErodedBadlands, Block::Grass, 0.0f) == TreeKind::None\n"
        "                     && biomeProfile(BiomeType::ErodedBadlands).primaryTreeChance == 0.0f,\n"
        "                     \"eroded badlands never grow trees\");\n"
        "    return passed ? 0 : 1;\n}", "BiomeTests end")


def make_edits(root):
    biome_hpp = root / "src/biomes/Biome.hpp"
    worldsave_hpp = root / "src/WorldSave.hpp"
    hpp_text = biome_hpp.read_text(encoding="utf-8") if biome_hpp.exists() else ""
    ws_text = worldsave_hpp.read_text(encoding="utf-8") if worldsave_hpp.exists() else ""
    return [
        ("src/biomes/Biome.hpp", edit_biome_hpp),
        ("src/biomes/Biome.cpp", edit_biome_cpp_factory(hpp_text) if hpp_text else None),
        ("src/WorldSave.hpp", edit_worldsave_hpp),
        ("src/WorldSave.cpp", edit_worldsave_cpp_factory(ws_text) if ws_text else None),
        ("src/World.cpp", edit_world_cpp),
        ("src/entities/mobs/PassiveMobSpawnRules.hpp", edit_spawn_rules),
        ("src/main.cpp", edit_main_cpp),
        ("tests/BiomeTests.cpp", edit_biome_tests),
    ]


FILES = ["src/biomes/Biome.hpp", "src/biomes/Biome.cpp", "src/WorldSave.hpp", "src/WorldSave.cpp",
         "src/World.cpp", "src/entities/mobs/PassiveMobSpawnRules.hpp", "src/main.cpp", "tests/BiomeTests.cpp"]


def find_root():
    for candidate in (Path.cwd(), Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent):
        if (candidate / "src" / "World.cpp").exists():
            return candidate
    sys.exit("Run from the project root (src/World.cpp not found).")


def plan(root):
    errors, jobs = [], []
    world_marked = (root / "src/World.cpp").exists() and MARK in (root / "src/World.cpp").read_text(encoding="utf-8")
    hpp_marked = (root / "src/WorldSave.hpp").exists() and MARK in (root / "src/WorldSave.hpp").read_text(encoding="utf-8")
    for rel, fn in make_edits(root):
        path = root / rel
        if not path.exists():
            errors.append("%s: file not found" % rel)
            continue
        old = path.read_text(encoding="utf-8")
        if MARK in old:
            continue
        if rel == "src/WorldSave.cpp" and hpp_marked:
            continue            # the loader list was handled when WorldSave.hpp was patched
        try:
            new = fn(old)
        except PatchError as error:
            errors.append("%s: %s" % (rel, error))
            continue
        if new != old:
            jobs.append((path, old, new))
    if errors:
        raise PatchError("%d problem(s) found:\n  - %s\n\nSend me the files named above "
                         "(the current versions from your project)." % (len(errors), "\n  - ".join(errors)))
    return jobs


def change_in_place(world, args):
    text = world.read_text(encoding="utf-8")
    changes = []
    for option, value, pattern, name in ((args.threshold, THRESHOLD, r"(constexpr float ErodedPatchThreshold = )(-?[0-9.]+)(f;)", "ErodedPatchThreshold"),
                                         (args.height, HEIGHT, r"(constexpr int MaxPillarHeight = )([0-9]+)(;)", "MaxPillarHeight")):
        if option is None:
            continue
        found = re.search(pattern, text)
        if not found:
            print("ERROR: %s not found in World.cpp." % name)
            return 1
        shown = fmt(value) if name == "ErodedPatchThreshold" else str(int(value))
        if float(found.group(2)) != float(value):
            changes.append((name, found.group(2), shown, found))
    if not changes:
        print("Already at the requested values, nothing to do.")
        return 0
    if args.dry_run:
        for name, old, new, _ in changes:
            print("Would change %s %s -> %s. Nothing was written." % (name, old, new))
        return 0
    for name, old, new, found in sorted(changes, key=lambda c: -c[3].start(2)):
        text = text[:found.start(2)] + new + text[found.end(2):]
    world.write_text(text, encoding="utf-8")
    for name, old, new, _ in changes:
        print("World.cpp: %s %s -> %s" % (name, old, new))
    print("Rebuild:  cmake --build build   (new worlds only)")
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--revert", action="store_true")
    parser.add_argument("--threshold", type=float, default=None, metavar="T",
                        help="how common (default %s: ~26%% of Badlands; 0.20 ~20%%; 0.10 ~33%%)" % fmt(DEFAULT_THRESHOLD))
    parser.add_argument("--height", type=int, default=None, metavar="BLOCKS",
                        help="tallest pillar, 6..36 (default %d)" % DEFAULT_HEIGHT)
    args = parser.parse_args()
    root = find_root()
    global THRESHOLD, HEIGHT
    if args.threshold is not None:
        if not (-0.5 <= args.threshold <= 0.9):
            print("ERROR: --threshold must be between -0.5 (very common) and 0.9 (almost never).")
            return 1
        THRESHOLD = args.threshold
    if args.height is not None:
        if not (6 <= args.height <= BAND_EXTRA):
            print("ERROR: --height must be between 6 and %d (the colour bands are deepened by %d)." % (BAND_EXTRA, BAND_EXTRA))
            return 1
        HEIGHT = args.height

    if args.revert:
        restored = 0
        for rel in FILES:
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
    if world.exists() and MARK in world.read_text(encoding="utf-8") and (args.threshold is not None or args.height is not None):
        return change_in_place(world, args)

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
    print("Eroded Badlands only appears in a NEW world (older worlds keep their generator).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
