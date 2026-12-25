#!/usr/bin/env python3
"""apply_resin.py  (RESIN)  - resin: two items, three blocks, smelting, recipes

Run it after apply_shapes.py (the recipes and the brick slabs / stairs / walls use it). If you applied
apply_creaking.py, the Creaking also drops resin when the player hits it.

Items (flat icons, drawn as little 3D slabs when dropped and held)
  Resin Clump  (assets/textures/items/resin_clump.png)    Resin Brick  (assets/textures/items/resin_brick.png)
Blocks (assets/textures/blocks/)
  Resin Block (resin_block.png)   Resin Bricks (resin_bricks.png)   Chiseled Resin Bricks (chiseled_resin_bricks.png)
Furnace    1 Resin Clump -> 1 Resin Brick (the same time as clay)
Crafting   9 Resin Clumps -> Resin Block       Resin Block -> 9 Resin Clumps
           4 Resin Bricks (items, 2x2) -> 4 Resin Bricks (block)
           2 Resin Brick Slabs (one above the other) -> Chiseled Resin Bricks
Resin Bricks also have a slab, stairs and a wall (the shaped blocks), cut in the stonecutter (and Resin Bricks
-> Chiseled Resin Bricks there).
Hardness: Resin Block 0.5 (by hand), the bricks 1.5 (pickaxe). Sounds: stone.
The Creaking drops one Resin Clump each time the player hits it (instead of Minecraft's resin on its heart).

Usage: python3 apply_resin.py [project_root]    Backups: <file>.before_resin
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import math
import re
import sys
from pathlib import Path

TAG = "RESIN"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
SUFFIX = ".before_resin"
STAGED = {}

NEW_BLOCKS = ["ResinBlock", "ResinBricks", "ChiseledResinBricks"]
NEW_TILES = ["ResinBlock", "ResinBricks", "ChiseledResinBricks"]
ATLAS_ENTRIES = [
    ("blocks/resin_block.png", "Resin block"),
    ("blocks/resin_bricks.png", "Resin bricks"),
    ("blocks/chiseled_resin_bricks.png", "Chiseled resin bricks"),
]
ITEM_ICONS = [("ResinClump", "resin_clump.png"), ("ResinBrick", "resin_brick.png")]


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def all_files(suffixes):
    for path in ROOT.rglob("*"):
        if (path.suffix in suffixes and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") or p.startswith("cmake-build")
                            for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain="", optional=False):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
        if optional:
            return None
        fail(f"{name} (containing '{must_contain}') not found under {ROOT}")
    if len(found) > 1:
        fail(f"several {name} found:\n  " + "\n  ".join(map(str, found)))
    return found[0]


def load(path):
    return STAGED.get(path, path.read_text(encoding="utf-8"))


def sub_once(text, pattern, replacement, label, flags=re.S):
    new, count = re.subn(pattern, replacement, text, count=1, flags=flags)
    if count != 1:
        fail(f"anchor not found for: {label}")
    return new


def append_enumerators(text, header_re, names, label):
    match = re.search(header_re, text)
    if match is None:
        fail(f"{label}: enum not found")
    close = text.index("\n};", match.end())
    lines = text[match.end():close].rstrip().split("\n")
    last = lines[-1]
    if "//" in last:
        code, comment = last.split("//", 1)
        code = code.rstrip()
        lines[-1] = code + ("" if code.endswith(",") else ",") + "   //" + comment
    else:
        code = last.rstrip()
        lines[-1] = code + ("" if code.endswith(",") else ",")
    lines.append("    // " + TAG + ": appended so saved IDs stay stable.")
    for index, name in enumerate(names):
        lines.append("    " + name + ("," if index < len(names) - 1 else ""))
    return text[:match.end()] + "\n".join(lines) + text[close:]


if "--undo" in sys.argv:
    restored = 0
    for path in list(ROOT.rglob("*" + SUFFIX)):
        original = path.with_name(path.name[:-len(SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    print(f"{restored} file(s) restored. Run generate_atlas.py again.")
    sys.exit(0)

# =================================================================== Inventory.hpp: the two items
inv_h = find_one("Inventory.hpp", "enum class CraftItem")
text = load(inv_h)
if "ResinClump" in text:
    fail("already applied (run --undo first)")
match = re.search(r"(enum class CraftItem[^{]*\{.*?)(\n    Count = (\d+)\n\};)", text, re.S)
if match is None:
    fail("CraftItem enum with 'Count = N' not found in Inventory.hpp")
first = int(match.group(3))
if first + 2 > 255:
    fail("no room for two more craft items (they are saved as one byte)")
text = (text[:match.start(2)] + f"\n    ResinClump = {first},   // {TAG}\n    ResinBrick = {first + 1},\n"
        f"    Count = {first + 2}\n}};" + text[match.end(2):])
STAGED[inv_h] = text
print(f"Inventory.hpp: ResinClump = {first}, ResinBrick = {first + 1}")

# =================================================================== Chunk.hpp: the three blocks
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
text = load(chunk_h)
text = append_enumerators(text, r"enum class Block\s*(?::[^{]*)?\{", NEW_BLOCKS, "Chunk.hpp Block")
text = sub_once(text, r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)",
                lambda m: m.group(1) + "ChiseledResinBricks" + m.group(3), "BlockCount")
text = append_enumerators(text, r"enum class TextureTile[^{]*\{", NEW_TILES, "Chunk.hpp TextureTile")
STAGED[chunk_h] = text
print("Chunk.hpp: patched")

chunk_cpp = find_one("Chunk.cpp", "TextureTile Chunk::textureForBlock")
text = load(chunk_cpp)
text = sub_once(text, r"(TextureTile Chunk::textureForBlock\(Block block, int face\) \{\n)",
                lambda m: m.group(1) + "    if (block == Block::ResinBlock) return TextureTile::ResinBlock;   // " + TAG + "\n"
                "    if (block == Block::ResinBricks) return TextureTile::ResinBricks;\n"
                "    if (block == Block::ChiseledResinBricks) return TextureTile::ChiseledResinBricks;\n",
                "texture mapping")
text = sub_once(
    text, r"(\nChunk::Chunk\(int chunkX, int chunkZ\))",
    lambda m: "\nstatic_assert(static_cast<int>(TextureTile::ChiseledResinBricks)   // " + TAG + "\n"
    "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
    '              "Resin texture tiles exceed the block atlas");\n' + m.group(1), "static_assert")
STAGED[chunk_cpp] = text
print("Chunk.cpp: patched")

# =================================================================== Tools.cpp
tools = find_one("Tools.cpp", "BlockCategory blockCategory")
text = load(tools)
text = sub_once(text, r"(    if \(isLogBlock\(block\) \|\| block == Block::Chest \|\| block == Block::MangroveRoots)",
                lambda m: "    if (block == Block::ResinBricks || block == Block::ChiseledResinBricks) {   // " + TAG + "\n"
                "        return BlockCategory::Stone;\n    }\n\n" + m.group(1), "stone category")
text = sub_once(text, r"(    if \(isLogBlock\(block\)\) return 2\.0f;\n)",
                lambda m: m.group(1) + "    if (block == Block::ResinBricks || block == Block::ChiseledResinBricks) return 1.5f;   // "
                + TAG + "\n    if (block == Block::ResinBlock) return 0.5f;\n", "hardness")
STAGED[tools] = text
print("Tools.cpp: patched")

# =================================================================== Inventory.cpp
inv_cpp = find_one("Inventory.cpp", "craftItemDisplayName")
text = load(inv_cpp)
text = sub_once(text, r"(    if \(type == Block::PointedDripstoneUpTip\) return true;[^\n]*\n)",
                lambda m: m.group(1) + "    if (type == Block::ResinBlock || type == Block::ResinBricks\n"
                "        || type == Block::ChiseledResinBricks) return true;   // " + TAG + "\n", "isValidBlock")
text = sub_once(text, r"(const char\* blockDisplayName\(Block block\) \{\n)",
                lambda m: m.group(1) + '    if (block == Block::ResinBlock) return "Resin Block";   // ' + TAG + "\n"
                '    if (block == Block::ResinBricks) return "Resin Bricks";\n'
                '    if (block == Block::ChiseledResinBricks) return "Chiseled Resin Bricks";\n', "block names")
text = sub_once(text, r'(    case CraftItem::MilkBucket: return "Milk Bucket";[^\n]*\n)',
                lambda m: m.group(1) + '    case CraftItem::ResinClump: return "Resin Clump";   // ' + TAG + "\n"
                '    case CraftItem::ResinBrick: return "Resin Brick";\n', "item names")
STAGED[inv_cpp] = text
print("Inventory.cpp: patched")

# =================================================================== SoundManager.cpp
sound_cpp = find_one("SoundManager.cpp", "bool soundCategoryForBlock", optional=True)
if sound_cpp is not None:
    text = load(sound_cpp)
    text = sub_once(
        text, r"(    case Block::Air:\n        return false;\n    default:\n        break;\n    \}\n    return false;\n\}\n\nint chooseSoundVariant)",
        lambda m: "    case Block::ResinBlock:   // " + TAG + "\n    case Block::ResinBricks:\n"
        "    case Block::ChiseledResinBricks:\n        category = SoundCategory::Stone;\n        return true;\n" + m.group(1),
        "block sounds")
    STAGED[sound_cpp] = text
    print("SoundManager.cpp: patched")

# =================================================================== item icons (UI)
ui_cpp = find_one("InventoryUI.cpp", "CraftItem::MilkBucket")
text = load(ui_cpp)
text = sub_once(text, r"(           \|\| item == CraftItem::MilkBucket[^\n]*\n)",
                lambda m: m.group(1) + "           || item == CraftItem::ResinClump || item == CraftItem::ResinBrick   // " + TAG + "\n",
                "icon list")
text = sub_once(text, r"(        : item == CraftItem::MilkBucket \? UiTextureTile::MilkBucket[^\n]*\n)",
                lambda m: m.group(1) + "        : item == CraftItem::ResinClump ? UiTextureTile::ResinClump   // " + TAG + "\n"
                "        : item == CraftItem::ResinBrick ? UiTextureTile::ResinBrick\n", "icon chain")
STAGED[ui_cpp] = text
print("InventoryUI.cpp: patched")

hand_h = find_one("HandRenderer.hpp", "CraftItem::MilkBucket")
text = load(hand_h)
text = sub_once(text, r"(            case CraftItem::MilkBucket: return static_cast<int>\(UiTextureTile::MilkBucket\);[^\n]*\n)",
                lambda m: m.group(1) + "            case CraftItem::ResinClump: return static_cast<int>(UiTextureTile::ResinClump);   // "
                + TAG + "\n            case CraftItem::ResinBrick: return static_cast<int>(UiTextureTile::ResinBrick);\n",
                "hand icon")
STAGED[hand_h] = text
print("HandRenderer.hpp: patched")

dropped_cpp = find_one("DroppedItems.cpp", "CraftItem::MilkBucket")
text = load(dropped_cpp)
text = sub_once(text, r"(    case CraftItem::MilkBucket: return static_cast<int>\(UiTextureTile::MilkBucket\);[^\n]*\n)",
                lambda m: m.group(1) + "    case CraftItem::ResinClump: return static_cast<int>(UiTextureTile::ResinClump);   // "
                + TAG + "\n    case CraftItem::ResinBrick: return static_cast<int>(UiTextureTile::ResinBrick);\n",
                "dropped item tile")
text = sub_once(text, r'(            \{CraftItem::MilkBucket, \{"milk_bucket", "water_bucket"\}\},\n)',
                lambda m: m.group(1) + '            {CraftItem::ResinClump, {"resin_clump"}},   // ' + TAG + "\n"
                '            {CraftItem::ResinBrick, {"resin_brick"}},\n', "3D item models")
STAGED[dropped_cpp] = text
print("DroppedItems.cpp: patched")

# =================================================================== UI atlas tiles
atlas_h = find_one("TextureAtlas.hpp", "enum class UiTextureTile")
text = load(atlas_h)
text = append_enumerators(text, r"enum class UiTextureTile[^{]*\{", [n for n, _ in ITEM_ICONS], "UiTextureTile")
STAGED[atlas_h] = text

atlas_cpp = find_one("TextureAtlas.cpp", "UiTextureTile::MilkBucket")
text = load(atlas_cpp)
text = sub_once(
    text, r'(              "Milk bucket tile must fit the UI atlas \(raise UiRows first\)"\);\n)',
    lambda m: m.group(1) + "static_assert(static_cast<int>(UiTextureTile::ResinBrick)   // " + TAG + "\n"
    "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
    '              "Resin item tiles must fit the UI atlas (raise UiRows first)");\n', "static_assert")
icon_code = """    // RESIN: icons of the resin clump and the resin brick.
    for (const auto& [tile, file] : {std::pair<UiTextureTile, const char*>{UiTextureTile::ResinClump, "resin_clump.png"},
                                     std::pair<UiTextureTile, const char*>{UiTextureTile::ResinBrick, "resin_brick.png"}}) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / file;
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(tile), TextureAtlasLayout::UiTileSize,
                              TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add resin item icon '" << iconPath << "'\\n";
        }
    }
