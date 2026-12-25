#!/usr/bin/env python3
"""Leaf colours: spruce, birch and cherry leaves keep their own colour; a calmer Dark Forest.

The bug: the atlas generator already multiplies the grey spruce and birch textures by their
fixed vanilla colours, but the game also multiplied ALL leaves by the biome foliage colour,
so spruce and birch were tinted twice (very dark, very green). Dark oak leaves, which are
grey in the atlas, got the same bright forest green as oak.

What this patch does:
  * Chunk.hpp : spruce, birch and cherry leaves are not tinted by the biome any more
                (hasFixedLeafColor). They keep the colour of the atlas, like in vanilla:
                spruce dark grey-green, birch yellow-green, cherry pink.
  * World.cpp : the Dark Forest foliage colour is less bright and less saturated, which is
                the colour of the dark oak leaves (and of the oaks of that biome).
Colours only: no saved data changes, so it also applies to existing worlds.

Usage (normally run by apply_all.py; every file is passed as KEY=PATH):
    python3 apply_leaf_colors.py chunk_h=src/Chunk.hpp world=src/World.cpp
Nothing is written unless every edit can be applied; backups *.before_leaf_colors are
written first.
"""
import re
import shutil
import sys
from pathlib import Path

MARK = 'hasFixedLeafColor'
KEYS = ['chunk_h', 'world']

# Dark Forest foliage (r, g, b in 0..1): was 0.35, 0.68, 0.19 (#59AE30, the same as Forest)
DARK_FOREST_FOLIAGE = '0.30f, 0.50f, 0.18f'   # about #4D802E


class PatchError(Exception):
    pass


HELPER = '''
// LEAF_COLORS: these leaves carry their final colour in the atlas (the atlas generator
// multiplies the grey spruce and birch textures by their vanilla colour, and the cherry
// texture is pink already), so the biome foliage tint must not be applied on top of it.
inline bool hasFixedLeafColor(Block block) {
    return block == Block::SpruceLeaves || block == Block::BirchLeaves
        || block == Block::CherryLeaves;
}
'''

FOLIAGE_OLD = '        const bool foliage = isLeavesBlock(block);\n'
FOLIAGE_NEW = ('        const bool foliage = isLeavesBlock(block)\n'
               '            && !hasFixedLeafColor(block);   // LEAF_COLORS\n')


def patch_chunk_h(text):
    match = re.search(r'inline bool isLeavesBlock\(Block block\) \{.*?\n\}\n', text, re.S)
    if match is None:
        raise PatchError('Chunk.hpp: isLeavesBlock was not found')
    found = text.count(FOLIAGE_OLD)
    if found != 2:
        raise PatchError('Chunk.hpp: expected 2 lines "' + FOLIAGE_OLD.strip()
                         + f'" (the two tint decisions), found {found}')
    text = text[:match.end()] + HELPER + text[match.end():]
    return text.replace(FOLIAGE_OLD, FOLIAGE_NEW)


def patch_world(text):
    old = '    case BiomeType::DarkForest: return {0.35f, 0.68f, 0.19f};\n'
    if text.count(old) != 1:
        raise PatchError('World.cpp: the Dark Forest foliage colour line was not found exactly once '
                         '(already changed by hand?)')
    return text.replace(
        old, '    case BiomeType::DarkForest: return {' + DARK_FOREST_FOLIAGE + '};   // LEAF_COLORS\n')


def main():
    arguments = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    missing = [k for k in KEYS if k not in arguments]
    if missing:
        sys.exit(__doc__ + '\nMissing: ' + ', '.join(missing))
    paths = {k: Path(arguments[k]) for k in KEYS}
    texts = {k: p.read_text() for k, p in paths.items()}
    if MARK in texts['chunk_h']:
        sys.exit('The leaf colours patch is already applied; nothing changed.')
    try:
        texts['chunk_h'] = patch_chunk_h(texts['chunk_h'])
        texts['world'] = patch_world(texts['world'])
    except PatchError as error:
        sys.exit(f'Could not apply the leaf colours patch: {error}\nNothing was written.')
    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_leaf_colors')
    for key, path in paths.items():
        path.write_text(texts[key])
    print('Patched', *paths.values())
    print('Colours only: rebuild, no new world needed.')


if __name__ == '__main__':
    main()
