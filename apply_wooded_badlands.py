#!/usr/bin/env python3
"""WOODED_BADLANDS: adds the Wooded Badlands biome.

Run from the project root (the folder that contains src/), AFTER apply_windswept_variants.py:
    python3 apply_wooded_badlands.py

What it does
  * WorldSave.hpp : new generator version 75 (old worlds keep their version, so they do not change)
  * WorldSave.cpp : worlds saved with version 74 still load
  * Biome.hpp/.cpp: WoodedBadlands appended at the end of the enum + a tree profile (oak)
  * World.cpp     : patches of ordinary Badlands become Wooded Badlands: grass and coarse dirt on
                    the higher, inland ground with oaks; red sand, terracotta bands, cacti and
                    dead bushes stay on the rest
  * main.cpp      : F3 biome name and the fog/water mood

Every file gets a .bak_wooded_badlands backup. Running it twice does nothing.
"""
import shutil
import sys
from pathlib import Path

MARK = "WOODED_BADLANDS"
ROOTS = [Path("src"), Path(".")]


def find(name, sub=""):
    for root in ROOTS:
        p = root / sub / name
        if p.exists():
            return p
    sys.exit(f"ERROR: cannot find {sub + '/' if sub else ''}{name} (run from the project root)")


def replace_once(text, old, new, label):
    n = text.count(old)
    if n != 1:
        sys.exit(f"ERROR [{label}]: expected 1 match, found {n}. Nothing was written for this file.")
    return text.replace(old, new, 1)


def patch_file(path, edits):
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        print(f"skip   {path} (already patched)")
        return
    for edit in edits:
        text = edit(text)
    backup = path.with_name(path.name + ".bak_wooded_badlands")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


# ---------------------------------------------------------------- WorldSave.hpp
def save_hpp(text):
    if "WindsweptVariantsGeneratorVersion" not in text:
        sys.exit("ERROR: run apply_windswept_variants.py first (generator version 74 is missing).")
    old = "    static constexpr std::uint32_t GeneratorVersion = WindsweptVariantsGeneratorVersion;"
    new = (
        "    static constexpr std::uint32_t WoodedBadlandsGeneratorVersion = 75; // WOODED_BADLANDS\n"
        "    static constexpr std::uint32_t GeneratorVersion = WoodedBadlandsGeneratorVersion;"
    )
    return replace_once(text, old, new, "WorldSave.hpp version")


# ---------------------------------------------------------------- WorldSave.cpp
def save_cpp(text):
    old = "&& generator != GeneratorVersion) ||"
    new = (
        "&& generator != WorldSave::WindsweptVariantsGeneratorVersion // WOODED_BADLANDS: "
        "older worlds keep loading\n"
        "             && generator != GeneratorVersion) ||"
    )
    return replace_once(text, old, new, "WorldSave.cpp accepted versions")


# ---------------------------------------------------------------- Biome.hpp
def biome_hpp(text):
    old = "    SnowyTundra = SnowyPlains"
    new = (
        "    // WOODED_BADLANDS: appended to preserve saved biome IDs.\n"
        "    WoodedBadlands,\n"
        "    SnowyTundra = SnowyPlains"
    )
    return replace_once(text, old, new, "Biome.hpp enum")


# ---------------------------------------------------------------- Biome.cpp
def biome_cpp(text):
    old = (
        "        {0.040f, TreeKind::Spruce, 0.060f, TreeKind::Oak, 2, 2, Block::SpruceLog,\n"
        "         Block::SpruceLeaves}};"
    )
    new = (
        "        {0.040f, TreeKind::Spruce, 0.060f, TreeKind::Oak, 2, 2, Block::SpruceLog,\n"
        "         Block::SpruceLeaves},\n"
        "        // WOODED_BADLANDS: oaks on the grassy plateaus (selectBiomeTree only lets them\n"
        "        // grow on grass / coarse dirt, never on the red sand or terracotta).\n"
        "        {0.045f, TreeKind::Oak, 0.0f, TreeKind::None, 2, 1, Block::Wood, Block::Leaves}};"
    )
    return replace_once(text, old, new, "Biome.cpp profile table")


