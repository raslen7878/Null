#!/usr/bin/env python3
"""WATER_TILE: water block id + atlas tile (first frame of water_still.png, tinted).

Usage: python3 tools/apply_water_tile.py   (project root)
Idempotent; makes *.before_water_tile backups first.
"""
import shutil
import sys
from pathlib import Path

MARK = "WATER_TILE"

PREPARE = '''# WATER_TILE: water_still.png is an animated strip (16x16 frames stacked
# vertically) in grey. Keep the first frame, tint it blue and make it translucent.
WATER_TINT = (63, 118, 228)
WATER_ALPHA = 190


def prepare_tile(relative_path, rows):
    if not relative_path.endswith("water_still.png"):
        return rows
    width = len(rows[0]) // 4
    if len(rows) > width and len(rows) % width == 0:
        rows = rows[:width]
    if not _is_grey(rows):
        return rows
    out_rows = []
    for row in rows:
        out = bytearray(row)
        for i in range(0, len(out), 4):
            for channel in range(3):
                out[i + channel] = out[i + channel] * WATER_TINT[channel] // 255
            out[i + 3] = WATER_ALPHA
        out_rows.append(out)
    print("note: water_still.png first frame tinted blue")
    return out_rows


def build_atlas('''

EDITS = {
    "assets/textures/generate_atlas.py": [
        ('    ("plants/sunflower_top.png", "Sunflower top"),\n)',
         '    ("plants/sunflower_top.png", "Sunflower top"),\n'
         '    ("blocks/water_still.png", "Water"),\n)'),
        ("def build_atlas(", PREPARE),
        ("                rgba = tint_if_grey(relative_path, read_rgba_png(path))",
         "                rgba = prepare_tile(relative_path, tint_if_grey(\n"
         "                    relative_path, read_rgba_png(path)))"),
    ],
    "src/Chunk.hpp": [
        ("    SnowLayer = 74\n};",
         "    SnowLayer = 74,\n    // WATER_TILE: inert until generation/meshing use it.\n    Water = 75\n};"),
        ("    SunflowerBottom,\n    SunflowerTop\n};",
         "    SunflowerBottom,\n    SunflowerTop,\n    Water\n};"),
    ],
    "src/Chunk.cpp": [
        ("    if (block == Block::SnowLayer) return TextureTile::SnowBlock;   // BIOME_SNOW_LAYER\n",
         "    if (block == Block::SnowLayer) return TextureTile::SnowBlock;   // BIOME_SNOW_LAYER\n"
         "    if (block == Block::Water) return TextureTile::Water;           // WATER_TILE\n"),
    ],
    "src/WorldSave.cpp": [
        ("static_cast<std::uint8_t>(Block::SnowLayer);",
         "static_cast<std::uint8_t>(Block::Water);   // WATER_TILE"),
    ],
}


def main():
    texts = {}
    for name, edits in EDITS.items():
        path = Path(name)
        if not path.exists():
            print("ERROR: missing", name, "(run from the project root)")
            return 1
        texts[name] = path.read_text()
    if any(MARK in text for text in texts.values()):
        print("Already applied, nothing to do.")
        return 0
    if not list(Path("assets/textures").rglob("water_still.png")):
        print("ERROR: water_still.png not found under assets/textures")
        return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:60])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_water_tile")
        if not backup.exists():
            shutil.copy2(name, backup)
            print("Backup:", backup)
    for name, edits in EDITS.items():
        text = texts[name]
        for old, new in edits:
            text = text.replace(old, new, 1)
        Path(name).write_text(text)
    for name in EDITS:
        if MARK not in Path(name).read_text():
            for other in EDITS:
                shutil.copy2(other + ".before_water_tile", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Water tile and block id added.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
