#!/usr/bin/env python3
"""apply_creaking_heart.py  (CREAKING_HEART)  - the Creaking Heart block in the Pale Garden

Run it AFTER apply_pale_garden.py.

New blocks: CreakingHeart (the item you hold and place: the uprooted look),
CreakingHeartDormant (what grows in the trees: the normal look in the day) and
CreakingHeartAwake (the glowing look; nothing uses it yet, it is for the Creaking later).
About one pale oak in ten has a creaking heart inside its trunk, between two logs, like
Minecraft. Breaking it needs an axe (hardness 5) and gives the CreakingHeart item.
Not included: the Creaking mob, Resin, the heart waking up at night (a heart is only a block now).

Textures (16x16 PNG in assets/textures/blocks):
  creaking_heart.png  creaking_heart_top.png  creaking_heart_dormant.png
  creaking_heart_top_dormant.png  creaking_heart_awake.png  creaking_heart_top_awake.png

Usage: python3 apply_creaking_heart.py [project_root]    Backups: <file>.before_creaking_heart
Nothing is written unless every edit could be applied.   Undo: --undo
"""
import math
import re
import sys
from pathlib import Path

TAG = "CREAKING_HEART"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
UNDO = "--undo" in sys.argv
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SKIP = {"__pycache__", ".git"}
BACKUP_SUFFIX = ".before_creaking_heart"
STAGED = {}

NEW_BLOCKS = ["CreakingHeart", "CreakingHeartDormant", "CreakingHeartAwake"]
NEW_TILES = ["CreakingHeartSide", "CreakingHeartTop", "CreakingHeartDormantSide",
             "CreakingHeartDormantTop", "CreakingHeartAwakeSide", "CreakingHeartAwakeTop"]
ATLAS_ENTRIES = [
    ("blocks/creaking_heart.png", "Creaking heart side"),
    ("blocks/creaking_heart_top.png", "Creaking heart top"),
    ("blocks/creaking_heart_dormant.png", "Creaking heart dormant side"),
    ("blocks/creaking_heart_top_dormant.png", "Creaking heart dormant top"),
    ("blocks/creaking_heart_awake.png", "Creaking heart awake side"),
    ("blocks/creaking_heart_top_awake.png", "Creaking heart awake top"),
]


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
    lines.append("    // " + TAG + ": appended so saved block IDs stay stable.")
    for index, name in enumerate(names):
        lines.append("    " + name + ("," if index < len(names) - 1 else ""))
    return text[:match.end()] + "\n".join(lines) + text[close:]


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

# =================================================================== Chunk.hpp
chunk_h = find_one("Chunk.hpp", "enum class TextureTile")
text = load(chunk_h)
if "CreakingHeartDormant" in text:
    print("Chunk.hpp: already patched")
else:
    if "OpenEyeblossom" not in text:
        fail("run apply_pale_garden.py first (Block::OpenEyeblossom not found)")
    text = append_enumerators(text, r"enum class Block\s*(?::[^{]*)?\{", NEW_BLOCKS, "Chunk.hpp Block")
    text = sub_once(text, r"(BlockCount\s*=\s*[^;]*?Block::)(\w+)([^;]*;)",
                    lambda m: m.group(1) + "CreakingHeartAwake" + m.group(3), "BlockCount")
    text = append_enumerators(text, r"enum class TextureTile[^{]*\{", NEW_TILES, "Chunk.hpp TextureTile")
    STAGED[chunk_h] = text
    print("Chunk.hpp: patched")

# =================================================================== Chunk.cpp
chunk_cpp = find_one("Chunk.cpp", "TextureTile Chunk::textureForBlock")
text = load(chunk_cpp)
if TAG in text:
    print("Chunk.cpp: already patched")
else:
    mapping = f"""    if (block == Block::CreakingHeart || block == Block::CreakingHeartDormant
        || block == Block::CreakingHeartAwake) {{   // {TAG}
        const bool endGrain = face == static_cast<int>(BlockFace::Top)
            || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::CreakingHeartAwake) {{
            return endGrain ? TextureTile::CreakingHeartAwakeTop : TextureTile::CreakingHeartAwakeSide;
        }}
        if (block == Block::CreakingHeartDormant) {{
            return endGrain ? TextureTile::CreakingHeartDormantTop : TextureTile::CreakingHeartDormantSide;
        }}
        return endGrain ? TextureTile::CreakingHeartTop : TextureTile::CreakingHeartSide;
    }}
"""
    text = sub_once(text, r"(\n)(    if \(block == Block::PaleOakLog \|\| block == Block::StrippedPaleOakLog\) \{)",
                    lambda m: m.group(1) + mapping + m.group(2), "texture mapping")
    text = sub_once(
        text, r"(\nChunk::Chunk\(int chunkX, int chunkZ\))",
        lambda m: "\nstatic_assert(static_cast<int>(TextureTile::CreakingHeartAwakeTop)   // " + TAG + "\n"
        "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
        '              "Creaking Heart texture tiles exceed the block atlas");\n' + m.group(1), "static_assert")
    STAGED[chunk_cpp] = text
    print("Chunk.cpp: patched")

# =================================================================== Tools.cpp
tools = find_one("Tools.cpp", "BlockCategory blockCategory")
text = load(tools)
if TAG in text:
    print("Tools.cpp: already patched")
