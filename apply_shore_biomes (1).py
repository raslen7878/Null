#!/usr/bin/env python3
"""apply_shore_biomes.py  (SHORE_BIOMES)

Adds the missing water/shore biomes as real BiomeTypes:
  Beach, SnowyBeach, StonyShore, River,
  Ocean, ColdOcean, LukewarmOcean, WarmOcean,
  DeepOcean, DeepColdOcean, DeepLukewarmOcean

* Biome.hpp   : new enum values appended (saved biome IDs stay valid).
* Biome.cpp   : one tree-less profile row per new biome (same order as the enum).
* World.cpp   : grass/foliage tints, plant density, a flag for "this sand is a beach",
                and a relabelling step at the end of sampleColumn(). Terrain heights and
                surface blocks stay the same (except stony shores).
* WorldSave.hpp: new ShoreBiomesGeneratorVersion, so old worlds keep their old biomes.

Usage:  python3 apply_shore_biomes.py [project_root]
Backups: <file>.before_shore_biomes. Running it twice is harmless.
"""
import re
import sys
from pathlib import Path

TAG = "SHORE_BIOMES"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP_PARTS = {"__pycache__", ".git"}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def candidates(name, must_contain):
    found = []
    for path in ROOT.rglob(name):
        if not path.is_file() or SKIP_PARTS & set(path.parts):
            continue
        if any(part.startswith("build") for part in path.relative_to(ROOT).parts):
            continue
        if must_contain in path.read_text(encoding="utf-8", errors="ignore"):
            found.append(path)
    return found


def find_one(name, must_contain):
    found = candidates(name, must_contain)
    if not found:
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        listing = "\n  ".join(str(p) for p in found)
        fail(f"several {name} found, run the script inside the right folder or pass it:\n  {listing}")
    return found[0]


def backup(path):
    target = path.with_name(path.name + ".before_shore_biomes")
    if not target.exists():
        target.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


NEW_BIOMES = ["Beach", "SnowyBeach", "StonyShore", "River",
              "Ocean", "ColdOcean", "LukewarmOcean", "WarmOcean",
              "DeepOcean", "DeepColdOcean", "DeepLukewarmOcean"]

# ----------------------------------------------------------------- Biome.hpp
hpp = find_one("Biome.hpp", "enum class BiomeType")
text = hpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.hpp: already patched")
else:
    backup(hpp)
    text = sub_once(
        text, r"(DarkForest,)",
        r"\1\n                       // " + TAG + ": water and shore biomes (appended, order = profile table).\n"
        "                       Beach, SnowyBeach, StonyShore, River,\n"
        "                       Ocean, ColdOcean, LukewarmOcean, WarmOcean,\n"
        "                       DeepOcean, DeepColdOcean, DeepLukewarmOcean,",
        "Biome.hpp enum")
    hpp.write_text(text, encoding="utf-8")
    print("Biome.hpp: patched")

# ----------------------------------------------------------------- Biome.cpp
cpp = find_one("Biome.cpp", "biomeProfile")
text = cpp.read_text(encoding="utf-8")
if TAG in text:
    print("Biome.cpp: already patched")
else:
    backup(cpp)
    notes = ["Beach: bare sand", "Snowy Beach: bare sand", "Stony Shore: bare rock",
             "River", "Ocean", "Cold Ocean", "Lukewarm Ocean", "Warm Ocean",
             "Deep Ocean", "Deep Cold Ocean", "Deep Lukewarm Ocean"]
    rows = ",\n".join(
        f"        // {TAG}: {note} (no trees)\n"
        "        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1,\n"
        "            Block::Wood, Block::Leaves}" for note in notes)
    text = sub_once(
        text, r"(Block::DarkOakLog,\s*Block::DarkOakLeaves\})(\s*\n\s*\};)",
        lambda m: m.group(1) + ",\n" + rows + m.group(2), "Biome.cpp profile table")
    cpp.write_text(text, encoding="utf-8")
    print("Biome.cpp: patched")

# ----------------------------------------------------------------- World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = world.read_text(encoding="utf-8")
if TAG in text:
    print("World.cpp: already patched")
