#!/usr/bin/env python3
"""Generate separate block and UI atlases from local Minecraft-style textures."""

import argparse
import struct
import zlib
from pathlib import Path


DEFAULT_SOURCE_DIR = Path(__file__).parent
DEFAULT_OUTPUT_DIR = Path(__file__).parent
BLOCK_TILE_SIZE = 16
UI_TILE_SIZE = 32
PADDING = 2
BLOCK_COLUMNS = 6
BLOCK_ROWS = 136   # NETHER_WART: tiles through 752
UI_COLUMNS = 8
UI_ROWS = 172  # REDSTONE_STRENGTH_POTION: was 172 #  # REDSTONE_BLAZE_GHAST_ITEMS: was 227  # 342 built-in tiles plus up to 1020 block_icons tiles
BLOCK_ICON_FIRST_UI_TILE = 356
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"

BLOCK_TILES = (
    ("blocks/grass_block_top.png", "Grass top"),
    ("blocks/grass_block_side.png", "Grass sides"),
    ("blocks/dirt.png", "Dirt and grass bottom"),
    ("blocks/stone.png", "Stone"),
    ("blocks/sand.png", "Sand"),
    ("blocks/oak_log.png", "Wood bark"),
    ("blocks/oak_log_top.png", "Wood end grain"),
    ("blocks/oak_leaves.png", "Leaves"),
    ("blocks/deepslate.png", "Deepslate"),
    ("blocks/crafting_table_top.png", "Crafting table top"),
    ("blocks/crafting_table_side.png", "Crafting table sides"),
    ("blocks/crafting_table_front.png", "Crafting table front"),
    ("blocks/jungle_log.png", "Jungle log bark"),
    ("blocks/jungle_log_top.png", "Jungle log end grain"),
    ("blocks/jungle_leaves.png", "Jungle leaves"),
    ("blocks/acacia_log.png", "Acacia log bark"),
    ("blocks/acacia_log_top.png", "Acacia log end grain"),
    ("blocks/acacia_leaves.png", "Acacia leaves"),
    ("blocks/cobblestone.png", "Cobblestone"),
    ("blocks/coal_ore.png", "Coal ore"),
    ("blocks/iron_ore.png", "Iron ore"),
    ("blocks/deepslate_coal_ore.png", "Deepslate coal ore"),
    ("blocks/deepslate_iron_ore.png", "Deepslate iron ore"),
    ("blocks/gravel.png", "Gravel"),
    ("blocks/diamond_ore.png", "Diamond ore"),
    ("blocks/deepslate_diamond_ore.png", "Deepslate diamond ore"),
    ("blocks/bedrock.png", "Bedrock"),
    ("blocks/furnace_front.png", "Furnace front"),
    ("blocks/furnace_front_on.png", "Furnace front (lit)"),
    ("blocks/furnace_side.png", "Furnace side"),
    ("blocks/furnace_top.png", "Furnace top"),
    ("blocks/glass.png", "Glass"),
    ("composite:chest_top", "Chest top"),
    ("composite:chest_side", "Chest side"),
    ("composite:chest_front", "Chest front"),
    ("blocks/dirt_path.png", "Dirt path"),
    ("blocks/cactus_side.png", "Cactus sides"),
    ("blocks/cactus_top.png", "Cactus top"),
    ("blocks/cactus_bottom.png", "Cactus bottom"),
    ("composite:short_grass", "Short grass"),
    ("composite:tall_grass_bottom", "Tall grass bottom"),
    ("composite:tall_grass_top", "Tall grass top"),
    ("composite:dandelion", "Dandelion"),
    ("composite:poppy", "Poppy"),
    ("biomes/snowy_tundra/snow.png", "Snow"),
    ("biomes/snowy_tundra/grass_block_snow.png", "Snowy grass side"),
    ("biomes/taiga/podzol_top.png", "Podzol top"),
    ("biomes/taiga/podzol_side.png", "Podzol side"),
    ("biomes/taiga/coarse_dirt.png", "Coarse dirt"),
    ("biomes/taiga/spruce_log.png", "Spruce log bark"),
    ("biomes/taiga/spruce_log_top.png", "Spruce log end grain"),
    ("biomes/taiga/spruce_leaves.png", "Spruce leaves"),
    ("biomes/birch_forest/birch_log.png", "Birch log bark"),
    ("biomes/birch_forest/birch_log_top.png", "Birch log end grain"),
    ("biomes/birch_forest/birch_leaves.png", "Birch leaves"),
    ("biomes/cherry_grove/cherry_log.png", "Cherry log bark"),
    ("biomes/cherry_grove/cherry_log_top.png", "Cherry log end grain"),
    ("biomes/cherry_grove/cherry_leaves.png", "Cherry leaves"),
    ("biomes/desert/sandstone.png", "Sandstone"),
    ("biomes/desert/sandstone_top.png", "Sandstone top"),
    ("biomes/desert/sandstone_bottom.png", "Sandstone bottom"),
    ("biomes/badlands/red_sand.png", "Red sand"),
    ("biomes/badlands/terracotta.png", "Terracotta"),
    ("biomes/badlands/orange_terracotta.png", "Orange terracotta"),
    ("biomes/badlands/yellow_terracotta.png", "Yellow terracotta"),
    ("biomes/badlands/white_terracotta.png", "White terracotta"),
    ("biomes/badlands/red_terracotta.png", "Red terracotta"),
    ("biomes/badlands/brown_terracotta.png", "Brown terracotta"),
    ("biomes/badlands/light_gray_terracotta.png", "Light gray terracotta"),
    ("biomes/taiga/fern.png", "Fern"),
    ("biomes/desert/dead_bush.png", "Dead bush"),
    ("biomes/plains_flowers/azure_bluet.png", "Azure bluet"),
    ("biomes/plains_flowers/oxeye_daisy.png", "Oxeye daisy"),
    ("biomes/plains_flowers/cornflower.png", "Cornflower"),
    ("biomes/plains_flowers/red_tulip.png", "Red tulip"),
    ("biomes/plains_flowers/allium.png", "Allium"),
    ("blocks/mossy_cobblestone.png", "Mossy cobblestone"),
    ("plants/large_fern_bottom.png", "Large fern bottom"),
    ("plants/large_fern_top.png", "Large fern top"),
    ("plants/lily_of_the_valley.png", "Lily of the valley"),
    ("plants/pink_tulip.png", "Pink tulip"),
    ("plants/orange_tulip.png", "Orange tulip"),
    ("plants/white_tulip.png", "White tulip"),
    ("plants/lilac_bottom.png", "Lilac bottom"),
    ("plants/lilac_top.png", "Lilac top"),
    ("plants/peony_bottom.png", "Peony bottom"),
    ("plants/peony_top.png", "Peony top"),
    ("plants/rose_bush_bottom.png", "Rose bush bottom"),
    ("plants/rose_bush_top.png", "Rose bush top"),
    ("plants/sunflower_bottom.png", "Sunflower bottom"),
    ("plants/sunflower_top.png", "Sunflower top"),
    ("blocks/water_still.png", "Water"),
    ("plants/seagrass.png", "Seagrass"),
    ("plants/tall_seagrass_bottom.png", "Tall seagrass bottom"),
    ("plants/tall_seagrass_top.png", "Tall seagrass top"),
    ("blocks/white_bed_head_up.png", "Bed head top"),
    ("blocks/white_bed_foot_up.png", "Bed foot top"),
    ("blocks/white_bed_head_east.png", "Bed head east side"),
    ("blocks/white_bed_head_west.png", "Bed head west side"),
    ("blocks/bed_head_north.png", "Bed head end"),
    ("blocks/white_bed_foot_east.png", "Bed foot east side"),
    ("blocks/white_bed_foot_west.png", "Bed foot west side"),
    ("blocks/white_bed_foot_south.png", "Bed foot end"),
    ("blocks/bed_down.png", "Bed bottom"),
    ("blocks/fire.png", "Fire"),
    ("blocks/fire2.png", "Fire 2"),
    ("blocks/copper_ore.png", "Copper ore"),
    ("blocks/deepslate_copper_ore.png", "Deepslate copper ore"),
    ("blocks/gold_ore.png", "Gold ore"),
    ("blocks/deepslate_gold_ore.png", "Deepslate gold ore"),
    ("blocks/farmland.png", "Farmland"),
    ("blocks/farmland_moist.png", "Moist farmland"),
    ("blocks/wheat_stage0.png", "Wheat crop stage 0"),
    ("blocks/wheat_stage1.png", "Wheat crop stage 1"),
    ("blocks/wheat_stage2.png", "Wheat crop stage 2"),
    ("blocks/wheat_stage3.png", "Wheat crop stage 3"),
    ("blocks/wheat_stage4.png", "Wheat crop stage 4"),
    ("blocks/wheat_stage5.png", "Wheat crop stage 5"),
    ("blocks/wheat_stage6.png", "Wheat crop stage 6"),
    ("blocks/wheat_stage7.png", "Wheat crop stage 7"),
    ("blocks/carrots_stage0.png", "Carrot crop stage 0"),
    ("blocks/carrots_stage1.png", "Carrot crop stage 1"),
    ("blocks/carrots_stage2.png", "Carrot crop stage 2"),
    ("blocks/carrots_stage3.png", "Carrot crop stage 3"),
    ("blocks/potatoes_stage0.png", "Potato crop stage 0"),
    ("blocks/potatoes_stage1.png", "Potato crop stage 1"),
    ("blocks/potatoes_stage2.png", "Potato crop stage 2"),
    ("blocks/potatoes_stage3.png", "Potato crop stage 3"),
    ("blocks/dripstone_block.png", "Dripstone block"),
    ("blocks/pointed_dripstone_up_tip.png", "Pointed dripstone up tip"),
    ("blocks/pointed_dripstone_up_frustum.png", "Pointed dripstone up frustum"),
    ("blocks/pointed_dripstone_down_tip.png", "Pointed dripstone down tip"),
    ("blocks/pointed_dripstone_down_frustum.png", "Pointed dripstone down frustum"),
    # GEODES (same order as the tiles appended in Chunk.hpp)
    ("blocks/amethyst_block.png", "Amethyst block"),
    ("blocks/budding_amethyst.png", "Budding amethyst"),
    ("blocks/calcite.png", "Calcite"),
    ("blocks/smooth_basalt.png", "Smooth basalt"),
    ("blocks/small_amethyst_bud.png", "Small amethyst bud"),
    ("blocks/medium_amethyst_bud.png", "Medium amethyst bud"),
    ("blocks/large_amethyst_bud.png", "Large amethyst bud"),
    ("blocks/amethyst_cluster.png", "Amethyst cluster"),
    # SEA_FLOOR (same order as the tiles appended in Chunk.hpp)
    ("blocks/clay.png", "Clay"),
    ("blocks/tube_coral_block.png", "Tube coral block"),
    ("blocks/brain_coral_block.png", "Brain coral block"),
    ("blocks/bubble_coral_block.png", "Bubble coral block"),
    ("blocks/fire_coral_block.png", "Fire coral block"),
    ("blocks/horn_coral_block.png", "Horn coral block"),
    ("plants/kelp.png", "Kelp"),
    ("plants/kelp_plant.png", "Kelp plant"),
    ("plants/sea_pickle.png", "Sea pickle"),
    ("plants/tube_coral.png", "Tube coral"),
    ("plants/brain_coral.png", "Brain coral"),
    ("plants/bubble_coral.png", "Bubble coral"),
    ("plants/fire_coral.png", "Fire coral"),
    ("plants/horn_coral.png", "Horn coral"),
    ("plants/tube_coral_fan.png", "Tube coral fan"),
    ("plants/brain_coral_fan.png", "Brain coral fan"),
    ("plants/bubble_coral_fan.png", "Bubble coral fan"),
    ("plants/fire_coral_fan.png", "Fire coral fan"),
    ("plants/horn_coral_fan.png", "Horn coral fan"),
    # DRIPSTONE_V2 (same order as the tiles appended in Chunk.hpp)
    ("blocks/pointed_dripstone_up_tip_merge.png", "Pointed dripstone up tip merge"),
    ("blocks/pointed_dripstone_up_middle.png", "Pointed dripstone up middle"),
    ("blocks/pointed_dripstone_up_base.png", "Pointed dripstone up base"),
    ("blocks/pointed_dripstone_down_tip_merge.png", "Pointed dripstone down tip merge"),
    ("blocks/pointed_dripstone_down_middle.png", "Pointed dripstone down middle"),
    ("blocks/pointed_dripstone_down_base.png", "Pointed dripstone down base"),
    # SWAMP (same order as the tiles appended in Chunk.hpp)
    ("plants/lily_pad.png", "Lily pad"),
    ("plants/vine.png", "Vine"),
    ("blocks/water_flow.png", "Water flow"),
    ("blocks/ice.png", "Ice"),
    ("blocks/birch_planks.png", "Birch planks"),
    ("plants/leaf_litter.png", "Leaf litter"),
    ("plants/bush.png", "Bush"),
    ("blocks/bee_nest_top.png", "Bee nest top"),
    ("blocks/bee_nest_bottom.png", "Bee nest bottom"),
    ("blocks/bee_nest_side.png", "Bee nest side"),
    ("blocks/bee_nest_front.png", "Bee nest front"),
    ("blocks/bee_nest_front_honey.png", "Bee nest honey front"),
    ("plants/cactus_flower.png", "Cactus flower"),
    ("composite:firefly_bush", "Firefly bush"),
    ("plants/sugar_cane.png", "Sugar cane"),
    ("plants/sweet_berry_bush_stage0.png", "Sweet berry bush stage 0"),
    ("plants/sweet_berry_bush_stage1.png", "Sweet berry bush stage 1"),
    ("plants/sweet_berry_bush_stage2.png", "Sweet berry bush stage 2"),
    ("plants/sweet_berry_bush_stage3.png", "Sweet berry bush stage 3"),
    ("composite:wildflowers", "Wildflowers"),
    ("plants/red_mushroom.png", "Red mushroom"),
    ("plants/brown_mushroom.png", "Brown mushroom"),
    ("blocks/dark_oak_log.png", "Dark oak log side"),
    ("blocks/dark_oak_log_top.png", "Dark oak log top"),
    ("blocks/dark_oak_leaves.png", "Dark oak leaves"),
    ("blocks/dark_oak_planks.png", "Dark oak planks"),
    ("blocks/brown_mushroom_block.png", "Brown mushroom block"),
    ("blocks/red_mushroom_block.png", "Red mushroom block"),
    ("blocks/mushroom_stem.png", "Mushroom stem"),
    ("blocks/mushroom_block_inside.png", "Mushroom block inside"),
    ("blocks/dried_kelp_top.png", "Dried kelp top"),
    ("blocks/dried_kelp_side.png", "Dried kelp side"),
    ("blocks/dried_kelp_bottom.png", "Dried kelp bottom"),
    ("blocks/mud.png", "Mud"),
    ("blocks/bricks.png", "Bricks"),
    ("blocks/flower_pot.png", "Flower pot"),
    ("blocks/oak_door_top.png", "Oak door top"),
    ("blocks/oak_door_bottom.png", "Oak door bottom"),
    ("blocks/oak_trapdoor.png", "Oak trapdoor"),
    ("blocks/copper_block.png", "Copper block"),
    ("blocks/exposed_copper.png", "Exposed copper block"),
    ("blocks/weathered_copper.png", "Weathered copper block"),
    ("blocks/oxidized_copper.png", "Oxidized copper block"),
    ("blocks/cut_copper.png", "Cut copper block"),
    ("blocks/exposed_cut_copper.png", "Exposed cut copper block"),
    ("blocks/weathered_cut_copper.png", "Weathered cut copper block"),
    ("blocks/oxidized_cut_copper.png", "Oxidized cut copper block"),
    ("blocks/chiseled_copper.png", "Chiseled copper block"),
    ("blocks/exposed_chiseled_copper.png", "Exposed chiseled copper block"),
    ("blocks/weathered_chiseled_copper.png", "Weathered chiseled copper block"),
    ("blocks/oxidized_chiseled_copper.png", "Oxidized chiseled copper block"),
    ("blocks/stripped_oak_log.png", "Stripped oak log side"),
    ("blocks/stripped_oak_log_top.png", "Stripped oak log top"),
    ("blocks/stripped_jungle_log.png", "Stripped jungle log side"),
    ("blocks/stripped_jungle_log_top.png", "Stripped jungle log top"),
    ("blocks/stripped_acacia_log.png", "Stripped acacia log side"),
    ("blocks/stripped_acacia_log_top.png", "Stripped acacia log top"),
    ("blocks/stripped_spruce_log.png", "Stripped spruce log side"),
    ("blocks/stripped_spruce_log_top.png", "Stripped spruce log top"),
    ("blocks/stripped_birch_log.png", "Stripped birch log side"),
    ("blocks/stripped_birch_log_top.png", "Stripped birch log top"),
    ("blocks/stripped_cherry_log.png", "Stripped cherry log side"),
    ("blocks/stripped_cherry_log_top.png", "Stripped cherry log top"),
    ("blocks/stripped_dark_oak_log.png", "Stripped dark oak log side"),
    ("blocks/stripped_dark_oak_log_top.png", "Stripped dark oak log top"),
    ("blocks/diamond_block.png", "Diamond block"),
    ("blocks/coal_block.png", "Coal block"),
    ("blocks/iron_block.png", "Iron block"),
    ("blocks/raw_iron_block.png", "Raw iron block"),
    ("blocks/iron_bars.png", "Iron bars"),
    ("blocks/iron_chain.png", "Iron chain"),
    ("blocks/white_concrete.png", "White concrete"),
    ("blocks/orange_concrete.png", "Orange concrete"),
    ("blocks/magenta_concrete.png", "Magenta concrete"),
    ("blocks/light_blue_concrete.png", "Light blue concrete"),
    ("blocks/yellow_concrete.png", "Yellow concrete"),
    ("blocks/lime_concrete.png", "Lime concrete"),
    ("blocks/pink_concrete.png", "Pink concrete"),
    ("blocks/gray_concrete.png", "Gray concrete"),
    ("blocks/light_gray_concrete.png", "Light gray concrete"),
    ("blocks/cyan_concrete.png", "Cyan concrete"),
    ("blocks/purple_concrete.png", "Purple concrete"),
    ("blocks/blue_concrete.png", "Blue concrete"),
    ("blocks/brown_concrete.png", "Brown concrete"),
    ("blocks/green_concrete.png", "Green concrete"),
    ("blocks/red_concrete.png", "Red concrete"),
    ("blocks/black_concrete.png", "Black concrete"),
    ("blocks/white_concrete_powder.png", "White concrete powder"),
    ("blocks/orange_concrete_powder.png", "Orange concrete powder"),
    ("blocks/magenta_concrete_powder.png", "Magenta concrete powder"),
    ("blocks/light_blue_concrete_powder.png", "Light blue concrete powder"),
    ("blocks/yellow_concrete_powder.png", "Yellow concrete powder"),
    ("blocks/lime_concrete_powder.png", "Lime concrete powder"),
    ("blocks/pink_concrete_powder.png", "Pink concrete powder"),
    ("blocks/gray_concrete_powder.png", "Gray concrete powder"),
    ("blocks/light_gray_concrete_powder.png", "Light gray concrete powder"),
    ("blocks/cyan_concrete_powder.png", "Cyan concrete powder"),
    ("blocks/purple_concrete_powder.png", "Purple concrete powder"),
    ("blocks/blue_concrete_powder.png", "Blue concrete powder"),
    ("blocks/brown_concrete_powder.png", "Brown concrete powder"),
    ("blocks/green_concrete_powder.png", "Green concrete powder"),
    ("blocks/red_concrete_powder.png", "Red concrete powder"),
    ("blocks/black_concrete_powder.png", "Black concrete powder"),
    ("plants/blue_orchid.png", "Blue orchid"),   # BLUE_ORCHID,
    ("blocks/creaking_heart.png", "Creaking heart side"),
# OVERWORLD_FULL_BLOCKS (aligned to existing assets/textures/blocks/ filenames)
 )

