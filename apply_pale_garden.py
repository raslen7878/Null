#!/usr/bin/env python3
"""apply_pale_garden.py  (PALE_GARDEN)  - the Pale Garden biome

New blocks: PaleOakLog, StrippedPaleOakLog, PaleOakLeaves, PaleMossBlock, PaleMossCarpet,
PaleHangingMoss, PaleHangingMossTip, ClosedEyeblossom, OpenEyeblossom.
Everything that goes with a wood type: stripping with an axe, tool categories, names, planks from
the log (4 planks, replaces the old "planks + white dye" stand-in), wind on the leaves, atlas tiles.
New biome PaleGarden (new generator version, old worlds are not touched): a temperate, very wet,
quiet forest. Big pale oak trees (2x2 trunk, wide flat crown, pale moss hanging under it), a
ground of grass with pale moss blotches, pale moss carpet and eyeblossoms, grey grass / water,
grey fog, and the name "Pale Garden" on the F3 screen.
The pale oak leaves are NOT tinted by the biome (like Minecraft): their texture is used as it is.
Not included: the Creaking and the Creaking Heart, pale oak saplings (the game has no saplings),
the leaf item drops.

Textures needed (16x16 PNG in assets/textures/blocks), the script tells you which are missing:
  pale_oak_log.png  pale_oak_log_top.png  stripped_pale_oak_log.png  stripped_pale_oak_log_top.png
  pale_oak_leaves.png  pale_moss_block.png  pale_moss_carpet.png  pale_hanging_moss.png
  pale_hanging_moss_tip.png  closed_eyeblossom.png  open_eyeblossom.png

Works with or without apply_shapes.py (slabs / stairs / walls): when it is applied, the new block
ids are placed after the ids reserved for ShapedBlocks.hpp (1024 ids, room for 85 materials).

Usage: python3 apply_pale_garden.py [project_root]    Backups: <file>.before_pale_garden
Nothing is written unless every edit could be applied.   Undo: python3 apply_pale_garden.py --undo
"""
import math
import re
import sys
from pathlib import Path

TAG = "PALE_GARDEN"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
UNDO = "--undo" in sys.argv
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
BACKUP_SUFFIX = ".before_pale_garden"
STAGED = {}

NEW_BLOCKS = ["PaleOakLog", "StrippedPaleOakLog", "PaleOakLeaves", "PaleMossBlock",
              "PaleMossCarpet", "PaleHangingMoss", "PaleHangingMossTip", "ClosedEyeblossom",
              "OpenEyeblossom"]
NEW_TILES = ["PaleOakLogSide", "PaleOakLogTop", "StrippedPaleOakLogSide", "StrippedPaleOakLogTop",
             "PaleOakLeaves", "PaleMossBlock", "PaleMossCarpet", "PaleHangingMoss",
             "PaleHangingMossTip", "ClosedEyeblossom", "OpenEyeblossom"]
ATLAS_ENTRIES = [
    ("blocks/pale_oak_log.png", "Pale oak log side"),
    ("blocks/pale_oak_log_top.png", "Pale oak log top"),
    ("blocks/stripped_pale_oak_log.png", "Stripped pale oak log side"),
    ("blocks/stripped_pale_oak_log_top.png", "Stripped pale oak log top"),
    ("blocks/pale_oak_leaves.png", "Pale oak leaves"),
    ("blocks/pale_moss_block.png", "Pale moss block"),
    ("blocks/pale_moss_carpet.png", "Pale moss carpet"),
    ("blocks/pale_hanging_moss.png", "Pale hanging moss"),
    ("blocks/pale_hanging_moss_tip.png", "Pale hanging moss tip"),
    ("blocks/closed_eyeblossom.png", "Closed eyeblossom"),
    ("blocks/open_eyeblossom.png", "Open eyeblossom"),
]
SHAPED_GAP = 1024   # ids reserved after the last block for ShapedBlocks.hpp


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


def add_after(text, anchor_regex, new_text, label):
    return sub_once(text, "(" + anchor_regex + ")", lambda m: m.group(1) + new_text, label)


def add_before(text, anchor_regex, new_text, label):
    return sub_once(text, "(" + anchor_regex + ")", lambda m: new_text + m.group(1), label)


def append_enumerators(text, header_re, names, label, first_prefix=""):
    """Appends enumerators to a multi-line enum; copes with a trailing // comment.
    first_prefix is text put in front of the first new enumerator (a marker line)."""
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
    if first_prefix:
        lines.append(first_prefix)
    for index, name in enumerate(names):
        lines.append("    " + name + ("," if index < len(names) - 1 else ""))
    return text[:match.end()] + "\n".join(lines) + text[close:]