# ---------------------------------------------------------------- World.cpp
def world_patch(text):
    # Done last, right after the Eroded Badlands patch, so rivers, beaches and seas have already
    # claimed their columns. Eroded Badlands claims its patches first (the biome is no longer
    # Badlands afterwards), so the two never overlap.
    old = (
        "                    column.height = std::min(ground + extra, TerrainTop - 2) + Depth;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    return column;\n"
    )
    new = (
        "                    column.height = std::min(ground + extra, TerrainTop - 2) + Depth;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    // WOODED_BADLANDS: patches of ordinary Badlands become Wooded Badlands: grass and\n"
        "    // coarse dirt on the inland ground (with oaks), the usual red sand and bands elsewhere.\n"
        "    if (generatorVersion >= WorldSave::WoodedBadlandsGeneratorVersion &&\n"
        "        column.biome == BiomeType::Badlands) {\n"
        "        constexpr float WoodedPatchScale = 260.0f;    // blocks across one patch region\n"
        "        constexpr float WoodedPatchThreshold = 0.22f; // higher = rarer\n"
        "        if (fbm2(fieldSeed(seed, 277), x / WoodedPatchScale, z / WoodedPatchScale) >\n"
        "            WoodedPatchThreshold) {\n"
        "            column.biome = BiomeType::WoodedBadlands;\n"
        "            const int ground = column.height - Depth;\n"
        "            // inland only: river beds and the shore line keep their sand\n"
        "            if (column.river < 0.05f && ground > SeaLevel + 2) {\n"
        "                const float grassPatch =\n"
        "                    perlin2(fieldSeed(seed, 278), x / 14.0f, z / 14.0f);\n"
        "                const float coarsePatch = perlin2(fieldSeed(seed, 279), x / 6.0f, z / 6.0f);\n"
        "                if (grassPatch > -0.05f) {\n"
        "                    column.top = coarsePatch > 0.35f ? Block::CoarseDirt : Block::Grass;\n"
        "                }\n"
        "            }\n"
        "        }\n"
        "    }\n"
        "    return column;\n"
    )
    text = replace_once(text, old, new, "World.cpp patch block")

    # surface layers: grass / coarse dirt on top, then dirt, then the terracotta bands
    old = (
        "    if (column.biome == BiomeType::Badlands ||\n"
        "        column.biome == BiomeType::ErodedBadlands) { // ERODED_BADLANDS\n"
        "        if (depth == 0 && column.top == Block::RedSand)\n"
        "            block = Block::RedSand;\n"
    )
    new = (
        "    if (column.biome == BiomeType::Badlands || column.biome == BiomeType::ErodedBadlands ||\n"
        "        column.biome == BiomeType::WoodedBadlands) { // ERODED_BADLANDS, WOODED_BADLANDS\n"
        "        if (column.biome == BiomeType::WoodedBadlands &&\n"
        "            (column.top == Block::Grass || column.top == Block::CoarseDirt) && depth <= 2) {\n"
        "            block = depth == 0 ? column.top\n"
        "                               : (column.top == Block::CoarseDirt ? Block::CoarseDirt\n"
        "                                                                  : Block::Dirt);\n"
        "        } else if (depth == 0 && column.top == Block::RedSand)\n"
        "            block = Block::RedSand;\n"
    )
    text = replace_once(text, old, new, "World.cpp surface block")

    # the colour bands shift gently from place to place
    old = (
        "                expanded && (column.biome == BiomeType::Badlands ||\n"
        "                             column.biome == BiomeType::ErodedBadlands) // ERODED_BADLANDS\n"
    )
    new = (
        "                expanded && (column.biome == BiomeType::Badlands ||\n"
        "                             column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS\n"
        "                             column.biome == BiomeType::WoodedBadlands) // WOODED_BADLANDS\n"
    )
    text = replace_once(text, old, new, "World.cpp band shift")

    # cacti stay on the red sand
    old = (
        "           ((column.biome == BiomeType::Badlands ||\n"
        "             column.biome == BiomeType::ErodedBadlands) // ERODED_BADLANDS\n"
        "            && column.top == Block::RedSand);"
    )
    new = (
        "           ((column.biome == BiomeType::Badlands ||\n"
        "             column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS\n"
        "             column.biome == BiomeType::WoodedBadlands) // WOODED_BADLANDS\n"
        "            && column.top == Block::RedSand);"
    )
    text = replace_once(text, old, new, "World.cpp cacti")

    # dead bushes on the red sand
    old = (
        "(column.biome == BiomeType::Desert || column.biome == BiomeType::Badlands ||\n"
        "                 column.biome == BiomeType::ErodedBadlands)) { // ERODED_BADLANDS"
    )
    new = (
        "(column.biome == BiomeType::Desert || column.biome == BiomeType::Badlands ||\n"
        "                 column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS\n"
        "                 column.biome == BiomeType::WoodedBadlands)) { // WOODED_BADLANDS"
    )
    text = replace_once(text, old, new, "World.cpp dead bush ground")
    old = (
        "                        (column.biome == BiomeType::Badlands ||\n"
        "                         column.biome == BiomeType::ErodedBadlands) // ERODED_BADLANDS\n"
        "                            ? 0.012f"
    )
    new = (
        "                        (column.biome == BiomeType::Badlands ||\n"
        "                         column.biome == BiomeType::ErodedBadlands || // ERODED_BADLANDS\n"
        "                         column.biome == BiomeType::WoodedBadlands) // WOODED_BADLANDS\n"
        "                            ? 0.012f"
    )
    text = replace_once(text, old, new, "World.cpp dead bush chance")

    # warm sea floor next to the badlands
    old = (
        "           biome == BiomeType::ErodedBadlands // ERODED_BADLANDS\n"
        "           || biome == BiomeType::WarmOcean;  // SWAMP_DECOR"
    )
    new = (
        "           biome == BiomeType::ErodedBadlands // ERODED_BADLANDS\n"
        "           || biome == BiomeType::WoodedBadlands // WOODED_BADLANDS\n"
        "           || biome == BiomeType::WarmOcean;  // SWAMP_DECOR"
    )
    text = replace_once(text, old, new, "World.cpp warm sea")

    # grass tint and foliage tint: same as Badlands
    old = (
        "    case BiomeType::ErodedBadlands: // ERODED_BADLANDS: as Badlands\n"
        "    case BiomeType::Badlands:\n"
        "        return {0.56f, 0.51f, 0.30f};"
    )
    new = (
        "    case BiomeType::ErodedBadlands: // ERODED_BADLANDS: as Badlands\n"
        "    case BiomeType::WoodedBadlands: // WOODED_BADLANDS: as Badlands\n"
        "    case BiomeType::Badlands:\n"
        "        return {0.56f, 0.51f, 0.30f};"
    )
    text = replace_once(text, old, new, "World.cpp grass tint")
    old = (
        "    case BiomeType::ErodedBadlands:   // ERODED_BADLANDS: as Badlands\n"
        "    case BiomeType::Badlands:\n"
        "        return {0.62f, 0.51f, 0.30f}; // #9E814D"
    )
    new = (
        "    case BiomeType::ErodedBadlands:   // ERODED_BADLANDS: as Badlands\n"
        "    case BiomeType::WoodedBadlands:   // WOODED_BADLANDS: as Badlands\n"
        "    case BiomeType::Badlands:\n"
        "        return {0.62f, 0.51f, 0.30f}; // #9E814D"
    )
    text = replace_once(text, old, new, "World.cpp foliage tint")

    # plants: Badlands has none, Wooded Badlands gets some short grass on its grass
    old = (
        "    case BiomeType::ErodedBadlands: // ERODED_BADLANDS: as Badlands\n"
        "    case BiomeType::Badlands:\n"
        "        return {0.0f, 0.0f, 0.0f, 0.0f};"
    )
    new = (
        old + "\n"
        "    case BiomeType::WoodedBadlands: // WOODED_BADLANDS: some tufts on the grass\n"
        "        return {0.10f, 0.0f, 0.0f, 0.0f};"
    )
    return replace_once(text, old, new, "World.cpp plant density")