"""
text = sub_once(
    text, r"(            std::cerr << \"Could not add milk bucket item texture '\" << iconPath << \"'\\n\";\n        \}\n    \}\n)",
    lambda m: m.group(1) + icon_code, "icon loading")
STAGED[atlas_cpp] = text
print("TextureAtlas.hpp / TextureAtlas.cpp: patched")

# =================================================================== Furnace.cpp
furnace = find_one("Furnace.cpp", "bool furnaceSmeltResult")
text = load(furnace)
text = sub_once(text, r"(        if \(input\.craftItem == CraftItem::Kelp\) \{)",
                lambda m: "        if (input.craftItem == CraftItem::ResinClump) {   // " + TAG + "\n"
                "            result = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::ResinBrick};\n"
                "            return true;\n        }\n" + m.group(1), "smelting")
STAGED[furnace] = text
print("Furnace.cpp: patched")

# =================================================================== shaped blocks: resin brick slab / stairs / wall
shaped = find_one("ShapedBlocks.hpp", "ShapedFamilies[]", optional=True)
if shaped is not None:
    text = load(shaped)
    rows = list(re.finditer(r'^    \{"[^"]+", Block::\w+, -?\d+, (?:true|false)(?:, (?:true|false))?\},$', text, re.M))
    if not rows:
        fail("the rows of ShapedFamilies were not found in ShapedBlocks.hpp")
    last = rows[-1]
    text = (text[:last.end()] + '\n    {"Resin Brick", Block::ResinBricks, -1, true},   // ' + TAG + ": append only"
            + text[last.end():])
    if "ShapedBlockCuttings" in text:
        text = sub_once(text, r"(inline constexpr ShapedBlockCutting ShapedBlockCuttings\[\] = \{\n)",
                        lambda m: m.group(1) + "    {Block::ResinBricks, Block::ChiseledResinBricks},   // " + TAG + "\n",
                        "stonecutter: resin bricks -> chiseled")
        extra = ""
    else:
        extra = " (apply_shapes_stonecutter.py is not applied: no Chiseled Resin Bricks in the stonecutter)"
    STAGED[shaped] = text
    print("ShapedBlocks.hpp: Resin Brick slab / stairs / wall added" + extra)
else:
    print("note: ShapedBlocks.hpp not found: no resin brick slab / stairs / wall")

# =================================================================== recipes
craft = find_one("Crafting.cpp", "shapedRecipeTable", optional=True)
if craft is not None:
    text = load(craft)
    recipes = '''        // RESIN: 9 clumps <-> a resin block, 4 resin bricks (items) -> 4 resin brick blocks, 2 slabs -> chiseled.
        {
            const auto resinFamily = [] {
                for (int index = 0; index < ShapedFamilyCount; ++index) {
                    if (ShapedFamilies[index].woodType < 0 && ShapedFamilies[index].source == Block::ResinBricks) return index;
                }
                return 0;
            };
            const auto addResin = [&](const char* name, const RecipeIngredient& unit, int width, int height,
                                      Block output, CraftItem outputItem, int outputQuantity) {
                const std::size_t id = Recipes.size() + result.recipes.size();
                result.names.push_back(name);
                CraftRecipe recipe{static_cast<CraftRecipeId>(id), "", unit, {}, outputItem,
                                   ToolType::None, outputQuantity, ArmorType::None, {}, output};
                recipe.first.quantity = width * height;
                result.recipes.push_back(recipe);
                CraftPattern pattern;
                pattern.width = width;
                pattern.height = height;
                pattern.shapeless = false;
                pattern.mirrorable = true;
                for (int cell = 0; cell < width * height; ++cell) pattern.cells[static_cast<std::size_t>(cell)] = unit;
                result.patterns.push_back(pattern);
            };
            const RecipeIngredient clump{Block::Air, CraftItem::ResinClump, 1};
            const RecipeIngredient brick{Block::Air, CraftItem::ResinBrick, 1};
            const RecipeIngredient block{Block::ResinBlock, CraftItem::None, 1};
            const RecipeIngredient slab{shapedSlabBlock(resinFamily(), ShapedBottom), CraftItem::None, 1};
            addResin("Resin Block", clump, 3, 3, Block::ResinBlock, CraftItem::None, 1);
            addResin("Resin Clump (from block)", block, 1, 1, Block::Air, CraftItem::ResinClump, 9);
            addResin("Resin Bricks", brick, 2, 2, Block::ResinBricks, CraftItem::None, 4);
            addResin("Chiseled Resin Bricks", slab, 1, 2, Block::ChiseledResinBricks, CraftItem::None, 1);
        }
'''
    anchor = "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n            result.recipes[index].displayName"
    if text.count(anchor) != 1:
        fail("anchor not found: the end of shapedRecipeTable in Crafting.cpp")
    STAGED[craft] = text.replace(anchor, recipes + anchor)
    print("Crafting.cpp: 4 recipes added")
else:
    print("note: Crafting.cpp has no shapedRecipeTable (apply_shapes.py): no resin recipes")

# =================================================================== Creaking: resin when hit
creaking_h = find_one("Creaking.hpp", "class Creaking", optional=True)
creaking_cpp = find_one("Creaking.cpp", "Creaking::onHurt", optional=True)
if creaking_h is not None and creaking_cpp is not None:
    text = load(creaking_h)
    text = sub_once(text, r"(    float animTime\{0\.0f\};\n)",
                    lambda m: m.group(1) + "    unsigned lastPlayerHitStamp{0};   // " + TAG + ": the hits that already gave resin\n",
                    "Creaking.hpp member")
    STAGED[creaking_h] = text
    text = load(creaking_cpp)
    text = sub_once(
        text, r"void Creaking::onHurt\(bool died\) \{\n    \(void\)died;[^\n]*\n\}",
        "void Creaking::onHurt(bool died) {\n"
        "    (void)died;\n"
        "    // " + TAG + ": every hit of the player makes it drop a resin clump.\n"
        "    if (hurtByPlayerStamp != lastPlayerHitStamp) {\n"
        "        lastPlayerHitStamp = hurtByPlayerStamp;\n"
        "        pendingDrops.push_back(ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::ResinClump});\n"
        "    }\n}", "Creaking::onHurt")
    STAGED[creaking_cpp] = text
    print("Creaking: drops a resin clump per hit")
else:
    print("note: the Creaking is not applied: resin has no source yet (apply_creaking.py, then run this again is not needed: "
          "undo this script, apply the Creaking, and apply this one)")

# =================================================================== atlas (blocks)
gen = find_one("generate_atlas.py", "BLOCK_TILES")
layout = find_one("TextureAtlasLayout.hpp", "BlockRows")
gen_text = load(gen)
layout_text = load(layout)
rows = "".join(f'\n    ("{path}", "{label}"),' for path, label in ATLAS_ENTRIES)
gen_text = sub_once(
    gen_text, r"(^BLOCK_TILES = \(.*?)(\n\)\n)",
    lambda m: m.group(1).rstrip() + ("" if m.group(1).rstrip().endswith(",") else ",") + rows + m.group(2),
    "BLOCK_TILES", re.S | re.M)


def tile_count(name):
    start = re.search(rf"^{name} = \(", gen_text, re.M)
    end = gen_text.index("\n)\n", start.end())
    return len(re.findall(r'^\s*\("', gen_text[start.end():end], re.M))


def enum_tile_index(name):
    body = re.search(r"enum class TextureTile[^{]*\{(.*?)\n\};", load(chunk_h), re.S).group(1)
    body = re.sub(r"//[^\n]*", "", re.sub(r"#[^\n]*", "", body))
    names = [n.strip().split("=")[0].strip() for n in body.split(",") if n.strip()]
    return names.index(name), len(names)


count = tile_count("BLOCK_TILES")
columns = int(re.search(r"^BLOCK_COLUMNS = (\d+)", gen_text, re.M).group(1))
py_match = re.search(r"^BLOCK_ROWS = (\d+)", gen_text, re.M)
cpp_match = re.search(r"constexpr int BlockRows = (\d+);", layout_text)
if py_match is None or cpp_match is None:
    fail("block rows constants not found")
last_index, enum_total = enum_tile_index("ChiseledResinBricks")
first_index, _ = enum_tile_index("ResinBlock")
print(f"atlas block: {count} entries in BLOCK_TILES, {enum_total} tiles in TextureTile "
      f"(the resin tiles are tiles {first_index}..{last_index})")
if count != last_index + 1:
    print("  WARNING: BLOCK_TILES and TextureTile do not have the same length. A tile is the picture at "
          "the SAME position in BLOCK_TILES, so tiles would show wrong pictures. Send this line to Claude.")
rows_needed = max(math.ceil(max(count, last_index + 1) / columns), int(py_match.group(1)), int(cpp_match.group(1)))
print(f"atlas block: {columns} columns -> {rows_needed} rows (python {py_match.group(1)}, C++ {cpp_match.group(1)})")
gen_text = gen_text[:py_match.start(1)] + str(rows_needed) + gen_text[py_match.end(1):]
cpp_match = re.search(r"constexpr int BlockRows = (\d+);", layout_text)
layout_text = layout_text[:cpp_match.start(1)] + str(rows_needed) + layout_text[cpp_match.end(1):]

# the item icons are tiles of the UI atlas: make sure the atlas has room for them (UiRows)
def ui_enum_index(name):
    body = re.search(r"enum class UiTextureTile[^{]*\{(.*?)\n\};", load(atlas_h), re.S).group(1)
    body = re.sub(r"//[^\n]*", "", body)
    names = [n.strip().split("=")[0].strip() for n in body.split(",") if n.strip()]
    return names.index(name), len(names)


ui_last, ui_total = ui_enum_index("ResinBrick")
ui_columns = int(re.search(r"constexpr int UiColumns = (\d+);", layout_text).group(1))
ui_rows_now = int(re.search(r"constexpr int UiRows = (\d+);", layout_text).group(1))
ui_rows_py = re.search(r"^UI_ROWS = (\d+)", gen_text, re.M)
ui_rows_needed = max(math.ceil((ui_last + 1) / ui_columns), ui_rows_now)
print(f"atlas ui: {ui_total} item tiles (the resin icons are tiles {ui_last - 1}, {ui_last}), "
      f"{ui_columns} columns -> {ui_rows_needed} rows (C++ {ui_rows_now})")
if ui_rows_needed != ui_rows_now:
    layout_text = re.sub(r"(constexpr int UiRows = )\d+;", lambda m: m.group(1) + f"{ui_rows_needed};", layout_text, count=1)
    if ui_rows_py is not None:
        gen_text = gen_text[:ui_rows_py.start(1)] + str(max(ui_rows_needed, int(ui_rows_py.group(1)))) + gen_text[ui_rows_py.end(1):]
STAGED[gen] = gen_text
STAGED[layout] = layout_text

# =================================================================== write
for path, new_text in STAGED.items():
    if new_text == path.read_text(encoding="utf-8"):
        continue
    backup = path.with_name(path.name + SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")

missing = [name for name in ("resin_block.png", "resin_bricks.png", "chiseled_resin_bricks.png")
           if not (ROOT / "assets" / "textures" / "blocks" / name).exists()]
missing += [name for _, name in ITEM_ICONS if not (ROOT / "assets" / "textures" / "items" / name).exists()]
if missing:
    print("TEXTURES MISSING:", ", ".join(missing))
print("\nNext: python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures, then rebuild.")
