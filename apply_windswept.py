#!/usr/bin/env python3
"""Windswept Hills: a hilly biome with gravel and bare stone among the grass.

Usage (normally run by apply_all.py; every file is passed as KEY=PATH):
    python3 apply_windswept.py biome_h=src/biomes/Biome.hpp biome_cpp=src/biomes/Biome.cpp \
        world=src/World.cpp save_h=src/WorldSave.hpp save_cpp=src/WorldSave.cpp main=src/main.cpp

What it adds:
  * BiomeType::WindsweptHills (appended, so saved biome ids stay valid) with a climate
    signature that makes it cover about 4 to 5 percent of the land, in the hilly parts
    of temperate areas (it takes land from forests, plains, savanna and meadow);
  * surface: grass, with gravel and bare stone patches that grow with the altitude;
  * sparse spruce trees, grey-green grass, the same sky and fog as the mountains,
    stony shore on the coast, a name in the F3 screen;
  * llamas also live there (vanilla), if the llama is installed;
  * a new generator version: only NEW worlds get it.
Nothing is written unless every edit can be applied; backups *.before_windswept
are written first.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = 'WindsweptHills'
NEW_NAME = 'WindsweptHillsGeneratorVersion'
TAG = 'WINDSWEPT_HILLS'
KEYS = ['biome_h', 'biome_cpp', 'world', 'save_h', 'save_cpp', 'main']

# climate signature: temperature, moisture, continentalness, relief, variation, preference
SIGNATURE = '0.08f, 0.06f, 0.20f, 0.30f, -0.45f, -0.02f'


class PatchError(Exception):
    pass


def sub_once(text, old, new, label):
    found = text.count(old)
    if found != 1:
        raise PatchError(f'{label}: expected 1 occurrence, found {found}:\n{old}')
    return text.replace(old, new)


def insert_before_close(text, start_pattern, closing, new, label):
    match = re.search(start_pattern, text, re.M)
    if match is None:
        raise PatchError(f'{label}: table not found ({start_pattern})')
    close = text.index(closing, match.end())
    before = text[:close].rstrip()
    return before + ('' if before.endswith(',') else ',') + '\n' + new + text[close:]


# --------------------------------------------------------------------------- Biome
def patch_biome_h(text):
    match = re.search(r'(\n)([ \t]*)(SnowyTundra = SnowyPlains \};)', text)
    if match is None:
        raise PatchError('Biome.hpp: the "SnowyTundra = SnowyPlains };" end of the enum was not found')
    indent = match.group(2)
    text = (text[:match.start()] + f'\n{indent}// {TAG}: appended, order = profile table.\n'
            f'{indent}WindsweptHills,\n{indent}SnowyTundra = SnowyPlains }};'
            + text[match.end():])
    return add_flag_to_declaration(text)


def add_flag_to_declaration(text):
    match = re.search(r'(BiomeType selectBiomeForClimate\(const BiomeClimateSample& climate,.*?)(\);)',
                      text, re.S)
    if match is None:
        raise PatchError('Biome.hpp: the selectBiomeForClimate declaration was not found')
    return (text[:match.end(1)] + ',\n                                bool includeWindsweptHills = false'
            + text[match.end(1):])


def patch_biome_cpp(text):
    match = re.search(r'std::array<ClimateSignature, (\d+)> ClimateSignatures\{\{', text)
    if match is None:
        raise PatchError('Biome.cpp: the ClimateSignatures table was not found')
    text = text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):]
    text = insert_before_close(
        text, r'std::array<ClimateSignature, \d+> ClimateSignatures\{\{', '\n}};',
        f'    // {TAG}: hilly, temperate, a little moist; rarely reached relief values are\n'
        f'    // why it sits at 0.30 (the field rarely goes above 0.4).\n'
        f'    {{BiomeType::WindsweptHills, {SIGNATURE}}}', 'Biome.cpp (signature)')
    text = insert_before_close(
        text, r'static const BiomeProfile Profiles\[\] = \{', '\n    };',
        f'        // {TAG}: a few spruces on the grassy parts\n'
        '        {0.012f, TreeKind::Spruce, 0.0f, TreeKind::None, 3, 1,\n'
        '            Block::SpruceLog, Block::SpruceLeaves}', 'Biome.cpp (profile)')
    match = re.search(r'(BiomeType selectBiomeForClimate\(const BiomeClimateSample& climate,.*?)(\) \{)',
                      text, re.S)
    if match is None:
        raise PatchError('Biome.cpp: the selectBiomeForClimate definition was not found')
    text = (text[:match.end(1)] + ',\n                                bool includeWindsweptHills'
            + text[match.end(1):])
    return sub_once(
        text, '    for (const ClimateSignature& signature : ClimateSignatures) {\n',
        '    for (const ClimateSignature& signature : ClimateSignatures) {\n'
        '        if (signature.biome == BiomeType::WindsweptHills && !includeWindsweptHills) continue;\n',
        'Biome.cpp (loop)')


# --------------------------------------------------------------------------- World
SURFACE_ANCHOR = '    } else if (expanded && column.biome == BiomeType::Badlands) {\n'
SURFACE_NEW = (
    '    } else if (generatorVersion >= WorldSave::' + NEW_NAME + '\n'
    '               && column.biome == BiomeType::WindsweptHills) {\n'
    '        // ' + TAG + ': grass with gravel and bare stone, rockier the higher it is.\n'
    '        const float rockiness = perlin2(fieldSeed(seed, 260), x / 9.0f, z / 9.0f)\n'
    '            + (surfaceHeight - 38.0f) / 30.0f;\n'
    '        column.top = rockiness > 0.62f ? Block::Stone\n'
    '            : (rockiness > 0.38f ? Block::Gravel : Block::Grass);\n') + SURFACE_ANCHOR


def patch_world(text):
    text = sub_once(
        text, '            generatorVersion >= WorldSave::JaggedPeaksGeneratorVersion);\n',
        '            generatorVersion >= WorldSave::JaggedPeaksGeneratorVersion,\n'
        '            generatorVersion >= WorldSave::' + NEW_NAME + ');\n', 'World.cpp (call)')
    text = sub_once(text, SURFACE_ANCHOR, SURFACE_NEW, 'World.cpp (surface)')
    text = sub_once(
        text, '    case BiomeType::Mountains: return {0.54f, 0.71f, 0.54f};   // VANILLA_COLOR: #8AB689\n',
        '    case BiomeType::Mountains: return {0.54f, 0.71f, 0.54f};   // VANILLA_COLOR: #8AB689\n'
        '    case BiomeType::WindsweptHills: return {0.54f, 0.71f, 0.54f};   // ' + TAG + '\n',
        'World.cpp (grass tint)')
    text = sub_once(
        text, '    case BiomeType::Mountains: return {0.43f, 0.64f, 0.42f};   // #6DA36B\n',
        '    case BiomeType::Mountains: return {0.43f, 0.64f, 0.42f};   // #6DA36B\n'
        '    case BiomeType::WindsweptHills: return {0.43f, 0.64f, 0.42f};   // ' + TAG + '\n',
        'World.cpp (foliage tint)')
    text = sub_once(
        text, '    case BiomeType::Mountains:   return {0.08f, 0.0f, 0.0f, 0.0f};\n',
        '    case BiomeType::Mountains:   return {0.08f, 0.0f, 0.0f, 0.0f};\n'
        '    case BiomeType::WindsweptHills: return {0.10f, 0.0f, 0.0f, 0.0f};   // ' + TAG + '\n',
        'World.cpp (plants)')
    return sub_once(
        text,
        '                if (column.biome == BiomeType::Mountains) {\n'
        '                    column.biome = BiomeType::StonyShore;\n',
        '                if (column.biome == BiomeType::Mountains\n'
        '                    || column.biome == BiomeType::WindsweptHills) {   // ' + TAG + '\n'
        '                    column.biome = BiomeType::StonyShore;\n', 'World.cpp (shore)')


# --------------------------------------------------------------------------- main.cpp
LLAMA_OLD = '                        if (world.biomeAtWorld(x, z) != BiomeType::Savanna) continue;\n'
LLAMA_NEW = (
    '                        {   // ' + TAG + ': llamas live in the savanna and on windswept hills\n'
    '                            const BiomeType llamaBiome = world.biomeAtWorld(x, z);\n'
    '                            if (llamaBiome != BiomeType::Savanna\n'
    '                                && llamaBiome != BiomeType::WindsweptHills) {\n'
    '                                continue;\n'
    '                            }\n'
    '                        }\n')


def patch_main(text):
    text = sub_once(
        text, '                    case BiomeType::DarkForest: biomeName = "Dark Forest"; break;\n',
        '                    case BiomeType::DarkForest: biomeName = "Dark Forest"; break;\n'
        '                    case BiomeType::WindsweptHills: biomeName = "Windswept Hills"; break;\n',
        'main.cpp (name)')
    text = sub_once(
        text, '                case BiomeType::DarkForest: return {{0.88f, 0.94f, 0.87f}, {0.06f, 0.20f, 0.48f}};\n',
        '                case BiomeType::DarkForest: return {{0.88f, 0.94f, 0.87f}, {0.06f, 0.20f, 0.48f}};\n'
        '                case BiomeType::WindsweptHills: return {{0.95f, 0.98f, 1.03f}, {0.07f, 0.20f, 0.52f}};\n',
        'main.cpp (fog)')
    if text.count(LLAMA_OLD) == 1:
        text = text.replace(LLAMA_OLD, LLAMA_NEW)
    return text


# --------------------------------------------------------------------------- versions
CONSTANT = re.compile(r'^\s*static constexpr std::uint32_t (\w+GeneratorVersion) = (\d+);', re.M)
CURRENT = re.compile(r'^(\s*static constexpr std::uint32_t GeneratorVersion = )(\w+);[^\n]*\n', re.M)
CPP_ANCHOR = '                && generator != GeneratorVersion)\n'


def patch_header(text):
    constants = {name: int(number) for name, number in CONSTANT.findall(text)}
    match = CURRENT.search(text)
    if not constants or match is None:
        raise PatchError('WorldSave.hpp: could not find the generator version constants')
    previous_alias = match.group(2)
    number = max(constants.values()) + 1
    lines = (f'    static constexpr std::uint32_t {NEW_NAME} = {number};   // {TAG}\n'
             f'    static constexpr std::uint32_t GeneratorVersion = {NEW_NAME};\n')
    return (text[:match.start()] + lines + text[match.end():], list(constants),
            previous_alias, number)


def patch_save_cpp(text, names, previous_alias):
    missing = [n for n in names if n != NEW_NAME and n not in text]
    if previous_alias not in missing and previous_alias not in text:
        missing.append(previous_alias)
    lines = ''.join(f'                && generator != WorldSave::{n}   // {TAG}\n' for n in missing)
    return sub_once(text, CPP_ANCHOR, lines + CPP_ANCHOR, 'WorldSave.cpp'), missing


def main():
    arguments = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    missing_keys = [k for k in KEYS if k not in arguments]
    if missing_keys:
        sys.exit(__doc__ + '\nMissing: ' + ', '.join(missing_keys))
    paths = {k: Path(arguments[k]) for k in KEYS}
    texts = {k: p.read_text() for k, p in paths.items()}
    if MARK in texts['biome_h']:
        sys.exit('Windswept Hills is already installed (already applied); nothing changed.')
    try:
        texts['biome_h'] = patch_biome_h(texts['biome_h'])
        texts['biome_cpp'] = patch_biome_cpp(texts['biome_cpp'])
        texts['world'] = patch_world(texts['world'])
        texts['main'] = patch_main(texts['main'])
        texts['save_h'], names, previous_alias, number = patch_header(texts['save_h'])
        texts['save_cpp'], added = patch_save_cpp(texts['save_cpp'], names, previous_alias)
    except PatchError as error:
        sys.exit(f'Could not apply the Windswept Hills patch: {error}\nNothing was written.')
    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_windswept')
    for key, path in paths.items():
        path.write_text(texts[key])
    print(f'Patched {len(paths)} files. New generator version: {number} (previous: {previous_alias})')


if __name__ == '__main__':
    main()
