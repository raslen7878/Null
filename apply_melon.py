#!/usr/bin/env python3
"""apply_melon.py  (MELON)  - stage 1: melon block, melon slice, eating, crafting, wild patches

* Block::Melon (a cube with a top and a side texture), mined with an axe, hardness 1.0.
  Breaking it drops 3-7 melon slices (like Minecraft), it is not an item you collect.
* CraftItem::MelonSlice: name, icon (inventory, hand, dropped), food (2 hunger, 1.2 saturation).
* Crafting: 9 melon slices -> 1 melon block (3x3), listed in the recipe book (Materials).
* Wild melon patches in jungles (1 chunk in 6) and sparse jungles (1 chunk in 64), as on the wiki.
* Atlas: blocks/melon_side.png, blocks/melon_top.png, items/melon_slice.png (rows are raised
  automatically when the tiles no longer fit, in generate_atlas.py AND TextureAtlasLayout.hpp).
Needs: apply_sparse_jungle.py already applied (the patches use SparseJungleGeneratorVersion).
Usage: python3 apply_melon.py [project_root]       Backups: <file>.before_melon
Nothing is written unless every edit could be applied.
"""
import math
import re
import sys
from pathlib import Path

TAG = "MELON"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}
STAGED = {}


def fail(message):
    print("ERROR:", message)
    sys.exit(1)


def all_files(suffixes):
    for path in ROOT.rglob("*"):
        if (path.suffix in suffixes and path.is_file() and not SKIP & set(path.parts)
                and ".before_" not in path.name
                and not any(p.startswith("build") for p in path.relative_to(ROOT).parts)):
            yield path


def find_one(name, must_contain):
    found = [p for p in all_files({Path(name).suffix}) if p.name == name
             and must_contain in p.read_text(encoding="utf-8", errors="ignore")]
    if not found:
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


def append_enumerator(text, header_re, name, label, before=None):
    """Adds `name` at the end of an enum (or just before the enumerator `before`)."""
    match = re.search(header_re, text)
    if match is None:
        fail(f"{label}: enum not found ({header_re})")
    close = text.index("\n};", match.end())
    body = text[match.end():close]
    if before is not None:
        found = list(re.finditer(r"\b" + before + r"\b", body))
        if not found:
            fail(f"{label}: enumerator {before} not found")
        position = found[-1].start()
        line_start = body.rfind("\n", 0, position) + 1
        indent = body[line_start:position]
        body = body[:line_start] + indent + name + ",\n" + body[line_start:]
    else:
        stripped = body.rstrip()
        trailing = stripped.endswith(",")
        body = stripped + ("" if trailing else ",") + "\n    " + name + ("," if trailing else "")
    return text[:match.end()] + body + text[close:]


def insert_table_row(text, start_pattern, new, label):
    match = re.search(start_pattern, text, re.M)
    if match is None:
        fail(f"{label}: table not found")
    close = text.index("\n}};", match.end())
    before = text[:close].rstrip()
    return before + ("" if before.endswith(",") else ",") + "\n" + new + text[close:]


def add_line_after(text, pattern, new_line_for, label):
    """Inserts a copy of the matched line (with its indentation) after it."""
    match = re.search(pattern, text)
    if match is None:
        fail(f"anchor not found for: {label}")
    indent = match.group(2)
    return text[:match.end()] + "\n" + indent + new_line_for + text[match.end():]


# ------------------------------------------------------------------ Chunk.hpp
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
text = load(chunk_h)
if TAG in text:
    print("Chunk.hpp: already patched")
else:
    text = append_enumerator(text, r"enum class Block\s*(?::[^{]*)?\{", "Melon  // " + TAG, "Chunk.hpp Block")
    text = text.replace("Melon  // " + TAG + ",", "Melon,   // " + TAG)
    text = append_enumerator(text, r"enum class TextureTile[^{]*\{", "MelonSide", "Chunk.hpp TextureTile")
    text = append_enumerator(text, r"enum class TextureTile[^{]*\{", "MelonTop", "Chunk.hpp TextureTile")
    STAGED[chunk_h] = text
    print("Chunk.hpp: patched")

