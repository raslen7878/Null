#!/usr/bin/env python3
"""TRAPPED_CHEST_TEXTURES: the trapped chest gets its own look (entity/chest/trapped.png).

  * Chunk.hpp           : 3 new block tiles (TrappedChestTop / Side / Front) at the end of TextureTile
  * Chunk.cpp           : the trapped chest uses them (top, side, front like the chest)
  * generate_atlas.py   : the 3 tiles are cut from entity/chest/trapped.png exactly like the chest is
                          cut from normal.png; BLOCK_ROWS is raised only if the tiles do not fit
  * TextureAtlasLayout.hpp : BlockRows raised only if the tiles do not fit

The tile ids are COUNTED from the enum and compared with the ids in generate_atlas.py: if they
disagree the script stops (a wrong id would paint another block's texture).

Put the sheet first:   cp trapped.png assets/textures/entity/chest/
Run from the project root, AFTER apply_trapped_chest.py:   python3 apply_trapped_textures.py [--root DIR]
Then:  cd assets/textures && python3 generate_atlas.py   and rebuild.
All-or-nothing. Backups: <file>.before_trapped_textures.
"""
import argparse
import math
import pathlib
import re
import shutil
import sys

TAG = "TRAPPED_CHEST_TEXTURES"
NEW_TILES = ("TrappedChestTop", "TrappedChestSide", "TrappedChestFront")
COLUMNS = 6


def fail(message):
    raise SystemExit("apply_trapped_textures.py: " + message + "\nNothing was changed.")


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


def tile_enum_bounds(text):
    start = text.find("enum class TextureTile")
    if start < 0:
        fail("Chunk.hpp: 'enum class TextureTile' not found")
    open_brace = text.find("{", start)
    end = text.find("\n};", open_brace)
    if open_brace < 0 or end < 0:
        fail("Chunk.hpp: the end of the TextureTile enum was not found")
    return open_brace + 1, end


