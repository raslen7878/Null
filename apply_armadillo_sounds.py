#!/usr/bin/env python3
"""Registers the armadillo sounds.

Usage (from the project root, where MobSound.hpp and SoundManager.cpp live):
    python3 apply_armadillo_sounds.py path/to/MobSound.hpp path/to/SoundManager.cpp
Backups *.before_armadillo_sounds are written first.
"""
import shutil
import sys
from pathlib import Path

ENUM = '''    ArmadilloSay,
    ArmadilloHurt,
    ArmadilloHurtReduced,
    ArmadilloDeath,
    ArmadilloStep,
    ArmadilloRoll,
    ArmadilloUnrollStart,
    ArmadilloUnrollFinish,
'''
GAIN = '''    case MobSound::ArmadilloSay: return 0.8f;
    case MobSound::ArmadilloHurt: return 1.0f;
    case MobSound::ArmadilloHurtReduced: return 0.9f;
    case MobSound::ArmadilloDeath: return 1.0f;
    case MobSound::ArmadilloStep: return 0.35f;
    case MobSound::ArmadilloRoll:
    case MobSound::ArmadilloUnrollStart:
    case MobSound::ArmadilloUnrollFinish: return 0.8f;
'''
SOURCES = '''        {MobSound::ArmadilloSay, "entities/armadillo", numberedNames("ambient", 8)},
        {MobSound::ArmadilloHurt, "entities/armadillo", numberedNames("hurt", 5)},
        {MobSound::ArmadilloHurtReduced, "entities/armadillo", numberedNames("hurt_reduced", 4)},
        {MobSound::ArmadilloDeath, "entities/armadillo", numberedNames("death", 4)},
        {MobSound::ArmadilloStep, "entities/armadillo", numberedNames("step", 5)},
        {MobSound::ArmadilloRoll, "entities/armadillo", numberedNames("roll", 4)},
        {MobSound::ArmadilloUnrollStart, "entities/armadillo", {"unroll_start.ogg"}},
        {MobSound::ArmadilloUnrollFinish, "entities/armadillo", numberedNames("unroll_finish", 2)},
'''


def patch(path, anchor, addition):
    text = path.read_text()
    if 'Armadillo' in text:
        sys.exit(f'{path} already contains armadillo sounds.')
    if text.count(anchor) != 1:
        sys.exit(f'Anchor found {text.count(anchor)} times in {path}: {anchor.strip()!r}')
    return text.replace(anchor, anchor + addition)


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    header, source = Path(sys.argv[1]), Path(sys.argv[2])
    new_header = patch(header, '    WaterAmbient,\n', ENUM)
    text = patch(source, '    case MobSound::WaterAmbient: return 0.5f;\n', GAIN)
    anchor = '        {MobSound::WaterAmbient, "environment/water", {"water.ogg"}},\n'
    if text.count(anchor) != 1:
        sys.exit(f'Anchor found {text.count(anchor)} times in {source}: {anchor.strip()!r}')
    new_source = text.replace(anchor, anchor + SOURCES)
    for path in (header, source):
        shutil.copy2(path, str(path) + '.before_armadillo_sounds')
    header.write_text(new_header)
    source.write_text(new_source)
    print('Patched', header, 'and', source)


if __name__ == '__main__':
    main()
