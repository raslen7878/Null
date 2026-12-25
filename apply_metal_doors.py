#!/usr/bin/env python3
"""METAL_DOORS: iron and copper doors and trapdoors (copper in 4 oxidation stages).

Run from the project root (the folder that contains src/), or pass the root as argument:
    python3 apply_metal_doors.py [root]

Needs apply_wood_doors.py first: metals are extra "door types" 13..17 on top of the wood
types 0..12, so every door helper (isOakDoorBlock, oakDoorFacing, ...) keeps working.
Everything is patched in memory; if one anchor is missing nothing is written.
Backups: <file>.before_metal_doors
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "METAL_DOORS"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
root = Path(args[0]) if args else Path(".")
src = root / "src"

# (PascalCase, file name part, display name). Door types 13..17 in this order.
METALS = [
    ("Iron", "iron", "Iron"),
    ("Copper", "copper", "Copper"),
    ("ExposedCopper", "exposed_copper", "Exposed Copper"),
    ("WeatheredCopper", "weathered_copper", "Weathered Copper"),
    ("OxidizedCopper", "oxidized_copper", "Oxidized Copper"),
]
FIRST_METAL_TYPE = 13

WOOD_NAMES = ["Oak", "Spruce", "Birch", "Jungle", "Acacia", "Dark Oak", "Mangrove", "Cherry",
              "Pale Oak", "Bamboo", "Crimson", "Warped", "Poplar"]

files, failures = {}, []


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
    m = re.search(header, text)
    if not m:
        return None
    end = text.find("\n};", m.end())
    return (m.end(), end) if end >= 0 else None


def append_enumerators(name, header, items, label):
    text = get(name)
    span = enum_span(text, header)
    if span is None:
        fail(name, label, "enum not found")
        return
    body = text[:span[1]].rstrip()
    last = body.splitlines()[-1].strip() if body else ""
    comma = "" if body.endswith(",") or last.startswith("#") else ","
    put(name, body + comma + "\n" + items + text[span[1]:])


def count_enumerators(text, header):
    span = enum_span(text, header)
    if span is None:
        return 0
    body = re.sub(r"//[^\n]*", "", text[span[0]:span[1]])
    return len([x for x in body.split(",") if x.strip() and not x.strip().startswith("#")])


def append_table(name, header, entries, label):
    text = get(name)
    m = re.search(header, text)
    end = text.find("\n}};", m.end()) if m else -1
    if end < 0:
        fail(name, label, "table not found")
        return
    body = text[:end].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n    // METAL_DOORS\n" + entries + text[end:])


# ------------------------------------------------------------------ preflight
if "WoodTypeCount" not in get("Chunk.hpp"):
    sys.exit("Chunk.hpp has no WoodTypeCount: run apply_wood_doors.py first")


def join_lines(items, per=4, indent="    "):
    return ",\n".join(indent + ", ".join(items[i:i + per]) for i in range(0, len(items), per))


# ================================================================== Chunk.hpp
DOOR_MACRO = r"""    #define METAL_DOOR_STATES(name) \
        name##DoorBottomNorthClosed, name##DoorBottomEastClosed, \
        name##DoorBottomSouthClosed, name##DoorBottomWestClosed, \
        name##DoorBottomNorthOpen, name##DoorBottomEastOpen, \
        name##DoorBottomSouthOpen, name##DoorBottomWestOpen, \
        name##DoorTopNorthClosed, name##DoorTopEastClosed, \
        name##DoorTopSouthClosed, name##DoorTopWestClosed, \
        name##DoorTopNorthOpen, name##DoorTopEastOpen, \
        name##DoorTopSouthOpen, name##DoorTopWestOpen,
    #define METAL_TRAPDOOR_STATES(name) \
        name##TrapdoorNorthClosed, name##TrapdoorEastClosed, \
        name##TrapdoorSouthClosed, name##TrapdoorWestClosed, \
        name##TrapdoorNorthOpen, name##TrapdoorEastOpen, \
        name##TrapdoorSouthOpen, name##TrapdoorWestOpen,
