#!/usr/bin/env python3
"""apply_end_ladder_rotate.py - turns the ladder texture a quarter turn in the End atlas.

    python3 apply_end_ladder_rotate.py

In your ladder.png the rails run sideways, so on the ladder they lay down and the rungs stand up.
end/generate_atlas.py now rotates that one tile when it builds the atlas. The number of quarter
turns (clockwise) is LADDER_QUARTER_TURNS at the top of generate_atlas.py: 1 or 3 if it is still
wrong (3 = the other way), 0 = no rotation. Rebuild afterwards (the atlas is regenerated).
Backup: generate_atlas.py.before_end_ladder_rotate
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ROOT = ROOT if (ROOT / "end").is_dir() else ROOT.parent
path = ROOT / "end" / "generate_atlas.py"

HELPER = '''# The ladder texture is turned this many quarter turns clockwise (0..3) when the atlas is built.
LADDER_QUARTER_TURNS = 1


def rotate_tile(tile, quarter_turns):
    """Rotates a square RGBA tile (a list of rows) by quarter turns clockwise."""
    size = len(tile)
    for _ in range(quarter_turns % 4):
        tile = [bytearray(b"".join(bytes(tile[size - 1 - x][y * 4:y * 4 + 4]) for x in range(size)))
                for y in range(size)]
    return tile


'''
ANCHOR = "def build_atlas(output_path):\n"
OLD = "            tile = png._resize_nearest(source, source_width, len(source), TILE_SIZE)\n"
NEW = OLD + ('            if relative_path == "block/ladder.png":\n'
             "                tile = rotate_tile(tile, LADDER_QUARTER_TURNS)\n")

text = path.read_text(encoding="utf-8")
if "LADDER_QUARTER_TURNS" in text:
    raise SystemExit("already patched")
if text.count(ANCHOR) != 1 or text.count(OLD) != 1:
    raise SystemExit("generate_atlas.py has a different layout than expected - nothing written")
backup = path.with_name(path.name + ".before_end_ladder_rotate")
if not backup.exists():
    shutil.copy2(path, backup)
text = text.replace(ANCHOR, HELPER + ANCHOR, 1).replace(OLD, NEW, 1)
path.write_text(text, encoding="utf-8")
print(f"patched {path}")
