#!/usr/bin/env python3
"""apply_smithing_table.py: the Smithing Table block, job site of the toolsmith.

Run from the project root, after apply_cartography_table.py. Recipe: 2 iron ingots +
4 planks. It has no screen of its own yet. Every changed file first gets a copy named
<file>.before_smithing. Nothing is written unless every anchor is found. Safe to run twice.
"""
import math, os, re, shutil, sys

TILES = ["SmithingTableTop", "SmithingTableBottom", "SmithingTableFront", "SmithingTableSide"]
ATLAS_LOAD = '''    // SMITHING_TABLE: a missing texture only leaves that tile blank.
    {
        constexpr const char* smithingFiles[] = {
            "smithing_table_top.png", "smithing_table_bottom.png",
            "smithing_table_front.png", "smithing_table_side.png"
        };
        for (std::size_t index = 0; index < std::size(smithingFiles); ++index) {
            LoadedImage smithingTile;
            const std::filesystem::path smithingPath = directory / smithingFiles[index];
            if (!loadPngRgba(smithingPath.string(), smithingTile)
                || !copyAtlasTile(atlas, smithingTile,
                                  static_cast<int>(TextureTile::SmithingTableTop)
                                      + static_cast<int>(index),
                                  TextureAtlasLayout::BlockTileSize,
                                  TextureAtlasLayout::BlockPadding,
                                  TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add smithing table texture " << smithingPath << "\\n";
            }
        }
    }
'''
TILE_MAPPING = '''    if (block == Block::SmithingTable) {   // SMITHING_TABLE
        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::SmithingTableTop;
        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::SmithingTableBottom;
        if (face == static_cast<int>(BlockFace::Front)) return TextureTile::SmithingTableFront;
        return TextureTile::SmithingTableSide;
    }
'''
RECIPE = '''    // SMITHING_TABLE
    {CraftRecipeId::SmithingTable, "Smithing Table",
     {Block::Air, CraftItem::IronIngot, 2}, {Block::Air, CraftItem::WoodenPlanks, 4},
     CraftItem::None, ToolType::None, 1, ArmorType::None, {}, Block::SmithingTable}'''
PATTERN = '''     // Smithing Table: 2 iron ingots over 4 planks
     {2, 3, false, true,
      {RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}, Planks, Planks, Planks, Planks}}'''

texts, errors, notes = {}, [], []

def load(path):
    if path not in texts:
        if not os.path.exists(path):
            errors.append("missing file: " + path)
            return None
        with open(path, encoding="utf-8", newline="") as f:
            texts[path] = f.read().replace("\r\n", "\n")
    return texts[path]

def edit(path, pattern, make, done, required=True):
    """Replaces the single match of `pattern` by make(match), unless `done` is already there."""
    text = load(path)
    if text is None or done in text:
        return
    found = list(re.finditer(pattern, text, re.M))
    if len(found) != 1:
        (errors if required else notes).append(
            "%s: %r found %d times (expected 1)" % (path, pattern, len(found)))
        return
    m = found[0]
    texts[path] = text[:m.start()] + make(m) + text[m.end():]

def append_enum(path, header, names, done):
    """Appends enumerators at the end of an enum (before a final Count if there is one)."""
    text = load(path)
    if text is None or done in text:
        return
    start = re.search(header + r"[^{;]*\{", text)
    end = re.compile(r"^[ \t]*\};", re.M).search(text, start.end()) if start else None
    if not end:
        errors.append("%s: enum %s not found" % (path, header))
        return
    body = text[start.end():end.start()].rstrip()
    count = re.search(r"\n[ \t]*Count\b[^\n]*$", body)
    tail = ""
    if count:
        body, tail = body[:count.start()].rstrip(), body[count.start():]
    lines = body.split("\n")
    code, sep, comment = lines[-1].partition("//")
    if not code.rstrip().endswith(","):
        lines[-1] = code.rstrip() + "," + ("  " + sep + comment if sep else "")
    add = "".join("\n    %s,   // SMITHING_TABLE" % n for n in names)
    texts[path] = text[:start.end()] + "\n".join(lines) + add + tail + "\n" + text[end.start():]

def raise_rows(enum_path):
    """BlockRows must cover the block tiles (4 new ones)."""
    body = re.search(r"enum class TextureTile[^{]*\{(.*?)^[ \t]*\};", texts[enum_path], re.S | re.M)
    body = re.sub(r"//[^\n]*", "", body.group(1))
    value, values = -1, []
    for item in [x.strip() for x in body.split(",") if x.strip()]:
        name, sep, number = item.partition("=")
        if sep and not number.strip().isdigit():
            notes.append("TextureTile has computed values: check BlockRows yourself")
            return
        value = int(number) if sep else value + 1
        if name.strip() != "Count":
            values.append(value)
    if set(values[-4:]) & set(values[:-4]):
        errors.append("TextureTile: the new tiles would reuse existing numbers")
        return
    tiles = max(values) + 1
    for path in ("src/TextureAtlasLayout.hpp", "src/TextureAtlas.hpp", "src/Chunk.hpp"):
        if not os.path.exists(path):
            continue
        text = load(path)
        rows = re.search(r"\b(BlockRows\s*(?:=|\{)\s*)(\d+)", text)
        cols = re.search(r"\bBlockColumns\s*(?:=|\{)\s*(\d+)", text)
        if rows and cols:
            need = math.ceil(tiles / int(cols.group(1)))
            if need > int(rows.group(2)):
                texts[path] = text[:rows.start(2)] + str(need) + text[rows.end(2):]
                notes.append("BlockRows raised to %d" % need)
            return
    notes.append("BlockRows / BlockColumns not found: check the atlas size yourself")

