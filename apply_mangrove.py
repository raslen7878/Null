#!/usr/bin/env python3
"""apply_mangrove.py  (MANGROVE_WOOD)  - real mangrove trees for the Mangrove Swamp

New blocks: MangroveLog, StrippedMangroveLog, MangroveLeaves, MangroveRoots, MuddyMangroveRoots
and MangrovePropagule (the hanging propagule, a plant). Everything that goes with a wood type:
stripping with an axe, tool categories, names, planks from the log (4 planks, replaces the old
"planks + red dye" stand-in), roots that you can see through, wind on the leaves, atlas tiles.
Generation (new generator version): Mangrove Swamp trees are now mangrove trees: stilt roots that
spread into the mud and the water, a log trunk out of them (some trees are tall), a broad ragged
crown and propagules hanging under it.
Not included: planting the propagule (the game has no saplings at all), the leaf and propagule items.

Usage: python3 apply_mangrove.py [project_root]       Backups: <file>.before_mangrove
Nothing is written unless every edit could be applied.
"""
import math
import re
import sys
from pathlib import Path

TAG = "MANGROVE_WOOD"
ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else Path.cwd()
SKIP = {"__pycache__", ".git"}
STAGED = {}

NEW_BLOCKS = ["MangroveLog", "StrippedMangroveLog", "MangroveLeaves", "MangroveRoots",
              "MuddyMangroveRoots", "MangrovePropagule"]
NEW_TILES = ["MangroveLogSide", "MangroveLogTop", "StrippedMangroveLogSide",
             "StrippedMangroveLogTop", "MangroveLeaves", "MangroveRootsSide", "MangroveRootsTop",
             "MuddyMangroveRootsSide", "MuddyMangroveRootsTop", "MangrovePropaguleHanging"]
ATLAS_ENTRIES = [
    ("blocks/mangrove_log.png", "Mangrove log side"),
    ("blocks/mangrove_log_top.png", "Mangrove log top"),
    ("blocks/stripped_mangrove_log.png", "Stripped mangrove log side"),
    ("blocks/stripped_mangrove_log_top.png", "Stripped mangrove log top"),
    ("blocks/mangrove_leaves.png", "Mangrove leaves"),
    ("blocks/mangrove_roots_side.png", "Mangrove roots side"),
    ("blocks/mangrove_roots_top.png", "Mangrove roots top"),
    ("blocks/muddy_mangrove_roots_side.png", "Muddy mangrove roots side"),
    ("blocks/muddy_mangrove_roots_top.png", "Muddy mangrove roots top"),
    ("blocks/mangrove_propagule_hanging.png", "Mangrove propagule"),
]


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


def append_enumerators(text, header_re, names, label):
    """Appends enumerators to a multi-line enum; copes with a trailing // comment."""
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
    lines.append("    // " + TAG + ": appended so saved block IDs stay stable.")
    for index, name in enumerate(names):
        lines.append("    " + name + ("," if index < len(names) - 1 else ""))
    return text[:match.end()] + "\n".join(lines) + text[close:]


def add_after(text, anchor_regex, new_text, label):
    """Inserts `new_text` right after the (single) match of anchor_regex."""
    return sub_once(text, "(" + anchor_regex + ")", lambda m: m.group(1) + new_text, label)


# =================================================================== Biome.hpp
biome_h = find_one("Biome.hpp", "enum class TreeKind")
text = load(biome_h)
if "Mangrove" in re.search(r"enum class TreeKind[^}]*\}", text, re.S).group(0):
    print("Biome.hpp: already patched")
else:
    STAGED[biome_h] = sub_once(text, r"(enum class TreeKind\s*\{[^}]*?)(\s*\};)",
                               lambda m: m.group(1) + ", Mangrove" + m.group(2), "TreeKind enum")
    print("Biome.hpp: patched")

# =================================================================== Chunk.hpp
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
text = load(chunk_h)
if "MangroveRoots" in text:
    print("Chunk.hpp: already patched")
