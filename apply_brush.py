#!/usr/bin/env python3
"""Brush and armadillo scute.

* Brush: a tool with 64 uses, crafted with leather on top, a copper ingot in the
  middle and a stick at the bottom (vertical). Right-click an armadillo that is not
  curled up to brush it: it drops a scute and the brush loses 13 uses.
* Armadillo scute: a plain item (uses assets/textures/items/armadillo_scute.png).

Usage (normally run by apply_all.py; every file is passed as KEY=PATH):
    python3 apply_brush.py tools_h=src/Tools.hpp tools_cpp=src/Tools.cpp ...
Keys: tools_h tools_cpp inv_h inv_cpp craft_h craft_cpp recipe_book inv_ui
      dropped_cpp dropped_h hand atlas_h atlas_layout gen_atlas main sound_h sound_cpp

The places to extend are found by structure (end of an enum, end of a table), so
the patch also works on code that grew since it was written. Nothing is written
unless every edit can be applied; backups *.before_brush are written first.
After patching, regenerate the atlases (apply_all.py does it):
    python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures
"""
import math
import re
import shutil
import sys
from pathlib import Path

MARK = 'ArmadilloScute'
BRUSH_TOP_INGREDIENT = 'Leather'   # vanilla Minecraft uses 'Feather'
BRUSH_DURABILITY_COST = 13        # vanilla Minecraft: 16
KEYS = ['tools_h', 'tools_cpp', 'inv_h', 'inv_cpp', 'craft_h', 'craft_cpp', 'recipe_book',
        'inv_ui', 'dropped_cpp', 'dropped_h', 'hand', 'atlas_h', 'atlas_layout', 'gen_atlas',
        'main', 'sound_h', 'sound_cpp']


class PatchError(Exception):
    pass


def sub_n(text, old, new, count, label):
    found = text.count(old)
    if found != count:
        raise PatchError(f'{label}: expected {count} occurrence(s), found {found}:\n{old}')
    return text.replace(old, new)


def sub_once(text, old, new, label):
    return sub_n(text, old, new, 1, label)


def append_enumerator(text, header_re, name, label, before=None):
    """Adds `name` at the end of the enum (or just before the enumerator `before`)."""
    match = re.search(header_re, text)
    if match is None:
        raise PatchError(f'{label}: enum not found ({header_re})')
    close = text.index('\n};', match.end())
    body = text[match.end():close]
    if before is not None:
        found = list(re.finditer(r'\b' + before + r'\b', body))
        if not found:
            raise PatchError(f'{label}: enumerator {before} not found')
        position = found[-1].start()
        line_start = body.rfind('\n', 0, position) + 1
        indent = body[line_start:position]
        body = body[:line_start] + indent + name + ',\n' + body[line_start:]
    else:
        stripped = body.rstrip()
        body = stripped + ('' if stripped.endswith(',') else ',') + '\n    ' + name \
            + (',' if stripped.endswith(',') else '')
    return text[:match.end()] + body + text[close:]


def insert_before_close(text, start_pattern, closing, new, label):
    """Adds `new` as the last entry of the table that starts at start_pattern."""
    match = re.search(start_pattern, text, re.M)
    if match is None:
        raise PatchError(f'{label}: table not found ({start_pattern})')
    close = text.index(closing, match.end())
    before = text[:close].rstrip()
    return before + ('' if before.endswith(',') else ',') + '\n' + new + text[close:]


# --------------------------------------------------------------------------- Tools
def patch_tools_h(text):
    return append_enumerator(text, r'enum class ToolType[^{]*\{', 'Brush', 'Tools.hpp')