else:
    backup(world)

    grass = """
    case BiomeType::Beach:
    case BiomeType::River:
    case BiomeType::Ocean:
    case BiomeType::LukewarmOcean:
    case BiomeType::WarmOcean:
    case BiomeType::DeepOcean:
    case BiomeType::DeepLukewarmOcean: return {0.57f, 0.74f, 0.35f};   // SHORE_BIOMES
    case BiomeType::SnowyBeach: return {0.50f, 0.68f, 0.55f};
    case BiomeType::ColdOcean:
    case BiomeType::DeepColdOcean: return {0.53f, 0.70f, 0.48f};
    case BiomeType::StonyShore: return {0.55f, 0.72f, 0.46f};"""
    foliage = """
    case BiomeType::Beach:
    case BiomeType::River:
    case BiomeType::Ocean:
    case BiomeType::LukewarmOcean:
    case BiomeType::WarmOcean:
    case BiomeType::DeepOcean:
    case BiomeType::DeepLukewarmOcean: return {0.42f, 0.74f, 0.22f};   // SHORE_BIOMES
    case BiomeType::SnowyBeach: return {0.38f, 0.64f, 0.42f};
    case BiomeType::ColdOcean:
    case BiomeType::DeepColdOcean: return {0.38f, 0.64f, 0.40f};
    case BiomeType::StonyShore: return {0.40f, 0.68f, 0.35f};"""
    plants = """
    case BiomeType::River:       return {0.20f, 0.03f, 0.0f, 0.0f};   // SHORE_BIOMES
    case BiomeType::Beach:
    case BiomeType::SnowyBeach:
    case BiomeType::StonyShore:
    case BiomeType::Ocean:
    case BiomeType::ColdOcean:
    case BiomeType::LukewarmOcean:
    case BiomeType::WarmOcean:
    case BiomeType::DeepOcean:
    case BiomeType::DeepColdOcean:
    case BiomeType::DeepLukewarmOcean: return {0.0f, 0.0f, 0.0f, 0.0f};"""
    text = sub_once(text, r"(case BiomeType::DarkForest: return \{0\.31f, 0\.48f, 0\.20f\};)",
                    lambda m: m.group(1) + grass, "grass tint switch")
    text = sub_once(text, r"(case BiomeType::DarkForest: return \{0\.35f, 0\.68f, 0\.19f\};)",
                    lambda m: m.group(1) + foliage, "foliage tint switch")
    text = sub_once(text, r"(case BiomeType::DarkForest: return \{0\.12f, 0\.02f, 0\.0f, 0\.10f\};)",
                    lambda m: m.group(1) + plants, "plant density switch")

    # flag: this sand was produced by the beach rule of the OCEANS block
    text = sub_once(
        text, r"(\n)(    // OCEANS: sand beaches around the sea)",
        lambda m: m.group(1) + "    bool shoreSand = false;   // " + TAG
        + ": sand placed by the beach rule below\n" + m.group(2),
        "shoreSand declaration")
    text = sub_once(
        text,
        r"(if \(softGround && shoreY <= static_cast<float>\(SeaLevel\) \+ 2\.0f\) \{\s*column\.top = Block::Sand;)",
        r"\1\n            shoreSand = true;", "shoreSand assignment")

    relabel = """    // SHORE_BIOMES: beaches, ordinary rivers and open oceans get their own biome. This only
    // relabels the column AFTER its height and surface block are decided, so the terrain stays
    // as it was (only the tints, plants, trees and mob rules follow the new biome).
    if (generatorVersion >= WorldSave::ShoreBiomesGeneratorVersion
        && generatorVersion >= WorldSave::OceanGeneratorVersion) {
        const float surfaceY = static_cast<float>(column.height - Depth);
        const bool frozenWater = column.biome == BiomeType::FrozenRiver
            || column.biome == BiomeType::FrozenOcean
            || column.biome == BiomeType::DeepFrozenOcean;
        const bool alpine = column.biome == BiomeType::Grove
            || column.biome == BiomeType::SnowySlopes
            || column.biome == BiomeType::FrozenPeaks
            || column.biome == BiomeType::JaggedPeaks;
        if (!frozenWater && !alpine) {
            if (oceanWeight > 0.55f && surfaceY < static_cast<float>(SeaLevel) - 1.0f
                && riverChannel < 0.20f) {
                // Open sea: the temperature picks the ocean kind, depth picks deep/shallow.
                const bool deep = oceanWeight > 0.70f && oceanDepth > 0.78f
                    && surfaceY < static_cast<float>(SeaLevel) - 4.0f;
                if (temperature < -0.08f) {
                    column.biome = deep ? BiomeType::DeepColdOcean : BiomeType::ColdOcean;
                } else if (temperature < 0.05f) {
                    column.biome = deep ? BiomeType::DeepOcean : BiomeType::Ocean;
                } else if (temperature < 0.15f) {
                    column.biome = deep ? BiomeType::DeepLukewarmOcean : BiomeType::LukewarmOcean;
                } else {
                    // Vanilla has no deep warm ocean.
                    column.biome = deep ? BiomeType::DeepLukewarmOcean : BiomeType::WarmOcean;
                }
            } else if (riverChannel > 0.10f) {
                column.biome = BiomeType::River;
            } else if (shoreSand && column.top == Block::Sand
                       && surfaceY >= static_cast<float>(SeaLevel) - 1.0f) {
                if (column.biome == BiomeType::Mountains) {
                    column.biome = BiomeType::StonyShore;
                    column.top = perlin2(fieldSeed(seed, 230), x / 7.0f, z / 7.0f) > -0.25f
                        ? Block::Stone : Block::Gravel;
                } else if (temperature < -0.18f) {
                    column.biome = BiomeType::SnowyBeach;
                } else {
                    column.biome = BiomeType::Beach;
                }
            }
        }
    }
"""
    text = sub_once(
        text, r"(\n)(    return column;\n\}\n\n// Columns of one chunk plus a 4-block margin)",
        lambda m: m.group(1) + relabel + m.group(2), "end of sampleColumn")
    world.write_text(text, encoding="utf-8")
    print("World.cpp: patched")