else:
    text = append_enumerators(text, r"enum class Block\s*(?::[^{]*)?\{", NEW_BLOCKS, "Chunk.hpp Block")
    text = append_enumerators(text, r"enum class TextureTile[^{]*\{", NEW_TILES, "Chunk.hpp TextureTile")
    text = sub_once(
        text, r"return (block >= Block::StrippedOakLog && block <= Block::StrippedDarkOakLog)(;)",
        lambda m: "return (" + m.group(1) + ")\n        || block == Block::StrippedMangroveLog" + m.group(2), "isStrippedLogBlock")
    text = add_after(text, r"case Block::StrippedDarkOakLog: return Block::DarkOakLog;",
                     "\n    case Block::StrippedMangroveLog: return Block::MangroveLog;", "unstripped log")
    text = add_after(text, r"case Block::DarkOakLog: return Block::StrippedDarkOakLog;",
                     "\n    case Block::MangroveLog: return Block::StrippedMangroveLog;", "stripped log")
    text = sub_once(text, r"(\|\| base == Block::DarkOakLog)(;)",
                    lambda m: m.group(1) + " || base == Block::MangroveLog" + m.group(2), "isLogBlock")
    text = sub_once(text, r"(\|\| block == Block::DarkOakLeaves)(;)",
                    lambda m: m.group(1) + " || block == Block::MangroveLeaves" + m.group(2), "isLeavesBlock")
    text = sub_once(text, r"(\|\| block == Block::LilyPad \|\| block == Block::Vine \|\| block == Block::Bush)",
                    lambda m: m.group(1) + "\n        || block == Block::MangrovePropagule   // " + TAG, "isPlantBlock")
    text = sub_once(
        text, r"(\ninline float skyLightAfterBlock\()",
        lambda m: "\n// " + TAG + ": roots are see-through (their texture has holes), like glass.\n"
        "inline bool isMangroveRootsBlock(Block block) {\n"
        "    return block == Block::MangroveRoots || block == Block::MuddyMangroveRoots;\n}\n" + m.group(1),
        "isMangroveRootsBlock")
    text = sub_once(
        text, r"(\|\| \(neighbor == Block::Glass && block != Block::Glass\))",
        lambda m: m.group(1) + "\n                            || (isMangroveRootsBlock(neighbor) && block != neighbor)   // " + TAG,
        "face visibility next to roots")
    STAGED[chunk_h] = text
    print("Chunk.hpp: patched")

# the arrays of block models must count the new last block
for path in all_files({".hpp", ".h", ".cpp"}):
    content = load(path)
    match = re.search(r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)", content)
    if match and match.group(2) != "MangrovePropagule":
        last_block = "MangrovePropagule"
        if match.group(2) == "Melon":
            last_block = "Melon"
            enum_text = load(chunk_h)
            enum_body = re.search(r"enum class Block\s*(?::[^{]*)?\{(.*?)\n\};", enum_text, re.S).group(1)
            last_block = re.findall(r"\b(\w+)\b", re.sub(r"//[^\n]*", "", enum_body))[-1]
        if match.group(2) != last_block:
            STAGED[path] = content[:match.start(2)] + last_block + content[match.end(2):]
            print(f"{path.name}: BlockCount now counts up to Block::{last_block} (was {match.group(2)})")

# =================================================================== Chunk.cpp
chunk_cpp = find_one("Chunk.cpp", "TextureTile Chunk::textureForBlock")
text = load(chunk_cpp)
if TAG in text:
    print("Chunk.cpp: already patched")
else:
    mapping = """    if (block == Block::MangroveLog || block == Block::StrippedMangroveLog   // MANGROVE_WOOD
        || block == Block::MangroveRoots || block == Block::MuddyMangroveRoots) {
        const bool endGrain = face == static_cast<int>(BlockFace::Top)
            || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::MangroveLog) {
            return endGrain ? TextureTile::MangroveLogTop : TextureTile::MangroveLogSide;
        }
        if (block == Block::StrippedMangroveLog) {
            return endGrain ? TextureTile::StrippedMangroveLogTop
                            : TextureTile::StrippedMangroveLogSide;
        }
        if (block == Block::MangroveRoots) {
            return endGrain ? TextureTile::MangroveRootsTop : TextureTile::MangroveRootsSide;
        }
        return endGrain ? TextureTile::MuddyMangroveRootsTop : TextureTile::MuddyMangroveRootsSide;
    }
    if (block == Block::MangroveLeaves) return TextureTile::MangroveLeaves;
    if (block == Block::MangrovePropagule) return TextureTile::MangrovePropaguleHanging;
"""
    text = sub_once(text, r"(\n)(    if \(isStrippedLogBlock\(block\)\) \{)",
                    lambda m: m.group(1) + mapping + m.group(2), "texture mapping of the mangrove blocks")
    text = sub_once(text, r"(\|\| tile == TextureTile::BirchLeaves \|\| tile == TextureTile::CherryLeaves)(;)",
                    lambda m: m.group(1) + "\n        || tile == TextureTile::MangroveLeaves" + m.group(2), "wind on the leaves")
    text = sub_once(
        text, r"(\nChunk::Chunk\(int chunkX, int chunkZ\))",
        lambda m: "\nstatic_assert(static_cast<int>(TextureTile::MangrovePropaguleHanging)   // " + TAG + "\n"
        "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
        '              "Mangrove texture tiles exceed the block atlas");\n' + m.group(1), "static_assert")
    STAGED[chunk_cpp] = text
    print("Chunk.cpp: patched")

