#!/usr/bin/env python3
"""PLATE_TEXTURE_FIX (v2): the *_pressure_plate.png files are small 3D RENDERS of a plate on a transparent
background (an item picture), not flat textures, so they can never look right on a block.
This patch makes generate_atlas.py build each pressure-plate tile from the FLAT block texture of its material:
  oak..pale oak / bamboo / crimson / warped -> <wood>_planks.png, stone -> stone.png,
  polished blackstone -> polished_blackstone.png, light weighted -> gold_block.png, heavy weighted -> iron_block.png.
If such a file is missing it falls back to cropping + averaging the render (an opaque 16x16 tile).
Edits assets/textures/generate_atlas.py only (also upgrades the first version of this patch if you applied it).
After it run:  python3 assets/textures/generate_atlas.py  and rebuild.
Run from the project root. --dry-run supported. Idempotent (marker PLATE_TEXTURE_FIX_V2).
Backup: generate_atlas.py.before_plate_fix (kept from the first run if it exists)."""
import sys
from pathlib import Path

MARK = "PLATE_TEXTURE_FIX"
MARK2 = "PLATE_TEXTURE_FIX_V2"
DRY = "--dry-run" in sys.argv
ANCHOR = "def prepare_tile(relative_path, rows):\n"

SOLID = f'''def _solid_plate_rows(rows, size=BLOCK_TILE_SIZE):   # {MARK}
    """Fallback: crop to the painted area, average down to size x size, fill holes."""
    height = len(rows)
    width = len(rows[0]) // 4
    painted = [(x, y) for y in range(height) for x in range(width) if rows[y][x * 4 + 3] > 0]
    if not painted:
        return rows
    left = min(x for x, _ in painted)
    right = max(x for x, _ in painted) + 1
    top = min(y for _, y in painted)
    bottom = max(y for _, y in painted) + 1
    totals = [0, 0, 0, 0]
    cells = []
    for ty in range(size):
        y0 = top + (bottom - top) * ty // size
        y1 = max(y0 + 1, top + (bottom - top) * (ty + 1) // size)
        row_cells = []
        for tx in range(size):
            x0 = left + (right - left) * tx // size
            x1 = max(x0 + 1, left + (right - left) * (tx + 1) // size)
            r = g = b = n = 0
            for y in range(y0, min(y1, height)):
                line = rows[y]
                for x in range(x0, min(x1, width)):
                    if line[x * 4 + 3] > 0:
                        r += line[x * 4]
                        g += line[x * 4 + 1]
                        b += line[x * 4 + 2]
                        n += 1
            if n:
                row_cells.append((r // n, g // n, b // n))
                totals[0] += r // n
                totals[1] += g // n
                totals[2] += b // n
                totals[3] += 1
            else:
                row_cells.append(None)
        cells.append(row_cells)
    mean = tuple(totals[i] // totals[3] for i in range(3)) if totals[3] else (128, 128, 128)
    out = []
    for row_cells in cells:
        line = bytearray()
        for cell in row_cells:
            line += bytes((*(cell or mean), 255))
        out.append(line)
    return out


'''

FLAT = f'''# {MARK2}: the pressure-plate pictures are item renders; use the flat texture of the material instead
_PLATE_SOURCES = {{
    "oak": ("oak_planks", "planks_oak"), "spruce": ("spruce_planks",), "birch": ("birch_planks",),
    "jungle": ("jungle_planks",), "acacia": ("acacia_planks",), "dark_oak": ("dark_oak_planks",),
    "mangrove": ("mangrove_planks",), "cherry": ("cherry_planks",), "pale_oak": ("pale_oak_planks",),
    "bamboo": ("bamboo_planks",), "crimson": ("crimson_planks",), "warped": ("warped_planks",),
    "polished_blackstone": ("polished_blackstone",), "stone": ("stone",),
    "light_weighted": ("gold_block",), "heavy_weighted": ("iron_block",),
}}


def _plate_from_block_texture(relative_path, rows):
    suffix = "_pressure_plate.png"
    name = Path(relative_path).name
    name = name[:-len(suffix)] if name.endswith(suffix) else ""
    for stem in _PLATE_SOURCES.get(name, ()):
        path = resolve_tile_path(DEFAULT_SOURCE_DIR, f"blocks/{{stem}}.png")
        if path is not None:
            return read_rgba_png(path)
    print(f"note: no flat texture found for {{relative_path}}, using the cropped render")
    return _solid_plate_rows(rows)


'''
INSERT = f'''    if "pressure_plate" in relative_path:   # {MARK2}
        return _plate_from_block_texture(relative_path, rows)
'''
OLD_INSERT = f'''    if "pressure_plate" in relative_path:   # {MARK}
        return _solid_plate_rows(rows)
'''

hits = [h for h in Path.cwd().rglob("generate_atlas.py") if h.parent.name == "textures" and ".before" not in h.name
        and not any(p.startswith("build") for p in h.parts) and "nether" not in h.parts]
if len(hits) != 1:
    sys.exit(f"{MARK2}: nothing changed. generate_atlas.py: {len(hits)} candidates - run from the project root.")
p = hits[0]
t = p.read_text(encoding="utf-8")
if MARK2 in t:
    sys.exit(f"{MARK2}: already applied, nothing to do.")
if "BLOCK_TILE_SIZE" not in t or "resolve_tile_path" not in t or "read_rgba_png" not in t:
    sys.exit(f"{MARK2}: nothing changed. generate_atlas.py has an unexpected shape.")
if OLD_INSERT in t:           # upgrade from the first version
    new = t.replace(OLD_INSERT, INSERT, 1).replace(ANCHOR, FLAT + ANCHOR, 1)
elif MARK in t:
    sys.exit(f"{MARK2}: nothing changed. The first version is applied but looks edited; restore "
             "generate_atlas.py.before_plate_fix and run this again.")
else:
    if t.count(ANCHOR) != 1:
        sys.exit(f"{MARK2}: nothing changed. prepare_tile anchor found {t.count(ANCHOR)} times (expected 1).")
    new = t.replace(ANCHOR, SOLID + FLAT + ANCHOR + INSERT, 1)
print(f"{'would change' if DRY else 'changed'}: {p}")
if not DRY:
    bk = p.with_name("generate_atlas.py.before_plate_fix")
    if not bk.exists():
        bk.write_bytes(p.read_bytes())
    p.write_text(new, encoding="utf-8")
print(f"{MARK2}: {'dry run only' if DRY else 'done'}.\nNow run:  python3 assets/textures/generate_atlas.py  then rebuild.")