# ---------------------------------------------------------------------------- undo
if UNDO:
    restored = 0
    for path in ROOT.rglob("*" + BACKUP_SUFFIX):
        original = path.with_name(path.name[:-len(BACKUP_SUFFIX)])
        original.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
        path.unlink()
        restored += 1
        print("restored", original)
    print(f"{restored} file(s) restored.")
    sys.exit(0)

# =================================================================== Biome.hpp
biome_h = find_one("Biome.hpp", "enum class TreeKind")
text = load(biome_h)
if "PaleGarden" in text:
    print("Biome.hpp: already patched")
else:
    text = sub_once(text, r"(\n[ \t]*)(SnowyTundra\s*=\s*SnowyPlains)",
                    lambda m: "\n                       // " + TAG + ": appended to preserve saved biome IDs.\n"
                    "                       PaleGarden," + m.group(1) + m.group(2), "BiomeType enum")
    text = sub_once(text, r"(enum class TreeKind\s*\{[^}]*?)(\s*\};)",
                    lambda m: m.group(1) + ", PaleOak" + m.group(2), "TreeKind enum")
    text = sub_once(text, r"(bool includeWindsweptHills = false)(\);)",
                    lambda m: m.group(1) + ",\n                                bool includePaleGarden = false" + m.group(2),
                    "selectBiomeForClimate declaration")
    STAGED[biome_h] = text
    print("Biome.hpp: patched")

# =================================================================== Biome.cpp
biome_cpp = find_one("Biome.cpp", "selectBiomeForClimate")
text = load(biome_cpp)
if TAG in text:
    print("Biome.cpp: already patched")
else:
    # sanity: one profile per biome (the profile table is indexed by the enum value)
    enum_body = re.search(r"enum class BiomeType\s*\{(.*?)\};", load(biome_h), re.S).group(1)
    enum_body = re.sub(r"//[^\n]*", "", enum_body)
    biome_count = len([n for n in enum_body.split(",") if n.strip() and "=" not in n]) - 1   # minus PaleGarden
    profile_count = len(re.findall(r"^\s*\{\d", re.search(r"Profiles\[\] = \{(.*?)\n    \};", text, re.S).group(1), re.M))
    if biome_count != profile_count:
        fail(f"Biome.cpp has {profile_count} profiles but BiomeType has {biome_count} biomes: "
             "the profile table does not match the enum, fix that first")
    text = sub_once(
        text, r"\}\n    \};\n    return Profiles\[",
        "},\n"
        "        // " + TAG + ": big pale oaks with a 2x2 trunk (like the dark oak, a bit sparser).\n"
        "        {0.050f, TreeKind::PaleOak, 0.0f, TreeKind::None, 2, 1,\n"
        "            Block::PaleOakLog, Block::PaleOakLeaves}\n"
        "    };\n    return Profiles[", "profile table")
    text = sub_once(text, r"\|\| surface == Block::MudBlock;",
                    "|| surface == Block::MudBlock\n        || surface == Block::PaleMossBlock;   // " + TAG, "tree ground")
    text = sub_once(text, r"std::array<ClimateSignature, (\d+)>",
                    lambda m: f"std::array<ClimateSignature, {int(m.group(1)) + 1}>", "signature count")
    text = sub_once(
        text, r"\}\n\}\};\n\nfloat normalizedDistance",
        "},\n"
        "    // " + TAG + ": temperate and very wet, on its own patch of the regional variation.\n"
        "    {BiomeType::PaleGarden, 0.02f, 0.40f, 0.14f, 0.12f, -0.25f, 0.04f}\n"
        "}};\n\nfloat normalizedDistance", "climate signature")
    text = sub_once(text, r"(bool includeWindsweptHills)(\) \{)",
                    lambda m: m.group(1) + ",\n                                bool includePaleGarden" + m.group(2),
                    "selectBiomeForClimate definition")
    text = sub_once(
        text, r"(        if \(signature\.biome == BiomeType::WindsweptHills && !includeWindsweptHills\) continue;\n)",
        lambda m: m.group(1) + "        if (signature.biome == BiomeType::PaleGarden && !includePaleGarden) continue;   // "
        + TAG + "\n", "skip when not included")
    STAGED[biome_cpp] = text
    print("Biome.cpp: patched")

# =================================================================== Chunk.hpp
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
text = load(chunk_h)
shaped = "ShapedBlockEnd" in text
if "PaleOakLog" in text:
    print("Chunk.hpp: already patched")