else:
    text = sub_once(text, r"(    if \(isLogBlock\(block\) \|\| block == Block::Chest \|\| block == Block::MangroveRoots)",
                    lambda m: "    if (block == Block::CreakingHeart || block == Block::CreakingHeartDormant\n"
                    "        || block == Block::CreakingHeartAwake) {   // " + TAG + ": an axe\n"
                    "        return BlockCategory::Wood;\n    }\n\n" + m.group(1), "wood category")
    text = sub_once(text, r"(    if \(isLogBlock\(block\)\) return 2\.0f;\n)",
                    lambda m: m.group(1) + "    if (block == Block::CreakingHeart || block == Block::CreakingHeartDormant\n"
                    "        || block == Block::CreakingHeartAwake) return 5.0f;   // " + TAG + "\n", "hardness")
    STAGED[tools] = text
    print("Tools.cpp: patched")

# =================================================================== Inventory.cpp
inv_cpp = find_one("Inventory.cpp", "craftItemDisplayName")
text = load(inv_cpp)
if TAG in text:
    print("Inventory.cpp: already patched")
else:
    text = sub_once(text, r"(\|\| type == Block::ClosedEyeblossom \|\| type == Block::OpenEyeblossom)",
                    lambda m: m.group(1) + "\n        || type == Block::CreakingHeart   // " + TAG, "isValidBlock")
    text = add_after(text, r'case Block::OpenEyeblossom: return "Open Eyeblossom";',
                     '\n    case Block::CreakingHeart:   // ' + TAG +
                     '\n    case Block::CreakingHeartDormant:'
                     '\n    case Block::CreakingHeartAwake: return "Creaking Heart";', "block names")
    STAGED[inv_cpp] = text
    print("Inventory.cpp: patched")

# =================================================================== BlockInteraction.cpp
interaction = find_one("BlockInteraction.cpp", "const Block dropped = actual == Block::Stone")
text = load(interaction)
if TAG in text:
    print("BlockInteraction.cpp: already patched")
else:
    text = sub_once(text, r"(        : actual == Block::LitFurnace \? Block::Furnace) : actual;",
                    lambda m: m.group(1) + "\n        : (actual == Block::CreakingHeartDormant\n"
                    "           || actual == Block::CreakingHeartAwake) ? Block::CreakingHeart   // " + TAG
                    + "\n        : actual;", "drop mapping")
    STAGED[interaction] = text
    print("BlockInteraction.cpp: patched")

# =================================================================== World.cpp: the heart in the trunk
world = find_one("World.cpp", "Column sampleColumn(")
text = load(world)
if TAG in text:
    print("World.cpp: already patched")
else:
    heart = """                // CREAKING_HEART: about one tree in ten has a creaking heart in its trunk, between
                // two logs (like Minecraft). It only changes a log into the heart.
                {
                    const std::uint32_t heartRoll =
                        seededHash(fieldSeed(seed, LeafSalt), worldX, surface + 77, worldZ);
                    if (heartRoll % 10U == 0U && trunkHeight >= 5) {
                        const int heartY = surface + 2
                            + static_cast<int>((heartRoll >> 8U) % static_cast<std::uint32_t>(trunkHeight - 3));
                        const int heartX = worldX + static_cast<int>((heartRoll >> 4U) & 1U) - minX;
                        const int heartZ = worldZ + static_cast<int>((heartRoll >> 5U) & 1U) - minZ;
                        if (inside(heartX, heartY, heartZ)) {
                            chunk.set(heartX, heartY, heartZ, Block::CreakingHeartDormant);
                        }
                    }
                }
"""
    text = sub_once(text, r"(                continue;\n            \}\n\n)(            if \(kind == TreeKind::DarkOak\) \{)",
                    lambda m: heart + m.group(1) + m.group(2), "heart in the pale oak trunk")
    STAGED[world] = text
    print("World.cpp: patched")

# =================================================================== atlas
gen = find_one("generate_atlas.py", "BLOCK_TILES")
layout = find_one("TextureAtlasLayout.hpp", "BlockRows")
gen_text = load(gen)
layout_text = load(layout)
if "creaking_heart.png" not in gen_text:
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
last_index, enum_total = enum_tile_index("CreakingHeartAwakeTop")
first_index, _ = enum_tile_index("CreakingHeartSide")
print(f"atlas block: {count} entries in BLOCK_TILES, {enum_total} tiles in TextureTile "
      f"(the creaking heart tiles are tiles {first_index}..{last_index})")
if count != last_index + 1:
    print("  WARNING: BLOCK_TILES and TextureTile do not have the same length. A tile is the picture at "
          "the SAME position in BLOCK_TILES, so tiles would show wrong pictures. Send this line to Claude.")
rows_needed = max(math.ceil(max(count, last_index + 1) / columns), int(py_match.group(1)), int(cpp_match.group(1)))
print(f"atlas block: {columns} columns -> {rows_needed} rows (python {py_match.group(1)}, C++ {cpp_match.group(1)})")
gen_text = gen_text[:py_match.start(1)] + str(rows_needed) + gen_text[py_match.end(1):]
cpp_match = re.search(r"constexpr int BlockRows = (\d+);", layout_text)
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
           if not (ROOT / "assets" / "textures" / "blocks" / Path(p).name).exists()]
if missing:
    print("\nTEXTURES STILL MISSING in assets/textures/blocks:")
    for name in missing:
        print("  ", name)
print("\nNext: regenerate the atlas, rebuild, create a NEW world (the hearts are in about 1 tree in 10):")
print("  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures")
