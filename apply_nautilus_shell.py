#!/usr/bin/env python3
"""apply_nautilus_shell.py - the nautilus shell item, its 5% drop, and a deeper spawn rule.

Run from the project root after apply_nautilus.py:  python3 apply_nautilus_shell.py

  * new item CraftItem::NautilusShell (icon assets/textures/items/nautilus_shell.png), in
    Inventory.hpp / Inventory.cpp, the UI atlas (TextureAtlas.hpp, generate_atlas.py) and the
    dropped-item models (DroppedItems.cpp);
  * a killed ADULT nautilus drops one shell with 5% chance (vanilla: 0-1, 5%);
  * natural spawning: a nautilus only appears where there are at least 5 blocks of water
    above its feet (so never near the surface), and in the frozen oceans always alone
    (vanilla group size 1 there, 1-3 elsewhere).
Backups *.before_nautilus_shell are written first. Nothing is written unless every edit
can be applied.

AFTER running it you MUST regenerate the UI atlas, then rebuild:
    python3 assets/textures/generate_atlas.py
    cmake --build build -j
"""
import re
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}


def find_one(name, marker, prefer=None):
    hits = []
    for p in Path(".").rglob(name):
        if set(p.parts[:-1]) & SKIP_DIRS:
            continue
        if any(part.startswith("build") for part in p.parts[:-1]):
            continue
        try:
            if marker in p.read_text(encoding="utf-8", errors="ignore"):
                hits.append(p)
        except OSError:
            pass
    if len(hits) > 1 and prefer:
        preferred = [h for h in hits if prefer in str(h)]
        if preferred:
            hits = preferred
    if len(hits) != 1:
        sys.exit("Expected exactly one %s containing '%s', found %d: %s"
                 % (name, marker, len(hits), [str(h) for h in hits]))
    return hits[0]


def edit_inventory_h(text):
    """Add NautilusShell = <Count> and bump Count."""
    start = text.find('enum class CraftItem')
    if start < 0:
        sys.exit('Inventory.hpp: enum class CraftItem not found')
    match = re.search(r'\n    Count = (\d+)\n\};', text[start:])
    if not match:
        sys.exit('Inventory.hpp: "Count = N" of CraftItem not found')
    value = int(match.group(1))
    begin = start + match.start()
    end = start + match.end()
    replacement = '\n    NautilusShell = %d,\n    Count = %d\n};' % (value, value + 1)
    return text[:begin] + replacement + text[end:]


def edit_inventory_cpp(text):
    for anchor in ('    case CraftItem::Egg: return "Egg";\n',
                   '    case CraftItem::Potato: return "Potato";\n'):
        if text.count(anchor) == 1:
            return text.replace(
                anchor, anchor + '    case CraftItem::NautilusShell: return "Nautilus shell";\n')
    sys.exit('Inventory.cpp: could not find where the item names are listed')


def edit_atlas_hpp(text):
    start = text.find('enum class UiTextureTile')
    if start < 0:
        sys.exit('TextureAtlas.hpp: enum class UiTextureTile not found')
    end = text.find('\n};', start)
    if end < 0:
        sys.exit('TextureAtlas.hpp: end of UiTextureTile not found')
    return text[:end] + '\n    NautilusShell,' + text[end:]


def edit_generate_atlas(text):
    start = text.find('UI_TILES = (')
    if start < 0:
        sys.exit('generate_atlas.py: UI_TILES not found')
    end = text.find('\n)\n', start)
    if end < 0:
        sys.exit('generate_atlas.py: end of UI_TILES not found')
    text = (text[:end] + '\n    ("items/nautilus_shell.png", "Nautilus shell"),' + text[end:])
    start = text.find('CENTERED_UI_TILES = {')
    if start < 0:
        sys.exit('generate_atlas.py: CENTERED_UI_TILES not found')
    end = text.find('\n}\n', start)
    if end < 0:
        sys.exit('generate_atlas.py: end of CENTERED_UI_TILES not found')
    return text[:end] + '\n    "items/nautilus_shell.png",' + text[end:]


def edit_dropped_items(text):
    anchors = ['    case CraftItem::Egg: return static_cast<int>(UiTextureTile::Egg);\n',
               '    case CraftItem::Potato: return static_cast<int>(UiTextureTile::Potato);\n']
    for anchor in anchors:
        if text.count(anchor) == 1:
            return text.replace(
                anchor, anchor + '    case CraftItem::NautilusShell:'
                                 ' return static_cast<int>(UiTextureTile::NautilusShell);\n')
    sys.exit('DroppedItems.cpp: could not find the item tile table')


