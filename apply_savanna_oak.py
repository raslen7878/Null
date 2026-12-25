#!/usr/bin/env python3
"""Savanna: about one tree in five is an oak instead of an acacia.

Usage (from the project root):
    python3 apply_savanna_oak.py src/World.cpp src/WorldSave.hpp src/WorldSave.cpp

Tree positions and spacing do not change, only the kind of some trees. Only NEW
worlds get it (a new generator version, read from WorldSave.hpp as highest + 1),
so existing worlds and their saved edits stay valid.
Nothing is written unless every edit can be applied; backups
*.before_savanna_oak are written first.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = 'SAVANNA_OAK'
NEW_NAME = 'SavannaOakGeneratorVersion'
OAK_SHARE = '0.20f'   # fraction of savanna trees that become oaks

SALT_OLD = 'constexpr std::uint64_t LeafSalt = 13;\n'
SALT_NEW = SALT_OLD + 'constexpr std::uint64_t SavannaOakSalt = 131;   // ' + MARK + '\n'

KIND_OLD = ('        kind = selectBiomeTree(column.biome, column.top, roll);\n'
            '    }\n'
            '    if (kind == TreeKind::None) return kind;\n')
KIND_NEW = (
    '        kind = selectBiomeTree(column.biome, column.top, roll);\n'
    '    }\n'
    '    // ' + MARK + ': a few oaks among the acacias (same positions, other kind).\n'
    '    if (generatorVersion >= WorldSave::' + NEW_NAME + '\n'
    '        && column.biome == BiomeType::Savanna && kind == TreeKind::Acacia\n'
    '        && coordinateRandom(seed, worldX, worldZ, SavannaOakSalt) < ' + OAK_SHARE + ') {\n'
    '        kind = TreeKind::Oak;\n'
    '    }\n'
    '    if (kind == TreeKind::None) return kind;\n')

BLOCKS_OLD = ('            if (generatorVersion >= WorldSave::BiomeExpansion2GeneratorVersion\n'
              '                && kind == TreeKind::Birch) {\n')
BLOCKS_NEW = (
    '            if (generatorVersion >= WorldSave::' + NEW_NAME + '\n'
    '                && column.biome == BiomeType::Savanna && kind == TreeKind::Oak) {\n'
    '                logBlock = Block::Wood;       // ' + MARK + ': oak in the acacia biome\n'
    '                leavesBlock = Block::Leaves;\n'
    '            }\n' + BLOCKS_OLD)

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

    new_world = originals[world]
    new_world = replace_once(new_world, SALT_OLD, SALT_NEW, str(world))
    new_world = replace_once(new_world, KIND_OLD, KIND_NEW, str(world))
    new_world = replace_once(new_world, BLOCKS_OLD, BLOCKS_NEW, str(world))
    new_header, names, previous_alias, number = patch_header(
        originals[header], str(header))
    new_source, added = patch_cpp(originals[source], str(source), names, previous_alias)

    for path in originals:
        shutil.copy2(path, str(path) + '.before_savanna_oak')
    world.write_text(new_world)
    header.write_text(new_header)
    source.write_text(new_source)
    print(f'New generator version: {number} (previous: {previous_alias})')
    print('Versions added to the accepted list:', ', '.join(added) or 'none')


if __name__ == '__main__':
    main()