UI_TILES = (
    ("items/wooden_pickaxe.png", "Wooden pickaxe"),
    ("items/wooden_axe.png", "Wooden axe"),
    ("items/stick.png", "Stick"),
    ("gui/slot.png", "Inventory slot"),
    ("blocks/oak_planks.png", "Wooden planks"),
    ("gui/recipe_book/slot_craftable.png", "Craftable recipe slot"),
    ("gui/recipe_book/slot_uncraftable.png", "Unavailable recipe slot"),
    ("gui/recipe_book/button.png", "Recipe book button"),
    ("gui/recipe_book/button_highlighted.png", "Highlighted recipe book button"),
    ("blocks/jungle_planks.png", "Jungle planks"),
    ("blocks/acacia_planks.png", "Acacia planks"),
    ("items/stone_pickaxe.png", "Stone pickaxe"),
    ("items/stone_axe.png", "Stone axe"),
    ("items/iron_pickaxe.png", "Iron pickaxe"),
    ("items/iron_axe.png", "Iron axe"),
    ("items/iron_sword.png", "Iron sword"),
    ("items/coal.png", "Coal"),
    ("items/raw_iron.png", "Raw iron"),
    ("items/diamond.png", "Diamond"),
    ("items/diamond_pickaxe.png", "Diamond pickaxe"),
    ("items/diamond_axe.png", "Diamond axe"),
    ("items/diamond_sword.png", "Diamond sword"),
    ("items/iron_ingot.png", "Iron ingot"),
    ("items/charcoal.png", "Charcoal"),
    ("items/beef.png", "Raw beef"),
    ("items/cooked_beef.png", "Cooked beef"),
    ("items/mutton.png", "Raw mutton"),
    ("items/cooked_mutton.png", "Cooked mutton"),
    ("items/rotten_flesh.png", "Rotten flesh"),
    ("items/wheat_seeds.png", "Wheat seeds"),
    ("items/apple.png", "Apple"),
    ("composite:shield", "Shield"),
    ("composite:bed", "Bed"),
    ("blocks/white_wool.png", "Wool"),
    ("items/flint.png", "Flint"),
    ("items/flint_and_steel.png", "Flint and steel"),
    ("items/gunpowder.png", "Gunpowder"),
    ("items/leather.png", "Leather"),
    ("items/shears.png", "Shears"),
    ("items/raw_copper.png", "Raw copper"),
    ("items/copper_ingot.png", "Copper ingot"),
    ("items/raw_gold.png", "Raw gold"),
    ("items/gold_ingot.png", "Gold ingot"),
    ("items/wooden_shovel.png", "Wooden shovel"),
    ("items/wooden_hoe.png", "Wooden hoe"),
    ("items/wooden_sword.png", "Wooden sword"),
    ("items/stone_shovel.png", "Stone shovel"),
    ("items/stone_hoe.png", "Stone hoe"),
    ("items/stone_sword.png", "Stone sword"),
    ("items/iron_shovel.png", "Iron shovel"),
    ("items/iron_hoe.png", "Iron hoe"),
    ("items/diamond_shovel.png", "Diamond shovel"),
    ("items/diamond_hoe.png", "Diamond hoe"),
    ("items/golden_pickaxe.png", "Golden pickaxe"),
    ("items/golden_axe.png", "Golden axe"),
    ("items/golden_shovel.png", "Golden shovel"),
    ("items/golden_hoe.png", "Golden hoe"),
    ("items/golden_sword.png", "Golden sword"),
    ("items/copper_pickaxe.png", "Copper pickaxe"),
    ("items/copper_axe.png", "Copper axe"),
    ("items/copper_shovel.png", "Copper shovel"),
    ("items/copper_hoe.png", "Copper hoe"),
    ("items/copper_sword.png", "Copper sword"),
    ("items/netherite_pickaxe.png", "Netherite pickaxe"),
    ("items/netherite_axe.png", "Netherite axe"),
    ("items/netherite_shovel.png", "Netherite shovel"),
    ("items/netherite_hoe.png", "Netherite hoe"),
    ("items/netherite_sword.png", "Netherite sword"),
    ("items/wheat.png", "Wheat"),
    ("items/carrot.png", "Carrot"),   # CARROT_ICON: the item, not the crop stage
    ("blocks/potato.png", "Potato"),
    ("items/rabbit.png", "Raw rabbit"),
    ("items/cooked_rabbit.png", "Cooked rabbit"),
    ("items/rabbit_foot.png", "Rabbit foot"),
    ("items/bucket.png", "Bucket"),
    ("items/water_bucket.png", "Water bucket"),
    ("items/chicken.png", "Raw chicken"),
    ("items/cooked_chicken.png", "Cooked chicken"),
    ("items/feather.png", "Feather"),
    ("items/egg.png", "Egg"),
    ("blocks/birch_planks.png", "Birch planks"),
    ("items/sweet_berries.png", "Sweet berries"),
    ("blocks/dark_oak_planks.png", "Dark oak planks"),
    ("items/brush.png", "Brush"),
    ("items/armadillo_scute.png", "Armadillo scute"),
    ("items/dried_kelp.png", "Dried kelp"),   # FISH_ITEMS: keeps UI_TILES in step with the enum
    ("items/snowball.png", "Snowball"),   # SNOWBALL (UI cell 85)
    ("blocks/kelp.png", "Kelp"),   # FISH_ITEMS: keeps UI_TILES in step with the enum
    ("items/cod.png", "Raw Cod"),   # FISH_ITEMS (UI cell 88)
    ("items/salmon.png", "Raw Salmon"),   # FISH_ITEMS (UI cell 89)
    ("items/tropical_fish.png", "Tropical Fish"),   # FISH_ITEMS (UI cell 90)
    ("items/cooked_cod.png", "Cooked Cod"),   # FISH_ITEMS (UI cell 91)
    ("items/cooked_salmon.png", "Cooked Salmon"),   # FISH_ITEMS (UI cell 92)
    ("items/ink_sac.png", "Ink Sac"),   # FISH_ITEMS (UI cell 93)
    ("items/white_dye.png", "White Dye"),
    ("items/orange_dye.png", "Orange Dye"),
    ("items/magenta_dye.png", "Magenta Dye"),
    ("items/light_blue_dye.png", "Light Blue Dye"),
    ("items/yellow_dye.png", "Yellow Dye"),
    ("items/lime_dye.png", "Lime Dye"),
    ("items/pink_dye.png", "Pink Dye"),
    ("items/gray_dye.png", "Gray Dye"),
    ("items/light_gray_dye.png", "Light Gray Dye"),
    ("items/cyan_dye.png", "Cyan Dye"),
    ("items/purple_dye.png", "Purple Dye"),
    ("items/blue_dye.png", "Blue Dye"),
    ("items/brown_dye.png", "Brown Dye"),
    ("items/green_dye.png", "Green Dye"),
    ("items/red_dye.png", "Red Dye"),
    ("items/black_dye.png", "Black Dye"),
    ("items/nautilus_shell.png", "Nautilus shell"),
    ("items/pufferfish.png", "Pufferfish"),
    ("items/saddle.png", "Saddle"),
)

