#!/usr/bin/env python3
"""apply_oceans.py - adds oceans, beaches and islands to the overworld generator.

Put this file in the project root (next to CMakeLists.txt) and run:

    python3 apply_oceans.py

What it changes:
  src/WorldSave.hpp : adds OceanGeneratorVersion and makes it the current GeneratorVersion,
                      so OLD saved worlds keep generating exactly as before.
  src/World.cpp     : sampleColumn()   -> ocean field, coastal beach, sea floor, islands,
                                          sand/gravel surface blocks
                      carveSinkholes() -> no sinkholes under water

Backups are written as <file>.before_oceans. The script is safe to run twice.
To undo: copy the two .before_oceans files back over the originals.
"""
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORLD = ROOT / "src" / "World.cpp"
SAVE = ROOT / "src" / "WorldSave.hpp"
TAG = "before_oceans"
MARK = "OCEANS (generator version)"


def die(message):
    print("ERROR: " + message)
    sys.exit(1)


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return f.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(text)


def insert_before(text, anchor, block, label):
    if text.count(anchor) != 1:
        die("anchor for '%s' found %d times (expected 1). The file differs from the one "
            "I was given; send me the current version." % (label, text.count(anchor)))
    nl = "\r\n" if "\r\n" in text else "\n"
    return text.replace(anchor, block.replace("\n", nl) + anchor)


# ---------------------------------------------------------------------------
# C++ that gets inserted
# ---------------------------------------------------------------------------

OCEAN_SHAPE = """\
    // OCEANS (generator version): wide seas with beaches, a shallow shelf, deep basins and
    // a few islands. All the numbers are constants below, so they are easy to tune.
    float oceanWeight = 0.0f;   // 0 = land, 1 = open sea
    float oceanDepth = 0.0f;    // 0 = shallow shelf, 1 = deepest basin
    if (generatorVersion >= WorldSave::OceanGeneratorVersion) {
        constexpr float OceanScale = 340.0f;    // blocks; bigger = larger seas
        constexpr float OceanStart = 0.14f;     // noise value where the coast begins (higher = less sea)
        constexpr float OceanFull = 0.32f;      // noise value where the sea is fully open
        constexpr float DeepEnd = 0.42f;        // noise value of the deepest basins
        constexpr float ShallowFloor = static_cast<float>(SeaLevel) - 3.0f;
        constexpr float DeepestFloor = static_cast<float>(SeaLevel) - 13.0f;
        constexpr float BeachCeiling = static_cast<float>(SeaLevel) + 3.0f;
        constexpr float SpawnClear = 60.0f;     // no sea closer than this to the spawn
        constexpr float SpawnFull = 140.0f;     // full sea strength beyond this distance
        const float oceanField = fbm2(fieldSeed(seed, 120), tx / OceanScale, tz / OceanScale, 3);
        const float oceanSpawnDx = x - static_cast<float>(SpawnX);
        const float oceanSpawnDz = z - static_cast<float>(SpawnZ);
        const float spawnFade = smoothStep(SpawnClear, SpawnFull,
            std::sqrt(oceanSpawnDx * oceanSpawnDx + oceanSpawnDz * oceanSpawnDz));
        oceanWeight = smoothStep(OceanStart, OceanFull, oceanField)
            * (1.0f - mountainWeight) * spawnFade;
        oceanDepth = smoothStep(OceanStart, DeepEnd, oceanField);

        // Beach: land next to the sea is pressed down to just above sea level.
        const float coast = smoothStep(0.0f, 0.22f, oceanWeight);
        height = lerp(height, std::min(height, BeachCeiling), coast);

        // Sea floor: shallow near the coast, deep in the middle of the sea.
        float floorHeight = lerp(ShallowFloor, DeepestFloor, oceanDepth) + detail * 1.2f;
        // Islands only rise in the deep parts of a sea.
        const float islandField = fbm2(fieldSeed(seed, 121), tx / 60.0f, tz / 60.0f, 2);
        const float island = smoothStep(0.18f, 0.38f, islandField)
            * smoothStep(0.55f, 0.90f, oceanDepth);
        floorHeight = lerp(floorHeight, static_cast<float>(SeaLevel) + 5.0f + detail * 2.0f, island);
        height = lerp(height, floorHeight, smoothStep(0.15f, 0.75f, oceanWeight));
    }

"""

