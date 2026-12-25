#!/usr/bin/env python3
"""apply_chicken_items.py - feather, egg, chicken drops, egg laying, natural spawn.

Run from the project root AFTER apply_chicken.py:  python3 apply_chicken_items.py

What it does (backups *.before_chicken_items are written first):
  * Inventory.hpp / Inventory.cpp   - new items CraftItem::Feather and CraftItem::Egg
  * TextureAtlas.hpp                - UI tiles RawChicken, CookedChicken, Feather, Egg
  * TextureAtlasLayout.hpp          - UiRows 13 -> 14 (the UI atlas was full)
  * generate_atlas.py               - the four new tiles (items/chicken.png,
                                      cooked_chicken.png, feather.png, egg.png) and 14 rows
  * DroppedItems.cpp                - item icons; raw / cooked chicken now use their own
                                      icons instead of the mutton ones
  * MobSound.hpp / SoundManager.cpp - ChickenPlop (assets/audio/entities/chicken/plop.ogg)
  * Chicken.hpp / Chicken.cpp       - on death (adult): 0-2 feathers + 1 raw chicken;
                                      adults lay an egg every 5-10 minutes (vanilla)
  * main.cpp                        - chickens spawn naturally with the cows, sheep and
                                      pigs (pack weight 10, same biome rules)
Nothing is written unless every edit can be applied.

AFTER running it you MUST regenerate the UI atlas, then rebuild:
    python3 assets/textures/generate_atlas.py
    cmake --build build -j
(Without the new ui_atlas.png the dropped items fall back to flat models.)
"""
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


# ----------------------------------------------------------------- fragments

TILE_ENUM = '''    RawChicken,
    CookedChicken,
    Feather,
    Egg,
'''

UI_TILES_NEW = '''    ("items/chicken.png", "Raw chicken"),
    ("items/cooked_chicken.png", "Cooked chicken"),
    ("items/feather.png", "Feather"),
    ("items/egg.png", "Egg"),
'''

CENTERED_NEW = '''    "items/chicken.png", "items/cooked_chicken.png",
    "items/feather.png", "items/egg.png",
'''

ITEM_TILES_OLD = (
    '    case CraftItem::RawChicken: return static_cast<int>(UiTextureTile::RawMutton);\n'
    '    case CraftItem::CookedChicken: return static_cast<int>(UiTextureTile::CookedMutton);\n')
ITEM_TILES_NEW = (
    '    case CraftItem::RawChicken: return static_cast<int>(UiTextureTile::RawChicken);\n'
    '    case CraftItem::CookedChicken: return static_cast<int>(UiTextureTile::CookedChicken);\n'
    '    case CraftItem::Feather: return static_cast<int>(UiTextureTile::Feather);\n'
    '    case CraftItem::Egg: return static_cast<int>(UiTextureTile::Egg);\n')

DEATH_DROPS = '''        if (young) return;
        static std::mt19937 lootRandom{std::random_device{}()};
        const int feathers = std::uniform_int_distribution<int>(0, 2)(lootRandom);
        if (feathers > 0) {
            pendingDrops.push_back(
                {Block::Air, feathers, ToolType::None, 0, CraftItem::Feather});
        }
        pendingDrops.push_back(
            {Block::Air, 1, ToolType::None, 0, CraftItem::RawChicken});
        return;
'''

EGG_LAYING = '''    if (!isBaby()) {
        // Vanilla: an egg every 5 to 10 minutes (6000-12000 ticks).
        eggTimer -= deltaTime;
        if (eggTimer <= 0.0f) {
            eggTimer = randomRange(300.0f, 600.0f);
            pendingSounds.push_back(MobSound::ChickenPlop);
            pendingDrops.push_back({Block::Air, 1, ToolType::None, 0, CraftItem::Egg});
        }
    }
'''

SPAWN_WEIGHT_OLD = '''                    std::discrete_distribution<int> speciesDistribution{
                        cowWeight, sheepWeight, pigWeight};
'''
SPAWN_WEIGHT_NEW = '''                    // Vanilla pack weight: chicken 10.
                    const double chickenWeight =
                        chickenCount < MaximumNaturalMobsPerSpecies ? 10.0 : 0.0;
                    std::discrete_distribution<int> speciesDistribution{
                        cowWeight, sheepWeight, pigWeight, chickenWeight};
'''
SPAWN_COUNT_OLD = '''                    const int speciesCount = species == 0 ? cowCount
                        : species == 1 ? sheepCount : pigCount;
'''
SPAWN_COUNT_NEW = '''                    const int speciesCount = species == 0 ? cowCount
                        : species == 1 ? sheepCount
                        : species == 2 ? pigCount : chickenCount;
'''
SPAWN_PIG_OLD = '''                            } else {
                                entityManager.spawn(std::make_unique<Pig>(
                                    spawnPosition,
                                    PigModel::variantForBiome(memberBiome), baby));
                                ++pigCount;
                            }
'''
SPAWN_PIG_NEW = '''                            } else if (species == 2) {
                                entityManager.spawn(std::make_unique<Pig>(
                                    spawnPosition,
                                    PigModel::variantForBiome(memberBiome), baby));
                                ++pigCount;
                            } else {
                                entityManager.spawn(std::make_unique<Chicken>(
                                    spawnPosition, baby));
                                ++chickenCount;
                            }
'''