else:
    if shaped:
        marker = f"    AfterShapedBlocks = ChiseledTuffBricks + 1 + {SHAPED_GAP},   // {TAG}: after the ids of ShapedBlocks.hpp"
        if not re.search(r"\bChiseledTuffBricks\b", re.search(r"enum class Block\s*(?::[^{]*)?\{(.*?)\n\};", text, re.S).group(1)):
            fail("Chunk.hpp has ShapedBlocks but no Block::ChiseledTuffBricks to count from")
        text = append_enumerators(text, r"enum class Block\s*(?::[^{]*)?\{", NEW_BLOCKS, "Chunk.hpp Block", marker)
        text = sub_once(
            text, r"inline constexpr std::size_t BlockCount = ShapedBlockEnd;",
            "inline constexpr std::size_t BlockCount = static_cast<std::size_t>(Block::OpenEyeblossom) + 1;   // " + TAG + "\n"
            "static_assert(ShapedBlockEnd <= static_cast<std::size_t>(Block::AfterShapedBlocks),\n"
            '              "ShapedFamilies grew past the ids reserved for it: raise the gap in the Block enum");',
            "BlockCount")
    else:
        text = append_enumerators(text, r"enum class Block\s*(?::[^{]*)?\{", NEW_BLOCKS, "Chunk.hpp Block")
        text = sub_once(text, r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)",
                        lambda m: m.group(1) + "OpenEyeblossom" + m.group(3), "BlockCount")
    text = append_enumerators(text, r"enum class TextureTile[^{]*\{", NEW_TILES, "Chunk.hpp TextureTile")
    text = sub_once(text, r"(\|\| block == Block::StrippedMangroveLog)(;)",
                    lambda m: m.group(1) + "\n        || block == Block::StrippedPaleOakLog" + m.group(2), "isStrippedLogBlock")
    text = add_after(text, r"case Block::StrippedMangroveLog: return Block::MangroveLog;",
                     "\n    case Block::StrippedPaleOakLog: return Block::PaleOakLog;   // " + TAG, "unstripped log")
    text = add_after(text, r"case Block::MangroveLog: return Block::StrippedMangroveLog;",
                     "\n    case Block::PaleOakLog: return Block::StrippedPaleOakLog;   // " + TAG, "stripped log")
    text = sub_once(text, r"(\|\| base == Block::MangroveLog)(;)",
                    lambda m: m.group(1) + " || base == Block::PaleOakLog" + m.group(2), "isLogBlock")
    text = sub_once(text, r"(\|\| block == Block::MangroveLeaves)(;)",
                    lambda m: m.group(1) + " || block == Block::PaleOakLeaves" + m.group(2), "isLeavesBlock")
    text = sub_once(text, r"(        \|\| block == Block::MangrovePropagule   // MANGROVE_WOOD\n)",
                    lambda m: m.group(1) + "        || block == Block::PaleHangingMoss || block == Block::PaleHangingMossTip   // " + TAG + "\n"
                    "        || block == Block::ClosedEyeblossom || block == Block::OpenEyeblossom\n", "isPlantBlock")
    text = sub_once(text, r"return block == Block::SnowLayer \|\| block == Block::LeafLitter;",
                    "return block == Block::SnowLayer || block == Block::LeafLitter\n"
                    "        || block == Block::PaleMossCarpet;   // " + TAG, "isThinGroundCover")
    # pale oak leaves are not tinted by the biome
    text, count = re.subn(r"const bool foliage = isLeavesBlock\(block\);",
                          "const bool foliage = isLeavesBlock(block) && block != Block::PaleOakLeaves;   // " + TAG + ": untinted",
                          text)
    if count != 2:
        fail(f"expected 2 leaf tint decisions in Chunk.hpp, found {count}")
    text = sub_once(text, r"const bool foliage = isLeavesBlock\(surface\.block\);",
                    "const bool foliage = isLeavesBlock(surface.block)\n"
                    "                        && surface.block != Block::PaleOakLeaves;   // " + TAG, "far leaf tint")
    STAGED[chunk_h] = text
    print("Chunk.hpp: patched" + (" (ids placed after the shaped-block range)" if shaped else ""))

# any other file that counts the blocks by the last enumerator (not the shaped-blocks variant)
if not shaped:
    for path in all_files({".hpp", ".h", ".cpp"}):
        content = load(path)
        match = re.search(r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)", content)
        if match and match.group(2) != "OpenEyeblossom" and path != chunk_h:
            STAGED[path] = content[:match.start(2)] + "OpenEyeblossom" + content[match.end(2):]
            print(f"{path.name}: BlockCount now counts up to Block::OpenEyeblossom")

# =================================================================== Chunk.cpp
chunk_cpp = find_one("Chunk.cpp", "TextureTile Chunk::textureForBlock")
text = load(chunk_cpp)
if TAG in text:
    print("Chunk.cpp: already patched")