OCEAN_TOP = """\
    // OCEANS: sand beaches around the sea, sand and gravel on its floor.
    if (generatorVersion >= WorldSave::OceanGeneratorVersion && oceanWeight > 0.0f) {
        const float shoreY = static_cast<float>(column.height - Depth);
        const bool softGround = column.top == Block::Grass || column.top == Block::Dirt
            || column.top == Block::SnowyGrass || column.top == Block::Podzol
            || column.top == Block::CoarseDirt
            || (column.top == Block::Snow && column.biome != BiomeType::Mountains);
        if (softGround && shoreY <= static_cast<float>(SeaLevel) + 2.0f) {
            column.top = Block::Sand;
        }
        if (oceanWeight > 0.35f && shoreY < static_cast<float>(SeaLevel) - 1.0f) {
            // Deeper water has more gravel.
            column.top = perlin2(fieldSeed(seed, 122), x / 9.0f, z / 9.0f)
                    > 0.35f - 0.9f * oceanDepth
                ? Block::Gravel : Block::Sand;
        }
    }
"""

SINKHOLE_SKIP = """\
            if (generatorVersion >= WorldSave::OceanGeneratorVersion
                && centerSurface <= SeaY) {
                continue;   // OCEANS: no sinkholes under water
            }
"""


# ---------------------------------------------------------------------------
# WorldSave.hpp
# ---------------------------------------------------------------------------

def patch_save(text):
    if "OceanGeneratorVersion" in text:
        die("WorldSave.hpp already has OceanGeneratorVersion but World.cpp is not patched. "
            "Remove that line or send me both files.")

    main_re = re.compile(
        r"^([ \t]*)([^\n=;]*?)(?<![A-Za-z0-9_])GeneratorVersion[ \t]*=[ \t]*([^;]+);",
        re.M)
    matches = list(main_re.finditer(text))
    if len(matches) != 1:
        die("could not find exactly one 'GeneratorVersion = ...;' in src/WorldSave.hpp "
            "(found %d). Send me that file." % len(matches))
    m = matches[0]

    consts = {name: int(val) for name, val in
              re.findall(r"([A-Za-z0-9_]*GeneratorVersion)\s*=\s*(\d+)[uU]?\s*;", text)}

    def evaluate(expr):
        expr = re.sub(r"(\d+)[uU]\b", r"\1", expr)

        def name_to_number(token):
            short = token.group(0).split("::")[-1]
            return str(consts[short]) if short in consts else "X"

        expr = re.sub(r"[A-Za-z_][A-Za-z0-9_:]*", name_to_number, expr)
        if "X" in expr or not re.fullmatch(r"[0-9\s+\-]+", expr):
            return None
        return eval(expr)

    current = evaluate(m.group(3).strip())
    if current is None:
        die("GeneratorVersion is defined as '%s' and I cannot work out its value. "
            "Send me src/WorldSave.hpp." % m.group(3).strip())

    new_version = max(list(consts.values()) + [current]) + 1
    indent, decl = m.group(1), m.group(2)
    nl = "\r\n" if "\r\n" in text else "\n"
    replacement = ("%s%sOceanGeneratorVersion = %d;  // OCEANS%s%s%sGeneratorVersion = OceanGeneratorVersion;"
                   % (indent, decl, new_version, nl, indent, decl))
    print("WorldSave.hpp: GeneratorVersion %d -> %d (OceanGeneratorVersion)"
          % (current, new_version))
    return text[:m.start()] + replacement + text[m.end():]


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    for path in (WORLD, SAVE):
        if not path.exists():
            die("%s not found. Run this script from the project root." % path)

    world = read(WORLD)
    save = read(SAVE)
    if MARK in world:
        print("Oceans are already applied. Nothing to do.")
        return

    new_save = patch_save(save)
    new_world = insert_before(
        world,
        "    // RIVER_SHAPE (generator version 10): rivers run along the zero line of a bent noise",
        OCEAN_SHAPE, "ocean terrain")
    new_world = insert_before(
        new_world,
        "    // RIVERS: sand and gravel patches on the river bed.",
        OCEAN_TOP, "ocean surface blocks")
    new_world = insert_before(
        new_world,
        "            const int bottom = std::max(centerSurface - sinkhole.depth, 6);",
        SINKHOLE_SKIP, "sinkhole skip")

    for path in (WORLD, SAVE):
        backup = path.with_name(path.name + "." + TAG)
        if not backup.exists():
            shutil.copy2(path, backup)
    write(SAVE, new_save)
    write(WORLD, new_world)

    print("World.cpp: ocean terrain, beaches, sea floor, islands, sinkhole skip applied.")
    print("Backups: src/World.cpp.%s and src/WorldSave.hpp.%s" % (TAG, TAG))
    print()
    print("Next: rebuild, then start a NEW world (delete worlds/default or use another "
          "save folder). Old saves keep their old generator version on purpose.")


if __name__ == "__main__":
    main()
