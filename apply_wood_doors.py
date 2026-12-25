#!/usr/bin/env python3
"""WOOD_DOORS: planks, doors and trapdoors for every wood type.

Run from the project root (the folder that contains src/), or pass the root as argument:
    python3 apply_wood_doors.py [root] [--force]

* Oak keeps its block ids. The other woods are appended after Block::IronChain, so saved
  worlds keep working. The old helper names (isOakDoorBlock, oakDoorFacing, ...) are widened
  to cover every wood, so files that were not touched (World.cpp, SoundManager.cpp, ...) keep
  working for all woods.
* Everything is patched in memory first; if one anchor is missing nothing is written.
* Backups: <file>.before_wood_doors
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "WOOD_DOORS"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
FORCE = "--force" in sys.argv
root = Path(args[0]) if args else Path(".")
src = root / "src"

# (PascalCase, file name part, display name). The order is the "wood type" number 1..12
# (0 is oak). Do not reorder: the block / item / tile ids follow this order.
WOODS = [
    ("Spruce", "spruce", "Spruce"),
    ("Birch", "birch", "Birch"),
    ("Jungle", "jungle", "Jungle"),
    ("Acacia", "acacia", "Acacia"),
    ("DarkOak", "dark_oak", "Dark Oak"),
    ("Mangrove", "mangrove", "Mangrove"),
    ("Cherry", "cherry", "Cherry"),
    ("PaleOak", "pale_oak", "Pale Oak"),
    ("Bamboo", "bamboo", "Bamboo"),
    ("Crimson", "crimson", "Crimson"),
    ("Warped", "warped", "Warped"),
    ("Poplar", "poplar", "Poplar"),
]
# Planks that do not exist yet (Birch / Jungle / Acacia / Dark Oak planks already do).
NEW_PLANKS = [w for w in WOODS if w[0] in
              ("Spruce", "Mangrove", "Cherry", "PaleOak", "Bamboo", "Crimson", "Warped", "Poplar")]
# How the new planks are crafted. "log": 1 log -> 4 planks. "dye": 1 planks (any) + 1 dye -> 1
# planks. The dye recipes are a stop-gap for the woods that have no log block in the game yet.
PLANKS_SOURCE = {
    "Spruce": ("log", "SpruceLog"),
    "Cherry": ("log", "CherryLog"),
    "Mangrove": ("dye", "Red"),
    "PaleOak": ("dye", "White"),
    "Bamboo": ("dye", "Yellow"),
    "Crimson": ("dye", "Magenta"),
    "Warped": ("dye", "Cyan"),
    "Poplar": ("dye", "Lime"),
}


# ------------------------------------------------------------------ plumbing
files = {}


def get(name, optional=False):
    if name in files:
        return files[name]
    path = src / name
    if not path.exists():
        if optional:
            return None
        sys.exit(f"missing {path}")
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        sys.exit(f"{name}: already patched ({MARK})")
    files[name] = text
    return text


def put(name, text):
    files[name] = text


failures = []


def fail(name, label, detail):
    failures.append(f"[{name}] {label}: {detail}")


def rep(name, old, new, label=None):
    text = get(name)
    n = text.count(old)
    if n != 1:
        fail(name, label or repr(old[:60]), f"anchor found {n} times (expected 1)")
        return
    put(name, text.replace(old, new))


def enum_span(text, header):
    """(start, end) of the enumerator list of the enum whose header matches the regex."""
    m = re.search(header, text)
    if not m:
        return None
    end = text.find("\n};", m.end())
    return (m.end(), end) if end >= 0 else None


def append_enumerators(name, header, items, label):
    """Adds `items` after the last enumerator, whatever that is in your current file."""
    text = get(name)
    span = enum_span(text, header)
    if span is None:
        fail(name, label, "enum not found")
        return
    body = text[:span[1]].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n" + items + text[span[1]:])


def count_enumerators(text, header):
    span = enum_span(text, header)
    if span is None:
        return 0
    body = re.sub(r"//[^\n]*", "", text[span[0]:span[1]])
    return len([x for x in body.split(",") if x.strip()])


def append_table(name, header, entries, label):
    """Adds entries at the end of a constexpr std::array<...>{{ ... }}; table."""
    text = get(name)
    m = re.search(header, text)
    end = text.find("\n}};", m.end()) if m else -1
    if end < 0:
        fail(name, label, "table not found")
        return
    body = text[:end].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n    // WOOD_DOORS\n" + entries + text[end:])


def join_lines(items, per=4, indent="    "):
    return ",\n".join(indent + ", ".join(items[i:i + per]) for i in range(0, len(items), per))


# ------------------------------------------------------------------ preflight
warnings = []
for fname in ("WorldSave.cpp", "InventorySave.cpp"):
    p = src / fname
    if p.exists():
        for no, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            if re.search(r"uint8_t|unsigned char", line) and re.search(r"[Bb]lock", line):
                warnings.append(f"{fname}:{no}: {line.strip()}")
if warnings and not FORCE:
    print("The block count goes above 255 with this patch (about 540 ids). These lines look like")
    print("block ids might be stored in 8 bits - check them, then run again with --force:\n")
    print("\n".join(warnings))
    sys.exit(1)

# ================================================================== Chunk.hpp
DOOR_MACRO = r"""    #define WOOD_DOOR_STATES(name) \
        name##DoorBottomNorthClosed, name##DoorBottomEastClosed, \
        name##DoorBottomSouthClosed, name##DoorBottomWestClosed, \
        name##DoorBottomNorthOpen, name##DoorBottomEastOpen, \
        name##DoorBottomSouthOpen, name##DoorBottomWestOpen, \
        name##DoorTopNorthClosed, name##DoorTopEastClosed, \
        name##DoorTopSouthClosed, name##DoorTopWestClosed, \
        name##DoorTopNorthOpen, name##DoorTopEastOpen, \
        name##DoorTopSouthOpen, name##DoorTopWestOpen,
    #define WOOD_TRAPDOOR_STATES(name) \
        name##TrapdoorNorthClosed, name##TrapdoorEastClosed, \
        name##TrapdoorSouthClosed, name##TrapdoorWestClosed, \
        name##TrapdoorNorthOpen, name##TrapdoorEastOpen, \
        name##TrapdoorSouthOpen, name##TrapdoorWestOpen,