else:
    mapping = f"""    if (block == Block::PaleOakLog || block == Block::StrippedPaleOakLog) {{   // {TAG}
        const bool endGrain = face == static_cast<int>(BlockFace::Top)
            || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::PaleOakLog) {{
            return endGrain ? TextureTile::PaleOakLogTop : TextureTile::PaleOakLogSide;
        }}
        return endGrain ? TextureTile::StrippedPaleOakLogTop : TextureTile::StrippedPaleOakLogSide;
    }}
    if (block == Block::PaleOakLeaves) return TextureTile::PaleOakLeaves;
    if (block == Block::PaleMossBlock) return TextureTile::PaleMossBlock;
    if (block == Block::PaleMossCarpet) return TextureTile::PaleMossCarpet;
    if (block == Block::PaleHangingMoss) return TextureTile::PaleHangingMoss;
    if (block == Block::PaleHangingMossTip) return TextureTile::PaleHangingMossTip;
    if (block == Block::ClosedEyeblossom) return TextureTile::ClosedEyeblossom;
    if (block == Block::OpenEyeblossom) return TextureTile::OpenEyeblossom;
"""
    text = sub_once(text, r"(\n)(    if \(isStrippedLogBlock\(block\)\) \{)",
                    lambda m: m.group(1) + mapping + m.group(2), "texture mapping of the pale blocks")
    text = sub_once(text, r"(\|\| tile == TextureTile::MangroveLeaves)(;)",
                    lambda m: m.group(1) + "\n        || tile == TextureTile::PaleOakLeaves" + m.group(2), "wind on the leaves")
    text = sub_once(
        text, r"(\nChunk::Chunk\(int chunkX, int chunkZ\))",
        lambda m: "\nstatic_assert(static_cast<int>(TextureTile::OpenEyeblossom)   // " + TAG + "\n"
        "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
        '              "Pale Garden texture tiles exceed the block atlas");\n' + m.group(1), "static_assert")
    STAGED[chunk_cpp] = text
    print("Chunk.cpp: patched")

# =================================================================== Tools.cpp
tools = find_one("Tools.cpp", "BlockCategory blockCategory")
text = load(tools)
if TAG in text:
    print("Tools.cpp: already patched")
else:
    text = sub_once(text, r"(\|\| block == Block::MangroveLeaves \|\| block == Block::MuddyMangroveRoots)(\) \{)",
                    lambda m: m.group(1) + "\n        || block == Block::PaleOakLeaves || block == Block::PaleMossBlock   // " + TAG
                    + "\n        || block == Block::PaleMossCarpet" + m.group(2), "leaves category")
    text = sub_once(text, r"(\n)(    case Block::MangroveLeaves:\n)",
                    lambda m: m.group(1) + "    case Block::PaleOakLeaves:   // " + TAG + "\n" + m.group(2), "leaf hardness")
    text = sub_once(text, r"(\n)(    case Block::MangroveRoots:   // MANGROVE_WOOD)",
                    lambda m: m.group(1) + "    case Block::PaleMossBlock:   // " + TAG + "\n"
                    "    case Block::PaleMossCarpet: return 0.1f;\n" + m.group(2), "moss hardness")
    STAGED[tools] = text
    print("Tools.cpp: patched")

# =================================================================== Inventory.cpp
inv_cpp = find_one("Inventory.cpp", "craftItemDisplayName")
text = load(inv_cpp)
if TAG in text:
    print("Inventory.cpp: already patched")
else:
    text = sub_once(text, r"(\n[ \t]*\|\| type == Block::MangroveRoots \|\| type == Block::MuddyMangroveRoots)(\n)",
                    lambda m: m.group(1) + "\n        || type == Block::PaleOakLog || type == Block::PaleOakLeaves   // " + TAG
                    + "\n        || type == Block::PaleMossBlock || type == Block::PaleMossCarpet"
                    "\n        || type == Block::ClosedEyeblossom || type == Block::OpenEyeblossom" + m.group(2),
                    "isValidBlock")
    text = add_after(text, r'case Block::StrippedMangroveLog: return "Stripped Mangrove Log";[^\n]*',
                     '\n    case Block::StrippedPaleOakLog: return "Stripped Pale Oak Log";   // ' + TAG, "stripped name")
    text = add_after(text, r'case Block::MangrovePropagule: return "Mangrove Propagule";',
                     '\n    case Block::PaleOakLog: return "Pale Oak Log";   // ' + TAG +
                     '\n    case Block::PaleOakLeaves: return "Pale Oak Leaves";'
                     '\n    case Block::PaleMossBlock: return "Pale Moss Block";'
                     '\n    case Block::PaleMossCarpet: return "Pale Moss Carpet";'
                     '\n    case Block::PaleHangingMoss: return "Pale Hanging Moss";'
                     '\n    case Block::PaleHangingMossTip: return "Pale Hanging Moss";'
                     '\n    case Block::ClosedEyeblossom: return "Closed Eyeblossom";'
                     '\n    case Block::OpenEyeblossom: return "Open Eyeblossom";', "block names")
    STAGED[inv_cpp] = text
    print("Inventory.cpp: patched")