# (file key, anchor, builder). Every anchor must occur exactly once.
EDITS = [
    ('inv_h', '    WaterBucket = 42,\n    Count = 43\n};\n',
     lambda a: '    WaterBucket = 42,\n    Feather = 43,\n    Egg = 44,\n    Count = 45\n};\n'),
    ('inv_cpp', '    case CraftItem::Potato: return "Potato";\n',
     lambda a: a + '    case CraftItem::Feather: return "Feather";\n'
                   '    case CraftItem::Egg: return "Egg";\n'),
    ('atlas_h', '    WaterBucket,\n};\n', lambda a: '    WaterBucket,\n' + TILE_ENUM + '};\n'),
    ('layout_h', 'constexpr int UiRows = 13;\n', lambda a: 'constexpr int UiRows = 14;\n'),
    ('gen', 'UI_ROWS = 13\n', lambda a: 'UI_ROWS = 14\n'),
    ('gen', '    ("items/water_bucket.png", "Water bucket"),\n)\n',
     lambda a: '    ("items/water_bucket.png", "Water bucket"),\n' + UI_TILES_NEW + ')\n'),
    ('gen', '    "items/bucket.png", "items/water_bucket.png",\n}\n',
     lambda a: '    "items/bucket.png", "items/water_bucket.png",\n' + CENTERED_NEW + '}\n'),
    ('dropped', ITEM_TILES_OLD, lambda a: ITEM_TILES_NEW),
    ('sound_h', '    ChickenBabyStep,\n', lambda a: a + '    ChickenPlop,\n'),
    ('sound_cpp', '    case MobSound::ChickenBabyStep: return 0.25f;\n',
     lambda a: a + '    case MobSound::ChickenPlop: return 0.7f;\n'),
    ('sound_cpp',
     '        {MobSound::ChickenBabyStep, "entities/chicken/baby_chicken", {"step.ogg"}},\n',
     lambda a: a + '        {MobSound::ChickenPlop, "entities/chicken", {"plop.ogg"}},\n'),
    ('chicken_h', '    float flapAmount{0.0f};\n', lambda a: a + '    float eggTimer{300.0f};\n'),
    ('chicken_cpp', '    yaw = randomRange(-180.0f, 180.0f);\n}\n',
     lambda a: '    yaw = randomRange(-180.0f, 180.0f);\n'
               '    eggTimer = randomRange(300.0f, 600.0f);\n}\n'),
    ('chicken_cpp', '        return;   // drops (feather, raw chicken) come later\n',
     lambda a: DEATH_DROPS),
    ('chicken_cpp', '        sayTimer = randomRange(6.0f, 16.0f);\n    }\n',
     lambda a: a + '\n' + EGG_LAYING),
    ('main', '            int pigCount = 0;\n',
     lambda a: a + '            int chickenCount = 0;\n'),
    ('main', '                if (entity->mobType() == MobType::Pig) ++pigCount;\n',
     lambda a: a + '                if (entity->mobType() == MobType::Chicken) ++chickenCount;\n'),
    ('main', '            const int passiveCount = cowCount + sheepCount + pigCount;\n',
     lambda a: '            const int passiveCount = cowCount + sheepCount + pigCount\n'
               '                + chickenCount;\n'),
    ('main', SPAWN_WEIGHT_OLD, lambda a: SPAWN_WEIGHT_NEW),
    ('main', SPAWN_COUNT_OLD, lambda a: SPAWN_COUNT_NEW),
    ('main', SPAWN_PIG_OLD, lambda a: SPAWN_PIG_NEW),
]


def main():
    chicken_cpps = [p for p in Path('.').rglob('entities/mobs/passive/chicken/Chicken.cpp')
                    if not (set(p.parts) & SKIP_DIRS)]
    if len(chicken_cpps) != 1:
        sys.exit('Chicken.cpp not found - run apply_chicken.py first (from the project root)')
    chicken_dir = chicken_cpps[0].parent
    if 'eggTimer' in chicken_cpps[0].read_text(encoding='utf-8'):
        sys.exit('The chicken already lays eggs (apply_chicken_items.py ran before); '
                 'nothing changed.')

    paths = {
        'inv_h': find_one('Inventory.hpp', 'enum class CraftItem'),
        'inv_cpp': find_one('Inventory.cpp', 'CraftItem::Potato: return "Potato"'),
        'atlas_h': find_one('TextureAtlas.hpp', 'enum class UiTextureTile'),
        'layout_h': find_one('TextureAtlasLayout.hpp', 'UiRows = 13'),
        'gen': find_one('generate_atlas.py', '("items/water_bucket.png", "Water bucket")',
                        prefer='textures'),
        'dropped': find_one('DroppedItems.cpp', 'UiTextureTile::RawMutton'),
        'sound_h': find_one('MobSound.hpp', 'ChickenBabyStep'),
        'sound_cpp': find_one('SoundManager.cpp', 'ChickenBabyStep'),
        'main': find_one('main.cpp', 'ChickenModel::initialize'),
        'chicken_h': chicken_dir / 'Chicken.hpp',
        'chicken_cpp': chicken_dir / 'Chicken.cpp',
    }

    texts = {key: path.read_text(encoding='utf-8') for key, path in paths.items()}
    if 'CraftItem::Feather' in texts['inv_cpp'] or 'Feather' in texts['atlas_h']:
        sys.exit('Feather already exists; nothing changed.')
    for key, anchor, build in EDITS:
        count = texts[key].count(anchor)
        if count != 1:
            sys.exit('%s: anchor found %d times (expected 1):\n%s'
                     % (paths[key], count, anchor))
        texts[key] = texts[key].replace(anchor, build(anchor))

    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_chicken_items')
    for key, path in paths.items():
        path.write_text(texts[key], encoding='utf-8')

    print('Patched:', *paths.values())
    print()
    print('Now regenerate the UI atlas and rebuild:')
    print('    python3 %s' % paths['gen'])
    print('    cmake --build build -j')
    print('Note: tests/TextureAtlasTests.py already expected 71 UI tiles / a 12-row atlas')
    print('(the atlas had 76 tiles and 13 rows before this), so it was out of date already.')


if __name__ == '__main__':
    main()
