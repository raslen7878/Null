
#include "Tools.hpp"
#include "Chunk.hpp"
#include "entities/core/Entity.hpp"

#include <algorithm>
#include <array>
#include <cmath>
#include <limits>

namespace {

constexpr std::array<ToolDefinition, 43> Definitions{
    {{ToolType::WoodenPickaxe, "Wooden Pickaxe", 59, 2.0f, BlockCategory::Stone, 0},
     {ToolType::WoodenAxe, "Wooden Axe", 59, 2.0f, BlockCategory::Wood, 0},
     {ToolType::StonePickaxe, "Stone Pickaxe", 131, 4.0f, BlockCategory::Stone, 1},
     {ToolType::StoneAxe, "Stone Axe", 131, 4.0f, BlockCategory::Wood, 1},
     {ToolType::IronPickaxe, "Iron Pickaxe", 250, 6.0f, BlockCategory::Stone, 2},
     {ToolType::IronAxe, "Iron Axe", 250, 6.0f, BlockCategory::Wood, 2},
     {ToolType::IronSword, "Iron Sword", 250, 1.0f, BlockCategory::Weapon, 2},
     {ToolType::DiamondPickaxe, "Diamond Pickaxe", 1561, 8.0f, BlockCategory::Stone, 3},
     {ToolType::DiamondAxe, "Diamond Axe", 1561, 8.0f, BlockCategory::Wood, 3},
     {ToolType::DiamondSword, "Diamond Sword", 1561, 1.0f, BlockCategory::Weapon, 3},
     {ToolType::Shears, "Shears", 238, 15.0f, BlockCategory::Leaves, 0},
     {ToolType::GoldPickaxe, "Golden Pickaxe", 32, 12.0f, BlockCategory::Stone, 0},
     {ToolType::GoldAxe, "Golden Axe", 32, 12.0f, BlockCategory::Wood, 0},
     {ToolType::GoldShovel, "Golden Shovel", 32, 12.0f, BlockCategory::Soil, 0},
     {ToolType::GoldHoe, "Golden Hoe", 32, 12.0f, BlockCategory::Leaves, 0},
     {ToolType::GoldSword, "Golden Sword", 32, 1.0f, BlockCategory::Weapon, 0},
     {ToolType::WoodenShovel, "Wooden Shovel", 59, 2.0f, BlockCategory::Soil, 0},
     {ToolType::WoodenHoe, "Wooden Hoe", 59, 2.0f, BlockCategory::Leaves, 0},
     {ToolType::WoodenSword, "Wooden Sword", 59, 1.0f, BlockCategory::Weapon, 0},
     {ToolType::IronShovel, "Iron Shovel", 250, 6.0f, BlockCategory::Soil, 2},
     {ToolType::StoneHoe, "Stone Hoe", 131, 2.0f, BlockCategory::Leaves, 1},
     {ToolType::StoneSword, "Stone Sword", 131, 1.0f, BlockCategory::Weapon, 1},
     {ToolType::StoneShovel, "Stone Shovel", 131, 4.0f, BlockCategory::Soil, 1},
     {ToolType::IronHoe, "Iron Hoe", 250, 6.0f, BlockCategory::Leaves, 2},
     {ToolType::DiamondShovel, "Diamond Shovel", 1561, 8.0f, BlockCategory::Soil, 3},
     {ToolType::DiamondHoe, "Diamond Hoe", 1561, 8.0f, BlockCategory::Leaves, 3},
     {ToolType::CopperPickaxe, "Copper Pickaxe", 190, 6.0f, BlockCategory::Stone, 1},
     {ToolType::CopperAxe, "Copper Axe", 190, 6.0f, BlockCategory::Wood, 1},
     {ToolType::CopperShovel, "Copper Shovel", 190, 6.0f, BlockCategory::Soil, 1},
     {ToolType::CopperHoe, "Copper Hoe", 190, 6.0f, BlockCategory::Leaves, 1},
     {ToolType::CopperSword, "Copper Sword", 190, 1.0f, BlockCategory::Weapon, 1},
     {ToolType::NetheritePickaxe, "Netherite Pickaxe", 2031, 9.0f, BlockCategory::Stone, 4},
     {ToolType::NetheriteAxe, "Netherite Axe", 2031, 9.0f, BlockCategory::Wood, 4},
     {ToolType::NetheriteShovel, "Netherite Shovel", 2031, 9.0f, BlockCategory::Soil, 4},
     {ToolType::NetheriteHoe, "Netherite Hoe", 2031, 9.0f, BlockCategory::Leaves, 4},
     {ToolType::NetheriteSword, "Netherite Sword", 2031, 1.0f, BlockCategory::Weapon, 4},
     {ToolType::Brush, "Brush", 64, 1.0f, BlockCategory::Weapon, 0},
     // SPEARS: name, durability, mining speed (unused), category, level
     {ToolType::WoodenSpear, "Wooden Spear", 59, 1.0f, BlockCategory::Weapon, 0},
     {ToolType::StoneSpear, "Stone Spear", 131, 1.0f, BlockCategory::Weapon, 1},
     {ToolType::CopperSpear, "Copper Spear", 190, 1.0f, BlockCategory::Weapon, 1},
     {ToolType::IronSpear, "Iron Spear", 250, 1.0f, BlockCategory::Weapon, 2},
     {ToolType::GoldSpear, "Golden Spear", 32, 1.0f, BlockCategory::Weapon, 0},
     {ToolType::DiamondSpear, "Diamond Spear", 1561, 1.0f, BlockCategory::Weapon, 3}}};

}