def patch_tools_cpp(text):
    match = re.search(r'std::array<ToolDefinition, (\d+)> Definitions\{\{', text)
    if match is None:
        raise PatchError('Tools.cpp: the Definitions table was not found')
    text = (text[:match.start(1)] + str(int(match.group(1)) + 1) + text[match.end(1):])
    text = insert_before_close(
        text, r'std::array<ToolDefinition, \d+> Definitions\{\{', '\n}};',
        '    {ToolType::Brush, "Brush", 64, 1.0f, BlockCategory::Weapon, 0}', 'Tools.cpp')
    # the three exhaustive switches that list the shears: the brush behaves the same
    return sub_n(text, '    case ToolType::Shears:\n',
                 '    case ToolType::Brush:\n    case ToolType::Shears:\n', 3, 'Tools.cpp')


# --------------------------------------------------------------------------- Inventory
def patch_inv_h(text):
    match = re.search(r'(enum class CraftItem[^{]*\{.*?\n)(\s*)Count = (\d+)(\s*\n\};)', text, re.S)
    if match is None:
        raise PatchError('Inventory.hpp: the CraftItem enum with "Count = N" was not found')
    number = int(match.group(3))
    new = (f'{match.group(1)}{match.group(2)}ArmadilloScute = {number},\n'
           f'{match.group(2)}Count = {number + 1}{match.group(4)}')
    return text[:match.start()] + new + text[match.end():]


def patch_inv_cpp(text):
    return sub_once(text, '    case CraftItem::WaterBucket: return "Water Bucket";\n',
                    '    case CraftItem::WaterBucket: return "Water Bucket";\n'
                    '    case CraftItem::ArmadilloScute: return "Armadillo Scute";\n', 'Inventory.cpp')


# --------------------------------------------------------------------------- Crafting
def patch_craft_h(text):
    text = append_enumerator(text, r'enum class CraftRecipeId[^{]*\{', 'Brush',
                             'Crafting.hpp', before='Count')
    return sub_once(
        text, '    ArmorType outputArmor{ArmorType::None};\n};',
        '    ArmorType outputArmor{ArmorType::None};\n'
        '    // A third ingredient (only the brush needs one). Appended so that the existing\n'
        '    // aggregate initializers keep working.\n'
        '    RecipeIngredient third{};\n};', 'Crafting.hpp')


def patch_craft_cpp(text):
    text = insert_before_close(
        text, r'std::array<CraftRecipe, .*?> Recipes\{\{', '\n}};',
        '    {CraftRecipeId::Brush, "Brush",\n'
        '     {Block::Air, CraftItem::' + BRUSH_TOP_INGREDIENT + ', 1}, {Block::Air, CraftItem::CopperIngot, 1},\n'
        '     CraftItem::None, ToolType::Brush, 1, ArmorType::None,\n'
        '     {Block::Air, CraftItem::Stick, 1}}', 'Crafting.cpp (recipes)')
    text = insert_before_close(
        text, r'std::array<CraftPattern, .*?> Patterns\{\{', '\n}};',
        '    // Brush: leather / copper ingot / stick, top to bottom\n'
        '    {1, 3, false, true, {' + BRUSH_TOP_INGREDIENT + 'Item, CopperItem, Stick}}', 'Crafting.cpp (patterns)')
    if BRUSH_TOP_INGREDIENT == 'Feather' and 'RecipeIngredient FeatherItem' not in text:
        text = sub_once(
            text, 'constexpr RecipeIngredient LeatherItem{Block::Air, CraftItem::Leather, 1};\n',
            'constexpr RecipeIngredient LeatherItem{Block::Air, CraftItem::Leather, 1};\n'
            'constexpr RecipeIngredient FeatherItem{Block::Air, CraftItem::Feather, 1};\n',
            'Crafting.cpp (FeatherItem)')
    text = sub_once(
        text,
        '    if (availableIngredientCount(inventory, recipe.first) < recipe.first.quantity\n'
        '        || availableIngredientCount(inventory, recipe.second) < recipe.second.quantity) {\n',
        '    if (availableIngredientCount(inventory, recipe.first) < recipe.first.quantity\n'
        '        || availableIngredientCount(inventory, recipe.second) < recipe.second.quantity\n'
        '        || availableIngredientCount(inventory, recipe.third) < recipe.third.quantity) {\n',
        'Crafting.cpp (canCraftRecipe)')
    text = sub_once(
        text,
        '    if (!consume(candidate, recipe.first) || !consume(candidate, recipe.second)) {\n'
        '        return false;\n    }\n',
        '    if (!consume(candidate, recipe.first) || !consume(candidate, recipe.second)\n'
        '        || !consume(candidate, recipe.third)) {\n        return false;\n    }\n',
        'Crafting.cpp (canCraftRecipe consume)')
    return sub_once(
        text,
        '    if (!consume(candidate, recipe.first) || !consume(candidate, recipe.second)) return false;\n',
        '    if (!consume(candidate, recipe.first) || !consume(candidate, recipe.second)\n'
        '        || !consume(candidate, recipe.third)) {\n        return false;\n    }\n',
        'Crafting.cpp (craftRecipe)')