"""
block_items = (
    "    // WOOD_DOORS: appended after the last block so saved block ids stay valid.\n"
    + join_lines([f"{p}Planks" for p, _, _ in NEW_PLANKS]) + ",\n"
    + DOOR_MACRO
    + "".join(f"    WOOD_DOOR_STATES({p})\n" for p, _, _ in WOODS)
    + "".join(f"    WOOD_TRAPDOOR_STATES({p})\n" for p, _, _ in WOODS)
    + "    #undef WOOD_DOOR_STATES\n    #undef WOOD_TRAPDOOR_STATES\n"
)
append_enumerators("Chunk.hpp", r"enum class Block : std::uint16_t \{", block_items, "Block enum")
_t = get("Chunk.hpp")
_m = re.search(r"inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::(\w+)\) \+ 1;", _t)
if _m:
    put("Chunk.hpp", _t[:_m.start(1)] + "PoplarTrapdoorWestOpen" + _t[_m.end(1):])
else:
    fail("Chunk.hpp", "BlockCount", "definition not found")

tile_items = (
    "    // WOOD_DOORS: planks of the new woods, then door top / door bottom / trapdoor per wood.\n"
    "    // The order is the one patchBlockAtlas (TextureAtlas.cpp) loads the files in.\n"
    + join_lines([f"{p}Planks" for p, _, _ in NEW_PLANKS]) + ",\n"
    + ",\n".join(f"    {p}DoorTop, {p}DoorBottom, {p}Trapdoor" for p, _, _ in WOODS)
)
append_enumerators("Chunk.hpp", r"enum class TextureTile : int \{", tile_items, "TextureTile enum")

HELPERS = r"""// WOOD_DOORS: every wood has its own door (16 states) and trapdoor (8 states). Oak keeps the
// original block ids; the other woods follow after IronChain in the order below.
//   wood type: 0 Oak, 1 Spruce, 2 Birch, 3 Jungle, 4 Acacia, 5 Dark Oak, 6 Mangrove,
//              7 Cherry, 8 Pale Oak, 9 Bamboo, 10 Crimson, 11 Warped, 12 Poplar
// The helpers keep their old "Oak" names and now answer for every wood, so code that only
// asks "is this a door?" works for all of them.
inline constexpr int WoodTypeCount = 13;
inline constexpr int DoorStateCount = 16;
inline constexpr int TrapdoorStateCount = 8;

inline bool isOakDoorBlock(Block block) {
    return (block >= Block::OakDoorBottomNorthClosed
            && block <= Block::OakDoorTopWestOpen)
        || (block >= Block::SpruceDoorBottomNorthClosed
            && block <= Block::PoplarDoorTopWestOpen);
}

// 0..15 inside the group of one wood: bit 3 = top half, bit 2 = open, bits 0-1 = facing.
inline int woodDoorState(Block block) {
    const int id = static_cast<int>(block);
    if (block >= Block::SpruceDoorBottomNorthClosed) {
        return (id - static_cast<int>(Block::SpruceDoorBottomNorthClosed)) % DoorStateCount;
    }
    return id - static_cast<int>(Block::OakDoorBottomNorthClosed);
}

inline int woodDoorType(Block block) {
    if (block >= Block::SpruceDoorBottomNorthClosed) {
        return 1 + (static_cast<int>(block)
                    - static_cast<int>(Block::SpruceDoorBottomNorthClosed)) / DoorStateCount;
    }
    return 0;
}

inline bool isOakDoorTop(Block block) {
    return isOakDoorBlock(block) && woodDoorState(block) >= 8;
}

inline bool isOakDoorOpen(Block block) {
    return isOakDoorBlock(block) && woodDoorState(block) % 8 >= 4;
}

inline int oakDoorFacing(Block block) {
    return isOakDoorBlock(block) ? woodDoorState(block) % 4 : 0;
}

inline Block makeWoodDoorBlock(int woodType, bool top, int facing, bool open) {
    const int state = (top ? 8 : 0) + (open ? 4 : 0) + ((facing % 4 + 4) % 4);
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return static_cast<Block>(static_cast<int>(Block::OakDoorBottomNorthClosed) + state);
    }
    return static_cast<Block>(static_cast<int>(Block::SpruceDoorBottomNorthClosed)
                              + (woodType - 1) * DoorStateCount + state);
}

inline Block makeOakDoorBlock(bool top, int facing, bool open) {
    return makeWoodDoorBlock(0, top, facing, open);
}

inline bool isOakTrapdoorBlock(Block block) {
    return (block >= Block::OakTrapdoorNorthClosed
            && block <= Block::OakTrapdoorWestOpen)
        || (block >= Block::SpruceTrapdoorNorthClosed
            && block <= Block::PoplarTrapdoorWestOpen);
}

// 0..7: bit 2 = open, bits 0-1 = facing.
inline int woodTrapdoorState(Block block) {
    const int id = static_cast<int>(block);
    if (block >= Block::SpruceTrapdoorNorthClosed) {
        return (id - static_cast<int>(Block::SpruceTrapdoorNorthClosed)) % TrapdoorStateCount;
    }
    return id - static_cast<int>(Block::OakTrapdoorNorthClosed);
}

inline int woodTrapdoorType(Block block) {
    if (block >= Block::SpruceTrapdoorNorthClosed) {
        return 1 + (static_cast<int>(block)
                    - static_cast<int>(Block::SpruceTrapdoorNorthClosed)) / TrapdoorStateCount;
    }
    return 0;
}

