#!/usr/bin/env python3
"""Savanna: coarse dirt patches instead of dirt-path patches.

Usage (from the project root):
    python3 apply_savanna_coarse_dirt.py src/World.cpp src/biomes/Biome.cpp \
        src/WorldSave.hpp src/WorldSave.cpp

Only NEW worlds get coarse dirt (a new generator version). Existing worlds keep
their old terrain, so the edits already saved in them stay valid.
The new version number is read from WorldSave.hpp (highest + 1).
Nothing is written unless every edit can be applied; backups
*.before_savanna_coarse_dirt are written first.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = 'SAVANNA_COARSE_DIRT'
NEW_NAME = 'SavannaCoarseDirtGeneratorVersion'

WORLD_OLD = '        column.top = Block::Dirt;    // dry bare patches in the grass\n'
WORLD_NEW = (
    '        // ' + MARK + ': vanilla savannas have coarse dirt patches. Older worlds keep\n'
    '        // their dirt (which was drawn as a dirt path).\n'
    '        column.top = generatorVersion >= WorldSave::' + NEW_NAME + '\n'
    '            ? Block::CoarseDirt : Block::Dirt;\n')

BIOME_OLD = '        return (surface == Block::Grass || surface == Block::Dirt)\n'
BIOME_NEW = (
    '        return (surface == Block::Grass || surface == Block::Dirt\n'
    '                || surface == Block::CoarseDirt)   // ' + MARK + '\n')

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
    new_number = max(constants.values()) + 1
    new_lines = (
        f'    static constexpr std::uint32_t {NEW_NAME} = {new_number};   // {MARK}\n'
        f'    static constexpr std::uint32_t GeneratorVersion = {NEW_NAME};\n')
    return (text[:match.start()] + new_lines + text[match.end():],
            list(constants), previous_alias, new_number)


def patch_cpp(text, label, names, previous_alias):
    # Every older version must stay loadable: add the ones the list does not
    # mention yet (the previous "current" version is always one of them).
    missing = [n for n in names if n != NEW_NAME and n not in text]
    if previous_alias not in missing and previous_alias not in text:
        missing.append(previous_alias)
    lines = ''.join(
        f'                && generator != WorldSave::{n}   // {MARK}\n' for n in missing)
    return replace_once(text, CPP_ANCHOR, lines + CPP_ANCHOR, label), missing


def main():
    if len(sys.argv) != 5:
        sys.exit(__doc__)
    world, biome, header, source = (Path(a) for a in sys.argv[1:])
    originals = {p: p.read_text() for p in (world, biome, header, source)}
    for path, text in originals.items():
        if MARK in text:
            sys.exit(f'{path} already contains {MARK}.')

    new_world = replace_once(originals[world], WORLD_OLD, WORLD_NEW, str(world))
    new_biome = replace_once(originals[biome], BIOME_OLD, BIOME_NEW, str(biome))
    new_header, names, previous_alias, number = patch_header(
        originals[header], str(header))
    new_source, added = patch_cpp(originals[source], str(source), names, previous_alias)

    for path in originals:
        shutil.copy2(path, str(path) + '.before_savanna_coarse_dirt')
    world.write_text(new_world)
    biome.write_text(new_biome)
    header.write_text(new_header)
    source.write_text(new_source)
    print(f'New generator version: {number} (previous: {previous_alias})')
    print('Versions now accepted when loading a world:', ', '.join(added) or 'none added')


if __name__ == '__main__':
    main()