def main():
    if not os.path.isdir("src"):
        sys.exit("Run this script from the project root.")
    append_enum("src/Chunk.hpp", r"enum class Block\s*:\s*std::uint16_t", ["SmithingTable"],
                "SmithingTable,")
    edit("src/Chunk.hpp", r"static_cast<std::size_t>\(Block::\w+\)\s*\+\s*1;",
         lambda m: "static_cast<std::size_t>(Block::SmithingTable) + 1;",
         "static_cast<std::size_t>(Block::SmithingTable) + 1;")
    append_enum("src/Chunk.hpp", r"enum class TextureTile\s*:\s*int", TILES, "SmithingTableTop,")
    edit("src/Chunk.cpp", r"^[ \t]*if \(block == Block::Stonecutter\) \{",
         lambda m: TILE_MAPPING + m.group(0), "Block::SmithingTable")
    edit("src/Inventory.cpp", r"type == Block::CartographyTable\b",
         lambda m: m.group(0) + " || type == Block::SmithingTable", "type == Block::SmithingTable")
    edit("src/Inventory.cpp", r"^[ \t]*case Block::CartographyTable:\s*return[^\n]*\n",
         lambda m: m.group(0) + '    case Block::SmithingTable: return "Smithing Table";\n',
         'return "Smithing Table"')
    add_case = lambda m: m.group(0) + "\n    case Block::SmithingTable:"
    for path in ("src/Tools.cpp", "src/SoundManager.cpp"):
        edit(path, r"case Block::CartographyTable:", add_case, "Block::SmithingTable")
    append_enum("src/Crafting.hpp", r"enum class CraftRecipeId", ["SmithingTable"],
                "SmithingTable,")
    text = load("src/Crafting.cpp")
    if text is not None and "CraftRecipeId::SmithingTable" not in text:
        # both arrays are indexed by the recipe id, so each gets its entry at the very end
        for name, entry in (("Recipes", RECIPE), ("Patterns", PATTERN)):
            start = re.search(r"CraftRecipeId::Count\)>\s*" + name + r"\s*\{", text)
            end = text.find("}};", start.end()) if start else -1
            if end < 0:
                errors.append("src/Crafting.cpp: the %s array was not found" % name)
                continue
            before = text[:end].rstrip()
            text = before + ("" if before.endswith(",") else ",") + "\n" + entry + text[end:]
        texts["src/Crafting.cpp"] = text
    edit("src/RecipeBook.cpp", r"case CraftRecipeId::CartographyTable:",
         lambda m: m.group(0) + "\n    case CraftRecipeId::SmithingTable:",
         "CraftRecipeId::SmithingTable", required=False)
    edit("src/TextureAtlas.cpp", r"^[ \t]*// CARTOGRAPHY_TABLE: a missing texture",
         lambda m: ATLAS_LOAD + m.group(0), "SMITHING_TABLE")

    villager = "src/entities/mobs/passive/villager/"
    edit(villager + "VillagerGoals.hpp", r"^[ \t]*case Block::Grindstone:",
         lambda m: "    case Block::SmithingTable:\n        return Profession::Toolsmith;\n"
         + m.group(0), "return Profession::Toolsmith")
    # the toolsmith now restocks at his table like the others
    trades = load(villager + "VillagerTrades.hpp")
    if trades is not None:
        texts[villager + "VillagerTrades.hpp"] = re.sub(
            r"\n[ \t]*// the toolsmith has no job-site block[^\n]*\n[ \t]*if \(profession == "
            r"VillagerModel::Profession::Toolsmith && needsRestock\(\)\)\s*restock\(\);",
            "", trades)

    if not errors:
        raise_rows("src/Chunk.hpp")
    if errors:
        print("Nothing was changed. Problems:")
        for e in errors:
            print("  - " + e)
        return 1
    changed = 0
    for path, text in texts.items():
        with open(path, encoding="utf-8", newline="") as f:
            raw = f.read()
        if "\r\n" in raw:
            text = text.replace("\n", "\r\n")
        if raw == text:
            continue
        if not os.path.exists(path + ".before_smithing"):
            shutil.copy2(path, path + ".before_smithing")
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        print("changed " + path)
        changed += 1
    for n in notes:
        print("note: " + n)
    print("Smithing table applied." if changed else "Already applied.")
    return 0

if __name__ == "__main__":
    sys.exit(main())
