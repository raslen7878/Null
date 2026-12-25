#!/usr/bin/env python3
"""apply_pufferfish_key.py - key M spawns a pufferfish 2.5 blocks in front of you.

Run from the project root:  python3 apply_pufferfish_key.py

Use it in the water: kill the pufferfish and it drops the Pufferfish item (a dead
pufferfish drops one since apply_nautilus_ride.py). Then hold it near a nautilus
and right click to tame it.
Backup: main.cpp.before_pufferfish_key. Nothing is written unless the edit can be applied.
"""
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}

ANCHOR = '        spawnDrownedKeyWasDown = spawnDrownedKeyDown;\n'
NEW = r'''        // TEST: M spawns a pufferfish 2.5 blocks in front of the player (it needs water).
        static bool spawnPufferfishKeyWasDown = false;
        const bool spawnPufferfishKeyDown = glfwGetKey(window, GLFW_KEY_X) == GLFW_PRESS;
        if (spawnPufferfishKeyDown && !spawnPufferfishKeyWasDown
            && !inventoryOpen && !craftingOpen) {
            const Vec3 f = camera.forward();
            const float length = std::sqrt(f.x * f.x + f.z * f.z);
            const float fx = length > 0.001f ? f.x / length : 1.0f;
            const float fz = length > 0.001f ? f.z / length : 0.0f;
            const Vec3 feet = player.position();
            entityManager.spawn(std::make_unique<Fish>(
                Vec3{feet.x + fx * 2.5f, feet.y + 0.5f, feet.z + fz * 2.5f},
                FishModel::Variant::Pufferfish));
        }
        spawnPufferfishKeyWasDown = spawnPufferfishKeyDown;
'''


def main():
    hits = []
    for p in Path('.').rglob('main.cpp'):
        if set(p.parts[:-1]) & SKIP_DIRS or any(x.startswith('build') for x in p.parts[:-1]):
            continue
        text = p.read_text(encoding='utf-8', errors='ignore')
        if 'spawnDrownedKeyWasDown' in text and 'FishModel' in text:
            hits.append(p)
    if len(hits) != 1:
        sys.exit('Expected exactly one main.cpp with the debug keys, found %d: %s'
                 % (len(hits), [str(h) for h in hits]))
    path = hits[0]
    text = path.read_text(encoding='utf-8')
    if 'spawnPufferfishKeyWasDown' in text:
        sys.exit('The pufferfish key already exists; nothing changed.')
    if text.count(ANCHOR) != 1:
        sys.exit('%s: anchor found %d times (expected 1):\n%s' % (path, text.count(ANCHOR), ANCHOR))
    shutil.copy2(path, str(path) + '.before_pufferfish_key')
    path.write_text(text.replace(ANCHOR, ANCHOR + NEW), encoding='utf-8')
    print('Patched', path)
    print('Rebuild:  cmake --build build -j   (M = pufferfish in front of you, in the water)')


if __name__ == '__main__':
    main()