# the number of block kinds (arrays of block models) must now include Melon
for path in all_files({".hpp", ".h", ".cpp"}):
    content = load(path)
    match = re.search(r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)", content)
    if match and match.group(2) != "Melon":
        STAGED[path] = (content[:match.start(2)] + "Melon" + content[match.end(2):])
        print(f"{path.name}: BlockCount now counts up to Block::Melon (was {match.group(2)})")

# ------------------------------------------------------------------ Chunk.cpp
chunk_cpp = find_one("Chunk.cpp", "TextureTile Chunk::textureForBlock")
text = load(chunk_cpp)
if TAG in text:
    print("Chunk.cpp: already patched")
else:
    text = sub_once(
        text, r"(\n)(    if \(block == Block::DriedKelpBlock\) \{)",
        lambda m: m.group(1) + "    if (block == Block::Melon) {   // " + TAG + "\n"
        "        if (face == static_cast<int>(BlockFace::Top)\n"
        "            || face == static_cast<int>(BlockFace::Bottom)) {\n"
        "            return TextureTile::MelonTop;\n"
        "        }\n"
        "        return TextureTile::MelonSide;\n"
        "    }\n" + m.group(2), "texture of the melon block")
    STAGED[chunk_cpp] = text
    print("Chunk.cpp: patched")

# -------------------------------------------------------------- Inventory.hpp
inv_h = find_one("Inventory.hpp", "enum class CraftItem")
text = load(inv_h)
if "MelonSlice" in text:
    print("Inventory.hpp: already patched")
else:
    match = re.search(r"(enum class CraftItem[^{]*\{.*?\n)(\s*)Count = (\d+)(\s*\n\};)", text, re.S)
    if match is None:
        fail('Inventory.hpp: the CraftItem enum with "Count = N" was not found')
    number = int(match.group(3))
    new = (f"{match.group(1)}{match.group(2)}MelonSlice = {number},   // {TAG}\n"
           f"{match.group(2)}Count = {number + 1}{match.group(4)}")
    STAGED[inv_h] = text[:match.start()] + new + text[match.end():]
    print(f"Inventory.hpp: patched (MelonSlice = {number})")

# -------------------------------------------------------------- Inventory.cpp
inv_cpp = find_one("Inventory.cpp", "craftItemDisplayName")
text = load(inv_cpp)
if TAG in text:
    print("Inventory.cpp: already patched")
else:
    text = sub_once(text, r"(\n[ \t]*\|\| type == Block::DriedKelpBlock)(\n)",
                    lambda m: m.group(1) + "\n        || type == Block::Melon   // " + TAG + m.group(2),
                    "isValidBlock")
    text = sub_once(text, r'(case Block::DriedKelpBlock: return "Dried Kelp Block";)',
                    lambda m: m.group(1) + '\n    case Block::Melon: return "Melon";   // ' + TAG,
                    "block name")
    text = sub_once(text, r'(case CraftItem::DriedKelp: return "Dried Kelp";)',
                    lambda m: m.group(1) + '\n    case CraftItem::MelonSlice: return "Melon Slice";   // ' + TAG,
                    "item name")
    STAGED[inv_cpp] = text
    print("Inventory.cpp: patched")

# ----------------------------------------------------------- SurvivalStats.cpp
stats = find_one("SurvivalStats.cpp", "int foodNutrition")
text = load(stats)
if TAG in text:
    print("SurvivalStats.cpp: already patched")
else:
    text = sub_once(text, r"(case CraftItem::DriedKelp: return 0\.6f;)",
                    lambda m: m.group(1) + "\n    case CraftItem::MelonSlice: return 1.2f;   // " + TAG, "saturation")
    text = sub_once(text, r"(case CraftItem::DriedKelp: return 1;)",
                    lambda m: m.group(1) + "\n    case CraftItem::MelonSlice: return 2;   // " + TAG, "nutrition")
    STAGED[stats] = text
    print("SurvivalStats.cpp: patched")

# ---------------------------------------------------------------- icon mappings
ui = find_one("InventoryUI.cpp", "CraftItem::DriedKelp")
text = load(ui)
if TAG in text:
    print("InventoryUI.cpp: already patched")