const ToolDefinition* toolDefinition(ToolType type) {
    for (const ToolDefinition& definition : Definitions) {
        if (definition.type == type) {
            return &definition;
        }
    }

    return nullptr;
}

const char* toolDisplayName(ToolType type) {
    const ToolDefinition* definition = toolDefinition(type);
    return definition != nullptr ? definition->displayName : "Unknown Tool";
}

BlockCategory blockCategory(Block block) {
    if (isAnvilBlock(block))
        return BlockCategory::Stone; // ANVIL
    if (block == Block::Obsidian || block == Block::QuartzBlock)
        return BlockCategory::Stone;
    if (block == Block::CryingObsidian)
        return BlockCategory::Stone;
    if (block >= Block::Prismarine && block <= Block::SeaLantern)
        return BlockCategory::Stone; // PRISMARINE
    block = unlitFurnaceBlock(block);
    if (block == Block::BlastFurnace || block == Block::Smoker || block == Block::Grindstone ||
        isCauldron(block) || block == Block::Lantern)
        return BlockCategory::Stone;
    if (block == Block::FletchingTable || block == Block::Loom || block == Block::Lectern ||
        block == Block::Bookshelf || block == Block::Pumpkin || block == Block::CarvedPumpkin ||
        block == Block::JackOLantern || (block >= Block::WhiteWool && block <= Block::BlackWool))
        return BlockCategory::Wood;
    if (block == Block::SmoothStone || block == Block::SmoothStoneSlab)
        return BlockCategory::Stone;
    if (isAnySapling(block))
        return BlockCategory::Leaves;
    if (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3)
        return BlockCategory::Soil;
    if (isComposterBlock(block))
        return BlockCategory::Wood; // COMPOSTER
    // REDSTONE_POLISH: observer = pickaxe, note block / daylight sensor = axe, target = by hand
    if (redstone::isObserver(block) || redstone::isComparator(block))
        return BlockCategory::Stone;
    if (redstone::isNoteBlock(block) || redstone::isDaylightSensor(block))
        return BlockCategory::Wood;
    // LUSH_CAVES
    if (block == Block::MossBlock || block == Block::MossCarpet || block == Block::AzaleaLeaves ||
        block == Block::FloweringAzaleaLeaves) {
        return BlockCategory::Leaves;
    }
    if (block == Block::RootedDirt)
        return BlockCategory::Soil;
    block = shapedBaseBlock(block); // SHAPED_BLOCKS: a slab is as hard as its material
    if (block == Block::Stone || block == Block::StoneBricks ||
        block == Block::ChiseledStoneBricks || block == Block::Deepslate ||
        block == Block::Granite || block == Block::PolishedGranite || block == Block::Diorite ||
        block == Block::PolishedDiorite || block == Block::Andesite ||
        block == Block::PolishedAndesite || block == Block::Tuff ||
        (block >= Block::ChiseledTuff && block <= Block::ChiseledTuffBricks) ||
        block == Block::Calcite || block == Block::SmoothBasalt || block == Block::AmethystBlock ||
        block == Block::Prismarine || block == Block::PrismarineBricks ||
        block == Block::DarkPrismarine || block == Block::SeaLantern ||
        block == Block::Cobblestone || block == Block::CoalOre || block == Block::IronOre ||
        block == Block::DeepslateCoalOre || block == Block::DeepslateIronOre ||
        block == Block::DiamondOre || block == Block::DeepslateDiamondOre ||
        block == Block::CopperOre || block == Block::DeepslateCopperOre ||
        block == Block::GoldOre || block == Block::DeepslateGoldOre || block == Block::LapisOre ||
        block == Block::DeepslateLapisOre || block == Block::RedstoneOre ||
        block == Block::DeepslateRedstoneOre || block == Block::RedstoneBlock ||
        block == Block::LapisBlock || block == Block::BrickBlock || block == Block::DiamondBlock ||
        block == Block::CoalBlock || block == Block::IronBlock || block == Block::RawIronBlock ||
        block == Block::RawCopperBlock || block == Block::BlueIce || block == Block::PackedIce ||
        block == Block::IronBars || block == Block::IronChain || isMetalDoorBlock(block) ||
        isMetalTrapdoorBlock(block) // METAL_DOORS
        || block == Block::FlowerPot || isCopperBlock(block) || isBellBlock(block) || block == Block::Stonecutter ||
        block == Block::Furnace || block == Block::LitFurnace ||
        block == Block::Ice
        // BIOME_EXPANSION_V9_BLOCKS
        || block == Block::MossyCobblestone || block == Block::Sandstone ||
        block == Block::ChiseledSandstone || block == Block::CutSandstone ||
        block == Block::SmoothSandstone || block == Block::RedSandstone ||
        block == Block::ChiseledRedSandstone || block == Block::CutRedSandstone ||
        (block >= Block::CobbledDeepslate && block <= Block::CrackedDeepslateTiles) ||
        isTerracottaBlock(block) || isConcreteBlock(block) ||
        block == Block::DripstoneBlock // DRIPSTONE
        || (block >= Block::TubeCoralBlock && block <= Block::HornCoralBlock) ||
        (block >= Block::DeadTubeCoralBlock && block <= Block::DeadHornCoralBlock)) { // SEA_FLOOR
        return BlockCategory::Stone;
    }

    if (block == Block::CreakingHeart || block == Block::CreakingHeartDormant ||
        block == Block::CreakingHeartAwake) { // CREAKING_HEART: an axe
        return BlockCategory::Wood;
    }

    if (isLogBlock(block) || block == Block::Chest || block == Block::TrappedChest ||
        block == Block::TrappedChestOpen // TRAPPED_CHEST
        || isBarrelBlock(block) || block == Block::MangroveRoots || (block == Block::BirchPlanks || block == Block::OakPlanks) ||
        block == Block::DarkOakPlanks || isExtraPlanksBlock(block) // WOOD_DOORS
        || isOakDoorBlock(block) || isOakTrapdoorBlock(block) || isFenceBlock(block) ||
        isFenceGateBlock(block) || isSignBlock(block) || isBannerBlock(block)) { // WOOD_FENCES / WOOD_SIGNS
        return BlockCategory::Wood;
    }

    if (block == Block::Grass || block == Block::Dirt || isFarmlandBlock(block) ||
        block == Block::Sand || block == Block::Gravel || block == Block::Snow ||
        block == Block::PowderSnow || block == Block::Podzol ||
        block == Block::Mycelium // MUSHROOM_FIELDS
        || block == Block::CoarseDirt || block == Block::RedSand || block == Block::DirtPath ||
        block == Block::Clay || block == Block::MudBlock ||
        isConcretePowderBlock(block)) { // SEA_FLOOR
        return BlockCategory::Soil;
    }

    if (block == Block::Leaves || block == Block::JungleLeaves || block == Block::AcaciaLeaves ||
        block == Block::SpruceLeaves || block == Block::BirchLeaves ||
        block == Block::CherryLeaves || block == Block::MangroveLeaves ||
        block == Block::MuddyMangroveRoots || block == Block::PaleOakLeaves ||
        block == Block::PaleMossBlock // PALE_GARDEN
        || block == Block::PaleMossCarpet) {
        return BlockCategory::Leaves;
    }

    return BlockCategory::Other;
}