inline bool isOakTrapdoorOpen(Block block) {
    return isOakTrapdoorBlock(block) && woodTrapdoorState(block) >= 4;
}

inline int oakTrapdoorFacing(Block block) {
    return isOakTrapdoorBlock(block) ? woodTrapdoorState(block) % 4 : 0;
}

inline Block makeWoodTrapdoorBlock(int woodType, int facing, bool open) {
    const int state = (open ? 4 : 0) + ((facing % 4 + 4) % 4);
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return static_cast<Block>(static_cast<int>(Block::OakTrapdoorNorthClosed) + state);
    }
    return static_cast<Block>(static_cast<int>(Block::SpruceTrapdoorNorthClosed)
                              + (woodType - 1) * TrapdoorStateCount + state);
}

inline Block makeOakTrapdoorBlock(int facing, bool open) {
    return makeWoodTrapdoorBlock(0, facing, open);
}

// The trapdoor that is kept in the inventory (north, closed) for every wood.
inline bool isTrapdoorItemBlock(Block block) {
    return isOakTrapdoorBlock(block) && woodTrapdoorState(block) == 0;
}

// Planks blocks of the new woods (Birch / Dark Oak planks have their own older ids).
inline bool isExtraPlanksBlock(Block block) {
    return block >= Block::SprucePlanks && block <= Block::PoplarPlanks;
}

inline TextureTile woodDoorTile(int woodType, bool top) {
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return top ? TextureTile::OakDoorTop : TextureTile::OakDoorBottom;
    }
    return static_cast<TextureTile>(static_cast<int>(TextureTile::SpruceDoorTop)
                                    + (woodType - 1) * 3 + (top ? 0 : 1));
}

inline TextureTile woodTrapdoorTile(int woodType) {
    if (woodType <= 0 || woodType >= WoodTypeCount) return TextureTile::OakTrapdoor;
    return static_cast<TextureTile>(static_cast<int>(TextureTile::SpruceDoorTop)
                                    + (woodType - 1) * 3 + 2);
}