"""
block_items = (
    "    // METAL_DOORS: appended after the last block so saved block ids stay valid.\n"
    + DOOR_MACRO
    + "".join(f"    METAL_DOOR_STATES({p})\n" for p, _, _ in METALS)
    + "".join(f"    METAL_TRAPDOOR_STATES({p})\n" for p, _, _ in METALS)
    + "    #undef METAL_DOOR_STATES\n    #undef METAL_TRAPDOOR_STATES\n"
)
append_enumerators("Chunk.hpp", r"enum class Block : std::uint16_t \{", block_items, "Block enum")
_t = get("Chunk.hpp")
_m = re.search(r"inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::(\w+)\) \+ 1;", _t)
if _m:
    put("Chunk.hpp", _t[:_m.start(1)] + "OxidizedCopperTrapdoorWestOpen" + _t[_m.end(1):])
else:
    fail("Chunk.hpp", "BlockCount", "definition not found")

tile_items = (
    "    // METAL_DOORS: door top / door bottom / trapdoor per metal (iron, copper, 3 oxidation stages).\n"
    + ",\n".join(f"    {p}DoorTop, {p}DoorBottom, {p}Trapdoor" for p, _, _ in METALS)
)
append_enumerators("Chunk.hpp", r"enum class TextureTile : int \{", tile_items, "TextureTile enum")

HELPERS = r"""// WOOD_DOORS / METAL_DOORS: door "types" 0 Oak, 1 Spruce, 2 Birch, 3 Jungle, 4 Acacia, 5 Dark Oak,
// 6 Mangrove, 7 Cherry, 8 Pale Oak, 9 Bamboo, 10 Crimson, 11 Warped, 12 Poplar, 13 Iron,
// 14 Copper, 15 Exposed Copper, 16 Weathered Copper, 17 Oxidized Copper. Every type has its own
// door (16 states) and trapdoor (8 states). Oak keeps the original block ids, the other woods
// and the metals are three separate runs of ids. The helpers keep their old "Oak" names and
// answer for every type, so code that only asks "is this a door?" works for all of them.
inline constexpr int WoodTypeCount = 18;
inline constexpr int FirstMetalDoorType = 13;
inline constexpr int DoorStateCount = 16;
inline constexpr int TrapdoorStateCount = 8;

inline bool isWoodDoorRange(Block block) {
    return block >= Block::SpruceDoorBottomNorthClosed
        && block <= Block::PoplarDoorTopWestOpen;
}

inline bool isMetalDoorRange(Block block) {
    return block >= Block::IronDoorBottomNorthClosed
        && block <= Block::OxidizedCopperDoorTopWestOpen;
}

inline bool isOakDoorBlock(Block block) {
    return (block >= Block::OakDoorBottomNorthClosed
            && block <= Block::OakDoorTopWestOpen)
        || isWoodDoorRange(block) || isMetalDoorRange(block);
}

// 0..15 inside the group of one type: bit 3 = top half, bit 2 = open, bits 0-1 = facing.
inline int woodDoorState(Block block) {
    const int id = static_cast<int>(block);
    if (isMetalDoorRange(block)) {
        return (id - static_cast<int>(Block::IronDoorBottomNorthClosed)) % DoorStateCount;
    }
    if (isWoodDoorRange(block)) {
        return (id - static_cast<int>(Block::SpruceDoorBottomNorthClosed)) % DoorStateCount;
    }
    return id - static_cast<int>(Block::OakDoorBottomNorthClosed);
}

