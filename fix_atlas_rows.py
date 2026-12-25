#!/usr/bin/env python3
"""fix_atlas_rows.py - makes the atlas row counts big enough for all tiles, and equal in
generate_atlas.py and TextureAtlasLayout.hpp (a mismatch there distorts every texture).

Usage:  python3 fix_atlas_rows.py [generate_atlas.py] [TextureAtlasLayout.hpp]
Default paths are searched under the current folder. Backups: *.before_rows
Afterwards run again:  python3 assets/textures/generate_atlas.py --source-dir assets/textures --output-dir assets/textures
"""
import importlib.util
import math
import re
import sys
from pathlib import Path


def find(name, args, index):
    if len(args) > index:
        return Path(args[index])
    hits = [p for p in Path.cwd().rglob(name)
            if p.is_file() and ".before_" not in p.name
            and not any(part.startswith("build") for part in p.relative_to(Path.cwd()).parts)]
    if len(hits) != 1:
        sys.exit(f"Give the path of {name} explicitly (found {len(hits)}).")
    return hits[0]


gen_path = find("generate_atlas.py", sys.argv[1:], 0)
layout_path = find("TextureAtlasLayout.hpp", sys.argv[1:], 1)
gen = gen_path.read_text(encoding="utf-8")
layout = layout_path.read_text(encoding="utf-8")


def tile_count(name, columns_name):
    """Number of tiles in a table, taken from the real module, else by counting lines."""
    try:
        spec = importlib.util.spec_from_file_location("gen_atlas_probe", gen_path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return len(getattr(module, name))
    except Exception:
        start = re.search(rf"^{name} = \(", gen, re.M)
        end = gen.index("\n)\n", start.end())
        return len(re.findall(r'^\s*\("', gen[start.end():end], re.M))


def number(pattern, text, label):
    match = re.search(pattern, text, re.M)
    if match is None:
        sys.exit(f"{label} not found")
    return match


report = []
for kind, tiles_name, py_rows, py_cols, cpp_rows in (
        ("block", "BLOCK_TILES", "BLOCK_ROWS", "BLOCK_COLUMNS", "BlockRows"),
        ("ui", "UI_TILES", "UI_ROWS", "UI_COLUMNS", "UiRows")):
    count = tile_count(tiles_name, py_cols)
    columns = int(number(rf"^{py_cols} = (\d+)", gen, py_cols).group(1))
    py_match = number(rf"^{py_rows} = (\d+)", gen, py_rows)
    cpp_match = number(rf"constexpr int {cpp_rows} = (\d+);", layout, cpp_rows)
    current_py, current_cpp = int(py_match.group(1)), int(cpp_match.group(1))
    needed = math.ceil(count / columns)
    rows = max(needed, current_py, current_cpp)
    report.append(f"{kind}: {count} tiles, {columns} columns -> need {needed} rows; "
                  f"python had {current_py}, C++ had {current_cpp}, now {rows}")
    gen = gen[:py_match.start(1)] + str(rows) + gen[py_match.end(1):]
    cpp_match = number(rf"constexpr int {cpp_rows} = (\d+);", layout, cpp_rows)
    layout = layout[:cpp_match.start(1)] + str(rows) + layout[cpp_match.end(1):]

print("\n".join(report))
for path, text in ((gen_path, gen), (layout_path, layout)):
    original = path.read_text(encoding="utf-8")
    if text != original:
        backup = path.with_name(path.name + ".before_rows")
        if not backup.exists():
            backup.write_text(original, encoding="utf-8")
        path.write_text(text, encoding="utf-8")
        print("updated", path)
    else:
        print("unchanged", path)