# =================================================================== Tools.cpp
tools = find_one("Tools.cpp", "BlockCategory blockCategory")
text = load(tools)
if TAG in text:
    print("Tools.cpp: already patched")
else:
    text = sub_once(text, r"(\|\| block == Block::BirchLeaves \|\| block == Block::CherryLeaves)(\) \{)",
                    lambda m: m.group(1) + "\n        || block == Block::MangroveLeaves || block == Block::MuddyMangroveRoots" + m.group(2),
                    "leaves/soil category")
    text = sub_once(text, r"(if \(isLogBlock\(block\) \|\| block == Block::Chest)",
                    lambda m: m.group(1) + " || block == Block::MangroveRoots", "wood category")
    text = sub_once(text, r"(\n)(    case Block::Leaves:\n    case Block::JungleLeaves:)",
                    lambda m: m.group(1) + "    case Block::MangroveRoots:   // " + TAG + "\n"
                    "    case Block::MuddyMangroveRoots: return 0.7f;\n    case Block::MangroveLeaves:\n" + m.group(2),
                    "hardness of roots and leaves")
    STAGED[tools] = text
    print("Tools.cpp: patched")

# =================================================================== Inventory.cpp
inv_cpp = find_one("Inventory.cpp", "craftItemDisplayName")
text = load(inv_cpp)
if TAG in text:
    print("Inventory.cpp: already patched")
else:
    text = sub_once(text, r"(\n[ \t]*\|\| type == Block::MudBlock)(\n)",
                    lambda m: m.group(1) + "\n        || type == Block::MangroveLog || type == Block::MangroveLeaves   // " + TAG
                    + "\n        || type == Block::MangroveRoots || type == Block::MuddyMangroveRoots" + m.group(2),
                    "isValidBlock")
    text = add_after(text, r'case Block::StrippedDarkOakLog: return "Stripped Dark Oak Log";',
                     '\n    case Block::StrippedMangroveLog: return "Stripped Mangrove Log";   // ' + TAG, "stripped name")
    text = add_after(text, r'case Block::DarkOakLeaves: return "Dark Oak Leaves";',
                     '\n    case Block::MangroveLog: return "Mangrove Log";'
                     '\n    case Block::MangroveLeaves: return "Mangrove Leaves";'
                     '\n    case Block::MangroveRoots: return "Mangrove Roots";'
                     '\n    case Block::MuddyMangroveRoots: return "Muddy Mangrove Roots";'
                     '\n    case Block::MangrovePropagule: return "Mangrove Propagule";', "block names")
    STAGED[inv_cpp] = text
    print("Inventory.cpp: patched")

# =================================================================== Crafting.cpp
craft = find_one("Crafting.cpp", "CherryLogItem")
text = load(craft)
if TAG in text:
    print("Crafting.cpp: already patched")
else:
    text = add_after(text, r"constexpr RecipeIngredient CherryLogItem\{[^}]*\};",
                     "\nconstexpr RecipeIngredient MangroveLogItem{Block::MangroveLog, CraftItem::None, 1};   // " + TAG,
                     "MangroveLogItem")
    text = sub_once(
        text,
        r'\{CraftRecipeId::MangrovePlanks, "Mangrove Planks",\s*\{Block::Air, CraftItem::WoodenPlanks, 1\}, '
        r'\{Block::Air, CraftItem::RedDye, 1\},\s*CraftItem::MangrovePlanks, ToolType::None, 1\}',
        '{CraftRecipeId::MangrovePlanks, "Mangrove Planks",   // ' + TAG + ': one log gives four planks\n'
        '     {Block::MangroveLog, CraftItem::None, 1}, {}, CraftItem::MangrovePlanks, ToolType::None, 4}',
        "mangrove planks recipe")
    text = sub_once(
        text,
        r"// Mangrove planks \(no Mangrove log in the game yet\): any planks \+ red dye\n    \{2, 1, true, true, \{Planks, DyeItemRed\}\},",
        "// Mangrove planks: one log\n    {1, 1, false, true, {MangroveLogItem}},", "mangrove planks pattern")
    STAGED[craft] = text
    print("Crafting.cpp: patched")

