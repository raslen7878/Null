#!/usr/bin/env python3
"""apply_vanilla_recipes.py  (VANILLA_RECIPES)  - 22 crafting recipes of Minecraft for blocks you already have

Run it after apply_shapes.py (it adds to the recipe table that script made; the chiseled blocks
use the slabs of that script).

  Stone      4 Stone -> 4 Stone Bricks          2 Stone Brick Slabs (one above the other) -> Chiseled Stone Bricks
             4 Granite / Diorite / Andesite -> 4 Polished one          Diorite + Cobblestone -> 2 Andesite
  Sandstone  4 Sand (2x2) -> Sandstone           4 Sandstone -> 4 Cut Sandstone     4 Red Sandstone -> 4 Cut Red Sandstone
             2 Sandstone Slabs -> Chiseled Sandstone     2 Red Sandstone Slabs -> Chiseled Red Sandstone
  Deepslate  4 Cobbled -> 4 Polished   4 Polished -> 4 Bricks   4 Bricks -> 4 Tiles   2 Cobbled Deepslate Slabs -> Chiseled
  Tuff       4 Tuff -> 4 Polished   4 Polished -> 4 Tuff Bricks   2 Tuff Slabs -> Chiseled Tuff   2 Tuff Brick Slabs -> Chiseled Tuff Bricks
  Other      4 Copper Blocks (diamond shape) -> 4 Copper Grate    4 Clay Balls -> Clay Block    9 Melon Slices -> Melon Block
Not included: Mossy Cobblestone (needs Vine, which is not an item in the game).

Usage: python3 apply_vanilla_recipes.py [project_root]       Backup: Crafting.cpp.before_vanilla_recipes
Undo: --undo
"""
import re
import sys
from pathlib import Path

TAG = "VANILLA_RECIPES"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
ROOT = Path(args[0]).resolve() if args else Path.cwd()
SUFFIX = ".before_vanilla_recipes"

found = [p for p in ROOT.rglob("Crafting.cpp")
         if "shapedRecipeTable" in p.read_text(encoding="utf-8", errors="ignore")
         and not any(part.startswith(("build", "cmake-build")) for part in p.relative_to(ROOT).parts)]
if len(found) != 1:
    sys.exit("Crafting.cpp with shapedRecipeTable not found: run apply_shapes.py first")
path = found[0]
backup = path.with_name(path.name + SUFFIX)

if "--undo" in sys.argv:
    if backup.exists():
        path.write_text(backup.read_text(encoding="utf-8"), encoding="utf-8")
        backup.unlink()
        print("restored", path)
    sys.exit(0)

text = path.read_text(encoding="utf-8")
if TAG in text:
    sys.exit("Already applied.")