float blockHardness(Block block) {
    if (isAnvilBlock(block))
        return 5.0f; // ANVIL
    if (block == Block::QuartzBlock)
        return 0.8f;
    if (block == Block::SeaLantern)
        return 0.3f; // PRISMARINE
    if (block == Block::Obsidian)
        return 50.0f;
    if (block == Block::MagmaBlock)
        return 0.5f;
    if (block == Block::CryingObsidian)
        return 50.0f;
    if (isTntBlock(block))
        return 0.0f;
    // LUSH_CAVES (plants such as vines and azaleas are already 0 through isPlantBlock)
    if (block == Block::MossBlock || block == Block::MossCarpet || block == Block::BigDripleaf ||
        block == Block::BigDripleafTilted)
        return 0.1f;
    if (block == Block::AzaleaLeaves || block == Block::FloweringAzaleaLeaves)
        return 0.2f;
    if (block == Block::RootedDirt)
        return 0.5f;
    // REDSTONE_POLISH: these must come before the plant check (the daylight sensor is a plant
    // block)
    if (redstone::isObserver(block))
        return 3.5f;
    if (redstone::isComparator(block))
        return 0.8f;
    if (redstone::isNoteBlock(block))
        return 0.8f;
    if (redstone::isDaylightSensor(block))
        return 0.2f;
    if (redstone::isTargetBlock(block))
        return 0.5f;
    block = shapedBaseBlock(block); // SHAPED_BLOCKS
    if (block == Block::Air || isPlantBlock(block) || block == Block::SnowLayer)
        return 0.0f;
    if (isLogBlock(block))
        return 2.0f;
    if (block == Block::CreakingHeart || block == Block::CreakingHeartDormant ||
        block == Block::CreakingHeartAwake)
        return 5.0f;                                              // CREAKING_HEART
    if (isMetalDoorBlock(block) || isMetalTrapdoorBlock(block)) { // METAL_DOORS
        const int type = isMetalDoorBlock(block) ? woodDoorType(block) : woodTrapdoorType(block);
        return type == FirstMetalDoorType ? 5.0f : 3.0f; // iron 5, copper 3
    }
    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block))
        return 3.0f;
    if (isFenceBlock(block) || isFenceGateBlock(block))
        return 2.0f; // WOOD_FENCES
    if (isSignBlock(block) || isBannerBlock(block))
        return 1.0f; // WOOD_SIGNS
    if (isExtraPlanksBlock(block))
        return 2.0f; // WOOD_DOORS
    if (isCopperBlock(block))
        return 3.0f;
    if (isBellBlock(block))
        return 5.0f; // BELL
    if (block == Block::Stonecutter)
        return 3.5f;
    switch (block) {
    case Block::Bedrock:
        return -1.0f;
    case Block::Dirt:
    case Block::CoarseDirt:
    case Block::Mycelium: // MUSHROOM_FIELDS
    case Block::Podzol:
    case Block::Farmland:
    case Block::MoistFarmland:
    case Block::Sand:
    case Block::RedSand:
        return 0.5f;
    case Block::Grass:
    case Block::Clay: // SEA_FLOOR
    case Block::MudBlock:
    case Block::SnowyGrass:
        return 0.6f;
    case Block::PowderSnow:
        return 0.25f;
    case Block::PaleMossBlock: // PALE_GARDEN
    case Block::PaleMossCarpet:
        return 0.1f;
    case Block::MangroveRoots: // MANGROVE_WOOD
    case Block::MuddyMangroveRoots:
        return 0.7f;
    case Block::PaleOakLeaves: // PALE_GARDEN
    case Block::MangroveLeaves:
    case Block::Leaves:
    case Block::JungleLeaves:
    case Block::AcaciaLeaves:
    case Block::SpruceLeaves:
    case Block::BirchLeaves:
    case Block::CherryLeaves:
    case Block::Snow:
        return 0.2f;
    case Block::Wood:
    case Block::JungleLog:
    case Block::AcaciaLog:
    case Block::SpruceLog:
    case Block::BirchLog:
    case Block::LyingOakLogX:
    case Block::LyingOakLogZ:
    case Block::LyingBirchLogX:
    case Block::LyingBirchLogZ:
    case Block::CherryLog:
    case Block::OakPlanks: // OAK_PLANKS
    case Block::BirchPlanks:
        return 2.0f;
    case Block::Stone:
    case Block::StoneBricks:
    case Block::ChiseledStoneBricks:
    case Block::Granite:
    case Block::PolishedGranite:
    case Block::PolishedAndesite:
    case Block::PolishedDiorite:
    case Block::Diorite:
    case Block::Andesite:
    case Block::Tuff:
    case Block::ChiseledTuff:
    case Block::PolishedTuff:
    case Block::TuffBricks:
    case Block::ChiseledTuffBricks:
    case Block::Calcite:
    case Block::SmoothBasalt:
    case Block::AmethystBlock:
    case Block::Prismarine:
    case Block::PrismarineBricks:
    case Block::DarkPrismarine:
    case Block::DripstoneBlock: // DRIPSTONE
    case Block::TubeCoralBlock: // SEA_FLOOR
    case Block::BrainCoralBlock:
    case Block::BubbleCoralBlock:
    case Block::FireCoralBlock:
    case Block::HornCoralBlock:
    case Block::DeadTubeCoralBlock:
    case Block::DeadBrainCoralBlock:
    case Block::DeadBubbleCoralBlock:
    case Block::DeadFireCoralBlock:
    case Block::DeadHornCoralBlock:
    case Block::Furnace:
    case Block::LitFurnace:
    case Block::BlastFurnace:
    case Block::LitBlastFurnace:
    case Block::Smoker:
    case Block::LitSmoker:
        return 1.5f;
    case Block::Deepslate:
    case Block::CobbledDeepslate:
    case Block::ChiseledDeepslate:
    case Block::PolishedDeepslate:
    case Block::DeepslateBricks:
    case Block::CrackedDeepslateBricks:
    case Block::DeepslateTiles:
    case Block::CrackedDeepslateTiles:
    case Block::CoalOre:
    case Block::IronOre:
    case Block::DeepslateCoalOre:
    case Block::DeepslateIronOre:
    case Block::CopperOre:
    case Block::GoldOre:
    case Block::DeepslateCopperOre:
    case Block::DeepslateGoldOre:
    case Block::DiamondOre:
    case Block::DeepslateDiamondOre:
    case Block::LapisOre:
    case Block::DeepslateLapisOre:
    case Block::LapisBlock:
    case Block::RedstoneOre:
    case Block::DeepslateRedstoneOre:
        return 3.0f;
    case Block::Melon:
        return 1.0f;
    case Block::Cobblestone:
    case Block::MossyCobblestone:
        return 2.0f;
    case Block::BrickBlock:
        return 2.0f;
    case Block::DiamondBlock:
    case Block::CoalBlock:
    case Block::RedstoneBlock:
    case Block::IronBlock:
    case Block::RawIronBlock:
    case Block::RawCopperBlock:
        return 5.0f;
    case Block::IronBars:
    case Block::IronChain:
        return 2.0f;
    case Block::Gravel:
        return 0.6f;
    case Block::SlimeBlock:
        return 0.0f; // SLIME_FEEL: breaks at once
    case Block::OchreFroglight:
    case Block::PearlescentFroglight:
    case Block::VerdantFroglight:
    case Block::Glass:
        return 0.3f;
    case Block::HayBlock:
        return 0.5f; // HAY_BALE
    case Block::Ice:
        return 0.5f;
    case Block::PackedIce:
        return 0.5f;
    case Block::BlueIce:
        return 2.8f;
    case Block::WhiteConcrete:
    case Block::OrangeConcrete:
    case Block::MagentaConcrete:
    case Block::LightBlueConcrete:
    case Block::YellowConcrete:
    case Block::LimeConcrete:
    case Block::PinkConcrete:
    case Block::GrayConcrete:
    case Block::LightGrayConcrete:
    case Block::CyanConcrete:
    case Block::PurpleConcrete:
    case Block::BlueConcrete:
    case Block::BrownConcrete:
    case Block::GreenConcrete:
    case Block::RedConcrete:
    case Block::BlackConcrete:
        return 1.8f;
    case Block::WhiteConcretePowder:
    case Block::OrangeConcretePowder:
    case Block::MagentaConcretePowder:
    case Block::LightBlueConcretePowder:
    case Block::YellowConcretePowder:
    case Block::LimeConcretePowder:
    case Block::PinkConcretePowder:
    case Block::GrayConcretePowder:
    case Block::LightGrayConcretePowder:
    case Block::CyanConcretePowder:
    case Block::PurpleConcretePowder:
    case Block::BlueConcretePowder:
    case Block::BrownConcretePowder:
    case Block::GreenConcretePowder:
    case Block::RedConcretePowder:
    case Block::BlackConcretePowder:
        return 0.6f;
    case Block::FlowerPot:
        return 0.0f;
    case Block::Composter:
    case Block::ComposterLevel1:
    case Block::ComposterLevel2:
    case Block::ComposterLevel3:
    case Block::ComposterLevel4:
    case Block::ComposterLevel5:
    case Block::ComposterLevel6:
    case Block::ComposterReady:
        return 0.6f; // COMPOSTER
    case Block::Sandstone:
    case Block::ChiseledSandstone:
    case Block::CutSandstone:
    case Block::SmoothSandstone:
    case Block::RedSandstone:
    case Block::ChiseledRedSandstone:
    case Block::CutRedSandstone:
    case Block::Terracotta:
    case Block::OrangeTerracotta:
    case Block::YellowTerracotta:
    case Block::WhiteTerracotta:
    case Block::RedTerracotta:
    case Block::BrownTerracotta:
    case Block::LightGrayTerracotta:
    case Block::MagentaTerracotta:
    case Block::LightBlueTerracotta:
    case Block::LimeTerracotta:
    case Block::PinkTerracotta:
    case Block::GrayTerracotta:
    case Block::CyanTerracotta:
    case Block::PurpleTerracotta:
    case Block::BlueTerracotta:
    case Block::GreenTerracotta:
    case Block::BlackTerracotta:
    case Block::WhiteGlazedTerracotta:
    case Block::OrangeGlazedTerracotta:
    case Block::MagentaGlazedTerracotta:
    case Block::LightBlueGlazedTerracotta:
    case Block::YellowGlazedTerracotta:
    case Block::LimeGlazedTerracotta:
    case Block::PinkGlazedTerracotta:
    case Block::GrayGlazedTerracotta:
    case Block::LightGrayGlazedTerracotta:
    case Block::CyanGlazedTerracotta:
    case Block::PurpleGlazedTerracotta:
    case Block::BlueGlazedTerracotta:
    case Block::BrownGlazedTerracotta:
    case Block::GreenGlazedTerracotta:
    case Block::RedGlazedTerracotta:
    case Block::BlackGlazedTerracotta:
        return 0.8f;
    case Block::CraftingTable:
    case Block::CartographyTable:
    case Block::SmithingTable: // CARTOGRAPHY_TABLE
    case Block::Chest:
    case Block::TrappedChest: // TRAPPED_CHEST
    case Block::TrappedChestOpen:
    case Block::Barrel:
    case Block::BarrelOpen:
        return 2.5f;
    case Block::Cactus:
        return 0.4f;
    case Block::DirtPath:
    case Block::BedFootNorth:
    case Block::BedFootEast:
    case Block::BedFootSouth:
    case Block::BedFootWest:
    case Block::BedHeadNorth:
    case Block::BedHeadEast:
    case Block::BedHeadSouth:
    case Block::BedHeadWest:
        return 0.5f;
    default:
        return 1.0f;
    }
}

