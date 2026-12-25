#!/usr/bin/env python3
"""HONEY_BLOCK: the honey block, sticky for pistons.

  * A full cube with the 3 textures honey_block_top / honey_block_side / honey_block_bottom
    (assets/textures/blocks). Breaking it drops itself. The test kit (HOPPER_KIT) tops you up to 4.
  * Pistons: a honey block drags the blocks around it (up to 12) exactly like a slime block, and
    honey and slime do NOT stick to each other (as in vanilla). This is one line in the piston code:
    your stickTogether() rule already says "two different sticky blocks do not stick".
  * Not yet: the recipe (vanilla needs 4 honey bottles, and there is no honey bottle item yet), and
    the walking effects (slowing, low jump, sliding down walls, soft landings): those live in the
    player physics code, which I have not seen.

Run from the project root:  python3 apply_honey_block.py [--root DIR]
Then:  cd assets/textures && python3 generate_atlas.py   and rebuild.
All-or-nothing. Backups: <file>.before_honey_block.
"""
import argparse
import math
import pathlib
import re
import shutil
import sys

TAG = "HONEY_BLOCK"
COLUMNS = 6
EDITS = {}
STATE = {}
FILES = (("honey_block_top.png", "Honey block top"),
         ("honey_block_side.png", "Honey block side"),
         ("honey_block_bottom.png", "Honey block bottom"))


def fail(message):
    raise SystemExit("apply_honey_block.py: " + message + "\nNothing was changed.")


def edit(name, old, new, expected=1):
    def apply(text):
        found = text.count(old)
        if found != expected:
            fail(f"{name}: anchor expected {expected}x, found {found}x:\n{old}")
        return text.replace(old, new)
    EDITS.setdefault(name, []).append(apply)


def fn_edit(name, function):
    EDITS.setdefault(name, []).append(function)


def close_last_enumerator(body, what):
    body = body.rstrip()
    lines = body.splitlines()
    last = lines[-1]
    if "//" in last:
        code, comment = last.split("//", 1)
        if not code.strip():
            fail(f"Chunk.hpp: the last line of the {what} enum is only a comment")
        if not code.rstrip().endswith(","):
            lines[-1] = code.rstrip() + ",   //" + comment
        return "\n".join(lines)
    return body if body.endswith(",") else body + ","


def block_enum(text):
    marker = '\n};\n#include "ShapedBlocks.hpp"'
    end = text.find(marker)
    if end < 0:
        fail('Chunk.hpp: the end of the Block enum (before #include "ShapedBlocks.hpp") not found')
    body = close_last_enumerator(text[:end], "Block")
    body += "\n    // HONEY_BLOCK: sticky for pistons, but not to slime blocks\n    HoneyBlock"
    text = body + text[end:]
    count_pattern = re.compile(
        r"(inline constexpr std::size_t BlockCount =\s*static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)")
    if len(count_pattern.findall(text)) != 1:
        fail("Chunk.hpp: the BlockCount definition was not found exactly once")
    return count_pattern.sub(r"\g<1>HoneyBlock\g<2>   // HONEY_BLOCK", text, count=1)


