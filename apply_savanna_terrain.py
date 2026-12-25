#!/usr/bin/env python3
"""Savanna terrain variants: plateaus and windswept hills.

Usage (from the project root):
    python3 apply_savanna_terrain.py src/World.cpp src/WorldSave.hpp src/WorldSave.cpp

Both variants are terrain shapes INSIDE the existing Savanna biome (no new
BiomeType), so trees, plants, colours, mob spawns and the biome table keep
working unchanged:
  * plateau: a flat, raised area with a rocky (stone / coarse dirt) cliff band
  * windswept: hilly ridges with stone and coarse dirt patches among the grass
Only NEW worlds get it (a new generator version, read from WorldSave.hpp as
highest + 1). Nothing is written unless every edit can be applied; backups
*.before_savanna_terrain are written first.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = 'SAVANNA_TERRAIN'
NEW_NAME = 'SavannaTerrainGeneratorVersion'

HEIGHT_OLD = (
    '    const float savannaHeight = 21.0f + continental * 10.0f + hills * 4.0f + detail * 0.8f;\n'
    '    height = lerp(height, savannaHeight, savannaWeight);\n')
HEIGHT_NEW = (
    '    // ' + MARK + ': plateaus (flat, raised, rocky cliffs) and windswept hills\n'
    '    // inside the savanna. Tune the constants below.\n'
    '    float plateauWeight = 0.0f;\n'
    '    float windsweptWeight = 0.0f;\n'
    '    float savannaHeight = 21.0f + continental * 10.0f + hills * 4.0f + detail * 0.8f;\n'
    '    if (generatorVersion >= WorldSave::' + NEW_NAME + ') {\n'
    '        constexpr float PlateauRise = 11.0f;       // blocks above the plain\n'
    '        constexpr float WindsweptRelief = 14.0f;   // extra ridge height\n'
    '        const float plateauField =\n'
    '            fbm2(fieldSeed(seed, 132), x / 240.0f, z / 240.0f, 2) + jitter;\n'
    '        const float windsweptField =\n'
    '            fbm2(fieldSeed(seed, 133), x / 200.0f, z / 200.0f, 2) + jitter;\n'
    '        plateauWeight = smoothStep(0.10f, 0.16f, plateauField);   // narrow band = cliffs\n'
    '        windsweptWeight = (1.0f - plateauWeight)\n'
    '            * smoothStep(0.12f, 0.24f, windsweptField);\n'
    '        const float plateauTop = 21.0f + continental * 10.0f + PlateauRise\n'
    '            + detail * 0.6f;\n'
    '        savannaHeight = lerp(savannaHeight, plateauTop, plateauWeight);\n'
    '        savannaHeight += windsweptWeight\n'
    '            * (4.0f + ridge * WindsweptRelief + hills * 5.0f);\n'
    '    }\n'
    '    height = lerp(height, savannaHeight, savannaWeight);\n')

SURFACE_OLD = (
    '    } else if (column.biome == BiomeType::Savanna\n'
    '               && perlin2(fieldSeed(seed, 51), x / 11.0f, z / 11.0f) > 0.3f) {\n')
SURFACE_NEW = (
    '    } else if (column.biome == BiomeType::Savanna\n'
    '               && generatorVersion >= WorldSave::' + NEW_NAME + '\n'
    '               && plateauWeight > 0.04f && plateauWeight < 0.96f) {\n'
    '        // ' + MARK + ': rocky cliff band around a plateau\n'
    '        column.top = perlin2(fieldSeed(seed, 135), x / 6.0f, z / 6.0f) > -0.15f\n'
    '            ? Block::Stone : Block::CoarseDirt;\n'
    '    } else if (column.biome == BiomeType::Savanna\n'
    '               && generatorVersion >= WorldSave::' + NEW_NAME + '\n'
    '               && windsweptWeight > 0.25f) {\n'
    '        // ' + MARK + ': stone and coarse dirt patches on windswept hills\n'
    '        const float patch = perlin2(fieldSeed(seed, 136), x / 9.0f, z / 9.0f);\n'
    '        column.top = patch > 0.30f ? Block::Stone\n'
    '            : (patch < -0.40f ? Block::CoarseDirt : Block::Grass);\n') + SURFACE_OLD

CONSTANT = re.compile(
    r'^\s*static constexpr std::uint32_t (\w+GeneratorVersion) = (\d+);', re.M)
CURRENT = re.compile(
    r'^(\s*static constexpr std::uint32_t GeneratorVersion = )(\w+);[^\n]*\n', re.M)
CPP_ANCHOR = '                && generator != GeneratorVersion)\n'


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        sys.exit(f'{label}: anchor found {count} times (expected 1):\n{old}')
    return text.replace(old, new)


def patch_header(text, label):
    constants = {name: int(number) for name, number in CONSTANT.findall(text)}
    match = CURRENT.search(text)
    if not constants or match is None:
        sys.exit(f'{label}: could not find the generator version constants.')
    previous_alias = match.group(2)
    number = max(constants.values()) + 1
    new_lines = (
        f'    static constexpr std::uint32_t {NEW_NAME} = {number};   // {MARK}\n'
        f'    static constexpr std::uint32_t GeneratorVersion = {NEW_NAME};\n')
    return (text[:match.start()] + new_lines + text[match.end():],
            list(constants), previous_alias, number)


def patch_cpp(text, label, names, previous_alias):
    # Every older version must stay loadable (the previous "current" one included).
    missing = [n for n in names if n != NEW_NAME and n not in text]
    if previous_alias not in missing and previous_alias not in text:
        missing.append(previous_alias)
    lines = ''.join(
        f'                && generator != WorldSave::{n}   // {MARK}\n' for n in missing)
    return replace_once(text, CPP_ANCHOR, lines + CPP_ANCHOR, label), missing


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    world, header, source = (Path(a) for a in sys.argv[1:])
    originals = {p: p.read_text() for p in (world, header, source)}
    for path, text in originals.items():
        if MARK in text:
            sys.exit(f'{path} already contains {MARK}.')

    new_world = replace_once(originals[world], HEIGHT_OLD, HEIGHT_NEW, str(world))
    new_world = replace_once(new_world, SURFACE_OLD, SURFACE_NEW, str(world))
    new_header, names, previous_alias, number = patch_header(
        originals[header], str(header))
    new_source, added = patch_cpp(originals[source], str(source), names, previous_alias)

    for path in originals:
        shutil.copy2(path, str(path) + '.before_savanna_terrain')
    world.write_text(new_world)
    header.write_text(new_header)
    source.write_text(new_source)
    print(f'New generator version: {number} (previous: {previous_alias})')
    print('Versions added to the accepted list:', ', '.join(added) or 'none')


if __name__ == '__main__':
    main()