float toolAttackDamage(ToolType tool) {
    switch (tool) {
    case ToolType::WoodenAxe:
    case ToolType::GoldAxe:
        return 7.0f;
    case ToolType::StoneAxe:
    case ToolType::CopperAxe:
    case ToolType::IronAxe:
    case ToolType::DiamondAxe:
        return 9.0f;
    case ToolType::NetheriteAxe:
        return 10.0f;
    case ToolType::IronSword:
        return 6.0f;
    case ToolType::DiamondSword:
        return 7.0f;
    case ToolType::NetheriteSword:
        return 8.0f;
    // SPEARS: jab damage
    case ToolType::WoodenSpear:
    case ToolType::GoldSpear:
        return 1.0f;
    case ToolType::StoneSpear:
    case ToolType::CopperSpear:
        return 2.0f;
    case ToolType::IronSpear:
        return 3.0f;
    case ToolType::DiamondSpear:
        return 4.0f;
    case ToolType::WoodenSword:
    case ToolType::GoldSword:
        return 4.0f;
    case ToolType::StoneSword:
    case ToolType::CopperSword:
        return 5.0f;
    case ToolType::WoodenPickaxe:
    case ToolType::GoldPickaxe:
        return 2.0f;
    case ToolType::StonePickaxe:
    case ToolType::CopperPickaxe:
        return 3.0f;
    case ToolType::IronPickaxe:
        return 4.0f;
    case ToolType::DiamondPickaxe:
        return 5.0f;
    case ToolType::NetheritePickaxe:
        return 6.0f;
    case ToolType::WoodenShovel:
    case ToolType::GoldShovel:
        return 2.5f;
    case ToolType::StoneShovel:
    case ToolType::CopperShovel:
        return 3.5f;
    case ToolType::IronShovel:
        return 4.5f;
    case ToolType::DiamondShovel:
        return 5.5f;
    case ToolType::NetheriteShovel:
        return 6.5f;
    case ToolType::WoodenHoe:
    case ToolType::StoneHoe:
    case ToolType::IronHoe:
    case ToolType::DiamondHoe:
    case ToolType::GoldHoe:
    case ToolType::CopperHoe:
    case ToolType::NetheriteHoe:
    case ToolType::Brush:
    case ToolType::Shears:
    case ToolType::None:
        return 1.0f;
    }
    return 1.0f;
}