else:
    text = sub_once(
        text, r"(\n)(    if \(item == CraftItem::DriedKelp \|\| item == CraftItem::Kelp\) \{)",
        lambda m: m.group(1) + "    if (item == CraftItem::MelonSlice) {   // " + TAG + "\n"
        "        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(\n"
        "            static_cast<int>(UiTextureTile::MelonSlice));\n"
        "        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n"
        "                r.u0, r.vTop, r.u1, r.vBottom);\n"
        "        return;\n"
        "    }\n" + m.group(2), "inventory icon")
    STAGED[ui] = text
    print("InventoryUI.cpp: patched")

for name in ("HandRenderer.hpp", "DroppedItems.cpp"):
    path = find_one(name, "UiTextureTile::DriedKelp")
    text = load(path)
    if TAG in text:
        print(f"{name}: already patched")
        continue
    text = add_line_after(
        text, r"(\n([ \t]*)case CraftItem::DriedKelp: return static_cast<int>\(UiTextureTile::DriedKelp\);[^\n]*)",
        "case CraftItem::MelonSlice: return static_cast<int>(UiTextureTile::MelonSlice);   // " + TAG,
        name + " item tile")
    STAGED[path] = text
    print(f"{name}: patched")

# ------------------------------------------------------------ BlockInteraction.cpp
inter = find_one("BlockInteraction.cpp", "clayBallDrop")
text = load(inter)
if TAG in text:
    print("BlockInteraction.cpp: already patched")
else:
    text = sub_once(
        text, r"(    const bool clayBallDrop = actual == Block::Clay;\n)",
        lambda m: m.group(1) + "    const bool melonDrop = actual == Block::Melon;   // " + TAG + ": 3 to 7 slices\n"
        "    int melonSlices = 3;\n"
        "    if (melonDrop) {\n"
        "        for (int extra = 0; extra < 4; ++extra) {\n"
        "            if (randomDrop(2)) ++melonSlices;\n"
        "        }\n"
        "    }\n", "melon drop flag")
    text = sub_once(
        text,
        r"(    \} else if \(clayBallDrop\) \{\n        if \(!droppedItems\.spawnCraftStack\(CraftItem::ClayBall, 4, dropPosition\)\) \{\n"
        r"            if \(dropsApple\) droppedItems\.removeLast\(\);\n            return false;\n        \}\n)",
        lambda m: m.group(1) + "    } else if (melonDrop) {   // " + TAG + "\n"
        "        if (!droppedItems.spawnCraftStack(CraftItem::MelonSlice, melonSlices, dropPosition)) {\n"
        "            if (dropsApple) droppedItems.removeLast();\n"
        "            return false;\n"
        "        }\n", "melon drop")
    text = sub_once(text, r"\(dropsBlock \|\| snowballDrop \|\| clayBallDrop \|\| flowerPotDrop\)",
                    "(dropsBlock || snowballDrop || clayBallDrop || flowerPotDrop || melonDrop)",
                    "melon drop rollback")
    STAGED[inter] = text
    print("BlockInteraction.cpp: patched")

# ----------------------------------------------------------------- Tools.cpp
tools = find_one("Tools.cpp", "BlockCategory blockCategory")
text = load(tools)
if TAG in text:
    print("Tools.cpp: already patched")
else:
    text = sub_once(text, r"(BlockCategory blockCategory\(Block block\) \{\n)",
                    lambda m: m.group(1) + "    if (block == Block::Melon) return BlockCategory::Wood;   // " + TAG + ": axe\n",
                    "blockCategory")
    text = sub_once(text, r"(float blockHardness\(Block block\) \{\n)",
                    lambda m: m.group(1) + "    if (block == Block::Melon) return 1.0f;   // " + TAG + "\n",
                    "blockHardness")
    STAGED[tools] = text
    print("Tools.cpp: patched")

# ------------------------------------------------------------ Crafting + recipe book
craft_h = find_one("Crafting.hpp", "enum class CraftRecipeId")
text = load(craft_h)
if "MelonBlock" in text:
    print("Crafting.hpp: already patched")
else:
    STAGED[craft_h] = append_enumerator(text, r"enum class CraftRecipeId[^{]*\{", "MelonBlock",
                                        "Crafting.hpp", before="Count")
    print("Crafting.hpp: patched")

craft_cpp = find_one("Crafting.cpp", "DriedKelpItem")
text = load(craft_cpp)
if "MelonBlock" in text:
    print("Crafting.cpp: already patched")
