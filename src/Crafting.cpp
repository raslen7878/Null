#include "Crafting.hpp"
#include "BoatTypes.hpp"

#include <algorithm>
#include <array>
#include <string>
#include <vector>

namespace {

#define CONCRETE_POWDER_RECIPE(color, dye)                                                         \
    {                                                                                              \
        CraftRecipeId::ConcretePowder##color, #color " Concrete Powder",                           \
            {Block::Sand, CraftItem::None, 4}, {Block::Gravel, CraftItem::None, 4},                \
            CraftItem::None, ToolType::None, 8, ArmorType::None, {Block::Air, CraftItem::dye, 1},  \
            Block::color##ConcretePowder                                                           \
    }

#define TERRACOTTA_DYE_RECIPE(color, dye, label)                                                   \
    {                                                                                              \
        CraftRecipeId::DyeTerracotta##color, label " Terracotta",                                  \
            {Block::Terracotta, CraftItem::None, 8}, {Block::Air, CraftItem::dye, 1},              \
            CraftItem::None, ToolType::None, 8, ArmorType::None, {}, Block::color##Terracotta      \
    }

#define REDSTONE_BUTTON_RECIPE(id, label, material, variant)                                       \
    {                                                                                              \
        CraftRecipeId::id, label " Button",                                                        \
            {Block::Air, CraftItem::material, 1, CraftItem::material == CraftItem::WoodenPlanks},  \
            {}, CraftItem::None, ToolType::None, 1, ArmorType::None, {},                           \
            redstone::redstoneButtonBlock(redstone::ButtonVariant::variant,                        \
                                          redstone::LeverMount::FloorX, false)                     \
    }
#define REDSTONE_PLATE_RECIPE(id, label, material, variant)                                        \
    {                                                                                              \
        CraftRecipeId::id, label " Pressure Plate",                                                \
            {Block::Air, CraftItem::material, 2, CraftItem::material == CraftItem::WoodenPlanks},  \
            {}, CraftItem::None, ToolType::None, 1, ArmorType::None, {},                           \
            redstone::pressurePlateBlock(redstone::PressurePlateVariant::variant, 0)               \
    }

constexpr std::array<CraftRecipe, static_cast<std::size_t>(CraftRecipeId::Count)> Recipes{
    {{CraftRecipeId::WoodenPlanks,
      "Wooden Planks",
      {Block::Wood, CraftItem::None, 1},
      {},
      CraftItem::WoodenPlanks,
      ToolType::None,
      4},
     {CraftRecipeId::Sticks,
      "Sticks",
      {Block::Air, CraftItem::WoodenPlanks, 2},
      {},
      CraftItem::Stick,
      ToolType::None,
      4},
     {CraftRecipeId::CraftingTable,
      "Crafting Table",
      {Block::Air, CraftItem::WoodenPlanks, 4},
      {},
      CraftItem::CraftingTable,
      ToolType::None,
      1},
     {CraftRecipeId::Chest,
      "Chest",
      {Block::Air, CraftItem::WoodenPlanks, 8},
      {},
      CraftItem::Chest,
      ToolType::None,
      1},
     {CraftRecipeId::WoodenPickaxe,
      "Wooden Pickaxe",
      {Block::Air, CraftItem::WoodenPlanks, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::WoodenPickaxe,
      1},
     {CraftRecipeId::WoodenAxe,
      "Wooden Axe",
      {Block::Air, CraftItem::WoodenPlanks, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::WoodenAxe,
      1},
     {CraftRecipeId::JunglePlanks,
      "Jungle Planks",
      {Block::JungleLog, CraftItem::None, 1},
      {},
      CraftItem::JunglePlanks,
      ToolType::None,
      4},
     {CraftRecipeId::AcaciaPlanks,
      "Acacia Planks",
      {Block::AcaciaLog, CraftItem::None, 1},
      {},
      CraftItem::AcaciaPlanks,
      ToolType::None,
      4},
     {CraftRecipeId::StonePickaxe,
      "Stone Pickaxe",
      {Block::Cobblestone, CraftItem::None, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::StonePickaxe,
      1},
     {CraftRecipeId::StoneAxe,
      "Stone Axe",
      {Block::Cobblestone, CraftItem::None, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::StoneAxe,
      1},
     // Iron gear needs ingots: smelt raw iron in a furnace.
     {CraftRecipeId::IronPickaxe,
      "Iron Pickaxe",
      {Block::Air, CraftItem::IronIngot, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::IronPickaxe,
      1},
     {CraftRecipeId::IronAxe,
      "Iron Axe",
      {Block::Air, CraftItem::IronIngot, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::IronAxe,
      1},
     {CraftRecipeId::IronSword,
      "Iron Sword",
      {Block::Air, CraftItem::IronIngot, 2},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::IronSword,
      1},
     {CraftRecipeId::DiamondPickaxe,
      "Diamond Pickaxe",
      {Block::Air, CraftItem::Diamond, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::DiamondPickaxe,
      1},
     {CraftRecipeId::DiamondAxe,
      "Diamond Axe",
      {Block::Air, CraftItem::Diamond, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::DiamondAxe,
      1},
     {CraftRecipeId::DiamondSword,
      "Diamond Sword",
      {Block::Air, CraftItem::Diamond, 2},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::DiamondSword,
      1},

     {CraftRecipeId::IronHelmet,
      "Iron Helmet",
      {Block::Air, CraftItem::IronIngot, 5},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::IronHelmet},
     {CraftRecipeId::IronChestplate,
      "Iron Chestplate",
      {Block::Air, CraftItem::IronIngot, 8},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::IronChestplate},
     {CraftRecipeId::IronLeggings,
      "Iron Leggings",
      {Block::Air, CraftItem::IronIngot, 7},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::IronLeggings},
     {CraftRecipeId::IronBoots,
      "Iron Boots",
      {Block::Air, CraftItem::IronIngot, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::IronBoots},
     {CraftRecipeId::DiamondHelmet,
      "Diamond Helmet",
      {Block::Air, CraftItem::Diamond, 5},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::DiamondHelmet},
     {CraftRecipeId::DiamondChestplate,
      "Diamond Chestplate",
      {Block::Air, CraftItem::Diamond, 8},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::DiamondChestplate},
     {CraftRecipeId::DiamondLeggings,
      "Diamond Leggings",
      {Block::Air, CraftItem::Diamond, 7},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::DiamondLeggings},
     {CraftRecipeId::DiamondBoots,
      "Diamond Boots",
      {Block::Air, CraftItem::Diamond, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::DiamondBoots},
     {CraftRecipeId::Furnace,
      "Furnace",
      {Block::Cobblestone, CraftItem::None, 8},
      {},
      CraftItem::Furnace,
      ToolType::None,
      1},
     {CraftRecipeId::Shield,
      "Shield",
      {Block::Air, CraftItem::WoodenPlanks, 6},
      {Block::Air, CraftItem::IronIngot, 1},
      CraftItem::Shield,
      ToolType::None,
      1},
     {CraftRecipeId::Bed,
      "Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::WoodenPlanks, 3},
      CraftItem::Bed,
      ToolType::None,
      1},
     {CraftRecipeId::FlintAndSteel,
      "Flint and Steel",
      {Block::Air, CraftItem::IronIngot, 1},
      {Block::Air, CraftItem::Flint, 1},
      CraftItem::FlintAndSteel,
      ToolType::None,
      1},
     {CraftRecipeId::Shears,
      "Shears",
      {Block::Air, CraftItem::IronIngot, 2},
      {},
      CraftItem::None,
      ToolType::Shears,
      1},
     {CraftRecipeId::WoodenShovel,
      "Wooden Shovel",
      {Block::Air, CraftItem::WoodenPlanks, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::WoodenShovel,
      1},
     {CraftRecipeId::WoodenHoe,
      "Wooden Hoe",
      {Block::Air, CraftItem::WoodenPlanks, 2},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::WoodenHoe,
      1},
     {CraftRecipeId::WoodenSword,
      "Wooden Sword",
      {Block::Air, CraftItem::WoodenPlanks, 2},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::WoodenSword,
      1},
     {CraftRecipeId::StoneShovel,
      "Stone Shovel",
      {Block::Cobblestone, CraftItem::None, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::StoneShovel,
      1},
     {CraftRecipeId::StoneHoe,
      "Stone Hoe",
      {Block::Cobblestone, CraftItem::None, 2},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::StoneHoe,
      1},
     {CraftRecipeId::StoneSword,
      "Stone Sword",
      {Block::Cobblestone, CraftItem::None, 2},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::StoneSword,
      1},
     {CraftRecipeId::IronShovel,
      "Iron Shovel",
      {Block::Air, CraftItem::IronIngot, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::IronShovel,
      1},
     {CraftRecipeId::IronHoe,
      "Iron Hoe",
      {Block::Air, CraftItem::IronIngot, 2},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::IronHoe,
      1},
     {CraftRecipeId::DiamondShovel,
      "Diamond Shovel",
      {Block::Air, CraftItem::Diamond, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::DiamondShovel,
      1},
     {CraftRecipeId::DiamondHoe,
      "Diamond Hoe",
      {Block::Air, CraftItem::Diamond, 2},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::DiamondHoe,
      1},
     {CraftRecipeId::LeatherHelmet,
      "Leather Cap",
      {Block::Air, CraftItem::Leather, 5},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::LeatherHelmet},
     {CraftRecipeId::LeatherChestplate,
      "Leather Tunic",
      {Block::Air, CraftItem::Leather, 8},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::LeatherChestplate},
     {CraftRecipeId::LeatherLeggings,
      "Leather Pants",
      {Block::Air, CraftItem::Leather, 7},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::LeatherLeggings},
     {CraftRecipeId::LeatherBoots,
      "Leather Boots",
      {Block::Air, CraftItem::Leather, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::LeatherBoots},
     {CraftRecipeId::GoldPickaxe,
      "Golden Pickaxe",
      {Block::Air, CraftItem::GoldIngot, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::GoldPickaxe,
      1},
     {CraftRecipeId::GoldAxe,
      "Golden Axe",
      {Block::Air, CraftItem::GoldIngot, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::GoldAxe,
      1},
     {CraftRecipeId::GoldShovel,
      "Golden Shovel",
      {Block::Air, CraftItem::GoldIngot, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::GoldShovel,
      1},
     {CraftRecipeId::GoldHoe,
      "Golden Hoe",
      {Block::Air, CraftItem::GoldIngot, 2},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::GoldHoe,
      1},
     {CraftRecipeId::GoldSword,
      "Golden Sword",
      {Block::Air, CraftItem::GoldIngot, 2},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::GoldSword,
      1},
     {CraftRecipeId::CopperPickaxe,
      "Copper Pickaxe",
      {Block::Air, CraftItem::CopperIngot, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::CopperPickaxe,
      1},
     {CraftRecipeId::CopperAxe,
      "Copper Axe",
      {Block::Air, CraftItem::CopperIngot, 3},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::CopperAxe,
      1},
     {CraftRecipeId::CopperShovel,
      "Copper Shovel",
      {Block::Air, CraftItem::CopperIngot, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::CopperShovel,
      1},
     {CraftRecipeId::CopperHoe,
      "Copper Hoe",
      {Block::Air, CraftItem::CopperIngot, 2},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::CopperHoe,
      1},
     {CraftRecipeId::CopperSword,
      "Copper Sword",
      {Block::Air, CraftItem::CopperIngot, 2},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::CopperSword,
      1},
     {CraftRecipeId::CopperHelmet,
      "Copper Helmet",
      {Block::Air, CraftItem::CopperIngot, 5},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::CopperHelmet},
     {CraftRecipeId::CopperChestplate,
      "Copper Chestplate",
      {Block::Air, CraftItem::CopperIngot, 8},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::CopperChestplate},
     {CraftRecipeId::CopperLeggings,
      "Copper Leggings",
      {Block::Air, CraftItem::CopperIngot, 7},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::CopperLeggings},
     {CraftRecipeId::CopperBoots,
      "Copper Boots",
      {Block::Air, CraftItem::CopperIngot, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::CopperBoots},
     {CraftRecipeId::GoldHelmet,
      "Golden Helmet",
      {Block::Air, CraftItem::GoldIngot, 5},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::GoldHelmet},
     {CraftRecipeId::GoldChestplate,
      "Golden Chestplate",
      {Block::Air, CraftItem::GoldIngot, 8},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::GoldChestplate},
     {CraftRecipeId::GoldLeggings,
      "Golden Leggings",
      {Block::Air, CraftItem::GoldIngot, 7},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::GoldLeggings},
     {CraftRecipeId::GoldBoots,
      "Golden Boots",
      {Block::Air, CraftItem::GoldIngot, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::GoldBoots},
     {CraftRecipeId::Bucket,
      "Bucket",
      {Block::Air, CraftItem::IronIngot, 3},
      {},
      CraftItem::Bucket,
      ToolType::None,
      1},
     {CraftRecipeId::BirchPlanks,
      "Birch Planks",
      {Block::BirchLog, CraftItem::None, 1},
      {},
      CraftItem::BirchPlanks,
      ToolType::None,
      4},
     {CraftRecipeId::Brush,
      "Brush",
      {Block::Air, CraftItem::Leather, 1},
      {Block::Air, CraftItem::CopperIngot, 1},
      CraftItem::None,
      ToolType::Brush,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::Stick, 1}},
     // SNOWBALL_THROW: 2x2 snowballs make a snow block.
     {CraftRecipeId::SnowBlock,
      "Snow Block",
      {Block::Air, CraftItem::Snowball, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::Snow},
     {CraftRecipeId::DriedKelpBlock,
      "Dried Kelp Block",
      {Block::Air, CraftItem::DriedKelp, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::DriedKelpBlock},
     {CraftRecipeId::DarkOakPlanks,
      "Dark Oak Planks",
      {Block::DarkOakLog, CraftItem::None, 1},
      {},
      CraftItem::DarkOakPlanks,
      ToolType::None,
      4},
     // DYES
     {CraftRecipeId::RedDyeFromPoppy,
      "Red Dye",
      {Block::Poppy, CraftItem::None, 1},
      {},
      CraftItem::RedDye,
      ToolType::None,
      1},
     {CraftRecipeId::RedDyeFromRedTulip,
      "Red Dye",
      {Block::RedTulip, CraftItem::None, 1},
      {},
      CraftItem::RedDye,
      ToolType::None,
      1},
     {CraftRecipeId::RedDyeFromRoseBush,
      "Red Dye",
      {Block::RoseBush, CraftItem::None, 1},
      {},
      CraftItem::RedDye,
      ToolType::None,
      2},
     {CraftRecipeId::YellowDyeFromDandelion,
      "Yellow Dye",
      {Block::Dandelion, CraftItem::None, 1},
      {},
      CraftItem::YellowDye,
      ToolType::None,
      1},
     {CraftRecipeId::YellowDyeFromSunflower,
      "Yellow Dye",
      {Block::Sunflower, CraftItem::None, 1},
      {},
      CraftItem::YellowDye,
      ToolType::None,
      2},
     {CraftRecipeId::OrangeDyeFromOrangeTulip,
      "Orange Dye",
      {Block::OrangeTulip, CraftItem::None, 1},
      {},
      CraftItem::OrangeDye,
      ToolType::None,
      1},
     {CraftRecipeId::OrangeDyeFromMix,
      "Orange Dye",
      {Block::Air, CraftItem::RedDye, 1},
      {Block::Air, CraftItem::YellowDye, 1},
      CraftItem::OrangeDye,
      ToolType::None,
      2},
     {CraftRecipeId::PinkDyeFromPinkTulip,
      "Pink Dye",
      {Block::PinkTulip, CraftItem::None, 1},
      {},
      CraftItem::PinkDye,
      ToolType::None,
      1},
     {CraftRecipeId::PinkDyeFromPeony,
      "Pink Dye",
      {Block::Peony, CraftItem::None, 1},
      {},
      CraftItem::PinkDye,
      ToolType::None,
      2},
     {CraftRecipeId::PinkDyeFromMix,
      "Pink Dye",
      {Block::Air, CraftItem::RedDye, 1},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::PinkDye,
      ToolType::None,
      2},
     {CraftRecipeId::MagentaDyeFromAllium,
      "Magenta Dye",
      {Block::Allium, CraftItem::None, 1},
      {},
      CraftItem::MagentaDye,
      ToolType::None,
      1},
     {CraftRecipeId::MagentaDyeFromLilac,
      "Magenta Dye",
      {Block::Lilac, CraftItem::None, 1},
      {},
      CraftItem::MagentaDye,
      ToolType::None,
      2},
     {CraftRecipeId::MagentaDyeFromMix,
      "Magenta Dye",
      {Block::Air, CraftItem::PurpleDye, 1},
      {Block::Air, CraftItem::PinkDye, 1},
      CraftItem::MagentaDye,
      ToolType::None,
      2},
     {CraftRecipeId::BlueDyeFromCornflower,
      "Blue Dye",
      {Block::Cornflower, CraftItem::None, 1},
      {},
      CraftItem::BlueDye,
      ToolType::None,
      1},
     {CraftRecipeId::LightGrayDyeFromAzureBluet,
      "Light Gray Dye",
      {Block::AzureBluet, CraftItem::None, 1},
      {},
      CraftItem::LightGrayDye,
      ToolType::None,
      1},
     {CraftRecipeId::LightGrayDyeFromOxeyeDaisy,
      "Light Gray Dye",
      {Block::OxeyeDaisy, CraftItem::None, 1},
      {},
      CraftItem::LightGrayDye,
      ToolType::None,
      1},
     {CraftRecipeId::LightGrayDyeFromWhiteTulip,
      "Light Gray Dye",
      {Block::WhiteTulip, CraftItem::None, 1},
      {},
      CraftItem::LightGrayDye,
      ToolType::None,
      1},
     {CraftRecipeId::LightGrayDyeFromMix,
      "Light Gray Dye",
      {Block::Air, CraftItem::GrayDye, 1},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::LightGrayDye,
      ToolType::None,
      2},
     {CraftRecipeId::WhiteDyeFromLilyOfTheValley,
      "White Dye",
      {Block::LilyOfTheValley, CraftItem::None, 1},
      {},
      CraftItem::WhiteDye,
      ToolType::None,
      1},
     {CraftRecipeId::LightBlueDyeFromMix,
      "Light Blue Dye",
      {Block::Air, CraftItem::BlueDye, 1},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::LightBlueDye,
      ToolType::None,
      2},
     {CraftRecipeId::LimeDyeFromMix,
      "Lime Dye",
      {Block::Air, CraftItem::GreenDye, 1},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::LimeDye,
      ToolType::None,
      2},
     {CraftRecipeId::GrayDyeFromMix,
      "Gray Dye",
      {Block::Air, CraftItem::BlackDye, 1},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::GrayDye,
      ToolType::None,
      2},
     {CraftRecipeId::CyanDyeFromMix,
      "Cyan Dye",
      {Block::Air, CraftItem::BlueDye, 1},
      {Block::Air, CraftItem::GreenDye, 1},
      CraftItem::CyanDye,
      ToolType::None,
      2},
     {CraftRecipeId::PurpleDyeFromMix,
      "Purple Dye",
      {Block::Air, CraftItem::BlueDye, 1},
      {Block::Air, CraftItem::RedDye, 1},
      CraftItem::PurpleDye,
      ToolType::None,
      2},
     {CraftRecipeId::BlackDyeFromInkSac,
      "Black Dye",
      {Block::Air, CraftItem::InkSac, 1},
      {},
      CraftItem::BlackDye,
      ToolType::None,
      1},
     {CraftRecipeId::BrickBlock,
      "Bricks",
      {Block::Air, CraftItem::Brick, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::BrickBlock},
     {CraftRecipeId::FlowerPot,
      "Flower Pot",
      {Block::Air, CraftItem::Brick, 3},
      {},
      CraftItem::FlowerPot,
      ToolType::None,
      1},
     {CraftRecipeId::OakDoor,
      "Oak Door",
      {Block::Air, CraftItem::WoodenPlanks, 6, true},
      {},
      CraftItem::OakDoor,
      ToolType::None,
      3},
     {CraftRecipeId::OakTrapdoor,
      "Oak Trapdoor",
      {Block::Air, CraftItem::WoodenPlanks, 6, true},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::OakTrapdoorNorthClosed},
     {CraftRecipeId::CopperBlock,
      "Copper Block",
      {Block::Air, CraftItem::CopperIngot, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::CopperBlock},
     {CraftRecipeId::CutCopper,
      "Cut Copper",
      {Block::CopperBlock, CraftItem::None, 4},
      {},
      CraftItem::None,
      ToolType::None,
      4,
      ArmorType::None,
      {},
      Block::CutCopperBlock},
     {CraftRecipeId::ChiseledCopper,
      "Chiseled Copper",
      {Block::CutCopperBlock, CraftItem::None, 1},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::ChiseledCopperBlock},
     {CraftRecipeId::WhiteBedDye,
      "White Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::WhiteBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::OrangeBedDye,
      "Orange Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::OrangeDye, 1},
      CraftItem::OrangeBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::MagentaBedDye,
      "Magenta Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::MagentaDye, 1},
      CraftItem::MagentaBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::LightBlueBedDye,
      "Light Blue Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::LightBlueDye, 1},
      CraftItem::LightBlueBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::YellowBedDye,
      "Yellow Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::YellowDye, 1},
      CraftItem::YellowBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::LimeBedDye,
      "Lime Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::LimeDye, 1},
      CraftItem::LimeBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::PinkBedDye,
      "Pink Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::PinkDye, 1},
      CraftItem::PinkBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::GrayBedDye,
      "Gray Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::GrayDye, 1},
      CraftItem::GrayBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::LightGrayBedDye,
      "Light Gray Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::LightGrayDye, 1},
      CraftItem::LightGrayBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::CyanBedDye,
      "Cyan Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::CyanDye, 1},
      CraftItem::CyanBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::PurpleBedDye,
      "Purple Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::PurpleDye, 1},
      CraftItem::PurpleBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::BlueBedDye,
      "Blue Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::BlueDye, 1},
      CraftItem::BlueBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::BrownBedDye,
      "Brown Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::BrownDye, 1},
      CraftItem::BrownBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::GreenBedDye,
      "Green Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::GreenDye, 1},
      CraftItem::GreenBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::RedBedDye,
      "Red Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::RedDye, 1},
      CraftItem::RedBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::BlackBedDye,
      "Black Bed",
      {Block::Air, CraftItem::Wool, 3},
      {Block::Air, CraftItem::BlackDye, 1},
      CraftItem::BlackBed,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::WoodenPlanks, 3}},
     {CraftRecipeId::DyeWhiteWool,
      "White Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::WhiteDye, 1},
      CraftItem::WhiteWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeOrangeWool,
      "Orange Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::OrangeDye, 1},
      CraftItem::OrangeWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeMagentaWool,
      "Magenta Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::MagentaDye, 1},
      CraftItem::MagentaWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeLightBlueWool,
      "Light Blue Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::LightBlueDye, 1},
      CraftItem::LightBlueWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeYellowWool,
      "Yellow Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::YellowDye, 1},
      CraftItem::YellowWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeLimeWool,
      "Lime Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::LimeDye, 1},
      CraftItem::LimeWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyePinkWool,
      "Pink Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::PinkDye, 1},
      CraftItem::PinkWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeGrayWool,
      "Gray Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::GrayDye, 1},
      CraftItem::GrayWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeLightGrayWool,
      "Light Gray Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::LightGrayDye, 1},
      CraftItem::LightGrayWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeCyanWool,
      "Cyan Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::CyanDye, 1},
      CraftItem::CyanWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyePurpleWool,
      "Purple Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::PurpleDye, 1},
      CraftItem::PurpleWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeBlueWool,
      "Blue Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::BlueDye, 1},
      CraftItem::BlueWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeBrownWool,
      "Brown Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::BrownDye, 1},
      CraftItem::BrownWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeGreenWool,
      "Green Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::GreenDye, 1},
      CraftItem::GreenWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeRedWool,
      "Red Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::RedDye, 1},
      CraftItem::RedWool,
      ToolType::None,
      1},
     {CraftRecipeId::DyeBlackWool,
      "Black Wool",
      {Block::Air, CraftItem::Wool, 1},
      {Block::Air, CraftItem::BlackDye, 1},
      CraftItem::BlackWool,
      ToolType::None,
      1},
     {CraftRecipeId::DiamondBlock,
      "Diamond Block",
      {Block::Air, CraftItem::Diamond, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::DiamondBlock},
     {CraftRecipeId::DiamondFromBlock,
      "Diamonds",
      {Block::DiamondBlock, CraftItem::None, 1},
      {},
      CraftItem::Diamond,
      ToolType::None,
      9},
     {CraftRecipeId::CoalBlock,
      "Coal Block",
      {Block::Air, CraftItem::Coal, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::CoalBlock},
     {CraftRecipeId::CoalFromBlock,
      "Coal",
      {Block::CoalBlock, CraftItem::None, 1},
      {},
      CraftItem::Coal,
      ToolType::None,
      9},
     {CraftRecipeId::IronBlock,
      "Block of Iron",
      {Block::Air, CraftItem::IronIngot, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::IronBlock},
     {CraftRecipeId::IronFromBlock,
      "Iron Ingots",
      {Block::IronBlock, CraftItem::None, 1},
      {},
      CraftItem::IronIngot,
      ToolType::None,
      9},
     {CraftRecipeId::RawIronBlock,
      "Block of Raw Iron",
      {Block::Air, CraftItem::RawIron, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::RawIronBlock},
     {CraftRecipeId::RawIronFromBlock,
      "Raw Iron",
      {Block::RawIronBlock, CraftItem::None, 1},
      {},
      CraftItem::RawIron,
      ToolType::None,
      9},
     {CraftRecipeId::LapisBlock,
      "Lapis Lazuli Block",
      {Block::Air, CraftItem::LapisLazuli, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::LapisBlock},
     {CraftRecipeId::LapisFromBlock,
      "Lapis Lazuli",
      {Block::LapisBlock, CraftItem::None, 1},
      {},
      CraftItem::LapisLazuli,
      ToolType::None,
      9},
     {CraftRecipeId::RedstoneBlock,
      "Block of Redstone",
      {Block::Air, CraftItem::RedstoneDust, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::RedstoneBlock},
     {CraftRecipeId::RedstoneFromBlock,
      "Redstone Dust",
      {Block::RedstoneBlock, CraftItem::None, 1},
      {},
      CraftItem::RedstoneDust,
      ToolType::None,
      9},
     {CraftRecipeId::IronBars,
      "Iron Bars",
      {Block::Air, CraftItem::IronIngot, 6},
      {},
      CraftItem::None,
      ToolType::None,
      16,
      ArmorType::None,
      {},
      Block::IronBars},
     {CraftRecipeId::IronChain,
      "Iron Chain",
      {Block::Air, CraftItem::IronIngot, 3},
      {},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::IronChain},
     CONCRETE_POWDER_RECIPE(White, WhiteDye),
     CONCRETE_POWDER_RECIPE(Orange, OrangeDye),
     CONCRETE_POWDER_RECIPE(Magenta, MagentaDye),
     CONCRETE_POWDER_RECIPE(LightBlue, LightBlueDye),
     CONCRETE_POWDER_RECIPE(Yellow, YellowDye),
     CONCRETE_POWDER_RECIPE(Lime, LimeDye),
     CONCRETE_POWDER_RECIPE(Pink, PinkDye),
     CONCRETE_POWDER_RECIPE(Gray, GrayDye),
     CONCRETE_POWDER_RECIPE(LightGray, LightGrayDye),
     CONCRETE_POWDER_RECIPE(Cyan, CyanDye),
     CONCRETE_POWDER_RECIPE(Purple, PurpleDye),
     CONCRETE_POWDER_RECIPE(Blue, BlueDye),
     CONCRETE_POWDER_RECIPE(Brown, BrownDye),
     CONCRETE_POWDER_RECIPE(Green, GreenDye),
     CONCRETE_POWDER_RECIPE(Red, RedDye),
     CONCRETE_POWDER_RECIPE(Black, BlackDye),
     // WOOD_DOORS
     {CraftRecipeId::SprucePlanks,
      "Spruce Planks",
      {Block::SpruceLog, CraftItem::None, 1},
      {},
      CraftItem::SprucePlanks,
      ToolType::None,
      4},
     {CraftRecipeId::MangrovePlanks,
      "Mangrove Planks", // MANGROVE_WOOD: one log gives four planks
      {Block::MangroveLog, CraftItem::None, 1},
      {},
      CraftItem::MangrovePlanks,
      ToolType::None,
      4},
     {CraftRecipeId::CherryPlanks,
      "Cherry Planks",
      {Block::CherryLog, CraftItem::None, 1},
      {},
      CraftItem::CherryPlanks,
      ToolType::None,
      4},
     {CraftRecipeId::PaleOakPlanks,
      "Pale Oak Planks", // PALE_GARDEN: one log gives four planks
      {Block::PaleOakLog, CraftItem::None, 1},
      {},
      CraftItem::PaleOakPlanks,
      ToolType::None,
      4},
     {CraftRecipeId::BambooPlanks,
      "Bamboo Planks",
      {Block::Air, CraftItem::WoodenPlanks, 1},
      {Block::Air, CraftItem::YellowDye, 1},
      CraftItem::BambooPlanks,
      ToolType::None,
      1},
     {CraftRecipeId::CrimsonPlanks,
      "Crimson Planks",
      {Block::Air, CraftItem::WoodenPlanks, 1},
      {Block::Air, CraftItem::MagentaDye, 1},
      CraftItem::CrimsonPlanks,
      ToolType::None,
      1},
     {CraftRecipeId::WarpedPlanks,
      "Warped Planks",
      {Block::Air, CraftItem::WoodenPlanks, 1},
      {Block::Air, CraftItem::CyanDye, 1},
      CraftItem::WarpedPlanks,
      ToolType::None,
      1},
     {CraftRecipeId::PoplarPlanks,
      "Poplar Planks",
      {Block::Air, CraftItem::WoodenPlanks, 1},
      {Block::Air, CraftItem::LimeDye, 1},
      CraftItem::PoplarPlanks,
      ToolType::None,
      1},
     {CraftRecipeId::SpruceDoor,
      "Spruce Door",
      {Block::Air, CraftItem::SprucePlanks, 6},
      {},
      CraftItem::SpruceDoor,
      ToolType::None,
      3},
     {CraftRecipeId::BirchDoor,
      "Birch Door",
      {Block::Air, CraftItem::BirchPlanks, 6},
      {},
      CraftItem::BirchDoor,
      ToolType::None,
      3},
     {CraftRecipeId::JungleDoor,
      "Jungle Door",
      {Block::Air, CraftItem::JunglePlanks, 6},
      {},
      CraftItem::JungleDoor,
      ToolType::None,
      3},
     {CraftRecipeId::AcaciaDoor,
      "Acacia Door",
      {Block::Air, CraftItem::AcaciaPlanks, 6},
      {},
      CraftItem::AcaciaDoor,
      ToolType::None,
      3},
     {CraftRecipeId::DarkOakDoor,
      "Dark Oak Door",
      {Block::Air, CraftItem::DarkOakPlanks, 6},
      {},
      CraftItem::DarkOakDoor,
      ToolType::None,
      3},
     {CraftRecipeId::MangroveDoor,
      "Mangrove Door",
      {Block::Air, CraftItem::MangrovePlanks, 6},
      {},
      CraftItem::MangroveDoor,
      ToolType::None,
      3},
     {CraftRecipeId::CherryDoor,
      "Cherry Door",
      {Block::Air, CraftItem::CherryPlanks, 6},
      {},
      CraftItem::CherryDoor,
      ToolType::None,
      3},
     {CraftRecipeId::PaleOakDoor,
      "Pale Oak Door",
      {Block::Air, CraftItem::PaleOakPlanks, 6},
      {},
      CraftItem::PaleOakDoor,
      ToolType::None,
      3},
     {CraftRecipeId::BambooDoor,
      "Bamboo Door",
      {Block::Air, CraftItem::BambooPlanks, 6},
      {},
      CraftItem::BambooDoor,
      ToolType::None,
      3},
     {CraftRecipeId::CrimsonDoor,
      "Crimson Door",
      {Block::Air, CraftItem::CrimsonPlanks, 6},
      {},
      CraftItem::CrimsonDoor,
      ToolType::None,
      3},
     {CraftRecipeId::WarpedDoor,
      "Warped Door",
      {Block::Air, CraftItem::WarpedPlanks, 6},
      {},
      CraftItem::WarpedDoor,
      ToolType::None,
      3},
     {CraftRecipeId::PoplarDoor,
      "Poplar Door",
      {Block::Air, CraftItem::PoplarPlanks, 6},
      {},
      CraftItem::PoplarDoor,
      ToolType::None,
      3},
     {CraftRecipeId::SpruceTrapdoor,
      "Spruce Trapdoor",
      {Block::Air, CraftItem::SprucePlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::SpruceTrapdoorNorthClosed},
     {CraftRecipeId::BirchTrapdoor,
      "Birch Trapdoor",
      {Block::Air, CraftItem::BirchPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::BirchTrapdoorNorthClosed},
     {CraftRecipeId::JungleTrapdoor,
      "Jungle Trapdoor",
      {Block::Air, CraftItem::JunglePlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::JungleTrapdoorNorthClosed},
     {CraftRecipeId::AcaciaTrapdoor,
      "Acacia Trapdoor",
      {Block::Air, CraftItem::AcaciaPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::AcaciaTrapdoorNorthClosed},
     {CraftRecipeId::DarkOakTrapdoor,
      "Dark Oak Trapdoor",
      {Block::Air, CraftItem::DarkOakPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::DarkOakTrapdoorNorthClosed},
     {CraftRecipeId::MangroveTrapdoor,
      "Mangrove Trapdoor",
      {Block::Air, CraftItem::MangrovePlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::MangroveTrapdoorNorthClosed},
     {CraftRecipeId::CherryTrapdoor,
      "Cherry Trapdoor",
      {Block::Air, CraftItem::CherryPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::CherryTrapdoorNorthClosed},
     {CraftRecipeId::PaleOakTrapdoor,
      "Pale Oak Trapdoor",
      {Block::Air, CraftItem::PaleOakPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::PaleOakTrapdoorNorthClosed},
     {CraftRecipeId::BambooTrapdoor,
      "Bamboo Trapdoor",
      {Block::Air, CraftItem::BambooPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::BambooTrapdoorNorthClosed},
     {CraftRecipeId::CrimsonTrapdoor,
      "Crimson Trapdoor",
      {Block::Air, CraftItem::CrimsonPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::CrimsonTrapdoorNorthClosed},
     {CraftRecipeId::WarpedTrapdoor,
      "Warped Trapdoor",
      {Block::Air, CraftItem::WarpedPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::WarpedTrapdoorNorthClosed},
     {CraftRecipeId::PoplarTrapdoor,
      "Poplar Trapdoor",
      {Block::Air, CraftItem::PoplarPlanks, 6},
      {},
      CraftItem::None,
      ToolType::None,
      2,
      ArmorType::None,
      {},
      Block::PoplarTrapdoorNorthClosed},
     // BREWING_STAND: cobblestone x3 + a blaze rod (REDSTONE_BLAZE_POWDER).
     {CraftRecipeId::BrewingStand,
      "Brewing Stand",
      {Block::Cobblestone, CraftItem::None, 3},
      {Block::Air, CraftItem::BlazeRod, 1},
      CraftItem::BrewingStand,
      ToolType::None,
      1},
     {CraftRecipeId::EmptyGlassBottle,
      "Glass Bottles",
      {Block::Glass, CraftItem::None, 3},
      {},
      CraftItem::EmptyGlassBottle,
      ToolType::None,
      3},
     // METAL_DOORS
     {CraftRecipeId::IronDoor,
      "Iron Door",
      {Block::Air, CraftItem::IronIngot, 6},
      {},
      CraftItem::IronDoor,
      ToolType::None,
      3},
     {CraftRecipeId::IronTrapdoor,
      "Iron Trapdoor",
      {Block::Air, CraftItem::IronIngot, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::IronTrapdoorNorthClosed},
     {CraftRecipeId::CopperDoor,
      "Copper Door",
      {Block::Air, CraftItem::CopperIngot, 6},
      {},
      CraftItem::CopperDoor,
      ToolType::None,
      3},
     {CraftRecipeId::CopperTrapdoor,
      "Copper Trapdoor",
      {Block::Air, CraftItem::CopperIngot, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::CopperTrapdoorNorthClosed},
     {CraftRecipeId::SugarFromSugarCane,
      "Sugar",
      {Block::Air, CraftItem::SugarCane, 1},
      {},
      CraftItem::Sugar,
      ToolType::None,
      1},
     {CraftRecipeId::GoldNuggetsFromIngot,
      "Gold Nuggets",
      {Block::Air, CraftItem::GoldIngot, 1},
      {},
      CraftItem::GoldNugget,
      ToolType::None,
      9},
     {CraftRecipeId::GoldIngotFromNuggets,
      "Gold Ingot",
      {Block::Air, CraftItem::GoldNugget, 9},
      {},
      CraftItem::GoldIngot,
      ToolType::None,
      1},
     {CraftRecipeId::GlisteringMelonSlice,
      "Glistering Melon Slice",
      {Block::Air, CraftItem::GoldNugget, 8},
      {Block::Air, CraftItem::MelonSlice, 1},
      CraftItem::GlisteringMelonSlice,
      ToolType::None,
      1},
     // SLIME_BLOCK
     {CraftRecipeId::SlimeBlock,
      "Slime Block",
      {Block::Air, CraftItem::SlimeBall, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::SlimeBlock},
     {CraftRecipeId::SlimeBallsFromBlock,
      "Slime Ball",
      {Block::SlimeBlock, CraftItem::None, 1},
      {},
      CraftItem::SlimeBall,
      ToolType::None,
      9},
     // GOLDEN_CARROT: one carrot surrounded by eight gold nuggets
     {CraftRecipeId::GoldenCarrot,
      "Golden Carrot",
      {Block::Air, CraftItem::GoldNugget, 8},
      {Block::Air, CraftItem::Carrot, 1},
      CraftItem::GoldenCarrot,
      ToolType::None,
      1},
     // WOOD_FENCES
     {CraftRecipeId::OakFence,
      "Oak Fence",
      {Block::Air, CraftItem::WoodenPlanks, 4, true},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::OakFence},
     {CraftRecipeId::SpruceFence,
      "Spruce Fence",
      {Block::Air, CraftItem::SprucePlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::SpruceFence},
     {CraftRecipeId::BirchFence,
      "Birch Fence",
      {Block::Air, CraftItem::BirchPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::BirchFence},
     {CraftRecipeId::JungleFence,
      "Jungle Fence",
      {Block::Air, CraftItem::JunglePlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::JungleFence},
     {CraftRecipeId::AcaciaFence,
      "Acacia Fence",
      {Block::Air, CraftItem::AcaciaPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::AcaciaFence},
     {CraftRecipeId::DarkOakFence,
      "Dark Oak Fence",
      {Block::Air, CraftItem::DarkOakPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::DarkOakFence},
     {CraftRecipeId::MangroveFence,
      "Mangrove Fence",
      {Block::Air, CraftItem::MangrovePlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::MangroveFence},
     {CraftRecipeId::CherryFence,
      "Cherry Fence",
      {Block::Air, CraftItem::CherryPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::CherryFence},
     {CraftRecipeId::PaleOakFence,
      "Pale Oak Fence",
      {Block::Air, CraftItem::PaleOakPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::PaleOakFence},
     {CraftRecipeId::BambooFence,
      "Bamboo Fence",
      {Block::Air, CraftItem::BambooPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::BambooFence},
     {CraftRecipeId::CrimsonFence,
      "Crimson Fence",
      {Block::Air, CraftItem::CrimsonPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::CrimsonFence},
     {CraftRecipeId::WarpedFence,
      "Warped Fence",
      {Block::Air, CraftItem::WarpedPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::WarpedFence},
     {CraftRecipeId::PoplarFence,
      "Poplar Fence",
      {Block::Air, CraftItem::PoplarPlanks, 4},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::PoplarFence},
     {CraftRecipeId::OakFenceGate,
      "Oak Fence Gate",
      {Block::Air, CraftItem::WoodenPlanks, 2, true},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::OakFenceGateNorthClosed},
     {CraftRecipeId::SpruceFenceGate,
      "Spruce Fence Gate",
      {Block::Air, CraftItem::SprucePlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::SpruceFenceGateNorthClosed},
     {CraftRecipeId::BirchFenceGate,
      "Birch Fence Gate",
      {Block::Air, CraftItem::BirchPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::BirchFenceGateNorthClosed},
     {CraftRecipeId::JungleFenceGate,
      "Jungle Fence Gate",
      {Block::Air, CraftItem::JunglePlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::JungleFenceGateNorthClosed},
     {CraftRecipeId::AcaciaFenceGate,
      "Acacia Fence Gate",
      {Block::Air, CraftItem::AcaciaPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::AcaciaFenceGateNorthClosed},
     {CraftRecipeId::DarkOakFenceGate,
      "Dark Oak Fence Gate",
      {Block::Air, CraftItem::DarkOakPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::DarkOakFenceGateNorthClosed},
     {CraftRecipeId::MangroveFenceGate,
      "Mangrove Fence Gate",
      {Block::Air, CraftItem::MangrovePlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::MangroveFenceGateNorthClosed},
     {CraftRecipeId::CherryFenceGate,
      "Cherry Fence Gate",
      {Block::Air, CraftItem::CherryPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::CherryFenceGateNorthClosed},
     {CraftRecipeId::PaleOakFenceGate,
      "Pale Oak Fence Gate",
      {Block::Air, CraftItem::PaleOakPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::PaleOakFenceGateNorthClosed},
     {CraftRecipeId::BambooFenceGate,
      "Bamboo Fence Gate",
      {Block::Air, CraftItem::BambooPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::BambooFenceGateNorthClosed},
     {CraftRecipeId::CrimsonFenceGate,
      "Crimson Fence Gate",
      {Block::Air, CraftItem::CrimsonPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::CrimsonFenceGateNorthClosed},
     {CraftRecipeId::WarpedFenceGate,
      "Warped Fence Gate",
      {Block::Air, CraftItem::WarpedPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::WarpedFenceGateNorthClosed},
     {CraftRecipeId::PoplarFenceGate,
      "Poplar Fence Gate",
      {Block::Air, CraftItem::PoplarPlanks, 2},
      {Block::Air, CraftItem::Stick, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::PoplarFenceGateNorthClosed},
     {CraftRecipeId::Stonecutter,
      "Stonecutter",
      {Block::Stone, CraftItem::None, 3},
      {Block::Air, CraftItem::IronIngot, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::Stonecutter},
     // HAY_BALE
     {CraftRecipeId::HayBlock,
      "Hay Bale",
      {Block::Air, CraftItem::Wheat, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::HayBlock},
     {CraftRecipeId::WheatFromHayBlock,
      "Wheat",
      {Block::HayBlock, CraftItem::None, 1},
      {},
      CraftItem::Wheat,
      ToolType::None,
      9},
     {CraftRecipeId::RedSandstone,
      "Red Sandstone",
      {Block::RedSand, CraftItem::None, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::RedSandstone},
     {CraftRecipeId::Torch,
      "Torch",
      {Block::Air, CraftItem::Coal, 1},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      4,
      ArmorType::None,
      {},
      Block::Torch},
     {CraftRecipeId::HorseArmorLeather,
      "Leather Horse Armor",
      {Block::Air, CraftItem::Leather, 7},
      {},
      CraftItem::HorseArmorLeather,
      ToolType::None,
      1},
     {CraftRecipeId::HorseArmorCopper,
      "Copper Horse Armor",
      {Block::Air, CraftItem::CopperIngot, 7},
      {},
      CraftItem::HorseArmorCopper,
      ToolType::None,
      1},
     {CraftRecipeId::HorseArmorIron,
      "Iron Horse Armor",
      {Block::Air, CraftItem::IronIngot, 7},
      {},
      CraftItem::HorseArmorIron,
      ToolType::None,
      1},
     {CraftRecipeId::HorseArmorGold,
      "Golden Horse Armor",
      {Block::Air, CraftItem::GoldIngot, 7},
      {},
      CraftItem::HorseArmorGold,
      ToolType::None,
      1},
     {CraftRecipeId::HorseArmorDiamond,
      "Diamond Horse Armor",
      {Block::Air, CraftItem::Diamond, 7},
      {},
      CraftItem::HorseArmorDiamond,
      ToolType::None,
      1},
     // FERMENTED_SPIDER_EYE: spider eye + brown mushroom + sugar, in any order.
     {CraftRecipeId::FermentedSpiderEye,
      "Fermented Spider Eye",
      {Block::Air, CraftItem::SpiderEye, 1},
      {Block::BrownMushroom, CraftItem::None, 1},
      CraftItem::FermentedSpiderEye,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::Sugar, 1}},
     {CraftRecipeId::Bread,
      "Bread",
      {Block::Air, CraftItem::Wheat, 3},
      {},
      CraftItem::Bread,
      ToolType::None,
      1},
     TERRACOTTA_DYE_RECIPE(Orange, OrangeDye, "Orange"),
     TERRACOTTA_DYE_RECIPE(Yellow, YellowDye, "Yellow"),
     TERRACOTTA_DYE_RECIPE(White, WhiteDye, "White"),
     TERRACOTTA_DYE_RECIPE(Red, RedDye, "Red"),
     TERRACOTTA_DYE_RECIPE(Brown, BrownDye, "Brown"),
     TERRACOTTA_DYE_RECIPE(LightGray, LightGrayDye, "Light Gray"),
     TERRACOTTA_DYE_RECIPE(Magenta, MagentaDye, "Magenta"),
     TERRACOTTA_DYE_RECIPE(LightBlue, LightBlueDye, "Light Blue"),
     TERRACOTTA_DYE_RECIPE(Lime, LimeDye, "Lime"),
     TERRACOTTA_DYE_RECIPE(Pink, PinkDye, "Pink"),
     TERRACOTTA_DYE_RECIPE(Gray, GrayDye, "Gray"),
     TERRACOTTA_DYE_RECIPE(Cyan, CyanDye, "Cyan"),
     TERRACOTTA_DYE_RECIPE(Purple, PurpleDye, "Purple"),
     TERRACOTTA_DYE_RECIPE(Blue, BlueDye, "Blue"),
     TERRACOTTA_DYE_RECIPE(Green, GreenDye, "Green"),
     TERRACOTTA_DYE_RECIPE(Black, BlackDye, "Black"),
     // BOW_RECIPES
     {CraftRecipeId::Bow,
      "Bow",
      {Block::Air, CraftItem::Stick, 3},
      {Block::Air, CraftItem::String, 3},
      CraftItem::Bow,
      ToolType::None,
      1},
     {CraftRecipeId::Arrow,
      "Arrow",
      {Block::Air, CraftItem::Flint, 1},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::Arrow,
      ToolType::None,
      4,
      ArmorType::None,
      {Block::Air, CraftItem::Feather, 1}},
     // WOOD_FENCES
     {CraftRecipeId::OakSign,
      "Oak Sign",
      {Block::Air, CraftItem::WoodenPlanks, 6, true},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::OakSign0},
     {CraftRecipeId::SpruceSign,
      "Spruce Sign",
      {Block::Air, CraftItem::SprucePlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::SpruceSign0},
     {CraftRecipeId::BirchSign,
      "Birch Sign",
      {Block::Air, CraftItem::BirchPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::BirchSign0},
     {CraftRecipeId::JungleSign,
      "Jungle Sign",
      {Block::Air, CraftItem::JunglePlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::JungleSign0},
     {CraftRecipeId::AcaciaSign,
      "Acacia Sign",
      {Block::Air, CraftItem::AcaciaPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::AcaciaSign0},
     {CraftRecipeId::DarkOakSign,
      "Dark Oak Sign",
      {Block::Air, CraftItem::DarkOakPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::DarkOakSign0},
     {CraftRecipeId::MangroveSign,
      "Mangrove Sign",
      {Block::Air, CraftItem::MangrovePlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::MangroveSign0},
     {CraftRecipeId::CherrySign,
      "Cherry Sign",
      {Block::Air, CraftItem::CherryPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::CherrySign0},
     {CraftRecipeId::PaleOakSign,
      "Pale Oak Sign",
      {Block::Air, CraftItem::PaleOakPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::PaleOakSign0},
     {CraftRecipeId::BambooSign,
      "Bamboo Sign",
      {Block::Air, CraftItem::BambooPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::BambooSign0},
     {CraftRecipeId::CrimsonSign,
      "Crimson Sign",
      {Block::Air, CraftItem::CrimsonPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::CrimsonSign0},
     {CraftRecipeId::WarpedSign,
      "Warped Sign",
      {Block::Air, CraftItem::WarpedPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::WarpedSign0},
     {CraftRecipeId::PoplarSign,
      "Poplar Sign",
      {Block::Air, CraftItem::PoplarPlanks, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      3,
      ArmorType::None,
      {},
      Block::PoplarSign0},
     // GOLDEN_APPLE: an apple surrounded by eight gold ingots.
     {CraftRecipeId::GoldenApple,
      "Golden Apple",
      {Block::Air, CraftItem::GoldIngot, 8},
      {Block::Air, CraftItem::Apple, 1},
      CraftItem::GoldenApple,
      ToolType::None,
      1},
     // CARTOGRAPHY_TABLE
     {CraftRecipeId::CartographyTable,
      "Cartography Table",
      {Block::Air, CraftItem::Paper, 2},
      {Block::Air, CraftItem::WoodenPlanks, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::CartographyTable},
     {CraftRecipeId::Paper,
      "Paper",
      {Block::Air, CraftItem::SugarCane, 3},
      {},
      CraftItem::Paper,
      ToolType::None,
      3},
     // MAPS
     {CraftRecipeId::Compass,
      "Compass",
      {Block::Air, CraftItem::IronIngot, 4},
      {Block::RedstoneBlock, CraftItem::None, 1},
      CraftItem::Compass,
      ToolType::None,
      1},
     {CraftRecipeId::EmptyMap,
      "Empty Map",
      {Block::Air, CraftItem::Paper, 8},
      {Block::Air, CraftItem::Compass, 1},
      CraftItem::EmptyMap,
      ToolType::None,
      1},
     {CraftRecipeId::CopperNuggetsFromIngot,
      "Copper Nuggets",
      {Block::Air, CraftItem::CopperIngot, 1},
      {},
      CraftItem::CopperNugget,
      ToolType::None,
      9},
     {CraftRecipeId::CopperIngotFromNuggets,
      "Copper Ingot",
      {Block::Air, CraftItem::CopperNugget, 9},
      {},
      CraftItem::CopperIngot,
      ToolType::None,
      1},
     {CraftRecipeId::IronNuggetsFromIngot,
      "Iron Nuggets",
      {Block::Air, CraftItem::IronIngot, 1},
      {},
      CraftItem::IronNugget,
      ToolType::None,
      9},
     {CraftRecipeId::IronIngotFromNuggets,
      "Iron Ingot",
      {Block::Air, CraftItem::IronNugget, 9},
      {},
      CraftItem::IronIngot,
      ToolType::None,
      1},
     {CraftRecipeId::Book,
      "Book",
      {Block::Air, CraftItem::Paper, 3},
      {Block::Air, CraftItem::Leather, 1},
      CraftItem::Book,
      ToolType::None,
      1},
     {CraftRecipeId::Bookshelf,
      "Bookshelf",
      {Block::Air, CraftItem::WoodenPlanks, 6},
      {Block::Air, CraftItem::Book, 3},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::Bookshelf},
     {CraftRecipeId::Lantern,
      "Lantern",
      {Block::Air, CraftItem::IronNugget, 8},
      {Block::Torch, CraftItem::None, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::Lantern},
     {CraftRecipeId::RedstoneLever,
      "Lever",
      {Block::Air, CraftItem::Stick, 1},
      {Block::Cobblestone, CraftItem::None, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::RedstoneLeverFloorXOff},
     {CraftRecipeId::RedstoneLamp,
      "Redstone Lamp",
      {Block::Air, CraftItem::GlowstoneDust, 4},
      {Block::Air, CraftItem::RedstoneDust, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::RedstoneLamp},
     {CraftRecipeId::RedstoneRepeater,
      "Redstone Repeater",
      {Block::Stone, CraftItem::None, 3},
      {Block::Air, CraftItem::RedstoneDust, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {static_cast<Block>(static_cast<int>(Block::RedstoneTorchState0) + 1), CraftItem::None, 2},
      redstone::repeaterBlock(redstone::RepeaterFacing::North, 1, false)},
     {CraftRecipeId::RedstoneTorch,
      "Redstone Torch",
      {Block::Air, CraftItem::RedstoneDust, 1},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true)},
     REDSTONE_BUTTON_RECIPE(RedstoneButtonOak, "Oak", WoodenPlanks, Oak),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonSpruce, "Spruce", SprucePlanks, Spruce),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonBirch, "Birch", BirchPlanks, Birch),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonJungle, "Jungle", JunglePlanks, Jungle),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonAcacia, "Acacia", AcaciaPlanks, Acacia),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonDarkOak, "Dark Oak", DarkOakPlanks, DarkOak),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonMangrove, "Mangrove", MangrovePlanks, Mangrove),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonCherry, "Cherry", CherryPlanks, Cherry),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonPaleOak, "Pale Oak", PaleOakPlanks, PaleOak),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonBamboo, "Bamboo", BambooPlanks, Bamboo),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonCrimson, "Crimson", CrimsonPlanks, Crimson),
     REDSTONE_BUTTON_RECIPE(RedstoneButtonWarped, "Warped", WarpedPlanks, Warped),
     {CraftRecipeId::RedstoneButtonPolishedBlackstone,
      "Polished Blackstone Button",
      {Block::Blackstone, CraftItem::None, 1},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::redstoneButtonBlock(redstone::ButtonVariant::PolishedBlackstone,
                                    redstone::LeverMount::FloorX, false)},
     {CraftRecipeId::RedstoneButtonStone,
      "Stone Button",
      {Block::Stone, CraftItem::None, 1},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::redstoneButtonBlock(redstone::ButtonVariant::Stone, redstone::LeverMount::FloorX,
                                    false)},
     REDSTONE_PLATE_RECIPE(RedstonePlateOak, "Oak", WoodenPlanks, Oak),
     REDSTONE_PLATE_RECIPE(RedstonePlateSpruce, "Spruce", SprucePlanks, Spruce),
     REDSTONE_PLATE_RECIPE(RedstonePlateBirch, "Birch", BirchPlanks, Birch),
     REDSTONE_PLATE_RECIPE(RedstonePlateJungle, "Jungle", JunglePlanks, Jungle),
     REDSTONE_PLATE_RECIPE(RedstonePlateAcacia, "Acacia", AcaciaPlanks, Acacia),
     REDSTONE_PLATE_RECIPE(RedstonePlateDarkOak, "Dark Oak", DarkOakPlanks, DarkOak),
     REDSTONE_PLATE_RECIPE(RedstonePlateMangrove, "Mangrove", MangrovePlanks, Mangrove),
     REDSTONE_PLATE_RECIPE(RedstonePlateCherry, "Cherry", CherryPlanks, Cherry),
     REDSTONE_PLATE_RECIPE(RedstonePlatePaleOak, "Pale Oak", PaleOakPlanks, PaleOak),
     REDSTONE_PLATE_RECIPE(RedstonePlateBamboo, "Bamboo", BambooPlanks, Bamboo),
     REDSTONE_PLATE_RECIPE(RedstonePlateCrimson, "Crimson", CrimsonPlanks, Crimson),
     REDSTONE_PLATE_RECIPE(RedstonePlateWarped, "Warped", WarpedPlanks, Warped),
     {CraftRecipeId::RedstonePlatePolishedBlackstone,
      "Polished Blackstone Pressure Plate",
      {Block::Blackstone, CraftItem::None, 2},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::pressurePlateBlock(redstone::PressurePlateVariant::PolishedBlackstone, 0)},
     {CraftRecipeId::RedstonePlateStone,
      "Stone Pressure Plate",
      {Block::Stone, CraftItem::None, 2},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::pressurePlateBlock(redstone::PressurePlateVariant::Stone, 0)},
     {CraftRecipeId::RedstonePlateLightWeighted,
      "Light Weighted Pressure Plate",
      {Block::Air, CraftItem::GoldIngot, 2},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::pressurePlateBlock(redstone::PressurePlateVariant::LightWeighted, 0)},
     {CraftRecipeId::RedstonePlateHeavyWeighted,
      "Heavy Weighted Pressure Plate",
      {Block::Air, CraftItem::IronIngot, 2},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::pressurePlateBlock(redstone::PressurePlateVariant::HeavyWeighted, 0)},
     // SPEARS: one head + two sticks
     {CraftRecipeId::WoodenSpear,
      "Wooden Spear",
      {Block::Air, CraftItem::WoodenPlanks, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::WoodenSpear,
      1},
     {CraftRecipeId::StoneSpear,
      "Stone Spear",
      {Block::Cobblestone, CraftItem::None, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::StoneSpear,
      1},
     {CraftRecipeId::CopperSpear,
      "Copper Spear",
      {Block::Air, CraftItem::CopperIngot, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::CopperSpear,
      1},
     {CraftRecipeId::IronSpear,
      "Iron Spear",
      {Block::Air, CraftItem::IronIngot, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::IronSpear,
      1},
     {CraftRecipeId::GoldSpear,
      "Golden Spear",
      {Block::Air, CraftItem::GoldIngot, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::GoldSpear,
      1},
     {CraftRecipeId::DiamondSpear,
      "Diamond Spear",
      {Block::Air, CraftItem::Diamond, 1},
      {Block::Air, CraftItem::Stick, 2},
      CraftItem::None,
      ToolType::DiamondSpear,
      1},
     // HOPPER_BLOCK: 5 iron ingots + a chest (I.I / ICI / .I.)
     {CraftRecipeId::Hopper,
      "Hopper",
      {Block::Air, CraftItem::IronIngot, 5},
      {Block::Air, CraftItem::Chest, 1},
      CraftItem::Hopper,
      ToolType::None,
      1},
     // REDSTONE_PISTON_RECIPES
     {CraftRecipeId::Piston,
      "Piston",
      {Block::Cobblestone, CraftItem::None, 4},
      {Block::Air, CraftItem::IronIngot, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::RedstoneDust, 1},
      redstone::pistonBlock(1, false, false),
      {Block::Air, CraftItem::WoodenPlanks, 3}}, // REDSTONE_PISTON_RECIPE_FULL
     {CraftRecipeId::StickyPiston,
      "Sticky Piston",
      {Block::Air, CraftItem::SlimeBall, 1},
      {redstone::pistonBlock(1, false, false), CraftItem::None, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::pistonBlock(1, true, false)},
     // REDSTONE_NOTE_DAYLIGHT_ITEMS
     {CraftRecipeId::NoteBlock,
      "Note Block",
      {Block::Air, CraftItem::WoodenPlanks, 8},
      {Block::Air, CraftItem::RedstoneDust, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::noteBlockBlock(0, false)},
     {CraftRecipeId::DaylightSensor,
      "Daylight Detector",
      {Block::Glass, CraftItem::None, 3},
      {Block::Air, CraftItem::WoodenPlanks, 3},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::RedstoneDust, 3},
      redstone::daylightSensorBlock(false, 0)},
     // REDSTONE_OBSERVER_TARGET_ITEMS
     {CraftRecipeId::ObserverBlock,
      "Observer",
      {Block::Cobblestone, CraftItem::None, 6},
      {Block::Air, CraftItem::RedstoneDust, 3},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::observerBlock(0, false)},
     {CraftRecipeId::TargetBlock,
      "Target",
      {Block::Air, CraftItem::RedstoneDust, 4},
      {Block::HayBlock, CraftItem::None, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::targetBlock(0)},
     // PRISMARINE: vanilla material recipes.
     {CraftRecipeId::PrismarineFromShards,
      "Prismarine",
      {Block::Air, CraftItem::PrismarineShard, 4},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::Prismarine},
     {CraftRecipeId::PrismarineBricksFromShards,
      "Prismarine Bricks",
      {Block::Air, CraftItem::PrismarineShard, 9},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::PrismarineBricks},
     {CraftRecipeId::DarkPrismarineFromShards,
      "Dark Prismarine",
      {Block::Air, CraftItem::PrismarineShard, 8},
      {},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::BlackDye, 1},
      Block::DarkPrismarine},
     {CraftRecipeId::SeaLanternFromMaterials,
      "Sea Lantern",
      {Block::Air, CraftItem::PrismarineShard, 4},
      {Block::Air, CraftItem::PrismarineCrystals, 5},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::SeaLantern},
     // REDSTONE_DISPENSER_RECIPES
     {CraftRecipeId::Dispenser,
      "Dispenser",
      {Block::Cobblestone, CraftItem::None, 7},
      {Block::Air, CraftItem::Bow, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {Block::Air, CraftItem::RedstoneDust, 1},
      redstone::dispenserBlock(false, 0, false)},
     {CraftRecipeId::Dropper,
      "Dropper",
      {Block::Cobblestone, CraftItem::None, 7},
      {Block::Air, CraftItem::RedstoneDust, 1},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      redstone::dispenserBlock(true, 0, false)},
     // REDSTONE_COMPARATOR: torch-empty-torch / empty-quartz-empty / stone-stone-stone.
     {CraftRecipeId::RedstoneComparator,
      "Redstone Comparator",
      {Block::Stone, CraftItem::None, 3},
      {Block::Air, CraftItem::Quartz, 1},
      CraftItem::Comparator,
      ToolType::None,
      1,
      ArmorType::None,
      {redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true), CraftItem::None, 2}},
     // RAILS
     {CraftRecipeId::Rail,
      "Rail",
      {Block::Air, CraftItem::IronIngot, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      16,
      ArmorType::None,
      {},
      railBlock(RailKind::Normal, 0)},
     {CraftRecipeId::PoweredRail,
      "Powered Rail",
      {Block::Air, CraftItem::GoldIngot, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      6,
      ArmorType::None,
      {Block::Air, CraftItem::RedstoneDust, 1},
      railBlock(RailKind::Powered, 0)},
     {CraftRecipeId::DetectorRail,
      "Detector Rail",
      {Block::Air, CraftItem::IronIngot, 6},
      {redstone::pressurePlateBlock(redstone::PressurePlateVariant::Stone, 0), CraftItem::None, 1},
      CraftItem::None,
      ToolType::None,
      6,
      ArmorType::None,
      {Block::Air, CraftItem::RedstoneDust, 1},
      railBlock(RailKind::Detector, 0)},
     {CraftRecipeId::ActivatorRail,
      "Activator Rail",
      {Block::Air, CraftItem::IronIngot, 6},
      {Block::Air, CraftItem::Stick, 1},
      CraftItem::None,
      ToolType::None,
      6,
      ArmorType::None,
      {Block::Air, CraftItem::RedstoneDust, 1},
      railBlock(RailKind::Activator, 0)},
     {CraftRecipeId::Minecart,
      "Minecart",
      {Block::Air, CraftItem::IronIngot, 5},
      {},
      CraftItem::Minecart,
      ToolType::None,
      1},
     {CraftRecipeId::WaxedOxidizedCopperDoor,
      "Waxed Oxidized Copper Door",
      {Block::WaxedOxidizedCopper, CraftItem::None, 6},
      {},
      CraftItem::WaxedOxidizedCopperDoor,
      ToolType::None,
      3},
     {CraftRecipeId::BrownDyeFromCocoa, // COCOA_RECIPES
      "Brown Dye",
      {Block::Air, CraftItem::CocoaBeans, 1},
      {},
      CraftItem::BrownDye,
      ToolType::None,
      1},
     {CraftRecipeId::Cookie,
      "Cookie",
      {Block::Air, CraftItem::Wheat, 2},
      {Block::Air, CraftItem::CocoaBeans, 1},
      CraftItem::Cookie,
      ToolType::None,
      8},
     // SMITHING_TABLE
     {CraftRecipeId::SmithingTable,
      "Smithing Table",
      {Block::Air, CraftItem::IronIngot, 2},
      {Block::Air, CraftItem::WoodenPlanks, 4},
      CraftItem::None,
      ToolType::None,
      1,
      ArmorType::None,
      {},
      Block::SmithingTable},
     // NETHERITE: 4 scrap + 4 gold ingots
     {CraftRecipeId::NetheriteIngot, "Netherite Ingot",
      {Block::Air, CraftItem::NetheriteScrap, 4}, {Block::Air, CraftItem::GoldIngot, 4},
      CraftItem::NetheriteIngot, ToolType::None, 1},
     // ARMOR_STAND: 6 sticks and a smooth stone slab
     {CraftRecipeId::ArmorStand, "Armor Stand",
      {Block::Air, CraftItem::Stick, 6}, {Block::SmoothStoneSlab, CraftItem::None, 1},
      CraftItem::ArmorStand, ToolType::None, 1},
     // LEADS: 4 string and a slime ball
     {CraftRecipeId::Lead, "Lead",
      {Block::Air, CraftItem::String, 4}, {Block::Air, CraftItem::SlimeBall, 1},
      CraftItem::Lead, ToolType::None, 2},
     // ITEM_FRAME: 8 sticks around leather
     {CraftRecipeId::ItemFrame, "Item Frame",
      {Block::Air, CraftItem::Stick, 8}, {Block::Air, CraftItem::Leather, 1},
      CraftItem::ItemFrame, ToolType::None, 1},
     // LADDER: 7 sticks in an H
     {CraftRecipeId::Ladder, "Ladder", {Block::Air, CraftItem::Stick, 7}, {},
      CraftItem::None, ToolType::None, 3, ArmorType::None, {}, Block::LadderNorth}}};

#undef CONCRETE_POWDER_RECIPE
#undef TERRACOTTA_DYE_RECIPE
#undef REDSTONE_BUTTON_RECIPE
#undef REDSTONE_PLATE_RECIPE

constexpr CraftRecipe InvalidRecipe{CraftRecipeId::Count, "Unknown Recipe", {}, {},
                                    CraftItem::None,      ToolType::None,   0};

constexpr std::array<CraftItem, 13> PlankKinds{
    {// WOOD_DOORS: 5 -> 13 kinds
     CraftItem::WoodenPlanks, CraftItem::JunglePlanks, CraftItem::AcaciaPlanks,
     CraftItem::BirchPlanks, CraftItem::DarkOakPlanks, CraftItem::SprucePlanks,
     CraftItem::MangrovePlanks, CraftItem::CherryPlanks, CraftItem::PaleOakPlanks,
     CraftItem::BambooPlanks, CraftItem::CrimsonPlanks, CraftItem::WarpedPlanks,
     CraftItem::PoplarPlanks}};

// A recipe ingredient written as CraftItem::WoodenPlanks means "any planks".
bool acceptsAnyPlanks(const RecipeIngredient& ingredient) {
    return ingredient.craftItem == CraftItem::WoodenPlanks && !ingredient.exact; // WOOD_DOORS
}

bool acceptsSugarCaneItem(const RecipeIngredient& ingredient) {
    return ingredient.block == Block::SugarCane && ingredient.craftItem == CraftItem::SugarCane;
}

// The planks kinds ordered by how many the player holds, most first.
std::array<CraftItem, PlankKinds.size()> planksByStock(const Inventory& inventory) {
    std::array<CraftItem, PlankKinds.size()> kinds = PlankKinds;
    std::stable_sort(kinds.begin(), kinds.end(), [&inventory](CraftItem a, CraftItem b) {
        return inventory.count(a) > inventory.count(b);
    });
    return kinds;
}

bool consume(Inventory& inventory, const RecipeIngredient& ingredient) {
    if (ingredient.quantity <= 0)
        return true;

    if (acceptsSugarCaneItem(ingredient)) {
        int remaining = ingredient.quantity;
        remaining -= inventory.remove(CraftItem::SugarCane, remaining);
        if (remaining > 0)
            remaining -= inventory.remove(Block::SugarCane, remaining);
        return remaining == 0;
    }

    if (acceptsAnyPlanks(ingredient)) {
        int remaining = ingredient.quantity;
        for (CraftItem kind : planksByStock(inventory)) {
            remaining -= inventory.remove(kind, remaining);
            if (remaining == 0)
                break;
        }
        return remaining == 0;
    }

    if (ingredient.craftItem != CraftItem::None) {
        return inventory.remove(ingredient.craftItem, ingredient.quantity) == ingredient.quantity;
    }

    if (isLogBlock(ingredient.block) && !ingredient.exact) {
        int remaining = ingredient.quantity;
        remaining -= inventory.remove(ingredient.block, remaining);
        const Block stripped = strippedLogBlock(ingredient.block);
        if (remaining > 0 && stripped != Block::Air) {
            remaining -= inventory.remove(stripped, remaining);
        }
        return remaining == 0;
    }
    return inventory.remove(ingredient.block, ingredient.quantity) == ingredient.quantity;
}

bool matchesCell(const ItemStack& stack, RecipeIngredient ingredient) {
    if (ingredient.quantity == 0)
        return stack.empty();
    if (stack.empty())
        return false;
    if (acceptsSugarCaneItem(ingredient)) {
        return stack.craftItem == CraftItem::SugarCane ||
               (!stack.isCraftItem() && !stack.isTool() && !stack.isArmor() &&
                stack.type == Block::SugarCane);
    }
    if (acceptsAnyPlanks(ingredient))
        return isPlanksItem(stack.craftItem);
    if (isLogBlock(ingredient.block) && !ingredient.exact // PALE_OAK_WOOD
        && !stack.isCraftItem() && !stack.isTool() && !stack.isArmor()) {
        return unstrippedLogBlock(stack.type) == ingredient.block;
    }

    return ingredient.craftItem != CraftItem::None
               ? stack.craftItem == ingredient.craftItem
               : !stack.isCraftItem() && !stack.isTool() && !stack.isArmor() &&
                     stack.type == ingredient.block;
}

ItemStack makeOutput(CraftItem item, int quantity) {
    return {Block::Air, quantity, ToolType::None,
            item == CraftItem::FlintAndSteel ? 64 : (item == CraftItem::Bow ? 384 : 0),
            item}; // BOW_PICKUP_DURABILITY
}

ItemStack makeToolOutput(ToolType tool) {
    const ToolDefinition* definition = toolDefinition(tool);
    return definition == nullptr ? ItemStack{}
                                 : ItemStack{Block::Air, 1, tool, definition->maximumDurability};
}

ItemStack makeArmorOutput(ArmorType armor) {
    return !isValidArmorType(armor)
               ? ItemStack{}
               : ItemStack{Block::Air,      1,    ToolType::None, armorMaximumDurability(armor),
                           CraftItem::None, armor};
}

constexpr RecipeIngredient Planks{Block::Air, CraftItem::WoodenPlanks, 1};
constexpr RecipeIngredient Stick{Block::Air, CraftItem::Stick, 1};
constexpr RecipeIngredient Log{Block::Wood, CraftItem::None, 1};
constexpr RecipeIngredient JungleLog{Block::JungleLog, CraftItem::None, 1};
constexpr RecipeIngredient AcaciaLog{Block::AcaciaLog, CraftItem::None, 1};
constexpr RecipeIngredient BirchLog{Block::BirchLog, CraftItem::None, 1};
constexpr RecipeIngredient DarkOakLog{Block::DarkOakLog, CraftItem::None, 1};
constexpr RecipeIngredient Cobble{Block::Cobblestone, CraftItem::None, 1};
constexpr RecipeIngredient RawIronItem{Block::Air, CraftItem::IronIngot, 1};
constexpr RecipeIngredient DiamondItem{Block::Air, CraftItem::Diamond, 1};
constexpr RecipeIngredient GoldItem{Block::Air, CraftItem::GoldIngot, 1};
constexpr RecipeIngredient GoldNuggetItem{Block::Air, CraftItem::GoldNugget, 1};
constexpr RecipeIngredient CopperItem{Block::Air, CraftItem::CopperIngot, 1};
constexpr RecipeIngredient WoolItem{Block::Air, CraftItem::Wool, 1};
constexpr RecipeIngredient FlintItem{Block::Air, CraftItem::Flint, 1};
constexpr RecipeIngredient StickItem{Block::Air, CraftItem::Stick, 1}; // BOW_RECIPES
constexpr RecipeIngredient BlazeRodItem{Block::Air, CraftItem::BlazeRod,
                                        1}; // REDSTONE_BLAZE_POWDER
constexpr RecipeIngredient StringItem{Block::Air, CraftItem::String, 1};
constexpr RecipeIngredient FeatherItem{Block::Air, CraftItem::Feather, 1};
constexpr RecipeIngredient LeatherItem{Block::Air, CraftItem::Leather, 1};
constexpr RecipeIngredient SnowballItem{Block::Air, CraftItem::Snowball, 1}; // SNOWBALL_THROW
constexpr RecipeIngredient DriedKelpItem{Block::Air, CraftItem::DriedKelp, 1};
constexpr RecipeIngredient SugarCaneItem{Block::SugarCane, CraftItem::SugarCane, 1};
constexpr RecipeIngredient CopperBlockItem{Block::CopperBlock, CraftItem::None, 1};
constexpr RecipeIngredient CutCopperItem{Block::CutCopperBlock, CraftItem::None, 1};
constexpr RecipeIngredient RedSandItem{Block::RedSand, CraftItem::None, 1};
constexpr RecipeIngredient DiamondBlockItem{Block::DiamondBlock, CraftItem::None, 1};
constexpr RecipeIngredient CoalBlockItem{Block::CoalBlock, CraftItem::None, 1};
constexpr RecipeIngredient LapisBlockItem{Block::LapisBlock, CraftItem::None, 1};
constexpr RecipeIngredient RedstoneBlockItem{Block::RedstoneBlock, CraftItem::None, 1};
constexpr RecipeIngredient SlimeBallItem{Block::Air, CraftItem::SlimeBall, 1}; // SLIME_BLOCK
constexpr RecipeIngredient SlimeBlockItem{Block::SlimeBlock, CraftItem::None, 1};
constexpr RecipeIngredient DiamondMaterial{Block::Air, CraftItem::Diamond, 1};
constexpr RecipeIngredient CoalMaterial{Block::Air, CraftItem::Coal, 1};
constexpr RecipeIngredient LeatherMaterial{Block::Air, CraftItem::Leather, 1};
constexpr RecipeIngredient CopperIngotMaterial{Block::Air, CraftItem::CopperIngot, 1};
constexpr RecipeIngredient IronIngotMaterial{Block::Air, CraftItem::IronIngot, 1};
constexpr RecipeIngredient GoldIngotMaterial{Block::Air, CraftItem::GoldIngot, 1};
constexpr RecipeIngredient DiamondItemMaterial{Block::Air, CraftItem::Diamond, 1};
constexpr RecipeIngredient LapisMaterial{Block::Air, CraftItem::LapisLazuli, 1};
constexpr RecipeIngredient RedstoneMaterial{Block::Air, CraftItem::RedstoneDust, 1};
constexpr RecipeIngredient IronIngotItem{Block::Air, CraftItem::IronIngot, 1};
constexpr RecipeIngredient RawIronItemForBlock{Block::Air, CraftItem::RawIron, 1};
constexpr RecipeIngredient IronBlockItem{Block::IronBlock, CraftItem::None, 1};
constexpr RecipeIngredient RawIronBlockItem{Block::RawIronBlock, CraftItem::None, 1};
constexpr RecipeIngredient BedItem{Block::Air, CraftItem::Bed, 1};
// DYES
constexpr RecipeIngredient DyeFlowerPoppy{Block::Poppy, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerRedTulip{Block::RedTulip, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerRoseBush{Block::RoseBush, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerDandelion{Block::Dandelion, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerSunflower{Block::Sunflower, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerOrangeTulip{Block::OrangeTulip, CraftItem::None, 1};
constexpr RecipeIngredient DyeItemRed{Block::Air, CraftItem::RedDye, 1};
constexpr RecipeIngredient DyeItemYellow{Block::Air, CraftItem::YellowDye, 1};
constexpr RecipeIngredient DyeItemOrange{Block::Air, CraftItem::OrangeDye, 1};
constexpr RecipeIngredient DyeItemMagenta{Block::Air, CraftItem::MagentaDye, 1};
constexpr RecipeIngredient DyeItemLightBlue{Block::Air, CraftItem::LightBlueDye, 1};
constexpr RecipeIngredient DyeItemLime{Block::Air, CraftItem::LimeDye, 1};
constexpr RecipeIngredient DyeItemLightGray{Block::Air, CraftItem::LightGrayDye, 1};
constexpr RecipeIngredient DyeItemCyan{Block::Air, CraftItem::CyanDye, 1};
constexpr RecipeIngredient DyeItemBrown{Block::Air, CraftItem::BrownDye, 1};
constexpr RecipeIngredient CocoaBeanIngredient{Block::Air, CraftItem::CocoaBeans,
                                               1}; // COCOA_RECIPES
constexpr RecipeIngredient CookieWheatIngredient{Block::Air, CraftItem::Wheat, 1};
constexpr RecipeIngredient DyeFlowerPinkTulip{Block::PinkTulip, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerPeony{Block::Peony, CraftItem::None, 1};
constexpr RecipeIngredient DyeItemWhite{Block::Air, CraftItem::WhiteDye, 1};
constexpr RecipeIngredient DyeFlowerAllium{Block::Allium, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerLilac{Block::Lilac, CraftItem::None, 1};
constexpr RecipeIngredient DyeItemPurple{Block::Air, CraftItem::PurpleDye, 1};
constexpr RecipeIngredient DyeItemPink{Block::Air, CraftItem::PinkDye, 1};
constexpr RecipeIngredient DyeFlowerCornflower{Block::Cornflower, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerAzureBluet{Block::AzureBluet, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerOxeyeDaisy{Block::OxeyeDaisy, CraftItem::None, 1};
constexpr RecipeIngredient DyeFlowerWhiteTulip{Block::WhiteTulip, CraftItem::None, 1};
constexpr RecipeIngredient DyeItemGray{Block::Air, CraftItem::GrayDye, 1};
constexpr RecipeIngredient DyeFlowerLilyOfTheValley{Block::LilyOfTheValley, CraftItem::None, 1};
constexpr RecipeIngredient DyeItemBlue{Block::Air, CraftItem::BlueDye, 1};
constexpr RecipeIngredient DyeItemGreen{Block::Air, CraftItem::GreenDye, 1};
constexpr RecipeIngredient DyeItemBlack{Block::Air, CraftItem::BlackDye, 1};
constexpr RecipeIngredient DyeOtherInkSac{Block::Air, CraftItem::InkSac, 1};
constexpr RecipeIngredient BrickItem{Block::Air, CraftItem::Brick, 1};
constexpr RecipeIngredient GlassBlock{Block::Glass, CraftItem::None, 1};
// WOOD_DOORS
constexpr RecipeIngredient OakPlanks{Block::Air, CraftItem::WoodenPlanks, 1, true};
constexpr RecipeIngredient SpruceLogItem{Block::SpruceLog, CraftItem::None, 1};
constexpr RecipeIngredient CherryLogItem{Block::CherryLog, CraftItem::None, 1};
constexpr RecipeIngredient MangroveLogItem{Block::MangroveLog, CraftItem::None, 1}; // MANGROVE_WOOD
constexpr RecipeIngredient PaleOakLogItem{Block::PaleOakLog, CraftItem::None, 1};   // PALE_GARDEN
constexpr RecipeIngredient SprucePlanksItem{Block::Air, CraftItem::SprucePlanks, 1};
constexpr RecipeIngredient BirchPlanksItem{Block::Air, CraftItem::BirchPlanks, 1};
constexpr RecipeIngredient JunglePlanksItem{Block::Air, CraftItem::JunglePlanks, 1};
constexpr RecipeIngredient AcaciaPlanksItem{Block::Air, CraftItem::AcaciaPlanks, 1};
constexpr RecipeIngredient DarkOakPlanksItem{Block::Air, CraftItem::DarkOakPlanks, 1};
constexpr RecipeIngredient MangrovePlanksItem{Block::Air, CraftItem::MangrovePlanks, 1};
constexpr RecipeIngredient CherryPlanksItem{Block::Air, CraftItem::CherryPlanks, 1};
constexpr RecipeIngredient PaleOakPlanksItem{Block::Air, CraftItem::PaleOakPlanks, 1};
constexpr RecipeIngredient BambooPlanksItem{Block::Air, CraftItem::BambooPlanks, 1};
constexpr RecipeIngredient CrimsonPlanksItem{Block::Air, CraftItem::CrimsonPlanks, 1};
constexpr RecipeIngredient WarpedPlanksItem{Block::Air, CraftItem::WarpedPlanks, 1};
constexpr RecipeIngredient PoplarPlanksItem{Block::Air, CraftItem::PoplarPlanks, 1};

constexpr CraftPattern concretePowderPattern(CraftItem dye) {
    CraftPattern pattern{};
    pattern.width = 3;
    pattern.height = 3;
    pattern.shapeless = true;
    pattern.mirrorable = false;
    pattern.cells = {{{Block::Sand, CraftItem::None, 1},
                      {Block::Gravel, CraftItem::None, 1},
                      {Block::Sand, CraftItem::None, 1},
                      {Block::Gravel, CraftItem::None, 1},
                      {Block::Air, dye, 1},
                      {Block::Gravel, CraftItem::None, 1},
                      {Block::Sand, CraftItem::None, 1},
                      {Block::Gravel, CraftItem::None, 1},
                      {Block::Sand, CraftItem::None, 1}}};
    return pattern;
}

constexpr CraftPattern terracottaDyePattern(CraftItem dye) {
    CraftPattern pattern{};
    pattern.width = 3;
    pattern.height = 3;
    pattern.mirrorable = false;
    pattern.cells = {{{Block::Terracotta, CraftItem::None, 1},
                      {Block::Terracotta, CraftItem::None, 1},
                      {Block::Terracotta, CraftItem::None, 1},
                      {Block::Terracotta, CraftItem::None, 1},
                      {Block::Air, dye, 1},
                      {Block::Terracotta, CraftItem::None, 1},
                      {Block::Terracotta, CraftItem::None, 1},
                      {Block::Terracotta, CraftItem::None, 1},
                      {Block::Terracotta, CraftItem::None, 1}}};
    return pattern;
}

#define REDSTONE_BUTTON_PATTERN(material)                                                          \
    CraftPattern {                                                                                 \
        1, 1, false, true, {                                                                       \
            RecipeIngredient {                                                                     \
                Block::Air, CraftItem::material, 1, CraftItem::material == CraftItem::WoodenPlanks \
            }                                                                                      \
        }                                                                                          \
    }
#define REDSTONE_PLATE_PATTERN(material)                                                           \
    CraftPattern {                                                                                 \
        1, 2, false, true, {                                                                       \
            RecipeIngredient{Block::Air, CraftItem::material, 1,                                   \
                             CraftItem::material == CraftItem::WoodenPlanks},                      \
                RecipeIngredient {                                                                 \
                Block::Air, CraftItem::material, 1, CraftItem::material == CraftItem::WoodenPlanks \
            }                                                                                      \
        }                                                                                          \
    }

constexpr std::array<CraftPattern, static_cast<std::size_t>(CraftRecipeId::Count)> Patterns{
    {// Wooden Planks: one log
     {1, 1, false, true, {Log}},
     // Sticks: two planks stacked vertically
     {1, 2, false, true, {Planks, Planks}},
     // Crafting Table: 2x2 planks
     {2, 2, false, true, {Planks, Planks, Planks, Planks}},
     // Chest: ring of 8 planks
     {3, 3, false, true, {Planks, Planks, Planks, Planks, {}, Planks, Planks, Planks, Planks}},
     // Wooden Pickaxe: PPP / _S_ / _S_
     {3, 3, false, true, {Planks, Planks, Planks, {}, Stick, {}, {}, Stick, {}}},
     // Wooden Axe: PP / PS / _S
     {2, 3, false, true, {Planks, Planks, Planks, Stick, {}, Stick}},
     // Jungle Planks: one jungle log
     {1, 1, false, true, {JungleLog}},
     // Acacia Planks: one acacia log
     {1, 1, false, true, {AcaciaLog}},
     // Stone Pickaxe: CCC / _S_ / _S_
     {3, 3, false, true, {Cobble, Cobble, Cobble, {}, Stick, {}, {}, Stick, {}}},
     // Stone Axe: CC / CS / _S
     {2, 3, false, true, {Cobble, Cobble, Cobble, Stick, {}, Stick}},
     // Iron Pickaxe: RRR / _S_ / _S_
     {3, 3, false, true, {RawIronItem, RawIronItem, RawIronItem, {}, Stick, {}, {}, Stick, {}}},
     // Iron Axe: RR / RS / _S
     {2, 3, false, true, {RawIronItem, RawIronItem, RawIronItem, Stick, {}, Stick}},
     // Iron Sword: R / R / S
     {1, 3, false, true, {RawIronItem, RawIronItem, Stick}},
     // Diamond Pickaxe: DDD / _S_ / _S_
     {3, 3, false, true, {DiamondItem, DiamondItem, DiamondItem, {}, Stick, {}, {}, Stick, {}}},
     // Diamond Axe: DD / DS / _S
     {2, 3, false, true, {DiamondItem, DiamondItem, DiamondItem, Stick, {}, Stick}},
     // Diamond Sword: D / D / S
     {1, 3, false, true, {DiamondItem, DiamondItem, Stick}},

     // Iron Helmet: MMM / M_M
     {3, 2, false, true, {RawIronItem, RawIronItem, RawIronItem, RawIronItem, {}, RawIronItem}},
     // Iron Chestplate: M_M / MMM / MMM
     {3,
      3,
      false,
      true,
      {RawIronItem,
       {},
       RawIronItem,
       RawIronItem,
       RawIronItem,
       RawIronItem,
       RawIronItem,
       RawIronItem,
       RawIronItem}},
     // Iron Leggings: MMM / M_M / M_M
     {3,
      3,
      false,
      true,
      {RawIronItem,
       RawIronItem,
       RawIronItem,
       RawIronItem,
       {},
       RawIronItem,
       RawIronItem,
       {},
       RawIronItem}},
     // Iron Boots: M_M / M_M
     {3, 2, false, true, {RawIronItem, {}, RawIronItem, RawIronItem, {}, RawIronItem}},
     // Diamond Helmet: MMM / M_M
     {3, 2, false, true, {DiamondItem, DiamondItem, DiamondItem, DiamondItem, {}, DiamondItem}},
     // Diamond Chestplate: M_M / MMM / MMM
     {3,
      3,
      false,
      true,
      {DiamondItem,
       {},
       DiamondItem,
       DiamondItem,
       DiamondItem,
       DiamondItem,
       DiamondItem,
       DiamondItem,
       DiamondItem}},
     // Diamond Leggings: MMM / M_M / M_M
     {3,
      3,
      false,
      true,
      {DiamondItem,
       DiamondItem,
       DiamondItem,
       DiamondItem,
       {},
       DiamondItem,
       DiamondItem,
       {},
       DiamondItem}},
     // Diamond Boots: M_M / M_M
     {3, 2, false, true, {DiamondItem, {}, DiamondItem, DiamondItem, {}, DiamondItem}},
     // Furnace: ring of 8 cobblestone
     {3, 3, false, true, {Cobble, Cobble, Cobble, Cobble, {}, Cobble, Cobble, Cobble, Cobble}},
     // Shield: PIP / PPP / _P_
     {3, 3, false, true, {Planks, RawIronItem, Planks, Planks, Planks, Planks, {}, Planks, {}}},
     // Bed: WWW / PPP
     {3, 2, false, true, {WoolItem, WoolItem, WoolItem, Planks, Planks, Planks}},
     // Flint and Steel: iron and flint diagonally adjacent
     {2, 2, false, true, {RawIronItem, {}, {}, FlintItem}},
     // Shears: _I / I_
     {2, 2, false, true, {RawIronItem, {}, {}, RawIronItem}},
     // Wooden shovel, hoe and sword
     {1, 3, false, true, {Planks, Stick, Stick}},
     {2, 3, false, true, {Planks, Planks, {}, Stick, {}, Stick}},
     {1, 3, false, true, {Planks, Planks, Stick}},
     // Stone shovel, hoe and sword
     {1, 3, false, true, {Cobble, Stick, Stick}},
     {2, 3, false, true, {Cobble, Cobble, {}, Stick, {}, Stick}},
     {1, 3, false, true, {Cobble, Cobble, Stick}},
     // Iron shovel and hoe
     {1, 3, false, true, {RawIronItem, Stick, Stick}},
     {2, 3, false, true, {RawIronItem, RawIronItem, {}, Stick, {}, Stick}},
     // Diamond shovel and hoe
     {1, 3, false, true, {DiamondItem, Stick, Stick}},
     {2, 3, false, true, {DiamondItem, DiamondItem, {}, Stick, {}, Stick}},
     // Leather armor (recipe definitions retain the vanilla silhouette)
     {3, 2, false, true, {LeatherItem, LeatherItem, LeatherItem, LeatherItem, {}, LeatherItem}},
     {3,
      3,
      false,
      true,
      {LeatherItem,
       {},
       LeatherItem,
       LeatherItem,
       LeatherItem,
       LeatherItem,
       LeatherItem,
       LeatherItem,
       LeatherItem}},
     {3,
      3,
      false,
      true,
      {LeatherItem,
       LeatherItem,
       LeatherItem,
       LeatherItem,
       {},
       LeatherItem,
       LeatherItem,
       {},
       LeatherItem}},
     {3, 2, false, true, {LeatherItem, {}, LeatherItem, LeatherItem, {}, LeatherItem}},
     // Gold pickaxe: GGG / _S_ / _S_
     {3, 3, false, true, {GoldItem, GoldItem, GoldItem, {}, Stick, {}, {}, Stick, {}}},
     // Gold axe: GG / GS / _S
     {2, 3, false, true, {GoldItem, GoldItem, GoldItem, Stick, {}, Stick}},
     {1, 3, false, true, {GoldItem, Stick, Stick}},
     {2, 3, false, true, {GoldItem, GoldItem, {}, Stick, {}, Stick}},
     {1, 3, false, true, {GoldItem, GoldItem, Stick}},
     // Copper tools use the same patterns as other material tiers.
     {3, 3, false, true, {CopperItem, CopperItem, CopperItem, {}, Stick, {}, {}, Stick, {}}},
     {2, 3, false, true, {CopperItem, CopperItem, CopperItem, Stick, {}, Stick}},
     {1, 3, false, true, {CopperItem, Stick, Stick}},
     {2, 3, false, true, {CopperItem, CopperItem, {}, Stick, {}, Stick}},
     {1, 3, false, true, {CopperItem, CopperItem, Stick}},
     // Copper armor uses the same shaped recipes as other armor materials.
     {3, 2, false, true, {CopperItem, CopperItem, CopperItem, CopperItem, {}, CopperItem}},
     {3,
      3,
      false,
      true,
      {CopperItem,
       {},
       CopperItem,
       CopperItem,
       CopperItem,
       CopperItem,
       CopperItem,
       CopperItem,
       CopperItem}},
     {3,
      3,
      false,
      true,
      {CopperItem, CopperItem, CopperItem, CopperItem, {}, CopperItem, CopperItem, {}, CopperItem}},
     {3, 2, false, true, {CopperItem, {}, CopperItem, CopperItem, {}, CopperItem}},
     // Golden armor uses the same shaped recipes as the other armor materials.
     {3, 2, false, true, {GoldItem, GoldItem, GoldItem, GoldItem, {}, GoldItem}},
     {3,
      3,
      false,
      true,
      {GoldItem, {}, GoldItem, GoldItem, GoldItem, GoldItem, GoldItem, GoldItem, GoldItem}},
     {3,
      3,
      false,
      true,
      {GoldItem, GoldItem, GoldItem, GoldItem, {}, GoldItem, GoldItem, {}, GoldItem}},
     {3, 2, false, true, {GoldItem, {}, GoldItem, GoldItem, {}, GoldItem}},
     // Bucket: I_I / _I_
     {3, 2, false, true, {RawIronItem, {}, RawIronItem, {}, RawIronItem, {}}},
     // Birch planks: one birch log
     {1, 1, false, true, {BirchLog}},
     // Brush: leather / copper ingot / stick, top to bottom
     {1, 3, false, true, {LeatherItem, CopperItem, Stick}},
     // Snow block: 2x2 snowballs
     {2, 2, false, true, {SnowballItem, SnowballItem, SnowballItem, SnowballItem}},
     // Dried kelp block: 3x3 dried kelp
     {3,
      3,
      false,
      true,
      {DriedKelpItem, DriedKelpItem, DriedKelpItem, DriedKelpItem, DriedKelpItem, DriedKelpItem,
       DriedKelpItem, DriedKelpItem, DriedKelpItem}},
     // Dark oak planks: one dark oak log
     {1, 1, false, true, {DarkOakLog}},
     // RedDyeFromPoppy
     {1, 1, true, true, {DyeFlowerPoppy}},
     // RedDyeFromRedTulip
     {1, 1, true, true, {DyeFlowerRedTulip}},
     // RedDyeFromRoseBush
     {1, 1, true, true, {DyeFlowerRoseBush}},
     // YellowDyeFromDandelion
     {1, 1, true, true, {DyeFlowerDandelion}},
     // YellowDyeFromSunflower
     {1, 1, true, true, {DyeFlowerSunflower}},
     // OrangeDyeFromOrangeTulip
     {1, 1, true, true, {DyeFlowerOrangeTulip}},
     // OrangeDyeFromMix
     {2, 1, true, true, {DyeItemRed, DyeItemYellow}},
     // PinkDyeFromPinkTulip
     {1, 1, true, true, {DyeFlowerPinkTulip}},
     // PinkDyeFromPeony
     {1, 1, true, true, {DyeFlowerPeony}},
     // PinkDyeFromMix
     {2, 1, true, true, {DyeItemRed, DyeItemWhite}},
     // MagentaDyeFromAllium
     {1, 1, true, true, {DyeFlowerAllium}},
     // MagentaDyeFromLilac
     {1, 1, true, true, {DyeFlowerLilac}},
     // MagentaDyeFromMix
     {2, 1, true, true, {DyeItemPurple, DyeItemPink}},
     // BlueDyeFromCornflower
     {1, 1, true, true, {DyeFlowerCornflower}},
     // LightGrayDyeFromAzureBluet
     {1, 1, true, true, {DyeFlowerAzureBluet}},
     // LightGrayDyeFromOxeyeDaisy
     {1, 1, true, true, {DyeFlowerOxeyeDaisy}},
     // LightGrayDyeFromWhiteTulip
     {1, 1, true, true, {DyeFlowerWhiteTulip}},
     // LightGrayDyeFromMix
     {2, 1, true, true, {DyeItemGray, DyeItemWhite}},
     // WhiteDyeFromLilyOfTheValley
     {1, 1, true, true, {DyeFlowerLilyOfTheValley}},
     // LightBlueDyeFromMix
     {2, 1, true, true, {DyeItemBlue, DyeItemWhite}},
     // LimeDyeFromMix
     {2, 1, true, true, {DyeItemGreen, DyeItemWhite}},
     // GrayDyeFromMix
     {2, 1, true, true, {DyeItemBlack, DyeItemWhite}},
     // CyanDyeFromMix
     {2, 1, true, true, {DyeItemBlue, DyeItemGreen}},
     // PurpleDyeFromMix
     {2, 1, true, true, {DyeItemBlue, DyeItemRed}},
     // BlackDyeFromInkSac
     {1, 1, true, true, {DyeOtherInkSac}},
     // Brick block: four bricks in a 2x2 square
     {2, 2, false, true, {BrickItem, BrickItem, BrickItem, BrickItem}},
     // Flower pot: three bricks in a V shape.
     {3, 2, false, true, {BrickItem, {}, BrickItem, {}, BrickItem, {}}},
     // Oak door: two columns of oak planks, three rows high.
     {2, 3, false, true, {OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks}},
     // Oak trapdoor: two full rows of oak planks.
     {3, 2, false, true, {OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks}},
     // Copper block: nine ingots.
     {3,
      3,
      false,
      true,
      {CopperItem, CopperItem, CopperItem, CopperItem, CopperItem, CopperItem, CopperItem,
       CopperItem, CopperItem}},
     // Cut copper: four copper blocks in a 2x2 square.
     {2, 2, false, true, {CopperBlockItem, CopperBlockItem, CopperBlockItem, CopperBlockItem}},
     // Chiseled copper: one cut copper block (the slab recipe is not implemented).
     {1, 1, false, true, {CutCopperItem}},
     // Dyed beds: wool on the top row, dye in the center, planks on the bottom.
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemWhite, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemOrange, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemMagenta, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemLightBlue, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemYellow, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemLime, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemPink, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemGray, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemLightGray, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemCyan, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemPurple, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemBlue, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemBrown, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemGreen, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemRed, {}, Planks, Planks, Planks}},
     {3,
      3,
      false,
      true,
      {WoolItem, WoolItem, WoolItem, {}, DyeItemBlack, {}, Planks, Planks, Planks}},
     // Dye wool directly: one white wool plus one dye.
     {1, 2, false, true, {WoolItem, DyeItemWhite}},
     {1, 2, false, true, {WoolItem, DyeItemOrange}},
     {1, 2, false, true, {WoolItem, DyeItemMagenta}},
     {1, 2, false, true, {WoolItem, DyeItemLightBlue}},
     {1, 2, false, true, {WoolItem, DyeItemYellow}},
     {1, 2, false, true, {WoolItem, DyeItemLime}},
     {1, 2, false, true, {WoolItem, DyeItemPink}},
     {1, 2, false, true, {WoolItem, DyeItemGray}},
     {1, 2, false, true, {WoolItem, DyeItemLightGray}},
     {1, 2, false, true, {WoolItem, DyeItemCyan}},
     {1, 2, false, true, {WoolItem, DyeItemPurple}},
     {1, 2, false, true, {WoolItem, DyeItemBlue}},
     {1, 2, false, true, {WoolItem, DyeItemBrown}},
     {1, 2, false, true, {WoolItem, DyeItemGreen}},
     {1, 2, false, true, {WoolItem, DyeItemRed}},
     {1, 2, false, true, {WoolItem, DyeItemBlack}},
     {3,
      3,
      false,
      true,
      {DiamondMaterial, DiamondMaterial, DiamondMaterial, DiamondMaterial, DiamondMaterial,
       DiamondMaterial, DiamondMaterial, DiamondMaterial, DiamondMaterial}},
     {1, 1, false, true, {DiamondBlockItem}},
     {3,
      3,
      false,
      true,
      {CoalMaterial, CoalMaterial, CoalMaterial, CoalMaterial, CoalMaterial, CoalMaterial,
       CoalMaterial, CoalMaterial, CoalMaterial}},
     {1, 1, false, true, {CoalBlockItem}},
     {3,
      3,
      false,
      true,
      {IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem,
       IronIngotItem, IronIngotItem, IronIngotItem}},
     {1, 1, false, true, {IronBlockItem}},
     {3,
      3,
      false,
      true,
      {RawIronItemForBlock, RawIronItemForBlock, RawIronItemForBlock, RawIronItemForBlock,
       RawIronItemForBlock, RawIronItemForBlock, RawIronItemForBlock, RawIronItemForBlock,
       RawIronItemForBlock}},
     {1, 1, false, true, {RawIronBlockItem}},
     {3,
      3,
      false,
      true,
      {LapisMaterial, LapisMaterial, LapisMaterial, LapisMaterial, LapisMaterial, LapisMaterial,
       LapisMaterial, LapisMaterial, LapisMaterial}},
     {1, 1, false, true, {LapisBlockItem}},
     {3,
      3,
      false,
      true,
      {RedstoneMaterial, RedstoneMaterial, RedstoneMaterial, RedstoneMaterial, RedstoneMaterial,
       RedstoneMaterial, RedstoneMaterial, RedstoneMaterial, RedstoneMaterial}},
     {1, 1, false, true, {RedstoneBlockItem}},
     {3,
      2,
      false,
      true,
      {IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem}},
     {1, 3, false, true, {IronIngotItem, IronIngotItem, IronIngotItem}},
     concretePowderPattern(CraftItem::WhiteDye),
     concretePowderPattern(CraftItem::OrangeDye),
     concretePowderPattern(CraftItem::MagentaDye),
     concretePowderPattern(CraftItem::LightBlueDye),
     concretePowderPattern(CraftItem::YellowDye),
     concretePowderPattern(CraftItem::LimeDye),
     concretePowderPattern(CraftItem::PinkDye),
     concretePowderPattern(CraftItem::GrayDye),
     concretePowderPattern(CraftItem::LightGrayDye),
     concretePowderPattern(CraftItem::CyanDye),
     concretePowderPattern(CraftItem::PurpleDye),
     concretePowderPattern(CraftItem::BlueDye),
     concretePowderPattern(CraftItem::BrownDye),
     concretePowderPattern(CraftItem::GreenDye),
     concretePowderPattern(CraftItem::RedDye),
     concretePowderPattern(CraftItem::BlackDye),
     // WOOD_DOORS
     // Spruce planks: one log
     {1, 1, false, true, {SpruceLogItem}},
     // Mangrove planks: one log
     {1, 1, false, true, {MangroveLogItem}},
     // Cherry planks: one log
     {1, 1, false, true, {CherryLogItem}},
     // Pale Oak planks: one log
     {1, 1, false, true, {PaleOakLogItem}},
     // Bamboo planks (no Bamboo log in the game yet): any planks + yellow dye
     {2, 1, true, true, {Planks, DyeItemYellow}},
     // Crimson planks (no Crimson log in the game yet): any planks + magenta dye
     {2, 1, true, true, {Planks, DyeItemMagenta}},
     // Warped planks (no Warped log in the game yet): any planks + cyan dye
     {2, 1, true, true, {Planks, DyeItemCyan}},
     // Poplar planks (no Poplar log in the game yet): any planks + lime dye
     {2, 1, true, true, {Planks, DyeItemLime}},
     // Spruce door
     {2,
      3,
      false,
      true,
      {SprucePlanksItem, SprucePlanksItem, SprucePlanksItem, SprucePlanksItem, SprucePlanksItem,
       SprucePlanksItem}},
     // Birch door
     {2,
      3,
      false,
      true,
      {BirchPlanksItem, BirchPlanksItem, BirchPlanksItem, BirchPlanksItem, BirchPlanksItem,
       BirchPlanksItem}},
     // Jungle door
     {2,
      3,
      false,
      true,
      {JunglePlanksItem, JunglePlanksItem, JunglePlanksItem, JunglePlanksItem, JunglePlanksItem,
       JunglePlanksItem}},
     // Acacia door
     {2,
      3,
      false,
      true,
      {AcaciaPlanksItem, AcaciaPlanksItem, AcaciaPlanksItem, AcaciaPlanksItem, AcaciaPlanksItem,
       AcaciaPlanksItem}},
     // Dark Oak door
     {2,
      3,
      false,
      true,
      {DarkOakPlanksItem, DarkOakPlanksItem, DarkOakPlanksItem, DarkOakPlanksItem,
       DarkOakPlanksItem, DarkOakPlanksItem}},
     // Mangrove door
     {2,
      3,
      false,
      true,
      {MangrovePlanksItem, MangrovePlanksItem, MangrovePlanksItem, MangrovePlanksItem,
       MangrovePlanksItem, MangrovePlanksItem}},
     // Cherry door
     {2,
      3,
      false,
      true,
      {CherryPlanksItem, CherryPlanksItem, CherryPlanksItem, CherryPlanksItem, CherryPlanksItem,
       CherryPlanksItem}},
     // Pale Oak door
     {2,
      3,
      false,
      true,
      {PaleOakPlanksItem, PaleOakPlanksItem, PaleOakPlanksItem, PaleOakPlanksItem,
       PaleOakPlanksItem, PaleOakPlanksItem}},
     // Bamboo door
     {2,
      3,
      false,
      true,
      {BambooPlanksItem, BambooPlanksItem, BambooPlanksItem, BambooPlanksItem, BambooPlanksItem,
       BambooPlanksItem}},
     // Crimson door
     {2,
      3,
      false,
      true,
      {CrimsonPlanksItem, CrimsonPlanksItem, CrimsonPlanksItem, CrimsonPlanksItem,
       CrimsonPlanksItem, CrimsonPlanksItem}},
     // Warped door
     {2,
      3,
      false,
      true,
      {WarpedPlanksItem, WarpedPlanksItem, WarpedPlanksItem, WarpedPlanksItem, WarpedPlanksItem,
       WarpedPlanksItem}},
     // Poplar door
     {2,
      3,
      false,
      true,
      {PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem,
       PoplarPlanksItem}},
     // Spruce trapdoor
     {3,
      2,
      false,
      true,
      {SprucePlanksItem, SprucePlanksItem, SprucePlanksItem, SprucePlanksItem, SprucePlanksItem,
       SprucePlanksItem}},
     // Birch trapdoor
     {3,
      2,
      false,
      true,
      {BirchPlanksItem, BirchPlanksItem, BirchPlanksItem, BirchPlanksItem, BirchPlanksItem,
       BirchPlanksItem}},
     // Jungle trapdoor
     {3,
      2,
      false,
      true,
      {JunglePlanksItem, JunglePlanksItem, JunglePlanksItem, JunglePlanksItem, JunglePlanksItem,
       JunglePlanksItem}},
     // Acacia trapdoor
     {3,
      2,
      false,
      true,
      {AcaciaPlanksItem, AcaciaPlanksItem, AcaciaPlanksItem, AcaciaPlanksItem, AcaciaPlanksItem,
       AcaciaPlanksItem}},
     // Dark Oak trapdoor
     {3,
      2,
      false,
      true,
      {DarkOakPlanksItem, DarkOakPlanksItem, DarkOakPlanksItem, DarkOakPlanksItem,
       DarkOakPlanksItem, DarkOakPlanksItem}},
     // Mangrove trapdoor
     {3,
      2,
      false,
      true,
      {MangrovePlanksItem, MangrovePlanksItem, MangrovePlanksItem, MangrovePlanksItem,
       MangrovePlanksItem, MangrovePlanksItem}},
     // Cherry trapdoor
     {3,
      2,
      false,
      true,
      {CherryPlanksItem, CherryPlanksItem, CherryPlanksItem, CherryPlanksItem, CherryPlanksItem,
       CherryPlanksItem}},
     // Pale Oak trapdoor
     {3,
      2,
      false,
      true,
      {PaleOakPlanksItem, PaleOakPlanksItem, PaleOakPlanksItem, PaleOakPlanksItem,
       PaleOakPlanksItem, PaleOakPlanksItem}},
     // Bamboo trapdoor
     {3,
      2,
      false,
      true,
      {BambooPlanksItem, BambooPlanksItem, BambooPlanksItem, BambooPlanksItem, BambooPlanksItem,
       BambooPlanksItem}},
     // Crimson trapdoor
     {3,
      2,
      false,
      true,
      {CrimsonPlanksItem, CrimsonPlanksItem, CrimsonPlanksItem, CrimsonPlanksItem,
       CrimsonPlanksItem, CrimsonPlanksItem}},
     // Warped trapdoor
     {3,
      2,
      false,
      true,
      {WarpedPlanksItem, WarpedPlanksItem, WarpedPlanksItem, WarpedPlanksItem, WarpedPlanksItem,
       WarpedPlanksItem}},
     // Poplar trapdoor
     {3,
      2,
      false,
      true,
      {PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem, PoplarPlanksItem,
       PoplarPlanksItem}},
     // Brewing Stand: _R_ / CCC with R = blaze rod (REDSTONE_BLAZE_POWDER)
     {3, 2, false, true, {RecipeIngredient{}, BlazeRodItem, {}, Cobble, Cobble, Cobble}},
     // Glass Bottles: G_G / _G_ (the V recipe, output stack of three)
     {3, 2, false, false, {GlassBlock, {}, GlassBlock, {}, GlassBlock}},
     // METAL_DOORS
     // Iron door: two columns of ingots, three rows high
     {2,
      3,
      false,
      true,
      {IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem}},
     // Iron trapdoor: a 2x2 square of ingots
     {2, 2, false, true, {IronIngotItem, IronIngotItem, IronIngotItem, IronIngotItem}},
     // Copper door: two columns of ingots, three rows high
     {2, 3, false, true, {CopperItem, CopperItem, CopperItem, CopperItem, CopperItem, CopperItem}},
     // Copper trapdoor: a 2x2 square of ingots
     {2, 2, false, true, {CopperItem, CopperItem, CopperItem, CopperItem}},
     // One sugar cane produces one sugar.
     {1, 1, false, true, {SugarCaneItem}},
     // One gold ingot produces nine nuggets.
     {1, 1, false, true, {GoldItem}},
     // Nine nuggets combine into one gold ingot.
     {3,
      3,
      false,
      true,
      {GoldNuggetItem, GoldNuggetItem, GoldNuggetItem, GoldNuggetItem, GoldNuggetItem,
       GoldNuggetItem, GoldNuggetItem, GoldNuggetItem, GoldNuggetItem}},
     // Gold nuggets surround one melon slice.
     {3,
      3,
      false,
      true,
      {GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem,
       {Block::Air, CraftItem::MelonSlice, 1},
       GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem}},
     // SLIME_BLOCK: nine slime balls make a slime block, and back
     {3,
      3,
      false,
      true,
      {SlimeBallItem, SlimeBallItem, SlimeBallItem, SlimeBallItem, SlimeBallItem, SlimeBallItem,
       SlimeBallItem, SlimeBallItem, SlimeBallItem}},
     {1, 1, false, true, {SlimeBlockItem}},
     // GOLDEN_CARROT: gold nuggets surround one carrot.
     {3,
      3,
      false,
      true,
      {GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem,
       {Block::Air, CraftItem::Carrot, 1},
       GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem,
       GoldNuggetItem}},
     // WOOD_FENCES
     {3, 2, false, true, {OakPlanks, Stick, OakPlanks, OakPlanks, Stick, OakPlanks}},
     {3,
      2,
      false,
      true,
      {SprucePlanksItem, Stick, SprucePlanksItem, SprucePlanksItem, Stick, SprucePlanksItem}},
     {3,
      2,
      false,
      true,
      {BirchPlanksItem, Stick, BirchPlanksItem, BirchPlanksItem, Stick, BirchPlanksItem}},
     {3,
      2,
      false,
      true,
      {JunglePlanksItem, Stick, JunglePlanksItem, JunglePlanksItem, Stick, JunglePlanksItem}},
     {3,
      2,
      false,
      true,
      {AcaciaPlanksItem, Stick, AcaciaPlanksItem, AcaciaPlanksItem, Stick, AcaciaPlanksItem}},
     {3,
      2,
      false,
      true,
      {DarkOakPlanksItem, Stick, DarkOakPlanksItem, DarkOakPlanksItem, Stick, DarkOakPlanksItem}},
     {3,
      2,
      false,
      true,
      {MangrovePlanksItem, Stick, MangrovePlanksItem, MangrovePlanksItem, Stick,
       MangrovePlanksItem}},
     {3,
      2,
      false,
      true,
      {CherryPlanksItem, Stick, CherryPlanksItem, CherryPlanksItem, Stick, CherryPlanksItem}},
     {3,
      2,
      false,
      true,
      {PaleOakPlanksItem, Stick, PaleOakPlanksItem, PaleOakPlanksItem, Stick, PaleOakPlanksItem}},
     {3,
      2,
      false,
      true,
      {BambooPlanksItem, Stick, BambooPlanksItem, BambooPlanksItem, Stick, BambooPlanksItem}},
     {3,
      2,
      false,
      true,
      {CrimsonPlanksItem, Stick, CrimsonPlanksItem, CrimsonPlanksItem, Stick, CrimsonPlanksItem}},
     {3,
      2,
      false,
      true,
      {WarpedPlanksItem, Stick, WarpedPlanksItem, WarpedPlanksItem, Stick, WarpedPlanksItem}},
     {3,
      2,
      false,
      true,
      {PoplarPlanksItem, Stick, PoplarPlanksItem, PoplarPlanksItem, Stick, PoplarPlanksItem}},
     {3, 2, false, true, {Stick, OakPlanks, Stick, Stick, OakPlanks, Stick}},
     {3, 2, false, true, {Stick, SprucePlanksItem, Stick, Stick, SprucePlanksItem, Stick}},
     {3, 2, false, true, {Stick, BirchPlanksItem, Stick, Stick, BirchPlanksItem, Stick}},
     {3, 2, false, true, {Stick, JunglePlanksItem, Stick, Stick, JunglePlanksItem, Stick}},
     {3, 2, false, true, {Stick, AcaciaPlanksItem, Stick, Stick, AcaciaPlanksItem, Stick}},
     {3, 2, false, true, {Stick, DarkOakPlanksItem, Stick, Stick, DarkOakPlanksItem, Stick}},
     {3, 2, false, true, {Stick, MangrovePlanksItem, Stick, Stick, MangrovePlanksItem, Stick}},
     {3, 2, false, true, {Stick, CherryPlanksItem, Stick, Stick, CherryPlanksItem, Stick}},
     {3, 2, false, true, {Stick, PaleOakPlanksItem, Stick, Stick, PaleOakPlanksItem, Stick}},
     {3, 2, false, true, {Stick, BambooPlanksItem, Stick, Stick, BambooPlanksItem, Stick}},
     {3, 2, false, true, {Stick, CrimsonPlanksItem, Stick, Stick, CrimsonPlanksItem, Stick}},
     {3, 2, false, true, {Stick, WarpedPlanksItem, Stick, Stick, WarpedPlanksItem, Stick}},
     {3, 2, false, true, {Stick, PoplarPlanksItem, Stick, Stick, PoplarPlanksItem, Stick}},
     {3, 2, false, true,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
           RecipeIngredient{}, RecipeIngredient{Block::Stone, CraftItem::None, 1},
           RecipeIngredient{Block::Stone, CraftItem::None, 1},
           RecipeIngredient{Block::Stone, CraftItem::None, 1}}}},
     // HAY_BALE: nine wheat make a hay bale, and back
     {3,
      3,
      false,
      true,
      {RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1},
       RecipeIngredient{Block::Air, CraftItem::Wheat, 1}}},
     {1, 1, false, true, {RecipeIngredient{Block::HayBlock, CraftItem::None, 1}}},
     // Red Sandstone: four red sand blocks in a 2x2 square.
     {2, 2, false, true, {RedSandItem, RedSandItem, RedSandItem, RedSandItem}},
     {1, 2, false, true, {CoalMaterial, Stick}},
     // Horse armor: seven matching materials in an H pattern.
     {3,
      3,
      false,
      true,
      {LeatherMaterial,
       {},
       LeatherMaterial,
       LeatherMaterial,
       LeatherMaterial,
       LeatherMaterial,
       LeatherMaterial,
       {},
       LeatherMaterial}},
     {3,
      3,
      false,
      true,
      {CopperIngotMaterial,
       {},
       CopperIngotMaterial,
       CopperIngotMaterial,
       CopperIngotMaterial,
       CopperIngotMaterial,
       CopperIngotMaterial,
       {},
       CopperIngotMaterial}},
     {3,
      3,
      false,
      true,
      {IronIngotMaterial,
       {},
       IronIngotMaterial,
       IronIngotMaterial,
       IronIngotMaterial,
       IronIngotMaterial,
       IronIngotMaterial,
       {},
       IronIngotMaterial}},
     {3,
      3,
      false,
      true,
      {GoldIngotMaterial,
       {},
       GoldIngotMaterial,
       GoldIngotMaterial,
       GoldIngotMaterial,
       GoldIngotMaterial,
       GoldIngotMaterial,
       {},
       GoldIngotMaterial}},
     {3,
      3,
      false,
      true,
      {DiamondItemMaterial,
       {},
       DiamondItemMaterial,
       DiamondItemMaterial,
       DiamondItemMaterial,
       DiamondItemMaterial,
       DiamondItemMaterial,
       {},
       DiamondItemMaterial}},
     // FERMENTED_SPIDER_EYE: shapeless, three ingredients.
     {3,
      1,
      true,
      true,
      {{{Block::Air, CraftItem::SpiderEye, 1}, // SPIDER_EYE_FIX: double braces
        {Block::BrownMushroom, CraftItem::None, 1},
        {Block::Air, CraftItem::Sugar, 1}}}},
     {3, 1, false, true,
      std::array<RecipeIngredient, 9>{{{Block::Air, CraftItem::Wheat, 1},
                                       {Block::Air, CraftItem::Wheat, 1},
                                       {Block::Air, CraftItem::Wheat, 1}}}},
     terracottaDyePattern(CraftItem::OrangeDye),
     terracottaDyePattern(CraftItem::YellowDye),
     terracottaDyePattern(CraftItem::WhiteDye),
     terracottaDyePattern(CraftItem::RedDye),
     terracottaDyePattern(CraftItem::BrownDye),
     terracottaDyePattern(CraftItem::LightGrayDye),
     terracottaDyePattern(CraftItem::MagentaDye),
     terracottaDyePattern(CraftItem::LightBlueDye),
     terracottaDyePattern(CraftItem::LimeDye),
     terracottaDyePattern(CraftItem::PinkDye),
     terracottaDyePattern(CraftItem::GrayDye),
     terracottaDyePattern(CraftItem::CyanDye),
     terracottaDyePattern(CraftItem::PurpleDye),
     terracottaDyePattern(CraftItem::BlueDye),
     terracottaDyePattern(CraftItem::GreenDye),
     terracottaDyePattern(CraftItem::BlackDye),
     // BOW_RECIPES: bow = sticks on the left, string on the right (vanilla); arrow = flint / stick
     // / feather
     {3,
      3,
      false,
      true,
      {RecipeIngredient{},
       StickItem,
       StringItem,
       StickItem,
       {},
       StringItem,
       {},
       StickItem,
       StringItem}},
     {1, 3, false, true, {FlintItem, StickItem, FeatherItem}},
     // WOOD_FENCES
     {3,
      3,
      false,
      true,
      {OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks, OakPlanks, {}, Stick, {}}},
     {3,
      3,
      false,
      true,
      {SprucePlanksItem,
       SprucePlanksItem,
       SprucePlanksItem,
       SprucePlanksItem,
       SprucePlanksItem,
       SprucePlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {BirchPlanksItem,
       BirchPlanksItem,
       BirchPlanksItem,
       BirchPlanksItem,
       BirchPlanksItem,
       BirchPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {JunglePlanksItem,
       JunglePlanksItem,
       JunglePlanksItem,
       JunglePlanksItem,
       JunglePlanksItem,
       JunglePlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {AcaciaPlanksItem,
       AcaciaPlanksItem,
       AcaciaPlanksItem,
       AcaciaPlanksItem,
       AcaciaPlanksItem,
       AcaciaPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {DarkOakPlanksItem,
       DarkOakPlanksItem,
       DarkOakPlanksItem,
       DarkOakPlanksItem,
       DarkOakPlanksItem,
       DarkOakPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {MangrovePlanksItem,
       MangrovePlanksItem,
       MangrovePlanksItem,
       MangrovePlanksItem,
       MangrovePlanksItem,
       MangrovePlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {CherryPlanksItem,
       CherryPlanksItem,
       CherryPlanksItem,
       CherryPlanksItem,
       CherryPlanksItem,
       CherryPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {PaleOakPlanksItem,
       PaleOakPlanksItem,
       PaleOakPlanksItem,
       PaleOakPlanksItem,
       PaleOakPlanksItem,
       PaleOakPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {BambooPlanksItem,
       BambooPlanksItem,
       BambooPlanksItem,
       BambooPlanksItem,
       BambooPlanksItem,
       BambooPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {CrimsonPlanksItem,
       CrimsonPlanksItem,
       CrimsonPlanksItem,
       CrimsonPlanksItem,
       CrimsonPlanksItem,
       CrimsonPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {WarpedPlanksItem,
       WarpedPlanksItem,
       WarpedPlanksItem,
       WarpedPlanksItem,
       WarpedPlanksItem,
       WarpedPlanksItem,
       {},
       Stick,
       {}}},
     {3,
      3,
      false,
      true,
      {PoplarPlanksItem,
       PoplarPlanksItem,
       PoplarPlanksItem,
       PoplarPlanksItem,
       PoplarPlanksItem,
       PoplarPlanksItem,
       {},
       Stick,
       {}}},
     // GOLDEN_APPLE: gold ingots surround one apple.
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::Apple, 1},
        {Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::GoldIngot, 1},
        {Block::Air, CraftItem::GoldIngot, 1}}}},
     {2,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::Paper, 1},
        {Block::Air, CraftItem::Paper, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1}}}},
     {3,
      1,
      false,
      true,
      {{{Block::Air, CraftItem::SugarCane, 1},
        {Block::Air, CraftItem::SugarCane, 1},
        {Block::Air, CraftItem::SugarCane, 1}}}},
     // Compass (MAPS): four iron ingots around a redstone block
     {3, 3, false, true, {{{}, {Block::Air, CraftItem::IronIngot, 1}, {}, {Block::Air, CraftItem::IronIngot, 1}, {Block::RedstoneBlock, CraftItem::None, 1}, {Block::Air, CraftItem::IronIngot, 1}, {}, {Block::Air, CraftItem::IronIngot, 1}, {}}}},
     // Empty Map (MAPS): eight paper around a compass
     {3, 3, false, true, {{{Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Compass, 1}, {Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Paper, 1}, {Block::Air, CraftItem::Paper, 1}}}},
     {1, 1, false, true, {{{Block::Air, CraftItem::CopperIngot, 1}}}},
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1},
        {Block::Air, CraftItem::CopperNugget, 1}}}},
     {1, 1, false, true, {{{Block::Air, CraftItem::IronIngot, 1}}}},
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1}}}},
     {2,
      2,
      true,
      true,
      {{{Block::Air, CraftItem::Paper, 1},
        {Block::Air, CraftItem::Paper, 1},
        {Block::Air, CraftItem::Paper, 1},
        {Block::Air, CraftItem::Leather, 1}}}},
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::Book, 1},
        {Block::Air, CraftItem::Book, 1},
        {Block::Air, CraftItem::Book, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1},
        {Block::Air, CraftItem::WoodenPlanks, 1}}}},
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Torch, CraftItem::None, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1},
        {Block::Air, CraftItem::IronNugget, 1}}}},
     {1,
      2,
      false,
      true,
      {{{Block::Air, CraftItem::Stick, 1}, {Block::Cobblestone, CraftItem::None, 1}}}},
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::RedstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1},
        {Block::Air, CraftItem::GlowstoneDust, 1}}}},
     {3,
      2,
      false,
      true,
      {{{},
        {static_cast<Block>(static_cast<int>(Block::RedstoneTorchState0) + 1), CraftItem::None, 1},
        {},
        {Block::Stone, CraftItem::None, 1},
        {Block::Air, CraftItem::RedstoneDust, 1},
        {Block::Stone, CraftItem::None, 1}}}},
     {1,
      2,
      false,
      true,
      {{{Block::Air, CraftItem::RedstoneDust, 1}, {Block::Air, CraftItem::Stick, 1}}}},
     REDSTONE_BUTTON_PATTERN(WoodenPlanks),
     REDSTONE_BUTTON_PATTERN(SprucePlanks),
     REDSTONE_BUTTON_PATTERN(BirchPlanks),
     REDSTONE_BUTTON_PATTERN(JunglePlanks),
     REDSTONE_BUTTON_PATTERN(AcaciaPlanks),
     REDSTONE_BUTTON_PATTERN(DarkOakPlanks),
     REDSTONE_BUTTON_PATTERN(MangrovePlanks),
     REDSTONE_BUTTON_PATTERN(CherryPlanks),
     REDSTONE_BUTTON_PATTERN(PaleOakPlanks),
     REDSTONE_BUTTON_PATTERN(BambooPlanks),
     REDSTONE_BUTTON_PATTERN(CrimsonPlanks),
     REDSTONE_BUTTON_PATTERN(WarpedPlanks),
     {1, 1, false, true, {{{Block::Blackstone, CraftItem::None, 1}}}},
     {1, 1, false, true, {{{Block::Stone, CraftItem::None, 1}}}},
     REDSTONE_PLATE_PATTERN(WoodenPlanks),
     REDSTONE_PLATE_PATTERN(SprucePlanks),
     REDSTONE_PLATE_PATTERN(BirchPlanks),
     REDSTONE_PLATE_PATTERN(JunglePlanks),
     REDSTONE_PLATE_PATTERN(AcaciaPlanks),
     REDSTONE_PLATE_PATTERN(DarkOakPlanks),
     REDSTONE_PLATE_PATTERN(MangrovePlanks),
     REDSTONE_PLATE_PATTERN(CherryPlanks),
     REDSTONE_PLATE_PATTERN(PaleOakPlanks),
     REDSTONE_PLATE_PATTERN(BambooPlanks),
     REDSTONE_PLATE_PATTERN(CrimsonPlanks),
     REDSTONE_PLATE_PATTERN(WarpedPlanks),
     {1,
      2,
      false,
      true,
      {{{Block::Blackstone, CraftItem::None, 1}, {Block::Blackstone, CraftItem::None, 1}}}},
     {1,
      2,
      false,
      true,
      {{{Block::Stone, CraftItem::None, 1}, {Block::Stone, CraftItem::None, 1}}}},
     {1,
      2,
      false,
      true,
      {{{Block::Air, CraftItem::GoldIngot, 1}, {Block::Air, CraftItem::GoldIngot, 1}}}},
     {1,
      2,
      false,
      true,
      {{{Block::Air, CraftItem::IronIngot, 1}, {Block::Air, CraftItem::IronIngot, 1}}}}
     // SPEARS: head in the top-right corner, sticks in the middle and bottom-left
     ,
     {3, 3, false, true, {{{}, {}, Planks, {}, Stick, {}, Stick, {}, {}}}},
     {3, 3, false, true, {{{}, {}, Cobble, {}, Stick, {}, Stick, {}, {}}}},
     {3, 3, false, true, {{{}, {}, CopperItem, {}, Stick, {}, Stick, {}, {}}}},
     {3, 3, false, true, {{{}, {}, IronIngotItem, {}, Stick, {}, Stick, {}, {}}}},
     {3, 3, false, true, {{{}, {}, GoldItem, {}, Stick, {}, Stick, {}, {}}}},
     {3, 3, false, true, {{{}, {}, DiamondItem, {}, Stick, {}, Stick, {}, {}}}}
     // HOPPER_BLOCK: I.I / ICI / .I.
     ,
     {3,
      3,
      false,
      true,
      {{{Block::Air, CraftItem::IronIngot, 1},
        {},
        {Block::Air, CraftItem::IronIngot, 1},
        {Block::Air, CraftItem::IronIngot, 1},
        {Block::Air, CraftItem::Chest, 1},
        {Block::Air, CraftItem::IronIngot, 1},
        {},
        {Block::Air, CraftItem::IronIngot, 1},
        {}}}},
     // REDSTONE_PISTON_RECIPES
     {3, 3, true, true,
      std::array<RecipeIngredient, 9>{{// REDSTONE_PISTON_RECIPE_FULL
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1}}}},
     {2, 1, true, true,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{Block::Air, CraftItem::SlimeBall, 1},
           RecipeIngredient{redstone::pistonBlock(1, false, false), CraftItem::None, 1}}}},
     // REDSTONE_NOTE_DAYLIGHT_ITEMS: PPP / PRP / PPP   and   GGG / RRR / PPP
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1}}}},
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Glass, CraftItem::None, 1},
                                       RecipeIngredient{Block::Glass, CraftItem::None, 1},
                                       RecipeIngredient{Block::Glass, CraftItem::None, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1},
                                       RecipeIngredient{Block::Air, CraftItem::WoodenPlanks, 1}}}},
     // REDSTONE_OBSERVER_TARGET_ITEMS (v2): CCC / RRR / CCC   and   _R_ / RHR / _R_
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1}}}},
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{{},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::HayBlock, CraftItem::None, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       {}}}},
     // PRISMARINE: 2x2 shards; 3x3 shards; shards around black dye; crystals cross with shard
     // corners.
     {2, 2, false, true,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1}}}},
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1}}}},
     {3, 3, false, false,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::BlackDye, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1}}}},
     {3, 3, false, false,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineCrystals, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineCrystals, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineCrystals, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineCrystals, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineCrystals, 1},
           RecipeIngredient{Block::Air, CraftItem::PrismarineShard, 1}}}},
     // REDSTONE_DISPENSER_RECIPES
     {3, 3, true, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Air, CraftItem::Bow, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1}}}},
     {3, 3, true, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Cobblestone, CraftItem::None, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1}}}},
     // REDSTONE_COMPARATOR: T_T / _Q_ / SSS.
     {3, 3, false, false,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true),
                            CraftItem::None, 1},
           {},
           RecipeIngredient{redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true),
                            CraftItem::None, 1},
           {},
           RecipeIngredient{Block::Air, CraftItem::Quartz, 1},
           {},
           RecipeIngredient{Block::Stone, CraftItem::None, 1},
           RecipeIngredient{Block::Stone, CraftItem::None, 1},
           RecipeIngredient{Block::Stone, CraftItem::None, 1}}}},
     // RAILS: iron/gold rails use two side columns; the last row center holds redstone when needed.
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::Stick, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}}}},
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::Stick, 1},
                                       RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1}}}},
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{
          {RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
           {},
           RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
           RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
           RecipeIngredient{redstone::pressurePlateBlock(redstone::PressurePlateVariant::Stone, 0),
                            CraftItem::None, 1},
           RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
           RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
           RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
           RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}}}},
     {3, 3, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::Stick, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::RedstoneDust, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}}}},
     {3, 2, false, true,
      std::array<RecipeIngredient, 9>{{RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
                                       {},
                                       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}}}},
     {3,
      2,
      false,
      true,
      {RecipeIngredient{Block::WaxedOxidizedCopper, CraftItem::None, 1},
       RecipeIngredient{Block::WaxedOxidizedCopper, CraftItem::None, 1},
       RecipeIngredient{Block::WaxedOxidizedCopper, CraftItem::None, 1},
       RecipeIngredient{Block::WaxedOxidizedCopper, CraftItem::None, 1},
       RecipeIngredient{Block::WaxedOxidizedCopper, CraftItem::None, 1},
       RecipeIngredient{Block::WaxedOxidizedCopper, CraftItem::None, 1}}},
     // BrownDyeFromCocoa (COCOA_RECIPES)
     {1, 1, true, true, {CocoaBeanIngredient}},
     // Cookie: wheat, cocoa beans, wheat in a row
     {3, 1, false, true, {CookieWheatIngredient, CocoaBeanIngredient, CookieWheatIngredient}},
     // Smithing Table: 2 iron ingots over 4 planks
     {2,
      3,
      false,
      true,
      {RecipeIngredient{Block::Air, CraftItem::IronIngot, 1},
       RecipeIngredient{Block::Air, CraftItem::IronIngot, 1}, Planks, Planks, Planks, Planks}},
     // Netherite Ingot (NETHERITE)
     {3, 3, true, true,
      {RecipeIngredient{Block::Air, CraftItem::NetheriteScrap, 1}, RecipeIngredient{Block::Air, CraftItem::NetheriteScrap, 1}, RecipeIngredient{Block::Air, CraftItem::NetheriteScrap, 1}, RecipeIngredient{Block::Air, CraftItem::NetheriteScrap, 1}, RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1}, RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1}, RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1}, RecipeIngredient{Block::Air, CraftItem::GoldIngot, 1}}},
     // Armor Stand (ARMOR_STAND)
     {3, 3, false, true,
      {RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::SmoothStoneSlab, CraftItem::None, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}}},
     // Lead (LEADS)
     {3, 3, true, true,
      {RecipeIngredient{Block::Air, CraftItem::String, 1}, RecipeIngredient{Block::Air, CraftItem::String, 1}, RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::String, 1}, RecipeIngredient{Block::Air, CraftItem::SlimeBall, 1}, RecipeIngredient{}, RecipeIngredient{}, RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::String, 1}}},
     // Item Frame (ITEM_FRAME)
     {3, 3, false, true,
      {RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Leather, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}}},
     // Ladder (LADDER)
     {3, 3, false, true,
      {RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}, RecipeIngredient{}, RecipeIngredient{Block::Air, CraftItem::Stick, 1}}}}};

#undef REDSTONE_BUTTON_PATTERN
#undef REDSTONE_PLATE_PATTERN

constexpr CraftPattern InvalidPattern{};

bool matchesShaped(const std::array<ItemStack, 9>& grid, int gridSize,
                   const CraftPattern& pattern) {
    if (pattern.width > gridSize || pattern.height > gridSize)
        return false;

    for (int mirror = 0; mirror < (pattern.mirrorable ? 2 : 1); ++mirror) {
        for (int offsetY = 0; offsetY <= gridSize - pattern.height; ++offsetY) {
            for (int offsetX = 0; offsetX <= gridSize - pattern.width; ++offsetX) {
                bool matches = true;
                for (int y = 0; y < gridSize && matches; ++y) {
                    for (int x = 0; x < gridSize; ++x) {
                        RecipeIngredient expected{};
                        const int px = x - offsetX;
                        const int py = y - offsetY;
                        if (px >= 0 && px < pattern.width && py >= 0 && py < pattern.height) {
                            const int column = mirror ? pattern.width - 1 - px : px;
                            expected =
                                pattern
                                    .cells[static_cast<std::size_t>(py * pattern.width + column)];
                        }
                        if (!matchesCell(grid[static_cast<std::size_t>(y * gridSize + x)],
                                         expected)) {
                            matches = false;
                            break;
                        }
                    }
                }
                if (matches)
                    return true;
            }
        }
    }
    return false;
}

bool matchesShapeless(const std::array<ItemStack, 9>& grid, int gridSize,
                      const CraftPattern& pattern) {
    std::array<bool, 9> used{};
    int ingredientCount = 0;

    for (int i = 0; i < pattern.width * pattern.height; ++i) {
        const RecipeIngredient& ingredient = pattern.cells[static_cast<std::size_t>(i)];
        if (ingredient.quantity <= 0)
            continue;
        ++ingredientCount;
        bool found = false;

        for (int cell = 0; cell < gridSize * gridSize && !found; ++cell) {
            const std::size_t index = static_cast<std::size_t>(cell);
            if (used[index] || !matchesCell(grid[index], ingredient))
                continue;
            used[index] = true;
            found = true;
        }
        if (!found)
            return false;
    }

    for (int cell = 0; cell < gridSize * gridSize; ++cell) {
        if (!used[static_cast<std::size_t>(cell)] && !grid[static_cast<std::size_t>(cell)].empty())
            return false;
    }
    return ingredientCount > 0;
}

// SHAPED_BLOCKS: the crafting recipes of every slab, stairs and wall (ids after Count). They are
// built once from ShapedFamilies, so a new material needs no recipe of its own.
struct ShapedRecipeTable {
    std::vector<CraftRecipe> recipes;
    std::vector<CraftPattern> patterns;
    std::vector<std::string> names;
};

const ShapedRecipeTable& shapedRecipeTable() {
    static const ShapedRecipeTable table = [] {
        ShapedRecipeTable result;
        // Planks item of every wood type (the numbers of ShapedFamily::woodType).
        constexpr std::array<CraftItem, 13> planksOf{
            {CraftItem::WoodenPlanks, CraftItem::SprucePlanks, CraftItem::BirchPlanks,
             CraftItem::JunglePlanks, CraftItem::AcaciaPlanks, CraftItem::DarkOakPlanks,
             CraftItem::MangrovePlanks, CraftItem::CherryPlanks, CraftItem::PaleOakPlanks,
             CraftItem::BambooPlanks, CraftItem::CrimsonPlanks, CraftItem::WarpedPlanks,
             CraftItem::PoplarPlanks}};
        result.names.reserve(static_cast<std::size_t>(ShapedFamilyCount) * 3);
        const auto add = [&](const std::string& name, const RecipeIngredient& unit, int quantity,
                             int width, int height, const std::array<int, 9>& cells, Block output,
                             int outputQuantity) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            CraftRecipe recipe{static_cast<CraftRecipeId>(id),
                               "",
                               unit,
                               {},
                               CraftItem::None,
                               ToolType::None,
                               outputQuantity,
                               ArmorType::None,
                               {},
                               output};
            recipe.first.quantity = quantity;
            result.recipes.push_back(recipe);
            CraftPattern pattern;
            pattern.width = width;
            pattern.height = height;
            pattern.shapeless = false;
            pattern.mirrorable = true;
            for (std::size_t cell = 0; cell < 9; ++cell) {
                if (cells[cell] != 0)
                    pattern.cells[cell] = unit;
            }
            result.patterns.push_back(pattern);
        };
        for (int family = 0; family < ShapedFamilyCount; ++family) {
            const ShapedFamily& entry = ShapedFamilies[family];
            RecipeIngredient unit{entry.source, CraftItem::None, 1};
            if (entry.woodType >= 0) {
                const std::size_t type = static_cast<std::size_t>(entry.woodType);
                unit = RecipeIngredient{Block::Air, planksOf[type], 1, type == 0};
            }
            const std::string name = entry.name;
            // slab: three in a row -> 6; stairs: a staircase of 6 -> 4; wall: 2 rows of 3 -> 6
            add(name + " Slab", unit, 3, 3, 1, {1, 1, 1, 0, 0, 0, 0, 0, 0},
                shapedSlabBlock(family, ShapedBottom), 6);
            if (entry.stairs) {
                add(name + " Stairs", unit, 6, 3, 3, {1, 0, 0, 1, 1, 0, 1, 1, 1},
                    shapedStairsBlock(family, 0, ShapedBottom), 4);
            }
            if (entry.wall) {
                add(name + " Wall", unit, 6, 3, 2, {1, 1, 1, 1, 1, 1, 0, 0, 0},
                    shapedWallBlock(family), 6);
            }
        }
        // VANILLA_RECIPES: crafting recipes of Minecraft for blocks the game already has.
        const auto familyOf = [](Block source) { // the family of a material (to get its slab)
            for (int index = 0; index < ShapedFamilyCount; ++index) {
                if (ShapedFamilies[index].woodType < 0 && ShapedFamilies[index].source == source)
                    return index;
            }
            return 0;
        };
        const auto slabOf = [&](Block source) {
            return shapedSlabBlock(familyOf(source), ShapedBottom);
        };
        const auto blockIngredient = [](Block block) {
            return RecipeIngredient{block, CraftItem::None, 1};
        };
        const auto itemIngredient = [](CraftItem craftItem) {
            return RecipeIngredient{Block::Air, craftItem, 1};
        };
        // cells: 0 = empty, 1..3 = the ingredient with that number (row by row, width x height).
        const auto addExtra = [&](const char* name,
                                  const std::vector<RecipeIngredient>& ingredients, int width,
                                  int height, const std::array<int, 9>& cells, Block output,
                                  int outputQuantity, bool shapeless = false) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            CraftRecipe recipe{static_cast<CraftRecipeId>(id),
                               "",
                               {},
                               {},
                               CraftItem::None,
                               ToolType::None,
                               outputQuantity,
                               ArmorType::None,
                               {},
                               output};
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
        const std::array<int, 9> square{{1, 1, 1, 1, 0, 0, 0, 0, 0}};  // 2 x 2
        const std::array<int, 9> twoHigh{{1, 1, 0, 0, 0, 0, 0, 0, 0}}; // 1 x 2
        addExtra("Stone Bricks", {blockIngredient(Block::Stone)}, 2, 2, square, Block::StoneBricks,
                 4);
        addExtra("Block of Quartz", {itemIngredient(CraftItem::Quartz)}, 2, 2, square,
                 Block::QuartzBlock, 1);
        addExtra("TNT", {itemIngredient(CraftItem::Gunpowder), blockIngredient(Block::Sand)}, 3, 3,
                 {{1, 2, 1, 2, 1, 2, 1, 2, 1}}, Block::Tnt, 1);
        // OVERWORLD_BLOCKS: vanilla recipes for the requested blocks.
        const RecipeIngredient plank = itemIngredient(CraftItem::WoodenPlanks);
        const RecipeIngredient iron = itemIngredient(CraftItem::IronIngot);
        addExtra("Blast Furnace",
                 {blockIngredient(Block::SmoothStone), blockIngredient(Block::Furnace), iron}, 3, 3,
                 {{1, 1, 1, 3, 2, 3, 3, 3, 3}}, Block::BlastFurnace, 1);
        addExtra("Smoker", {blockIngredient(Block::Wood), blockIngredient(Block::Furnace)}, 3, 3,
                 {{1, 1, 1, 1, 2, 1, 1, 1, 1}}, Block::Smoker, 1);
        addExtra("Fletching Table", {itemIngredient(CraftItem::Flint), plank}, 2, 3,
                 {{1, 1, 2, 2, 2, 2, 0, 0, 0}}, Block::FletchingTable, 1);
        addExtra("Grindstone",
                 {itemIngredient(CraftItem::Stick), blockIngredient(slabOf(Block::Stone)), plank},
                 3, 3, {{1, 2, 1, 3, 0, 3, 0, 0, 0}}, Block::Grindstone, 1);
        addExtra("Anvil", {blockIngredient(Block::IronBlock), iron}, 3, 3,
                 {{1, 1, 1, 0, 2, 0, 2, 2, 2}}, Block::AnvilState0, 1);
        // BANNER: six wool of one colour over a stick.
        {
            static constexpr const char* bannerNames[16] = {
                "White Banner",      "Orange Banner", "Magenta Banner", "Light Blue Banner",
                "Yellow Banner",     "Lime Banner",   "Pink Banner",    "Gray Banner",
                "Light Gray Banner", "Cyan Banner",   "Purple Banner",  "Blue Banner",
                "Brown Banner",      "Green Banner",  "Red Banner",     "Black Banner"};
            for (int color = 0; color < 16; ++color) {
                const RecipeIngredient wool =
                    color == 0 ? itemIngredient(CraftItem::Wool)
                               : blockIngredient(static_cast<Block>(
                                     static_cast<int>(Block::WhiteWool) + color));
                addExtra(bannerNames[color], {wool, itemIngredient(CraftItem::Stick)}, 3, 3,
                         {{1, 1, 1, 1, 1, 1, 0, 2, 0}}, bannerBlock(color), 1);
            }
        }
        // BELL: not craftable in Minecraft; a recipe so the block can be tried.
        addExtra("Bell", {itemIngredient(CraftItem::Stick), itemIngredient(CraftItem::GoldIngot)},
                 3, 3, {{1, 1, 1, 2, 2, 2, 2, 0, 2}}, Block::BellState0, 1);
        addExtra("Loom", {itemIngredient(CraftItem::String), plank}, 2, 2,
                 {{1, 1, 2, 2, 0, 0, 0, 0, 0}}, Block::Loom, 1);
        addExtra(
            "Lectern",
            {blockIngredient(Block::Bookshelf), blockIngredient(shapedSlabBlock(0, ShapedBottom))},
            3, 3, {{0, 2, 0, 0, 1, 0, 2, 2, 2}}, Block::Lectern, 1);
        addExtra("Enchanting Table",
                 {itemIngredient(CraftItem::Book), itemIngredient(CraftItem::Diamond),
                  blockIngredient(Block::Obsidian)},
                 3, 3, {{0, 1, 0, 2, 0, 2, 3, 3, 3}}, Block::EnchantingTable, 1);
        addExtra("Cauldron", {iron}, 3, 3, {{1, 0, 1, 1, 0, 1, 1, 1, 1}}, Block::Cauldron, 1);
        addExtra("Jack o' Lantern",
                 {blockIngredient(Block::Torch), blockIngredient(Block::CarvedPumpkin)}, 2, 1,
                 {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, Block::JackOLantern, 1, true);
        addExtra("Smooth Stone Slab", {blockIngredient(Block::SmoothStone)}, 3, 1,
                 {{1, 1, 1, 0, 0, 0, 0, 0, 0}}, Block::SmoothStoneSlab, 6);
        const CraftItem woolItems[] = {
            CraftItem::WhiteWool,     CraftItem::OrangeWool, CraftItem::MagentaWool,
            CraftItem::LightBlueWool, CraftItem::YellowWool, CraftItem::LimeWool,
            CraftItem::PinkWool,      CraftItem::GrayWool,   CraftItem::LightGrayWool,
            CraftItem::CyanWool,      CraftItem::PurpleWool, CraftItem::BlueWool,
            CraftItem::BrownWool,     CraftItem::GreenWool,  CraftItem::RedWool,
            CraftItem::BlackWool};
        for (int color = 0; color < 16; ++color) {
            const std::string name = "Wool Block " + std::to_string(color);
            addExtra(name.c_str(), {itemIngredient(woolItems[color])}, 2, 2, square,
                     static_cast<Block>(static_cast<int>(Block::WhiteWool) + color), 1);
        }
        addExtra("Polished Granite", {blockIngredient(Block::Granite)}, 2, 2, square,
                 Block::PolishedGranite, 4);
        addExtra("Polished Diorite", {blockIngredient(Block::Diorite)}, 2, 2, square,
                 Block::PolishedDiorite, 4);
        addExtra("Polished Andesite", {blockIngredient(Block::Andesite)}, 2, 2, square,
                 Block::PolishedAndesite, 4);
        addExtra("Andesite", {blockIngredient(Block::Diorite), blockIngredient(Block::Cobblestone)},
                 2, 1, {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, Block::Andesite, 2, true);
        addExtra("Chiseled Stone Bricks", {blockIngredient(slabOf(Block::StoneBricks))}, 1, 2,
                 twoHigh, Block::ChiseledStoneBricks, 1);
        addExtra("Sandstone", {blockIngredient(Block::Sand)}, 2, 2, square, Block::Sandstone, 1);
        addExtra("Cut Sandstone", {blockIngredient(Block::Sandstone)}, 2, 2, square,
                 Block::CutSandstone, 4);
        addExtra("Cut Red Sandstone", {blockIngredient(Block::RedSandstone)}, 2, 2, square,
                 Block::CutRedSandstone, 4);
        addExtra("Chiseled Sandstone", {blockIngredient(slabOf(Block::Sandstone))}, 1, 2, twoHigh,
                 Block::ChiseledSandstone, 1);
        addExtra("Chiseled Red Sandstone", {blockIngredient(slabOf(Block::RedSandstone))}, 1, 2,
                 twoHigh, Block::ChiseledRedSandstone, 1);
        addExtra("Polished Deepslate", {blockIngredient(Block::CobbledDeepslate)}, 2, 2, square,
                 Block::PolishedDeepslate, 4);
        addExtra("Deepslate Bricks", {blockIngredient(Block::PolishedDeepslate)}, 2, 2, square,
                 Block::DeepslateBricks, 4);
        addExtra("Deepslate Tiles", {blockIngredient(Block::DeepslateBricks)}, 2, 2, square,
                 Block::DeepslateTiles, 4);
        addExtra("Chiseled Deepslate", {blockIngredient(slabOf(Block::CobbledDeepslate))}, 1, 2,
                 twoHigh, Block::ChiseledDeepslate, 1);
        addExtra("Polished Tuff", {blockIngredient(Block::Tuff)}, 2, 2, square, Block::PolishedTuff,
                 4);
        addExtra("Tuff Bricks", {blockIngredient(Block::PolishedTuff)}, 2, 2, square,
                 Block::TuffBricks, 4);
        addExtra("Chiseled Tuff", {blockIngredient(slabOf(Block::Tuff))}, 1, 2, twoHigh,
                 Block::ChiseledTuff, 1);
        addExtra("Chiseled Tuff Bricks", {blockIngredient(slabOf(Block::TuffBricks))}, 1, 2,
                 twoHigh, Block::ChiseledTuffBricks, 1);
        addExtra("Copper Grate", {blockIngredient(Block::CopperBlock)}, 3, 3,
                 {{0, 1, 0, 1, 0, 1, 0, 1, 0}}, Block::CopperGrate, 4);
        addExtra("Clay Block", {itemIngredient(CraftItem::ClayBall)}, 2, 2, square, Block::Clay, 1);
        addExtra("Melon Block", {itemIngredient(CraftItem::MelonSlice)}, 3, 3,
                 {{1, 1, 1, 1, 1, 1, 1, 1, 1}}, Block::Melon, 1);
        // PALE_OAK_WOOD: 4 logs -> 3 wood (only logs), 4 stripped logs -> 3 stripped wood (only
        // stripped logs); wood (or stripped wood) -> 4 planks, like the log. `exact` keeps a
        // stripped log from counting as a log.
        const auto addPaleWood = [&](const char* name, Block ingredient, bool exact, Block output,
                                     int width, int height, int outputQuantity,
                                     CraftItem outputItem) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            const int total = width * height;
            RecipeIngredient unit{ingredient, CraftItem::None, 1, exact};
            CraftRecipe recipe{static_cast<CraftRecipeId>(id),
                               "",
                               unit,
                               {},
                               outputItem,
                               ToolType::None,
                               outputQuantity,
                               ArmorType::None,
                               {},
                               output};
            recipe.first.quantity = total;
            result.recipes.push_back(recipe);
            CraftPattern pattern;
            pattern.width = width;
            pattern.height = height;
            pattern.shapeless = false;
            pattern.mirrorable = true;
            for (int cell = 0; cell < total; ++cell)
                pattern.cells[static_cast<std::size_t>(cell)] = unit;
            result.patterns.push_back(pattern);
        };
        addPaleWood("Pale Oak Wood", Block::PaleOakLog, true, Block::PaleOakWood, 2, 2, 3,
                    CraftItem::None);
        addPaleWood("Stripped Pale Oak Wood", Block::StrippedPaleOakLog, true,
                    Block::StrippedPaleOakWood, 2, 2, 3, CraftItem::None);
        addPaleWood("Pale Oak Planks (from wood)", Block::PaleOakWood, false, Block::Air, 1, 1, 4,
                    CraftItem::PaleOakPlanks);
        for (int family = 0; family < ShapedFamilyCount; ++family) {
            const int woodType = ShapedFamilies[family].woodType;
            if (woodType < 0)
                continue;
            const std::string recipeName =
                woodType == 0
                    ? "Composter"
                    : "Composter (" + std::string(ShapedFamilies[family].name) + " Slabs)";
            addExtra(recipeName.c_str(), {blockIngredient(shapedSlabBlock(family, ShapedBottom))},
                     3, 3, {{1, 1, 1, 1, 0, 1, 1, 1, 1}}, Block::Composter, 1);
        }
        for (int family = 0; family < ShapedFamilyCount; ++family) {
            const int woodType = ShapedFamilies[family].woodType;
            if (woodType < 0)
                continue;
            RecipeIngredient planks = itemIngredient(planksOf[static_cast<std::size_t>(woodType)]);
            planks.exact = true;
            const std::string recipeName =
                woodType == 0 ? "Barrel"
                              : "Barrel (" + std::string(ShapedFamilies[family].name) + ")";
            addExtra(recipeName.c_str(),
                     {planks, blockIngredient(shapedSlabBlock(family, ShapedBottom))}, 3, 3,
                     {{1, 2, 1, 1, 0, 1, 1, 2, 1}}, Block::Barrel, 1);
        }
        // TRIPWIRE_RECIPES: iron / stick / planks in a column -> 2 hooks; chest + hook -> trapped
        // chest
        const Block tripwireHookItem = redstone::tripwireHookBlock(0, false, false);
        addExtra("Tripwire Hook", {iron, itemIngredient(CraftItem::Stick), plank}, 1, 3,
                 {{1, 2, 3, 0, 0, 0, 0, 0, 0}}, tripwireHookItem, 2);
        addExtra("Trapped Chest",
                 {itemIngredient(CraftItem::Chest), blockIngredient(tripwireHookItem)}, 2, 1,
                 {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, Block::TrappedChest, 1, true);
        // COPPER_BULB: copper block / (stick, redstone, stick) / stick -> 4 bulbs of the same
        // stage. Sticks stand in for blaze rods (like the brewing stand's temporary recipe).
        {
            static const char* const bulbNames[4] = {"Copper Bulb", "Exposed Copper Bulb",
                                                     "Weathered Copper Bulb",
                                                     "Oxidized Copper Bulb"};
            for (int stage = 0; stage < 4; ++stage) {
                addExtra(bulbNames[stage],
                         {blockIngredient(
                              static_cast<Block>(static_cast<int>(Block::CopperBlock) + stage)),
                          itemIngredient(CraftItem::RedstoneDust),
                          itemIngredient(CraftItem::BlazeRod)}, // REDSTONE_BLAZE_POWDER
                         3, 3, {{0, 1, 0, 3, 2, 3, 0, 3, 0}},
                         redstone::copperBulbBlock(stage, false, false), 4);
            }
        }
        // HONEY_BOTTLE: addExtra only makes blocks, so this one makes items. Same rules.
        const auto addExtraItem = [&](const char* name,
                                      const std::vector<RecipeIngredient>& ingredients, int width,
                                      int height, const std::array<int, 9>& cells, CraftItem output,
                                      int outputQuantity, bool shapeless = false) {
            const std::size_t id = Recipes.size() + result.recipes.size();
            result.names.push_back(name);
            CraftRecipe recipe{static_cast<CraftRecipeId>(id),
                               "",
                               {},
                               {},
                               output,
                               ToolType::None,
                               outputQuantity,
                               ArmorType::None,
                               {},
                               Block::Air};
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
        addExtra("Honey Block", {itemIngredient(CraftItem::HoneyBottle)}, 2, 2,
                 {{1, 1, 1, 1, 0, 0, 0, 0, 0}}, Block::HoneyBlock, 1);
        addExtraItem(
            "Honey Bottle",
            {blockIngredient(Block::HoneyBlock), itemIngredient(CraftItem::EmptyGlassBottle)}, 5, 1,
            {{1, 2, 2, 2, 2, 0, 0, 0, 0}}, CraftItem::HoneyBottle, 4, true);
        addExtraItem("Blaze Powder", {itemIngredient(CraftItem::BlazeRod)}, 1,
                     1, // REDSTONE_BLAZE_POWDER
                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::BlazePowder, 2, true);
        addExtraItem("Minecart with Chest", // CHEST_MINECART
                     {itemIngredient(CraftItem::Minecart), itemIngredient(CraftItem::Chest)}, 2, 1,
                     {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::ChestMinecart, 1, true);
        for (const BoatType& type : BoatTypes) { // BOAT: five planks of one wood
            RecipeIngredient planks = itemIngredient(type.planks);
            planks.exact = true; // oak must not accept every kind of planks
            addExtraItem(type.boatName, {planks}, 3, 2, {{1, 0, 1, 1, 1, 1, 0, 0, 0}}, type.boat, 1,
                         false);
            if (type.chestBoat == CraftItem::None)
                continue;
            addExtraItem(type.chestBoatName,
                         {itemIngredient(CraftItem::Chest), itemIngredient(type.boat)}, 1, 2,
                         {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, type.chestBoat, 1, true);
        }
        // BANNER_PATTERN_ITEMS: paper and one thing. The other items' ingredients do not exist
        // here, or Minecraft gives them only as trades and loot.
        addExtraItem("Flower Banner Pattern",
                     {itemIngredient(CraftItem::Paper), blockIngredient(Block::OxeyeDaisy)}, 2, 1,
                     {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, bannerPatternItem(2), 1, true);
        addExtraItem("Field Masoned Banner Pattern",
                     {itemIngredient(CraftItem::Paper), blockIngredient(Block::BrickBlock)}, 2, 1,
                     {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, bannerPatternItem(8), 1, true);
        addExtraItem("Bordure Indented Banner Pattern",
                     {itemIngredient(CraftItem::Paper), blockIngredient(Block::Vine)}, 2, 1,
                     {{1, 2, 0, 0, 0, 0, 0, 0, 0}}, bannerPatternItem(9), 1, true);
        addExtraItem("Sugar from Honey", {itemIngredient(CraftItem::HoneyBottle)}, 1, 1,
                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::Sugar, 3, true);
        addExtraItem("Melon Seeds", {itemIngredient(CraftItem::MelonSlice)}, 1, 1, // MELON_STEMS
                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::MelonSeeds, 1, true);
        addExtraItem("Pumpkin Seeds", {blockIngredient(Block::Pumpkin)}, 1, 1,
                     {{1, 0, 0, 0, 0, 0, 0, 0, 0}}, CraftItem::PumpkinSeeds, 4, true);
        // CRAFTER: addExtra handles three kinds of ingredient; the crafter needs four (iron, a
        // crafting table, redstone, a dropper), so this is the same helper with the fourth slot of
        // the recipe.
        const auto addExtraFour =
            [&](const char* name, const std::vector<RecipeIngredient>& ingredients, int width,
                int height, const std::array<int, 9>& cells, Block output, int outputQuantity) {
                const std::size_t id = Recipes.size() + result.recipes.size();
                result.names.push_back(name);
                CraftRecipe recipe{static_cast<CraftRecipeId>(id),
                                   "",
                                   {},
                                   {},
                                   CraftItem::None,
                                   ToolType::None,
                                   outputQuantity,
                                   ArmorType::None,
                                   {},
                                   output};
                RecipeIngredient* slots[4] = {&recipe.first, &recipe.second, &recipe.third,
                                              &recipe.fourth};
                CraftPattern pattern;
                pattern.width = width;
                pattern.height = height;
                pattern.shapeless = false;
                pattern.mirrorable = true;
                for (std::size_t kind = 0; kind < ingredients.size() && kind < 4; ++kind) {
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
        addExtraFour("Crafter",
                     {iron, itemIngredient(CraftItem::CraftingTable),
                      itemIngredient(CraftItem::RedstoneDust),
                      blockIngredient(redstone::dispenserBlock(true, 0, false))},
                     3, 3, {{1, 1, 1, 1, 2, 1, 3, 4, 3}}, redstone::crafterBlock(0, false), 1);
        // MISSING_RECIPES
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
        for (std::size_t index = 0; index < result.recipes.size(); ++index) {
            result.recipes[index].displayName = result.names[index].c_str();
        }
        return result;
    }();
    return table;
}

} // namespace

const CraftRecipe& craftRecipeDefinition(CraftRecipeId id) {
    const std::size_t index = static_cast<std::size_t>(id);
    if (index < Recipes.size())
        return Recipes[index];
    const ShapedRecipeTable& shaped = shapedRecipeTable(); // SHAPED_BLOCKS
    const std::size_t extra = index - Recipes.size();
    return extra < shaped.recipes.size() ? shaped.recipes[extra] : InvalidRecipe;
}

const CraftPattern& craftRecipePattern(CraftRecipeId id) {
    const std::size_t index = static_cast<std::size_t>(id);
    if (index < Patterns.size())
        return Patterns[index];
    const ShapedRecipeTable& shaped = shapedRecipeTable(); // SHAPED_BLOCKS
    const std::size_t extra = index - Patterns.size();
    return extra < shaped.patterns.size() ? shaped.patterns[extra] : InvalidPattern;
}

bool craftRecipeFitsGrid(CraftRecipeId id, int gridSize) {
    if (gridSize != 2 && gridSize != 3)
        return false;
    if (static_cast<std::size_t>(id) >= craftRecipeCount())
        return false; // SHAPED_BLOCKS
    const CraftPattern& pattern = craftRecipePattern(id);
    if (pattern.shapeless)
        return pattern.width * pattern.height <= gridSize * gridSize;
    return pattern.width <= gridSize && pattern.height <= gridSize;
}

bool craftingPatternMatches(const std::array<ItemStack, 9>& grid, int gridSize,
                            const CraftPattern& pattern) {
    if (gridSize != 2 && gridSize != 3)
        return false;
    return pattern.shapeless ? matchesShapeless(grid, gridSize, pattern)
                             : matchesShaped(grid, gridSize, pattern);
}

std::size_t craftRecipeCount() {
    return Recipes.size() + shapedRecipeTable().recipes.size(); // SHAPED_BLOCKS
}

int availableIngredientCount(const Inventory& inventory, const RecipeIngredient& ingredient) {
    if (ingredient.quantity <= 0)
        return 0;
    if (acceptsSugarCaneItem(ingredient)) {
        return inventory.count(CraftItem::SugarCane) + inventory.count(Block::SugarCane);
    }
    if (acceptsAnyPlanks(ingredient)) {
        int total = 0;
        for (CraftItem kind : PlankKinds)
            total += inventory.count(kind);
        return total;
    }
    if (isLogBlock(ingredient.block) && !ingredient.exact) {
        const Block stripped = strippedLogBlock(ingredient.block);
        return inventory.count(ingredient.block) +
               (stripped != Block::Air ? inventory.count(stripped) : 0);
    }
    return ingredient.craftItem != CraftItem::None ? inventory.count(ingredient.craftItem)
                                                   : inventory.count(ingredient.block);
}

bool canCraftRecipe(const Inventory& inventory, CraftRecipeId id) {
    const std::size_t index = static_cast<std::size_t>(id);
    if (index >= craftRecipeCount())
        return false; // SHAPED_BLOCKS

    const CraftRecipe& recipe = craftRecipeDefinition(id);
    if (availableIngredientCount(inventory, recipe.first) < recipe.first.quantity ||
        availableIngredientCount(inventory, recipe.second) < recipe.second.quantity ||
        availableIngredientCount(inventory, recipe.third) < recipe.third.quantity ||
        availableIngredientCount(inventory, recipe.fourth) <
            recipe.fourth.quantity) { // REDSTONE_PISTON_RECIPE_FULL
        return false;
    }

    Inventory candidate = inventory;
    if (!consume(candidate, recipe.first) || !consume(candidate, recipe.second) ||
        !consume(candidate, recipe.third) ||
        !consume(candidate, recipe.fourth)) { // REDSTONE_PISTON_RECIPE_FULL
        return false;
    }

    if (recipe.outputTool != ToolType::None)
        return candidate.addTool(recipe.outputTool);
    if (recipe.outputArmor != ArmorType::None)
        return candidate.addArmor(recipe.outputArmor);
    if (recipe.outputBlock != Block::Air) { // SNOWBALL_THROW
        return candidate.add(recipe.outputBlock, recipe.outputQuantity) == 0;
    }
    return candidate.add(recipe.outputItem, recipe.outputQuantity) == 0;
}

bool craftRecipe(Inventory& inventory, CraftRecipeId id) {
    const std::size_t index = static_cast<std::size_t>(id);
    if (index >= craftRecipeCount())
        return false; // SHAPED_BLOCKS

    const CraftRecipe& recipe = craftRecipeDefinition(id);
    Inventory candidate = inventory;
    if (!consume(candidate, recipe.first) || !consume(candidate, recipe.second) ||
        !consume(candidate, recipe.third) ||
        !consume(candidate, recipe.fourth)) { // REDSTONE_PISTON_RECIPE_FULL
        return false;
    }

    if (recipe.outputTool != ToolType::None) {
        if (!candidate.addTool(recipe.outputTool))
            return false;
    } else if (recipe.outputArmor != ArmorType::None) {
        if (!candidate.addArmor(recipe.outputArmor))
            return false;
    } else if (recipe.outputBlock != Block::Air) { // SNOWBALL_THROW
        if (candidate.add(recipe.outputBlock, recipe.outputQuantity) != 0)
            return false;
    } else if (candidate.add(recipe.outputItem, recipe.outputQuantity) != 0) {
        return false;
    }

    inventory = candidate;
    return true;
}

bool craftingGridMatchesRecipe(const std::array<ItemStack, 9>& grid, int gridSize,
                               CraftRecipeId id) {
    if (static_cast<std::size_t>(id) >= craftRecipeCount())
        return false; // SHAPED_BLOCKS
    return craftingPatternMatches(grid, gridSize, craftRecipePattern(id));
}

bool prepareCraftingRecipe(Inventory& inventory, std::array<ItemStack, 9>& grid, CraftRecipeId id,
                           int gridSize) {
    if (!craftRecipeFitsGrid(id, gridSize))
        return false;
    const CraftPattern& pattern = craftRecipePattern(id);

    Inventory candidateInventory = inventory;
    std::array<ItemStack, 9> candidateGrid = grid;
    if (!returnCraftingGrid(candidateInventory, candidateGrid))
        return false;

    std::size_t nextShapeless = 0;
    for (int row = 0; row < pattern.height; ++row) {
        for (int column = 0; column < pattern.width; ++column) {
            const RecipeIngredient& ingredient =
                pattern.cells[static_cast<std::size_t>(row * pattern.width + column)];
            if (ingredient.quantity == 0)
                continue;

            // "Any planks" puts the kind the player holds most of into the grid.
            CraftItem placed = ingredient.craftItem;
            if (acceptsAnyPlanks(ingredient)) {
                placed = planksByStock(candidateInventory)[0];
                if (candidateInventory.count(placed) < ingredient.quantity)
                    return false;
            }
            if (!consume(candidateInventory, ingredient))
                return false;

            const std::size_t index = pattern.shapeless
                                          ? nextShapeless++
                                          : static_cast<std::size_t>(row * gridSize + column);
            candidateGrid[index] = placed != CraftItem::None
                                       ? makeOutput(placed, ingredient.quantity)
                                       : ItemStack{ingredient.block, ingredient.quantity};
        }
    }

    inventory = candidateInventory;
    grid = candidateGrid;
    return true;
}

ItemStack craftingGridResult(const std::array<ItemStack, 9>& grid, int gridSize) {
    if (gridSize != 2 && gridSize != 3)
        return {};

    for (std::size_t index = 0; index < craftRecipeCount(); ++index) {
        const CraftRecipeId id = static_cast<CraftRecipeId>(index);
        if (!craftingGridMatchesRecipe(grid, gridSize, id))
            continue;

        const CraftRecipe& recipe = craftRecipeDefinition(id);
        if (recipe.outputTool != ToolType::None)
            return makeToolOutput(recipe.outputTool);
        if (recipe.outputArmor != ArmorType::None)
            return makeArmorOutput(recipe.outputArmor);
        if (recipe.outputBlock != Block::Air) { // SNOWBALL_THROW
            return ItemStack{recipe.outputBlock, recipe.outputQuantity};
        }
        return makeOutput(recipe.outputItem, recipe.outputQuantity);
    }

    return {};
}

bool craftFromGrid(Inventory& inventory, std::array<ItemStack, 9>& grid, int gridSize) {
    const ItemStack output = craftingGridResult(grid, gridSize);
    if (output.empty())
        return false;

    Inventory candidateInventory = inventory;
    std::array<ItemStack, 9> candidateGrid = grid;

    int remainder = 0;
    if (output.isTool()) {
        remainder = candidateInventory.addTool(output.tool) ? 0 : 1;
    } else if (output.isArmor()) {
        remainder = candidateInventory.addArmor(output.armor) ? 0 : 1;
    } else if (output.isCraftItem()) {
        remainder = candidateInventory.add(output.craftItem, output.count);
    } else {
        remainder = candidateInventory.add(output.type, output.count);
    }

    if (remainder != 0)
        return false;

    for (int y = 0; y < gridSize; ++y) {
        for (int x = 0; x < gridSize; ++x) {
            ItemStack& input = candidateGrid[static_cast<std::size_t>(y * gridSize + x)];
            if (input.empty())
                continue;
            --input.count;
            if (input.count <= 0)
                input = {};
        }
    }

    inventory = candidateInventory;
    grid = candidateGrid;
    return true;
}

bool craftToCarried(std::array<ItemStack, 9>& grid, int gridSize, ItemStack& carried) {
    const ItemStack output = craftingGridResult(grid, gridSize);
    if (output.empty())
        return false;

    if (carried.empty()) {
        carried = output;
    } else if (!output.isTool() && !output.isArmor() && stacksMerge(carried, output) &&
               carried.count + output.count <= Inventory::MaximumStackSize) {
        carried.count += output.count;
    } else {
        return false;
    }

    for (int index = 0; index < gridSize * gridSize; ++index) {
        ItemStack& input = grid[static_cast<std::size_t>(index)];
        if (input.empty())
            continue;
        if (--input.count <= 0)
            input = {};
    }

    return true;
}

bool returnCraftingGrid(Inventory& inventory, std::array<ItemStack, 9>& grid) {
    Inventory candidate = inventory;

    for (const ItemStack& item : grid) {
        if (item.empty())
            continue;

        int remainder = 0;
        if (item.isCraftItem()) {
            remainder = candidate.add(item.craftItem, item.count);
        } else if (item.isTool()) {
            remainder = candidate.addTool(item.tool, item.durability) ? 0 : 1;
        } else if (item.isArmor()) {
            remainder = candidate.addArmor(item.armor) ? 0 : 1;
        } else {
            remainder = candidate.add(item.type, item.count);
        }

        if (remainder != 0)
            return false;
    }

    inventory = candidate;
    grid = {};
    return true;
}
