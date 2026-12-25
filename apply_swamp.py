#!/usr/bin/env python3
"""apply_swamp.py  (SWAMP_BIOME)  - run AFTER apply_shore_biomes.py

Adds the Swamp biome:
* low, flat, wet land right at sea level, pitted with shallow ponds (water fills them
  automatically because the ground drops below SeaLevel), dirt-lined ponds
  (clay patches come from the existing sea-floor pass), rivers are kept;
* sparse oaks, brown/red mushrooms, sugar cane next to the ponds (existing rule) and firefly
  bushes (the comment in placeSpringPlants was waiting for this biome);
* dark olive grass / foliage tint.
NOT in this version (need Chunk.hpp / the water-colour code): lily pads, vines on trees,
swamp water colour, Mangrove Swamp.

Usage: python3 apply_swamp.py [project_root]      Backups: <file>.before_swamp
"""
import re
import sys
from pathlib import Path

TAG = "SWAMP_BIOME"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def find_one(name, must_contain):
    found = []
    for path in ROOT.rglob(name):
        if not path.is_file() or SKIP & set(path.parts) or ".before_" in path.name:
            continue
        if any(p.startswith("build") for p in path.relative_to(ROOT).parts):
            continue
        if must_contain in path.read_text(encoding="utf-8", errors="ignore"):
            found.append(path)
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def backup(path):
    target = path.with_name(path.name + ".before_swamp")
    if not target.exists():
        target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


# ----------------------------------------------------------------- Biome.hpp
hpp = find_one("Biome.hpp", "enum class BiomeType")
text = hpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.hpp: already patched")
else:
    if "DeepLukewarmOcean" not in text:
        fail("Biome.hpp has no DeepLukewarmOcean: run apply_shore_biomes.py first")
    backup(hpp)
    text = sub_once(text, r"(DeepLukewarmOcean,)",
                    r"\1\n                       // " + TAG + ": appended, order = profile table.\n"
                    "                       Swamp,", "Biome.hpp enum")
    hpp.write_text(text, encoding="utf-8")
    print("Biome.hpp: patched")

# ----------------------------------------------------------------- Biome.cpp
cpp = find_one("Biome.cpp", "biomeProfile")
text = cpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.cpp: already patched")
else:
    backup(cpp)
    row = ("\n        // " + TAG + ": Swamp: sparse oaks (vines come in a later version)\n"
           "        {0.022f, TreeKind::Oak, 0.0f, TreeKind::None, 2, 1,\n"
           "            Block::Wood, Block::Leaves}")
    text = sub_once(
        text, r"(Deep Lukewarm Ocean \(no trees\)\s*\n\s*\{[^}]*\})(\s*\n\s*\};)",
        lambda m: m.group(1) + "," + row + m.group(2), "Biome.cpp profile table")
    cpp.write_text(text, encoding="utf-8")
    print("Biome.cpp: patched")

# ----------------------------------------------------------------- World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = world.read_text(encoding="utf-8")
if TAG in text:
    print("World.cpp: already patched")
