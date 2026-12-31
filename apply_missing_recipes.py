#!/usr/bin/env python3
"""Adds the missing crafting recipes to src/Crafting.cpp.

Usage (from the project root):  python3 apply_missing_recipes.py
Safe to run twice; keeps a backup in src/Crafting.cpp.recipesbak
"""
import re
import shutil
import sys
from pathlib import Path

MARKER = "// MISSING_RECIPES"

CODE = r'''        // MISSING_RECIPES
        {
            const auto block = blockIngredient;
            const auto item = itemIngredient;
            const std::array<int, 9> full{{1, 1, 1, 1, 1, 1, 1, 1, 1}};
            const std::array<int, 9> one{{1, 0, 0, 0, 0, 0, 0, 0, 0}};
            const std::array<int, 9> pair{{1, 2, 0, 0, 0, 0, 0, 0, 0}};
            const std::array<int, 9> checker{{1, 2, 2, 1, 0, 0, 0, 0, 0}};

            // ---- storage blocks and back ----
            addExtra("Block of Gold", {item(CraftItem::GoldIngot)}, 3, 3, full, Block::GoldBlock, 1);
            addExtraItem("Gold Ingots from Block", {block(Block::GoldBlock)}, 1, 1, one,
                         CraftItem::GoldIngot, 9, true);
            addExtraItem("Copper Ingots from Block", {block(Block::CopperBlock)}, 1, 1, one,
                         CraftItem::CopperIngot, 9, true);
            addExtra("Block of Emerald", {item(CraftItem::Emerald)}, 3, 3, full, Block::EmeraldBlock, 1);
            addExtraItem("Emeralds from Block", {block(Block::EmeraldBlock)}, 1, 1, one,
                         CraftItem::Emerald, 9, true);
            addExtra("Block of Raw Gold", {item(CraftItem::RawGold)}, 3, 3, full, Block::RawGoldBlock, 1);
            addExtraItem("Raw Gold from Block", {block(Block::RawGoldBlock)}, 1, 1, one,
                         CraftItem::RawGold, 9, true);
            addExtra("Block of Raw Copper", {item(CraftItem::RawCopper)}, 3, 3, full,
                     Block::RawCopperBlock, 1);
            addExtraItem("Raw Copper from Block", {block(Block::RawCopperBlock)}, 1, 1, one,
                         CraftItem::RawCopper, 9, true);

            // ---- bone, dyes, small items ----
            addExtraItem("Bone Meal", {item(CraftItem::Bone)}, 1, 1, one, CraftItem::BoneMeal, 3, true);
            addExtra("Bone Block", {item(CraftItem::BoneMeal)}, 3, 3, full, Block::BoneBlock, 1);
            addExtraItem("Bone Meal from Block", {block(Block::BoneBlock)}, 1, 1, one,
                         CraftItem::BoneMeal, 9, true);
            addExtraItem("White Dye from Bone Meal", {item(CraftItem::BoneMeal)}, 1, 1, one,
                         CraftItem::WhiteDye, 1, true);
            addExtraItem("Blue Dye from Lapis", {item(CraftItem::LapisLazuli)}, 1, 1, one,
                         CraftItem::BlueDye, 1, true);
            addExtraItem("Red Dye from Beetroot", {item(CraftItem::Beetroot)}, 1, 1, one,
                         CraftItem::RedDye, 1, true);
            addExtraItem("Magma Cream",
                         {item(CraftItem::SlimeBall), item(CraftItem::BlazePowder)}, 2, 1, pair,
                         CraftItem::MagmaCream, 1, true);
            addExtraItem("Leather from Rabbit Hide", {item(CraftItem::RabbitHide)}, 2, 2, square,
                         CraftItem::Leather, 1);
            addExtraItem("Wool from String", {item(CraftItem::String)}, 2, 2, square,
                         CraftItem::Wool, 1);
            addExtraItem("Saddle", {item(CraftItem::Leather), item(CraftItem::IronIngot)}, 3, 2,
                         {{0, 1, 0, 1, 2, 1, 0, 0, 0}}, CraftItem::Saddle, 1);
            addExtraItem("Clock", {item(CraftItem::GoldIngot), item(CraftItem::RedstoneDust)}, 3, 3,
                         {{0, 1, 0, 1, 2, 1, 0, 1, 0}}, CraftItem::Clock, 1);
            addExtra("Torch (Charcoal)", {item(CraftItem::Charcoal), item(CraftItem::Stick)}, 1, 2,
                     {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, Block::Torch, 4);

            // ---- natural blocks ----
            addExtra("Coarse Dirt", {block(Block::Dirt), block(Block::Gravel)}, 2, 2, checker,
                     Block::CoarseDirt, 4);
            addExtra("Packed Ice", {block(Block::Ice)}, 3, 3, full, Block::PackedIce, 1);
            addExtra("Blue Ice", {block(Block::PackedIce)}, 3, 3, full, Block::BlueIce, 1);
            addExtra("Dripstone Block", {block(Block::PointedDripstoneUpTip)}, 2, 2, square,
                     Block::DripstoneBlock, 1);
            addExtra("Packed Mud", {block(Block::MudBlock), item(CraftItem::Wheat)}, 2, 1, pair,
                     Block::PackedMud, 1, true);
            addExtra("Mud Bricks", {block(Block::PackedMud)}, 2, 2, square, Block::MudBrick, 4);
            addExtra("Moss Carpet", {block(Block::MossBlock)}, 2, 1,
                     {{1, 1, 0, 0, 0, 0, 0, 0, 0}}, Block::MossCarpet, 3);
            addExtra("Pale Moss Carpet", {block(Block::PaleMossBlock)}, 2, 1,
                     {{1, 1, 0, 0, 0, 0, 0, 0, 0}}, Block::PaleMossCarpet, 3);
            addExtra("Glowstone", {item(CraftItem::GlowstoneDust)}, 2, 2, square, Block::glowstone, 1);
            addExtra("Nether Wart Block", {item(CraftItem::NetherWart)}, 3, 3, full,
                     Block::NetherWartBlock, 1);

            // ---- stone ----
            addExtra("Diorite", {block(Block::Cobblestone), item(CraftItem::Quartz)}, 2, 2, checker,
                     Block::Diorite, 2);
            addExtra("Granite", {block(Block::Diorite), item(CraftItem::Quartz)}, 2, 1, pair,
                     Block::Granite, 1, true);
            addExtra("Mossy Cobblestone (Vine)", {block(Block::Cobblestone), block(Block::Vine)}, 2,
                     1, pair, Block::MossyCobblestone, 1, true);
            addExtra("Mossy Cobblestone (Moss)", {block(Block::Cobblestone), block(Block::MossBlock)},
                     2, 1, pair, Block::MossyCobblestone, 1, true);
            addExtra("Mossy Stone Bricks (Vine)", {block(Block::StoneBricks), block(Block::Vine)}, 2,
                     1, pair, Block::MossyStoneBrick, 1, true);
            addExtra("Mossy Stone Bricks (Moss)",
                     {block(Block::StoneBricks), block(Block::MossBlock)}, 2, 1, pair,
                     Block::MossyStoneBrick, 1, true);
            addExtra("Polished Basalt", {block(Block::Basalt)}, 2, 2, square, Block::PolishedBasalt, 4);
            addExtra("Lodestone",
                     {block(Block::ChiseledStoneBricks), item(CraftItem::IronIngot)}, 3, 3,
                     {{1, 1, 1, 1, 2, 1, 1, 1, 1}}, Block::Lodestone, 1);
            addExtra("Jukebox", {plank, item(CraftItem::Diamond)}, 3, 3,
                     {{1, 1, 1, 1, 2, 1, 1, 1, 1}}, Block::Jukebox, 1);

            // ---- copper (oxidized stages) ----
            addExtra("Exposed Cut Copper", {block(Block::ExposedCopperBlock)}, 2, 2, square,
                     Block::ExposedCutCopperBlock, 4);
            addExtra("Weathered Cut Copper", {block(Block::WeatheredCopperBlock)}, 2, 2, square,
                     Block::WeatheredCutCopperBlock, 4);
            addExtra("Oxidized Cut Copper", {block(Block::OxidizedCopperBlock)}, 2, 2, square,
                     Block::OxidizedCutCopperBlock, 4);
            addExtra("Exposed Copper Grate", {block(Block::ExposedCopperBlock)}, 3, 3,
                     {{0, 1, 0, 1, 0, 1, 0, 1, 0}}, Block::ExposedCopperGrate, 4);
            addExtra("Weathered Copper Grate", {block(Block::WeatheredCopperBlock)}, 3, 3,
                     {{0, 1, 0, 1, 0, 1, 0, 1, 0}}, Block::WeatheredCopperGrate, 4);
            addExtra("Oxidized Copper Grate", {block(Block::OxidizedCopperBlock)}, 3, 3,
                     {{0, 1, 0, 1, 0, 1, 0, 1, 0}}, Block::OxidizedCopperGrate, 4);

            // ---- wood: 4 logs -> 3 wood, 9 bamboo -> block ----
            const Block woods[][2] = {
                {Block::Wood, Block::OakWood},
                {Block::SpruceLog, Block::SpruceWood},
                {Block::BirchLog, Block::BirchWood},
                {Block::JungleLog, Block::JungleWood},
                {Block::AcaciaLog, Block::AcaciaWood},
                {Block::DarkOakLog, Block::DarkOakWood},
                {Block::MangroveLog, Block::MangroveWood},
                {Block::CherryLog, Block::CherryWood},
                {Block::StrippedOakLog, Block::StrippedOakWood},
                {Block::StrippedSpruceLog, Block::StrippedSpruceWood},
                {Block::StrippedBirchLog, Block::StrippedBirchWood},
                {Block::StrippedJungleLog, Block::StrippedJungleWood},
                {Block::StrippedDarkOakLog, Block::StrippedDarkOakWood},
                {Block::StrippedMangroveLog, Block::StrippedMangroveWood},
                {Block::StrippedCherryLog, Block::StrippedCherryWood}};
            for (const auto& wood : woods) {
                const std::string name = std::string(blockDisplayName(wood[1]));
                RecipeIngredient log = block(wood[0]);
                log.exact = true;
                addExtra(name.c_str(), {log}, 2, 2, square, wood[1], 3);
            }
            addExtra("Block of Bamboo", {block(Block::Bamboo)}, 3, 3, full, Block::BambooBlock, 1);

            // ---- carpets, stained glass, panes ----
            static const char* const colors[16] = {
                "White", "Orange", "Magenta", "Light Blue", "Yellow", "Lime",  "Pink", "Gray",
                "Light Gray", "Cyan", "Purple", "Blue",     "Brown",  "Green", "Red",  "Black"};
            for (int color = 0; color < 16; ++color) {
                const RecipeIngredient wool =
                    color == 0 ? item(CraftItem::Wool)
                               : block(static_cast<Block>(static_cast<int>(Block::WhiteWool) + color));
                const std::string name = std::string(colors[color]) + " Carpet";
                addExtra(name.c_str(), {wool}, 2, 1, {{1, 1, 0, 0, 0, 0, 0, 0, 0}},
                         static_cast<Block>(static_cast<int>(Block::WhiteCarpet) + color), 3);
            }
            const std::array<int, 9> around{{1, 1, 1, 1, 2, 1, 1, 1, 1}};
            addExtra("White Stained Glass", {block(Block::Glass), item(CraftItem::WhiteDye)}, 3, 3,
                     around, Block::WhiteStainedGlass, 8);
            addExtra("Light Gray Stained Glass",
                     {block(Block::Glass), item(CraftItem::LightGrayDye)}, 3, 3, around,
                     Block::LightGrayStainedGlass, 8);
            addExtra("Black Stained Glass", {block(Block::Glass), item(CraftItem::BlackDye)}, 3, 3,
                     around, Block::BlackStainedGlass, 8);
            addExtra("Brown Stained Glass", {block(Block::Glass), item(CraftItem::BrownDye)}, 3, 3,
                     around, Block::BrownStainedGlass, 8);
            addExtra("Glass Pane", {block(Block::Glass)}, 3, 2, {{1, 1, 1, 1, 1, 1, 0, 0, 0}},
                     Block::GlassPane, 16);
            addExtra("White Stained Glass Pane", {block(Block::WhiteStainedGlass)}, 3, 2,
                     {{1, 1, 1, 1, 1, 1, 0, 0, 0}}, Block::WhiteStainedGlassPane, 16);
        }
'''


def main():
    path = Path("src/Crafting.cpp")
    if not path.is_file():
        sys.exit("src/Crafting.cpp not found: run the script from the project root.")
    text = path.read_text(encoding="utf-8")
    if MARKER in text:
        print("Already applied, nothing to do.")
        return
    anchor = re.compile(
        r"^[ \t]*for\s*\(\s*std::size_t\s+index\s*=\s*0\s*;\s*index\s*<\s*"
        r"result\.recipes\.size\(\)\s*;", re.MULTILINE)
    matches = list(anchor.finditer(text))
    if len(matches) != 1:
        sys.exit(f"Anchor found {len(matches)} times (expected 1). Nothing changed.")
    position = matches[0].start()
    shutil.copy2(path, path.with_name(path.name + ".recipesbak"))
    path.write_text(text[:position] + CODE + text[position:], encoding="utf-8")
    print("Done: missing recipes added to src/Crafting.cpp")


if __name__ == "__main__":
    main()