# Extra item tiles use their fixed TextureAtlas enum indices. Keeping these in
# the generated PNG means every launcher sees the sprite before runtime patching.
PATCHED_UI_TILES = (
    (306, "items/quartz.png", "Nether quartz"),   # REDSTONE_COMPARATOR
    (307, "items/comparator.png", "Comparator"),   # REDSTONE_COMPARATOR
    (309, "items/honey_bottle.png", "Honey bottle"),   # HONEY_BOTTLE
    (308, "items/enchanted_book.png", "Enchanted book"),   # ENCHANTING
    (304, "items/prismarine_shard.png", "Prismarine shard"),   # PRISMARINE
    (305, "items/prismarine_crystals.png", "Prismarine crystals"),   # PRISMARINE
    (159, "items/nether_wart.png", "Nether wart"),
    (160, "items/water_bottle.png", "Water bottle"),
    (161, "items/awkward_potion.png", "Awkward potion"),
    (162, "items/sugar.png", "Sugar"),
    (163, "items/sugar_cane.png", "Sugar cane item"),
    (164, "items/speed_potion.png", "Potion of Speed"),
    (165, "items/melon_slice.png", "Melon slice"),
    (166, "items/gold_nugget.png", "Gold nugget"),
    (167, "items/glistering_melon_slice.png", "Glistering melon slice"),
    (168, "items/healing_potion.png", "Potion of Healing"),
    (169, "items/magma_cream.png", "Magma Cream"),
    (170, "items/fire_resistance_potion.png", "Potion of Fire Resistance"),
    (173, "items/golden_carrot.png", "Golden carrot"),   # GOLDEN_CARROT
    (176, "items/night_vision_potion.png", "Potion of Night Vision"),   # POTIONS_2
    (177, "items/regeneration_potion.png", "Potion of Regeneration"),   # POTIONS_2
    (178, "items/water_breathing_potion.png", "Potion of Water Breathing"),   # POTIONS_3
    (179, "items/jump_boost_potion.png", "Potion of Leaping"),   # POTIONS_3 (Jump Boost)
    (207, "items/leather_horse_armor.png", "Leather horse armor"),
    (208, "items/copper_horse_armor.png", "Copper horse armor"),
    (209, "items/iron_horse_armor.png", "Iron horse armor"),
    (210, "items/golden_horse_armor.png", "Golden horse armor"),
    (211, "items/diamond_horse_armor.png", "Diamond horse armor"),
    (212, "items/netherite_horse_armor.png", "Netherite horse armor"),
    (213, "items/bone.png", "Bone"),   # SKELETON
    (214, "items/arrow.png", "Arrow"),   # SKELETON
    (222, "items/bread.png", "Bread"),   # FOOD_ITEMS
    (223, "items/baked_potato.png", "Baked potato"),   # FOOD_ITEMS
    (224, "items/poisonous_potato.png", "Poisonous potato"),   # FOOD_ITEMS
    (225, "items/bow.png", "Bow"),   # PLAYER_BOW
    (240, "items/bow_pulling_0.png", "Bow (pulling 0)"),   # BOW_ANIM
    (241, "items/bow_pulling_1.png", "Bow (pulling 1)"),   # BOW_ANIM
    (242, "items/bow_pulling_2.png", "Bow (pulling 2)"),   # BOW_ANIM
    (249, "items/glow_berries.png", "Glow berries"),   # LUSH_GLOW_BERRIES
    (254, "items/copper_nugget.png", "Copper nugget"),
    (255, "items/iron_nugget.png", "Iron nugget"),
    (256, "items/book.png", "Book"),
    (264, "items/repeater.png", "Repeater item"),
    (265, "blocks/redstone_torch.png", "Redstone torch item (block texture fallback; item icon missing)"),
    # SPEARS: the last UI tiles (TextureAtlas.hpp: WoodenSpear .. DiamondSpear)
    (297, "items/wooden_spear.png", "Wooden spear"),
    (298, "items/stone_spear.png", "Stone spear"),
    (299, "items/copper_spear.png", "Copper spear"),
    (300, "items/iron_spear.png", "Iron spear"),
    (301, "items/golden_spear.png", "Golden spear"),
    (302, "items/diamond_spear.png", "Diamond spear"),
    (318, "items/melon_seeds.png", "Melon seeds"),   # MELON_STEMS
    (319, "items/pumpkin_seeds.png", "Pumpkin seeds"),
    (320, "items/chest_minecart.png", "Chest minecart"),   # CHEST_MINECART
    (311, "items/beetroot.png", "Beetroot"),   # BEETROOT_SEEDS
    (312, "items/beetroot_seeds.png", "Beetroot seeds"),
    (310, "entity/ender_pearl/ender_pearl.png", "Ender pearl"),   # REDSTONE_ENDER_PEARL
    (321, "items/phantom_membrane.png", "Phantom membrane"),   # REDSTONE_SLOW_FALLING
    (322, "items/slow_falling_potion.png", "Potion of slow falling"),   # REDSTONE_SLOW_FALLING
    (323, "items/splash_speed_potion.png", "Splash speed potion"),   # REDSTONE_SPLASH_ICONS
    (324, "items/splash_fire_resistance_potion.png", "Splash fire resistance potion"),   # REDSTONE_SPLASH_ICONS
    (325, "items/splash_night_vision_potion.png", "Splash night vision potion"),   # REDSTONE_SPLASH_ICONS
    (326, "items/splash_regeneration_potion.png", "Splash regeneration potion"),   # REDSTONE_SPLASH_ICONS
    (327, "items/splash_water_breathing_potion.png", "Splash water breathing potion"),   # REDSTONE_SPLASH_ICONS
    (328, "items/splash_jump_boost_potion.png", "Splash jump boost potion"),   # REDSTONE_SPLASH_ICONS
    (329, "items/splash_slowness_potion.png", "Splash slowness potion"),   # REDSTONE_SPLASH_ICONS
    (330, "items/splash_invisibility_potion.png", "Splash invisibility potion"),   # REDSTONE_SPLASH_ICONS
    (331, "items/splash_weakness_potion.png", "Splash weakness potion"),   # REDSTONE_SPLASH_ICONS
    (332, "items/splash_harming_potion.png", "Splash harming potion"),   # REDSTONE_SPLASH_ICONS
    (333, "items/splash_healing_potion.png", "Splash healing potion"),   # REDSTONE_SPLASH_ICONS
    (334, "items/emerald.png","Emerald"),
    (335, "items/cocoa_beans.png", "Cocoa beans"),   # COCOA
    (336, "items/poison_potion.png", "Potion of poison"),   # REDSTONE_POISON_POTION
    (337, "items/splash_poison_potion.png", "Splash potion of poison"),   # REDSTONE_POISON_POTION
    (340, "items/cookie.png", "Cookie"),   # COCOA_RECIPES
    (341, "items/trident.png", "Trident"),   # REDSTONE_TRIDENT_ITEM
    (1362, "items/blaze_rod.png", "Blaze rod"),   # REDSTONE_BLAZE_GHAST_ITEMS
    (1363, "items/ghast_tear.png", "Ghast tear"),   # REDSTONE_BLAZE_GHAST_ITEMS
    (1364, "items/blaze_powder.png", "Blaze powder"),   # REDSTONE_BLAZE_POWDER
    (1369, "items/strength_potion.png", "Potion of strength"),   # REDSTONE_STRENGTH_POTION
    (1370, "items/splash_strength_potion.png", "Splash potion of strength"),   # REDSTONE_STRENGTH_POTION
)

