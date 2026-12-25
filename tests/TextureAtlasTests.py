#!/usr/bin/env python3
import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path


GENERATOR = Path(sys.argv[1]).resolve()
SOURCE_DIR = Path(sys.argv[2]).resolve()
sys.argv = sys.argv[:1]
SPEC = importlib.util.spec_from_file_location("generate_atlas", GENERATOR)
ATLAS = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(ATLAS)


class TextureAtlasTests(unittest.TestCase):
    def test_hud_uses_standard_hunger_and_empty_heart_sprites(self):
        for relative in (
            "gui/food_full.png",
            "gui/food_half.png",
            "gui/food_empty.png",
            "gui/heart_container.png",
            "gui/full_heart.png",
            "gui/half_heart.png",
        ):
            with self.subTest(texture=relative):
                rows = ATLAS.read_rgba_png(SOURCE_DIR / relative)
                self.assertEqual(len(rows), 9)
                self.assertEqual(len(rows[0]) // 4, 9)

    def test_local_png_color_formats_and_dimensions(self):
        for relative in (
            "blocks/grass_block_top.png",
            "blocks/grass_block_side.png",
            "blocks/dirt.png",
            "blocks/dirt_path.png",
            "blocks/oak_leaves.png",
            "blocks/crafting_table_top.png",
            "blocks/crafting_table_side.png",
            "blocks/crafting_table_front.png",
            "blocks/oak_planks.png",
            "items/stick.png",
            "gui/slot.png",
            "gui/button.png",
            "gui/button_highlighted.png",
            "gui/slot_craftable.png",
            "gui/slot_uncraftable.png",
        ):
            with self.subTest(texture=relative):
                rows = ATLAS.read_rgba_png(SOURCE_DIR / relative)
                self.assertTrue(rows)
                self.assertTrue(all(len(row) == len(rows[0]) for row in rows))
                self.assertEqual(len(rows[0]) % 4, 0)

        self.assertEqual(len(ATLAS.read_rgba_png(SOURCE_DIR / "gui/slot.png")), 18)
        self.assertEqual(len(ATLAS.read_rgba_png(SOURCE_DIR / "blocks/dirt.png")), 16)

    def test_generates_separate_padded_block_and_ui_atlases(self):
        with tempfile.TemporaryDirectory(prefix="mini_voxel_atlas_") as output:
            output_dir = Path(output)
            ATLAS.build_atlas(SOURCE_DIR, output_dir)

            block_atlas = ATLAS.read_rgba_png(output_dir / "atlas.png")
            ui_atlas = ATLAS.read_rgba_png(output_dir / "ui_atlas.png")
            self.assertEqual(
                (len(block_atlas[0]) // 4, len(block_atlas)),
                (ATLAS.BLOCK_COLUMNS * (ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2),
                 ATLAS.BLOCK_ROWS * (ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2)),
            )
            self.assertEqual(
                (len(ui_atlas[0]) // 4, len(ui_atlas)),
                (ATLAS.UI_COLUMNS * (ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2),
                 ATLAS.UI_ROWS * (ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2)),
            )
            self.assertEqual(len(ATLAS.BLOCK_TILES), 160)
            self.assertEqual(len(ATLAS.UI_TILES), 71)
            self.assertEqual(ATLAS.UI_TILES[68][0], "items/wheat.png")
            wheat_x = 68 % ATLAS.UI_COLUMNS * (
                ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
            ) + ATLAS.PADDING
            wheat_y = 68 // ATLAS.UI_COLUMNS * (
                ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
            ) + ATLAS.PADDING
            self.assertGreater(
                ui_atlas[wheat_y + ATLAS.UI_TILE_SIZE // 2]
                [(wheat_x + ATLAS.UI_TILE_SIZE // 2) * 4 + 3],
                0,
            )
            for tile_index, texture, _label in ATLAS.PATCHED_UI_TILES:
                if texture in {
                    "items/bread.png",
                    "items/baked_potato.png",
                    "items/poisonous_potato.png",
                }:
                    column = tile_index % ATLAS.UI_COLUMNS
                    row = tile_index // ATLAS.UI_COLUMNS
                    x = column * (ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2) + ATLAS.PADDING
                    y = row * (ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2) + ATLAS.PADDING
                    self.assertGreater(
                        ui_atlas[y + ATLAS.UI_TILE_SIZE // 2]
                        [(x + ATLAS.UI_TILE_SIZE // 2) * 4 + 3],
                        0,
                        f"{texture} should be drawn at UI atlas tile {tile_index}",
                    )
            self.assertEqual(
                {
                    texture: index
                    for index, texture, _label in ATLAS.PATCHED_UI_TILES
                    if texture in {
                        "items/bread.png",
                        "items/baked_potato.png",
                        "items/poisonous_potato.png",
                    }
                },
                {
                    "items/bread.png": 222,
                    "items/baked_potato.png": 223,
                    "items/poisonous_potato.png": 224,
                },
            )

            for name in (
                "wooden_shovel", "wooden_hoe", "wooden_sword",
                "stone_shovel", "stone_hoe", "stone_sword",
                "iron_shovel", "iron_hoe", "diamond_shovel", "diamond_hoe",
                "golden_pickaxe", "golden_axe", "golden_shovel",
                "golden_hoe", "golden_sword",
                "copper_pickaxe", "copper_axe", "copper_shovel",
                "copper_hoe", "copper_sword",
                "netherite_pickaxe", "netherite_axe", "netherite_shovel",
                "netherite_hoe", "netherite_sword",
            ):
                with self.subTest(tool_icon=name):
                    rows = ATLAS.read_rgba_png(SOURCE_DIR / "items" / f"{name}.png")
                    self.assertEqual((len(rows[0]) // 4, len(rows)), (16, 16))

            for name in (
                "farmland", "farmland_moist",
                "wheat_stage0", "wheat_stage1", "wheat_stage2", "wheat_stage3",
                "wheat_stage4", "wheat_stage5", "wheat_stage6", "wheat_stage7",
                "carrots_stage0", "carrots_stage1", "carrots_stage2", "carrots_stage3",
                "potatoes_stage0", "potatoes_stage1", "potatoes_stage2", "potatoes_stage3",
            ):
                with self.subTest(crop_texture=name):
                    rows = ATLAS.read_rgba_png(SOURCE_DIR / "blocks" / f"{name}.png")
                    self.assertEqual((len(rows[0]) // 4, len(rows)), (16, 16))

            shield_index = next(
                index for index, (path, _label) in enumerate(ATLAS.UI_TILES)
                if path == "composite:shield"
            )
            shield_x = (shield_index % ATLAS.UI_COLUMNS) * (
                ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
            ) + ATLAS.PADDING
            shield_y = (shield_index // ATLAS.UI_COLUMNS) * (
                ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
            ) + ATLAS.PADDING
            self.assertEqual(
                ui_atlas[shield_y + 8][(shield_x + 8) * 4 + 3], 255
            )
            self.assertEqual(ui_atlas[shield_y + 17][shield_x * 4 + 3], 0)

            bed_index = next(
                index for index, (path, _label) in enumerate(ATLAS.UI_TILES)
                if path == "composite:bed"
            )
            bed_x = (bed_index % ATLAS.UI_COLUMNS) * (
                ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
            ) + ATLAS.PADDING
            bed_y = (bed_index // ATLAS.UI_COLUMNS) * (
                ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
            ) + ATLAS.PADDING
            self.assertEqual(ui_atlas[bed_y + 8][(bed_x + 10) * 4: (bed_x + 10) * 4 + 4],
                             bytes((239, 239, 228, 255)))

            source_dirt = ATLAS.read_rgba_png(SOURCE_DIR / "blocks/dirt.png")
            dirt_origin_x = 2 * (ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2) + ATLAS.PADDING
            block_origin_y = ATLAS.PADDING
            self.assertEqual(
                bytes(block_atlas[block_origin_y + 4][dirt_origin_x * 4:dirt_origin_x * 4 + 4]),
                bytes(source_dirt[4][:4]),
            )
            self.assertEqual(
                bytes(block_atlas[block_origin_y + 4][(dirt_origin_x - 1) * 4:dirt_origin_x * 4]),
                bytes(source_dirt[4][:4]),
            )

            slot_index = 3
            slot_column = slot_index % ATLAS.UI_COLUMNS
            slot_row = slot_index // ATLAS.UI_COLUMNS
            slot_x = slot_column * (ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2) + ATLAS.PADDING
            slot_y = slot_row * (ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2) + ATLAS.PADDING
            self.assertEqual(
                bytes(ui_atlas[slot_y][slot_x * 4:slot_x * 4 + 4]),
                bytes(ATLAS.read_rgba_png(SOURCE_DIR / "gui/slot.png")[0][:4]),
            )

            for tile_index, filename in (
                (9, "crafting_table_top.png"),
                (10, "crafting_table_side.png"),
                (11, "crafting_table_front.png"),
                (35, "dirt_path.png"),
                (36, "cactus_side.png"),
                (37, "cactus_top.png"),
                (38, "cactus_bottom.png"),
            ):
                source = ATLAS.read_rgba_png(
                    SOURCE_DIR / "blocks" / filename
                )
                tile_x = (tile_index % ATLAS.BLOCK_COLUMNS) * (
                    ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
                ) + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.BLOCK_COLUMNS) * (
                    ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
                ) + ATLAS.PADDING
                self.assertEqual(
                    bytes(block_atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(source[0][:4]),
                )

            for tile_index, relative_path in (
                (4, "blocks/oak_planks.png"),
                (5, "gui/slot_craftable.png"),
                (6, "gui/slot_uncraftable.png"),
                (7, "gui/button.png"),
                (8, "gui/button_highlighted.png"),
            ):
                source = ATLAS.read_rgba_png(SOURCE_DIR / relative_path)
                tile_x = (tile_index % ATLAS.UI_COLUMNS) * (
                    ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
                ) + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.UI_COLUMNS) * (
                    ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
                ) + ATLAS.PADDING
                self.assertEqual(
                    bytes(ui_atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(ATLAS._resize_nearest(
                        source, len(source[0]) // 4, len(source), ATLAS.UI_TILE_SIZE
                    )[0][:4]),
                )

            for tile_index, relative_path in (
                (24, "items/beef.png"),
                (25, "items/cooked_beef.png"),
                (26, "items/mutton.png"),
                (27, "items/cooked_mutton.png"),
            ):
                source = ATLAS.read_rgba_png(SOURCE_DIR / relative_path)
                tile_x = (tile_index % ATLAS.UI_COLUMNS) * (
                    ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
                ) + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.UI_COLUMNS) * (
                    ATLAS.UI_TILE_SIZE + ATLAS.PADDING * 2
                ) + ATLAS.PADDING
                resized = ATLAS._resize_nearest(
                    source, len(source[0]) // 4, len(source), ATLAS.UI_TILE_SIZE
                )
                self.assertEqual(
                    bytes(ui_atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(resized[0][:4]),
                )

    def test_new_biome_tiles_are_in_block_atlas(self):
        with tempfile.TemporaryDirectory(prefix="mini_voxel_biomes_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")
        cell = ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        paths = [path for path, _label in ATLAS.BLOCK_TILES]
        self.assertEqual(len(atlas), ATLAS.BLOCK_ROWS * cell)
        self.assertLessEqual(len(paths), ATLAS.BLOCK_COLUMNS * ATLAS.BLOCK_ROWS)
        for relative in (
            "biomes/snowy_tundra/snow.png",
            "biomes/snowy_tundra/grass_block_snow.png",
            "biomes/desert/sandstone.png",
            "biomes/badlands/terracotta.png",
        ):
            with self.subTest(texture=relative):
                tile_index = paths.index(relative)
                source = ATLAS.read_rgba_png(ATLAS.resolve_tile_path(SOURCE_DIR, relative))
                tile_x = (tile_index % ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                self.assertEqual(
                    bytes(atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(source[0][:4]),
                )

    def test_v9_biome_tiles_are_in_block_atlas(self):
        new_paths = ("blocks/mossy_cobblestone.png", "plants/large_fern_bottom.png", "plants/large_fern_top.png", "plants/lily_of_the_valley.png", "plants/pink_tulip.png", "plants/orange_tulip.png", "plants/white_tulip.png", "plants/lilac_bottom.png", "plants/lilac_top.png", "plants/peony_bottom.png", "plants/peony_top.png", "plants/rose_bush_bottom.png", "plants/rose_bush_top.png", "plants/sunflower_bottom.png", "plants/sunflower_top.png",)
        with tempfile.TemporaryDirectory(prefix="mini_voxel_v9_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")
        cell = ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        paths = [path for path, _label in ATLAS.BLOCK_TILES]
        self.assertLessEqual(len(paths), ATLAS.BLOCK_COLUMNS * ATLAS.BLOCK_ROWS)
        for relative in new_paths:
            with self.subTest(texture=relative):
                tile_index = paths.index(relative)
                source = ATLAS.read_rgba_png(ATLAS.resolve_tile_path(SOURCE_DIR, relative))
                resized = ATLAS._resize_nearest(
                    source, len(source[0]) // 4, len(source), ATLAS.BLOCK_TILE_SIZE)
                tile_x = (tile_index % ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                tile_y = (tile_index // ATLAS.BLOCK_COLUMNS) * cell + ATLAS.PADDING
                self.assertEqual(
                    bytes(atlas[tile_y][tile_x * 4:tile_x * 4 + 4]),
                    bytes(resized[0][:4]),
                )

    def test_all_dyed_terracotta_tiles_are_patched_into_block_atlas(self):
        expected = {
            "blocks/magenta_terracotta.png": 403,
            "blocks/light_blue_terracotta.png": 404,
            "blocks/lime_terracotta.png": 405,
            "blocks/pink_terracotta.png": 406,
            "blocks/gray_terracotta.png": 407,
            "blocks/cyan_terracotta.png": 408,
            "blocks/purple_terracotta.png": 409,
            "blocks/blue_terracotta.png": 410,
            "blocks/green_terracotta.png": 411,
            "blocks/black_terracotta.png": 412,
        }
        patched = {
            path: index for index, path, _label in ATLAS.PATCHED_BLOCK_TILES
        }
        self.assertEqual({path: patched.get(path) for path in expected}, expected)

        with tempfile.TemporaryDirectory(prefix="mini_voxel_terracotta_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")

        cell = ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        for relative_path, tile_index in expected.items():
            with self.subTest(texture=relative_path):
                source_path = ATLAS.resolve_tile_path(SOURCE_DIR, relative_path)
                source = ATLAS.read_rgba_png(source_path)
                resized = ATLAS._resize_nearest(
                    source, len(source[0]) // 4, len(source), ATLAS.BLOCK_TILE_SIZE
                )
                x = tile_index % ATLAS.BLOCK_COLUMNS * cell + ATLAS.PADDING
                y = tile_index // ATLAS.BLOCK_COLUMNS * cell + ATLAS.PADDING
                self.assertEqual(bytes(atlas[y][x * 4:x * 4 + 4]), bytes(resized[0][:4]))

    def test_all_glazed_terracotta_tiles_are_patched_into_block_atlas(self):
        expected = {
            "blocks/white_glazed_terracotta.png": 413,
            "blocks/orange_glazed_terracotta.png": 414,
            "blocks/magenta_glazed_terracotta.png": 415,
            "blocks/light_blue_glazed_terracotta.png": 416,
            "blocks/yellow_glazed_terracotta.png": 417,
            "blocks/lime_glazed_terracotta.png": 418,
            "blocks/pink_glazed_terracotta.png": 419,
            "blocks/gray_glazed_terracotta.png": 420,
            "blocks/light_gray_glazed_terracotta.png": 421,
            "blocks/cyan_glazed_terracotta.png": 422,
            "blocks/purple_glazed_terracotta.png": 423,
            "blocks/blue_glazed_terracotta.png": 424,
            "blocks/brown_glazed_terracotta.png": 425,
            "blocks/green_glazed_terracotta.png": 426,
            "blocks/red_glazed_terracotta.png": 427,
            "blocks/black_glazed_terracotta.png": 428,
        }
        patched = {
            path: index for index, path, _label in ATLAS.PATCHED_BLOCK_TILES
        }
        self.assertEqual({path: patched.get(path) for path in expected}, expected)

        with tempfile.TemporaryDirectory(prefix="mini_voxel_glazed_terracotta_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")

        cell = ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        for relative_path, tile_index in expected.items():
            with self.subTest(texture=relative_path):
                source_path = ATLAS.resolve_tile_path(SOURCE_DIR, relative_path)
                source = ATLAS.read_rgba_png(source_path)
                resized = ATLAS._resize_nearest(
                    source, len(source[0]) // 4, len(source), ATLAS.BLOCK_TILE_SIZE
                )
                x = tile_index % ATLAS.BLOCK_COLUMNS * cell + ATLAS.PADDING
                y = tile_index // ATLAS.BLOCK_COLUMNS * cell + ATLAS.PADDING
                self.assertEqual(bytes(atlas[y][x * 4:x * 4 + 4]), bytes(resized[0][:4]))

    def test_composter_and_barrel_textures_are_patched_into_block_atlas(self):
        expected = {
            "blocks/composter_side.png": 475,
            "blocks/composter_top.png": 476,
            "blocks/composter_bottom.png": 477,
            "blocks/composter_compost.png": 478,
            "blocks/composter_ready.png": 479,
            "blocks/barrel_side.png": 480,
            "blocks/barrel_top.png": 481,
            "blocks/barrel_bottom.png": 482,
            "blocks/barrel_top_open.png": 483,
        }
        patched = {
            path: index for index, path, _label in ATLAS.PATCHED_BLOCK_TILES
        }
        self.assertEqual({path: patched.get(path) for path in expected}, expected)
        self.assertEqual(ATLAS.BLOCK_ROWS, 98)
        for relative_path in expected:
            with self.subTest(texture=relative_path):
                self.assertIsNotNone(ATLAS.resolve_tile_path(SOURCE_DIR, relative_path))

    def test_redstone_phase_two_textures_are_mapped(self):
        expected = {
            "blocks/repeater.png": 552,
            "blocks/repeater_on.png": 553,
            "blocks/redstone_torch_off.png": 554,
            "blocks/redstone_torch.png": 555,
            **{f"blocks/{name}_button.png": 556 + index for index, name in enumerate((
                "oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove",
                "cherry", "pale_oak", "bamboo", "crimson", "warped",
                "polished_blackstone", "stone"))},
            **{f"blocks/{name}_pressure_plate.png": 571 + index for index, name in enumerate((
                "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry",
                "pale_oak", "bamboo", "crimson", "warped", "polished_blackstone", "stone",
                "light_weighted", "heavy_weighted"))},
        }
        patched = {path: index for index, path, _label in ATLAS.PATCHED_BLOCK_TILES}
        for relative_path, index in expected.items():
            with self.subTest(texture=relative_path):
                self.assertEqual(patched.get(relative_path), index)
                self.assertIsNotNone(ATLAS.resolve_tile_path(SOURCE_DIR, relative_path))
        # The oak plate source is absent; tile 570 deliberately uses oak planks instead.
        patched_sources = {index: path for index, path, _label in ATLAS.PATCHED_BLOCK_TILES}
        self.assertEqual(patched_sources[570], "blocks/oak_planks.png")
        self.assertEqual(ATLAS.BLOCK_ROWS, 98)

        ui = {path: index for index, path, _label in ATLAS.PATCHED_UI_TILES}
        self.assertEqual(ui.get("items/repeater.png"), 264)
        self.assertEqual(ui.get("blocks/redstone_torch.png"), 265)
        self.assertIsNotNone(ATLAS.resolve_tile_path(SOURCE_DIR, "items/repeater.png"))
        self.assertIsNotNone(ATLAS.resolve_tile_path(SOURCE_DIR, "blocks/redstone_torch.png"))

    def test_nearest_neighbor_resizes_different_source_sizes(self):
        source = [
            bytearray((255, 0, 0, 255, 0, 255, 0, 255)),
            bytearray((0, 0, 255, 255, 255, 255, 0, 255)),
        ]
        resized = ATLAS._resize_nearest(source, 2, 2, 4)
        self.assertEqual(len(resized), 4)
        self.assertEqual(len(resized[0]), 16)
        self.assertEqual(bytes(resized[0][:4]), bytes((255, 0, 0, 255)))
        self.assertEqual(bytes(resized[0][8:12]), bytes((0, 255, 0, 255)))
        self.assertEqual(bytes(resized[2][:4]), bytes((0, 0, 255, 255)))

    def test_oak_leaves_alpha_mask_is_preserved_in_block_atlas(self):
        source = ATLAS.read_rgba_png(SOURCE_DIR / "blocks/oak_leaves.png")
        with tempfile.TemporaryDirectory(prefix="mini_voxel_leaves_") as output:
            ATLAS.build_atlas(SOURCE_DIR, output)
            atlas = ATLAS.read_rgba_png(Path(output) / "atlas.png")

        tile_index = 7
        origin_x = (tile_index % ATLAS.BLOCK_COLUMNS) * (
            ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        ) + ATLAS.PADDING
        origin_y = (tile_index // ATLAS.BLOCK_COLUMNS) * (
            ATLAS.BLOCK_TILE_SIZE + ATLAS.PADDING * 2
        ) + ATLAS.PADDING
        source_alpha = [
            source[y][x * 4 + 3]
            for y in range(ATLAS.BLOCK_TILE_SIZE)
            for x in range(ATLAS.BLOCK_TILE_SIZE)
        ]
        atlas_alpha = [
            atlas[origin_y + y][(origin_x + x) * 4 + 3]
            for y in range(ATLAS.BLOCK_TILE_SIZE)
            for x in range(ATLAS.BLOCK_TILE_SIZE)
        ]
        self.assertEqual(atlas_alpha, source_alpha)
        self.assertEqual(source_alpha.count(0), 84)
        self.assertEqual(source_alpha.count(255), 172)


if __name__ == "__main__":
    unittest.main()