# =================================================================== World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = load(world)
if TAG in text:
    print("World.cpp: already patched")
else:
    if "TreeKind::SwampOak" not in text:
        fail("World.cpp has no TreeKind::SwampOak (swamp trees): the swamp expansion must be applied first")
    text = sub_once(
        text, r"(        kind = TreeKind::SwampOak;\n    \}\n)",
        lambda m: m.group(1) +
        "    // MANGROVE_WOOD: real mangrove trees, fewer than the stand-in swamp oaks (they are big).\n"
        "    if (generatorVersion >= WorldSave::MangroveWoodGeneratorVersion\n"
        "        && column.biome == BiomeType::MangroveSwamp\n"
        "        && (kind == TreeKind::SwampOak || kind == TreeKind::Oak)) {\n"
        "        kind = roll < 0.045f ? TreeKind::Mangrove : TreeKind::None;\n"
        "    }\n", "mangrove tree kind")
    builder = """            if (kind == TreeKind::Mangrove) {
                // MANGROVE_WOOD: stilt roots spread from the trunk into the mud and the water, a
                // log trunk grows out of them (some trees are tall), the crown is broad and ragged
                // and propagules hang under it.
                const bool tall = trunkRoll > 0.85f;
                const std::uint32_t rootPick = seededHash(fieldSeed(seed, LeafSalt), worldX, 9, worldZ);
                const int rootHeight = 2 + static_cast<int>((rootPick >> 20U) & 1U);   // 2..3
                const int trunkHeight = tall
                    ? 8 + static_cast<int>((rootPick >> 22U) % 4U)                      // 8..11
                    : 3 + static_cast<int>(trunkRoll * 3.0f);                           // 3..5
                const int crownY = surface + rootHeight + trunkHeight;
                if (crownY + 3 >= ChunkHeight) continue;
                const auto place = [&](int dx, int y, int dz, Block block) {
                    const int localX = worldX + dx - minX;
                    const int localZ = worldZ + dz - minZ;
                    if (!inside(localX, y, localZ)) return;
                    const Block present = chunk.get(localX, y, localZ);
                    if (present == Block::Air || isAnyWater(present)) {
                        chunk.set(localX, y, localZ, block);
                    }
                };
                constexpr int legs[8][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1},
                                            {1, 1}, {-1, 1}, {1, -1}, {-1, -1}};
                for (int dy = 1; dy <= rootHeight; ++dy) place(0, surface + dy, 0, Block::MangroveRoots);
                for (int leg = 0; leg < 8; ++leg) {
                    if (((rootPick >> static_cast<unsigned>(leg * 2)) & 3U) == 0U) continue;   // 3 of 4 legs
                    const int dx = legs[leg][0];
                    const int dz = legs[leg][1];
                    for (int dy = 1; dy <= rootHeight; ++dy) place(dx, surface + dy, dz, Block::MangroveRoots);
                    for (int dy = 1; dy < rootHeight; ++dy) place(2 * dx, surface + dy, 2 * dz, Block::MangroveRoots);
                    for (int dy = 0; dy < 4; ++dy) {   // muddy feet down to the ground, also under water
                        place(dx, surface - dy, dz, Block::MuddyMangroveRoots);
                        place(2 * dx, surface - dy, 2 * dz, Block::MuddyMangroveRoots);
                    }
                }
                for (int dy = rootHeight + 1; dy <= rootHeight + trunkHeight; ++dy) {
                    place(0, surface + dy, 0, Block::MangroveLog);
                }
                const int extra = tall ? 1 : 0;
                const int crownRadius[4] = {3 + extra, 4 + extra, 3 + extra, 2};   // dy = -1 .. +2
                for (int layer = 0; layer < 4; ++layer) {
                    const int dy = layer - 1;
                    const int radius = crownRadius[layer];
                    for (int dz = -radius; dz <= radius; ++dz) {
                        for (int dx = -radius; dx <= radius; ++dx) {
                            const int distance2 = dx * dx + dz * dz;
                            if (distance2 > radius * radius + 1) continue;
                            if (distance2 > (radius - 1) * (radius - 1) + 1
                                && (seededHash(fieldSeed(seed, LeafSalt), worldX + dx,
                                               crownY + dy, worldZ + dz) & 3U) == 0U) {
                                continue;   // ragged rim
                            }
                            place(dx, crownY + dy, dz, Block::MangroveLeaves);
                            if (layer == 0 && (seededHash(fieldSeed(seed, LeafSalt), worldX + dx,
                                                          crownY + 11, worldZ + dz) % 5U) == 0U) {
                                place(dx, crownY + dy - 1, dz, Block::MangrovePropagule);
                            }
                        }
                    }
                }
                continue;
            }

"""
    text = sub_once(text, r"(\n)(            if \(kind == TreeKind::SwampOak\) \{)",
                    lambda m: m.group(1) + builder + m.group(2), "mangrove tree builder")
    STAGED[world] = text
    print("World.cpp: patched")

