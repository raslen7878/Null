#!/usr/bin/env python3
"""Cut the three bell block tiles out of entity/bell/bell_body.png."""
from pathlib import Path
from generate_atlas import read_rgba_png, write_png

HERE = Path(__file__).resolve().parent
skin = read_rgba_png(HERE / "entity/bell/bell_body.png")


def tile(name, *pieces):
    rows = [bytearray(16 * 4) for _ in range(16)]
    for sx, sy, w, h, dx, dy in pieces:
        for y in range(h):
            rows[dy + y][dx * 4:(dx + w) * 4] = skin[sy + y][sx * 4:(sx + w) * 4]
    write_png(HERE / "blocks" / name, [bytes(r) for r in rows], 16)
    print("wrote blocks/" + name)


tile("bell_side.png", (0, 6, 6, 7, 5, 3), (0, 21, 8, 2, 4, 10))
tile("bell_top.png", (8, 13, 8, 8, 4, 4), (6, 0, 6, 6, 5, 5))
tile("bell_bottom.png", (16, 13, 8, 8, 4, 4))