def next_tile_id(body):
    body = re.sub(r"/\*.*?\*/", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    value = -1
    for token in body.split(","):
        token = token.strip()
        if not token:
            continue
        if "=" in token:
            literal = token.split("=", 1)[1].strip()
            if not re.fullmatch(r"\d+", literal):
                fail(f"Chunk.hpp: a TextureTile value is not a plain number ({token!r})")
            value = int(literal)
        else:
            value += 1
    return value + 1


def tile_enum(text):
    start = text.find("enum class TextureTile")
    if start < 0:
        fail("Chunk.hpp: 'enum class TextureTile' not found")
    open_brace = text.find("{", start)
    end = text.find("\n};", open_brace)
    if open_brace < 0 or end < 0:
        fail("Chunk.hpp: the end of the TextureTile enum was not found")
    STATE["first_tile"] = next_tile_id(text[open_brace + 1:end])
    first = STATE["first_tile"]
    body = close_last_enumerator(text[:end], "TextureTile")
    body += (f"\n    // HONEY_BLOCK: atlas tiles {first}..{first + 2}\n"
             "    HoneyBlockTop, HoneyBlockSide, HoneyBlockBottom")
    return body + text[end:]


fn_edit("Chunk.hpp", block_enum)
fn_edit("Chunk.hpp", tile_enum)
edit("Chunk.cpp",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n"
     "    if (block == Block::HoneyBlock) {   // HONEY_BLOCK\n"
     "        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::HoneyBlockTop;\n"
     "        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::HoneyBlockBottom;\n"
     "        return TextureTile::HoneyBlockSide;\n"
     "    }\n")
edit("Redstone.cpp",
     "        const auto isStickyBlock = [](Block b) { return b == Block::SlimeBlock; };\n",
     "        // HONEY_BLOCK: honey sticks like slime; stickTogether() already keeps two different\n"
     "        // sticky blocks (slime and honey) apart\n"
     "        const auto isStickyBlock = [](Block b) { return b == Block::SlimeBlock || b == Block::HoneyBlock; };\n")
edit("Inventory.cpp",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n",
     "        || redstone::isHopper(type)   // HOPPER_BLOCK\n"
     "        || type == Block::HoneyBlock   // HONEY_BLOCK\n")
edit("Inventory.cpp",
     '    case Block::Chest: return "Chest";\n',
     '    case Block::Chest: return "Chest";\n'
     '    case Block::HoneyBlock: return "Honey Block";   // HONEY_BLOCK\n')
edit("main.cpp",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n",
     "        if (inventory.count(CraftItem::Chest) < 2)\n"
     "            inventory.add(CraftItem::Chest, 2 - inventory.count(CraftItem::Chest));\n"
     "        if (inventory.count(Block::HoneyBlock) < 4)   // HONEY_BLOCK\n"
     "            inventory.add(Block::HoneyBlock, 4 - inventory.count(Block::HoneyBlock));\n")


def find_file(root, name):
    direct = root / "src" / name
    if direct.is_file():
        return direct
    hits = [p for p in root.rglob(name) if p.is_file()
            and not any(part in ("tests", "tools", "build", "build_asan", "end", "nether", ".git")
                        for part in p.parts)]
    if len(hits) == 1:
        return hits[0]
    fail(f"could not find a unique {name} under {root} (found {len(hits)})")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()
    if "isHopper" not in find_file(root, "BlockStates.hpp").read_text(encoding="utf-8"):
        fail("BlockStates.hpp has no isHopper (the hopper patches carry the anchors)")
    atlas_py = root / "assets" / "textures" / "generate_atlas.py"
    layout = find_file(root, "TextureAtlasLayout.hpp")
    if not atlas_py.is_file():
        fail(f"{atlas_py} not found")
    for file_name, _ in FILES:
        if not (root / "assets" / "textures" / "blocks" / file_name).is_file():
            print(f"note: assets/textures/blocks/{file_name} is missing (the atlas will use a placeholder)")

    results = {}
    for name, functions in EDITS.items():
        path = find_file(root, name)
        text = path.read_text(encoding="utf-8")
        if TAG in text:
            print(f"{path}: already patched, skipping")
            continue
        for function in functions:
            text = function(text)
        results[path] = text
    if "first_tile" not in STATE:
        print("Chunk.hpp was already patched: the atlas files are left alone")
    else:
        first = STATE["first_tile"]
        atlas = atlas_py.read_text(encoding="utf-8")
        ids = [int(m) for m in re.findall(r"(?m)^\s*\((\d+),\s*\"", atlas)]
        if not ids or max(ids) + 1 != first:
            fail(f"tile ids disagree: the TextureTile enum has {first} tiles, but the explicit table in "
                 f"generate_atlas.py ends at {max(ids) if ids else None}. Send me generate_atlas.py "
                 "(run the earlier texture patches first if you have not).")
        table_end = "\n)\n\n# Item sprites are 16x16"
        if atlas.count(table_end) != 1:
            fail("generate_atlas.py: the end of the explicit tile table was not found exactly once")
        entries = f",\n    # {TAG}\n" + ",\n".join(
            f'    ({first + i}, "blocks/{file_name}", "{label}")'
            for i, (file_name, label) in enumerate(FILES))
        atlas = atlas.replace(table_end, entries + table_end)
        required = math.ceil((first + 3) / COLUMNS)
        rows_match = re.search(r"(?m)^(BLOCK_ROWS\s*=\s*)(\d+)", atlas)
        if rows_match is None:
            fail("generate_atlas.py: BLOCK_ROWS not found")
        note = ""
        if int(rows_match.group(2)) < required:
            atlas = atlas[:rows_match.start(2)] + str(required) + atlas[rows_match.end(2):]
            note += f" BLOCK_ROWS -> {required};"
        results[atlas_py] = atlas
        layout_text = layout.read_text(encoding="utf-8")
        layout_match = re.search(r"(constexpr int BlockRows = )(\d+)", layout_text)
        if layout_match is None:
            fail("TextureAtlasLayout.hpp: BlockRows not found")
        if int(layout_match.group(2)) < required:
            layout_text = (layout_text[:layout_match.start(2)] + str(required)
                           + layout_text[layout_match.end(2):])
            layout_text = layout_text.replace(f"BlockRows = {required};",
                                              f"BlockRows = {required};   // {TAG}", 1)
            results[layout] = layout_text
            note += f" BlockRows -> {required};"
        STATE["note"] = f"tiles {first}..{first + 2};{note or ' the atlas rows were already big enough.'}"

    for path, text in results.items():
        backup = path.with_name(path.name + ".before_honey_block")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    if STATE.get("note"):
        print(STATE["note"])
    print("Next: cd assets/textures && python3 generate_atlas.py ; rebuild")
    return 0


if __name__ == "__main__":
    sys.exit(main())