# =================================================================== Crafting.cpp
craft = find_one("Crafting.cpp", "MangroveLogItem")
text = load(craft)
if TAG in text:
    print("Crafting.cpp: already patched")
else:
    text = add_after(text, r"constexpr RecipeIngredient MangroveLogItem\{[^}]*\};[^\n]*",
                     "\nconstexpr RecipeIngredient PaleOakLogItem{Block::PaleOakLog, CraftItem::None, 1};   // " + TAG,
                     "PaleOakLogItem")
    text = sub_once(
        text,
        r'\{CraftRecipeId::PaleOakPlanks, "Pale Oak Planks",\s*\{Block::Air, CraftItem::WoodenPlanks, 1\}, '
        r'\{Block::Air, CraftItem::WhiteDye, 1\},\s*CraftItem::PaleOakPlanks, ToolType::None, 1\}',
        '{CraftRecipeId::PaleOakPlanks, "Pale Oak Planks",   // ' + TAG + ': one log gives four planks\n'
        '     {Block::PaleOakLog, CraftItem::None, 1}, {}, CraftItem::PaleOakPlanks, ToolType::None, 4}',
        "pale oak planks recipe")
    text = sub_once(
        text,
        r"// Pale Oak planks \(no Pale Oak log in the game yet\): any planks \+ white dye\n    "
        r"\{2, 1, true, true, \{Planks, DyeItemWhite\}\},",
        "// Pale Oak planks: one log\n    {1, 1, false, true, {PaleOakLogItem}},", "pale oak planks pattern")
    STAGED[craft] = text
    print("Crafting.cpp: patched")

# =================================================================== World.cpp
world = find_one("World.cpp", "Column sampleColumn(")
text = load(world)
if TAG in text:
    print("World.cpp: already patched")