"""
text = get("Chunk.hpp")
start = text.find("inline bool isOakDoorBlock(Block block) {")
make_at = text.find("inline Block makeOakTrapdoorBlock(int facing, bool open) {")
end = text.find("\n}\n", make_at) + 3 if make_at >= 0 else -1
if start < 0 or end < 3 or end < start or text.count("inline bool isOakDoorBlock(Block block) {") != 1:
    fail("Chunk.hpp", "oak door helper block", "isOakDoorBlock ... makeOakTrapdoorBlock not found as expected")
else:
    put("Chunk.hpp", text[:start] + HELPERS + text[end:].lstrip("\n"))

# Block ids go above 255: the two lookups by `unsigned char` would wrap around.
rep("Chunk.hpp", "static_cast<unsigned char>(column[layers]))]) {",
    "static_cast<std::uint16_t>(column[layers]))]) {   // WOOD_DOORS: ids above 255",
    "hidesFaces 1")
rep("Chunk.hpp", "static_cast<unsigned char>(shared))]) {",
    "static_cast<std::uint16_t>(shared))]) {   // WOOD_DOORS: ids above 255",
    "hidesFaces 2")

# ================================================================== Chunk.cpp
rep("Chunk.cpp",
    "    if (block == Block::DarkOakPlanks) return TextureTile::DarkOakPlanks;\n",
    "    if (block == Block::DarkOakPlanks) return TextureTile::DarkOakPlanks;\n"
    "    if (isExtraPlanksBlock(block)) {   // WOOD_DOORS\n"
    "        return static_cast<TextureTile>(static_cast<int>(TextureTile::SprucePlanks)\n"
    "            + static_cast<int>(block) - static_cast<int>(Block::SprucePlanks));\n"
    "    }\n",
    "planks textures")
rep("Chunk.cpp",
    "    if (isOakDoorBlock(block)) {\n"
    "        return isOakDoorTop(block) ? TextureTile::OakDoorTop : TextureTile::OakDoorBottom;\n"
    "    }\n"
    "    if (isOakTrapdoorBlock(block)) return TextureTile::OakTrapdoor;\n",
    "    if (isOakDoorBlock(block)) {   // WOOD_DOORS\n"
    "        return woodDoorTile(woodDoorType(block), isOakDoorTop(block));\n"
    "    }\n"
    "    if (isOakTrapdoorBlock(block)) return woodTrapdoorTile(woodTrapdoorType(block));\n",
    "door textures")

# ============================================================ TextureAtlasLayout.hpp

# ================================================================ TextureAtlas.hpp
ui_items = (
    "    // WOOD_DOORS: planks icons of the new woods, then one door icon per wood (1..12).\n"
    + join_lines([f"{p}Planks" for p, _, _ in NEW_PLANKS]) + ",\n"
    + join_lines([f"{p}Door" for p, _, _ in WOODS]) + ",\n"
)
append_enumerators("TextureAtlas.hpp", r"enum class UiTextureTile : int \{", ui_items, "UiTextureTile enum")

# ================================================================ TextureAtlas.cpp
rep("TextureAtlas.cpp",
    '              "Dyed wool item texture tile exceeds the UI atlas");\n',
    '              "Dyed wool item texture tile exceeds the UI atlas");\n'
    "static_assert(static_cast<int>(UiTextureTile::PoplarDoor)   // WOOD_DOORS\n"
    "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
    '              "Wood door item texture tiles exceed the UI atlas");\n'
    "static_assert(static_cast<int>(TextureTile::PoplarTrapdoor)   // WOOD_DOORS\n"
    "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
    '              "Wood door block textures exceed the block atlas");\n',
    "ui static_assert")

block_names = (
    [f"{f}_planks.png" for _, f, _ in NEW_PLANKS]
    + [name for _, f, _ in WOODS
       for name in (f"{f}_door_top.png", f"{f}_door_bottom.png", f"{f}_trapdoor.png")]
)
block_list = ",\n        ".join(", ".join(f'"{n}"' for n in block_names[i:i + 3])
                              for i in range(0, len(block_names), 3))
rep("TextureAtlas.cpp",
    "    return true;\n}\n\nbool patchUiAtlas(",
    "    // WOOD_DOORS: planks of the new woods, then door top / door bottom / trapdoor per wood\n"
    "    // (the order of TextureTile::SprucePlanks ...). A missing file only leaves its tile empty.\n"
    "    constexpr const char* woodTileNames[] = {\n        " + block_list + "\n    };\n"
    "    for (std::size_t index = 0; index < std::size(woodTileNames); ++index) {\n"
    "        LoadedImage tile;\n"
    "        const std::filesystem::path path = directory / woodTileNames[index];\n"
    "        if (!loadPngRgba(path.string(), tile)\n"
    "            || tile.width != TextureAtlasLayout::BlockTileSize\n"
    "            || tile.height != TextureAtlasLayout::BlockTileSize\n"
    "            || !copyAtlasTile(\n"
    "                atlas, tile,\n"
    "                static_cast<int>(TextureTile::SprucePlanks) + static_cast<int>(index),\n"
    "                TextureAtlasLayout::BlockTileSize,\n"
    "                TextureAtlasLayout::BlockPadding,\n"
    "                TextureAtlasLayout::BlockColumns)) {\n"
    "            std::cerr << \"Could not add wood block texture '\" << path << \"'\\n\";\n"
    "        }\n"
    "    }\n"
    "    return true;\n}\n\nbool patchUiAtlas(",
    "patchBlockAtlas tail")

plank_icons = ", ".join(f'"{f}_planks.png"' for _, f, _ in NEW_PLANKS)
door_icons = ", ".join(f'"{f}_door.png"' for _, f, _ in WOODS)
rep("TextureAtlas.cpp",
    "            std::cerr << \"Could not add dye item texture '\" << dyePath << \"'\\n\";\n"
    "        }\n    }\n    return true;\n}\n\n} // namespace",
    "            std::cerr << \"Could not add dye item texture '\" << dyePath << \"'\\n\";\n"
    "        }\n    }\n"
    "    // WOOD_DOORS: plank icons are the block textures, door icons come from items/.\n"
    "    constexpr const char* woodPlankIcons[] = {" + plank_icons + "};\n"
    "    for (std::size_t index = 0; index < std::size(woodPlankIcons); ++index) {\n"
    "        LoadedImage icon;\n"
    "        const std::filesystem::path iconPath = directory / \"blocks\" / woodPlankIcons[index];\n"
    "        if (!loadPngRgba(iconPath.string(), icon)\n"
    "            || !copyAtlasTile(atlas, icon,\n"
    "                              static_cast<int>(UiTextureTile::SprucePlanks)\n"
    "                                  + static_cast<int>(index),\n"
    "                              TextureAtlasLayout::UiTileSize,\n"
    "                              TextureAtlasLayout::UiPadding,\n"
    "                              TextureAtlasLayout::UiColumns)) {\n"
    "            std::cerr << \"Could not add planks item texture '\" << iconPath << \"'\\n\";\n"
    "        }\n"
    "    }\n"
    "    constexpr const char* woodDoorIcons[] = {" + door_icons + "};\n"
    "    for (std::size_t index = 0; index < std::size(woodDoorIcons); ++index) {\n"
    "        LoadedImage icon;\n"
    "        const std::filesystem::path iconPath = directory / \"items\" / woodDoorIcons[index];\n"
    "        if (!loadPngRgba(iconPath.string(), icon)\n"
    "            || !copyAtlasTile(atlas, icon,\n"
    "                              static_cast<int>(UiTextureTile::SpruceDoor)\n"
    "                                  + static_cast<int>(index),\n"
    "                              TextureAtlasLayout::UiTileSize,\n"
    "                              TextureAtlasLayout::UiPadding,\n"
    "                              TextureAtlasLayout::UiColumns)) {\n"
    "            std::cerr << \"Could not add door item texture '\" << iconPath << \"'\\n\";\n"
    "        }\n"
    "    }\n"
    "    return true;\n}\n\n} // namespace",
    "patchUiAtlas tail")

# ================================================================ Inventory.hpp
rep("Inventory.hpp", '#include "DyeColor.hpp"   // DYES\n',
    '#include "DyeColor.hpp"   // DYES\n#include "TextureAtlas.hpp"   // WOOD_DOORS: UiTextureTile for the new items\n')

_t = get("Inventory.hpp")
_m = re.search(r"\n    Count = (\d+)\n\};", _t)
if not _m or len(re.findall(r"\n    Count = \d+\n\};", _t)) != 1:
    fail("Inventory.hpp", "CraftItem Count", "'Count = N' line not found exactly once")
else:
    _base = int(_m.group(1))
    _items = (
        "\n    // WOOD_DOORS: appended to preserve saved item IDs. Plank kinds, then one door per wood.\n"
        + "".join(f"    {p}Planks = {_base + i},\n" for i, (p, _, _) in enumerate(NEW_PLANKS))
        + "".join(f"    {p}Door = {_base + len(NEW_PLANKS) + i},\n" for i, (p, _, _) in enumerate(WOODS))
        + f"    Count = {_base + len(NEW_PLANKS) + len(WOODS)}\n}};"
    )
    put("Inventory.hpp", _t[:_m.start()] + _items + _t[_m.end():])

ITEM_HELPERS = r"""// WOOD_DOORS: the extra plank kinds (the same order as Block::SprucePlanks ... PoplarPlanks).
inline bool isExtraPlanksItem(CraftItem item) {
    return item >= CraftItem::SprucePlanks && item <= CraftItem::PoplarPlanks;
}