else:
    if "SHORE_BIOMES" not in text:
        fail("World.cpp is missing SHORE_BIOMES: run apply_shore_biomes.py first")
    backup(world)

    # tints and plants -------------------------------------------------------
    text = sub_once(
        text, r"(case BiomeType::DarkForest: return \{0\.31f, 0\.48f, 0\.20f\};)",
        lambda m: m.group(1) + "\n    case BiomeType::Swamp: return {0.42f, 0.44f, 0.22f};   // " + TAG,
        "grass tint")
    text = sub_once(
        text, r"(case BiomeType::DarkForest: return \{0\.35f, 0\.68f, 0\.19f\};)",
        lambda m: m.group(1) + "\n    case BiomeType::Swamp: return {0.42f, 0.44f, 0.22f};   // " + TAG,
        "foliage tint")
    text = sub_once(
        text, r"(case BiomeType::DarkForest: return \{0\.12f, 0\.02f, 0\.0f, 0\.10f\};)",
        lambda m: m.group(1) + "\n    case BiomeType::Swamp: return {0.22f, 0.04f, 0.0f, 0.0f};   // " + TAG,
        "plant density")

    # firefly bushes + mushrooms ---------------------------------------------
    text = sub_once(
        text,
        r"(\|\| column\.biome == BiomeType::Jungle)(\)\s*&& column\.top == Block::Grass\s*"
        r"&& coordinateRandom\(seed, worldX, worldZ, FireflyBushSalt\))",
        lambda m: m.group(1) + "\n                              || column.biome == BiomeType::Swamp" + m.group(2),
        "firefly bush rule")
    mushrooms = """            // SWAMP_BIOME: mushrooms on the dim swamp floor.
            if (column.biome == BiomeType::Swamp && column.top == Block::Grass) {
                const float mushroomRoll = coordinateRandom(seed, worldX, worldZ, 250);
                if (mushroomRoll < 0.030f) {
                    chunk.set(x, y, z, mushroomRoll < 0.015f ? Block::BrownMushroom
                                                              : Block::RedMushroom);
                    continue;
                }
            }
"""
    text = sub_once(
        text, r"(\n)(            if \(\(column\.biome == BiomeType::BirchForest \|\| column\.biome == BiomeType::Meadow\))",
        lambda m: m.group(1) + mushrooms + m.group(2), "swamp mushrooms")

    # terrain + label (just before the ICE_FLAT step, after the biome was chosen) -----
    shape = """    // SWAMP_BIOME: wet, flat lowland right at sea level, pitted with shallow ponds. The weight
    // is a smooth climate function (so the terrain has no cliffs at the border); the biome label
    // is taken from it where it is strong. Rivers, seas, deserts, mountains and the hot or cold
    // biomes keep their own terrain.
    float swampWeight = 0.0f;
    if (generatorVersion >= WorldSave::SwampGeneratorVersion) {
        constexpr float PondCover = 0.10f;   // lower = more ponds
        const float swampPatches = fbm2(fieldSeed(seed, 240), x / 150.0f, z / 150.0f, 2) + jitter;
        swampWeight = (1.0f - mountainWeight) * (1.0f - desertWeight) * (1.0f - coldWeight)
            * (1.0f - jungleWeight) * (1.0f - savannaWeight) * (1.0f - oceanWeight)
            * smoothStep(0.08f, 0.22f, moisture + jitter)    // wet
            * smoothStep(0.12f, 0.00f, continental)          // low-lying
            * smoothStep(0.00f, 0.14f, swampPatches);        // only in some regions
        const bool swampable = column.biome == BiomeType::Plains
            || column.biome == BiomeType::Forest || column.biome == BiomeType::FlowerForest
            || column.biome == BiomeType::BirchForest || column.biome == BiomeType::DarkForest;
        if (swampable && swampWeight > cut) column.biome = BiomeType::Swamp;
        const float shapeWeight = swampWeight
            * (1.0f - smoothStep(0.02f, 0.20f, riverChannel));   // keep river valleys
        if (shapeWeight > 0.0f) {
            const float pond = smoothStep(PondCover, PondCover + 0.22f,
                fbm2(fieldSeed(seed, 241), x / 20.0f, z / 20.0f, 2));
            const float swampHeight = static_cast<float>(SeaLevel) + 0.8f
                + hills * 1.0f + detail * 0.5f - pond * 3.0f;
            height = lerp(height, swampHeight, shapeWeight);
        }
    }

"""
    text = sub_once(text, r"(\n)(    // ICE_FLAT: vanilla Ice Spikes is nearly flat)",
                    lambda m: m.group(1) + shape + m.group(2), "swamp shaping")

    # dirt-lined ponds (after tops are decided, before the shore relabel) ------------
    ponds = """    // SWAMP_BIOME: ponds are lined with dirt (clay patches come from the sea-floor pass).
    if (generatorVersion >= WorldSave::SwampGeneratorVersion
        && column.biome == BiomeType::Swamp
        && static_cast<float>(column.height - Depth) < static_cast<float>(SeaLevel) + 0.5f) {
        column.top = Block::Dirt;
    }
"""
    text = sub_once(text, r"(\n)(    // SHORE_BIOMES: beaches, ordinary rivers and open oceans)",
                    lambda m: m.group(1) + ponds + m.group(2), "swamp ponds")
    world.write_text(text, encoding="utf-8")
    print("World.cpp: patched")

# -------------------------------------------------------------- WorldSave.hpp
save = None
for path in ROOT.rglob("*"):
    if (path.suffix in (".hpp", ".h", ".cpp") and path.is_file() and not SKIP & set(path.parts)
            and not any(p.startswith("build") for p in path.relative_to(ROOT).parts)
            and ".before_" not in path.name):
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if re.search(r"ShoreBiomesGeneratorVersion\s*=\s*\d+", content):
            save = path
            break
if save is None:
    fail("could not find ShoreBiomesGeneratorVersion (run apply_shore_biomes.py first)")
text = save.read_text(encoding="utf-8")
if "SwampGeneratorVersion" in text:
    print(f"{save.name}: already patched")
else:
    backup(save)
    definitions = list(re.finditer(
        r"^([ \t]*)((?:[\w:]+[ \t]+)*?)(\w+GeneratorVersion)([ \t]*=[ \t]*)(\d+)([ \t]*;[^\n]*)$",
        text, flags=re.M))
    top = max(definitions, key=lambda m: int(m.group(5)))
    new_number = int(top.group(5)) + 1
    new_line = (f"{top.group(1)}{top.group(2)}SwampGeneratorVersion{top.group(4)}{new_number}; // {TAG}")
    text = text[:top.end()] + "\n" + new_line + text[top.end():]
    current = re.search(
        r"^([ \t]*(?:[\w:]+[ \t]+)*?(?:Current|Latest|Newest)\w*[ \t]*=[ \t]*)([^;\n]+)(;)",
        text, flags=re.M)
    moved = False
    if current:
        rhs = current.group(2).strip()
        if rhs == top.group(3) or rhs == top.group(5) or rhs.endswith("::" + top.group(3)):
            text = text[:current.start(2)] + "SwampGeneratorVersion" + text[current.end(2):]
            moved = True
    save.write_text(text, encoding="utf-8")
    print(f"{save.name}: added SwampGeneratorVersion = {new_number}")
    if not moved:
        print("  WARNING: set the 'current generator version' constant to SwampGeneratorVersion by hand,")
        print("  otherwise NEW worlds will not use it.")

print("\nDone. Rebuild and create a NEW world (old worlds keep their biomes).")