def patch_recipe_book(text):
    return sub_once(text, '    case CraftRecipeId::Bucket:\n',
                    '    case CraftRecipeId::Bucket:\n    case CraftRecipeId::Brush:\n',
                    'RecipeBook.cpp')


# --------------------------------------------------------------------------- UI and items
def patch_inv_ui(text):
    text = sub_once(
        text, '    case ToolType::Shears: tile = UiTextureTile::Shears; break;\n',
        '    case ToolType::Shears: tile = UiTextureTile::Shears; break;\n'
        '    case ToolType::Brush: tile = UiTextureTile::Brush; break;\n', 'InventoryUI.cpp (tool)')
    text = sub_once(
        text, '           || item == CraftItem::WaterBucket) {\n',
        '           || item == CraftItem::WaterBucket\n'
        '           || item == CraftItem::ArmadilloScute) {\n', 'InventoryUI.cpp (condition)')
    return sub_once(
        text, '        : item == CraftItem::WaterBucket ? UiTextureTile::WaterBucket\n',
        '        : item == CraftItem::WaterBucket ? UiTextureTile::WaterBucket\n'
        '        : item == CraftItem::ArmadilloScute ? UiTextureTile::ArmadilloScute\n',
        'InventoryUI.cpp (tile)')


def patch_dropped_cpp(text):
    text = sub_once(
        text, '    case CraftItem::RabbitFoot: return static_cast<int>(UiTextureTile::RabbitFoot);\n',
        '    case CraftItem::RabbitFoot: return static_cast<int>(UiTextureTile::RabbitFoot);\n'
        '    case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n',
        'DroppedItems.cpp (craft tile)')
    text = sub_once(
        text, '    case ToolType::StoneSword: case ToolType::Shears:\n',
        '    case ToolType::StoneSword: case ToolType::Shears: case ToolType::Brush:\n',
        'DroppedItems.cpp (tint)')
    text = sub_once(
        text, '    case ToolType::Shears: return {"shears"};\n',
        '    case ToolType::Shears: return {"shears"};\n    case ToolType::Brush: return {"brush"};\n',
        'DroppedItems.cpp (icon)')
    return sub_n(text, 'toolId <= static_cast<int>(ToolType::NetheriteSword); ++toolId',
                 'toolId <= static_cast<int>(ToolType::Brush); ++toolId', 3,
                 'DroppedItems.cpp (tool loops)')


def patch_dropped_h(text):
    return sub_once(text, 'static_cast<std::size_t>(ToolType::NetheriteSword) + 1;',
                    'static_cast<std::size_t>(ToolType::Brush) + 1;', 'DroppedItems.hpp')