# ---------------------------------------------------------------- main.cpp
def main_atmosphere(text):
    old = (
        "                case BiomeType::Badlands:\n"
        "                    return {{1.08f, 0.98f, 0.88f}, {0.08f, 0.28f, 0.42f}};"
    )
    new = (
        "                case BiomeType::WoodedBadlands: // WOODED_BADLANDS\n"
        "                case BiomeType::Badlands:\n"
        "                    return {{1.08f, 0.98f, 0.88f}, {0.08f, 0.28f, 0.42f}};"
    )
    return replace_once(text, old, new, "main.cpp atmosphere")


def main_names(text):
    old = (
        "                case BiomeType::ErodedBadlands:\n"
        "                    biomeName = \"Eroded Badlands\";\n"
        "                    break; // ERODED_BADLANDS"
    )
    new = (
        old + "\n"
        "                case BiomeType::WoodedBadlands: // WOODED_BADLANDS\n"
        "                    biomeName = \"Wooded Badlands\";\n"
        "                    break;"
    )
    return replace_once(text, old, new, "main.cpp biome name")


def main():
    patch_file(find("WorldSave.hpp"), [save_hpp])
    patch_file(find("WorldSave.cpp"), [save_cpp])
    patch_file(find("Biome.hpp", "biomes"), [biome_hpp])
    patch_file(find("Biome.cpp", "biomes"), [biome_cpp])
    patch_file(find("World.cpp"), [world_patch])
    patch_file(find("main.cpp"), [main_atmosphere, main_names])
    print("\nDone. Rebuild, then make a NEW world (old worlds keep their old generator version).")


if __name__ == "__main__":
    main()