// Every kind of planks. Recipes written with CraftItem::WoodenPlanks accept any of them.
inline bool isPlanksItem(CraftItem item) {
    return item == CraftItem::WoodenPlanks || item == CraftItem::JunglePlanks
        || item == CraftItem::AcaciaPlanks || item == CraftItem::BirchPlanks
        || item == CraftItem::DarkOakPlanks || isExtraPlanksItem(item);
}

// The block a planks item places (Air for oak / jungle / acacia planks, which have none).
inline Block planksBlockOf(CraftItem item) {
    if (item == CraftItem::BirchPlanks) return Block::BirchPlanks;
    if (item == CraftItem::DarkOakPlanks) return Block::DarkOakPlanks;
    if (isExtraPlanksItem(item)) {
        return static_cast<Block>(static_cast<int>(Block::SprucePlanks)
            + static_cast<int>(item) - static_cast<int>(CraftItem::SprucePlanks));
    }
    return Block::Air;
}

inline bool isDoorItem(CraftItem item) {
    return item == CraftItem::OakDoor
        || (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor);
}

// Wood type of a door item: 0 = oak, 1..12 as in Chunk.hpp.
inline int doorItemWoodType(CraftItem item) {
    if (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor) {
        return 1 + static_cast<int>(item) - static_cast<int>(CraftItem::SpruceDoor);
    }
    return 0;
}

inline CraftItem doorItemOf(int woodType) {
    if (woodType <= 0 || woodType >= WoodTypeCount) return CraftItem::OakDoor;
    return static_cast<CraftItem>(static_cast<int>(CraftItem::SpruceDoor) + woodType - 1);
}

inline UiTextureTile doorItemUiTile(CraftItem item) {
    const int type = doorItemWoodType(item);
    return type <= 0 ? UiTextureTile::OakDoor
        : static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::SpruceDoor) + type - 1);
}

