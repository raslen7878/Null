#!/usr/bin/env python3
"""Build the standalone Nether block texture atlas."""

import argparse
import importlib.util
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
TEXTURE_DIR = Path(__file__).resolve().parent / "assets" / "textures"
TEXTURES = (
    ("block/netherrack.png", "Netherrack"),
    ("block/nether_quartz_ore.png", "Nether quartz ore"),
    ("block/soul_sand.png", "Soul sand"),
    ("block/bedrock.png", "Bedrock"),
    ("block/soul_soil.png", "Soul soil"),
    ("block/glowstone.png", "Glowstone"),
    ("block/nether_gold_ore.png", "Nether gold ore"),
    ("block/lava_still.png", "Lava (first animation frame)"),
    ("block/gravel.png", "Gravel"),
    ("block/basalt_side.png", "Basalt side"),
    ("block/basalt_top.png", "Basalt top and bottom"),
    ("block/blackstone.png", "Blackstone side"),
    ("block/blackstone_top.png", "Blackstone top and bottom"),
    ("block/warped_nylium.png", "Warped nylium top"),
    ("block/warped_nylium_side.png", "Warped nylium side"),
    ("block/warped_stem.png", "Warped stem side"),
    ("block/warped_stem_top.png", "Warped stem top and bottom"),
    ("block/warped_wart_block.png", "Warped wart block"),
    ("block/shroomlight.png", "Shroomlight"),
    ("block/warped_fungus.png", "Warped fungus"),
    ("block/warped_roots.png", "Warped roots"),
    ("block/nether_sprouts.png", "Nether sprouts"),
    ("block/twisting_vines.png", "Twisting vines tip"),
    ("block/twisting_vines_plant.png", "Twisting vines plant"),
    ("block/crimson_nylium.png", "Crimson nylium top"),
    ("block/crimson_nylium_side.png", "Crimson nylium side"),
    ("block/crimson_stem.png", "Crimson stem side"),
    ("block/crimson_stem_top.png", "Crimson stem top and bottom"),
    ("block/nether_wart_block.png", "Nether wart block"),
    ("block/crimson_fungus.png", "Crimson fungus"),
    ("block/crimson_roots.png", "Crimson roots"),
    ("block/ancient_debris_side.png", "Ancient debris side"),
    ("block/ancient_debris_top.png", "Ancient debris top and bottom"),
    ("block/magma.png", "Magma block (first animation frame)"),
    ("block/nether_bricks.png", "Nether bricks"),
    ("block/bone_block_side.png", "Bone block side"),
    ("block/bone_block_top.png", "Bone block top (axis end)"),
    ("block/spawner.png", "Blaze spawner cage"),
    *( (f"block/destroy_stage_{stage}.png", f"Destroy stage {stage}")
       for stage in range(10) ),
    # Soul fire animation: one tile per frame of the strip ("#frame" picks the frame).
    *( (f"block/soul_fire_0.png#{frame}", f"Soul fire frame {frame}")
       for frame in range(32) ),
    # NETHER_LAVA_ANIM: lava animation, 40 tiles (real frames and blended frames in between)
    *( (f"block/lava_still.png#lava{step}", f"Lava animation step {step}")
       for step in range(40) ),
)
TILE_SIZE = 16
PADDING = 2
CELL_SIZE = TILE_SIZE + PADDING * 2
ATLAS_COLUMNS = 5
ATLAS_ROWS = (len(TEXTURES) + ATLAS_COLUMNS - 1) // ATLAS_COLUMNS


def lava_frame(source, width, step):   # NETHER_LAVA_ANIM
    """Frame `step` of the animation: even steps are real frames, odd steps blend two frames.
    All frames are scaled to the same average brightness so the lava does not pulse."""
    count = len(source) // width
    frames = [source[i * width:(i + 1) * width] for i in range(count)]

    def mean(frame):
        total = 0
        for row in frame:
            for x in range(width):
                total += row[x * 4] + row[x * 4 + 1] + row[x * 4 + 2]
        return total / (width * width * 3.0)

    means = [mean(frame) for frame in frames]
    target = sum(means) / len(means)

    def scaled(index):
        factor = target / means[index] if means[index] > 0 else 1.0
        rows = []
        for row in frames[index]:
            out = bytearray(row)
            for x in range(width):
                for c in range(3):
                    out[x * 4 + c] = min(255, int(round(row[x * 4 + c] * factor)))
            rows.append(out)
        return rows

    base = (step // 2) % count
    first = scaled(base)
    if step % 2 == 0:
        return first
    second = scaled((base + 1) % count)
    return [bytearray((a + b) // 2 for a, b in zip(r1, r2)) for r1, r2 in zip(first, second)]


def atlas_tools():
    generator_path = ROOT / "assets" / "textures" / "generate_atlas.py"
    spec = importlib.util.spec_from_file_location("project_atlas_generator", generator_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Could not load shared PNG utilities from {generator_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def build_atlas(output_path):
    png = atlas_tools()
    width = ATLAS_COLUMNS * CELL_SIZE
    rows = [bytearray(width * 4) for _ in range(ATLAS_ROWS * CELL_SIZE)]

    for tile_index, (relative_path, label) in enumerate(TEXTURES):
        relative_path, _, frame_text = relative_path.partition("#")
        lava_step = int(frame_text[4:]) if frame_text.startswith("lava") else None
        frame_index = (int(frame_text) if frame_text and lava_step is None else 0)
        source_path = TEXTURE_DIR / relative_path
        if not source_path.is_file():
            raise FileNotFoundError(f"Missing Nether texture: {source_path}")
        source = png.read_rgba_png(source_path)
        source_width = len(source[0]) // 4
        if lava_step is not None and len(source) > source_width:
            source = lava_frame(source, source_width, lava_step)
        elif len(source) > source_width:
            # Animated textures are a vertical strip of frames: keep the wanted one
            # (the first unless the path says "#frame").
            first_row = min(frame_index * source_width, len(source) - source_width)
            source = source[first_row:first_row + source_width]
        tile = png._resize_nearest(source, source_width, len(source), TILE_SIZE)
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
        default=Path("nether_atlas.png"),
        help="output path for the Nether block atlas",
    )
    arguments = parser.parse_args()
    build_atlas(arguments.output)


if __name__ == "__main__":
    main()