else:
    # 1. the biome may be chosen (new generator version only)
    text = sub_once(
        text, r"(generatorVersion >= WorldSave::JaggedPeaksGeneratorVersion,\n"
              r"            generatorVersion >= WorldSave::WindsweptHillsGeneratorVersion)(\);)",
        lambda m: m.group(1) + ",\n            generatorVersion >= WorldSave::PaleGardenGeneratorVersion" + m.group(2),
        "biome selection call")
    # 2. the ground: grass with blotches of pale moss
    text = sub_once(
        text, r"(\n    \} else if \(column\.biome == BiomeType::Desert\) \{\n        column\.top = outcrop > 1\.5f)",
        lambda m: "\n    } else if (column.biome == BiomeType::PaleGarden\n"
        "               && generatorVersion >= WorldSave::PaleGardenGeneratorVersion) {\n"
        "        // " + TAG + ": grass with blotches of pale moss\n"
        "        const float patch = perlin2(fieldSeed(seed, 290), x / 9.0f, z / 9.0f);\n"
        "        column.top = patch > 0.12f ? Block::PaleMossBlock : Block::Grass;" + m.group(1),
        "pale garden ground")
    text = sub_once(text, r"(        \|\| top == Block::CoarseDirt\n)(        \|\| top == Block::Mycelium;)",
                    lambda m: m.group(1) + "        || top == Block::PaleMossBlock   // " + TAG + "\n" + m.group(2),
                    "isEarthSurface")
    text = sub_once(text, r"(            \|\| column\.top == Block::CoarseDirt\n)(            \|\| \(column\.top == Block::Snow)",
                    lambda m: m.group(1) + "            || column.top == Block::PaleMossBlock   // " + TAG + "\n" + m.group(2),
                    "soft ground near the sea")
    # 3. the tree
    builder = """            if (kind == TreeKind::PaleOak) {
                // PALE_GARDEN: a dark-oak shaped tree (2x2 trunk, wide flat crown with holes), pale
                // and ragged; pale moss hangs under the crown.
                const int trunkHeight = 5 + static_cast<int>(trunkRoll * 3.0f);   // 5..7
                const int crownY = surface + trunkHeight;
                if (crownY + 3 >= ChunkHeight) continue;
                for (int dy = -1; dy <= 3; ++dy) {
                    const int radius = dy == 3 ? 2 : (dy == -1 ? 2 : 3);
                    for (int dz = -radius; dz <= radius + 1; ++dz) {
                        for (int dx = -radius; dx <= radius + 1; ++dx) {
                            const int reachX = dx < 1 ? -dx : dx - 1;
                            const int reachZ = dz < 1 ? -dz : dz - 1;
                            if (reachX == radius && reachZ == radius) continue;
                            if (dy <= 1 && reachX + reachZ >= radius + 2
                                && (seededHash(fieldSeed(seed, LeafSalt), worldX + dx,
                                               crownY + dy, worldZ + dz) & 1U) != 0U) continue;
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (inside(localX, crownY + dy, localZ)
                                && chunk.get(localX, crownY + dy, localZ) == Block::Air) {
                                chunk.set(localX, crownY + dy, localZ, leavesBlock);
                            }
                        }
                    }
                }
                // Pale hanging moss: a strand of 1..3 under some leaves of the lowest layer.
                for (int dz = -2; dz <= 3; ++dz) {
                    for (int dx = -2; dx <= 3; ++dx) {
                        const std::uint32_t hang = seededHash(fieldSeed(seed, LeafSalt), worldX + dx,
                                                              crownY + 40, worldZ + dz);
                        if ((hang & 3U) != 0U) continue;   // 1 of 4
                        const int length = 1 + static_cast<int>((hang >> 4U) % 3U);
                        for (int step = 1; step <= length; ++step) {
                            const int y = crownY - 1 - step;
                            const int localX = worldX + dx - minX;
                            const int localZ = worldZ + dz - minZ;
                            if (!inside(localX, y, localZ) || !inside(localX, y + 1, localZ)) break;
                            const Block above = chunk.get(localX, y + 1, localZ);
                            if (step == 1 && above != leavesBlock) break;
                            if (chunk.get(localX, y, localZ) != Block::Air) break;
                            chunk.set(localX, y, localZ,
                                      step == length ? Block::PaleHangingMossTip : Block::PaleHangingMoss);
                        }
                    }
                }
                for (int dy = 1; dy <= trunkHeight; ++dy) {
                    for (int ox = 0; ox <= 1; ++ox) for (int oz = 0; oz <= 1; ++oz) {
                        const int localX = worldX + ox - minX;
                        const int localZ = worldZ + oz - minZ;
                        if (inside(localX, surface + dy, localZ)) {
                            chunk.set(localX, surface + dy, localZ, logBlock);
                        }
                    }
                }
                continue;
            }

"""
    text = sub_once(text, r"(\n)(            if \(kind == TreeKind::DarkOak\) \{)",
                    lambda m: m.group(1) + builder + m.group(2), "pale oak tree builder")
    # 4. ground cover: moss carpet and eyeblossoms
    cover = """// PALE_GARDEN: pale moss carpet on the ground (a lot on the moss, a little on the grass) and a few
// closed or open eyeblossoms. Only depends on the column, so chunk borders agree.
void placePaleGarden(Chunk& chunk, std::uint64_t seed, const ColumnGrid& grid) {
    constexpr std::uint64_t PaleCarpetSalt = 301;
    constexpr std::uint64_t PaleFlowerSalt = 302;
    for (int localZ = 0; localZ < ChunkSize; ++localZ) {
        for (int localX = 0; localX < ChunkSize; ++localX) {
            const Column& column = grid.at(localX, localZ);
            if (column.biome != BiomeType::PaleGarden) continue;
            if (column.top != Block::PaleMossBlock && column.top != Block::Grass) continue;
            const int y = column.height + 1;
            if (y + 1 >= ChunkHeight || chunk.get(localX, y, localZ) != Block::Air) continue;
            const int worldX = chunk.x * ChunkSize + localX;
            const int worldZ = chunk.z * ChunkSize + localZ;
            if (std::abs(worldX - SpawnX) <= 3 && std::abs(worldZ - SpawnZ) <= 3) continue;
            if (nearSinkhole(seed, worldX, worldZ, 1.0f)) continue;
            const bool moss = column.top == Block::PaleMossBlock;
            if (coordinateRandom(seed, worldX, worldZ, PaleCarpetSalt) < (moss ? 0.55f : 0.10f)) {
                chunk.set(localX, y, localZ, Block::PaleMossCarpet);
                continue;
            }
            const float flower = coordinateRandom(seed, worldX, worldZ, PaleFlowerSalt);
            if (flower < 0.010f) {
                chunk.set(localX, y, localZ,
                          flower < 0.005f ? Block::ClosedEyeblossom : Block::OpenEyeblossom);
            }
        }
    }
}

"""
    text = sub_once(text, r"(\n)(// Low bushes and leaf litter in regular forests\.)",
                    lambda m: m.group(1) + cover + m.group(2), "pale garden ground cover")
    text = sub_once(
        text, r"(    \{ profile::Timer timer\(profile::Bushes\); placeBushes\(chunk, seed, grid\); \}\n)",
        lambda m: m.group(1) + "    if (generatorVersion >= WorldSave::PaleGardenGeneratorVersion) {   // " + TAG + "\n"
        "        placePaleGarden(chunk, seed, grid);\n    }\n", "ground cover call")
    # 5. colours: grey grass, grey foliage, a grey-blue water, a few short grass tufts
    text = sub_once(text, r"(Rgb biomeWaterTint\(BiomeType biome\) \{\n    switch \(biome\) \{\n)",
                    lambda m: m.group(1) + "    case BiomeType::PaleGarden: return {1.87f, 1.15f, 0.69f};   // " + TAG + " #76889D\n",
                    "water tint")
    text = sub_once(text, r"(Rgb biomeGrassTint\(BiomeType biome\) \{\n    switch \(biome\) \{\n)",
                    lambda m: m.group(1) + "    case BiomeType::PaleGarden: return {0.47f, 0.51f, 0.45f};   // " + TAG + " #778272\n",
                    "grass tint")
    text = sub_once(text, r"(Rgb biomeFoliageTint\(BiomeType biome\) \{\n    switch \(biome\) \{\n)",
                    lambda m: m.group(1) + "    case BiomeType::PaleGarden: return {0.53f, 0.55f, 0.46f};   // " + TAG + " #878D76\n",
                    "foliage tint")
    text = sub_once(text, r"(PlantDensity plantDensity\(BiomeType biome\) \{\n    switch \(biome\) \{\n)",
                    lambda m: m.group(1) + "    case BiomeType::PaleGarden: return {0.06f, 0.0f, 0.0f, 0.0f};   // " + TAG + "\n",
                    "plant density")
    STAGED[world] = text
    print("World.cpp: patched")