inline UiTextureTile extraPlanksUiTile(CraftItem item) {
    return static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::SprucePlanks)
        + static_cast<int>(item) - static_cast<int>(CraftItem::SprucePlanks));
}
"""
rep("Inventory.hpp",
    "// Every kind of planks. Recipes written with CraftItem::WoodenPlanks accept any of them.\n"
    "inline bool isPlanksItem(CraftItem item) {\n"
    "    return item == CraftItem::WoodenPlanks || item == CraftItem::JunglePlanks\n"
    "        || item == CraftItem::AcaciaPlanks || item == CraftItem::BirchPlanks\n"
    "        || item == CraftItem::DarkOakPlanks;\n"
    "}\n",
    ITEM_HELPERS, "isPlanksItem")

# ================================================================ Inventory.cpp
rep("Inventory.cpp", "        || type == Block::OakTrapdoorNorthClosed\n",
    "        || isTrapdoorItemBlock(type)   // WOOD_DOORS: the north / closed trapdoor of every wood\n"
    "        || isExtraPlanksBlock(type)\n",
    "isValidBlock")
door_names = ", ".join(f'"{n} Door"' for n in ["Oak"] + [d for _, _, d in WOODS])
trap_names = ", ".join(f'"{n} Trapdoor"' for n in ["Oak"] + [d for _, _, d in WOODS])
rep("Inventory.cpp",
    "const char* blockDisplayName(Block block) {\n"
    '    if (isOakDoorBlock(block)) return "Oak Door";\n'
    '    if (isOakTrapdoorBlock(block)) return "Oak Trapdoor";\n',
    "namespace {   // WOOD_DOORS\n"
    "constexpr const char* WoodDoorNames[WoodTypeCount] = {" + door_names + "};\n"
    "constexpr const char* WoodTrapdoorNames[WoodTypeCount] = {" + trap_names + "};\n"
    "}\n\n"
    "const char* blockDisplayName(Block block) {\n"
    "    if (isOakDoorBlock(block)) return WoodDoorNames[woodDoorType(block)];\n"
    "    if (isOakTrapdoorBlock(block)) return WoodTrapdoorNames[woodTrapdoorType(block)];\n",
    "blockDisplayName head")
rep("Inventory.cpp",
    '    case Block::DarkOakPlanks: return "Dark Oak Planks";\n',
    '    case Block::DarkOakPlanks: return "Dark Oak Planks";\n'
    + "".join(f'    case Block::{p}Planks: return "{d} Planks";\n' for p, _, d in NEW_PLANKS),
    "block names")
rep("Inventory.cpp",
    '    case CraftItem::DarkOakPlanks: return "Dark Oak Planks";\n',
    '    case CraftItem::DarkOakPlanks: return "Dark Oak Planks";\n'
    + "".join(f'    case CraftItem::{p}Planks: return "{d} Planks";\n' for p, _, d in NEW_PLANKS),
    "craft item names planks")
rep("Inventory.cpp",
    '    case CraftItem::OakDoor: return "Oak Door";\n',
    '    case CraftItem::OakDoor: return "Oak Door";\n'
    + "".join(f'    case CraftItem::{p}Door: return "{d} Door";\n' for p, _, d in WOODS),
    "craft item names doors")

# ================================================================ Crafting.hpp
rep("Crafting.hpp",
    "    CraftItem craftItem{CraftItem::None};\n    int quantity{0};\n};\nstruct CraftRecipe {",
    "    CraftItem craftItem{CraftItem::None};\n    int quantity{0};\n"
    "    // WOOD_DOORS: with craftItem == WoodenPlanks, true means oak planks only; false keeps\n"
    "    // the old meaning \"any planks\".\n"
    "    bool exact{false};\n};\nstruct CraftRecipe {",
    "RecipeIngredient")
recipe_ids = (
    "    // WOOD_DOORS\n"
    + join_lines([f"{p}Planks" for p, _, _ in NEW_PLANKS]) + ",\n"
    + join_lines([f"{p}Door" for p, _, _ in WOODS]) + ",\n"
    + join_lines([f"{p}Trapdoor" for p, _, _ in WOODS]) + ",\n"
)
_t = get("Crafting.hpp")
_span = enum_span(_t, r"enum class CraftRecipeId : std::size_t \{")
_m = re.search(r"\n(\s*)Count\s*$", _t[_span[0]:_span[1]]) if _span else None
if not _m:
    fail("Crafting.hpp", "CraftRecipeId", "'Count' not found at the end of the enum")
else:
    _cut = _span[0] + _m.start()
    put("Crafting.hpp", _t[:_cut] + "\n" + recipe_ids + _m.group(1) + "Count" + _t[_span[1]:])

# ================================================================ Crafting.cpp
rep("Crafting.cpp",
    "constexpr std::array<CraftItem, 5> PlankKinds{{\n"
    "    CraftItem::WoodenPlanks, CraftItem::JunglePlanks, CraftItem::AcaciaPlanks,\n"
    "    CraftItem::BirchPlanks, CraftItem::DarkOakPlanks\n"
    "}};",
    "constexpr std::array<CraftItem, 13> PlankKinds{{   // WOOD_DOORS: 5 -> 13 kinds\n"
    "    CraftItem::WoodenPlanks, CraftItem::JunglePlanks, CraftItem::AcaciaPlanks,\n"
    "    CraftItem::BirchPlanks, CraftItem::DarkOakPlanks,\n"
    "    " + ", ".join(f"CraftItem::{p}Planks" for p, _, _ in NEW_PLANKS) + "\n"
    "}};",
    "PlankKinds")
rep("Crafting.cpp", "std::array<CraftItem, 5> planksByStock(",
    "std::array<CraftItem, PlankKinds.size()> planksByStock(", "planksByStock")
rep("Crafting.cpp", "    std::array<CraftItem, 5> kinds = PlankKinds;",
    "    std::array<CraftItem, PlankKinds.size()> kinds = PlankKinds;", "kinds")
rep("Crafting.cpp",
    "    return ingredient.craftItem == CraftItem::WoodenPlanks;\n",
    "    return ingredient.craftItem == CraftItem::WoodenPlanks && !ingredient.exact;   // WOOD_DOORS\n",
    "acceptsAnyPlanks")

# oak door / trapdoor now need oak planks (otherwise 6 spruce planks would make an oak door)
rep("Crafting.cpp",
    "     {Block::Air, CraftItem::WoodenPlanks, 6}, {}, CraftItem::OakDoor, ToolType::None, 3},",
    "     {Block::Air, CraftItem::WoodenPlanks, 6, true}, {}, CraftItem::OakDoor, ToolType::None, 3},",
    "oak door recipe")
rep("Crafting.cpp",
    "     {Block::Air, CraftItem::WoodenPlanks, 6}, {}, CraftItem::None, ToolType::None, 2,\n"
    "     ArmorType::None, {}, Block::OakTrapdoorNorthClosed},",
    "     {Block::Air, CraftItem::WoodenPlanks, 6, true}, {}, CraftItem::None, ToolType::None, 2,\n"
    "     ArmorType::None, {}, Block::OakTrapdoorNorthClosed},",
    "oak trapdoor recipe")
rep("Crafting.cpp",
    "    // Oak door: two columns of planks, three rows high.\n"
    "    {2, 3, false, true, {Planks, Planks, Planks, Planks, Planks, Planks}},\n"
    "    // Oak trapdoor: two full rows of planks.\n"
    "    {3, 2, false, true, {Planks, Planks, Planks, Planks, Planks, Planks}},\n",
    "    // Oak door: two columns of oak planks, three rows high.\n"
    "    {2, 3, false, true, {OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks}},\n"
    "    // Oak trapdoor: two full rows of oak planks.\n"
    "    {3, 2, false, true, {OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks}},\n",
    "oak patterns")

constants = (
    "constexpr RecipeIngredient BrickItem{Block::Air, CraftItem::Brick, 1};\n"
    "// WOOD_DOORS\n"
    "constexpr RecipeIngredient OakPlanks{Block::Air, CraftItem::WoodenPlanks, 1, true};\n"
    "constexpr RecipeIngredient SpruceLogItem{Block::SpruceLog, CraftItem::None, 1};\n"
    "constexpr RecipeIngredient CherryLogItem{Block::CherryLog, CraftItem::None, 1};\n"
    + "".join(f"constexpr RecipeIngredient {p}PlanksItem{{Block::Air, CraftItem::{p}Planks, 1}};\n"
              for p, _, _ in WOODS)
)
rep("Crafting.cpp",
    "constexpr RecipeIngredient BrickItem{Block::Air, CraftItem::Brick, 1};\n",
    constants, "constants")

recipes, patterns = [], []
for p, f, d in NEW_PLANKS:
    kind, what = PLANKS_SOURCE[p]
    if kind == "log":
        recipes.append(
            f'    {{CraftRecipeId::{p}Planks, "{d} Planks",\n'
            f'     {{Block::{what}, CraftItem::None, 1}}, {{}}, CraftItem::{p}Planks, ToolType::None, 4}}')
        patterns.append(f"    // {d} planks: one log\n    {{1, 1, false, true, {{{what}Item}}}}")
    else:
        recipes.append(
            f'    {{CraftRecipeId::{p}Planks, "{d} Planks",\n'
            f'     {{Block::Air, CraftItem::WoodenPlanks, 1}}, {{Block::Air, CraftItem::{what}Dye, 1}},\n'
            f'     CraftItem::{p}Planks, ToolType::None, 1}}')
        patterns.append(
            f"    // {d} planks (no {d} log in the game yet): any planks + {what.lower()} dye\n"
            f"    {{2, 1, true, true, {{Planks, DyeItem{what}}}}}")
for p, f, d in WOODS:
    recipes.append(
        f'    {{CraftRecipeId::{p}Door, "{d} Door",\n'
        f'     {{Block::Air, CraftItem::{p}Planks, 6}}, {{}}, CraftItem::{p}Door, ToolType::None, 3}}')
    patterns.append(
        f"    // {d} door\n"
        f"    {{2, 3, false, true, {{{', '.join([p + 'PlanksItem'] * 6)}}}}}")
for p, f, d in WOODS:
    recipes.append(
        f'    {{CraftRecipeId::{p}Trapdoor, "{d} Trapdoor",\n'
        f'     {{Block::Air, CraftItem::{p}Planks, 6}}, {{}}, CraftItem::None, ToolType::None, 2,\n'
        f'     ArmorType::None, {{}}, Block::{p}TrapdoorNorthClosed}}')
    patterns.append(
        f"    // {d} trapdoor\n"
        f"    {{3, 2, false, true, {{{', '.join([p + 'PlanksItem'] * 6)}}}}}")
append_table("Crafting.cpp", r"CraftRecipeId::Count\)> Recipes\{\{", ",\n".join(recipes), "recipe table")
append_table("Crafting.cpp", r"CraftRecipeId::Count\)> Patterns\{\{", ",\n".join(patterns), "pattern table")

# ================================================================ RecipeBook.cpp
rep("RecipeBook.cpp", "    case CraftRecipeId::OakTrapdoor:\n",
    "    case CraftRecipeId::OakTrapdoor:\n"
    + "".join(f"    case CraftRecipeId::{p}Door:\n    case CraftRecipeId::{p}Trapdoor:\n"
              for p, _, _ in WOODS),
    "recipe tabs doors")
rep("RecipeBook.cpp", "    case CraftRecipeId::DarkOakPlanks:\n",
    "    case CraftRecipeId::DarkOakPlanks:\n"
    + "".join(f"    case CraftRecipeId::{p}Planks:\n" for p, _, _ in NEW_PLANKS),
    "recipe tabs planks")

# ================================================================ DroppedItems.cpp
rep("DroppedItems.cpp",
    "    case CraftItem::DarkOakPlanks: return static_cast<int>(UiTextureTile::DarkOakPlanks);\n",
    "    case CraftItem::DarkOakPlanks: return static_cast<int>(UiTextureTile::DarkOakPlanks);\n"
    + "".join(f"    case CraftItem::{p}Planks: return static_cast<int>(UiTextureTile::{p}Planks);\n"
              for p, _, _ in NEW_PLANKS),
    "dropped planks icons")
rep("DroppedItems.cpp",
    "    case CraftItem::OakDoor: return static_cast<int>(UiTextureTile::OakDoor);\n",
    "    case CraftItem::OakDoor: return static_cast<int>(UiTextureTile::OakDoor);\n"
    + "".join(f"    case CraftItem::{p}Door: return static_cast<int>(UiTextureTile::{p}Door);\n"
              for p, _, _ in WOODS),
    "dropped door icons")

# ================================================================ HandRenderer.hpp
rep("HandRenderer.hpp",
    "            if (stack.craftItem == CraftItem::DarkOakPlanks) return Block::DarkOakPlanks;\n",
    "            if (stack.craftItem == CraftItem::DarkOakPlanks) return Block::DarkOakPlanks;\n"
    "            if (isExtraPlanksItem(stack.craftItem)) return planksBlockOf(stack.craftItem);   // WOOD_DOORS\n",
    "hand planks block")
rep("HandRenderer.hpp",
    "            case CraftItem::DarkOakPlanks: return static_cast<int>(UiTextureTile::DarkOakPlanks);\n",
    "            case CraftItem::DarkOakPlanks: return static_cast<int>(UiTextureTile::DarkOakPlanks);\n"
    + "".join(f"            case CraftItem::{p}Planks: return static_cast<int>(UiTextureTile::{p}Planks);\n"
              for p, _, _ in NEW_PLANKS),
    "hand planks icons")
rep("HandRenderer.hpp",
    "            case CraftItem::OakDoor: return static_cast<int>(UiTextureTile::OakDoor);\n",
    "            case CraftItem::OakDoor: return static_cast<int>(UiTextureTile::OakDoor);\n"
    + "".join(f"            case CraftItem::{p}Door: return static_cast<int>(UiTextureTile::{p}Door);\n"
              for p, _, _ in WOODS),
    "hand door icons")

# ================================================================ BlockInteraction.cpp
rep("BlockInteraction.cpp",
    "    if (!stack.isCraftItem() || stack.craftItem != CraftItem::OakDoor\n"
    "        || stack.count <= 0) return false;\n",
    "    if (!stack.isCraftItem() || !isDoorItem(stack.craftItem)\n"
    "        || stack.count <= 0) return false;\n"
    "    const int doorWood = doorItemWoodType(stack.craftItem);   // WOOD_DOORS\n",
    "place door check")
rep("BlockInteraction.cpp", "makeOakDoorBlock(false, facing, false))) return false;",
    "makeWoodDoorBlock(doorWood, false, facing, false))) return false;", "place lower")
rep("BlockInteraction.cpp", "makeOakDoorBlock(true, facing, false))) {",
    "makeWoodDoorBlock(doorWood, true, facing, false))) {", "place upper")
rep("BlockInteraction.cpp", "makeOakDoorBlock(false, oakDoorFacing(lower), open))) {",
    "makeWoodDoorBlock(woodDoorType(lower), false, oakDoorFacing(lower), open))) {", "toggle lower")
rep("BlockInteraction.cpp", "makeOakDoorBlock(true, oakDoorFacing(lower), open))) {",
    "makeWoodDoorBlock(woodDoorType(lower), true, oakDoorFacing(lower), open))) {", "toggle upper")
rep("BlockInteraction.cpp",
    "            makeOakTrapdoorBlock(oakTrapdoorFacing(block), !isOakTrapdoorOpen(block)));",
    "            makeWoodTrapdoorBlock(woodTrapdoorType(block), oakTrapdoorFacing(block),\n"
    "                                  !isOakTrapdoorOpen(block)));", "toggle trapdoor")
rep("BlockInteraction.cpp", "spawnCraftStack(CraftItem::OakDoor, 1, position)",
    "spawnCraftStack(doorItemOf(woodDoorType(actual)), 1, position)", "break door")
rep("BlockInteraction.cpp", "droppedItems.spawn(makeOakTrapdoorBlock(0, false), position)",
    "droppedItems.spawn(makeWoodTrapdoorBlock(woodTrapdoorType(actual), 0, false), position)",
    "break trapdoor")
rep("BlockInteraction.cpp", "if (stack.isCraftItem() && stack.craftItem == CraftItem::OakDoor) {",
    "if (stack.isCraftItem() && isDoorItem(stack.craftItem)) {", "door item entry")
rep("BlockInteraction.cpp",
    "        } else if (stack.craftItem == CraftItem::DarkOakPlanks) {\n"
    "            placementBlock = Block::DarkOakPlanks;\n",
    "        } else if (stack.craftItem == CraftItem::DarkOakPlanks) {\n"
    "            placementBlock = Block::DarkOakPlanks;\n"
    "        } else if (isExtraPlanksItem(stack.craftItem)) {   // WOOD_DOORS\n"
    "            placementBlock = planksBlockOf(stack.craftItem);\n",
    "place planks")
rep("BlockInteraction.cpp", "        || block == Block::DarkOakPlanks\n",
    "        || block == Block::DarkOakPlanks\n"
    "        || (isExtraPlanksBlock(block) && block != Block::CrimsonPlanks\n"
    "            && block != Block::WarpedPlanks)   // WOOD_DOORS: nether wood does not burn\n",
    "flammable")

# ================================================================ Tools.cpp
rep("Tools.cpp",
    "        || block == Block::BirchPlanks || block == Block::DarkOakPlanks\n",
    "        || block == Block::BirchPlanks || block == Block::DarkOakPlanks\n"
    "        || isExtraPlanksBlock(block)   // WOOD_DOORS\n",
    "tools category")
rep("Tools.cpp",
    "    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) return 3.0f;\n",
    "    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) return 3.0f;\n"
    "    if (isExtraPlanksBlock(block)) return 2.0f;   // WOOD_DOORS\n",
    "tools hardness")

# ================================================================ main.cpp
rep("main.cpp",
    "&& inventory.selectedStack().craftItem == CraftItem::OakDoor) {",
    "&& isDoorItem(inventory.selectedStack().craftItem)) {   // WOOD_DOORS",
    "main door item")

# ============================================== optional files (not required)
skipped = []


def optional(name, edits):
    text = get(name, optional=True)
    if text is None:
        skipped.append(f"{name} (not found)")
        return
    for old, new in edits:
        if text.count(old) != 1:
            skipped.append(f"{name} (anchor {old[:40]!r} found {text.count(old)}x)")
            return
    for old, new in edits:
        text = text.replace(old, new)
    put(name, text)


optional("InventoryUI.cpp", [
    ("|| item == CraftItem::OakDoor) {", "|| isDoorItem(item)) {   // WOOD_DOORS"),
    (": UiTextureTile::OakDoor));", ": doorItemUiTile(item)));"),
    ("            : item == CraftItem::DarkOakPlanks ? UiTextureTile::DarkOakPlanks\n"
     "                                              : UiTextureTile::WoodenPlanks;",
     "            : item == CraftItem::DarkOakPlanks ? UiTextureTile::DarkOakPlanks\n"
     "            : isExtraPlanksItem(item) ? extraPlanksUiTile(item)   // WOOD_DOORS\n"
     "                                              : UiTextureTile::WoodenPlanks;"),
])
optional("SoundManager.cpp", [
    ("    case Block::DarkOakPlanks:\n    case Block::BeeNest:",
     "    case Block::DarkOakPlanks:\n"
     + "".join(f"    case Block::{p}Planks:   // WOOD_DOORS\n" for p, _, _ in NEW_PLANKS)
     + "    case Block::BeeNest:"),
])

# ------------------------------------------------------------------ atlas rows
def grow_rows(layout_text, tiles, rows_name, columns_name):
    mc = re.search(rf"constexpr int {columns_name} = (\d+);", layout_text)
    mr = re.search(rf"constexpr int {rows_name} = (\d+);", layout_text)
    if not mc or not mr:
        fail("TextureAtlasLayout.hpp", rows_name, "constant not found")
        return layout_text
    needed = -(-tiles // int(mc.group(1))) + 1   # one spare row
    if int(mr.group(1)) >= needed:
        return layout_text
    print(f"{rows_name}: {mr.group(1)} -> {needed}")
    return layout_text[:mr.start(1)] + str(needed) + layout_text[mr.end(1):]


_layout = get("TextureAtlasLayout.hpp")
_layout = grow_rows(_layout, count_enumerators(get("Chunk.hpp"), r"enum class TextureTile : int \{"),
                    "BlockRows", "BlockColumns")
_layout = grow_rows(_layout, count_enumerators(get("TextureAtlas.hpp"), r"enum class UiTextureTile : int \{"),
                    "UiRows", "UiColumns")
put("TextureAtlasLayout.hpp", _layout.replace("namespace TextureAtlasLayout {", "// WOOD_DOORS: BlockRows / UiRows are raised for the new tiles when needed.\nnamespace TextureAtlasLayout {", 1))

if failures:
    print("Nothing was written. These anchors do not match your current files:\n")
    print("\n".join(failures))
    print("\nSend me the lines around them (for example: grep -n -B3 -A6 'IronChain' src/Chunk.hpp).")
    sys.exit(1)

# ------------------------------------------------------------------ write
for name, text in files.items():
    if MARK not in text:
        text = text  # the marker comments are already inside the patched code
    path = src / name
    shutil.copy2(path, str(path) + ".before_wood_doors")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
for item in skipped:
    print("SKIPPED (optional):", item)
print(MARK, "done")