else:
    text = sub_once(
        text, r"(constexpr RecipeIngredient DriedKelpItem\{[^}]*\};\n)",
        lambda m: m.group(1) + "constexpr RecipeIngredient MelonSliceItem{Block::Air, CraftItem::MelonSlice, 1};   // " + TAG + "\n",
        "MelonSliceItem")
    text = insert_table_row(
        text, r"std::array<CraftRecipe, .*?> Recipes\{\{",
        '    // ' + TAG + ': 3x3 melon slices make a melon block\n'
        '    {CraftRecipeId::MelonBlock, "Melon",\n'
        '     {Block::Air, CraftItem::MelonSlice, 9}, {}, CraftItem::None, ToolType::None, 1,\n'
        '     ArmorType::None, {}, Block::Melon}', "Crafting.cpp recipes")
    text = insert_table_row(
        text, r"std::array<CraftPattern, .*?> Patterns\{\{",
        '    // Melon: 3x3 melon slices\n'
        '    {3, 3, false, true,\n'
        '     {MelonSliceItem, MelonSliceItem, MelonSliceItem,\n'
        '      MelonSliceItem, MelonSliceItem, MelonSliceItem,\n'
        '      MelonSliceItem, MelonSliceItem, MelonSliceItem}}', "Crafting.cpp patterns")
    STAGED[craft_cpp] = text
    print("Crafting.cpp: patched")

book = find_one("RecipeBook.cpp", "recipeTabOf")
text = load(book)
if "MelonBlock" in text:
    print("RecipeBook.cpp: already patched")
else:
    STAGED[book] = sub_once(text, r"(\n)(    case CraftRecipeId::DriedKelpBlock:\n)",
                            lambda m: m.group(1) + "    case CraftRecipeId::MelonBlock:\n" + m.group(2),
                            "recipe book tab")
    print("RecipeBook.cpp: patched")

# ----------------------------------------------------------------- World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = load(world)
if TAG in text:
    print("World.cpp: already patched")
else:
    if "SparseJungleGeneratorVersion" not in text:
        fail("World.cpp has no SparseJungleGeneratorVersion: run apply_sparse_jungle.py first")
    melons = """
// MELON: wild melon patches. Wiki: a jungle has one patch in about 6 chunks, a sparse jungle one in
// about 64. A patch is a loose group of melons on grass around one spot.
constexpr std::uint64_t JungleMelonSalt = 248;

void placeJungleMelons(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    const int centerX = 2 + static_cast<int>(
        coordinateRandom(seed, chunk.x, chunk.z, JungleMelonSalt + 1) * (ChunkSize - 4));
    const int centerZ = 2 + static_cast<int>(
        coordinateRandom(seed, chunk.x, chunk.z, JungleMelonSalt + 2) * (ChunkSize - 4));
    const BiomeType centerBiome = grid.at(centerX, centerZ).biome;
    if (centerBiome != BiomeType::Jungle && centerBiome != BiomeType::SparseJungle) return;
    const float chance = centerBiome == BiomeType::SparseJungle ? 1.0f / 64.0f : 1.0f / 6.0f;
    if (coordinateRandom(seed, chunk.x, chunk.z, JungleMelonSalt) >= chance) return;
    for (int attempt = 0; attempt < 28; ++attempt) {
        const int x = centerX + static_cast<int>(
            coordinateRandom(seed, chunk.x * 131 + attempt, chunk.z, JungleMelonSalt + 3) * 11.0f) - 5;
        const int z = centerZ + static_cast<int>(
            coordinateRandom(seed, chunk.x, chunk.z * 131 + attempt, JungleMelonSalt + 4) * 11.0f) - 5;
        if (x < 0 || x >= ChunkSize || z < 0 || z >= ChunkSize) continue;
        const Column& column = grid.at(x, z);
        if ((column.biome != BiomeType::Jungle && column.biome != BiomeType::SparseJungle)
            || column.top != Block::Grass) {
            continue;
        }
        const int y = column.height + 1;
        if (y + 1 >= ChunkHeight || chunk.get(x, y, z) != Block::Air) continue;
        chunk.set(x, y, z, Block::Melon);
    }
}
"""
    text = sub_once(text, r"(Block::Seagrass\);\s*\}\s*\}\s*\}\s*\}\n)",
                    lambda m: m.group(1) + melons, "after placeSeagrass")
    text = sub_once(
        text, r"(placeSeagrass\(chunk, seed, grid\); \}\n    \}\n)",
        lambda m: m.group(1) +
        "    if (generatorVersion >= WorldSave::SparseJungleGeneratorVersion) {   // " + TAG + "\n"
        "        placeJungleMelons(chunk, seed, grid);\n"
        "    }\n", "melon call")
    STAGED[world] = text
    print("World.cpp: patched")