# =================================================================== main.cpp (F3 name, fog, teleport key)
main_cpp = find_one("main.cpp", "BiomeType::DarkForest")
text = load(main_cpp)
if "BiomeType::PaleGarden" in text:
    print("main.cpp: name and fog already patched")
else:
    text = sub_once(text, r'(                case BiomeType::DarkForest: return \{\{0\.88f, 0\.94f, 0\.87f\}, \{0\.06f, 0\.20f, 0\.48f\}\};\n)',
                    lambda m: m.group(1) + "                case BiomeType::PaleGarden: return {{0.80f, 0.83f, 0.84f}, {0.27f, 0.34f, 0.45f}};   // "
                    + TAG + ": grey fog\n", "fog colour")
    text = sub_once(text, r'(                    case BiomeType::DarkForest: biomeName = "Dark Forest"; break;\n)',
                    lambda m: m.group(1) + '                    case BiomeType::PaleGarden: biomeName = "Pale Garden"; break;   // '
                    + TAG + "\n", "biome name")
    print("main.cpp: name and fog patched")
if "PALE_GARDEN_TELEPORT" in text:
    print("main.cpp: teleport key already patched")
else:
    # the same helper as the Mangrove Swamp key (Y): nearest Pale Garden, press again for the next
    text = sub_once(text, r"(    std::vector<std::pair<int, int>> mangroveVisited;[^\n]*\n)",
                    lambda m: m.group(1) + "    bool paleGardenKeyWasDown = false;   // PALE_GARDEN_TELEPORT\n"
                    "    std::vector<std::pair<int, int>> paleGardenVisited;   // pale gardens already visited by the key\n",
                    "teleport key state")
    text = sub_once(
        text, r"(        mangroveKeyWasDown = mangroveKeyDown;\n)",
        lambda m: m.group(1) +
        "        // PALE_GARDEN_TELEPORT: [ = the nearest Pale Garden, press again for the next one.\n"
        "        constexpr int PaleGardenTeleportKey = GLFW_KEY_LEFT_BRACKET;\n"
        "        const bool paleGardenKeyDown = glfwGetKey(window, PaleGardenTeleportKey) == GLFW_PRESS;\n"
        "        if (paleGardenKeyDown && !paleGardenKeyWasDown\n"
        "            && !inventoryOpen && !craftingOpen && sleepTimer < 0.0f) {\n"
        "            clearBiomePreview();\n"
        "            bool found = teleportToNearestBiome(BiomeType::PaleGarden, 300, 6144, paleGardenVisited);\n"
        "            if (!found && !paleGardenVisited.empty()) {   // all of them visited: start again\n"
        "                paleGardenVisited.clear();\n"
        "                found = teleportToNearestBiome(BiomeType::PaleGarden, 300, 6144, paleGardenVisited);\n"
        "            }\n"
        "            if (found) {\n"
        '                std::cout << "Teleported to a Pale Garden\\n";\n'
        "            } else {\n"
        '                std::cerr << "Could not find another Pale Garden within 6144 blocks\\n";\n'
        "            }\n"
        "        }\n"
        "        paleGardenKeyWasDown = paleGardenKeyDown;\n", "teleport key handler")
    print("main.cpp: teleport key ([) added")
STAGED[main_cpp] = text

# =================================================================== WorldSave: generator version
save = None
for path in all_files({".hpp", ".h", ".cpp"}):
    if re.search(r"MangroveSwampFeatureGeneratorVersion\s*=\s*\d+", path.read_text(encoding="utf-8", errors="ignore")):
        save = path
        break
if save is None:
    fail("could not find MangroveSwampFeatureGeneratorVersion (the mangrove swamp must be applied first)")
text = load(save)
if "PaleGardenGeneratorVersion" in text:
    print(f"{save.name}: already patched")
