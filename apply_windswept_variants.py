#!/usr/bin/env python3
"""WINDSWEPT_VARIANTS: adds Windswept Gravelly Hills and Windswept Forest.

Run from the project root (the folder that contains src/):
    python3 apply_windswept_variants.py

What it does
  * WorldSave.hpp : new generator version 74 (old worlds keep their version, so they do not change)
  * WorldSave.cpp : worlds saved with version 73 still load
  * Biome.hpp     : two new BiomeType values appended at the end (saved biome IDs stay stable)
  * Biome.cpp     : tree profiles (Gravelly Hills = no trees, Forest = spruce + oak)
  * World.cpp     : patches of WindsweptHills become the two variants, surface blocks,
                    stony shore, grass/foliage/density, oak wood inside the Forest
  * main.cpp      : F3 biome names and the fog/water mood

Every file gets a .bak_windswept_variants backup. Running it twice does nothing.
"""
import shutil
import sys
from pathlib import Path

MARK = "WINDSWEPT_VARIANTS"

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
    backup = path.with_name(path.name + ".bak_windswept_variants")
    if not backup.exists():
        shutil.copy2(path, backup)
    path.write_text(text, encoding="utf-8")
    print(f"patched {path}")


# ---------------------------------------------------------------- WorldSave.hpp
def save_hpp(text):
    old = "    static constexpr std::uint32_t GeneratorVersion = StonyPeaksGeneratorVersion;"
    new = (
        "    static constexpr std::uint32_t WindsweptVariantsGeneratorVersion =\n"
        "        74; // WINDSWEPT_VARIANTS\n"
        "    static constexpr std::uint32_t GeneratorVersion = WindsweptVariantsGeneratorVersion;"
    )
    return replace_once(text, old, new, "WorldSave.hpp version")


# ---------------------------------------------------------------- WorldSave.cpp
def save_cpp(text):
    old = "&& generator != GeneratorVersion) ||"
    new = (
        "&& generator != WorldSave::StonyPeaksGeneratorVersion // WINDSWEPT_VARIANTS: older "
        "worlds keep loading\n"
        "             && generator != GeneratorVersion) ||"
    )
    return replace_once(text, old, new, "WorldSave.cpp accepted versions")


# ---------------------------------------------------------------- Biome.hpp
def biome_hpp(text):
    old = "    StonyPeaks,\n    SnowyTundra = SnowyPlains"
    new = (
        "    StonyPeaks,\n"
        "    // WINDSWEPT_VARIANTS: appended to preserve saved biome IDs.\n"
        "    WindsweptGravellyHills,\n"
        "    WindsweptForest,\n"
        "    SnowyTundra = SnowyPlains"
    )
    return replace_once(text, old, new, "Biome.hpp enum")


# ---------------------------------------------------------------- Biome.cpp
def biome_cpp(text):
    old = (
        "        // Stony Peaks: bare, warm mountain summits.\n"
        "        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves}};"
    )
    new = (
        "        // Stony Peaks: bare, warm mountain summits.\n"
        "        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},\n"
        "        // WINDSWEPT_VARIANTS: Gravelly Hills: bare gravel and rock, no trees.\n"
        "        {0.0f, TreeKind::None, 0.0f, TreeKind::None, 1, 1, Block::Wood, Block::Leaves},\n"
        "        // WINDSWEPT_VARIANTS: Windswept Forest: dense spruce with some oak (the secondary\n"
        "        // threshold is cumulative: about 2/3 spruce, 1/3 oak). World.cpp swaps in oak wood.\n"
        "        {0.040f, TreeKind::Spruce, 0.060f, TreeKind::Oak, 2, 2, Block::SpruceLog,\n"
        "         Block::SpruceLeaves}};"
    )
    return replace_once(text, old, new, "Biome.cpp profile table")


# ---------------------------------------------------------------- World.cpp
def world_relabel(text):
    old = "        if (generatorVersion >= WorldSave::FrozenRiverGeneratorVersion && riverChannel > 0.10f &&"
    new = (
        "        // WINDSWEPT_VARIANTS: broad patches of Windswept Hills become the Gravelly Hills or\n"
        "        // the Forest variant. Same terrain; only the label (and so surface and trees) changes.\n"
        "        if (generatorVersion >= WorldSave::WindsweptVariantsGeneratorVersion &&\n"
        "            column.biome == BiomeType::WindsweptHills) {\n"
        "            const float windsweptVariant =\n"
        "                fbm2(fieldSeed(seed, 276), x / 170.0f, z / 170.0f);\n"
        "            if (windsweptVariant > 0.12f) {\n"
        "                column.biome = BiomeType::WindsweptGravellyHills;\n"
        "            } else if (windsweptVariant < -0.12f) {\n"
        "                column.biome = BiomeType::WindsweptForest;\n"
        "            }\n"
        "        }\n" + old
    )
    return replace_once(text, old, new, "World.cpp relabel")