inline int woodDoorType(Block block) {
    if (isMetalDoorRange(block)) {
        return FirstMetalDoorType + (static_cast<int>(block)
            - static_cast<int>(Block::IronDoorBottomNorthClosed)) / DoorStateCount;
    }
    if (isWoodDoorRange(block)) {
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
    if (woodType >= FirstMetalDoorType) {
        return static_cast<Block>(static_cast<int>(Block::IronDoorBottomNorthClosed)
                                  + (woodType - FirstMetalDoorType) * DoorStateCount + state);
    }
    return static_cast<Block>(static_cast<int>(Block::SpruceDoorBottomNorthClosed)
                              + (woodType - 1) * DoorStateCount + state);
}

inline Block makeOakDoorBlock(bool top, int facing, bool open) {
    return makeWoodDoorBlock(0, top, facing, open);
}

inline bool isWoodTrapdoorRange(Block block) {
    return block >= Block::SpruceTrapdoorNorthClosed
        && block <= Block::PoplarTrapdoorWestOpen;
}

inline bool isMetalTrapdoorRange(Block block) {
    return block >= Block::IronTrapdoorNorthClosed
        && block <= Block::OxidizedCopperTrapdoorWestOpen;
}

inline bool isOakTrapdoorBlock(Block block) {
    return (block >= Block::OakTrapdoorNorthClosed
            && block <= Block::OakTrapdoorWestOpen)
        || isWoodTrapdoorRange(block) || isMetalTrapdoorRange(block);
}

// 0..7: bit 2 = open, bits 0-1 = facing.
inline int woodTrapdoorState(Block block) {
    const int id = static_cast<int>(block);
    if (isMetalTrapdoorRange(block)) {
        return (id - static_cast<int>(Block::IronTrapdoorNorthClosed)) % TrapdoorStateCount;
    }
    if (isWoodTrapdoorRange(block)) {
        return (id - static_cast<int>(Block::SpruceTrapdoorNorthClosed)) % TrapdoorStateCount;
    }
    return id - static_cast<int>(Block::OakTrapdoorNorthClosed);
}

inline int woodTrapdoorType(Block block) {
    if (isMetalTrapdoorRange(block)) {
        return FirstMetalDoorType + (static_cast<int>(block)
            - static_cast<int>(Block::IronTrapdoorNorthClosed)) / TrapdoorStateCount;
    }
    if (isWoodTrapdoorRange(block)) {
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
    if (woodType >= FirstMetalDoorType) {
        return static_cast<Block>(static_cast<int>(Block::IronTrapdoorNorthClosed)
                                  + (woodType - FirstMetalDoorType) * TrapdoorStateCount + state);
    }
    return static_cast<Block>(static_cast<int>(Block::SpruceTrapdoorNorthClosed)
                              + (woodType - 1) * TrapdoorStateCount + state);
}

inline Block makeOakTrapdoorBlock(int facing, bool open) {
    return makeWoodTrapdoorBlock(0, facing, open);
}

// The trapdoor that is kept in the inventory (north, closed) for every type.
inline bool isTrapdoorItemBlock(Block block) {
    return isOakTrapdoorBlock(block) && woodTrapdoorState(block) == 0;
}

// Iron and copper (all oxidation stages): mined with a pickaxe, metal sounds.
inline bool isMetalDoorBlock(Block block) {
    return isMetalDoorRange(block);
}

inline bool isMetalTrapdoorBlock(Block block) {
    return isMetalTrapdoorRange(block);
}

// Planks blocks of the new woods (Birch / Dark Oak planks have their own older ids).
inline bool isExtraPlanksBlock(Block block) {
    return block >= Block::SprucePlanks && block <= Block::PoplarPlanks;
}

inline TextureTile woodDoorTile(int woodType, bool top) {
    if (woodType <= 0 || woodType >= WoodTypeCount) {
        return top ? TextureTile::OakDoorTop : TextureTile::OakDoorBottom;
    }
    const int base = woodType >= FirstMetalDoorType
        ? static_cast<int>(TextureTile::IronDoorTop) + (woodType - FirstMetalDoorType) * 3
        : static_cast<int>(TextureTile::SpruceDoorTop) + (woodType - 1) * 3;
    return static_cast<TextureTile>(base + (top ? 0 : 1));
}

inline TextureTile woodTrapdoorTile(int woodType) {
    if (woodType <= 0 || woodType >= WoodTypeCount) return TextureTile::OakTrapdoor;
    const int base = woodType >= FirstMetalDoorType
        ? static_cast<int>(TextureTile::IronDoorTop) + (woodType - FirstMetalDoorType) * 3
        : static_cast<int>(TextureTile::SpruceDoorTop) + (woodType - 1) * 3;
    return static_cast<TextureTile>(base + 2);
}
"""
_t = get("Chunk.hpp")
_start = _t.find("// WOOD_DOORS: every wood has its own door (16 states) and trapdoor (8 states).")
_tile_at = _t.find("inline TextureTile woodTrapdoorTile(int woodType) {")
_end = _t.find("\n}\n", _tile_at) + 3 if _tile_at >= 0 else -1
if _start < 0 or _end < 3 or _end < _start:
    fail("Chunk.hpp", "wood door helper block", "the helper block of apply_wood_doors.py was not found as written")
else:
    put("Chunk.hpp", _t[:_start] + HELPERS + _t[_end:])

# ================================================================ TextureAtlas.hpp / .cpp
ui_items = "    // METAL_DOORS: one door icon per metal.\n" + join_lines([f"{p}Door" for p, _, _ in METALS]) + ",\n"
append_enumerators("TextureAtlas.hpp", r"enum class UiTextureTile : int \{", ui_items, "UiTextureTile enum")

rep("TextureAtlas.cpp",
    '              "Wood door block textures exceed the block atlas");\n',
    '              "Wood door block textures exceed the block atlas");\n'
    "static_assert(static_cast<int>(TextureTile::OxidizedCopperTrapdoor)   // METAL_DOORS\n"
    "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
    '              "Metal door block textures exceed the block atlas");\n'
    "static_assert(static_cast<int>(UiTextureTile::OxidizedCopperDoor)\n"
    "                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,\n"
    '              "Metal door item textures exceed the UI atlas");\n',
    "atlas asserts")

metal_tiles = [n for _, f, _ in METALS for n in (f"{f}_door_top.png", f"{f}_door_bottom.png", f"{f}_trapdoor.png")]
tile_list = ",\n        ".join(", ".join(f'"{n}"' for n in metal_tiles[i:i + 3]) for i in range(0, len(metal_tiles), 3))
rep("TextureAtlas.cpp",
    "    return true;\n}\n\nbool patchUiAtlas(",
    "    // METAL_DOORS: door top / door bottom / trapdoor per metal (the order of\n"
    "    // TextureTile::IronDoorTop ...). A missing file only leaves its tile empty.\n"
    "    constexpr const char* metalTileNames[] = {\n        " + tile_list + "\n    };\n"
    "    for (std::size_t index = 0; index < std::size(metalTileNames); ++index) {\n"
    "        LoadedImage tile;\n"
    "        const std::filesystem::path path = directory / metalTileNames[index];\n"
    "        if (!loadPngRgba(path.string(), tile)\n"
    "            || tile.width != TextureAtlasLayout::BlockTileSize\n"
    "            || tile.height != TextureAtlasLayout::BlockTileSize\n"
    "            || !copyAtlasTile(\n"
    "                atlas, tile,\n"
    "                static_cast<int>(TextureTile::IronDoorTop) + static_cast<int>(index),\n"
    "                TextureAtlasLayout::BlockTileSize,\n"
    "                TextureAtlasLayout::BlockPadding,\n"
    "                TextureAtlasLayout::BlockColumns)) {\n"
    "            std::cerr << \"Could not add metal block texture '\" << path << \"'\\n\";\n"
    "        }\n"
    "    }\n"
    "    return true;\n}\n\nbool patchUiAtlas(",
    "patchBlockAtlas tail")
metal_icons = ", ".join(f'"{f}_door.png"' for _, f, _ in METALS)
rep("TextureAtlas.cpp",
    "    return true;\n}\n\n} // namespace",
    "    // METAL_DOORS: door icons come from items/.\n"
    "    constexpr const char* metalDoorIcons[] = {" + metal_icons + "};\n"
    "    for (std::size_t index = 0; index < std::size(metalDoorIcons); ++index) {\n"
    "        LoadedImage icon;\n"
    "        const std::filesystem::path iconPath = directory / \"items\" / metalDoorIcons[index];\n"
    "        if (!loadPngRgba(iconPath.string(), icon)\n"
    "            || !copyAtlasTile(atlas, icon,\n"
    "                              static_cast<int>(UiTextureTile::IronDoor)\n"
    "                                  + static_cast<int>(index),\n"
    "                              TextureAtlasLayout::UiTileSize,\n"
    "                              TextureAtlasLayout::UiPadding,\n"
    "                              TextureAtlasLayout::UiColumns)) {\n"
    "            std::cerr << \"Could not add metal door icon '\" << iconPath << \"'\\n\";\n"
    "        }\n"
    "    }\n"
    "    return true;\n}\n\n} // namespace",
    "patchUiAtlas tail")


def grow_rows(layout_text, tiles, rows_name, columns_name):
    mc = re.search(rf"constexpr int {columns_name} = (\d+);", layout_text)
    mr = re.search(rf"constexpr int {rows_name} = (\d+);", layout_text)
    if not mc or not mr:
        fail("TextureAtlasLayout.hpp", rows_name, "constant not found")
        return layout_text
    needed = -(-tiles // int(mc.group(1))) + 1
    if int(mr.group(1)) >= needed:
        return layout_text
    print(f"{rows_name}: {mr.group(1)} -> {needed}")
    return layout_text[:mr.start(1)] + str(needed) + layout_text[mr.end(1):]


_layout = get("TextureAtlasLayout.hpp")
_layout = grow_rows(_layout, count_enumerators(get("Chunk.hpp"), r"enum class TextureTile : int \{"),
                    "BlockRows", "BlockColumns")
_layout = grow_rows(_layout, count_enumerators(get("TextureAtlas.hpp"), r"enum class UiTextureTile : int \{"),
                    "UiRows", "UiColumns")
put("TextureAtlasLayout.hpp", _layout)

# ================================================================ Inventory.hpp
_t = get("Inventory.hpp")
_m = re.search(r"\n    Count = (\d+)\n\};", _t)
if not _m or len(re.findall(r"\n    Count = \d+\n\};", _t)) != 1:
    fail("Inventory.hpp", "CraftItem Count", "'Count = N' line not found exactly once")
else:
    _base = int(_m.group(1))
    _items = (
        "\n    // METAL_DOORS: appended to preserve saved item IDs.\n"
        + "".join(f"    {p}Door = {_base + i},\n" for i, (p, _, _) in enumerate(METALS))
        + f"    Count = {_base + len(METALS)}\n}};"
    )
    put("Inventory.hpp", _t[:_m.start()] + _items + _t[_m.end():])

rep("Inventory.hpp",
    "inline bool isDoorItem(CraftItem item) {\n"
    "    return item == CraftItem::OakDoor\n"
    "        || (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor);\n"
    "}\n",
    "inline bool isDoorItem(CraftItem item) {\n"
    "    return item == CraftItem::OakDoor\n"
    "        || (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor)\n"
    "        || (item >= CraftItem::IronDoor && item <= CraftItem::OxidizedCopperDoor);\n"
    "}\n", "isDoorItem")
rep("Inventory.hpp",
    "inline int doorItemWoodType(CraftItem item) {\n"
    "    if (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor) {\n"
    "        return 1 + static_cast<int>(item) - static_cast<int>(CraftItem::SpruceDoor);\n"
    "    }\n"
    "    return 0;\n"
    "}\n",
    "inline int doorItemWoodType(CraftItem item) {\n"
    "    if (item >= CraftItem::IronDoor && item <= CraftItem::OxidizedCopperDoor) {\n"
    "        return FirstMetalDoorType + static_cast<int>(item) - static_cast<int>(CraftItem::IronDoor);\n"
    "    }\n"
    "    if (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor) {\n"
    "        return 1 + static_cast<int>(item) - static_cast<int>(CraftItem::SpruceDoor);\n"
    "    }\n"
    "    return 0;\n"
    "}\n", "doorItemWoodType")
rep("Inventory.hpp",
    "inline CraftItem doorItemOf(int woodType) {\n"
    "    if (woodType <= 0 || woodType >= WoodTypeCount) return CraftItem::OakDoor;\n"
    "    return static_cast<CraftItem>(static_cast<int>(CraftItem::SpruceDoor) + woodType - 1);\n"
    "}\n",
    "inline CraftItem doorItemOf(int woodType) {\n"
    "    if (woodType <= 0 || woodType >= WoodTypeCount) return CraftItem::OakDoor;\n"
    "    if (woodType >= FirstMetalDoorType) {\n"
    "        return static_cast<CraftItem>(static_cast<int>(CraftItem::IronDoor)\n"
    "                                      + woodType - FirstMetalDoorType);\n"
    "    }\n"
    "    return static_cast<CraftItem>(static_cast<int>(CraftItem::SpruceDoor) + woodType - 1);\n"
    "}\n", "doorItemOf")
rep("Inventory.hpp",
    "inline UiTextureTile doorItemUiTile(CraftItem item) {\n"
    "    const int type = doorItemWoodType(item);\n"
    "    return type <= 0 ? UiTextureTile::OakDoor\n"
    "        : static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::SpruceDoor) + type - 1);\n"
    "}\n",
    "inline UiTextureTile doorItemUiTile(CraftItem item) {\n"
    "    const int type = doorItemWoodType(item);\n"
    "    if (type >= FirstMetalDoorType) {\n"
    "        return static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::IronDoor)\n"
    "                                          + type - FirstMetalDoorType);\n"
    "    }\n"
    "    return type <= 0 ? UiTextureTile::OakDoor\n"
    "        : static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::SpruceDoor) + type - 1);\n"
    "}\n", "doorItemUiTile")

# ================================================================ Inventory.cpp
door_names = ", ".join(f'"{n} Door"' for n in WOOD_NAMES + [d for _, _, d in METALS])
trap_names = ", ".join(f'"{n} Trapdoor"' for n in WOOD_NAMES + [d for _, _, d in METALS])
_t = get("Inventory.cpp")
_t, n1 = re.subn(r"constexpr const char\* WoodDoorNames\[WoodTypeCount\] = \{[^}]*\};",
                 lambda m: "constexpr const char* WoodDoorNames[WoodTypeCount] = {" + door_names + "};", _t)
_t, n2 = re.subn(r"constexpr const char\* WoodTrapdoorNames\[WoodTypeCount\] = \{[^}]*\};",
                 lambda m: "constexpr const char* WoodTrapdoorNames[WoodTypeCount] = {" + trap_names + "};", _t)
if n1 != 1 or n2 != 1:
    fail("Inventory.cpp", "door name tables", f"found {n1} / {n2} (expected 1 / 1)")
else:
    put("Inventory.cpp", _t)
rep("Inventory.cpp",
    '    case CraftItem::PoplarDoor: return "Poplar Door";\n',
    '    case CraftItem::PoplarDoor: return "Poplar Door";\n'
    + "".join(f'    case CraftItem::{p}Door: return "{d} Door";\n' for p, _, d in METALS),
    "item names")

# ================================================================ DroppedItems.cpp / HandRenderer.hpp
rep("DroppedItems.cpp",
    "    case CraftItem::PoplarDoor: return static_cast<int>(UiTextureTile::PoplarDoor);\n",
    "    case CraftItem::PoplarDoor: return static_cast<int>(UiTextureTile::PoplarDoor);\n"
    + "".join(f"    case CraftItem::{p}Door: return static_cast<int>(UiTextureTile::{p}Door);\n"
              for p, _, _ in METALS),
    "dropped door icons")
rep("HandRenderer.hpp",
    "            case CraftItem::PoplarDoor: return static_cast<int>(UiTextureTile::PoplarDoor);\n",
    "            case CraftItem::PoplarDoor: return static_cast<int>(UiTextureTile::PoplarDoor);\n"
    + "".join(f"            case CraftItem::{p}Door: return static_cast<int>(UiTextureTile::{p}Door);\n"
              for p, _, _ in METALS),
    "hand door icons")

# ================================================================ Crafting
recipe_ids = (
    "    // METAL_DOORS\n"
    "    IronDoor, IronTrapdoor, CopperDoor, CopperTrapdoor,\n"
)
_t = get("Crafting.hpp")
_span = enum_span(_t, r"enum class CraftRecipeId : std::size_t \{")
_m = re.search(r"\n(\s*)Count\s*$", _t[_span[0]:_span[1]]) if _span else None
if not _m:
    fail("Crafting.hpp", "CraftRecipeId", "'Count' not found at the end of the enum")
else:
    _cut = _span[0] + _m.start()
    put("Crafting.hpp", _t[:_cut] + "\n" + recipe_ids + _m.group(1) + "Count" + _t[_span[1]:])

recipes = []
patterns = []
for p, ingot_item, ingot_const, name in (("Iron", "IronIngot", "IronIngotItem", "Iron"),
                                         ("Copper", "CopperIngot", "CopperItem", "Copper")):
    recipes.append(
        f'    {{CraftRecipeId::{p}Door, "{name} Door",\n'
        f'     {{Block::Air, CraftItem::{ingot_item}, 6}}, {{}}, CraftItem::{p}Door, ToolType::None, 3}}')
    recipes.append(
        f'    {{CraftRecipeId::{p}Trapdoor, "{name} Trapdoor",\n'
        f'     {{Block::Air, CraftItem::{ingot_item}, 4}}, {{}}, CraftItem::None, ToolType::None, 1,\n'
        f'     ArmorType::None, {{}}, Block::{p}TrapdoorNorthClosed}}')
    patterns.append(f"    // {name} door: two columns of ingots, three rows high\n"
                    f"    {{2, 3, false, true, {{{', '.join([ingot_const] * 6)}}}}}")
    patterns.append(f"    // {name} trapdoor: a 2x2 square of ingots\n"
                    f"    {{2, 2, false, true, {{{', '.join([ingot_const] * 4)}}}}}")
append_table("Crafting.cpp", r"CraftRecipeId::Count\)> Recipes\{\{", ",\n".join(recipes), "recipe table")
append_table("Crafting.cpp", r"CraftRecipeId::Count\)> Patterns\{\{", ",\n".join(patterns), "pattern table")

rep("RecipeBook.cpp", "    case CraftRecipeId::PoplarTrapdoor:\n",
    "    case CraftRecipeId::PoplarTrapdoor:\n"
    "    case CraftRecipeId::IronDoor:\n    case CraftRecipeId::IronTrapdoor:\n"
    "    case CraftRecipeId::CopperDoor:\n    case CraftRecipeId::CopperTrapdoor:\n",
    "recipe tabs")

# ================================================================ Tools.cpp
rep("Tools.cpp",
    "        || block == Block::IronBars || block == Block::IronChain\n",
    "        || block == Block::IronBars || block == Block::IronChain\n"
    "        || isMetalDoorBlock(block) || isMetalTrapdoorBlock(block)   // METAL_DOORS\n",
    "tools category")
rep("Tools.cpp",
    "    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) return 3.0f;\n",
    "    if (isMetalDoorBlock(block) || isMetalTrapdoorBlock(block)) {   // METAL_DOORS\n"
    "        const int type = isMetalDoorBlock(block) ? woodDoorType(block) : woodTrapdoorType(block);\n"
    "        return type == FirstMetalDoorType ? 5.0f : 3.0f;   // iron 5, copper 3\n"
    "    }\n"
    "    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) return 3.0f;\n",
    "tools hardness")

# ============================================== optional: metal sounds
_snd = get("SoundManager.cpp", optional=True)
skipped = []
if _snd is None:
    skipped.append("SoundManager.cpp (not found)")
else:
    _old = ("    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) {\n"
            "        category = SoundCategory::Wood;\n"
            "        return true;\n"
            "    }\n"
            "    if (isCopperBlock(block)) {\n")
    if _snd.count(_old) == 1:
        put("SoundManager.cpp", _snd.replace(
            _old,
            "    if ((isOakDoorBlock(block) && !isMetalDoorBlock(block))\n"
            "        || (isOakTrapdoorBlock(block) && !isMetalTrapdoorBlock(block))) {   // METAL_DOORS\n"
            "        category = SoundCategory::Wood;\n"
            "        return true;\n"
            "    }\n"
            "    if (isCopperBlock(block) || isMetalDoorBlock(block) || isMetalTrapdoorBlock(block)) {\n"))
    else:
        skipped.append(f"SoundManager.cpp (anchor found {_snd.count(_old)}x): metal doors use the default sound")

# ------------------------------------------------------------------ write
if failures:
    print("Nothing was written. These anchors do not match your current files:\n")
    print("\n".join(failures))
    print("\nSend me the lines around them (for example: grep -n -B3 -A6 'woodTrapdoorTile' src/Chunk.hpp).")
    sys.exit(1)

for name, text in files.items():
    path = src / name
    shutil.copy2(path, str(path) + ".before_metal_doors")
    path.write_text(text, encoding="utf-8")
    print("patched", path)
for item in skipped:
    print("SKIPPED (optional):", item)
print(MARK, "done")