else:
    definitions = list(re.finditer(
        r"^([ \t]*)((?:[\w:]+[ \t]+)*?)(\w+GeneratorVersion)([ \t]*=[ \t]*)(\d+)([ \t]*;[^\n]*)$", text, flags=re.M))
    top = max(definitions, key=lambda m: int(m.group(5)))
    number = int(top.group(5)) + 1
    new_line = f"{top.group(1)}{top.group(2)}PaleGardenGeneratorVersion{top.group(4)}{number}; // {TAG}"
    text = text[:top.end()] + "\n" + new_line + text[top.end():]
    current = re.search(r"^([ \t]*(?:[\w:]+[ \t]+)*?GeneratorVersion[ \t]*=[ \t]*)(\w+)(;)", text, flags=re.M)
    if current is None:
        fail("could not find the 'GeneratorVersion = ...;' constant (the one new worlds use)")
    text = text[:current.start(2)] + "PaleGardenGeneratorVersion" + text[current.end(2):]
    STAGED[save] = text
    print(f"{save.name}: added PaleGardenGeneratorVersion = {number} (new worlds use it)")

# =================================================================== atlas
gen = find_one("generate_atlas.py", "BLOCK_TILES")
layout = find_one("TextureAtlasLayout.hpp", "BlockRows")
gen_text = load(gen)
layout_text = load(layout)
if "pale_oak_log.png" not in gen_text:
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
    chunk_text = load(chunk_h)
    body = re.search(r"enum class TextureTile[^{]*\{(.*?)\n\};", chunk_text, re.S).group(1)
    body = re.sub(r"//[^\n]*", "", re.sub(r"#[^\n]*", "", body))
    names = [n.strip().split("=")[0].strip() for n in body.split(",") if n.strip()]
    return names.index(name), len(names)


for kind, tiles, py_rows, py_cols, cpp_rows in (("block", "BLOCK_TILES", "BLOCK_ROWS", "BLOCK_COLUMNS", "BlockRows"),
                                                ("ui", "UI_TILES", "UI_ROWS", "UI_COLUMNS", "UiRows")):
    count = tile_count(tiles)
    columns = int(re.search(rf"^{py_cols} = (\d+)", gen_text, re.M).group(1))
    py_match = re.search(rf"^{py_rows} = (\d+)", gen_text, re.M)
    cpp_match = re.search(rf"constexpr int {cpp_rows} = (\d+);", layout_text)
    if py_match is None or cpp_match is None:
        fail(f"{kind} rows constants not found")
    needed = count
    if kind == "block":
        last_index, enum_total = enum_tile_index("OpenEyeblossom")
        first_index, _ = enum_tile_index("PaleOakLogSide")
        needed = max(count, last_index + 1)
        print(f"atlas block: {count} entries in BLOCK_TILES, {enum_total} tiles in TextureTile "
              f"(the pale tiles are tiles {first_index}..{last_index})")
        if count != last_index + 1:
            print("  WARNING: BLOCK_TILES and TextureTile do not have the same length. A tile is the picture "
                  "at the SAME position in BLOCK_TILES, so the pale tiles would show wrong pictures. "
                  "Send this line to Claude.")
    rows_needed = max(math.ceil(needed / columns), int(py_match.group(1)), int(cpp_match.group(1)))
    print(f"atlas {kind}: {columns} columns -> {rows_needed} rows (python {py_match.group(1)}, C++ {cpp_match.group(1)})")
    gen_text = gen_text[:py_match.start(1)] + str(rows_needed) + gen_text[py_match.end(1):]
    cpp_match = re.search(rf"constexpr int {cpp_rows} = (\d+);", layout_text)
    layout_text = layout_text[:cpp_match.start(1)] + str(rows_needed) + layout_text[cpp_match.end(1):]
if gen_text != gen.read_text(encoding="utf-8"):
    STAGED[gen] = gen_text
if layout_text != layout.read_text(encoding="utf-8"):
    STAGED[layout] = layout_text

# =================================================================== write everything
for path, new_text in STAGED.items():
    backup = path.with_name(path.name + BACKUP_SUFFIX)
    if not backup.exists():
        backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(new_text, encoding="utf-8")
print(f"\n{len(STAGED)} file(s) written.")

missing = [Path(p).name for p, _ in ATLAS_ENTRIES
           if not any((ROOT / "assets" / "textures" / "blocks" / Path(p).name).exists() for _ in [0])]
if missing:
    print("\nTEXTURES STILL MISSING in assets/textures/blocks (put them there before the next step):")
    for name in missing:
        print("  ", name)
print("\nNext: regenerate the atlas, rebuild, create a NEW world:")
print("  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures")
print("Find the biome in the F3 screen (\"Pale Garden\"); it is a rare, very wet, temperate forest.")