def patch_hand(text):
    text = sub_once(
        text, '            case ToolType::Shears: return static_cast<int>(UiTextureTile::Shears);\n',
        '            case ToolType::Shears: return static_cast<int>(UiTextureTile::Shears);\n'
        '            case ToolType::Brush: return static_cast<int>(UiTextureTile::Brush);\n',
        'HandRenderer.hpp (tool)')
    return sub_once(
        text, '            case CraftItem::Leather: return static_cast<int>(UiTextureTile::Leather);\n',
        '            case CraftItem::Leather: return static_cast<int>(UiTextureTile::Leather);\n'
        '            case CraftItem::ArmadilloScute: return static_cast<int>(UiTextureTile::ArmadilloScute);\n',
        'HandRenderer.hpp (craft item)')


def patch_atlas_h(text):
    text = append_enumerator(text, r'enum class UiTextureTile[^{]*\{', 'Brush', 'TextureAtlas.hpp')
    return append_enumerator(text, r'enum class UiTextureTile[^{]*\{', 'ArmadilloScute',
                             'TextureAtlas.hpp')


# --------------------------------------------------------------------------- Atlas
def patch_gen_atlas(text):
    text = insert_before_close(
        text, r'^UI_TILES = \(', '\n)\n',
        '    ("items/brush.png", "Brush"),\n    ("items/armadillo_scute.png", "Armadillo scute"),',
        'generate_atlas.py (UI_TILES)')
    text = insert_before_close(
        text, r'^CENTERED_UI_TILES = \{', '\n}\n',
        '    "items/brush.png", "items/armadillo_scute.png",', 'generate_atlas.py (centred)')
    return text


def ui_tile_count(gen_text):
    start = re.search(r'^UI_TILES = \(', gen_text, re.M)
    end = gen_text.index('\n)\n', start.end())
    return len(re.findall(r'^\s*\("', gen_text[start.end():end], re.M))


def bump_rows(gen_text, layout_text):
    """The UI atlas has columns x rows cells: add rows if the tiles no longer fit."""
    count = ui_tile_count(gen_text)
    columns = int(re.search(r'^UI_COLUMNS = (\d+)', gen_text, re.M).group(1))
    rows_match = re.search(r'^UI_ROWS = (\d+)', gen_text, re.M)
    rows = int(rows_match.group(1))
    layout_match = re.search(r'constexpr int UiRows = (\d+);', layout_text)
    if layout_match is None or int(layout_match.group(1)) != rows:
        raise PatchError('TextureAtlasLayout.hpp: UiRows does not match UI_ROWS in generate_atlas.py')
    needed = math.ceil(count / columns)
    if needed <= rows:
        return gen_text, layout_text, f'{count} UI tiles fit in {columns} x {rows}'
    gen_text = (gen_text[:rows_match.start(1)] + str(needed) + gen_text[rows_match.end(1):])
    layout_text = (layout_text[:layout_match.start(1)] + str(needed)
                   + layout_text[layout_match.end(1):])
    return gen_text, layout_text, f'{count} UI tiles: UI rows raised from {rows} to {needed}'


# --------------------------------------------------------------------------- main.cpp
BRUSH_BLOCK = r'''        // BRUSH: brushing a calm armadillo drops a scute and wears the brush down.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Armadillo) {
            const std::size_t brushSlot =
                Inventory::MainSlotCount + inventory.selectedHotbar();
            const ItemStack& brushHeld = inventory.slot(brushSlot);
            Armadillo* brushedArmadillo = static_cast<Armadillo*>(meleeTarget);
            if (brushHeld.isTool() && brushHeld.tool == ToolType::Brush
                && !brushedArmadillo->isRolledUp()) {
                brushedArmadillo->pendingSounds.push_back(MobSound::ArmadilloBrush);
                brushedArmadillo->pendingSounds.push_back(MobSound::ArmadilloScuteDrop);
                ItemStack scute;
                scute.craftItem = CraftItem::ArmadilloScute;
                scute.count = 1;
                brushedArmadillo->pendingDrops.push_back(scute);
                inventory.damageTool(brushSlot, ToolType::Brush, BRUSH_DURABILITY_COST);
                shearedSheep = true;   // the click is used up
            }
        }
'''


