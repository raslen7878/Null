#!/usr/bin/env python3
"""Adds the armadillo peek and landing sounds.

Usage (from the project root, use your real paths):
    python3 apply_armadillo_sounds_more.py src/MobSound.hpp src/SoundManager.cpp
Run apply_armadillo_sounds.py first. Backups *.before_armadillo_sounds_more are
written first, and nothing is written unless every edit can be applied.
"""
import shutil
import sys
from pathlib import Path

EDITS = [
    (0, '    ArmadilloUnrollFinish,\n',
     '    ArmadilloUnrollFinish,\n    ArmadilloPeek,\n    ArmadilloLand,\n'),
    (1, '    case MobSound::ArmadilloUnrollFinish: return 0.8f;\n',
     '    case MobSound::ArmadilloUnrollFinish: return 0.8f;\n'
     '    case MobSound::ArmadilloPeek: return 0.7f;\n'
     '    case MobSound::ArmadilloLand: return 0.6f;\n'),
    (1, '        {MobSound::ArmadilloUnrollFinish, "entities/armadillo", numberedNames("unroll_finish", 2)},\n',
     '        {MobSound::ArmadilloUnrollFinish, "entities/armadillo", numberedNames("unroll_finish", 2)},\n'
     '        {MobSound::ArmadilloPeek, "entities/armadillo", {"peek.ogg"}},\n'
     '        {MobSound::ArmadilloLand, "entities/armadillo", numberedNames("land", 4)},\n'),
]


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    paths = [Path(a) for a in sys.argv[1:]]
    texts = [p.read_text() for p in paths]
    if any('ArmadilloPeek' in t for t in texts):
        sys.exit('Peek and land sounds are already registered.')
    for index, old, new in EDITS:
        count = texts[index].count(old)
        if count != 1:
            sys.exit(f'{paths[index]}: anchor found {count} times (expected 1). '
                     f'Did you run apply_armadillo_sounds.py first?\n{old}')
        texts[index] = texts[index].replace(old, new)
    for path in paths:
        shutil.copy2(path, str(path) + '.before_armadillo_sounds_more')
    for path, text in zip(paths, texts):
        path.write_text(text)
    print('Patched:', *paths)


if __name__ == '__main__':
    main()