# -------------------------------------------------------------- WorldSave.hpp
save = None
for path in ROOT.rglob("*"):
    if (path.suffix in (".hpp", ".h", ".cpp") and path.is_file() and not SKIP_PARTS & set(path.parts)
            and not any(p.startswith("build") for p in path.relative_to(ROOT).parts)
            and ".before_" not in path.name):
        try:
            content = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        if re.search(r"DeepFrozenOceanGeneratorVersion\s*=\s*\d+", content):
            save = path
            break
if save is None:
    fail("could not find the file that defines DeepFrozenOceanGeneratorVersion (WorldSave.hpp?)")
text = save.read_text(encoding="utf-8")
if "ShoreBiomesGeneratorVersion" in text:
    print(f"{save.name}: already patched")
else:
    backup(save)
    definitions = list(re.finditer(
        r"^([ \t]*)((?:[\w:]+[ \t]+)*?)(\w+GeneratorVersion)([ \t]*=[ \t]*)(\d+)([ \t]*;[^\n]*)$",
        text, flags=re.M))
    if not definitions:
        fail("no '...GeneratorVersion = N;' lines found in " + str(save))
    top = max(definitions, key=lambda m: int(m.group(5)))
    new_number = int(top.group(5)) + 1
    new_line = (f"{top.group(1)}{top.group(2)}ShoreBiomesGeneratorVersion"
                f"{top.group(4)}{new_number}; // {TAG}")
    text = text[:top.end()] + "\n" + new_line + text[top.end():]
    # point the "current version" constant at the new one when it is recognisable
    current = re.search(
        r"^([ \t]*(?:[\w:]+[ \t]+)*?(?:Current|Latest|Newest)\w*[ \t]*=[ \t]*)([^;\n]+)(;)",
        text, flags=re.M)
    moved = False
    if current:
        rhs = current.group(2).strip()
        top_name = top.group(3)
        if rhs == top_name or rhs == top.group(5) or rhs.endswith("::" + top_name):
            text = text[:current.start(2)] + "ShoreBiomesGeneratorVersion" + text[current.end(2):]
            moved = True
    save.write_text(text, encoding="utf-8")
    print(f"{save.name}: added ShoreBiomesGeneratorVersion = {new_number}")
    if not moved:
        print("  WARNING: could not recognise the 'current generator version' constant.")
        print("  Set it to ShoreBiomesGeneratorVersion by hand, otherwise NEW worlds will not use it.")

print("\nDone. Rebuild. Old worlds keep their biomes; new worlds get beaches/rivers/oceans.")