DEATH_OLD = '        return;   // the nautilus shell would drop here (not added yet)\n'
DEATH_NEW = '''        if (!isBaby() && chance(0.05f)) {
            // Vanilla: 5% chance of one nautilus shell.
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::NautilusShell});
        }
        return;
'''


def edit_nautilus_cpp(text):
    if text.count(DEATH_OLD) != 1:
        sys.exit('Nautilus.cpp: death-drop anchor not found exactly once')
    return text.replace(DEATH_OLD, DEATH_NEW)


WATER_OLD = '                            for (int blockY = y; blockY < y + 2; ++blockY) {\n'
WATER_NEW = ('                            // At least 5 blocks of water above its feet: never near the surface.\n'
             '                            for (int blockY = y; blockY < y + 5; ++blockY) {\n')
GROUP_OLD = '''                    const int groupSize = std::min(
                        groupSizeDistribution(naturalMobSpawnRandom),
                        MaximumNaturalNautiluses - nautilusCount);
'''
GROUP_NEW = '''                    // Vanilla: a single nautilus in the frozen oceans, 1-3 elsewhere.
                    const BiomeType centerBiome = world.biomeAtWorld(centerX, centerZ);
                    const bool frozenOcean = centerBiome == BiomeType::FrozenOcean
                        || centerBiome == BiomeType::DeepFrozenOcean;
                    const int groupSize = frozenOcean ? 1 : std::min(
                        groupSizeDistribution(naturalMobSpawnRandom),
                        MaximumNaturalNautiluses - nautilusCount);
'''


def edit_main(text):
    # Only inside the nautilus spawn block (the squid block below has similar lines).
    start = text.find('        nautilusSpawnTimer -= deltaTime;\n')
    end = text.find('        squidSpawnTimer -= deltaTime;\n', start)
    if start < 0 or end < 0:
        sys.exit('main.cpp: the nautilus spawn block was not found (run apply_nautilus.py first)')
    block = text[start:end]
    for old, new in ((WATER_OLD, WATER_NEW), (GROUP_OLD, GROUP_NEW)):
        if block.count(old) != 1:
            sys.exit('main.cpp: nautilus spawn anchor not found exactly once:\n' + old)
        block = block.replace(old, new)
    return text[:start] + block + text[end:]


def main():
    nautilus = [p for p in Path('.').rglob('entities/mobs/passive/nautilus/Nautilus.cpp')
                if not (set(p.parts) & SKIP_DIRS)]
    if len(nautilus) > 1:
        preferred = [p for p in nautilus if p.parts[0] == 'src']
        if len(preferred) == 1:
            nautilus = preferred
    if len(nautilus) != 1:
        sys.exit('Nautilus.cpp not found (or several copies) - run apply_nautilus.py first')

    paths = {
        'inventory_h': find_one('Inventory.hpp', 'enum class CraftItem'),
        'inventory_cpp': find_one('Inventory.cpp', 'craftItemDisplayName'),
        'atlas_hpp': find_one('TextureAtlas.hpp', 'enum class UiTextureTile'),
        'generate': find_one('generate_atlas.py', 'CENTERED_UI_TILES', prefer='textures'),
        'dropped': find_one('DroppedItems.cpp', 'craftItemTile'),
        'nautilus_cpp': nautilus[0],
        'main': find_one('main.cpp', 'Nautilus>('),
    }
    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'NautilusShell' in texts['inventory_h']:
        sys.exit('The nautilus shell already exists; nothing changed.')

    texts['inventory_h'] = edit_inventory_h(texts['inventory_h'])
    texts['inventory_cpp'] = edit_inventory_cpp(texts['inventory_cpp'])
    texts['atlas_hpp'] = edit_atlas_hpp(texts['atlas_hpp'])
    texts['generate'] = edit_generate_atlas(texts['generate'])
    texts['dropped'] = edit_dropped_items(texts['dropped'])
    texts['nautilus_cpp'] = edit_nautilus_cpp(texts['nautilus_cpp'])
    texts['main'] = edit_main(texts['main'])

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_nautilus_shell')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')

    print('Patched:', *paths.values())
    print()
    print('Now regenerate the UI atlas and rebuild:')
    print('    python3 %s' % paths['generate'])
    print('    cmake --build build -j')


if __name__ == '__main__':
    main()