# Appended after the cave tiles to preserve all existing block atlas indices.
PATCHED_BLOCK_TILES = (
    (750, "blocks/nether_wart_stage0.png", "Nether wart stage 0"),
    (751, "blocks/nether_wart_stage1.png", "Nether wart stage 1"),
    (752, "blocks/nether_wart_stage2.png", "Nether wart stage 2"),
    (748, "blocks/white_stained_glass_pane.png", "White stained glass pane"),
    (749, "blocks/yellow_stained_glass_pane.png", "Yellow stained glass pane"),
    (745, "blocks/oxidized_copper_lantern.png", "Oxidized copper lantern"),
    (746, "blocks/waxed_cut_copper_slab.png", "Waxed cut copper"),
    (747, "blocks/waxed_cut_copper_stairs.png", "Waxed cut copper stairs"),
    (736, "blocks/short_dry_grass.png", "Short dry grass"),
    (701, "blocks/candle.png", "Candle"),
    (702, "blocks/candle_lit.png", "Candle (lit)"),
    (703, "blocks/white_candle.png", "White candle"),
    (704, "blocks/white_candle_lit.png", "White candle (lit)"),
    (705, "blocks/orange_candle.png", "Orange candle"),
    (706, "blocks/orange_candle_lit.png", "Orange candle (lit)"),
    (707, "blocks/magenta_candle.png", "Magenta candle"),
    (708, "blocks/magenta_candle_lit.png", "Magenta candle (lit)"),
    (709, "blocks/light_blue_candle.png", "Light blue candle"),
    (710, "blocks/light_blue_candle_lit.png", "Light blue candle (lit)"),
    (711, "blocks/yellow_candle.png", "Yellow candle"),
    (712, "blocks/yellow_candle_lit.png", "Yellow candle (lit)"),
    (713, "blocks/lime_candle.png", "Lime candle"),
    (714, "blocks/lime_candle_lit.png", "Lime candle (lit)"),
    (715, "blocks/pink_candle.png", "Pink candle"),
    (716, "blocks/pink_candle_lit.png", "Pink candle (lit)"),
    (717, "blocks/gray_candle.png", "Gray candle"),
    (718, "blocks/gray_candle_lit.png", "Gray candle (lit)"),
    (719, "blocks/light_gray_candle.png", "Light gray candle"),
    (720, "blocks/light_gray_candle_lit.png", "Light gray candle (lit)"),
    (721, "blocks/cyan_candle.png", "Cyan candle"),
    (722, "blocks/cyan_candle_lit.png", "Cyan candle (lit)"),
    (723, "blocks/purple_candle.png", "Purple candle"),
    (724, "blocks/purple_candle_lit.png", "Purple candle (lit)"),
    (725, "blocks/blue_candle.png", "Blue candle"),
    (726, "blocks/blue_candle_lit.png", "Blue candle (lit)"),
    (727, "blocks/brown_candle.png", "Brown candle"),
    (728, "blocks/brown_candle_lit.png", "Brown candle (lit)"),
    (729, "blocks/green_candle.png", "Green candle"),
    (730, "blocks/green_candle_lit.png", "Green candle (lit)"),
    (731, "blocks/red_candle.png", "Red candle"),
    (732, "blocks/red_candle_lit.png", "Red candle (lit)"),
    (733, "blocks/black_candle.png", "Black candle"),
    (734, "blocks/black_candle_lit.png", "Black candle (lit)"),
    (700, "blocks/waxed_oxidized_copper_trapdoor.png", "Waxed oxidized copper trapdoor"),
    (697, "blocks/glass_pane.png", "Glass pane"),
    (341, "blocks/melon_side.png", "Melon side"),
    (342, "blocks/melon_top.png", "Melon top"),
    (369, "blocks/stone_bricks.png", "Stone bricks"),
    (370, "blocks/chiseled_stone_bricks.png", "Chiseled stone bricks"),
    (371, "blocks/copper_grate.png", "Copper grate"),
    (372, "blocks/exposed_copper_grate.png", "Exposed copper grate"),
    (373, "blocks/weathered_copper_grate.png", "Weathered copper grate"),
    (374, "blocks/oxidized_copper_grate.png", "Oxidized copper grate"),
    (375, "blocks/chiseled_sandstone.png", "Chiseled sandstone"),
    (376, "blocks/cut_sandstone.png", "Cut sandstone"),
    (377, "blocks/red_sandstone.png", "Red sandstone"),
    (378, "blocks/red_sandstone_top.png", "Red sandstone top"),
    (379, "blocks/red_sandstone_bottom.png", "Red sandstone bottom"),
    (380, "blocks/chiseled_red_sandstone.png", "Chiseled red sandstone"),
    (381, "blocks/cut_red_sandstone.png", "Cut red sandstone"),
    (382, "blocks/cobbled_deepslate.png", "Cobbled deepslate"),
    (383, "blocks/chiseled_deepslate.png", "Chiseled deepslate"),
    (384, "blocks/polished_deepslate.png", "Polished deepslate"),
    (385, "blocks/deepslate_bricks.png", "Deepslate bricks"),
    (386, "blocks/cracked_deepslate_bricks.png", "Cracked deepslate bricks"),
    (387, "blocks/deepslate_tiles.png", "Deepslate tiles"),
    (388, "blocks/cracked_deepslate_tiles.png", "Cracked deepslate tiles"),
    (389, "blocks/polished_granite.png", "Polished granite"),
    (390, "blocks/polished_andesite.png", "Polished andesite"),
    (391, "blocks/polished_diorite.png", "Polished diorite"),
    (392, "blocks/chiseled_tuff.png", "Chiseled tuff"),
    (393, "blocks/polished_tuff.png", "Polished tuff"),
    (394, "blocks/tuff_bricks.png", "Tuff bricks"),
    (395, "blocks/chiseled_tuff_bricks.png", "Chiseled tuff bricks"),
    (396, "blocks/blue_ice.png", "Blue ice"),
    (397, "blocks/packed_ice.png", "Packed ice"),
    (398, "blocks/powder_snow.png", "Powder snow"),
    (399, "blocks/raw_copper_block.png", "Block of raw copper"),
    (400, "blocks/redstone_block.png", "Redstone block"),
    (401, "blocks/lapis_block.png", "Lapis lazuli block"),
    (402, "blocks/torch.png", "Torch"),
    (403, "blocks/magenta_terracotta.png", "Magenta terracotta"),
    (404, "blocks/light_blue_terracotta.png", "Light blue terracotta"),
    (405, "blocks/lime_terracotta.png", "Lime terracotta"),
    (406, "blocks/pink_terracotta.png", "Pink terracotta"),
    (407, "blocks/gray_terracotta.png", "Gray terracotta"),
    (408, "blocks/cyan_terracotta.png", "Cyan terracotta"),
    (409, "blocks/purple_terracotta.png", "Purple terracotta"),
    (410, "blocks/blue_terracotta.png", "Blue terracotta"),
    (411, "blocks/green_terracotta.png", "Green terracotta"),
    (412, "blocks/black_terracotta.png", "Black terracotta"),
    (413, "blocks/white_glazed_terracotta.png", "White glazed terracotta"),
    (414, "blocks/orange_glazed_terracotta.png", "Orange glazed terracotta"),
    (415, "blocks/magenta_glazed_terracotta.png", "Magenta glazed terracotta"),
    (416, "blocks/light_blue_glazed_terracotta.png", "Light blue glazed terracotta"),
    (417, "blocks/yellow_glazed_terracotta.png", "Yellow glazed terracotta"),
    (418, "blocks/lime_glazed_terracotta.png", "Lime glazed terracotta"),
    (419, "blocks/pink_glazed_terracotta.png", "Pink glazed terracotta"),
    (420, "blocks/gray_glazed_terracotta.png", "Gray glazed terracotta"),
    (421, "blocks/light_gray_glazed_terracotta.png", "Light gray glazed terracotta"),
    (422, "blocks/cyan_glazed_terracotta.png", "Cyan glazed terracotta"),
    (423, "blocks/purple_glazed_terracotta.png", "Purple glazed terracotta"),
    (424, "blocks/blue_glazed_terracotta.png", "Blue glazed terracotta"),
    (425, "blocks/brown_glazed_terracotta.png", "Brown glazed terracotta"),
    (426, "blocks/green_glazed_terracotta.png", "Green glazed terracotta"),
    (427, "blocks/red_glazed_terracotta.png", "Red glazed terracotta"),
    (428, "blocks/black_glazed_terracotta.png", "Black glazed terracotta"),
    (429, "blocks/pale_oak_log.png", "Pale oak log side"),   # PALE_ATLAS_FIX
    (430, "blocks/pale_oak_log_top.png", "Pale oak log top"),   # PALE_ATLAS_FIX
    (431, "blocks/stripped_pale_oak_log.png", "Stripped pale oak log side"),   # PALE_ATLAS_FIX
    (432, "blocks/stripped_pale_oak_log_top.png", "Stripped pale oak log top"),   # PALE_ATLAS_FIX
    (433, "blocks/pale_oak_leaves.png", "Pale oak leaves"),   # PALE_ATLAS_FIX
    (434, "blocks/pale_moss_block.png", "Pale moss block"),   # PALE_ATLAS_FIX
    (435, "blocks/pale_moss_carpet.png", "Pale moss carpet"),   # PALE_ATLAS_FIX
    (436, "blocks/pale_hanging_moss.png", "Pale hanging moss"),   # PALE_ATLAS_FIX
    (437, "blocks/pale_hanging_moss_tip.png", "Pale hanging moss tip"),   # PALE_ATLAS_FIX
    (438, "blocks/closed_eyeblossom.png", "Closed eyeblossom"),   # PALE_ATLAS_FIX
    (439, "blocks/open_eyeblossom_lit.png", "Open eyeblossom"),   # PALE_ATLAS_FIX
    (466, "blocks/obsidian.png", "Obsidian"),
    (467, "blocks/nether_portal.png", "Nether portal"),
    (468, "blocks/netherrack.png", "Netherrack"),
    (469, "blocks/blackstone_top.png", "Blackstone top"),
    (470, "blocks/blackstone.png", "Blackstone side"),
    (357, "blocks/mangrove_log.png", "Mangrove log side"),   # ATLAS_ENUM_FIX
    (358, "blocks/mangrove_log_top.png", "Mangrove log top"),   # ATLAS_ENUM_FIX
    (359, "blocks/stripped_mangrove_log.png", "Stripped mangrove log side"),   # ATLAS_ENUM_FIX
    (360, "blocks/stripped_mangrove_log_top.png", "Stripped mangrove log top"),   # ATLAS_ENUM_FIX
    (361, "blocks/mangrove_leaves.png", "Mangrove leaves"),   # ATLAS_ENUM_FIX
    (362, "blocks/mangrove_roots_side.png", "Mangrove roots side"),   # ATLAS_ENUM_FIX
    (363, "blocks/mangrove_roots_top.png", "Mangrove roots top"),   # ATLAS_ENUM_FIX
    (364, "blocks/muddy_mangrove_roots_side.png", "Muddy mangrove roots side"),   # ATLAS_ENUM_FIX
    (365, "blocks/muddy_mangrove_roots_top.png", "Muddy mangrove roots top"),   # ATLAS_ENUM_FIX
    (366, "blocks/mangrove_propagule_hanging.png", "Mangrove propagule"),   # ATLAS_ENUM_FIX
    # LUSH_CAVES: same order as the TextureTile enum
    (449, "blocks/moss_block.png", "Moss block"),
    (450, "blocks/moss_carpet.png", "Moss carpet"),
    (451, "blocks/rooted_dirt.png", "Rooted dirt"),
    (452, "blocks/hanging_roots.png", "Hanging roots"),
    (453, "blocks/azalea_side.png", "Azalea"),
    (454, "blocks/flowering_azalea_side.png", "Flowering azalea"),
    (455, "blocks/azalea_leaves.png", "Azalea leaves"),
    (456, "blocks/flowering_azalea_leaves.png", "Flowering azalea leaves"),
    (457, "blocks/cave_vines.png", "Cave vines tip"),
    (458, "blocks/cave_vines_lit.png", "Cave vines tip with glow berries"),
    (459, "blocks/cave_vines_plant.png", "Cave vines"),
    (460, "blocks/cave_vines_plant_lit.png", "Cave vines with glow berries"),
    (461, "blocks/spore_blossom.png", "Spore blossom"),
    (462, "blocks/big_dripleaf_top.png", "Big dripleaf"),
    (463, "blocks/big_dripleaf_stem.png", "Big dripleaf stem"),
    (464, "blocks/small_dripleaf_stem_bottom.png", "Small dripleaf stem"),
    (465, "blocks/small_dripleaf_side.png", "Small dripleaf"),
    (477, "blocks/composter_side.png", "Composter side"),
    (478, "blocks/composter_top.png", "Composter top"),
    (479, "blocks/composter_bottom.png", "Composter bottom"),
    (480, "blocks/composter_compost.png", "Composter compost"),
    (481, "blocks/composter_ready.png", "Composter ready"),
    (482, "blocks/barrel_side.png", "Barrel side"),
    (483, "blocks/barrel_top.png", "Barrel top"),
    (484, "blocks/barrel_bottom.png", "Barrel bottom"),
    (485, "blocks/barrel_top_open.png", "Barrel open top"),
    (486, "blocks/blast_furnace_front.png", "Blast furnace front"),
    (487, "blocks/blast_furnace_front_on.png", "Blast furnace lit front"),
    (488, "blocks/blast_furnace_side.png", "Blast furnace side"),
    (489, "blocks/blast_furnace_top.png", "Blast furnace top"),
    (490, "blocks/smoker_front.png", "Smoker front"),
    (491, "blocks/smoker_front_on.png", "Lit smoker front"),
    (492, "blocks/smoker_side.png", "Smoker side"),
    (493, "blocks/smoker_top.png", "Smoker top"),
    (494, "blocks/smoker_bottom.png", "Smoker bottom"),
    (495, "blocks/fletching_table_front.png", "Fletching table front"),
    (496, "blocks/fletching_table_side.png", "Fletching table side"),
    (497, "blocks/fletching_table_top.png", "Fletching table top"),
    (498, "blocks/grindstone_pivot.png", "Grindstone pivot"),
    (499, "blocks/grindstone_round.png", "Grindstone wheel"),
    (500, "blocks/grindstone_side.png", "Grindstone side"),
    (501, "blocks/loom_bottom.png", "Loom bottom"),
    (502, "blocks/loom_front.png", "Loom front"),
    (503, "blocks/loom_side.png", "Loom side"),
    (504, "blocks/loom_top.png", "Loom top"),
    (505, "blocks/lectern_base.png", "Lectern base"),
    (506, "blocks/lectern_front.png", "Lectern front"),
    (507, "blocks/lectern_sides.png", "Lectern sides"),
    (508, "blocks/lectern_top.png", "Lectern top"),
    (509, "blocks/cauldron_bottom.png", "Cauldron bottom"),
    (510, "blocks/cauldron_inner.png", "Cauldron inside"),
    (511, "blocks/cauldron_side.png", "Cauldron side"),
    (512, "blocks/cauldron_top.png", "Cauldron top"),
    (513, "blocks/lantern.png", "Lantern"),
    (514, "blocks/bookshelf.png", "Bookshelf"),
    (515, "blocks/jack_o_lantern.png", "Jack o lantern"),
    (516, "blocks/pumpkin_side.png", "Pumpkin side"),
    (517, "blocks/pumpkin_top.png", "Pumpkin top"),
    (518, "blocks/carved_pumpkin.png", "Carved pumpkin"),
    (519, "blocks/beetroots_stage0.png", "Beetroots stage 0"),
    (520, "blocks/beetroots_stage1.png", "Beetroots stage 1"),
    (521, "blocks/beetroots_stage2.png", "Beetroots stage 2"),
    (522, "blocks/beetroots_stage3.png", "Beetroots stage 3"),
    (523, "blocks/smooth_stone.png", "Smooth stone"),
    (524, "blocks/smooth_stone_slab_side.png", "Smooth stone slab side"),
    (525, "blocks/white_wool.png", "White wool"),
    (526, "blocks/orange_wool.png", "Orange wool"),
    (527, "blocks/magenta_wool.png", "Magenta wool"),
    (528, "blocks/light_blue_wool.png", "Light blue wool"),
    (529, "blocks/yellow_wool.png", "Yellow wool"),
    (530, "blocks/lime_wool.png", "Lime wool"),
    (531, "blocks/pink_wool.png", "Pink wool"),
    (532, "blocks/gray_wool.png", "Gray wool"),
    (533, "blocks/light_gray_wool.png", "Light gray wool"),
    (534, "blocks/cyan_wool.png", "Cyan wool"),
    (535, "blocks/purple_wool.png", "Purple wool"),
    (536, "blocks/blue_wool.png", "Blue wool"),
    (537, "blocks/brown_wool.png", "Brown wool"),
    (538, "blocks/green_wool.png", "Green wool"),
    (539, "blocks/red_wool.png", "Red wool"),
    (540, "blocks/black_wool.png", "Black wool"),
    (541, "blocks/oak_sapling.png", "Oak sapling"),
    (542, "blocks/spruce_sapling.png", "Spruce sapling"),
    (543, "blocks/birch_sapling.png", "Birch sapling"),
    (544, "blocks/dark_oak_sapling.png", "Dark oak sapling"),
    (545, "blocks/cherry_sapling.png", "Cherry sapling"),
    (546, "blocks/pale_oak_sapling.png", "Pale oak sapling"),
    (547, "blocks/mangrove_propagule.png", "Mangrove propagule"),
    (548, "blocks/redstone.png", "Redstone dust"),
    (549, "blocks/lever.png", "Lever"),
    (550, "blocks/redstone_lamp.png", "Redstone lamp"),
    (551, "blocks/redstone_lamp_on.png", "Redstone lamp powered"),
    (552, "blocks/repeater.png", "Repeater"),
    (553, "blocks/repeater_on.png", "Powered repeater"),
    (554, "blocks/redstone_torch_off.png", "Unlit redstone torch"),
    (555, "blocks/redstone_torch.png", "Redstone torch"),
    (556, "blocks/oak_button.png", "Oak button"),
    (557, "blocks/spruce_button.png", "Spruce button"),
    (558, "blocks/birch_button.png", "Birch button"),
    (559, "blocks/jungle_button.png", "Jungle button"),
    (560, "blocks/acacia_button.png", "Acacia button"),
    (561, "blocks/dark_oak_button.png", "Dark oak button"),
    (562, "blocks/mangrove_button.png", "Mangrove button"),
    (563, "blocks/cherry_button.png", "Cherry button"),
    (564, "blocks/pale_oak_button.png", "Pale oak button"),
    (565, "blocks/bamboo_button.png", "Bamboo button"),
    (566, "blocks/crimson_button.png", "Crimson button"),
    (567, "blocks/warped_button.png", "Warped button"),
    (568, "blocks/polished_blackstone_button.png", "Polished blackstone button"),
    (569, "blocks/stone_button.png", "Stone button"),
    (570, "blocks/oak_planks.png", "Oak pressure plate texture fallback (source file missing)"),
    (571, "blocks/spruce_pressure_plate.png", "Spruce pressure plate"),
    (572, "blocks/birch_pressure_plate.png", "Birch pressure plate"),
    (573, "blocks/jungle_pressure_plate.png", "Jungle pressure plate"),
    (574, "blocks/acacia_pressure_plate.png", "Acacia pressure plate"),
    (575, "blocks/dark_oak_pressure_plate.png", "Dark oak pressure plate"),
    (576, "blocks/mangrove_pressure_plate.png", "Mangrove pressure plate"),
    (577, "blocks/cherry_pressure_plate.png", "Cherry pressure plate"),
    (578, "blocks/pale_oak_pressure_plate.png", "Pale oak pressure plate"),
    (579, "blocks/bamboo_pressure_plate.png", "Bamboo pressure plate"),
    (580, "blocks/crimson_pressure_plate.png", "Crimson pressure plate"),
    (581, "blocks/warped_pressure_plate.png", "Warped pressure plate"),
    (582, "blocks/polished_blackstone_pressure_plate.png", "Polished blackstone pressure plate"),
    (583, "blocks/stone_pressure_plate.png", "Stone pressure plate"),
    (584, "blocks/light_weighted_pressure_plate.png", "Light weighted pressure plate"),
    (585, "blocks/heavy_weighted_pressure_plate.png", "Heavy weighted pressure plate"),
    # REDSTONE_PISTON_RENDER
    (586, "blocks/piston_top.png", "Piston top"),
    (587, "blocks/piston_top_sticky.png", "Sticky piston top"),
    (588, "blocks/piston_bottom.png", "Piston bottom"),
    (589, "blocks/piston_inner.png", "Piston inner"),
    (590, "blocks/piston_side.png", "Piston side"),
    # LUSH_EXTRAS: the 3D azalea
    (591, "blocks/azalea_top.png", "Azalea top"),
    (592, "blocks/flowering_azalea_top.png", "Flowering azalea top"),
    (593, "blocks/azalea_plant.png", "Azalea stem"),
    # REDSTONE_NOTE_DAYLIGHT
    (597, "blocks/note_block.png", "Note block"),
    (598, "blocks/daylight_detector_top.png", "Daylight sensor top"),
    (599, "blocks/daylight_detector_side.png", "Daylight sensor side"),
    # REDSTONE_DUST_SHAPE
    (601, "blocks/redstone_dust_dot.png", "Redstone dust dot"),
    (602, "blocks/redstone_dust_line0.png", "Redstone dust line 0"),
    (603, "blocks/redstone_dust_line1.png", "Redstone dust line 1"),
    (600, "blocks/daylight_detector_inverted_top.png", "Daylight sensor inverted top"),
    # REDSTONE_OBSERVER_TARGET
    (604, "blocks/observer_front.png", "Observer front"),
    (605, "blocks/observer_back.png", "Observer back"),
    (606, "blocks/observer_back_on.png", "Observer back (powered)"),
    (607, "blocks/observer_side.png", "Observer side"),
    (608, "blocks/observer_top.png", "Observer top"),
    (609, "blocks/target_side.png", "Target side"),
    (610, "blocks/target_top.png", "Target top"),
    (611, "blocks/tnt_side.png", "TNT side"),
    (612, "blocks/tnt_top.png", "TNT top"),
    (613, "blocks/tnt_bottom.png", "TNT bottom"),
    (614, "composite:tnt_flash_side", "Flashing TNT side"),
    (615, "composite:tnt_flash_top", "Flashing TNT top"),
    (616, "composite:tnt_flash_bottom", "Flashing TNT bottom"),
    (617, "blocks/prismarine.png", "Prismarine"),
    (618, "blocks/prismarine_bricks.png", "Prismarine bricks"),
    (619, "blocks/dark_prismarine.png", "Dark prismarine"),
    (620, "blocks/sea_lantern.png", "Sea lantern"),
    # REDSTONE_DISPENSER
    (621, "blocks/dispenser_front.png", "dispenser_front"),
    (622, "blocks/dispenser_front_vertical.png", "dispenser_front_vertical"),
    (623, "blocks/dropper_front.png", "dropper_front"),
    (624, "blocks/dropper_front_vertical.png", "dropper_front_vertical"),
    # BAMBOO_JUNGLE: same order as the TextureTile enum
    (625, "blocks/bamboo_stalk.png", "Bamboo stalk"),
    (626, "blocks/bamboo_small_leaves.png", "Bamboo small leaves"),
    (627, "blocks/bamboo_large_leaves.png", "Bamboo large leaves"),
    (628, "blocks/bamboo_singleleaf.png", "Bamboo sapling"),
    # SEA_FLOOR_CORAL_DEAD: wall-fan textures are deferred.
    (629, "blocks/dead_tube_coral_block.png", "Dead tube coral block"),
    (630, "blocks/dead_brain_coral_block.png", "Dead brain coral block"),
    (631, "blocks/dead_bubble_coral_block.png", "Dead bubble coral block"),
    (632, "blocks/dead_fire_coral_block.png", "Dead fire coral block"),
    (633, "blocks/dead_horn_coral_block.png", "Dead horn coral block"),
    (634, "plants/dead_tube_coral.png", "Dead tube coral"),
    (635, "plants/dead_brain_coral.png", "Dead brain coral"),
    (636, "plants/dead_bubble_coral.png", "Dead bubble coral"),
    (637, "plants/dead_fire_coral.png", "Dead fire coral"),
    (638, "plants/dead_horn_coral.png", "Dead horn coral"),
    (639, "plants/dead_tube_coral_fan.png", "Dead tube coral fan"),
    (640, "plants/dead_brain_coral_fan.png", "Dead brain coral fan"),
    (641, "plants/dead_bubble_coral_fan.png", "Dead bubble coral fan"),
    (642, "plants/dead_fire_coral_fan.png", "Dead fire coral fan"),
    (643, "plants/dead_horn_coral_fan.png", "Dead horn coral fan"),
    # REDSTONE_COMPARATOR
    (644, "blocks/comparator.png", "Comparator"),
    (645, "blocks/comparator_on.png", "Powered comparator"),
    (646, "blocks/crying_obsidian.png",'Crying obsidian'),
    (647, "blocks/quartz_block_bottom.png",'Quartz block bottom'),
    (648, "blocks/quartz_block_side.png",'Quartz block side'),
    (649, "blocks/quartz_block_top.png","Quartz block top"),
    # REDSTONE_NEW_SAPLINGS
    (650, "blocks/jungle_sapling.png", "Jungle sapling"),
    (651, "blocks/acacia_sapling.png", "Acacia sapling"),
    # ENCHANTING
    (652, "blocks/enchanting_table_top.png", "Enchanting table top"),
    (653, "blocks/enchanting_table_bottom.png", "Enchanting table bottom"),
    (654, "blocks/enchanting_table_side.png", "Enchanting table side"),
    # TRAPPED_CHEST_TEXTURES: cut from entity/chest/trapped.png like the chest
    (655, "composite:trapped_top", "Trapped chest top"),
    (656, "composite:trapped_side", "Trapped chest side"),
    (657, "composite:trapped_front", "Trapped chest front"),
    # TRIPWIRE
    (658, "blocks/tripwire_hook.png", "Tripwire hook"),
    (659, "blocks/tripwire.png", "Tripwire"),
    # COPPER_BULB
    (660, "blocks/copper_bulb.png", "Copper bulb"),
    (661, "blocks/copper_bulb_powered.png", "Copper bulb powered"),
    (662, "blocks/copper_bulb_lit.png", "Copper bulb lit"),
    (663, "blocks/copper_bulb_lit_powered.png", "Copper bulb lit powered"),
    (664, "blocks/exposed_copper_bulb.png", "Exposed copper bulb"),
    (665, "blocks/exposed_copper_bulb_powered.png", "Exposed copper bulb powered"),
    (666, "blocks/exposed_copper_bulb_lit.png", "Exposed copper bulb lit"),
    (667, "blocks/exposed_copper_bulb_lit_powered.png", "Exposed copper bulb lit powered"),
    (668, "blocks/weathered_copper_bulb.png", "Weathered copper bulb"),
    (669, "blocks/weathered_copper_bulb_powered.png", "Weathered copper bulb powered"),
    (670, "blocks/weathered_copper_bulb_lit.png", "Weathered copper bulb lit"),
    (671, "blocks/weathered_copper_bulb_lit_powered.png", "Weathered copper bulb lit powered"),
    (672, "blocks/oxidized_copper_bulb.png", "Oxidized copper bulb"),
    (673, "blocks/oxidized_copper_bulb_powered.png", "Oxidized copper bulb powered"),
    (674, "blocks/oxidized_copper_bulb_lit.png", "Oxidized copper bulb lit"),
    (675, "blocks/oxidized_copper_bulb_lit_powered.png", "Oxidized copper bulb lit powered"),
    # HONEY_BLOCK
    (676, "blocks/honey_block_top.png", "Honey block top"),
    (677, "blocks/honey_block_side.png", "Honey block side"),
    (678, "blocks/honey_block_bottom.png", "Honey block bottom"),
    # CRAFTER
    (679, "blocks/crafter_top.png", "Crafter top"),
    (680, "blocks/crafter_top_triggered.png", "Crafter top triggered"),
    (681, "blocks/crafter_bottom.png", "Crafter bottom"),
    (682, "blocks/crafter_north.png", "Crafter north (mouth)"),
    (683, "blocks/crafter_south.png", "Crafter south (back)"),
    (684, "blocks/crafter_south_triggered.png", "Crafter south triggered"),
    (685, "blocks/crafter_east.png", "Crafter east"),
    (686, "blocks/crafter_east_triggered.png", "Crafter east triggered"),
    (687, "blocks/crafter_west.png", "Crafter west"),
    (697, "blocks/melon_stem.png", "Melon / pumpkin stem"),   # MELON_STEMS
    (688, "blocks/crafter_west_triggered.png", "Crafter west triggered"),
    (801, "blocks/cocoa_stage0.png", "Cocoa stage 0"),   # COCOA
    (802, "blocks/cocoa_stage1.png", "Cocoa stage 1"),   # COCOA
    (803, "blocks/cocoa_stage2.png", "Cocoa stage 2"),   # COCOA
    (804, "blocks/bell_top.png", "Bell top"),   # BELL
    (805, "blocks/bell_side.png", "Bell side"),   # BELL
    (806, "blocks/bell_bottom.png", "Bell bottom"),   # BELL
    (807, "blocks/anvil.png", "anvil"),   # ANVIL
    (808, "blocks/anvil_top.png", "anvil_top"),   # ANVIL
    (809, "blocks/chipped_anvil_top.png", "chipped_anvil_top"),   # ANVIL
    (810, "blocks/damaged_anvil_top.png", "damaged_anvil_top"),   # ANVIL
)