float toolAttackDamage(ToolType tool, MobType) {
    return toolAttackDamage(tool);
}

float toolAttackCooldown(ToolType tool) {
    switch (tool) {
    case ToolType::WoodenSword:
    case ToolType::StoneSword:
    case ToolType::IronSword:
    case ToolType::GoldSword:
    case ToolType::DiamondSword:
    case ToolType::CopperSword:
    case ToolType::NetheriteSword:
        return 0.625f;
    case ToolType::WoodenAxe:
    case ToolType::StoneAxe:
    case ToolType::CopperAxe:
        return 1.25f;
    case ToolType::IronAxe:
        return 1.0f / 0.9f;
    case ToolType::DiamondAxe:
    case ToolType::GoldAxe:
    case ToolType::NetheriteAxe:
        return 1.0f;
    case ToolType::WoodenPickaxe:
    case ToolType::StonePickaxe:
    case ToolType::IronPickaxe:
    case ToolType::DiamondPickaxe:
    case ToolType::GoldPickaxe:
    case ToolType::CopperPickaxe:
    case ToolType::NetheritePickaxe:
        return 1.0f / 1.2f;
    case ToolType::WoodenShovel:
    case ToolType::StoneShovel:
    case ToolType::IronShovel:
    case ToolType::DiamondShovel:
    case ToolType::GoldShovel:
    case ToolType::CopperShovel:
    case ToolType::NetheriteShovel:
        return 1.0f;
    case ToolType::WoodenHoe:
    case ToolType::GoldHoe:
        return 1.0f;
    case ToolType::StoneHoe:
    case ToolType::CopperHoe:
        return 0.5f;
    case ToolType::IronHoe:
        return 1.0f / 3.0f;
    case ToolType::DiamondHoe:
    case ToolType::NetheriteHoe:
        return 0.25f;
    // SPEARS: the better the head, the slower the jab
    case ToolType::WoodenSpear:
        return 0.649f;
    case ToolType::StoneSpear:
        return 0.752f;
    case ToolType::CopperSpear:
        return 0.847f;
    case ToolType::IronSpear:
    case ToolType::GoldSpear:
        return 0.952f;
    case ToolType::DiamondSpear:
        return 1.053f;
    case ToolType::Brush:
    case ToolType::Shears:
        return 1.0f;
    case ToolType::None:
        return 0.25f;
    }
    return 0.25f;
}

