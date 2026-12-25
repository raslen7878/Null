#!/usr/bin/env python3
"""Build the standalone End block texture atlas."""

import argparse
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEXTURE_DIR = Path(__file__).resolve().parent / "assets" / "textures"
TEXTURES = (
    ("block/end_stone.png", "End stone"),
    ("block/obsidian.png", "Obsidian"),
    ("block/bedrock.png", "Bedrock"),
    ("block/chorus_plant.png", "Chorus plant"),
    ("block/chorus_flower.png", "Chorus flower"),
    ("block/chorus_flower_dead.png", "Chorus flower (grown)"),
    ("block/purpur_block.png", "Purpur block"),
    ("block/purpur_pillar.png", "Purpur pillar"),
    ("block/purpur_pillar_top.png", "Purpur pillar top"),
    ("block/end_stone_bricks.png", "End stone bricks"),
    ("block/magenta_stained_glass.png", "Magenta stained glass"),
    ("block/end_rod.png", "End rod"),
    ("composite:chest_left_top", "Chest left top"),
    ("composite:chest_left_side", "Chest left side"),
    ("composite:chest_left_front", "Chest left front"),
    ("composite:chest_right_top", "Chest right top"),
    ("composite:chest_right_side", "Chest right side"),
    ("composite:chest_right_front", "Chest right front"),
    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
    ("block/ladder.png", "Ladder"),
)
TILE_SIZE = 16
PADDING = 2
CELL_SIZE = TILE_SIZE + PADDING * 2
ATLAS_COLUMNS = 5
ATLAS_ROWS = (len(TEXTURES) + ATLAS_COLUMNS - 1) // ATLAS_COLUMNS


def atlas_tools():
    generator_path = ROOT / "assets" / "textures" / "generate_atlas.py"
    spec = importlib.util.spec_from_file_location("project_atlas_generator", generator_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load shared PNG utilities from {generator_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def chest_source():
    for candidate in (TEXTURE_DIR / "block" / "normal.png",
                      ROOT / "assets" / "textures" / "entity" / "chest" / "normal.png"):
        if candidate.is_file():
            return candidate
    raise FileNotFoundError("Missing chest texture normal.png (end/assets/textures/block/ "
                            "or assets/textures/entity/chest/)")


def read_sheet(png, path):
    try:
        return png.read_rgba_png(path)
    except Exception:   # e.g. a palette PNG the shared reader cannot open
        from PIL import Image
        image = Image.open(path).convert("RGBA")
        return [bytearray(image.tobytes()[y * image.width * 4:(y + 1) * image.width * 4])
                for y in range(image.height)]


def chest_tile(png, part, side):
    """Tiles of the single chest texture (64x64, vanilla layout). `side` is unused."""
    sheet = read_sheet(png, chest_source())

    def crop(x, y, width, height):
        return [bytearray(sheet[y + row][x * 4:(x + width) * 4]) for row in range(height)]

    if part == "top":
        # left_top = lid top, right_top = underside of the chest
        rows = crop(14, 0, 14, 14) if side == "left" else crop(28, 19, 14, 14)
        return png._resize_nearest(rows, 14, 14, TILE_SIZE)
    # lid (5 rows) on top of the body (10 rows); the latch is baked into column 42
    if part == "front" and side == "left":
        rows = crop(42, 14, 14, 5) + crop(42, 33, 14, 10)     # front, with the latch
        latch = crop(1, 1, 2, 4)
        for y in range(4):
            for x in range(2):
                pixel = latch[y][x * 4:x * 4 + 4]
                if pixel[3] > 0:
                    rows[3 + y][(6 + x) * 4:(6 + x) * 4 + 4] = pixel
    elif part == "front":
        rows = crop(14, 14, 14, 5) + crop(14, 33, 14, 10)     # back
    else:
        rows = crop(0, 14, 14, 5) + crop(0, 33, 14, 10)       # side
    return png._resize_nearest(rows, 14, 15, TILE_SIZE)


# The ladder texture is turned this many quarter turns clockwise (0..3) when the atlas is built.
LADDER_QUARTER_TURNS = 1


def rotate_tile(tile, quarter_turns):
    """Rotates a square RGBA tile (a list of rows) by quarter turns clockwise."""
    size = len(tile)
    for _ in range(quarter_turns % 4):
        tile = [bytearray(b"".join(bytes(tile[size - 1 - x][y * 4:y * 4 + 4]) for x in range(size)))
                for y in range(size)]
    return tile


def build_atlas(output_path):
    png = atlas_tools()
    width = ATLAS_COLUMNS * CELL_SIZE
    rows = [bytearray(width * 4) for _ in range(ATLAS_ROWS * CELL_SIZE)]

    for tile_index, (relative_path, label) in enumerate(TEXTURES):
        if relative_path.startswith("composite:chest_"):
            _, side, part = relative_path.split("_")
            tile = chest_tile(png, part, side)
            source_path = chest_source()
        else:
            source_path = TEXTURE_DIR / relative_path
            if not source_path.is_file():
                raise FileNotFoundError(f"Missing End texture: {source_path}")
            source = read_sheet(png, source_path)
            source_width = len(source[0]) // 4
            if len(source) > source_width:
                # Animated textures are a vertical strip of frames: keep the first.
                source = source[:source_width]
            tile = png._resize_nearest(source, source_width, len(source), TILE_SIZE)
            if relative_path == "block/ladder.png":
                tile = rotate_tile(tile, LADDER_QUARTER_TURNS)
        origin_x = (tile_index % ATLAS_COLUMNS) * CELL_SIZE + PADDING
        origin_y = (tile_index // ATLAS_COLUMNS) * CELL_SIZE + PADDING
        for y in range(-PADDING, TILE_SIZE + PADDING):
            source_y = min(max(y, 0), TILE_SIZE - 1)
            for x in range(-PADDING, TILE_SIZE + PADDING):
                source_x = min(max(x, 0), TILE_SIZE - 1)
                target = (origin_x + x) * 4
                rows[origin_y + y][target:target + 4] = (
                    tile[source_y][source_x * 4:source_x * 4 + 4]
                )
        print(f"{label}: {source_path}")

    png.write_png(output_path, rows, width)
    print(f"Wrote {output_path} ({width}x{len(rows)}, RGBA)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("end_atlas.png"),
        help="output path for the End block atlas",
    )
    arguments = parser.parse_args()
    build_atlas(arguments.output)


if __name__ == "__main__":
    main()
