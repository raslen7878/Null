#!/usr/bin/env python3
"""apply_item_icons.py - the newer items get their own icons in the inventory UI.

Run from the project root:  python3 apply_item_icons.py

Why: InventoryUI.cpp has its OWN list that maps each item to its icon (the fish items are
there one by one). The items added by the earlier scripts were only wired into
DroppedItems.cpp (the 3D drops), so in the inventory, the hotbar and the nautilus screen
they fell through to a default icon. This adds the missing icons, straight from their UI
atlas tiles:
    Pufferfish, Saddle, Nautilus shell, Feather, Egg
and it also gives raw / cooked chicken their own icons (they still used the mutton ones).
Only the items that exist in your project are added.

Backup: InventoryUI.cpp.before_item_icons. Nothing is written unless the edit can apply.

The tiles come from the UI atlas, so (if you did not already) regenerate it, then rebuild:
    python3 assets/textures/generate_atlas.py
    cmake --build build -j
"""
import re
import shutil
import sys
from pathlib import Path

SKIP_DIRS = {"savanna_pack", "tests", "tools", ".git", "__pycache__", "node_modules"}

# (CraftItem name, UiTextureTile name)
CANDIDATES = [
    ('RawChicken', 'RawChicken'),
    ('CookedChicken', 'CookedChicken'),
    ('Feather', 'Feather'),
    ('Egg', 'Egg'),
    ('NautilusShell', 'NautilusShell'),
    ('Pufferfish', 'Pufferfish'),
    ('Saddle', 'Saddle'),
]

ANCHOR = '    // Small items with square icons.\n'


def find_one(name, marker):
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
    if len(hits) != 1:
        sys.exit("Expected exactly one %s containing '%s', found %d: %s"
                 % (name, marker, len(hits), [str(h) for h in hits]))
    return hits[0]


def enum_body(text, enum_name):
    start = text.find(enum_name)
    if start < 0:
        return ''
    end = text.find('};', start)
    return text[start:end]


def main():
    ui_path = find_one('InventoryUI.cpp', 'InventoryUI::addCraftItemIcon')
    inventory = find_one('Inventory.hpp', 'enum class CraftItem')
    atlas = find_one('TextureAtlas.hpp', 'enum class UiTextureTile')

    items = enum_body(inventory.read_text(encoding='utf-8'), 'enum class CraftItem')
    tiles = enum_body(atlas.read_text(encoding='utf-8'), 'enum class UiTextureTile')
    ui_text = ui_path.read_text(encoding='utf-8')
    if 'ITEM_ICONS' in ui_text:
        sys.exit('The item icons were already added; nothing changed.')
    if ui_text.count(ANCHOR) != 1:
        sys.exit('%s: anchor found %d times (expected 1):\n%s'
                 % (ui_path, ui_text.count(ANCHOR), ANCHOR))

    chosen = []
    for item, tile in CANDIDATES:
        has_item = re.search(r'\b%s\b' % item, items) is not None
        has_tile = re.search(r'\b%s\b' % tile, tiles) is not None
        if has_item and has_tile:
            chosen.append((item, tile))
        else:
            print('skipped %s (item exists: %s, UI tile exists: %s)'
                  % (item, has_item, has_tile))
    if not chosen:
        sys.exit('Nothing to add; nothing changed.')

    lines = ['    // ITEM_ICONS: the newer items draw their own UI atlas tile.\n',
             '    {\n',
             '        bool hasNewTile = true;\n',
             '        UiTextureTile newTile = UiTextureTile::Stick;\n']
    for index, (item, tile) in enumerate(chosen):
        keyword = 'if' if index == 0 else 'else if'
        lines.append('        %s (item == CraftItem::%s) newTile = UiTextureTile::%s;\n'
                     % (keyword, item, tile))
    lines += ['        else hasNewTile = false;\n',
              '        if (hasNewTile) {\n',
              '            const AtlasUvRect r = TextureAtlasLayout::uiTileUv(\n',
              '                static_cast<int>(newTile));\n',
              '            addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n',
              '                    r.u0, r.vTop, r.u1, r.vBottom);\n',
              '            return;\n',
              '        }\n',
              '    }\n']
    block = ''.join(lines)

    shutil.copy2(ui_path, str(ui_path) + '.before_item_icons')
    ui_path.write_text(ui_text.replace(ANCHOR, block + ANCHOR), encoding='utf-8')
    print('Patched', ui_path)
    print('Icons added for:', ', '.join(item for item, _ in chosen))
    print('Regenerate the UI atlas if you have not:  python3 assets/textures/generate_atlas.py')
    print('Then rebuild:  cmake --build build -j')


if __name__ == '__main__':
    main()