float toolKnockback(ToolType tool) {
    switch (tool) {
    case ToolType::IronSword:
    case ToolType::DiamondSword:
        return 4.0f;

    case ToolType::WoodenAxe:
        return 4.2f;

    case ToolType::StoneAxe:
        return 4.6f;

    case ToolType::IronAxe:
        return 5.0f;

    case ToolType::DiamondAxe:
        return 5.8f;
    case ToolType::GoldAxe:
        return 4.2f;
    case ToolType::CopperAxe:
        return 4.6f;
    case ToolType::NetheriteAxe:
        return 5.8f;
    case ToolType::IronShovel:
    case ToolType::IronHoe:
    case ToolType::DiamondShovel:
    case ToolType::DiamondHoe:
    case ToolType::NetheritePickaxe:
    case ToolType::NetheriteShovel:
    case ToolType::NetheriteHoe:
    case ToolType::GoldPickaxe:
    case ToolType::GoldShovel:
    case ToolType::GoldHoe:
    case ToolType::CopperPickaxe:
    case ToolType::CopperShovel:
    case ToolType::CopperHoe:
    case ToolType::WoodenShovel:
    case ToolType::WoodenHoe:
    case ToolType::StoneShovel:
    case ToolType::StoneHoe:
        return 3.5f;
    case ToolType::NetheriteSword:
    case ToolType::WoodenSword:
    case ToolType::StoneSword:
    case ToolType::GoldSword:
    case ToolType::CopperSword:
        return 4.0f;

    case ToolType::WoodenPickaxe:
    case ToolType::StonePickaxe:
    case ToolType::IronPickaxe:
        return 3.5f;

    case ToolType::DiamondPickaxe:
        return 4.0f;

    case ToolType::WoodenSpear: // SPEARS
    case ToolType::StoneSpear:
    case ToolType::CopperSpear:
    case ToolType::IronSpear:
    case ToolType::GoldSpear:
    case ToolType::DiamondSpear:
        return 3.5f;
    case ToolType::Brush:
    case ToolType::Shears:
    case ToolType::None:
        return 3.0f;
    }

    return 3.0f;
}

