#!/usr/bin/env python3
# Adds the Ominous Bottle. Run from the project folder. Writes nothing unless every edit fits.
import re, sys

new = {}

def load(p):
    if p not in new:
        s = open(p, 'rb').read().decode()
        new[p] = [s.replace('\r\n', '\n'), '\r\n' in s]
    return new[p][0]

def edit(p, pairs):
    s = load(p)
    for a, b in pairs:
        if s.count(a) != 1:
            sys.exit(f'STOP, nothing changed: {p}: expected once, found {s.count(a)}: {a!r}')
        s = s.replace(a, b)
    new[p][0] = s

def add_case(p):
    s = load(p)
    found = re.findall(r'^([ \t]*)(case CraftItem::GlowInkSac:[^\n]*\n)', s, re.M)
    if len(found) != 1:
        sys.exit(f'STOP, nothing changed: {p}: GlowInkSac case not found')
    ind, line = found[0]
    edit(p, [(ind + line, f'{ind}case CraftItem::OminousBottle: // OMINOUS_BOTTLE\n'
              f'{ind}    return static_cast<int>(UiTextureTile::OminousBottle);\n' + ind + line)])

if 'OMINOUS_BOTTLE' in load('src/Inventory.hpp'):
    sys.exit('Already applied.')

# the next free item number and picture tile, whatever was added meanwhile
count = re.search(r'\n([ \t]*)Count = (\d+)', load('src/Inventory.hpp'))
number = int(count.group(2))
edit('src/Inventory.hpp', [(count.group(0),
     f'\n{count.group(1)}OminousBottle = {number}, // OMINOUS_BOTTLE\n{count.group(1)}Count = {number + 1}')])
enum = re.search(r'enum class UiTextureTile[^{]*\{.*?\n\};', load('src/TextureAtlas.hpp'), re.S).group(0)
tile = max(int(n) for n in re.findall(r'=\s*(\d+)', enum)) + 1
edit('src/TextureAtlas.hpp', [(enum, enum[:-2] + f'    OminousBottle = {tile}, // OMINOUS_BOTTLE\n}};')])

edit('src/Inventory.cpp', [('return "Glow Ink Sac"; // GLOW_INK\n',
     'return "Glow Ink Sac"; // GLOW_INK\n    case CraftItem::OminousBottle:\n        return "Ominous Bottle";\n')])
add_case('src/HandRenderer.hpp')
add_case('src/DroppedItems.cpp')
edit('src/TextureAtlas.cpp',[('''    // RAID: the totem icon
''','''    // OMINOUS_BOTTLE: items/ominous_bottle.png, or a small drawn flask when it is missing.
    {
        LoadedImage icon;
        if (!loadPngRgba((directory / "items" / "ominous_bottle.png").string(), icon)) {
            constexpr const char* Art[16] = {
                "................", "......cccc......", "......cccc......", "......g..g......",
                "......g..g......", ".....g....g.....", "....g......g....", "...gppppppppg...",
                "...gpPpppppPg...", "...gppppPpppg...", "...gpppppppPg...", "...gpPpppPppg...",
                "....gppppppg....", ".....gggggg.....", "................", "................"};
            icon.width = 16;
            icon.height = 16;
            icon.rgba.assign(16 * 16 * 4, 0);
            for (int y = 0; y < 16; ++y) {
                for (int x = 0; x < 16; ++x) {
                    const char c = Art[y][x];
                    if (c == '.')
                        continue;
                    const unsigned char color[3] = {
                        static_cast<unsigned char>(c == 'c' ? 130 : c == 'g' ? 190 : c == 'P' ? 80 : 45),
                        static_cast<unsigned char>(c == 'c' ? 95 : c == 'g' ? 215 : c == 'P' ? 130 : 75),
                        static_cast<unsigned char>(c == 'c' ? 60 : c == 'g' ? 220 : c == 'P' ? 120 : 75)};
                    const int at = (y * 16 + x) * 4;
                    icon.rgba[at] = color[0];
                    icon.rgba[at + 1] = color[1];
                    icon.rgba[at + 2] = color[2];
                    icon.rgba[at + 3] = 255;
                }
            }
        }
        if (!copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::OminousBottle),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add the ominous bottle texture\\n";
        }
    }
    // RAID: the totem icon
''')])
edit('src/InventoryUI.cpp',[
('item == CraftItem::GlowInkSac ||','item == CraftItem::GlowInkSac || item == CraftItem::OminousBottle ||'),
(''': item == CraftItem::GlowInkSac ? UiTextureTile::GlowInkSac
''',''': item == CraftItem::GlowInkSac ? UiTextureTile::GlowInkSac
            : item == CraftItem::OminousBottle ? UiTextureTile::OminousBottle
''')])
edit('src/Raid.hpp',[('''        bool bell{false};
''','''        bool bell{false};
        bool bottle{false}; // OMINOUS_BOTTLE: a captain fell here
        Vec3 bottleAt{};
''')])
edit('src/Raid.cpp',[('''                giveBadOmen();
        }''','''            {
                events.bottle = true;
                events.bottleAt = entity->position;
            }
        }''')])
edit('src/main.cpp',[
('''            if (raidEvents.victory) { // RAID_END''','''            if (raidEvents.bottle) { // OMINOUS_BOTTLE: the captain drops it
                droppedItems.spawnCraftStack(
                    CraftItem::OminousBottle, 1,
                    {raidEvents.bottleAt.x, raidEvents.bottleAt.y + 1.0f, raidEvents.bottleAt.z},
                    {0.0f, 2.0f, 0.0f}, false, 0.0f, 0.5f);
            }
            if (raidEvents.victory) { // RAID_END'''),
('''                 heldPotion.craftItem == CraftItem::MilkBucket); // MILK_BUCKET''','''                 heldPotion.craftItem == CraftItem::MilkBucket || // MILK_BUCKET
                 heldPotion.craftItem == CraftItem::OminousBottle);'''),
('''                        } else if (heldPotion.craftItem == CraftItem::MilkBucket) {
''','''                        } else if (heldPotion.craftItem == CraftItem::OminousBottle) {
                            raid.giveBadOmen(); // OMINOUS_BOTTLE
                        } else if (heldPotion.craftItem == CraftItem::MilkBucket) {
'''),
('''                        (void)inventory.add(heldPotion.craftItem == CraftItem::MilkBucket
                                                ? CraftItem::Bucket
                                                : CraftItem::EmptyGlassBottle,
                                            1);''','''                        if (heldPotion.craftItem != CraftItem::OminousBottle) { // it is used up
                            (void)inventory.add(heldPotion.craftItem == CraftItem::MilkBucket
                                                    ? CraftItem::Bucket
                                                    : CraftItem::EmptyGlassBottle,
                                                1);
                        }''')])

for p, (s, crlf) in new.items():
    open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode())
print(f'Done: item {number}, tile {tile}, {len(new)} files changed.')