# ------------------------------------------------------------------ atlas files
atlas_h = find_one("TextureAtlas.hpp", "enum class UiTextureTile")
text = load(atlas_h)
if "MelonSlice" in text:
    print("TextureAtlas.hpp: already patched")
else:
    STAGED[atlas_h] = append_enumerator(text, r"enum class UiTextureTile[^{]*\{", "MelonSlice", "TextureAtlas.hpp")
    print("TextureAtlas.hpp: patched")

gen = find_one("generate_atlas.py", "BLOCK_TILES")
layout = find_one("TextureAtlasLayout.hpp", "BlockRows")
gen_text = load(gen)
layout_text = load(layout)
if "melon_side" not in gen_text:
    gen_text = sub_once(
        gen_text, r"(^BLOCK_TILES = \(.*?)(\n\)\n)",
        lambda m: m.group(1).rstrip() + ("" if m.group(1).rstrip().endswith(",") else ",")
        + '\n    ("blocks/melon_side.png", "Melon side"),\n    ("blocks/melon_top.png", "Melon top"),' + m.group(2),
        "BLOCK_TILES", re.S | re.M)
if "melon_slice" not in gen_text:
    gen_text = sub_once(
        gen_text, r"(^UI_TILES = \(.*?)(\n\)\n)",
        lambda m: m.group(1).rstrip() + ("" if m.group(1).rstrip().endswith(",") else ",")
        + '\n    ("items/melon_slice.png", "Melon slice"),' + m.group(2), "UI_TILES", re.S | re.M)
    gen_text = sub_once(
        gen_text, r"(^CENTERED_UI_TILES = \{.*?)(\n\}\n)",
        lambda m: m.group(1).rstrip() + ("" if m.group(1).rstrip().endswith(",") else ",")
        + '\n    "items/melon_slice.png",' + m.group(2), "CENTERED_UI_TILES", re.S | re.M)


def tile_count(name):
    start = re.search(rf"^{name} = \(", gen_text, re.M)
    end = gen_text.index("\n)\n", start.end())
    return len(re.findall(r'^\s*\("', gen_text[start.end():end], re.M))


for kind, tiles, py_rows, py_cols, cpp_rows in (("block", "BLOCK_TILES", "BLOCK_ROWS", "BLOCK_COLUMNS", "BlockRows"),
                                                ("ui", "UI_TILES", "UI_ROWS", "UI_COLUMNS", "UiRows")):
    count = tile_count(tiles)
    columns = int(re.search(rf"^{py_cols} = (\d+)", gen_text, re.M).group(1))
    py_match = re.search(rf"^{py_rows} = (\d+)", gen_text, re.M)
    cpp_match = re.search(rf"constexpr int {cpp_rows} = (\d+);", layout_text)
    if py_match is None or cpp_match is None:
        fail(f"{kind} rows constants not found")
    rows = max(math.ceil(count / columns), int(py_match.group(1)), int(cpp_match.group(1)))
    print(f"atlas {kind}: {count} tiles, {columns} columns -> {rows} rows (python {py_match.group(1)}, C++ {cpp_match.group(1)})")
    gen_text = gen_text[:py_match.start(1)] + str(rows) + gen_text[py_match.end(1):]
    cpp_match = re.search(rf"constexpr int {cpp_rows} = (\d+);", layout_text)
    layout_text = layout_text[:cpp_match.start(1)] + str(rows) + layout_text[cpp_match.end(1):]
if gen_text != gen.read_text(encoding="utf-8"):
    STAGED[gen] = gen_text
if layout_text != layout.read_text(encoding="utf-8"):
    STAGED[layout] = layout_text

# ------------------------------------------------------------------ write everything
for path, new_text in STAGED.items():
    backup = path.with_name(path.name + ".before_melon")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")
print("Next: regenerate the atlas, rebuild, create a NEW world:")
print("  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures")