bool toolCanMine(ToolType tool, Block block) {
    const ToolDefinition* definition = toolDefinition(tool);

    return definition != nullptr && definition->applicableCategory == blockCategory(block);
}

bool toolCanHarvestBlock(ToolType tool, Block block) {
    block = shapedBaseBlock(block); // SHAPED_BLOCKS
    if (isAnvilBlock(block))
        block = Block::Stone; // ANVIL: any pickaxe harvests it
    const ToolDefinition* definition = toolDefinition(tool);
    if (definition == nullptr || !toolCanMine(tool, block))
        return false;
    int requiredLevel = -1;
    switch (block) {
    case Block::Stone:
    case Block::CoalOre:
    case Block::DeepslateCoalOre:
        requiredLevel = 0;
        break;
    case Block::IronOre:
    case Block::DeepslateIronOre:
        requiredLevel = 1;
        break;
    case Block::CopperOre:
    case Block::DeepslateCopperOre:
    case Block::LapisOre:
    case Block::DeepslateLapisOre:
        requiredLevel = 1;
        break;
    case Block::GoldOre:
    case Block::DeepslateGoldOre:
    case Block::DiamondOre:
    case Block::DeepslateDiamondOre:
    case Block::RedstoneOre:
    case Block::DeepslateRedstoneOre:
    case Block::DiamondBlock:
    case Block::Obsidian:
    case Block::CryingObsidian:
        requiredLevel = 2;
        break;
    case Block::IronBlock:
        requiredLevel = 1;
        break;
    case Block::RawIronBlock:
    case Block::IronBars:
    case Block::IronChain:
        requiredLevel = 0;
        break;
    case Block::CoalBlock:
    case Block::RedstoneBlock:
        requiredLevel = 0;
        break;
    case Block::LapisBlock:
        requiredLevel = 1;
        break;
    case Block::QuartzBlock:
        requiredLevel = 0;
        break;
    default:
        return true;
    }
    return definition->applicableCategory == BlockCategory::Stone &&
           definition->harvestLevel >= requiredLevel;
}