def patch_main(text):
    if 'shearedSheep' not in text:
        raise PatchError('main.cpp: the shearing code was not found (is this the right main.cpp?)')
    if 'Armadillo*' not in text and 'ArmadilloModel::initialize' not in text:
        raise PatchError('main.cpp: the armadillo is not installed yet (apply_armadillo.py)')
    return sub_once(text, '        bool ateFood = false;\n', BRUSH_BLOCK.replace('BRUSH_DURABILITY_COST', str(BRUSH_DURABILITY_COST))
                    + '        bool ateFood = false;\n',
                    'main.cpp')


def patch_sound_h(text):
    return sub_once(text, '    ArmadilloLand,\n',
                    '    ArmadilloLand,\n    ArmadilloBrush,\n    ArmadilloScuteDrop,\n',
                    'MobSound.hpp (run apply_armadillo_sounds_more.py first)')


def patch_sound_cpp(text):
    text = sub_once(text, '    case MobSound::ArmadilloLand: return 0.6f;\n',
                    '    case MobSound::ArmadilloLand: return 0.6f;\n'
                    '    case MobSound::ArmadilloBrush: return 0.8f;\n'
                    '    case MobSound::ArmadilloScuteDrop: return 0.8f;\n', 'SoundManager.cpp (gain)')
    return sub_once(
        text, '        {MobSound::ArmadilloLand, "entities/armadillo", numberedNames("land", 4)},\n',
        '        {MobSound::ArmadilloLand, "entities/armadillo", numberedNames("land", 4)},\n'
        '        {MobSound::ArmadilloBrush, "entities/armadillo", numberedNames("brush_armadillo", 2)},\n'
        '        {MobSound::ArmadilloScuteDrop, "entities/armadillo", numberedNames("scute_drop", 2)},\n',
        'SoundManager.cpp (sources)')


PATCHERS = {
    'tools_h': patch_tools_h, 'tools_cpp': patch_tools_cpp, 'inv_h': patch_inv_h,
    'inv_cpp': patch_inv_cpp, 'craft_h': patch_craft_h, 'craft_cpp': patch_craft_cpp,
    'recipe_book': patch_recipe_book, 'inv_ui': patch_inv_ui, 'dropped_cpp': patch_dropped_cpp,
    'dropped_h': patch_dropped_h, 'hand': patch_hand, 'atlas_h': patch_atlas_h,
    'main': patch_main, 'sound_h': patch_sound_h, 'sound_cpp': patch_sound_cpp,
}


def main():
    arguments = dict(a.split('=', 1) for a in sys.argv[1:] if '=' in a)
    missing = [k for k in KEYS if k not in arguments]
    if missing:
        sys.exit(__doc__ + '\nMissing: ' + ', '.join(missing))
    paths = {k: Path(arguments[k]) for k in KEYS}
    texts = {k: p.read_text() for k, p in paths.items()}
    if 'ToolType::Brush' in texts['inv_ui'] or 'Brush' in texts['tools_h']:
        sys.exit('The brush is already installed (already applied); nothing changed.')
    try:
        for key, patcher in PATCHERS.items():
            texts[key] = patcher(texts[key])
        texts['gen_atlas'] = patch_gen_atlas(texts['gen_atlas'])
        texts['gen_atlas'], texts['atlas_layout'], rows_note = bump_rows(
            texts['gen_atlas'], texts['atlas_layout'])
    except PatchError as error:
        sys.exit(f'Could not apply the brush patch: {error}\nNothing was written.')
    for path in paths.values():
        shutil.copy2(path, str(path) + '.before_brush')
    for key, path in paths.items():
        path.write_text(texts[key])
    print('Patched', len(paths), 'files.', rows_note)
    print('Now regenerate the atlases: python3 assets/textures/generate_atlas.py '
          '--source-dir assets/textures --output-dir assets/textures')


if __name__ == '__main__':
    main()