def world_surface(text):
    old = (
        "    } else if (generatorVersion >= WorldSave::WindsweptHillsGeneratorVersion &&\n"
        "               column.biome == BiomeType::WindsweptHills) {"
    )
    new = (
        "    } else if (generatorVersion >= WorldSave::WindsweptHillsGeneratorVersion &&\n"
        "               (column.biome == BiomeType::WindsweptHills ||\n"
        "                column.biome == BiomeType::WindsweptGravellyHills || // WINDSWEPT_VARIANTS\n"
        "                column.biome == BiomeType::WindsweptForest)) {"
    )
    text = replace_once(text, old, new, "World.cpp surface condition")
    old = (
        "        const float rockiness =\n"
        "            perlin2(fieldSeed(seed, 260), x / 9.0f, z / 9.0f) + (surfaceHeight - 38.0f) / 30.0f;"
    )
    new = (
        "        // WINDSWEPT_VARIANTS: Gravelly Hills are mostly gravel and rock, the Forest mostly grass.\n"
        "        const float variantRockBias = column.biome == BiomeType::WindsweptGravellyHills ? 0.50f\n"
        "                                      : column.biome == BiomeType::WindsweptForest      ? -0.30f\n"
        "                                                                                         : 0.0f;\n"
        "        const float rockiness = perlin2(fieldSeed(seed, 260), x / 9.0f, z / 9.0f) +\n"
        "                                (surfaceHeight - 38.0f) / 30.0f + variantRockBias;"
    )
    return replace_once(text, old, new, "World.cpp rockiness")


def world_shore(text):
    old = "                    column.biome == BiomeType::WindsweptHills) { // WINDSWEPT_HILLS"
    new = (
        "                    column.biome == BiomeType::WindsweptHills || // WINDSWEPT_HILLS\n"
        "                    column.biome == BiomeType::WindsweptGravellyHills || // WINDSWEPT_VARIANTS\n"
        "                    column.biome == BiomeType::WindsweptForest) {"
    )
    return replace_once(text, old, new, "World.cpp stony shore")


def world_density(text):
    # plant density: its own values for the two variants
    old = (
        "    case BiomeType::WindsweptHills:\n"
        "        return {0.10f, 0.0f, 0.0f, 0.0f}; // WINDSWEPT_HILLS"
    )
    new = (
        old + "\n"
        "    case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS: sparse tufts on gravel\n"
        "        return {0.04f, 0.0f, 0.0f, 0.0f};\n"
        "    case BiomeType::WindsweptForest: // WINDSWEPT_VARIANTS: grassier, a few ferns\n"
        "        return {0.14f, 0.0f, 0.0f, 0.03f};"
    )
    return replace_once(text, old, new, "World.cpp plant density")


def world_colors(text):
    # grass colour and foliage colour: same tints as Windswept Hills
    old = "    case BiomeType::WindsweptHills:\n        return {0.54f, 0.71f, 0.54f}; // WINDSWEPT_HILLS"
    new = (
        "    case BiomeType::WindsweptHills:\n"
        "    case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS\n"
        "    case BiomeType::WindsweptForest:\n"
        "        return {0.54f, 0.71f, 0.54f}; // WINDSWEPT_HILLS"
    )
    text = replace_once(text, old, new, "World.cpp grass tint")
    old = "    case BiomeType::WindsweptHills:\n        return {0.43f, 0.64f, 0.42f}; // WINDSWEPT_HILLS"
    new = (
        "    case BiomeType::WindsweptHills:\n"
        "    case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS\n"
        "    case BiomeType::WindsweptForest:\n"
        "        return {0.43f, 0.64f, 0.42f}; // WINDSWEPT_HILLS"
    )
    return replace_once(text, old, new, "World.cpp foliage tint")


def world_oak_wood(text):
    old = (
        "            if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion &&\n"
        "                (kind == TreeKind::Birch || kind == TreeKind::TallBirch)) {"
    )
    new = (
        "            if (generatorVersion >= WorldSave::WindsweptVariantsGeneratorVersion &&\n"
        "                column.biome == BiomeType::WindsweptForest && kind == TreeKind::Oak) {\n"
        "                logBlock = Block::Wood; // WINDSWEPT_VARIANTS: oak among the spruces\n"
        "                leavesBlock = Block::Leaves;\n"
        "            }\n" + old
    )
    return replace_once(text, old, new, "World.cpp oak wood")


# ---------------------------------------------------------------- main.cpp
def main_atmosphere(text):
    old = (
        "                case BiomeType::WindsweptHills:\n"
        "                    return {{0.95f, 0.98f, 1.03f}, {0.07f, 0.20f, 0.52f}};"
    )
    new = (
        "                case BiomeType::WindsweptHills:\n"
        "                case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS\n"
        "                case BiomeType::WindsweptForest:\n"
        "                    return {{0.95f, 0.98f, 1.03f}, {0.07f, 0.20f, 0.52f}};"
    )
    return replace_once(text, old, new, "main.cpp atmosphere")


def main_names(text):
    old = (
        "                case BiomeType::WindsweptHills:\n"
        "                    biomeName = \"Windswept Hills\";\n"
        "                    break;"
    )
    new = (
        old + "\n"
        "                case BiomeType::WindsweptGravellyHills: // WINDSWEPT_VARIANTS\n"
        "                    biomeName = \"Windswept Gravelly Hills\";\n"
        "                    break;\n"
        "                case BiomeType::WindsweptForest:\n"
        "                    biomeName = \"Windswept Forest\";\n"
        "                    break;"
    )
    return replace_once(text, old, new, "main.cpp biome names")


def main():
    patch_file(find("WorldSave.hpp"), [save_hpp])
    patch_file(find("WorldSave.cpp"), [save_cpp])
    patch_file(find("Biome.hpp", "biomes"), [biome_hpp])
    patch_file(find("Biome.cpp", "biomes"), [biome_cpp])
    patch_file(
        find("World.cpp"),
        [world_relabel, world_surface, world_shore, world_density, world_colors, world_oak_wood],
    )
    patch_file(find("main.cpp"), [main_atmosphere, main_names])
    print("\nDone. Rebuild, then make a NEW world (old worlds keep their old generator version).")


if __name__ == "__main__":
    main()