# =================================================================== WorldSave
save = None
for path in all_files({".hpp", ".h", ".cpp"}):
    if re.search(r"SwampTreesGeneratorVersion\s*=\s*\d+", path.read_text(encoding="utf-8", errors="ignore")):
        save = path
        break
if save is None:
    fail("could not find SwampTreesGeneratorVersion (the swamp expansion must be applied first)")
text = load(save)
if "MangroveWoodGeneratorVersion" in text:
    print(f"{save.name}: already patched")
else:
    definitions = list(re.finditer(
        r"^([ \t]*)((?:[\w:]+[ \t]+)*?)(\w+GeneratorVersion)([ \t]*=[ \t]*)(\d+)([ \t]*;[^\n]*)$",
        text, flags=re.M))
    top = max(definitions, key=lambda m: int(m.group(5)))
    number = int(top.group(5)) + 1
    new_line = f"{top.group(1)}{top.group(2)}MangroveWoodGeneratorVersion{top.group(4)}{number}; // {TAG}"
    text = text[:top.end()] + "\n" + new_line + text[top.end():]
    current = re.search(
        r"^([ \t]*(?:[\w:]+[ \t]+)*?(?:Current|Latest|Newest)\w*[ \t]*=[ \t]*)([^;\n]+)(;)", text, flags=re.M)
    moved = False
    if current:
        rhs = current.group(2).strip()
        if rhs == top.group(3) or rhs == top.group(5) or rhs.endswith("::" + top.group(3)):
            text = text[:current.start(2)] + "MangroveWoodGeneratorVersion" + text[current.end(2):]
            moved = True
    STAGED[save] = text
    print(f"{save.name}: added MangroveWoodGeneratorVersion = {number}")
    if not moved:
        print("  WARNING: set the 'current generator version' constant to MangroveWoodGeneratorVersion by hand,")
        print("  otherwise NEW worlds will not use it.")

# =================================================================== atlas
gen = find_one("generate_atlas.py", "BLOCK_TILES")
layout = find_one("TextureAtlasLayout.hpp", "BlockRows")
gen_text = load(gen)
layout_text = load(layout)
if "mangrove_roots_side" not in gen_text:
    rows = "".join(f'\n    ("{path}", "{label}"),' for path, label in ATLAS_ENTRIES)
    gen_text = sub_once(
        gen_text, r"(^BLOCK_TILES = \(.*?)(\n\)\n)",
        lambda m: m.group(1).rstrip() + ("" if m.group(1).rstrip().endswith(",") else ",") + rows + m.group(2),
        "BLOCK_TILES", re.S | re.M)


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
    rows_needed = max(math.ceil(count / columns), int(py_match.group(1)), int(cpp_match.group(1)))
    print(f"atlas {kind}: {count} tiles, {columns} columns -> {rows_needed} rows (python {py_match.group(1)}, C++ {cpp_match.group(1)})")
    gen_text = gen_text[:py_match.start(1)] + str(rows_needed) + gen_text[py_match.end(1):]
    cpp_match = re.search(rf"constexpr int {cpp_rows} = (\d+);", layout_text)
    layout_text = layout_text[:cpp_match.start(1)] + str(rows_needed) + layout_text[cpp_match.end(1):]
if gen_text != gen.read_text(encoding="utf-8"):
    STAGED[gen] = gen_text
if layout_text != layout.read_text(encoding="utf-8"):
    STAGED[layout] = layout_text

# =================================================================== write everything
for path, new_text in STAGED.items():
    backup = path.with_name(path.name + ".before_mangrove")
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")
print("Next: regenerate the atlas, rebuild, create a NEW world:")
print("  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures")