int toolDurabilityLossOnHit(ToolType tool) {
    switch (tool) {
    case ToolType::WoodenSword:
    case ToolType::StoneSword:
    case ToolType::IronSword:
    case ToolType::GoldSword:
    case ToolType::DiamondSword:
    case ToolType::CopperSword:
    case ToolType::NetheriteSword:
    case ToolType::WoodenSpear: // SPEARS
    case ToolType::StoneSpear:
    case ToolType::CopperSpear:
    case ToolType::IronSpear:
    case ToolType::GoldSpear:
    case ToolType::DiamondSpear:
        return 1;
    case ToolType::WoodenPickaxe:
    case ToolType::WoodenAxe:
    case ToolType::StonePickaxe:
    case ToolType::StoneAxe:
    case ToolType::IronPickaxe:
    case ToolType::IronAxe:
    case ToolType::DiamondPickaxe:
    case ToolType::DiamondAxe:
    case ToolType::GoldPickaxe:
    case ToolType::GoldAxe:
    case ToolType::GoldShovel:
    case ToolType::StoneShovel:
    case ToolType::IronShovel:
    case ToolType::DiamondShovel:
    case ToolType::WoodenShovel:
    case ToolType::CopperPickaxe:
    case ToolType::CopperAxe:
    case ToolType::CopperShovel:
    case ToolType::NetheritePickaxe:
    case ToolType::NetheriteAxe:
    case ToolType::NetheriteShovel:
        return 2;
    default:
        return 0;
    }
}

float blockMiningDuration(Block block, ToolType tool, const MiningModifiers& modifiers) {
    const float hardness = blockHardness(block);
    if (hardness < 0.0f)
        return std::numeric_limits<float>::infinity();
    if (hardness == 0.0f)
        return 0.0f;

    const bool effective = toolCanMine(tool, block);
    const ToolDefinition* definition = effective ? toolDefinition(tool) : nullptr;
    float speed = definition != nullptr ? definition->miningSpeedMultiplier : 1.0f;
    if (effective && modifiers.efficiencyLevel > 0) {
        const float level = static_cast<float>(modifiers.efficiencyLevel);
        speed += level * level + 1.0f;
    }
    speed *= 1.0f + 0.2f * static_cast<float>(std::max(0, modifiers.hasteLevel));
    if (modifiers.miningFatigueLevel > 0) {
        speed *= std::pow(0.3f, static_cast<float>(modifiers.miningFatigueLevel));
    }
    if (modifiers.underwater && !modifiers.aquaAffinity)
        speed *= 0.2f;
    if (!modifiers.onGround)
        speed *= 0.2f;
    speed = std::max(speed, 0.0001f);

    const float divisor = effective ? 30.0f : 100.0f;
    const float ticks = std::ceil((hardness * divisor) / speed);
    return std::max(1.0f, ticks) / 20.0f;
}

bool MiningProgress::advance(float deltaTime, int blockX, int blockY, int blockZ, Block block,
                             std::size_t toolSlot, ToolType tool,
                             const MiningModifiers& modifiers) {
    if (block == Block::Air) {
        reset();
        return false;
    }

    if (!active || targetX != blockX || targetY != blockY || targetZ != blockZ ||
        targetBlock != block || targetToolSlot != toolSlot || targetTool != tool ||
        targetModifiers.underwater != modifiers.underwater ||
        targetModifiers.onGround != modifiers.onGround ||
        targetModifiers.aquaAffinity != modifiers.aquaAffinity ||
        targetModifiers.efficiencyLevel != modifiers.efficiencyLevel ||
        targetModifiers.hasteLevel != modifiers.hasteLevel ||
        targetModifiers.miningFatigueLevel != modifiers.miningFatigueLevel) {
        active = true;
        targetX = blockX;
        targetY = blockY;
        targetZ = blockZ;
        targetBlock = block;
        targetToolSlot = toolSlot;
        targetTool = tool;
        elapsed = 0.0f;
        targetModifiers = modifiers;
        duration = blockMiningDuration(block, tool, modifiers);
    }

    elapsed += std::clamp(deltaTime, 0.0f, 0.05f);

    if (elapsed < duration) {
        return false;
    }

    reset();
    return true;
}

void MiningProgress::reset() {
    active = false;
    elapsed = 0.0f;
    duration = 0.0f;
    targetBlock = Block::Air;
    targetTool = ToolType::None;
    targetModifiers = {};
}