# Item sprites are 16x16: they are centred in the 18x18 cell (1px transparent
# border) instead of being stretched, so every pixel stays square.
CENTERED_UI_TILES = {
    "items/cod.png",   # FISH_ITEMS
    "items/salmon.png",   # FISH_ITEMS
    "items/tropical_fish.png",   # FISH_ITEMS
    "items/cooked_cod.png",   # FISH_ITEMS
    "items/cooked_salmon.png",   # FISH_ITEMS
    "items/ink_sac.png",   # FISH_ITEMS
    "items/snowball.png",   # SNOWBALL
    "items/wooden_pickaxe.png", "items/wooden_axe.png", "items/stick.png",
    "items/sweet_berries.png",
    "items/stone_pickaxe.png", "items/stone_axe.png",
    "items/iron_pickaxe.png", "items/iron_axe.png", "items/iron_sword.png",
    "items/coal.png", "items/raw_iron.png","items/diamond.png",
    "items/diamond_pickaxe.png",
    "items/diamond_axe.png",
    "items/diamond_sword.png",
    "items/iron_ingot.png",
    "items/charcoal.png",
    "items/beef.png", "items/cooked_beef.png",
    "items/mutton.png", "items/cooked_mutton.png", "items/rotten_flesh.png",
    "items/wheat_seeds.png", "items/apple.png",
    "items/carrot.png",   # CARROT_ICON
    "items/wheat.png",   # WHEAT_ICON
    "blocks/white_bed_foot_up.png", "blocks/white_wool.png", "items/flint.png",
    "items/flint_and_steel.png",
    "items/gunpowder.png",
    "items/leather.png", "items/shears.png", "items/raw_copper.png",
    "items/copper_ingot.png", "items/raw_gold.png", "items/gold_ingot.png",
    "items/wooden_shovel.png", "items/wooden_hoe.png", "items/wooden_sword.png",
    "items/stone_shovel.png", "items/stone_hoe.png", "items/stone_sword.png",
    "items/iron_shovel.png", "items/iron_hoe.png",
    "items/diamond_shovel.png", "items/diamond_hoe.png",
    "items/golden_pickaxe.png", "items/golden_axe.png",
    "items/golden_shovel.png", "items/golden_hoe.png", "items/golden_sword.png",
    "items/copper_pickaxe.png", "items/copper_axe.png", "items/copper_shovel.png",
    "items/copper_hoe.png", "items/copper_sword.png",
    "items/netherite_pickaxe.png", "items/netherite_axe.png",
    "items/netherite_shovel.png", "items/netherite_hoe.png",
    "items/netherite_sword.png",
    "blocks/wheat_stage7.png", "blocks/carrots_stage3.png",
    "blocks/potato.png", "items/rabbit.png", "items/cooked_rabbit.png",
    "items/rabbit_foot.png", "items/rabbit.png", "items/cooked_rabbit.png",
    "items/rabbit_foot.png",
    "items/bucket.png", "items/water_bucket.png",
    "items/chicken.png", "items/cooked_chicken.png",
    "items/feather.png", "items/egg.png",
    "items/brush.png", "items/armadillo_scute.png",
    "items/white_dye.png",
    "items/orange_dye.png",
    "items/magenta_dye.png",
    "items/light_blue_dye.png",
    "items/yellow_dye.png",
    "items/lime_dye.png",
    "items/pink_dye.png",
    "items/gray_dye.png",
    "items/light_gray_dye.png",
    "items/cyan_dye.png",
    "items/purple_dye.png",
    "items/blue_dye.png",
    "items/brown_dye.png",
    "items/green_dye.png",
    "items/red_dye.png",
    "items/black_dye.png",
    "items/nautilus_shell.png",
    "items/pufferfish.png", "items/saddle.png",
}


def paeth_predictor(left, above, upper_left):
    estimate = left + above - upper_left
    distances = (abs(estimate - left), abs(estimate - above), abs(estimate - upper_left))
    return (left, above, upper_left)[distances.index(min(distances))]


