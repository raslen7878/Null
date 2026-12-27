#!/usr/bin/env python3
"""Run from the project root. Re-packs ui_atlas.png from 6 to 8 columns (same tiles, same order),
so it fits GPUs limited to 8192 pixels, and updates the column/row constants. Keeps .bak copies."""
import math
import re
import shutil
import struct
import sys
import zlib
from pathlib import Path

PNG = Path("assets/textures/ui_atlas.png")
CELL, OLD, NEW = 36, 6, 8


def read_png(path):
    data = path.read_bytes()
    pos, idat, header = 8, b"", None
    while pos < len(data):
        length, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + length]
        if kind == b"IHDR":
            header = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + length
    width, height, depth, color, _, _, interlace = header
    if (depth, color, interlace) != (8, 6, 0):
        sys.exit("unexpected PNG format")
    raw, stride = zlib.decompress(idat), width * 4
    rows, prev = [], bytearray(stride)
    for y in range(height):
        start = y * (stride + 1)
        kind, line = raw[start], bytearray(raw[start + 1:start + 1 + stride])
        for i in range(stride):
            a = line[i - 4] if i >= 4 else 0
            b = prev[i]
            c = prev[i - 4] if i >= 4 else 0
            if kind == 1:
                line[i] = (line[i] + a) & 255
            elif kind == 2:
                line[i] = (line[i] + b) & 255
            elif kind == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif kind == 4:
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        rows.append(bytes(line))
        prev = line
    return width, height, rows


def write_png(path, width, rows):
    def chunk(kind, body):
        return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
    raw = b"".join(b"\0" + row for row in rows)
    path.write_bytes(b"\x89PNG\r\n\x1a\n"
                     + chunk(b"IHDR", struct.pack(">IIBBBBB", width, len(rows), 8, 6, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))


def main():
    width, height, rows = read_png(PNG)
    if width != OLD * CELL or height % CELL:
        sys.exit(f"{PNG} is {width}x{height}, expected width {OLD * CELL}: nothing changed")
    tiles = OLD * height // CELL
    new_rows = math.ceil(tiles / NEW)
    out = [bytearray(NEW * CELL * 4) for _ in range(new_rows * CELL)]
    size = CELL * 4
    for t in range(tiles):
        for y in range(CELL):
            source = rows[t // OLD * CELL + y][t % OLD * size:(t % OLD + 1) * size]
            out[t // NEW * CELL + y][t % NEW * size:(t % NEW + 1) * size] = source
    edits = [(Path("src/TextureAtlasLayout.hpp"), "UiColumns", "UiRows"),
             (Path("assets/textures/generate_atlas.py"), "UI_COLUMNS", "UI_ROWS")]
    texts = []
    for path, columns, row_name in edits:
        text = path.read_text(encoding="utf-8")
        text, a = re.subn(rf"\b({columns} = )\d+", rf"\g<1>{NEW}", text, count=1)
        text, b = re.subn(rf"\b({row_name} = )\d+", rf"\g<1>{new_rows}", text, count=1)
        if not (a and b):
            sys.exit(f"constants not found in {path}: nothing changed")
        texts.append((path, text))
    for path in [PNG] + [p for p, _ in texts]:
        shutil.copy(path, str(path) + ".bak")
    write_png(PNG, NEW * CELL, [bytes(r) for r in out])
    for path, text in texts:
        path.write_text(text, encoding="utf-8")
    print(f"ui_atlas.png: {width}x{height} -> {NEW * CELL}x{new_rows * CELL}")


if __name__ == "__main__":
    main()