RECIPES = '''        // VANILLA_RECIPES: crafting recipes of Minecraft for blocks the game already has.
        const auto familyOf = [](Block source) {   // the family of a material (to get its slab)
            for (int index = 0; index < ShapedFamilyCount; ++index) {
                if (ShapedFamilies[index].woodType < 0 && ShapedFamilies[index].source == source) return index;
            }
            return 0;
        };
        const auto slabOf = [&](Block source) { return shapedSlabBlock(familyOf(source), ShapedBottom); };
        const auto blockIngredient = [](Block block) { return RecipeIngredient{block, CraftItem::None, 1}; };
        const auto itemIngredient = [](CraftItem craftItem) { return RecipeIngredient{Block::Air, craftItem, 1}; };
        // cells: 0 = empty, 1..3 = the ingredient with that number (row by row, width x height).
        const auto addExtra = [&](const char* name, const std::vector<RecipeIngredient>& ingredients,
                                  int width, int height, const std::array<int, 9>& cells,
                                  Block output, int outputQuantity, bool shapeless = false) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            CraftRecipe recipe{static_cast<CraftRecipeId>(id), "", {}, {}, CraftItem::None,
                               ToolType::None, outputQuantity, ArmorType::None, {}, output};
            RecipeIngredient* slots[3] = {&recipe.first, &recipe.second, &recipe.third};
            CraftPattern pattern;
            pattern.width = width;
            pattern.height = height;
            pattern.shapeless = shapeless;
            pattern.mirrorable = true;
            for (std::size_t kind = 0; kind < ingredients.size() && kind < 3; ++kind) {
                *slots[kind] = ingredients[kind];
                int total = 0;
                for (std::size_t cell = 0; cell < 9; ++cell) {
                    if (cells[cell] == static_cast<int>(kind) + 1) {
                        pattern.cells[cell] = ingredients[kind];
                        ++total;
                    }
                }
                slots[kind]->quantity = total;
            }
            result.recipes.push_back(recipe);
            result.patterns.push_back(pattern);
        };
        const std::array<int, 9> square{{1, 1, 1, 1, 0, 0, 0, 0, 0}};      // 2 x 2
        const std::array<int, 9> twoHigh{{1, 1, 0, 0, 0, 0, 0, 0, 0}};     // 1 x 2
        addExtra("Stone Bricks", {blockIngredient(Block::Stone)}, 2, 2, square, Block::StoneBricks, 4);
        addExtra("Polished Granite", {blockIngredient(Block::Granite)}, 2, 2, square, Block::PolishedGranite, 4);
        addExtra("Polished Diorite", {blockIngredient(Block::Diorite)}, 2, 2, square, Block::PolishedDiorite, 4);
        addExtra("Polished Andesite", {blockIngredient(Block::Andesite)}, 2, 2, square, Block::PolishedAndesite, 4);
        addExtra("Andesite", {blockIngredient(Block::Diorite), blockIngredient(Block::Cobblestone)}, 2, 1,
                 {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, Block::Andesite, 2, true);
        addExtra("Chiseled Stone Bricks", {blockIngredient(slabOf(Block::StoneBricks))}, 1, 2, twoHigh,
                 Block::ChiseledStoneBricks, 1);
        addExtra("Sandstone", {blockIngredient(Block::Sand)}, 2, 2, square, Block::Sandstone, 1);
        addExtra("Cut Sandstone", {blockIngredient(Block::Sandstone)}, 2, 2, square, Block::CutSandstone, 4);
        addExtra("Cut Red Sandstone", {blockIngredient(Block::RedSandstone)}, 2, 2, square, Block::CutRedSandstone, 4);
        addExtra("Chiseled Sandstone", {blockIngredient(slabOf(Block::Sandstone))}, 1, 2, twoHigh,
                 Block::ChiseledSandstone, 1);
        addExtra("Chiseled Red Sandstone", {blockIngredient(slabOf(Block::RedSandstone))}, 1, 2, twoHigh,
                 Block::ChiseledRedSandstone, 1);
        addExtra("Polished Deepslate", {blockIngredient(Block::CobbledDeepslate)}, 2, 2, square,
                 Block::PolishedDeepslate, 4);
        addExtra("Deepslate Bricks", {blockIngredient(Block::PolishedDeepslate)}, 2, 2, square,
                 Block::DeepslateBricks, 4);
        addExtra("Deepslate Tiles", {blockIngredient(Block::DeepslateBricks)}, 2, 2, square,
                 Block::DeepslateTiles, 4);
        addExtra("Chiseled Deepslate", {blockIngredient(slabOf(Block::CobbledDeepslate))}, 1, 2, twoHigh,
                 Block::ChiseledDeepslate, 1);
        addExtra("Polished Tuff", {blockIngredient(Block::Tuff)}, 2, 2, square, Block::PolishedTuff, 4);
        addExtra("Tuff Bricks", {blockIngredient(Block::PolishedTuff)}, 2, 2, square, Block::TuffBricks, 4);
        addExtra("Chiseled Tuff", {blockIngredient(slabOf(Block::Tuff))}, 1, 2, twoHigh, Block::ChiseledTuff, 1);
        addExtra("Chiseled Tuff Bricks", {blockIngredient(slabOf(Block::TuffBricks))}, 1, 2, twoHigh,
                 Block::ChiseledTuffBricks, 1);
        addExtra("Copper Grate", {blockIngredient(Block::CopperBlock)}, 3, 3, {{0, 1, 0, 1, 0, 1, 0, 1, 0}},
                 Block::CopperGrate, 4);
        addExtra("Clay Block", {itemIngredient(CraftItem::ClayBall)}, 2, 2, square, Block::Clay, 1);
        addExtra("Melon Block", {itemIngredient(CraftItem::MelonSlice)}, 3, 3, {{1, 1, 1, 1, 1, 1, 1, 1, 1}},
                 Block::Melon, 1);
'''

anchor = "        for (std::size_t index = 0; index < result.recipes.size(); ++index) {\n            result.recipes[index].displayName"
if text.count(anchor) != 1:
    sys.exit("anchor not found: the end of shapedRecipeTable in Crafting.cpp (is apply_shapes.py applied?)")
text = text.replace(anchor, RECIPES + anchor)
if not backup.exists():
    backup.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
path.write_text(text, encoding="utf-8")
print("patched", path)
print("22 recipes added (Building tab of the recipe book). Rebuild.")