def _unfilter_scanlines(decoded, width, height, channels, bit_depth, path):
    bits_per_pixel = channels * bit_depth
    stride = (width * bits_per_pixel + 7) // 8
    filter_bpp = max(1, (bits_per_pixel + 7) // 8)
    if len(decoded) != height * (stride + 1):
        raise ValueError(f"unexpected decoded pixel data size in {path}")

    rows = []
    previous = bytearray(stride)
    cursor = 0
    for _ in range(height):
        filter_type = decoded[cursor]
        cursor += 1
        scanline = bytearray(decoded[cursor:cursor + stride])
        cursor += stride
        for index in range(stride):
            left = scanline[index - filter_bpp] if index >= filter_bpp else 0
            above = previous[index]
            upper_left = previous[index - filter_bpp] if index >= filter_bpp else 0
            if filter_type == 1:
                scanline[index] = (scanline[index] + left) & 0xFF
            elif filter_type == 2:
                scanline[index] = (scanline[index] + above) & 0xFF
            elif filter_type == 3:
                scanline[index] = (scanline[index] + (left + above) // 2) & 0xFF
            elif filter_type == 4:
                scanline[index] = (
                    scanline[index] + paeth_predictor(left, above, upper_left)
                ) & 0xFF
            elif filter_type != 0:
                raise ValueError(f"unsupported PNG filter {filter_type} in {path}")
        rows.append(scanline)
        previous = scanline
    return rows


def _samples(scanline, pixel_index, channels, bit_depth):
    if bit_depth == 8:
        start = pixel_index * channels
        return tuple(scanline[start:start + channels])
    if bit_depth == 16:
        start = pixel_index * channels * 2
        return tuple(
            (scanline[start + channel * 2] << 8)
            | scanline[start + channel * 2 + 1]
            for channel in range(channels)
        )
    bit_offset = pixel_index * bit_depth
    shift = 8 - bit_depth - bit_offset % 8
    mask = (1 << bit_depth) - 1
    return ((scanline[bit_offset // 8] >> shift) & mask,)


def read_rgba_png(path):
    data = path.read_bytes()
    if not data.startswith(PNG_SIGNATURE):
        raise ValueError(f"{path} is not a PNG")

    offset = len(PNG_SIGNATURE)
    width = height = bit_depth = color_type = interlace = None
    palette = transparency = None
    compressed = bytearray()
    while offset < len(data):
        if offset + 12 > len(data):
            raise ValueError(f"truncated PNG chunk in {path}")
        length = struct.unpack_from(">I", data, offset)[0]
        kind = data[offset + 4:offset + 8]
        start = offset + 8
        end = start + length
        if end + 4 > len(data):
            raise ValueError(f"truncated PNG chunk in {path}")
        payload = data[start:end]
        expected_crc = struct.unpack_from(">I", data, end)[0]
        if zlib.crc32(kind + payload) & 0xFFFFFFFF != expected_crc:
            raise ValueError(f"invalid PNG chunk checksum in {path}")
        offset = end + 4

        if kind == b"IHDR":
            if len(payload) != 13:
                raise ValueError(f"invalid PNG header in {path}")
            width, height, bit_depth, color_type, compression, filtering, interlace = (
                struct.unpack(">IIBBBBB", payload)
            )
            if compression != 0 or filtering != 0:
                raise ValueError(f"unsupported PNG compression or filter method in {path}")
        elif kind == b"PLTE":
            palette = payload
        elif kind == b"tRNS":
            transparency = payload
        elif kind == b"IDAT":
            compressed.extend(payload)
        elif kind == b"IEND":
            break

    channels_by_type = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}
    if width is None or height is None or width <= 0 or height <= 0:
        raise ValueError(f"invalid PNG dimensions in {path}")
    if color_type not in channels_by_type or interlace != 0:
        raise ValueError(f"unsupported PNG color type or interlacing in {path}")
    allowed_depths = {
        0: (1, 2, 4, 8, 16),
        2: (8, 16),
        3: (1, 2, 4, 8),
        4: (8, 16),
        6: (8, 16),
    }
    if bit_depth not in allowed_depths[color_type]:
        raise ValueError(f"unsupported PNG bit depth in {path}")
    if color_type == 3 and (palette is None or len(palette) % 3 != 0):
        raise ValueError(f"indexed PNG has an invalid palette in {path}")

    channels = channels_by_type[color_type]
    rows = _unfilter_scanlines(
        zlib.decompress(compressed), width, height, channels, bit_depth, path
    )
    maximum = (1 << bit_depth) - 1
    rgba_rows = []
    for row in rows:
        rgba = bytearray(width * 4)
        for x in range(width):
            values = _samples(row, x, channels, bit_depth)
            if color_type == 0:
                gray = (values[0] * 255 + maximum // 2) // maximum
                alpha = 0 if transparency is not None and values[0] == int.from_bytes(
                    transparency[:2], "big"
                ) else 255
                pixel = (gray, gray, gray, alpha)
            elif color_type == 2:
                rgb = tuple((value * 255 + maximum // 2) // maximum for value in values)
                transparent_rgb = (
                    tuple(int.from_bytes(transparency[i:i + 2], "big")
                          for i in (0, 2, 4))
                    if transparency is not None else None
                )
                pixel = (*rgb, 0 if values == transparent_rgb else 255)
            elif color_type == 3:
                palette_index = values[0]
                palette_offset = palette_index * 3
                if palette_offset + 2 >= len(palette):
                    raise ValueError(f"palette index out of range in {path}")
                alpha = transparency[palette_index] if (
                    transparency is not None and palette_index < len(transparency)
                ) else 255
                pixel = (*palette[palette_offset:palette_offset + 3], alpha)
            elif color_type == 4:
                gray = (values[0] * 255 + maximum // 2) // maximum
                alpha = (values[1] * 255 + maximum // 2) // maximum
                pixel = (gray, gray, gray, alpha)
            else:
                pixel = tuple((value * 255 + maximum // 2) // maximum for value in values)
            rgba[x * 4:x * 4 + 4] = bytes(pixel)
        rgba_rows.append(rgba)
    return rgba_rows


def _resize_nearest(rows, source_width, source_height, target_size):
    if source_width == target_size and source_height == target_size:
        return rows
    result = []
    for y in range(target_size):
        source_y = min(source_height - 1, y * source_height // target_size)
        source_row = rows[source_y]
        output_row = bytearray(target_size * 4)
        for x in range(target_size):
            source_x = min(source_width - 1, x * source_width // target_size)
            output_row[x * 4:x * 4 + 4] = source_row[source_x * 4:source_x * 4 + 4]
        result.append(output_row)
    return result


def _center_in_tile(rows, source_width, source_height, target_size):
    if source_width > target_size or source_height > target_size:
        return _resize_nearest(rows, source_width, source_height, target_size)
    offset_x = (target_size - source_width) // 2
    offset_y = (target_size - source_height) // 2
    result = [bytearray(target_size * 4) for _ in range(target_size)]
    for y in range(source_height):
        start = offset_x * 4
        result[offset_y + y][start:start + source_width * 4] = rows[y]
    return result


def _resize_average(rows, source_width, source_height, size):
    """Shrink by averaging every source pixel a target pixel covers (alpha weighted)."""
    result = []
    for y in range(size):
        y0 = y * source_height // size
        y1 = max(y0 + 1, (y + 1) * source_height // size)
        line = bytearray(size * 4)
        for x in range(size):
            x0 = x * source_width // size
            x1 = max(x0 + 1, (x + 1) * source_width // size)
            red = green = blue = alpha = 0
            for row in rows[y0:y1]:
                for at in range(x0 * 4, x1 * 4, 4):
                    a = row[at + 3]
                    red += row[at] * a
                    green += row[at + 1] * a
                    blue += row[at + 2] * a
                    alpha += a
            if alpha:
                line[x * 4:x * 4 + 4] = bytes((
                    (red + alpha // 2) // alpha,
                    (green + alpha // 2) // alpha,
                    (blue + alpha // 2) // alpha,
                    (alpha + (y1 - y0) * (x1 - x0) // 2) // ((y1 - y0) * (x1 - x0)),
                ))
        result.append(line)
    return result


def _fit_with_icon_margin(rows, source_width, source_height, target_size):
    """Scale an imported icon to the tile.

    Pixel art that divides the tile (16, 32) is enlarged by a whole factor, so every pixel
    keeps the same size. Bigger renders are averaged down instead of skipping pixels.
    """
    if source_width <= target_size and source_height <= target_size:
        return _resize_nearest(rows, source_width, source_height, target_size)
    return _resize_average(rows, source_width, source_height, target_size)


def png_chunk(kind, payload):
    return (
        struct.pack(">I", len(payload))
        + kind
        + payload
        + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
    )


def write_png(path, rows, width):
    height = len(rows)
    raw = b"".join(b"\x00" + row for row in rows)
    header = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(
        PNG_SIGNATURE
        + png_chunk(b"IHDR", header)
        + png_chunk(b"IDAT", zlib.compress(raw, 9))
        + png_chunk(b"IEND", b"")
    )


def generate_speed_potion(source_dir):
    """Tint the potion liquid mask blue while preserving the vanilla bottle pixels."""
    generate_tinted_potion(source_dir, "speed_potion.png", (99, 156, 255))


def generate_healing_potion(source_dir):
    """Tint the potion liquid mask red while preserving the vanilla bottle pixels."""
    generate_tinted_potion(source_dir, "healing_potion.png", (255, 58, 58))


def generate_fire_resistance_potion(source_dir):
    """Tint the potion liquid mask orange while preserving the vanilla bottle pixels."""
    generate_tinted_potion(source_dir, "fire_resistance_potion.png", (255, 128, 32))


def generate_night_vision_potion(source_dir):
    generate_tinted_potion(source_dir, "night_vision_potion.png", (80, 70, 215))


def generate_regeneration_potion(source_dir):
    generate_tinted_potion(source_dir, "regeneration_potion.png", (235, 100, 190))


def generate_water_breathing_potion(source_dir):
    generate_tinted_potion(source_dir, "water_breathing_potion.png", (40, 135, 195))


def generate_jump_boost_potion(source_dir):
    generate_tinted_potion(source_dir, "jump_boost_potion.png", (70, 235, 90))


def generate_slowness_potion(source_dir):
    generate_tinted_potion(source_dir, "slowness_potion.png", (115, 135, 170))


def generate_harming_potion(source_dir):
    generate_tinted_potion(source_dir, "harming_potion.png", (160, 30, 50))


def generate_weakness_potion(source_dir):
    generate_tinted_potion(source_dir, "weakness_potion.png", (135, 145, 135))


def generate_invisibility_potion(source_dir):
    generate_tinted_potion(source_dir, "invisibility_potion.png", (175, 180, 200))


def generate_tinted_potion(source_dir, output_name, color):
    source_dir = Path(source_dir)
    bottle_path = resolve_tile_path(source_dir, "items/potion.png")
    overlay_path = resolve_tile_path(source_dir, "items/potion_overlay.png")
    if bottle_path is None or overlay_path is None:
        raise SystemExit("missing potion.png or potion_overlay.png under "
                         f"{source_dir / 'items'}")
    bottle = read_rgba_png(bottle_path)
    overlay = read_rgba_png(overlay_path)
    width = len(bottle[0]) // 4
    if width != 16 or len(bottle) != 16 or len(overlay[0]) != width * 4 \
            or len(overlay) != len(bottle):
        raise SystemExit("potion bottle and overlay textures must both be 16x16")
    tinted = [bytearray(row) for row in bottle]
    for y in range(16):
        for x in range(16):
            offset = x * 4
            mask = overlay[y][offset:offset + 4]
            if mask[3] == 0:
                continue
            shade = sum(mask[:3]) / (3.0 * 255.0)
            tinted[y][offset:offset + 4] = bytes((
                round(99 * shade), round(156 * shade), round(255 * shade), 255
            ))
    tinted = [bytearray(row) for row in bottle]
    for y in range(16):
        for x in range(16):
            offset = x * 4
            mask = overlay[y][offset:offset + 4]
            if mask[3] == 0:
                continue
            shade = sum(mask[:3]) / (3.0 * 255.0)
            tinted[y][offset:offset + 4] = bytes((
                round(color[0] * shade), round(color[1] * shade),
                round(color[2] * shade), 255
            ))
    write_png(source_dir / "items" / output_name, tinted, width)


def resolve_tile_path(source_dir, relative_path):
    """The listed path if it exists, otherwise the same file name found elsewhere
    under source_dir (textures get moved around between folder layouts)."""
    exact = Path(source_dir) / relative_path
    if exact.exists():
        return exact
    name = Path(relative_path).name
    found = sorted(Path(source_dir).rglob(name))
    found = [candidate for candidate in found if "__pycache__" not in candidate.parts]
    if not found:
        return None
    preferred = [c for c in found if c.parent.name == Path(relative_path).parent.name]
    chosen = (preferred or found)[0]
    print(f"note: {relative_path} not found, using {chosen}")
    return chosen


PLACEHOLDER_TILES = (
    "gui/recipe_book/button.png",
    "gui/recipe_book/button_highlighted.png",
)


def placeholder_rgba(relative_path):
    """20x18 recipe-book button: bevelled grey frame with a small green book."""
    width, height = 20, 18
    highlighted = relative_path.endswith("_highlighted.png")
    face = (0xa9, 0xb4, 0xd9) if highlighted else (0x8b, 0x8b, 0x8b)
    light, dark, edge = (0xff, 0xff, 0xff), (0x37, 0x37, 0x37), (0x00, 0x00, 0x00)
    cover, spine, pages = (0x2e, 0x8b, 0x3c), (0x1b, 0x5a, 0x26), (0xf2, 0xea, 0xd0)
    pixels = [[face for _ in range(width)] for _ in range(height)]
    for x in range(width):
        pixels[0][x] = pixels[height - 1][x] = edge
        pixels[1][x] = light if x < width - 1 else dark
        pixels[height - 2][x] = dark
    for y in range(height):
        pixels[y][0] = pixels[y][width - 1] = edge
        if 1 < y < height - 2:
            pixels[y][1] = light
            pixels[y][width - 2] = dark
    for y in range(4, 14):
        for x in range(5, 15):
            pixels[y][x] = cover
        pixels[y][5] = pixels[y][6] = spine
    for y in range(5, 13):
        for x in range(8, 14):
            pixels[y][x] = pages
    rows = []
    for row in pixels:
        data = bytearray()
        for r, g, b in row:
            data.extend((r, g, b, 255))
        rows.append(data)
    return rows


PLANT_TILES = {
    "short_grass": ("short_grass.png", "grass.png", "tallgrass.png"),
    "tall_grass_bottom": ("tall_grass_bottom.png", "double_plant_grass_bottom.png"),
    "tall_grass_top": ("tall_grass_top.png", "double_plant_grass_top.png"),
    "dandelion": ("dandelion.png", "flower_dandelion.png"),
    "poppy": ("poppy.png", "flower_poppy.png", "flower_rose.png", "rose.png"),
}


def _find_plant_file(source_dir, names):
    for name in names:
        found = [path for path in sorted(Path(source_dir).rglob(name))
                 if "__pycache__" not in path.parts]
        if found:
            in_blocks = [path for path in found if path.parent.name == "blocks"]
            return (in_blocks or found)[0]
    return None


def _plant_tile(rows):
    return _resize_nearest(rows, len(rows[0]) // 4, len(rows), BLOCK_TILE_SIZE)


def _placeholder_plant(part):
    """Tiny hand-drawn stand-in used only when no texture file can be found."""
    size = BLOCK_TILE_SIZE
    pixels = [[(0, 0, 0, 0) for _ in range(size)] for _ in range(size)]

    def put(x, y, colour):
        if 0 <= x < size and 0 <= y < size:
            pixels[y][x] = colour

    if part in ("dandelion", "poppy"):
        head = (240, 200, 20, 255) if part == "dandelion" else (200, 30, 30, 255)
        centre = (255, 240, 120, 255) if part == "dandelion" else (40, 20, 20, 255)
        for y in range(8, size):
            put(8, y, (60, 140, 40, 255))
        put(7, 12, (60, 140, 40, 255))
        put(9, 11, (60, 140, 40, 255))
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            put(8 + dx, 6 + dy, head)
        put(8, 6, centre)
    else:  # grey blades, tinted green by the shader
        for x, height in ((2, 9), (4, 12), (6, 8), (8, 13), (10, 9), (12, 11), (14, 7)):
            for y in range(size - height, size):
                shade = 120 + (x * 7 + y * 3) % 60
                put(x, y, (shade, shade, shade, 255))
                put(x + 1, y, (shade - 20, shade - 20, shade - 20, 255))
    rows = []
    for row in pixels:
        data = bytearray()
        for pixel in row:
            data.extend(pixel)
        rows.append(data)
    return rows


def plant_rgba(source_dir, part):
    path = _find_plant_file(source_dir, PLANT_TILES[part])
    if path is not None:
        return _plant_tile(read_rgba_png(path))
    if part.startswith("tall_grass"):
        both = _find_plant_file(source_dir, ("tall_grass.png",))
        if both is not None:
            rows = read_rgba_png(both)
            width = len(rows[0]) // 4
            if len(rows) == width * 2:  # one 16x32 sheet: upper half, lower half
                half = len(rows) // 2
                return _plant_tile(rows[:half] if part.endswith("top") else rows[half:])
            return _plant_tile(rows)
        print(f"note: no tall grass texture found for {part}, using short grass")
        return plant_rgba(source_dir, "short_grass")
    print(f"note: no texture found for {part}, drawing a placeholder "
          "(put the real file in blocks/ to replace it)")
    return _placeholder_plant(part)


def composite_rgba(source_dir, relative_path):
    """Tiles cut from model or entity texture sheets."""
    part = relative_path.split(":", 1)[1]
    if part in PLANT_TILES:
        return plant_rgba(source_dir, part)
    if part.startswith("tnt_flash_"):
        face = part[len("tnt_flash_"):]
        rows = read_rgba_png(source_dir / f"blocks/tnt_{face}.png")
        for row in rows:
            for offset in range(0, len(row), 4):
                if row[offset + 3] == 0:
                    continue
                for channel in range(3):
                    row[offset + channel] = (row[offset + channel] * 35 + 255 * 65) // 100
        return rows
    if part == "wildflowers":
        stems = _plant_tile(read_rgba_png(source_dir / "plants/wildflowers_stem.png"))
        flowers = _plant_tile(read_rgba_png(source_dir / "plants/wildflowers.png"))
        # The stem sheet supplies the green stalks; the flower sheet sits above it.
        for y, row in enumerate(flowers):
            for x in range(0, len(row), 4):
                if row[x + 3] != 0:
                    stems[y][x:x + 4] = row[x:x + 4]
        return stems
    if part == "firefly_bush":
        bush = _plant_tile(read_rgba_png(source_dir / "plants/firefly_bush.png"))
        # The supplied emissive sheet is animated (16 x 160).  Its first frame
        # contains the resting fireflies; overlay it so the asset is part of the
        # generated atlas even before a dedicated emissive render pass exists.
        glow_source = read_rgba_png(source_dir / "plants/firefly_bush_emissive.png")[:16]
        glow = _plant_tile(glow_source)
        for y, row in enumerate(glow):
            for x in range(0, len(row), 4):
                if row[x + 3] != 0:
                    bush[y][x:x + 4] = row[x:x + 4]
        return bush
    if part == "bed":
        # The top face of a white bed is almost entirely white at item-icon
        # scale. Draw a Minecraft-style white bed instead, with a pillow,
        # mattress, wooden frame and legs so it remains recognisable at 16px.
        pixels = [[(0, 0, 0, 0) for _ in range(16)] for _ in range(16)]

        def fill(x0, y0, x1, y1, colour):
            for y in range(max(0, y0), min(16, y1)):
                for x in range(max(0, x0), min(16, x1)):
                    pixels[y][x] = colour

        outline = (48, 30, 24, 255)
        dark_wood = (92, 53, 30, 255)
        wood = (152, 92, 52, 255)
        fabric_shadow = (158, 158, 150, 255)
        fabric_dark = (194, 194, 184, 255)
        fabric = (239, 239, 228, 255)
        fabric_light = (255, 255, 246, 255)

        # A low horizontal profile reads as a bed at icon scale; an upright
        # headboard easily turns into a chair.  Draw the mattress first.
        fill(1, 6, 15, 11, outline)
        fill(2, 6, 14, 10, fabric_shadow)
        fill(3, 6, 13, 9, fabric)
        fill(4, 6, 13, 7, fabric_light)

        # The pillow occupies the head end while the long white blanket makes
        # the item immediately recognisable as the white bed.
        fill(2, 6, 6, 9, fabric_shadow)
        fill(3, 6, 6, 8, fabric_light)
        fill(6, 8, 14, 10, fabric_dark)

        # Thin wooden rail under the mattress and two short legs.
        fill(2, 10, 14, 12, outline)
        fill(3, 10, 13, 11, wood)
        fill(4, 12, 6, 14, outline)
        fill(4, 12, 5, 14, dark_wood)
        fill(11, 12, 13, 14, outline)
        fill(12, 12, 13, 14, dark_wood)

        rows = []
        for row in pixels:
            data = bytearray()
            for pixel in row:
                data.extend(pixel)
            rows.append(data)
        return rows
    if part == "shield":
        # The raw shield sheet is a texture strip rather than an item sprite.
        # Compose a compact front view with an iron rim, wood planks and a boss.
        pixels = [[(0, 0, 0, 0) for _ in range(16)] for _ in range(16)]

        def fill(x0, y0, x1, y1, colour):
            for y in range(max(0, y0), min(16, y1)):
                for x in range(max(0, x0), min(16, x1)):
                    pixels[y][x] = colour

        iron_dark = (63, 71, 76, 255)
        iron = (154, 166, 170, 255)
        iron_light = (211, 222, 223, 255)
        wood_dark = (81, 48, 25, 255)
        wood = (135, 82, 42, 255)
        wood_light = (181, 115, 61, 255)

        # Broad upper half that tapers all the way into a pointed lower edge.
        fill(5, 1, 11, 2, iron_dark)
        fill(3, 2, 13, 3, iron_dark)
        fill(2, 3, 14, 10, iron_dark)
        fill(3, 10, 13, 11, iron_dark)
        fill(4, 11, 12, 12, iron_dark)
        fill(5, 12, 11, 13, iron_dark)
        fill(6, 13, 10, 14, iron_dark)
        fill(7, 14, 9, 15, iron_dark)

        # The wood follows the same taper inside a one-pixel iron rim.  Keep
        # it uncluttered: a central boss becomes a lantern at 16 pixels.
        fill(5, 2, 11, 3, iron_light)
        fill(4, 3, 12, 4, wood_light)
        fill(3, 4, 13, 10, wood)
        fill(4, 10, 12, 11, wood_dark)
        fill(5, 11, 11, 12, wood)
        fill(6, 12, 10, 13, wood_dark)
        fill(7, 13, 9, 14, wood)

        # Two vertical planks give the wooden face texture without changing
        # the clean shield silhouette.
        fill(5, 4, 6, 10, wood_light)
        fill(8, 4, 9, 13, wood_dark)

        rows = []
        for row in pixels:
            data = bytearray()
            for pixel in row:
                data.extend(pixel)
            rows.append(data)
        return rows
    sheet_name = "normal"
    if part.startswith("trapped_"):   # TRAPPED_CHEST_TEXTURES: same layout, another sheet
        sheet_name = "trapped"
        part = "chest_" + part[len("trapped_"):]
    sheet_path = resolve_tile_path(source_dir, f"entity/chest/{sheet_name}.png")
    if sheet_path is None:
        print(f"note: entity/chest/{sheet_name}.png is missing, drawing a brown chest placeholder")
        return [bytearray((0x8b, 0x5a, 0x2b, 255) * 16) for _ in range(16)]
    sheet = read_rgba_png(sheet_path)

    def crop(x0, y0, width, height):
        return [bytearray(sheet[y0 + y][x0 * 4:(x0 + width) * 4]) for y in range(height)]

    if part == "chest_top":
        return _resize_nearest(crop(28, 0, 14, 14), 14, 14, 16)
    lid_x, body_x = (42, 42) if part == "chest_front" else (0, 0)   # 42 = front, 0 = side
    rows = crop(lid_x, 14, 14, 5) + crop(body_x, 33, 14, 10)  # 14 wide, 15 tall
    if part == "chest_front":
        latch = crop(1, 1, 2, 4)
        for y in range(4):
            for x in range(2):
                pixel = latch[y][x * 4:x * 4 + 4]
                if pixel[3] > 0:
                    rows[3 + y][(6 + x) * 4:(6 + x) * 4 + 4] = pixel
    return _resize_nearest(rows, 14, 15, 16)


# Minecraft stores these leaves in grey and colours them at run time. Our shader
# only tints oak leaves, so they are multiplied once here - and only when the
# file really is grey (a texture pack that already ships green leaves is kept).
LEAF_TINTS = {
    "biomes/taiga/spruce_leaves.png": (97, 153, 97),
    "biomes/birch_forest/birch_leaves.png": (128, 167, 85),
}


def _is_grey(rows):
    spread = count = 0
    for row in rows:
        for i in range(0, len(row), 4):
            if row[i + 3] < 128:
                continue
            spread += max(row[i:i + 3]) - min(row[i:i + 3])
            count += 1
    return count > 0 and spread / count < 12


def tint_if_grey(relative_path, rows):
    tint = LEAF_TINTS.get(relative_path)
    if tint is None or not _is_grey(rows):
        return rows
    tinted = []
    for row in rows:
        out = bytearray(row)
        for i in range(0, len(out), 4):
            for channel in range(3):
                out[i + channel] = out[i + channel] * tint[channel] // 255
        tinted.append(out)
    print(f"note: {relative_path} is grey, multiplied by {tint}")
    return tinted


# WATER_TILE: water_still.png is an animated strip (16x16 frames stacked
# vertically) in grey. Keep the first frame, tint it blue and make it translucent.
WATER_TINT = (63, 118, 228)
WATER_ALPHA = 175


# WATER_COLOR: normalise the grey so that the tint gives Minecraft's blue (not dark navy)
WATER_TARGET_GREY = 240


def _water_grey_scale(frame_rows):
    total = count = 0
    for row in frame_rows:
        for i in range(0, len(row), 4):
            total += row[i]
            count += 1
    return (WATER_TARGET_GREY / (total / count)) if count and total else 1.0


def _water_channel(value, scale, channel):
    return min(255, int(value * scale)) * WATER_TINT[channel] // 255



def _solid_plate_rows(rows, size=BLOCK_TILE_SIZE):   # PLATE_TEXTURE_FIX
    """Pressure plate: crop to the painted area, average down to size x size, fill holes."""
    height = len(rows)
    width = len(rows[0]) // 4
    painted = [(x, y) for y in range(height) for x in range(width) if rows[y][x * 4 + 3] > 0]
    if not painted:
        return rows
    left = min(x for x, _ in painted)
    right = max(x for x, _ in painted) + 1
    top = min(y for _, y in painted)
    bottom = max(y for _, y in painted) + 1
    out = []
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
                    if line[x * 4 + 3] > 0:   # only painted pixels count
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
    for row_cells in cells:
        line = bytearray()
        for cell in row_cells:
            line += bytes((*(cell or mean), 255))
        out.append(line)
    return out


# PLATE_TEXTURE_FIX_V2: the pressure-plate pictures are item renders; use the flat texture of the material instead
_PLATE_SOURCES = {
    "oak": ("oak_planks", "planks_oak"), "spruce": ("spruce_planks",), "birch": ("birch_planks",),
    "jungle": ("jungle_planks",), "acacia": ("acacia_planks",), "dark_oak": ("dark_oak_planks",),
    "mangrove": ("mangrove_planks",), "cherry": ("cherry_planks",), "pale_oak": ("pale_oak_planks",),
    "bamboo": ("bamboo_planks",), "crimson": ("crimson_planks",), "warped": ("warped_planks",),
    "polished_blackstone": ("polished_blackstone",), "stone": ("stone",),
    "light_weighted": ("gold_block",), "heavy_weighted": ("iron_block",),
}


def _plate_from_block_texture(relative_path, rows):
    suffix = "_pressure_plate.png"
    name = Path(relative_path).name
    name = name[:-len(suffix)] if name.endswith(suffix) else ""
    for stem in _PLATE_SOURCES.get(name, ()):
        path = resolve_tile_path(DEFAULT_SOURCE_DIR, f"blocks/{stem}.png")
        if path is not None:
            return read_rgba_png(path)
    print(f"note: no flat texture found for {relative_path}, using the cropped render")
    return _solid_plate_rows(rows)


def prepare_tile(relative_path, rows):
    if "pressure_plate" in relative_path:   # PLATE_TEXTURE_FIX_V2
        return _plate_from_block_texture(relative_path, rows)
    if ("seagrass" in relative_path or "kelp" in relative_path
            or relative_path.endswith("nether_portal.png")
            or relative_path.endswith("blocks/prismarine.png")
            or relative_path.endswith("blocks/sea_lantern.png")
            or relative_path.endswith("blocks/oxidized_copper_lantern.png")):   # animated strip -> first frame
        width = len(rows[0]) // 4
        if len(rows) > width and len(rows) % width == 0:
            rows = rows[:width]
        return rows
    if not (relative_path.endswith("water_still.png")
            or relative_path.endswith("water_flow.png")):
        return rows
    width = len(rows[0]) // 4
    if len(rows) > width and len(rows) % width == 0:
        rows = rows[:width]
    if not _is_grey(rows):
        return rows
    scale = _water_grey_scale(rows)
    out_rows = []
    for row in rows:
        out = bytearray(row)
        for i in range(0, len(out), 4):
            for channel in range(3):
                out[i + channel] = _water_channel(out[i + channel], scale, channel)
            out[i + 3] = WATER_ALPHA
        out_rows.append(out)
    print("note: water_still.png first frame tinted blue")
    return out_rows


def build_atlas(source_dir=DEFAULT_SOURCE_DIR, output_dir=DEFAULT_OUTPUT_DIR):
    source_dir = Path(source_dir)
    output_dir = Path(output_dir)
    generate_speed_potion(source_dir)
    generate_healing_potion(source_dir)
    generate_fire_resistance_potion(source_dir)
    generate_night_vision_potion(source_dir)
    generate_regeneration_potion(source_dir)
    generate_water_breathing_potion(source_dir)
    generate_jump_boost_potion(source_dir)
    generate_slowness_potion(source_dir)
    generate_harming_potion(source_dir)
    generate_weakness_potion(source_dir)
    generate_invisibility_potion(source_dir)
    specifications = (
        (BLOCK_TILES, BLOCK_TILE_SIZE, BLOCK_COLUMNS, BLOCK_ROWS, "atlas.png"),
        (UI_TILES, UI_TILE_SIZE, UI_COLUMNS, UI_ROWS, "ui_atlas.png"),
    )
    missing = [relative_path for tiles, *_ in specifications
               for relative_path, _label in tiles
               if not relative_path.startswith("composite:")
               and resolve_tile_path(source_dir, relative_path) is None
               and relative_path not in PLACEHOLDER_TILES]
    missing.extend(relative_path for _index, relative_path, _label in PATCHED_UI_TILES
                   if resolve_tile_path(source_dir, relative_path) is None
                   and relative_path not in PLACEHOLDER_TILES)
    missing.extend(relative_path for _index, relative_path, _label in PATCHED_BLOCK_TILES
                   if not relative_path.startswith("composite:")
                   if resolve_tile_path(source_dir, relative_path) is None
                   and relative_path not in PLACEHOLDER_TILES)
    if missing:
        raise SystemExit("missing textures (not found anywhere under "
                         f"{source_dir}):\n  " + "\n  ".join(missing))
    atlases = []
    for tiles, tile_size, columns, rows_count, filename in specifications:
        cell_size = tile_size + PADDING * 2
        width = columns * cell_size
        height = rows_count * cell_size
        atlas = [bytearray(width * 4) for _ in range(height)]
        loaded_tiles = []
        for relative_path, label in tiles:
            composite = relative_path.startswith("composite:")
            path = None if composite else resolve_tile_path(source_dir, relative_path)
            if composite:
                rgba = composite_rgba(source_dir, relative_path)
            elif path is None:
                print(f"note: {relative_path} is missing, drawing a placeholder "
                      "(put the real file there to replace it)")
                rgba = placeholder_rgba(relative_path)
            else:
                rgba = prepare_tile(relative_path, tint_if_grey(
                    relative_path, read_rgba_png(path)))
            source_width = len(rgba[0]) // 4
            source_height = len(rgba)
            if any(len(row) != source_width * 4 for row in rgba):
                raise ValueError(f"inconsistent row width in {path}")
            if (relative_path in CENTERED_UI_TILES or source_width > 18 or
                    source_height > 18):
                tile = _fit_with_icon_margin(rgba, source_width, source_height, tile_size)
            else:
                tile = _resize_nearest(rgba, source_width, source_height, tile_size)
            loaded_tiles.append(
                (relative_path, label, tile)
            )
        for tile_index, (relative_path, label, tile) in enumerate(loaded_tiles):
            column = tile_index % columns
            row = tile_index // columns
            origin_x = column * cell_size + PADDING
            origin_y = row * cell_size + PADDING
            for y in range(-PADDING, tile_size + PADDING):
                source_y = min(max(y, 0), tile_size - 1)
                for x in range(-PADDING, tile_size + PADDING):
                    source_x = min(max(x, 0), tile_size - 1)
                    target_offset = (origin_x + x) * 4
                    atlas[origin_y + y][target_offset:target_offset + 4] = (
                        tile[source_y][source_x * 4:source_x * 4 + 4]
                    )
            print(f"{label}: {source_dir / relative_path}")
        if filename == "atlas.png":
            for tile_index, relative_path, label in PATCHED_BLOCK_TILES:
                if relative_path.startswith("composite:"):
                    tile = composite_rgba(source_dir, relative_path)
                else:
                    path = resolve_tile_path(source_dir, relative_path)
                    if path is None:
                        tile = placeholder_rgba(relative_path)
                    else:
                        tile = prepare_tile(
                            relative_path,
                            tint_if_grey(relative_path, read_rgba_png(path)),
                        )
                source_width = len(tile[0]) // 4
                source_height = len(tile)
                tile = _resize_nearest(tile, source_width, source_height, tile_size)
                column = tile_index % columns
                row = tile_index // columns
                origin_x = column * cell_size + PADDING
                origin_y = row * cell_size + PADDING
                for y in range(-PADDING, tile_size + PADDING):
                    source_y = min(max(y, 0), tile_size - 1)
                    for x in range(-PADDING, tile_size + PADDING):
                        source_x = min(max(x, 0), tile_size - 1)
                        target_offset = (origin_x + x) * 4
                        atlas[origin_y + y][target_offset:target_offset + 4] = (
                            tile[source_y][source_x * 4:source_x * 4 + 4]
                        )
                print(f"{label}: {source_dir / relative_path} -> block tile {tile_index}")
        if filename == "ui_atlas.png":
            for tile_index, relative_path, label in PATCHED_UI_TILES:
                path = resolve_tile_path(source_dir, relative_path)
                if path is None:
                    tile = placeholder_rgba(relative_path)
                else:
                    tile = prepare_tile(relative_path, tint_if_grey(
                        relative_path, read_rgba_png(path)))
                source_width = len(tile[0]) // 4
                source_height = len(tile)
                tile = _fit_with_icon_margin(tile, source_width, source_height, tile_size)
                column = tile_index % columns
                row = tile_index // columns
                origin_x = column * cell_size + PADDING
                origin_y = row * cell_size + PADDING
                for y in range(-PADDING, tile_size + PADDING):
                    source_y = min(max(y, 0), tile_size - 1)
                    for x in range(-PADDING, tile_size + PADDING):
                        source_x = min(max(x, 0), tile_size - 1)
                        target_offset = (origin_x + x) * 4
                        atlas[origin_y + y][target_offset:target_offset + 4] = (
                            tile[source_y][source_x * 4:source_x * 4 + 4]
                        )
                print(f"{label}: {source_dir / relative_path} -> UI tile {tile_index}")
            icon_files = sorted((source_dir / "block_icons").glob("*.png"))
            if BLOCK_ICON_FIRST_UI_TILE + len(icon_files) > columns * rows_count:
                raise SystemExit(
                    "block_icons exceed UI atlas capacity; increase UI_ROWS in "
                    "generate_atlas.py and UiRows in TextureAtlasLayout.hpp"
                )
            for offset, path in enumerate(icon_files):
                tile_index = BLOCK_ICON_FIRST_UI_TILE + offset
                rgba = read_rgba_png(path)
                source_width = len(rgba[0]) // 4
                source_height = len(rgba)
                tile = _fit_with_icon_margin(rgba, source_width, source_height, tile_size)
                column = tile_index % columns
                row = tile_index // columns
                origin_x = column * cell_size + PADDING
                origin_y = row * cell_size + PADDING
                for y in range(-PADDING, tile_size + PADDING):
                    source_y = min(max(y, 0), tile_size - 1)
                    for x in range(-PADDING, tile_size + PADDING):
                        source_x = min(max(x, 0), tile_size - 1)
                        target_offset = (origin_x + x) * 4
                        atlas[origin_y + y][target_offset:target_offset + 4] = (
                            tile[source_y][source_x * 4:source_x * 4 + 4]
                        )
                print(f"Block icon {path.stem} -> UI tile {tile_index}")
        atlases.append((filename, width, atlas))

    for filename, width, rows in atlases:
        output_path = output_dir / filename
        write_png(output_path, rows, width)
        print(f"Wrote {output_path} ({width}x{len(rows)}, RGBA)")
    write_water_frames(source_dir, output_dir)   # WATER_ANIM
    write_water_flow_frames(source_dir, output_dir)   # WATER_FLOW_LOOK
    write_fire_frames(source_dir, output_dir)   # FIRE_ANIM
    write_block_animation_frames(source_dir, output_dir, "blocks/prismarine.png",
                                 "prismarine_frames.bin")   # PRISMARINE_ANIM
    write_block_animation_frames(source_dir, output_dir, "blocks/sea_lantern.png",
                                 "sea_lantern_frames.bin")   # PRISMARINE_ANIM
    write_block_animation_frames(source_dir, output_dir, "blocks/oxidized_copper_lantern.png",
                                 "oxidized_copper_lantern_frames.bin")


def write_block_animation_frames(source_dir, output_dir, relative_path, output_name):
    """Write an animated block strip as padded atlas cells using Minecraft .mcmeta timing."""
    import json
    path = resolve_tile_path(source_dir, relative_path)
    if path is None:
        return
    rows = read_rgba_png(path)
    width = len(rows[0]) // 4
    if width <= 0 or len(rows) % width != 0:
        return
    count = len(rows) // width
    animation = {}
    metadata = Path(str(path) + ".mcmeta")
    if metadata.exists():
        try:
            animation = json.loads(metadata.read_text(encoding="utf-8")).get("animation", {})
        except (ValueError, OSError):
            animation = {}
    base_ticks = max(1, int(animation.get("frametime", 1)))
    steps = []
    frame_milliseconds = base_ticks * 50
    for entry in animation.get("frames") or list(range(count)):
        if isinstance(entry, dict):
            index = int(entry.get("index", 0))
            ticks = max(1, int(entry.get("time", base_ticks)))
        else:
            index, ticks = int(entry), base_ticks
        if 0 <= index < count:
            if ticks == base_ticks:
                steps.append(index)
            else:
                steps.extend([index] * ticks)
    if not steps:
        steps = list(range(count))
    cells = {}
    for index in sorted(set(steps)):
        frame = _resize_nearest(rows[index * width:(index + 1) * width],
                                width, width, BLOCK_TILE_SIZE)
        cell = bytearray()
        for y in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
            source_y = min(max(y, 0), BLOCK_TILE_SIZE - 1)
            for x in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                source_x = min(max(x, 0), BLOCK_TILE_SIZE - 1)
                cell += frame[source_y][source_x * 4:source_x * 4 + 4]
        cells[index] = bytes(cell)
    out = bytearray(min(frame_milliseconds, 60000).to_bytes(4, "little"))
    for index in steps:
        out += cells[index]
    target = Path(output_dir) / output_name
    target.write_bytes(bytes(out))
    print(f"Wrote {target} ({len(steps)} animation steps)")


def write_water_frames(source_dir, output_dir):
    """WATER_ANIM: every frame of water_still.png as a padded, tinted atlas cell
    (20x20 RGBA, same padding as atlas.png) in water_frames.bin."""
    path = resolve_tile_path(source_dir, "blocks/water_still.png")
    if path is None:
        return
    rows = read_rgba_png(path)
    width = len(rows[0]) // 4
    if width <= 0 or len(rows) % width != 0:
        return
    count = len(rows) // width
    out = bytearray()
    for index in range(count):
        frame = _resize_nearest(rows[index * width:(index + 1) * width],
                                width, width, BLOCK_TILE_SIZE)
        if _is_grey(frame):
            tinted = []
            scale = _water_grey_scale(frame)
            for row in frame:
                new_row = bytearray(row)
                for i in range(0, len(new_row), 4):
                    for channel in range(3):
                        new_row[i + channel] = _water_channel(new_row[i + channel], scale, channel)
                    new_row[i + 3] = WATER_ALPHA
                tinted.append(new_row)
            frame = tinted
        for y in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
            source_y = min(max(y, 0), BLOCK_TILE_SIZE - 1)
            for x in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                source_x = min(max(x, 0), BLOCK_TILE_SIZE - 1)
                out += frame[source_y][source_x * 4:source_x * 4 + 4]
    target = Path(output_dir) / "water_frames.bin"
    target.write_bytes(bytes(out))
    print(f"Wrote {target} ({count} water frames)")


def write_fire_frames(source_dir, output_dir):
    """FIRE_ANIM: the animation of fire_0.png / fire_1.png (strips of 16x16 frames) as
    padded atlas cells (20x20 RGBA) in fire_frames_0.bin / fire_frames_1.bin. File layout:
    uint32 little endian = milliseconds per step, then one cell per step (the order and
    the speed come from the .mcmeta, default 1 tick = 50 ms per frame)."""
    import json
    for slot, name in enumerate(("fire_0.png", "fire_1.png")):
        path = Path(source_dir) / "fire_source" / name
        if not path.exists():
            continue
        rows = read_rgba_png(path)
        width = len(rows[0]) // 4
        if width <= 0 or len(rows) % width != 0:
            continue
        count = len(rows) // width
        animation = {}
        meta = path.with_name(name + ".mcmeta")
        if meta.exists():
            try:
                animation = json.loads(meta.read_text(encoding="utf-8")).get("animation", {})
            except ValueError:
                animation = {}
        base_ticks = max(1, int(animation.get("frametime", 1)))
        steps = []
        for entry in animation.get("frames") or list(range(count)):
            if isinstance(entry, dict):
                index = int(entry.get("index", 0))
                ticks = max(1, int(entry.get("time", base_ticks)))
            else:
                index, ticks = int(entry), base_ticks
            if 0 <= index < count:
                steps.extend([index] * ticks)
        if not steps:
            steps = list(range(count))
        cells = {}
        for index in sorted(set(steps)):
            frame = _resize_nearest(rows[index * width:(index + 1) * width],
                                    width, width, BLOCK_TILE_SIZE)
            cell = bytearray()
            for y in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                source_y = min(max(y, 0), BLOCK_TILE_SIZE - 1)
                for x in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                    source_x = min(max(x, 0), BLOCK_TILE_SIZE - 1)
                    cell += frame[source_y][source_x * 4:source_x * 4 + 4]
            cells[index] = bytes(cell)
        out = bytearray((50).to_bytes(4, "little"))
        for index in steps:
            out += cells[index]
        target = Path(output_dir) / f"fire_frames_{slot}.bin"
        target.write_bytes(bytes(out))
        print(f"Wrote {target} ({len(steps)} fire steps)")


def write_water_flow_frames(source_dir, output_dir):
    """WATER_FLOW_LOOK: the animation of water_flow.png (strip of square frames, tinted like
    the still water) as padded atlas cells in water_flow_frames.bin. Layout: uint32 little
    endian = milliseconds per step, then one 20x20 RGBA cell per step (order and speed from
    the .mcmeta, default 1 tick = 50 ms per frame)."""
    import json
    path = resolve_tile_path(source_dir, "blocks/water_flow.png")
    if path is None:
        return
    rows = read_rgba_png(path)
    width = len(rows[0]) // 4
    if width <= 0 or len(rows) % width != 0:
        return
    count = len(rows) // width
    animation = {}
    meta = Path(str(path) + ".mcmeta")
    if meta.exists():
        try:
            animation = json.loads(meta.read_text(encoding="utf-8")).get("animation", {})
        except ValueError:
            animation = {}
    base_ticks = max(1, int(animation.get("frametime", 1)))
    steps = []
    for entry in animation.get("frames") or list(range(count)):
        if isinstance(entry, dict):
            index = int(entry.get("index", 0))
            ticks = max(1, int(entry.get("time", base_ticks)))
        else:
            index, ticks = int(entry), base_ticks
        if 0 <= index < count:
            steps.extend([index] * ticks)
    if not steps:
        steps = list(range(count))
    cells = {}
    for index in sorted(set(steps)):
        frame = _resize_nearest(rows[index * width:(index + 1) * width],
                                width, width, BLOCK_TILE_SIZE)
        if _is_grey(frame):
            tinted = []
            scale = _water_grey_scale(frame)
            for row in frame:
                new_row = bytearray(row)
                for i in range(0, len(new_row), 4):
                    for channel in range(3):
                        new_row[i + channel] = _water_channel(new_row[i + channel], scale, channel)
                    new_row[i + 3] = WATER_ALPHA
                tinted.append(new_row)
            frame = tinted
        cell = bytearray()
        for y in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
            source_y = min(max(y, 0), BLOCK_TILE_SIZE - 1)
            for x in range(-PADDING, BLOCK_TILE_SIZE + PADDING):
                source_x = min(max(x, 0), BLOCK_TILE_SIZE - 1)
                cell += frame[source_y][source_x * 4:source_x * 4 + 4]
        cells[index] = bytes(cell)
    out = bytearray((50).to_bytes(4, "little"))
    for index in steps:
        out += cells[index]
    target = Path(output_dir) / "water_flow_frames.bin"
    target.write_bytes(bytes(out))
    print(f"Wrote {target} ({len(steps)} flowing-water steps)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--source-dir", type=Path, default=DEFAULT_SOURCE_DIR,
        help="directory containing blocks/, items/, and gui/ textures",
    )
    parser.add_argument(
        "--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR,
        help="directory for atlas.png and ui_atlas.png",
    )
    arguments = parser.parse_args()
    build_atlas(arguments.source_dir, arguments.output_dir)


if __name__ == "__main__":
    main()