def count_enumerators(body):
    """The id the NEXT enumerator would get (handles `Name = 548` style explicit values)."""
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
                fail(f"Chunk.hpp: a TextureTile value is not a plain number ({token!r}); cannot count the ids")
            value = int(literal)
        else:
            value += 1
    return value + 1


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", default=".")
    root = pathlib.Path(parser.parse_args().root).resolve()

    chunk_hpp = find_file(root, "Chunk.hpp")
    chunk_cpp = find_file(root, "Chunk.cpp")
    layout = find_file(root, "TextureAtlasLayout.hpp")
    atlas_py = root / "assets" / "textures" / "generate_atlas.py"
    if not atlas_py.is_file():
        fail(f"{atlas_py} not found")

    texts = {p: p.read_text(encoding="utf-8") for p in (chunk_hpp, chunk_cpp, layout, atlas_py)}
    for path, text in texts.items():
        if TAG in text:
            print(f"{path}: already patched, nothing to do")
            return 0
    if "TrappedChest" not in texts[chunk_hpp]:
        fail("apply_trapped_chest.py has not been run (Chunk.hpp has no TrappedChest)")

    # ------------------------------------------------------------ Chunk.hpp
    hpp = texts[chunk_hpp]
    body_start, end = tile_enum_bounds(hpp)
    first_id = count_enumerators(hpp[body_start:end])
    body = hpp[:end].rstrip()
    if "//" in body.splitlines()[-1]:
        fail("Chunk.hpp: the last TextureTile enumerator has a comment on its line")
    if not body.endswith(","):
        body += ","
    body += (f"\n    // {TAG}: atlas tiles {first_id}..{first_id + 2} (entity/chest/trapped.png)\n"
             f"    {', '.join(NEW_TILES)}")
    texts[chunk_hpp] = body + hpp[end:]

    # ------------------------------------------------------------ generate_atlas.py
    atlas = texts[atlas_py]
    ids = [int(m) for m in re.findall(r"(?m)^\s*\((\d+),\s*\"", atlas)]
    table_next = max(ids) + 1 if ids else None
    if table_next != first_id:
        fail(f"tile ids disagree: the TextureTile enum has {first_id} tiles (the next id is "
             f"{first_id}) but the explicit table in generate_atlas.py ends at {table_next - 1 if table_next else None}. "
             "Send me both files' ends.")
    table_end = '\n)\n\n# Item sprites are 16x16'
    if atlas.count(table_end) != 1:
        fail("generate_atlas.py: the end of the explicit tile table was not found exactly once")
    entries = (f',\n    # {TAG}: cut from entity/chest/trapped.png like the chest\n'
               f'    ({first_id}, "composite:trapped_top", "Trapped chest top"),\n'
               f'    ({first_id + 1}, "composite:trapped_side", "Trapped chest side"),\n'
               f'    ({first_id + 2}, "composite:trapped_front", "Trapped chest front")')
    atlas = atlas.replace(table_end, entries + table_end)
    old_sheet = ('    sheet_path = resolve_tile_path(source_dir, "entity/chest/normal.png")\n'
                 '    if sheet_path is None:\n'
                 '        print("note: entity/chest/normal.png is missing, drawing a brown chest placeholder")\n')
    new_sheet = ('    sheet_name = "normal"\n'
                 '    if part.startswith("trapped_"):   # TRAPPED_CHEST_TEXTURES: same layout, another sheet\n'
                 '        sheet_name = "trapped"\n'
                 '        part = "chest_" + part[len("trapped_"):]\n'
                 '    sheet_path = resolve_tile_path(source_dir, f"entity/chest/{sheet_name}.png")\n'
                 '    if sheet_path is None:\n'
                 '        print(f"note: entity/chest/{sheet_name}.png is missing, drawing a brown chest placeholder")\n')
    if atlas.count(old_sheet) != 1:
        fail("generate_atlas.py: the chest sheet lookup was not found exactly once")
    atlas = atlas.replace(old_sheet, new_sheet)
    required_rows = math.ceil((first_id + 3) / COLUMNS)
    rows_match = re.search(r"(?m)^(BLOCK_ROWS\s*=\s*)(\d+)", atlas)
    if rows_match is None:
        fail("generate_atlas.py: BLOCK_ROWS not found")
    note = ""
    if int(rows_match.group(2)) < required_rows:
        atlas = atlas[:rows_match.start(2)] + str(required_rows) + atlas[rows_match.end(2):]
        note += f" BLOCK_ROWS -> {required_rows};"
    texts[atlas_py] = atlas

    # ------------------------------------------------------------ TextureAtlasLayout.hpp
    layout_text = texts[layout]
    layout_match = re.search(r"(constexpr int BlockRows = )(\d+)", layout_text)
    if layout_match is None:
        fail("TextureAtlasLayout.hpp: BlockRows not found")
    if int(layout_match.group(2)) < required_rows:
        layout_text = (layout_text[:layout_match.start(2)] + str(required_rows)
                       + layout_text[layout_match.end(2):])
        layout_text = layout_text.replace(f"BlockRows = {required_rows};",
                                          f"BlockRows = {required_rows};   // {TAG}", 1)
        note += f" BlockRows -> {required_rows};"
    texts[layout] = layout_text

    # ------------------------------------------------------------ Chunk.cpp
    cpp = texts[chunk_cpp]
    old = "    if (block == Block::Chest || redstone::isTrappedChest(block)) {   // TRAPPED_CHEST: chest tiles for now\n"
    new = ("    if (redstone::isTrappedChest(block)) {   // TRAPPED_CHEST_TEXTURES\n"
           "        if (face == static_cast<int>(BlockFace::Top)\n"
           "            || face == static_cast<int>(BlockFace::Bottom)) {\n"
           "            return TextureTile::TrappedChestTop;\n"
           "        }\n"
           "        return face == static_cast<int>(BlockFace::Front) ? TextureTile::TrappedChestFront\n"
           "                                                          : TextureTile::TrappedChestSide;\n"
           "    }\n"
           "    if (block == Block::Chest) {\n")
    if cpp.count(old) != 1:
        fail("Chunk.cpp: the trapped chest line from apply_trapped_chest.py was not found exactly once")
    texts[chunk_cpp] = cpp.replace(old, new)

    for path, text in texts.items():
        backup = path.with_name(path.name + ".before_trapped_textures")
        if not backup.exists():
            shutil.copy2(path, backup)
        path.write_text(text, encoding="utf-8")
        print(f"patched {path}")
    print(f"tiles {first_id}..{first_id + 2};{note or ' the atlas rows were already big enough.'}")
    print("Next: cp trapped.png assets/textures/entity/chest/ ; cd assets/textures && python3 generate_atlas.py ; rebuild")
    return 0


if __name__ == "__main__":
    sys.exit(main())
