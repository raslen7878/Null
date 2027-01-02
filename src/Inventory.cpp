#include "Inventory.hpp"
#include "Chunk.hpp"
#include "UiAssets.hpp"

#include <algorithm>
#include <random>

namespace {

bool losesDurability(std::uint8_t unbreakingLevel) {
    if (unbreakingLevel == 0)
        return true;
    static thread_local std::mt19937 generator{std::random_device{}()};
    return std::uniform_int_distribution<unsigned>(0, unbreakingLevel)(generator) == 0;
}

bool enchantableStack(const ItemStack& stack) {
    return stack.isTool() || stack.isArmor() ||
           (stack.isCraftItem() &&
            (stack.craftItem == CraftItem::Trident ||
             stack.craftItem == CraftItem::Bow)) /* REDSTONE_TRIDENT_ENCHANTS */
           || (stack.isCraftItem() && stack.craftItem == CraftItem::EnchantedBook) ||
           (stack.isCraftItem() && stack.craftItem == CraftItem::FlintAndSteel);
}

} // namespace

Inventory::Inventory() = default;

const ArmorDefinition* armorDefinition(ArmorType armor) {
    static constexpr ArmorDefinition Definitions[] = {
        {165, 2}, {240, 6}, {225, 5}, {195, 2}, {363, 3}, {528, 8}, {495, 6}, {429, 3},
        {55, 1},  {80, 3},  {75, 2},  {65, 1},  {77, 2},  {112, 5}, {105, 3}, {91, 1},
        {165, 2}, {240, 5}, {225, 4}, {195, 1}, {407, 3}, {592, 8}, {555, 6}, {481, 3},
        {275, 2}, {121, 2}, {176, 4}, {165, 3}, {143, 1}};
    const unsigned index = static_cast<unsigned>(armor);
    if (armor < ArmorType::IronHelmet || armor > ArmorType::CopperBoots)
        return nullptr;
    return &Definitions[index - static_cast<unsigned>(ArmorType::IronHelmet)];
}

int armorMaximumDurability(ArmorType armor) {
    const ArmorDefinition* definition = armorDefinition(armor);
    return definition == nullptr ? 0 : definition->maximumDurability;
}

int armorProtection(ArmorType armor) {
    const ArmorDefinition* definition = armorDefinition(armor);
    return definition == nullptr ? 0 : definition->protectionPoints;
}

float armorToughness(ArmorType armor) {
    if (armor >= ArmorType::DiamondHelmet && armor <= ArmorType::DiamondBoots) {
        return 2.0f;
    }
    if (armor >= ArmorType::NetheriteHelmet && armor <= ArmorType::NetheriteBoots) {
        return 3.0f;
    }
    return 0.0f;
}

bool Inventory::isValidBlock(Block type) {
    if (isLyingLog(type))
        return true; // LYING_LOGS: breakable
    if (type == Block::AnvilState0)
        return true; // ANVIL
    if (isBannerBlock(type))
        return bannerState(type) == 0; // BANNER: one item per colour
    if (type == Block::BellState0)
        return true; // BELL: the only bell that is an item
    if (type == Block::OxidizedCopperLantern || type == Block::WaxedCutCopper)
        return true; // COPPER_LANTERN / WAXED_CUT_COPPER
    if (type == Block::ShortDryGrass)
        return true; // DRY_GRASS
    if (isCandleBlock(type) && !isCandleLit(type))
        return true; // CANDLES
    if (isRailBlock(type))
        return true; // RAILS
    if (type == Block::Bamboo)
        return true; // BAMBOO_JUNGLE
    if (redstone::isRedstonePlaceableItem(type))
        return true;
    if (type == Block::Obsidian || type == Block::Netherrack || type == Block::EnchantingTable)
        return true;
    if (type == Block::CryingObsidian || type == Block::Blackstone || type == Block::QuartzBlock)
        return true;

    if (type == Block::PolishedBlackstoneBricks)
        return true;

    if (type == Block::CrackedPolishedBlackStoneBrick)
        return true;

    if (type == Block::Basalt)
        return true;

    if (type == Block::MudBrick)
        return true;

    if (type == Block::GildedBlackstone)
        return true;

    if (type == Block::GoldBlock)
        return true;

    if (type == Block::BoneBlock)
        return true;

    if (type == Block::PackedMud)
        return true;

    if (type == Block::SouldSand)
        return true;

    if (type == Block::ReinforcedDeepslate)
        return true;

    if (type == Block::glowstone)
        return true;

    if (type == Block::CrackedStoneBrick)
        return true;

    if (type == Block::CrackedStoneBrick)
        return true;

    if (type == Block::PolishedBasalt)
        return true;

    if (type == Block::ChiseldPolishedBlackstone)
        return true;

    if (type == Block::WaxedCopperBlock)
        return true;

    if (type == Block::WaxedOxidizedCopper)
        return true;

    if (type == Block::WaxedOxidizedCutCopper)
        return true;

    if (type == Block::Sulfer)
        return true;

    if (type == Block::Cinnabar)
        return true;

    if (type == Block::WaxedChiseledCopper)
        return true;

    if (type == Block::WaxedOxidizedCutCopperStairs)
        return true;

    if (type == Block::WaxedOxidizedCopperTrapdoor)
        return true;

    if (type == Block::AcaciaLog)
        return true;

    if (type == Block::RedPopularLeaves)
        return true;

    if (type == Block::PoplarLog)
        return true;

    if (type == Block::PotentSulfer)
        return true;

    if (type == Block::SmitingTable)
        return true;

    if (type == Block::SmoothQuartz)
        return true;

    if (type == Block::SoulSoil)
        return true;

    if (type == Block::WarpedNylium)
        return true;

    if (type == Block::NetherWartBlock)
        return true;

    if (type == Block::Shroomlight)
        return true;

    if (type == Block::CrimsonNylium)
        return true;

    if (type == Block::AncientDebris)
        return true;

    if ((type >= Block::MagmaBlock && type <= Block::TwistingVines) || isLadderBlock(type))
        return true;
    if (type == Block::NetherBricks)
        return true;
    
    // OVERWORLD_FULL_BLOCKS
    if (type == Block::EmeraldOre || type == Block::DeepslateEmeraldOre ||
        type == Block::EmeraldBlock || type == Block::RawGoldBlock ||
        type == Block::SmoothRedSandstone || type == Block::InfestedStone ||
        type == Block::InfestedCobblestone || type == Block::InfestedStoneBricks ||
        type == Block::InfestedMossyStoneBricks || type == Block::InfestedCrackedStoneBricks ||
        type == Block::InfestedChiseledStoneBricks || type == Block::InfestedDeepslate ||
        type == Block::OakWood || type == Block::SpruceWood || type == Block::BirchWood ||
        type == Block::JungleWood || type == Block::DarkOakWood || type == Block::MangroveWood ||
        type == Block::CherryWood || type == Block::BambooBlock ||
        type == Block::StrippedBambooBlock || type == Block::StrippedOakWood ||
        type == Block::StrippedSpruceWood || type == Block::StrippedBirchWood ||
        type == Block::StrippedJungleWood || type == Block::StrippedDarkOakWood ||
        type == Block::StrippedMangroveWood || type == Block::StrippedCherryWood ||
        type == Block::Jukebox || type == Block::Lodestone) {
        return true;
    }

    if (isStainedGlassBlock(type))
        return true; // STAINED_GLASS
    if (isCarpetBlock(type))
        return true; // CARPETS
    // LUSH_CAVES
    if (type == Block::MossBlock || type == Block::MossCarpet || type == Block::RootedDirt ||
        type == Block::HangingRoots || type == Block::Azalea || type == Block::FloweringAzalea ||
        type == Block::AzaleaLeaves || type == Block::FloweringAzaleaLeaves ||
        type == Block::SporeBlossom || type == Block::BigDripleaf) { // LUSH_PHASE3
        return true;
    }
    if (type == Block::PointedDripstoneUpTip)
        return true; // DRIPSTONE_ITEM
    if (isShapedItemBlock(type))
        return true; // SHAPED_BLOCKS
    return (type >= Block::Grass && type <= Block::Gravel) || type == Block::DiamondOre ||
           type == Block::DeepslateDiamondOre || type == Block::CopperOre ||
           type == Block::DeepslateCopperOre || type == Block::GoldOre ||
           type == Block::DeepslateGoldOre || type == Block::Granite ||
           type == Block::PolishedGranite || type == Block::Diorite ||
           type == Block::PolishedDiorite || type == Block::Andesite ||
           type == Block::PolishedAndesite || type == Block::Tuff ||
           (type >= Block::ChiseledTuff && type <= Block::ChiseledTuffBricks) ||
           type == Block::LapisOre || type == Block::DeepslateLapisOre ||
           type == Block::RedstoneOre || type == Block::DeepslateRedstoneOre ||
           type == Block::Melon || type == Block::Furnace || type == Block::BlastFurnace ||
           type == Block::Smoker || type == Block::Stonecutter || type == Block::CartographyTable ||
           type == Block::SmithingTable // CARTOGRAPHY_TABLE
           || (type >= Block::BlastFurnace && type <= Block::Bookshelf) ||
           type == Block::JackOLantern || type == Block::Pumpkin || type == Block::CarvedPumpkin ||
           type == Block::SmoothStone || type == Block::SmoothStoneSlab ||
           (type >= Block::WhiteWool && type <= Block::BlackWool) || (isAnySapling(type)) ||
           type == Block::StoneBricks || type == Block::ChiseledStoneBricks ||
           type == Block::Sandstone || type == Block::ChiseledSandstone ||
           type == Block::CutSandstone || type == Block::SmoothSandstone ||
           type == Block::RedSand || type == Block::RedSandstone ||
           type == Block::ChiseledRedSandstone || type == Block::CutRedSandstone ||
           (type >= Block::CobbledDeepslate && type <= Block::CrackedDeepslateTiles) ||
           type == Block::Glass || type == Block::Chest || type == Block::TrappedChest ||
           type == Block::TrappedChestOpen // TRAPPED_CHEST
           || type == Block::DirtPath || type == Block::Cactus || type == Block::Ice ||
           type == Block::BlueIce || type == Block::PackedIce || type == Block::PowderSnow ||
           type == Block::RawCopperBlock || type == Block::Tnt || type == Block::Torch ||
           type == Block::RedstoneBlock || type == Block::LapisBlock ||
           (type >= Block::Prismarine && type <= Block::SeaLantern) ||
           type == Block::HayBlock                // HAY_BALE
           || type == Block::SlimeBlock           // SLIME_LOOT
           || type == Block::OchreFroglight       // SLIME_LOOT
           || type == Block::PearlescentFroglight // SLIME_LOOT
           || type == Block::VerdantFroglight     // SLIME_LOOT
           || type == Block::BlueOrchid           // BLUE_ORCHID
           // Single-cell flowers and the lower halves of tall flowers are valid
           // inventory items; their upper decorative halves never are.
           || type == Block::Dandelion || type == Block::Poppy ||
           (type >= Block::Fern && type <= Block::Allium) || type == Block::LargeFern ||
           type == Block::LilyOfTheValley ||
           (type >= Block::PinkTulip && type <= Block::WhiteTulip) || type == Block::Lilac ||
           type == Block::Peony || type == Block::RoseBush ||
           type == Block::Sunflower
           // BIOME_EXPANSION_V9_BLOCKS: Snow .. MossyCobblestone are all solid blocks
           || (type >= Block::Snow && type <= Block::MossyCobblestone) ||
           type == Block::DripstoneBlock // DRIPSTONE
           || type == Block::Clay        // SEA_FLOOR
           || type == Block::Kelp || type == Block::DriedKelpBlock || type == Block::MudBlock ||
           isTerracottaBlock(type) || type == Block::MangroveLog ||
           type == Block::MangroveLeaves // MANGROVE_WOOD
           || type == Block::MangroveRoots || type == Block::MuddyMangroveRoots ||
           type == Block::PaleOakLog || type == Block::PaleOakLeaves ||
           type == Block::PaleOakWood // PALE_OAK_WOOD   // PALE_GARDEN
           || type == Block::PaleMossBlock || type == Block::PaleMossCarpet ||
           type == Block::ClosedEyeblossom || type == Block::OpenEyeblossom ||
           type == Block::CreakingHeart // CREAKING_HEART
           || type == Block::Mycelium   // MUSHROOM_FIELDS
           || type == Block::BrickBlock || type == Block::FlowerPot ||
           type == Block::BrewingStand       // BREWING_STAND
           || redstone::isHopper(type)       // HOPPER_BLOCK
           || redstone::isCrafter(type)      // CRAFTER
           || type == Block::HoneyBlock      // HONEY_BLOCK
           || redstone::isCopperBulb(type)   // COPPER_BULB
           || redstone::isTripwireHook(type) // TRIPWIRE
           || type == Block::Calcite || type == Block::DiamondBlock || type == Block::CoalBlock ||
           type == Block::IronBlock || type == Block::RawIronBlock || type == Block::IronBars ||
           isGlassPaneBlock(type) || type == Block::IronChain || isConcreteBlock(type) ||
           isConcretePowderBlock(type) ||
           isTrapdoorItemBlock(type) // WOOD_DOORS: the north / closed trapdoor of every wood
           || isFenceBlock(type) || isFenceGateItemBlock(type) // WOOD_FENCES
           || isSignItemBlock(type)                            // WOOD_SIGNS
           || isExtraPlanksBlock(type) || isCopperBlock(type) || isDyedBedBlock(type) ||
           isStrippedLogBlock(type) ||
           (type >= Block::TubeCoralBlock && type <= Block::HornCoralBlock) ||
           (type >= Block::TubeCoral && type <= Block::HornCoralFan) ||
           (type >= Block::DeadTubeCoralBlock && type <= Block::DeadHornCoralFan)
           // Forest and spring vegetation are inventory blocks too, so their
           // natural drops can be picked up and placed again.
           || type == Block::OakPlanks ||
           (type >= Block::BirchPlanks && type <= Block::MushroomBlockInside) ||
           isComposterBlock(type) || isBarrelBlock(type);
}

namespace { // WOOD_DOORS
constexpr const char* WoodDoorNames[WoodTypeCount] = {"Oak Door",
                                                      "Spruce Door",
                                                      "Birch Door",
                                                      "Jungle Door",
                                                      "Acacia Door",
                                                      "Dark Oak Door",
                                                      "Mangrove Door",
                                                      "Cherry Door",
                                                      "Pale Oak Door",
                                                      "Bamboo Door",
                                                      "Crimson Door",
                                                      "Warped Door",
                                                      "Poplar Door",
                                                      "Iron Door",
                                                      "Copper Door",
                                                      "Exposed Copper Door",
                                                      "Weathered Copper Door",
                                                      "Oxidized Copper Door",
                                                      "Waxed Oxidized Copper Door"};
constexpr const char* WoodTrapdoorNames[WoodTypeCount] = {"Oak Trapdoor",
                                                          "Spruce Trapdoor",
                                                          "Birch Trapdoor",
                                                          "Jungle Trapdoor",
                                                          "Acacia Trapdoor",
                                                          "Dark Oak Trapdoor",
                                                          "Mangrove Trapdoor",
                                                          "Cherry Trapdoor",
                                                          "Pale Oak Trapdoor",
                                                          "Bamboo Trapdoor",
                                                          "Crimson Trapdoor",
                                                          "Warped Trapdoor",
                                                          "Poplar Trapdoor",
                                                          "Iron Trapdoor",
                                                          "Copper Trapdoor",
                                                          "Exposed Copper Trapdoor",
                                                          "Weathered Copper Trapdoor",
                                                          "Oxidized Copper Trapdoor",
                                                          "Waxed Oxidized Copper Trapdoor"};
} // namespace

namespace {
// WOOD_FENCES
constexpr const char* WoodFenceNames[FenceWoodCount] = {
    "Oak Fence",      "Spruce Fence",   "Birch Fence",  "Jungle Fence",   "Acacia Fence",
    "Dark Oak Fence", "Mangrove Fence", "Cherry Fence", "Pale Oak Fence", "Bamboo Fence",
    "Crimson Fence",  "Warped Fence",   "Poplar Fence"};
constexpr const char* WoodFenceGateNames[FenceWoodCount] = {
    "Oak Fence Gate",      "Spruce Fence Gate",   "Birch Fence Gate",    "Jungle Fence Gate",
    "Acacia Fence Gate",   "Dark Oak Fence Gate", "Mangrove Fence Gate", "Cherry Fence Gate",
    "Pale Oak Fence Gate", "Bamboo Fence Gate",   "Crimson Fence Gate",  "Warped Fence Gate",
    "Poplar Fence Gate"};
} // namespace

namespace {
// WOOD_SIGNS
constexpr const char* WoodSignNames[FenceWoodCount] = {
    "Oak Sign",      "Spruce Sign",   "Birch Sign",  "Jungle Sign",   "Acacia Sign",
    "Dark Oak Sign", "Mangrove Sign", "Cherry Sign", "Pale Oak Sign", "Bamboo Sign",
    "Crimson Sign",  "Warped Sign",   "Poplar Sign"};
} // namespace

const char* blockDisplayName(Block block) {
    if (block == Block::ShortDryGrass)
        return "Short Dry Grass";
    if (isCandleBlock(block)) {
        static constexpr const char* colors[] = {
            "",     "White", "Orange", "Magenta",    "Light Blue", "Yellow",
            "Lime", "Pink",  "Gray",   "Light Gray", "Cyan",       "Purple",
            "Blue", "Brown", "Green",  "Red",        "Black"};
        const int color = (static_cast<int>(block) - static_cast<int>(Block::Candle)) / 2;
        static thread_local std::string name;
        name = color == 0 ? "Candle" : std::string(colors[color]) + " Candle";
        return name.c_str();
    }
    if (isRailBlock(block)) {
        switch (railKind(block)) {
        case RailKind::Normal:
            return "Rail";
        case RailKind::Powered:
            return "Powered Rail";
        case RailKind::Detector:
            return "Detector Rail";
        case RailKind::Activator:
            return "Activator Rail";
        }
    }
    // BAMBOO_JUNGLE
    switch (block) {
    case Block::Bamboo:
    case Block::BambooSmallLeaves:
    case Block::BambooLargeLeaves:
    case Block::BambooSapling:
        return "Bamboo";
    default:
        break;
    }
    if (redstone::isRedstoneDust(block))
        return "Redstone Dust";
    if (redstone::isRedstoneLever(block))
        return "Lever";
    if (redstone::isNoteBlock(block))
        return "Note Block"; // REDSTONE_NOTE_DAYLIGHT_ITEMS
    if (redstone::isDaylightSensor(block))
        return "Daylight Detector";
    if (redstone::isObserver(block))
        return "Observer"; // REDSTONE_OBSERVER_TARGET_ITEMS
    if (redstone::isDispenser(block))
        return redstone::dispenserIsDropper(block) ? "Dropper" : "Dispenser"; // REDSTONE_DISPENSER
    if (redstone::isTargetBlock(block))
        return "Target";
    if (redstone::isRedstoneLamp(block))
        return "Redstone Lamp";
    if (redstone::isPiston(block))
        return redstone::pistonSticky(block) ? "Sticky Piston" : "Piston"; // REDSTONE_PISTON_NAMES
    if (redstone::isRepeater(block))
        return "Redstone Repeater";
    if (redstone::isComparator(block))
        return "Redstone Comparator";
    if (redstone::isRedstoneTorch(block))
        return "Redstone Torch";
    if (redstone::isRedstoneButton(block)) {
        static constexpr const char* names[] = {"Oak",
                                                "Spruce",
                                                "Birch",
                                                "Jungle",
                                                "Acacia",
                                                "Dark Oak",
                                                "Mangrove",
                                                "Cherry",
                                                "Pale Oak",
                                                "Bamboo",
                                                "Crimson",
                                                "Warped",
                                                "Polished Blackstone",
                                                "Stone"};
        static thread_local std::string name;
        name = std::string(names[static_cast<int>(redstone::buttonVariant(block))]) + " Button";
        return name.c_str();
    }
    if (redstone::isRedstonePressurePlate(block)) {
        static constexpr const char* names[] = {"Oak",
                                                "Spruce",
                                                "Birch",
                                                "Jungle",
                                                "Acacia",
                                                "Dark Oak",
                                                "Mangrove",
                                                "Cherry",
                                                "Pale Oak",
                                                "Bamboo",
                                                "Crimson",
                                                "Warped",
                                                "Polished Blackstone",
                                                "Stone",
                                                "Light Weighted",
                                                "Heavy Weighted"};
        static thread_local std::string name;
        name = std::string(names[static_cast<int>(redstone::pressurePlateVariant(block))]) +
               " Pressure Plate";
        return name.c_str();
    }
    if (block >= Block::WhiteWool && block <= Block::BlackWool) {
        static const char* const names[] = {
            "White Wool",      "Orange Wool", "Magenta Wool", "Light Blue Wool",
            "Yellow Wool",     "Lime Wool",   "Pink Wool",    "Gray Wool",
            "Light Gray Wool", "Cyan Wool",   "Purple Wool",  "Blue Wool",
            "Brown Wool",      "Green Wool",  "Red Wool",     "Black Wool"};
        return names[static_cast<int>(block) - static_cast<int>(Block::WhiteWool)];
    }
    // LUSH_CAVES
    switch (block) {
    case Block::Netherrack:
        return "Netherrack";
    case Block::Blackstone:
        return " Blackstone";
    case Block::MossBlock:
        return "Moss Block";
    case Block::MossCarpet:
        return "Moss Carpet";
    case Block::RootedDirt:
        return "Rooted Dirt";
    case Block::HangingRoots:
        return "Hanging Roots";
    case Block::Azalea:
        return "Azalea";
    case Block::FloweringAzalea:
        return "Flowering Azalea";
    case Block::AzaleaLeaves:
        return "Azalea Leaves";
    case Block::FloweringAzaleaLeaves:
        return "Flowering Azalea Leaves";
    case Block::CaveVines:
    case Block::CaveVinesLit:
    case Block::CaveVinesPlant:
    case Block::CaveVinesPlantLit:
        return "Cave Vines";
    case Block::SporeBlossom:
        return "Spore Blossom";
    case Block::BigDripleaf:
    case Block::BigDripleafTilted:
    case Block::BigDripleafStem:
        return "Big Dripleaf";
    case Block::SmallDripleaf:
    case Block::SmallDripleafTop:
        return "Small Dripleaf";
    case Block::Obsidian:
        return "Obsidian";
    case Block::BlastFurnace:
        return "Blast Furnace";
    case Block::Smoker:
        return "Smoker";
    case Block::FletchingTable:
        return "Fletching Table";
    case Block::BellState0:
        return "Bell";
    case Block::Grindstone:
        return "Grindstone";
    case Block::Loom:
        return "Loom";
    case Block::Lectern:
        return "Lectern";
    case Block::WaterCauldron1:
    case Block::WaterCauldron2:
    case Block::WaterCauldron3:
    case Block::Cauldron:
        return "Cauldron";
    case Block::Lantern:
        return "Lantern";
    case Block::OxidizedCopperLantern:
        return "Oxidized Copper Lantern";
    case Block::Bookshelf:
        return "Bookshelf";
    case Block::EnchantingTable:
        return "Enchanting Table";
    case Block::Tnt:
        return "TNT";
    case Block::Prismarine:
        return "Prismarine";
    case Block::PrismarineBricks:
        return "Prismarine Bricks";
    case Block::DarkPrismarine:
        return "Dark Prismarine";
    case Block::SeaLantern:
        return "Sea Lantern";
    case Block::JackOLantern:
        return "Jack o' Lantern";
    case Block::Pumpkin:
        return "Pumpkin";
    case Block::CarvedPumpkin:
        return "Carved Pumpkin";
    case Block::SmoothStone:
        return "Smooth Stone";
    case Block::SmoothStoneSlab:
        return "Smooth Stone Slab";
    case Block::BeetrootStage0:
    case Block::BeetrootStage1:
    case Block::BeetrootStage2:
    case Block::BeetrootStage3:
        return "Beetroots";
    case Block::OakSapling:
        return "Oak Sapling";
    case Block::SpruceSapling:
        return "Spruce Sapling";
    case Block::BirchSapling:
        return "Birch Sapling";
    case Block::DarkOakSapling:
        return "Dark Oak Sapling";
    case Block::CherrySapling:
        return "Cherry Sapling";
    case Block::PaleOakSapling:
        return "Pale Oak Sapling";
    case Block::JungleSapling:
        return "Jungle Sapling"; // REDSTONE_NEW_SAPLINGS
    case Block::AcaciaSapling:
        return "Acacia Sapling";
    default:
        break;
    }
    if (isBannerBlock(block)) { // BANNER
        static constexpr const char* names[16] = {
            "White Banner",      "Orange Banner", "Magenta Banner", "Light Blue Banner",
            "Yellow Banner",     "Lime Banner",   "Pink Banner",    "Gray Banner",
            "Light Gray Banner", "Cyan Banner",   "Purple Banner",  "Blue Banner",
            "Brown Banner",      "Green Banner",  "Red Banner",     "Black Banner"};
        return names[bannerColor(block)];
    }
    if (isSignBlock(block))
        return WoodSignNames[signWoodType(block)]; // WOOD_SIGNS
    if (isShapedFamilyBlock(block))
        return shapedDisplayName(block); // SHAPED_BLOCKS
    if (isFenceBlock(block))
        return WoodFenceNames[fenceWoodType(block)]; // WOOD_FENCES
    if (isFenceGateBlock(block))
        return WoodFenceGateNames[fenceGateWoodType(block)];
    if (isOakDoorBlock(block))
        return WoodDoorNames[woodDoorType(block)];
    if (isOakTrapdoorBlock(block))
        return WoodTrapdoorNames[woodTrapdoorType(block)];
    if (isDyedBedBlock(block)) {
        static const char* const bedNames[] = {
            "White Bed", "Orange Bed", "Magenta Bed",    "Light Blue Bed", "Yellow Bed", "Lime Bed",
            "Pink Bed",  "Gray Bed",   "Light Gray Bed", "Cyan Bed",       "Purple Bed", "Blue Bed",
            "Brown Bed", "Green Bed",  "Red Bed",        "Black Bed"};
        return bedNames[static_cast<int>(dyedBedColor(block))];
    }
    switch (block) {
    case Block::CopperBlock:
        return "Copper Block";
    case Block::DiamondBlock:
        return "Diamond Block";
    case Block::CoalBlock:
        return "Coal Block";
    case Block::IronBlock:
        return "Block of Iron";
    case Block::RawIronBlock:
        return "Block of Raw Iron";
    case Block::IronBars:
        return "Iron Bars";
    case Block::GlassPane:
        return "Glass Pane";
    case Block::WhiteStainedGlassPane:
        return "White Stained Glass Pane";
    case Block::YellowStainedGlassPane:
        return "Yellow Stained Glass Pane";
    case Block::IronChain:
        return "Iron Chain";
    case Block::ExposedCopperBlock:
        return "Exposed Copper";
    case Block::WeatheredCopperBlock:
        return "Weathered Copper";
    case Block::OxidizedCopperBlock:
        return "Oxidized Copper";
    case Block::CutCopperBlock:
        return "Cut Copper";
    case Block::ExposedCutCopperBlock:
        return "Exposed Cut Copper";
    case Block::WeatheredCutCopperBlock:
        return "Weathered Cut Copper";
    case Block::OxidizedCutCopperBlock:
        return "Oxidized Cut Copper";
    case Block::ChiseledCopperBlock:
        return "Chiseled Copper";
    case Block::ExposedChiseledCopperBlock:
        return "Exposed Chiseled Copper";
    case Block::WeatheredChiseledCopperBlock:
        return "Weathered Chiseled Copper";
    case Block::OxidizedChiseledCopperBlock:
        return "Oxidized Chiseled Copper";
    case Block::CopperGrate:
        return "Copper Grate";
    case Block::ExposedCopperGrate:
        return "Exposed Copper Grate";
    case Block::WeatheredCopperGrate:
        return "Weathered Copper Grate";
    case Block::OxidizedCopperGrate:
        return "Oxidized Copper Grate";
    default:
        break;
    }
    switch (block) {
    case Block::Grass:
        return "Grass Block";
    case Block::Dirt:
        return "Dirt";
    case Block::DirtPath:
        return "Dirt Path";
    case Block::Cactus:
        return "Cactus";
    case Block::Dandelion:
        return "Dandelion";
    case Block::Poppy:
        return "Poppy";
    case Block::Fern:
        return "Fern";
    case Block::DeadBush:
        return "Dead Bush";
    case Block::AzureBluet:
        return "Azure Bluet";
    case Block::OxeyeDaisy:
        return "Oxeye Daisy";
    case Block::Cornflower:
        return "Cornflower";
    case Block::BlueOrchid:
        return "Blue Orchid"; // BLUE_ORCHID
    case Block::RedTulip:
        return "Red Tulip";
    case Block::Allium:
        return "Allium";
    case Block::Stone:
        return "Stone";
    case Block::StoneBricks:
        return "Stone Bricks";
    case Block::ChiseledStoneBricks:
        return "Chiseled Stone Bricks";
    case Block::Sand:
        return "Sand";
    case Block::Wood:
        return "Wood";
    case Block::StrippedOakLog:
        return "Stripped Oak Log";
    case Block::StrippedJungleLog:
        return "Stripped Jungle Log";
    case Block::StrippedAcaciaLog:
        return "Stripped Acacia Log";
    case Block::StrippedSpruceLog:
        return "Stripped Spruce Log";
    case Block::StrippedBirchLog:
        return "Stripped Birch Log";
    case Block::StrippedCherryLog:
        return "Stripped Cherry Log";
    case Block::StrippedDarkOakLog:
        return "Stripped Dark Oak Log";
    case Block::StrippedMangroveLog:
        return "Stripped Mangrove Log"; // MANGROVE_WOOD
    case Block::StrippedPaleOakLog:
        return "Stripped Pale Oak Log"; // PALE_GARDEN
    case Block::StrippedPaleOakWood:
        return "Stripped Pale Oak Wood"; // PALE_OAK_WOOD
    case Block::Leaves:
        return "Leaves";
    case Block::Deepslate:
        return "Deepslate";
    case Block::CraftingTable:
        return "Crafting Table";
    case Block::AnvilState0:
        return "Anvil";
    case Block::Stonecutter:
        return "Stonecutter";
    case Block::CartographyTable:
        return "Cartography Table"; // CARTOGRAPHY_TABLE
    case Block::Composter:
    case Block::ComposterLevel1:
    case Block::ComposterLevel2:
    case Block::ComposterLevel3:
    case Block::ComposterLevel4:
    case Block::ComposterLevel5:
    case Block::ComposterLevel6:
    case Block::ComposterReady:
        return "Composter"; // COMPOSTER
    case Block::JungleLog:
        return "Jungle Log";
    case Block::JungleLeaves:
        return "Jungle Leaves";
    case Block::AcaciaLog:
        return "Acacia Log";
    case Block::AcaciaLeaves:
        return "Acacia Leaves";
    case Block::Cobblestone:
        return "Cobblestone";
    case Block::CoalOre:
        return "Coal Ore";
    case Block::IronOre:
        return "Iron Ore";
    case Block::DeepslateCoalOre:
        return "Deepslate Coal Ore";
    case Block::DeepslateIronOre:
        return "Deepslate Iron Ore";
    case Block::Gravel:
        return "Gravel";
    case Block::Bedrock:
        return "Bedrock";
    case Block::Air:
        return "";
    case Block::DiamondOre:
        return "Diamond Ore";
    case Block::DeepslateDiamondOre:
        return "Deepslate Diamond Ore";
    case Block::CopperOre:
        return "Copper Ore";
    case Block::DeepslateCopperOre:
        return "Deepslate Copper Ore";
    case Block::GoldOre:
        return "Gold Ore";
    case Block::DeepslateGoldOre:
        return "Deepslate Gold Ore";
    case Block::Granite:
        return "Granite";
    case Block::PolishedGranite:
        return "Polished Granite";
    case Block::PolishedAndesite:
        return "Polished Andesite";
    case Block::PolishedDiorite:
        return "Polished Diorite";
    case Block::Diorite:
        return "Diorite";
    case Block::Andesite:
        return "Andesite";
    case Block::Tuff:
        return "Tuff";
    case Block::ChiseledTuff:
        return "Chiseled Tuff";
    case Block::PolishedTuff:
        return "Polished Tuff";
    case Block::TuffBricks:
        return "Tuff Bricks";
    case Block::ChiseledTuffBricks:
        return "Chiseled Tuff Bricks";
    case Block::LapisOre:
        return "Lapis Lazuli Ore";
    case Block::DeepslateLapisOre:
        return "Deepslate Lapis Lazuli Ore";
    case Block::RedstoneOre:
        return "Redstone Ore";
    case Block::DeepslateRedstoneOre:
        return "Deepslate Redstone Ore";
    case Block::Melon:
        return "Melon";
    case Block::Calcite:
        return "Calcite";
    case Block::DripstoneBlock:
        return "Dripstone Block"; // DRIPSTONE
    case Block::PointedDripstoneUpTip:
        return "Pointed Dripstone"; // DRIPSTONE_ITEM
    case Block::Clay:
        return "Clay"; // SEA_FLOOR
    case Block::Kelp:
        return "Kelp";
    case Block::KelpPlant:
        return "Kelp";
    case Block::DriedKelpBlock:
        return "Dried Kelp Block";
    case Block::MudBlock:
        return "Mud";
    case Block::BrickBlock:
        return "Bricks";
    case Block::FlowerPot:
        return "Flower Pot";
    case Block::BrewingStand:
        return "Brewing Stand"; // BREWING_STAND
    case Block::TubeCoralBlock:
        return "Tube Coral Block";
    case Block::BrainCoralBlock:
        return "Brain Coral Block";
    case Block::BubbleCoralBlock:
        return "Bubble Coral Block";
    case Block::FireCoralBlock:
        return "Fire Coral Block";
    case Block::HornCoralBlock:
        return "Horn Coral Block";
    case Block::TubeCoral:
        return "Tube Coral";
    case Block::BrainCoral:
        return "Brain Coral";
    case Block::BubbleCoral:
        return "Bubble Coral";
    case Block::FireCoral:
        return "Fire Coral";
    case Block::HornCoral:
        return "Horn Coral";
    case Block::TubeCoralFan:
        return "Tube Coral Fan";
    case Block::BrainCoralFan:
        return "Brain Coral Fan";
    case Block::BubbleCoralFan:
        return "Bubble Coral Fan";
    case Block::FireCoralFan:
        return "Fire Coral Fan";
    case Block::HornCoralFan:
        return "Horn Coral Fan";
    case Block::DeadTubeCoralBlock:
        return "Dead Tube Coral Block";
    case Block::DeadBrainCoralBlock:
        return "Dead Brain Coral Block";
    case Block::DeadBubbleCoralBlock:
        return "Dead Bubble Coral Block";
    case Block::DeadFireCoralBlock:
        return "Dead Fire Coral Block";
    case Block::DeadHornCoralBlock:
        return "Dead Horn Coral Block";
    case Block::DeadTubeCoral:
        return "Dead Tube Coral";
    case Block::DeadBrainCoral:
        return "Dead Brain Coral";
    case Block::DeadBubbleCoral:
        return "Dead Bubble Coral";
    case Block::DeadFireCoral:
        return "Dead Fire Coral";
    case Block::DeadHornCoral:
        return "Dead Horn Coral";
    case Block::DeadTubeCoralFan:
        return "Dead Tube Coral Fan";
    case Block::DeadBrainCoralFan:
        return "Dead Brain Coral Fan";
    case Block::DeadBubbleCoralFan:
        return "Dead Bubble Coral Fan";
    case Block::DeadFireCoralFan:
        return "Dead Fire Coral Fan";
    case Block::DeadHornCoralFan:
        return "Dead Horn Coral Fan";
    case Block::Furnace:
        return "Furnace";
    case Block::LitFurnace:
        return "Furnace";
    case Block::Glass:
        return "Glass";
    case Block::Chest:
        return "Chest";
    case Block::CrafterState0:
        return "Crafter"; // CRAFTER
    case Block::HoneyBlock:
        return "Honey Block"; // HONEY_BLOCK
    case Block::CopperBulbState0:
        return "Copper Bulb"; // COPPER_BULB
    case static_cast<Block>(static_cast<int>(Block::CopperBulbState0) + 4):
        return "Exposed Copper Bulb";
    case static_cast<Block>(static_cast<int>(Block::CopperBulbState0) + 8):
        return "Weathered Copper Bulb";
    case static_cast<Block>(static_cast<int>(Block::CopperBulbState0) + 12):
        return "Oxidized Copper Bulb";
    case Block::TripwireHookState0:
        return "Tripwire Hook"; // TRIPWIRE
    case Block::TrappedChest:
        return "Trapped Chest"; // TRAPPED_CHEST
    case Block::TrappedChestOpen:
        return "Trapped Chest";
    case Block::Barrel:
    case Block::BarrelOpen:
        return "Barrel";
    case Block::BedFootNorth:
    case Block::BedFootEast:
    case Block::BedFootSouth:
    case Block::BedFootWest:
    case Block::BedHeadNorth:
    case Block::BedHeadEast:
    case Block::BedHeadSouth:
    case Block::BedHeadWest:
        return "Bed";
    case Block::Snow:
        return "Snow Block";
    case Block::Ice:
        return "Ice";
    case Block::BlueIce:
        return "Blue Ice";
    case Block::PackedIce:
        return "Packed Ice";
    case Block::PowderSnow:
        return "Powder Snow";
    case Block::RawCopperBlock:
        return "Block of Raw Copper";
    case Block::Torch:
        return "Torch";
    case Block::RedstoneBlock:
        return "Redstone Block";
    case Block::LapisBlock:
        return "Lapis Lazuli Block";
    case Block::HayBlock:
        return "Hay Bale"; // HAY_BALE
    case Block::SlimeBlock:
        return "Slime Block"; // SLIME_LOOT
    case Block::OchreFroglight:
        return "Ochre Froglight"; // SLIME_LOOT
    case Block::PearlescentFroglight:
        return "Pearlescent Froglight"; // SLIME_LOOT
    case Block::VerdantFroglight:
        return "Verdant Froglight"; // SLIME_LOOT
    case Block::SnowyGrass:
        return "Snowy Grass Block";
    case Block::Podzol:
        return "Podzol";
    case Block::Mycelium:
        return "Mycelium"; // MUSHROOM_FIELDS
    case Block::CoarseDirt:
        return "Coarse Dirt";
    case Block::SpruceLog:
        return "Spruce Log";
    case Block::SpruceLeaves:
        return "Spruce Leaves";
    case Block::BirchLog:
        return "Birch Log";
    case Block::BirchLeaves:
        return "Birch Leaves";
    case Block::OakPlanks:
        return "Oak Planks";
    case Block::BirchPlanks:
        return "Birch Planks";
    case Block::LeafLitter:
        return "Leaf Litter";
    case Block::Bush:
        return "Bush";
    case Block::LargeFern:
        return "Large Fern";
    case Block::LilyOfTheValley:
        return "Lily of the Valley";
    case Block::PinkTulip:
        return "Pink Tulip";
    case Block::OrangeTulip:
        return "Orange Tulip";
    case Block::WhiteTulip:
        return "White Tulip";
    case Block::Lilac:
        return "Lilac";
    case Block::Peony:
        return "Peony";
    case Block::RoseBush:
        return "Rose Bush";
    case Block::Sunflower:
        return "Sunflower";
    case Block::BeeNest:
        return "Bee Nest";
    case Block::CactusFlower:
        return "Cactus Flower";
    case Block::FireflyBush:
        return "Firefly Bush";
    case Block::SugarCane:
        return "Sugar Cane";
    case Block::SweetBerryBush0:
    case Block::SweetBerryBush1:
    case Block::SweetBerryBush2:
    case Block::SweetBerryBush3:
        return "Sweet Berry Bush";
    case Block::Wildflowers:
        return "Wildflowers";
    case Block::RedMushroom:
        return "Red Mushroom";
    case Block::BrownMushroom:
        return "Brown Mushroom";
    case Block::DarkOakLog:
        return "Dark Oak Log";
    case Block::DarkOakLeaves:
        return "Dark Oak Leaves";
    case Block::MangroveLog:
        return "Mangrove Log";
    case Block::MangroveLeaves:
        return "Mangrove Leaves";
    case Block::MangroveRoots:
        return "Mangrove Roots";
    case Block::MuddyMangroveRoots:
        return "Muddy Mangrove Roots";
    case Block::MangrovePropagule:
        return "Mangrove Propagule";
    case Block::PaleOakLog:
        return "Pale Oak Log"; // PALE_GARDEN
    case Block::PaleOakWood:
        return "Pale Oak Wood"; // PALE_OAK_WOOD
    case Block::PaleOakLeaves:
        return "Pale Oak Leaves";
    case Block::PaleMossBlock:
        return "Pale Moss Block";
    case Block::PaleMossCarpet:
        return "Pale Moss Carpet";
    case Block::PaleHangingMoss:
        return "Pale Hanging Moss";
    case Block::PaleHangingMossTip:
        return "Pale Hanging Moss";
    case Block::ClosedEyeblossom:
        return "Closed Eyeblossom";
    case Block::OpenEyeblossom:
        return "Open Eyeblossom";
    case Block::CreakingHeart: // CREAKING_HEART
    case Block::CreakingHeartDormant:
    case Block::CreakingHeartAwake:
        return "Creaking Heart";
    case Block::DarkOakPlanks:
        return "Dark Oak Planks";
    case Block::SprucePlanks:
        return "Spruce Planks";
    case Block::MangrovePlanks:
        return "Mangrove Planks";
    case Block::CherryPlanks:
        return "Cherry Planks";
    case Block::PaleOakPlanks:
        return "Pale Oak Planks";
    case Block::BambooPlanks:
        return "Bamboo Planks";
    case Block::CrimsonPlanks:
        return "Crimson Planks";
    case Block::WarpedPlanks:
        return "Warped Planks";
    case Block::PoplarPlanks:
        return "Poplar Planks";
    case Block::BrownMushroomBlock:
        return "Brown Mushroom Block";
    case Block::RedMushroomBlock:
        return "Red Mushroom Block";
    case Block::MushroomStem:
        return "Mushroom Stem";
    case Block::MushroomBlockInside:
        return "Mushroom Block Inside";
    case Block::CherryLog:
        return "Cherry Log";
    case Block::CherryLeaves:
        return "Cherry Leaves";
    case Block::Sandstone:
        return "Sandstone";
    case Block::ChiseledSandstone:
        return "Chiseled Sandstone";
    case Block::CutSandstone:
        return "Cut Sandstone";
    case Block::SmoothSandstone:
        return "Smooth Sandstone";
    case Block::RedSandstone:
        return "Red Sandstone";
    case Block::ChiseledRedSandstone:
        return "Chiseled Red Sandstone";
    case Block::CutRedSandstone:
        return "Cut Red Sandstone";
    case Block::CobbledDeepslate:
        return "Cobbled Deepslate";
    case Block::ChiseledDeepslate:
        return "Chiseled Deepslate";
    case Block::PolishedDeepslate:
        return "Polished Deepslate";
    case Block::DeepslateBricks:
        return "Deepslate Bricks";
    case Block::CrackedDeepslateBricks:
        return "Cracked Deepslate Bricks";
    case Block::DeepslateTiles:
        return "Deepslate Tiles";
    case Block::CrackedDeepslateTiles:
        return "Cracked Deepslate Tiles";
    case Block::RedSand:
        return "Red Sand";
    case Block::Terracotta:
        return "Terracotta";
    case Block::OrangeTerracotta:
        return "Orange Terracotta";
    case Block::YellowTerracotta:
        return "Yellow Terracotta";
    case Block::WhiteTerracotta:
        return "White Terracotta";
    case Block::RedTerracotta:
        return "Red Terracotta";
    case Block::BrownTerracotta:
        return "Brown Terracotta";
    case Block::LightGrayTerracotta:
        return "Light Gray Terracotta";
    case Block::MagentaTerracotta:
        return "Magenta Terracotta";
    case Block::LightBlueTerracotta:
        return "Light Blue Terracotta";
    case Block::LimeTerracotta:
        return "Lime Terracotta";
    case Block::PinkTerracotta:
        return "Pink Terracotta";
    case Block::GrayTerracotta:
        return "Gray Terracotta";
    case Block::CyanTerracotta:
        return "Cyan Terracotta";
    case Block::PurpleTerracotta:
        return "Purple Terracotta";
    case Block::BlueTerracotta:
        return "Blue Terracotta";
    case Block::GreenTerracotta:
        return "Green Terracotta";
    case Block::BlackTerracotta:
        return "Black Terracotta";
    case Block::WhiteGlazedTerracotta:
        return "White Glazed Terracotta";
    case Block::OrangeGlazedTerracotta:
        return "Orange Glazed Terracotta";
    case Block::MagentaGlazedTerracotta:
        return "Magenta Glazed Terracotta";
    case Block::LightBlueGlazedTerracotta:
        return "Light Blue Glazed Terracotta";
    case Block::YellowGlazedTerracotta:
        return "Yellow Glazed Terracotta";
    case Block::LimeGlazedTerracotta:
        return "Lime Glazed Terracotta";
    case Block::PinkGlazedTerracotta:
        return "Pink Glazed Terracotta";
    case Block::GrayGlazedTerracotta:
        return "Gray Glazed Terracotta";
    case Block::LightGrayGlazedTerracotta:
        return "Light Gray Glazed Terracotta";
    case Block::CyanGlazedTerracotta:
        return "Cyan Glazed Terracotta";
    case Block::PurpleGlazedTerracotta:
        return "Purple Glazed Terracotta";
    case Block::BlueGlazedTerracotta:
        return "Blue Glazed Terracotta";
    case Block::BrownGlazedTerracotta:
        return "Brown Glazed Terracotta";
    case Block::GreenGlazedTerracotta:
        return "Green Glazed Terracotta";
    case Block::RedGlazedTerracotta:
        return "Red Glazed Terracotta";
    case Block::BlackGlazedTerracotta:
        return "Black Glazed Terracotta";
    case Block::MossyCobblestone:
        return "Mossy Cobblestone";
    case Block::CryingObsidian:
        return "Crying Obsidian";
    case Block::QuartzBlock:
        return "Quartz Block";
    case Block::PolishedBlackstoneBricks:
        return "Polished Blackstone Bricks";
    case Block::Basalt:
        return "Basalt";
    case Block::MudBrick:
        return "Mud Brick";
    case Block::CrackedPolishedBlackStoneBrick:
        return "Cracked Polished Blackstone Brick";
    case Block::GoldBlock:
        return "Gold Block";
    case Block::BoneBlock:
        return "Bone Block";
    case Block::GildedBlackstone:
        return "Gilded Blackstone";
    case Block::ReinforcedDeepslate:
        return "Reniforced Deepslate";
    case Block::SouldSand:
        return "Soul Sand";
    case Block::PackedMud:
        return "Packed Mud";
    case Block::glowstone:
        return "Glowstone";
    case Block::CrackedStoneBrick:
        return "Cracked Stone Brick";
    case Block::MossyStoneBrick:
        return "Mossy Stone Brick";
    case Block::PolishedBasalt:
        return "Polished Basalt";
    case Block::ChiseldPolishedBlackstone:
        return "Chiseled Polished Blackstone";
    case Block::WaxedCopperBlock:
        return "Waxed Copper Block";
    case Block::WaxedOxidizedCopper:
        return "Waxed Oxidized Copper";
    case Block::WaxedOxidizedCutCopper:
        return "Waxed Oxidized Cut Copper";
    case Block::WaxedCutCopper:
        return "Waxed Cut Copper";
    case Block::Sulfer:
        return "Sulfeer";
    case Block::Cinnabar:
        return "Cinnabar";
    case Block::WaxedOxidizedCutCopperStairs:
        return "Waxed Oxidized Cut Copper Stairs";
    case Block::WaxedChiseledCopper:
        return "Waxed Chiseled Copper";
    case Block::RedPopularLeaves:
        return "Red Popular Leaves";
    case Block::PoplarLog:
        return "Poplar Log";
    case Block::PotentSulfer:
        return "Potent Sulfer";
    case Block::SmitingTable:
    case Block::SmithingTable:
        return "Smithing Table";
    case Block::SmoothQuartz:
        return "Smooth Quartz";
    case Block::EmeraldOre:
        return "Emerald Ore";
    case Block::DeepslateEmeraldOre:
        return "Deepslate Emerald Ore";
    case Block::EmeraldBlock:
        return "Block of Emerald";
    case Block::RawGoldBlock:
        return "Block of Raw Gold";
    case Block::SmoothRedSandstone:
        return "Smooth Red Sandstone";
    case Block::InfestedStone:
        return "Infested Stone";
    case Block::InfestedCobblestone:
        return "Infested Cobblestone";
    case Block::InfestedStoneBricks:
        return "Infested Stone Bricks";
    case Block::InfestedMossyStoneBricks:
        return "Infested Mossy Stone Bricks";
    case Block::InfestedCrackedStoneBricks:
        return "Infested Cracked Stone Bricks";
    case Block::InfestedChiseledStoneBricks:
        return "Infested Chiseled Stone Bricks";
    case Block::InfestedDeepslate:
        return "Infested Deepslate";
    case Block::OakWood:
        return "Oak Wood";
    case Block::SpruceWood:
        return "Spruce Wood";
    case Block::BirchWood:
        return "Birch Wood";
    case Block::JungleWood:
        return "Jungle Wood";
    case Block::DarkOakWood:
        return "Dark Oak Wood";
    case Block::MangroveWood:
        return "Mangrove Wood";
    case Block::CherryWood:
        return "Cherry Wood";
    case Block::BambooBlock:
        return "Block of Bamboo";
    case Block::StrippedBambooBlock:
        return "Block of Stripped Bamboo";
    case Block::StrippedOakWood:
        return "Stripped Oak Wood";
    case Block::StrippedSpruceWood:
        return "Stripped Spruce Wood";
    case Block::StrippedBirchWood:
        return "Stripped Birch Wood";
    case Block::StrippedJungleWood:
        return "Stripped Jungle Wood";
    case Block::StrippedDarkOakWood:
        return "Stripped Dark Oak Wood";
    case Block::StrippedMangroveWood:
        return "Stripped Mangrove Wood";
    case Block::StrippedCherryWood:
        return "Stripped Cherry Wood";
    case Block::Jukebox:
        return "Jukebox";
    case Block::Lodestone:
        return "Lodestone";
    case Block::SoulSoil:
        return "SoulSoil";
    case Block::WarpedNylium:
        return "WarpedNylium";
    case Block::WarpedWartBlock:
        return "WarpedWartBlock";
    case Block::Shroomlight:
        return "Shroomlight";
    case Block::CrimsonNylium:
        return "CrimsonNylium";
    case Block::NetherWartBlock:
        return "NetherWartBlock";
    case Block::AncientDebris:
        return "AncientDebris";
    case Block::MagmaBlock:
        return "Magma Block";
    case Block::CrimsonFungus:
        return "Crimson Fungus";
    case Block::WarpedFungus:
        return "Warped Fungus";
    case Block::CrimsonRoots:
        return "Crimson Roots";
    case Block::WarpedRoots:
        return "Warped Roots";
    case Block::NetherSprouts:
        return "Nether Sprouts";
    case Block::LadderNorth: // LADDER
        return "Ladder";
    case Block::TwistingVines:
        return "Twisting Vines";
    case Block::NetherBricks:
        return "NetherBricks";
    default:
        break;
    }
    if (isConcreteBlock(block)) {
        static const char* const names[] = {
            "White Concrete",      "Orange Concrete", "Magenta Concrete", "Light Blue Concrete",
            "Yellow Concrete",     "Lime Concrete",   "Pink Concrete",    "Gray Concrete",
            "Light Gray Concrete", "Cyan Concrete",   "Purple Concrete",  "Blue Concrete",
            "Brown Concrete",      "Green Concrete",  "Red Concrete",     "Black Concrete"};
        return names[concreteColorIndex(block)];
    }
    if (isConcretePowderBlock(block)) {
        static const char* const names[] = {
            "White Concrete Powder",      "Orange Concrete Powder", "Magenta Concrete Powder",
            "Light Blue Concrete Powder", "Yellow Concrete Powder", "Lime Concrete Powder",
            "Pink Concrete Powder",       "Gray Concrete Powder",   "Light Gray Concrete Powder",
            "Cyan Concrete Powder",       "Purple Concrete Powder", "Blue Concrete Powder",
            "Brown Concrete Powder",      "Green Concrete Powder",  "Red Concrete Powder",
            "Black Concrete Powder"};
        return names[concreteColorIndex(block)];
    }
    // CARPETS
    if (isCarpetBlock(block)) {
        static const char* const names[] = {
            "White Carpet",      "Orange Carpet", "Magenta Carpet", "Light Blue Carpet",
            "Yellow Carpet",     "Lime Carpet",   "Pink Carpet",    "Gray Carpet",
            "Light Gray Carpet", "Cyan Carpet",   "Purple Carpet",  "Blue Carpet",
            "Brown Carpet",      "Green Carpet",  "Red Carpet",     "Black Carpet"};
        return names[carpetColorIndex(block)];
    }
    // STAINED_GLASS
    if (isStainedGlassBlock(block)) {
        static const char* const names[] = {"White Stained Glass", "Light Gray Stained Glass",
                                            "Black Stained Glass", "Brown Stained Glass"};
        return names[stainedGlassColorIndex(block)];
    }
    return "Unknown Item";
}

bool shouldDisplayStackCount(int count) {
    return count > 1;
}

bool Inventory::validStack(ItemStack stack) {
    const bool hasExtraEnchantment =
        std::any_of(stack.extraEnchantments.begin(), stack.extraEnchantments.end(),
                    [](std::uint8_t level) { return level != 0; });
    if (!validEnchantmentLevels(stack.extraEnchantments) || stack.unbreakingLevel > 3 ||
        stack.efficiencyLevel > 5 ||
        (!enchantableStack(stack) && (stack.unbreakingLevel != 0 || stack.mending)) ||
        (!stack.isTool() && !(stack.isCraftItem() && stack.craftItem == CraftItem::EnchantedBook) &&
         stack.efficiencyLevel != 0) ||
        (!enchantableStack(stack) && hasExtraEnchantment)) {
        return false;
    }
    if (stack.isArmor()) {
        const int maximumDurability = armorMaximumDurability(stack.armor);
        return isValidArmorType(stack.armor) && stack.type == Block::Air &&
               stack.tool == ToolType::None && stack.craftItem == CraftItem::None &&
               stack.count == 1 &&
               (stack.durability == 0 ||
                (stack.durability > 0 && stack.durability <= maximumDurability));
    }
    if (stack.isCraftItem()) {
        const bool durableFlintAndSteel = stack.craftItem == CraftItem::FlintAndSteel &&
                                          stack.count == 1 && stack.durability >= 0 &&
                                          stack.durability <= 64;
        // BOW_PICKUP_DURABILITY: a bow is valid with 0..384 (a lone bow) or with 0 (an old stack)
        const bool durableBow =
            stack.craftItem == CraftItem::Bow &&
            ((stack.count == 1 && stack.durability >= 0 && stack.durability <= 384) ||
             stack.durability == 0);
        return stack.tool == ToolType::None && stack.type == Block::Air &&
               (stack.craftItem == CraftItem::FlintAndSteel
                    ? durableFlintAndSteel
                    : (stack.craftItem == CraftItem::Bow
                           ? durableBow
                           : (stack.craftItem == CraftItem::FilledMap // MAPS
                                  ? stack.durability > 0
                                  : stack.durability == 0))) &&
               stack.count > 0 && stack.count <= craftItemStackLimit(stack.craftItem) &&
               isValidCraftItem(stack.craftItem);
    }
    if (stack.isTool()) {
        const ToolDefinition* definition = toolDefinition(stack.tool);
        return definition != nullptr && stack.type == Block::Air &&
               stack.craftItem == CraftItem::None && stack.count == 1 && stack.durability > 0 &&
               stack.durability <= definition->maximumDurability;
    }
    return stack.type == Block::Air
               ? stack.count == 0 && stack.durability == 0 && stack.craftItem == CraftItem::None
               : isValidBlock(stack.type) && stack.count > 0 && stack.count <= MaximumStackSize &&
                     stack.durability == 0 && stack.tool == ToolType::None &&
                     stack.craftItem == CraftItem::None;
}

const ItemStack& Inventory::slot(std::size_t index) const {
    static const ItemStack empty{};
    return index < SlotCount ? slots[index] : empty;
}

bool Inventory::setSlot(std::size_t index, ItemStack stack) {
    if (index >= SlotCount || !validStack(stack))
        return false;
    if (stack.isArmor() && stack.durability == 0) {
        stack.durability = armorMaximumDurability(stack.armor);
    }
    if (stack.isCraftItem() && stack.craftItem == CraftItem::FlintAndSteel &&
        stack.durability == 0) {
        stack.durability = 64;
    }
    if (stack.isCraftItem() && stack.craftItem == CraftItem::Bow // BOW_PICKUP_DURABILITY
        && stack.count == 1 && stack.durability == 0) {
        stack.durability = 384;
    }
    slots[index] = stack;
    return true;
}
const ItemStack& Inventory::equippedArmor(ArmorSlot slot) const {
    static const ItemStack empty{};
    const auto index = static_cast<std::size_t>(slot);
    return index < ArmorSlotCount ? equipped[index] : empty;
}

bool Inventory::setEquippedArmor(ArmorSlot slot, ItemStack stack) {
    const auto index = static_cast<std::size_t>(slot);

    if (index >= ArmorSlotCount)
        return false;

    if (!stack.empty()) {
        if (!validStack(stack) || !stack.isArmor() || armorSlotFor(stack.armor) != slot) {
            return false;
        }
    } else if (!Inventory::validStack(stack)) {
        return false;
    }

    if (stack.isArmor() && stack.durability == 0) {
        stack.durability = armorMaximumDurability(stack.armor);
    }
    equipped[index] = stack;
    return true;
}

bool Inventory::equipCarried(ArmorSlot slot, ItemStack& carried) {
    const auto index = static_cast<std::size_t>(slot);
    if (index >= ArmorSlotCount)
        return false;

    if (carried.empty()) {
        if (equipped[index].empty())
            return false;
        carried = equipped[index];
        equipped[index] = {};
        return true;
    }

    if (!validStack(carried) || !carried.isArmor() || !isValidArmorType(carried.armor) ||
        armorSlotFor(carried.armor) != slot) {
        return false;
    }
    if (carried.durability == 0) {
        carried.durability = armorMaximumDurability(carried.armor);
    }

    std::swap(equipped[index], carried);
    return true;
}

bool Inventory::quickEquip(std::size_t slotIndex) {
    if (slotIndex >= SlotCount)
        return false;
    ItemStack& from = slots[slotIndex];
    if (!from.isArmor() || !isValidArmorType(from.armor))
        return false;

    const auto index = static_cast<std::size_t>(armorSlotFor(from.armor));
    std::swap(equipped[index], from);
    return true;
}

bool Inventory::quickUnequip(ArmorSlot slot) {
    const auto index = static_cast<std::size_t>(slot);
    if (index >= ArmorSlotCount || equipped[index].empty())
        return false;

    ItemStack piece = equipped[index];
    if (!insertStack(*this, piece))
        return false; // inventory full
    equipped[index] = {};
    return true;
}

int Inventory::add(Block type, int count) {
    if (isRailBlock(type))
        type = railBlock(railKind(type), 0, false); // RAILS: block states share item stacks
    if (isComposterBlock(type))
        type = Block::Composter;
    if (isBarrelBlock(type))
        type = Block::Barrel;
    if (!isValidBlock(type) || count <= 0)
        return count;
    // Placeable "device" blocks live in the inventory as craft items, so crafted and
    // picked-up copies stack together.
    if (type == Block::CraftingTable)
        return add(CraftItem::CraftingTable, count);
    if (type == Block::Furnace)
        return add(CraftItem::Furnace, count);
    if (type == Block::Chest)
        return add(CraftItem::Chest, count);
    if (type == Block::BrewingStand)
        return add(CraftItem::BrewingStand, count); // BREWING_STAND
    if (redstone::isHopper(type))
        return add(CraftItem::Hopper, count); // HOPPER_BLOCK
    int remaining = count;
    const int limit = isBannerBlock(type) ? 16 : MaximumStackSize; // STACK_LIMIT
    for (ItemStack& stack : slots) {
        if (stack.type != type || stack.count >= limit)
            continue;
        const int moved = std::min(remaining, limit - stack.count);
        stack.count += moved;
        remaining -= moved;
        if (remaining == 0)
            return 0;
    }
    for (ItemStack& stack : slots) {
        if (!stack.empty())
            continue;
        const int moved = std::min(remaining, limit);
        stack = {type, moved};
        remaining -= moved;
        if (remaining == 0)
            return 0;
    }
    return remaining;
}

int Inventory::add(CraftItem type, int count) {
    if (!isValidCraftItem(type) || count <= 0) {
        return count;
    }
    if (type ==
        CraftItem::Bow) { // BOW_PICKUP_DURABILITY: every bow is its own stack with durability
        int remainingBows = count;
        while (remainingBows > 0 && addBow()) {
            --remainingBows;
        }
        return remainingBows;
    }
    if (type == CraftItem::FlintAndSteel) {
        int remaining = count;
        while (remaining > 0 && addFlintAndSteel()) {
            --remaining;
        }
        return remaining;
    }
    const int stackLimit = craftItemStackLimit(type);
    int remaining = count;
    for (ItemStack& stack : slots) {
        if (stack.craftItem != type || stack.count >= stackLimit)
            continue;
        const int moved = std::min(remaining, stackLimit - stack.count);
        stack.count += moved;
        remaining -= moved;
        if (remaining == 0)
            return 0;
    }
    for (ItemStack& stack : slots) {
        if (!stack.empty())
            continue;
        const int moved = std::min(remaining, stackLimit);
        stack = {Block::Air, moved, ToolType::None, 0, type};
        remaining -= moved;
        if (remaining == 0)
            return 0;
    }
    return remaining;
}

bool Inventory::addTool(ToolType tool) {
    const ToolDefinition* definition = toolDefinition(tool);
    return definition != nullptr && addTool(tool, definition->maximumDurability);
}

bool Inventory::addTool(ToolType tool, int durability) {
    const ToolDefinition* definition = toolDefinition(tool);
    if (definition == nullptr || durability <= 0 || durability > definition->maximumDurability)
        return false;
    for (ItemStack& stack : slots) {
        if (!stack.empty())
            continue;
        stack = {Block::Air, 1, tool, durability};
        return true;
    }
    return false;
}

bool Inventory::addFlintAndSteel(int durability) {
    if (durability <= 0 || durability > 64)
        return false;
    for (ItemStack& stack : slots) {
        if (!stack.empty())
            continue;
        stack = {Block::Air, 1, ToolType::None, durability, CraftItem::FlintAndSteel};
        return true;
    }
    return false;
}

bool Inventory::addBow(int durability) { // BOW_PICKUP_DURABILITY
    if (durability <= 0 || durability > 384)
        return false;
    for (ItemStack& stack : slots) {
        if (!stack.empty())
            continue;
        stack = {Block::Air, 1, ToolType::None, durability, CraftItem::Bow};
        return true;
    }
    return false;
}

bool Inventory::damageBow(std::size_t index) { // BOW_PICKUP_DURABILITY
    if (index >= SlotCount || !slots[index].isCraftItem() ||
        slots[index].craftItem != CraftItem::Bow || slots[index].count < 1) {
        return false;
    }
    if (slots[index].count > 1)
        return true; // an old stack of bows: no wear
    if (slots[index].durability <= 0)
        slots[index].durability = 384; // an old bow: full
    if (losesDurability(slots[index].unbreakingLevel) && --slots[index].durability == 0) {
        slots[index] = {};
    }
    return true;
}

bool Inventory::addArmor(ArmorType armor) {
    if (!isValidArmorType(armor))
        return false;
    return addArmor(
        {Block::Air, 1, ToolType::None, armorMaximumDurability(armor), CraftItem::None, armor});
}

bool Inventory::addArmor(ItemStack armorStack) {
    if (!validStack(armorStack) || !armorStack.isArmor()) {
        return false;
    }
    if (armorStack.durability == 0) {
        armorStack.durability = armorMaximumDurability(armorStack.armor);
    }
    for (ItemStack& stack : slots) {
        if (!stack.empty())
            continue;
        stack = armorStack;
        return true;
    }
    return false;
}

bool Inventory::damageTool(std::size_t index, ToolType expectedTool, int amount) {
    if (index >= SlotCount || !slots[index].isTool() || slots[index].tool != expectedTool ||
        slots[index].durability <= 0 || amount <= 0) {
        return false;
    }
    int lost = 0;
    for (int point = 0; point < amount; ++point) {
        if (losesDurability(slots[index].unbreakingLevel))
            ++lost;
    }
    slots[index].durability = std::max(0, slots[index].durability - lost);
    if (slots[index].durability == 0)
        slots[index] = {};
    return true;
}

bool Inventory::damageFlintAndSteel(std::size_t index) {
    if (index >= SlotCount || !slots[index].isCraftItem() ||
        slots[index].craftItem != CraftItem::FlintAndSteel || slots[index].count != 1 ||
        slots[index].durability <= 0) {
        return false;
    }
    if (losesDurability(slots[index].unbreakingLevel) && --slots[index].durability == 0) {
        slots[index] = {};
    }
    return true;
}

bool Inventory::damageArmor(std::size_t index, ArmorType expectedArmor, int amount) {
    if (index >= SlotCount || !slots[index].isArmor() || slots[index].armor != expectedArmor ||
        slots[index].durability <= 0 || amount <= 0) {
        return false;
    }
    int lost = 0;
    for (int point = 0; point < amount; ++point) {
        if (losesDurability(slots[index].unbreakingLevel))
            ++lost;
    }
    slots[index].durability = std::max(0, slots[index].durability - lost);
    if (slots[index].durability == 0)
        slots[index] = {};
    return true;
}

bool Inventory::setEnchantments(std::size_t index, int unbreakingLevel, bool hasMending) {
    if (index >= SlotCount || unbreakingLevel < 0 || unbreakingLevel > 3 ||
        !enchantableStack(slots[index])) {
        return false;
    }
    slots[index].unbreakingLevel = static_cast<std::uint8_t>(unbreakingLevel);
    slots[index].mending = hasMending;
    return true;
}

bool Inventory::setEfficiencyLevel(std::size_t index, int efficiencyLevel) {
    if (index >= SlotCount ||
        (!slots[index].isTool() &&
         !(slots[index].isCraftItem() && slots[index].craftItem == CraftItem::EnchantedBook)) ||
        efficiencyLevel < 0 || efficiencyLevel > 5) {
        return false;
    }
    slots[index].efficiencyLevel = static_cast<std::uint8_t>(efficiencyLevel);
    return true;
}

int Inventory::repairMendingItems(int experiencePoints) {
    if (experiencePoints <= 0)
        return 0;
    int spent = 0;
    const auto repair = [&spent, experiencePoints](ItemStack& stack, int maximum) {
        if (!stack.mending || stack.durability <= 0)
            return;
        while (spent < experiencePoints && stack.durability < maximum) {
            stack.durability = std::min(maximum, stack.durability + 2);
            ++spent;
        }
    };
    for (ItemStack& stack : slots) {
        if (stack.isTool()) {
            const ToolDefinition* definition = toolDefinition(stack.tool);
            if (definition != nullptr)
                repair(stack, definition->maximumDurability);
        } else if (stack.isArmor()) {
            repair(stack, armorMaximumDurability(stack.armor));
        } else if (stack.isCraftItem() && stack.craftItem == CraftItem::FlintAndSteel) {
            repair(stack, 64);
        } else if (stack.isCraftItem() &&
                   stack.craftItem == CraftItem::Bow) { // BOW_PICKUP_DURABILITY
            repair(stack, 384);
        }
        if (spent >= experiencePoints)
            return spent;
    }
    for (ItemStack& stack : equipped) {
        if (stack.isArmor())
            repair(stack, armorMaximumDurability(stack.armor));
        if (spent >= experiencePoints)
            break;
    }
    return spent;
}

bool Inventory::damageEquippedArmor(int amount) {
    if (amount <= 0)
        return false;
    bool damaged = false;
    for (ItemStack& stack : equipped) {
        if (!stack.isArmor() || stack.durability <= 0)
            continue;
        int lost = 0;
        for (int point = 0; point < amount; ++point) {
            if (losesDurability(stack.unbreakingLevel))
                ++lost;
        }
        stack.durability = std::max(0, stack.durability - lost);
        if (stack.durability == 0)
            stack = {};
        damaged = true;
    }
    return damaged;
}

bool Inventory::remove(std::size_t index, int count) {
    if (index >= SlotCount || count <= 0 || slots[index].empty() || slots[index].count < count) {
        return false;
    }
    if (slots[index].isTool() || slots[index].isArmor()) {
        if (count != 1)
            return false;
        slots[index] = {};
        return true;
    }
    slots[index].count -= count;
    if (slots[index].count == 0)
        slots[index] = {};
    return true;
}

int Inventory::remove(Block type, int count) {
    if (!isValidBlock(type) || count <= 0)
        return 0;
    int remaining = count;
    for (std::size_t i = 0; i < SlotCount && remaining > 0; ++i) {
        if (slots[i].type != type)
            continue;
        const int removed = std::min(remaining, slots[i].count);
        slots[i].count -= removed;
        remaining -= removed;
        if (slots[i].count == 0)
            slots[i] = {};
    }
    return count - remaining;
}

int Inventory::remove(CraftItem type, int count) {
    if (!isValidCraftItem(type) || count <= 0)
        return 0;
    int remaining = count;
    for (ItemStack& stack : slots) {
        if (stack.craftItem != type)
            continue;
        const int removed = std::min(remaining, stack.count);
        stack.count -= removed;
        remaining -= removed;
        if (stack.count == 0)
            stack = {};
        if (remaining == 0)
            break;
    }
    return count - remaining;
}

int Inventory::count(Block type) const {
    int total = 0;
    for (const ItemStack& stack : slots) {
        if (stack.type == type && !stack.isTool() && !stack.isCraftItem()) {
            total += stack.count;
        }
    }
    return total;
}

int Inventory::count(CraftItem type) const {
    int total = 0;
    for (const ItemStack& stack : slots) {
        if (stack.craftItem == type)
            total += stack.count;
    }
    return total;
}

bool Inventory::selectHotbar(std::size_t index) {
    if (index >= HotbarSlotCount)
        return false;
    selected = index;
    return true;
}

bool Inventory::transfer(std::size_t source, std::size_t destination) {
    if (source >= SlotCount || destination >= SlotCount || source == destination ||
        slots[source].empty()) {
        return false;
    }
    ItemStack& from = slots[source];
    ItemStack& to = slots[destination];
    if (from.isTool() || to.isTool() || from.isArmor() || to.isArmor()) {
        std::swap(from, to);
        return true;
    }
    if (to.empty()) {
        std::swap(from, to);
        return true;
    }
    const bool sameBlock = !from.isCraftItem() && !to.isCraftItem() && !from.isTool() &&
                           !to.isTool() && Inventory::isValidBlock(from.type) &&
                           from.type == to.type;
    const bool sameCraftItem = from.isCraftItem() && to.isCraftItem() &&
                               from.craftItem == to.craftItem &&
                               craftItemStackLimit(from.craftItem) > 1;
    const int stackLimit = sameBlock       ? itemStackLimit(from)
                           : sameCraftItem ? craftItemStackLimit(from.craftItem)
                                           : 0;
    if ((sameBlock || sameCraftItem) && to.count < stackLimit) {
        const int moved = std::min(from.count, stackLimit - to.count);
        to.count += moved;
        from.count -= moved;
        if (from.count == 0)
            from = {};
        return moved > 0;
    }
    if (!sameBlock && !sameCraftItem) {
        std::swap(from, to);
        return true;
    }
    return false;
}

bool stacksMerge(const ItemStack& a, const ItemStack& b) {
    return !a.empty() && !b.empty() && !a.isTool() && !b.isTool() && !a.isArmor() && !b.isArmor() &&
           a.craftItem != CraftItem::FlintAndSteel && b.craftItem != CraftItem::FlintAndSteel &&
           a.craftItem != CraftItem::Bow && b.craftItem != CraftItem::Bow // BOW_PICKUP_DURABILITY
           && (!a.isCraftItem() || craftItemStackLimit(a.craftItem) > 1) &&
           (!b.isCraftItem() || craftItemStackLimit(b.craftItem) > 1) && a.type == b.type &&
           a.craftItem == b.craftItem;
}

bool placeCarried(ItemStack& target, ItemStack& carried) {
    if (carried.empty()) {
        if (target.empty())
            return false;
        carried = target;
        target = {};
        return true;
    }
    if (target.empty()) {
        target = carried;
        carried = {};
        return true;
    }
    if (stacksMerge(target, carried)) {
        const int stackLimit = itemStackLimit(target);
        const int moved = std::min(carried.count, stackLimit - target.count);
        if (moved <= 0)
            return false;
        target.count += moved;
        carried.count -= moved;
        if (carried.count == 0)
            carried = {};
        return true;
    }
    std::swap(target, carried);
    return true;
}

bool splitCarried(ItemStack& target, ItemStack& carried) {
    if (carried.empty()) {
        if (target.empty())
            return false;
        if (target.isTool() || target.isArmor() ||
            (target.isCraftItem() && craftItemStackLimit(target.craftItem) == 1) ||
            target.count <= 1) {
            carried = target;
            target = {};
            return true;
        }
        const int half = (target.count + 1) / 2;
        carried = target;
        carried.count = half;
        target.count -= half;
        return true;
    }
    if (carried.isTool() || carried.isArmor() ||
        (carried.isCraftItem() && craftItemStackLimit(carried.craftItem) == 1)) {
        return placeCarried(target, carried);
    }
    if (target.empty()) {
        target = carried;
        target.count = 1;
        if (--carried.count == 0)
            carried = {};
        return true;
    }
    if (stacksMerge(target, carried)) {
        if (target.count >= itemStackLimit(target))
            return false;
        ++target.count;
        if (--carried.count == 0)
            carried = {};
        return true;
    }
    std::swap(target, carried);
    return true;
}

bool insertStack(Inventory& inventory, ItemStack& stack) {
    if (stack.empty())
        return true;
    if (stack.isTool()) {
        if (!inventory.addTool(stack.tool, stack.durability))
            return false;
        stack = {};
        return true;
    }
    if (stack.isArmor()) {
        if (!inventory.addArmor(stack))
            return false;
        stack = {};
        return true;
    }
    if (stack.isCraftItem() && stack.craftItem == CraftItem::Bow && stack.count == 1 &&
        stack.durability > 0) { // BOW_PICKUP_DURABILITY
        if (!inventory.addBow(stack.durability))
            return false;
        stack = {};
        return true;
    }
    if (stack.isCraftItem() && stack.craftItem == CraftItem::FlintAndSteel) {
        if (!inventory.addFlintAndSteel(stack.durability))
            return false;
        stack = {};
        return true;
    }
    const int remainder = stack.isCraftItem() ? inventory.add(stack.craftItem, stack.count)
                                              : inventory.add(stack.type, stack.count);
    stack.count = remainder;
    if (remainder == 0)
        stack = {};
    return remainder == 0;
}

bool Inventory::moveCarried(std::size_t destination, ItemStack& carried) {
    if (destination >= SlotCount || !validStack(carried))
        return false;
    return placeCarried(slots[destination], carried);
}

bool Inventory::moveCarriedSplit(std::size_t destination, ItemStack& carried) {
    if (destination >= SlotCount || !validStack(carried))
        return false;
    return splitCarried(slots[destination], carried);
}

bool Inventory::quickMove(std::size_t source) {
    if (source >= SlotCount || slots[source].empty())
        return false;
    const bool fromMain = source < MainSlotCount;
    const std::size_t first = fromMain ? MainSlotCount : 0;
    const std::size_t last = fromMain ? SlotCount : MainSlotCount;
    ItemStack& from = slots[source];
    bool moved = false;
    if (!from.isTool()) {
        for (std::size_t i = first; i < last && !from.empty(); ++i) {
            if (!stacksMerge(slots[i], from) || slots[i].count >= itemStackLimit(from))
                continue;
            const int amount = std::min(from.count, itemStackLimit(from) - slots[i].count);
            slots[i].count += amount;
            from.count -= amount;
            moved = true;
            if (from.count == 0)
                from = {};
        }
    }
    for (std::size_t i = first; i < last && !from.empty(); ++i) {
        if (!slots[i].empty())
            continue;
        slots[i] = from;
        from = {};
        moved = true;
    }
    return moved;
}

bool Inventory::collectToCarried(ItemStack& carried) {
    if (carried.empty() || carried.isTool() || carried.isArmor() ||
        (carried.isCraftItem() && craftItemStackLimit(carried.craftItem) == 1) ||
        !validStack(carried))
        return false;
    bool collected = false;
    for (int pass = 0; pass < 2; ++pass) {
        for (ItemStack& stack : slots) {
            if (carried.count >= itemStackLimit(carried))
                return collected;
            if (!stacksMerge(stack, carried))
                continue;
            const bool full = stack.count >= MaximumStackSize;
            if ((pass == 0) == full)
                continue;
            const int stackLimit = itemStackLimit(carried);
            const int amount = std::min(stack.count, stackLimit - carried.count);
            carried.count += amount;
            stack.count -= amount;
            if (stack.count == 0)
                stack = {};
            collected = true;
        }
    }
    return collected;
}

bool Inventory::swapWithHotbar(std::size_t slotIndex, std::size_t hotbarIndex) {
    const std::size_t other = MainSlotCount + hotbarIndex;
    if (slotIndex >= SlotCount || hotbarIndex >= HotbarSlotCount || slotIndex == other ||
        (slots[slotIndex].empty() && slots[other].empty()))
        return false;
    std::swap(slots[slotIndex], slots[other]);
    return true;
}

bool Inventory::takeFromSlot(std::size_t index, bool wholeStack, ItemStack& taken) {
    if (index >= SlotCount || slots[index].empty())
        return false;
    ItemStack& stack = slots[index];
    if (wholeStack || stack.isTool() || stack.count <= 1) {
        taken = stack;
        stack = {};
        return true;
    }
    taken = stack;
    taken.count = 1;
    --stack.count;
    return true;
}

bool moveOneCarried(ItemStack& target, ItemStack& carried) {
    if (carried.empty()) {
        if (target.empty())
            return false;
        carried = target;
        target = {};
        return true;
    }
    if (carried.isTool() || carried.isArmor() ||
        (carried.isCraftItem() && craftItemStackLimit(carried.craftItem) == 1)) {
        if (!target.empty())
            std::swap(target, carried);
        else {
            target = carried;
            carried = {};
        }
        return true;
    }

    const bool compatible = stacksMerge(target, carried);
    if (target.empty()) {
        target = carried;
        target.count = 1;
        --carried.count;
        if (carried.count == 0)
            carried = {};
        return true;
    }
    const int stackLimit = itemStackLimit(target);
    if (compatible && target.count < stackLimit) {
        ++target.count;
        --carried.count;
        if (carried.count == 0)
            carried = {};
        return true;
    }
    if (carried.count != 1)
        return false;
    std::swap(target, carried);
    return true;
}

bool Inventory::moveCarriedOne(std::size_t destination, ItemStack& carried) {
    return destination < SlotCount && validStack(carried) &&
           moveOneCarried(slots[destination], carried);
}

const char* itemDisplayName(const ItemStack& item) {
    if (item.isArmor())
        return armorDisplayName(item.armor);
    if (item.isTool())
        return toolDisplayName(item.tool);
    if (item.isCraftItem())
        return craftItemDisplayName(item.craftItem);
    return blockDisplayName(item.type);
}
const char* armorDisplayName(ArmorType armor) {
    switch (armor) {
    case ArmorType::IronHelmet:
        return "Iron Helmet";
    case ArmorType::IronChestplate:
        return "Iron Chestplate";
    case ArmorType::IronLeggings:
        return "Iron Leggings";
    case ArmorType::IronBoots:
        return "Iron Boots";
    case ArmorType::DiamondHelmet:
        return "Diamond Helmet";
    case ArmorType::DiamondChestplate:
        return "Diamond Chestplate";
    case ArmorType::DiamondLeggings:
        return "Diamond Leggings";
    case ArmorType::DiamondBoots:
        return "Diamond Boots";
    case ArmorType::LeatherHelmet:
        return "Leather Helmet";
    case ArmorType::LeatherChestplate:
        return "Leather Tunic";
    case ArmorType::LeatherLeggings:
        return "Leather Pants";
    case ArmorType::LeatherBoots:
        return "Leather Boots";
    case ArmorType::GoldHelmet:
        return "Golden Helmet";
    case ArmorType::GoldChestplate:
        return "Golden Chestplate";
    case ArmorType::GoldLeggings:
        return "Golden Leggings";
    case ArmorType::GoldBoots:
        return "Golden Boots";
    case ArmorType::ChainmailHelmet:
        return "Chainmail Helmet";
    case ArmorType::ChainmailChestplate:
        return "Chainmail Chestplate";
    case ArmorType::ChainmailLeggings:
        return "Chainmail Leggings";
    case ArmorType::ChainmailBoots:
        return "Chainmail Boots";
    case ArmorType::NetheriteHelmet:
        return "Netherite Helmet";
    case ArmorType::NetheriteChestplate:
        return "Netherite Chestplate";
    case ArmorType::NetheriteLeggings:
        return "Netherite Leggings";
    case ArmorType::NetheriteBoots:
        return "Netherite Boots";
    case ArmorType::TurtleShell:
        return "Turtle Shell";
    case ArmorType::CopperHelmet:
        return "Copper Helmet";
    case ArmorType::CopperChestplate:
        return "Copper Chestplate";
    case ArmorType::CopperLeggings:
        return "Copper Leggings";
    case ArmorType::CopperBoots:
        return "Copper Boots";
    case ArmorType::None:
        return "";
    }
    return "";
}
const char* craftItemDisplayName(CraftItem item) {
    switch (item) {
    case CraftItem::WoodenPlanks:
        return "Wooden Planks";
    case CraftItem::Stick:
        return "Sticks";
    case CraftItem::CraftingTable:
        return "Crafting Table";
    case CraftItem::Chest:
        return "Chest";
    case CraftItem::JunglePlanks:
        return "Jungle Planks";
    case CraftItem::AcaciaPlanks:
        return "Acacia Planks";
    case CraftItem::BirchPlanks:
        return "Birch Planks";
    case CraftItem::DarkOakPlanks:
        return "Dark Oak Planks";
    case CraftItem::SprucePlanks:
        return "Spruce Planks";
    case CraftItem::MangrovePlanks:
        return "Mangrove Planks";
    case CraftItem::CherryPlanks:
        return "Cherry Planks";
    case CraftItem::PaleOakPlanks:
        return "Pale Oak Planks";
    case CraftItem::BambooPlanks:
        return "Bamboo Planks";
    case CraftItem::CrimsonPlanks:
        return "Crimson Planks";
    case CraftItem::WarpedPlanks:
        return "Warped Planks";
    case CraftItem::PoplarPlanks:
        return "Poplar Planks";
    case CraftItem::SweetBerries:
        return "Sweet Berries";
    case CraftItem::CocoaBeans:
        return "Cocoa Beans"; // COCOA
    case CraftItem::Cookie:
        return "Cookie"; // COCOA_RECIPES
    case CraftItem::GlowBerries:
        return "Glow Berries"; // LUSH_GLOW_BERRIES
    case CraftItem::Bow:
        return "Bow"; // PLAYER_BOW
    case CraftItem::Bone:
        return "Bone"; // SKELETON
    case CraftItem::BoneMeal:
        return "Bone Meal"; // COMPOSTER
    case CraftItem::Arrow:
        return "Arrow"; // SKELETON
    case CraftItem::String:
        return "String"; // SPIDER_LOOT
    case CraftItem::SpiderEye:
        return "Spider Eye"; // SPIDER_LOOT
    case CraftItem::GoldenApple:
        return "Golden Apple"; // GOLDEN_APPLE
    case CraftItem::GlowstoneDust:
        return "Glowstone Dust"; // GLOWSTONE_DUST
    case CraftItem::FermentedSpiderEye:
        return "Fermented Spider Eye"; // FERMENTED_SPIDER_EYE
    case CraftItem::SlownessPotion:
        return "Potion of Slowness"; // FERMENTED_SPIDER_EYE
    case CraftItem::HarmingPotion:
        return "Potion of Harming"; // FERMENTED_SPIDER_EYE
    case CraftItem::WeaknessPotion:
        return "Potion of Weakness"; // FERMENTED_SPIDER_EYE
    case CraftItem::InvisibilityPotion:
        return "Potion of Invisibility"; // INVISIBILITY
    case CraftItem::SplashSpeedPotion:
        return "Splash Potion of Speed"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashFireResistancePotion:
        return "Splash Potion of Fire Resistance"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashNightVisionPotion:
        return "Splash Potion of Night Vision"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashRegenerationPotion:
        return "Splash Potion of Regeneration"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashWaterBreathingPotion:
        return "Splash Potion of Water Breathing"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashJumpBoostPotion:
        return "Splash Potion of Leaping"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashSlownessPotion:
        return "Splash Potion of Slowness"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashInvisibilityPotion:
        return "Splash Potion of Invisibility"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashWeaknessPotion:
        return "Splash Potion of Weakness"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashHarmingPotion:
        return "Splash Potion of Harming"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::SplashHealingPotion:
        return "Splash Potion of Healing"; // REDSTONE_SPLASH_POTIONS
    case CraftItem::PoisonPotion:
        return "Potion of Poison"; // REDSTONE_POISON_POTION
    case CraftItem::SplashPoisonPotion:
        return "Splash Potion of Poison"; // REDSTONE_POISON_POTION
    case CraftItem::StrengthPotion:
        return "Potion of Strength"; // REDSTONE_STRENGTH_POTION
    case CraftItem::SplashStrengthPotion:
        return "Splash Potion of Strength"; // REDSTONE_STRENGTH_POTION
    case CraftItem::Trident:
        return "Trident"; // REDSTONE_TRIDENT_ITEM
    case CraftItem::PhantomMembrane:
        return "Phantom Membrane"; // REDSTONE_SLOW_FALLING
    case CraftItem::BlazeRod:
        return "Blaze Rod"; // REDSTONE_BLAZE_GHAST_ITEMS
    case CraftItem::GhastTear:
        return "Ghast Tear"; // REDSTONE_BLAZE_GHAST_ITEMS
    case CraftItem::BlazePowder:
        return "Blaze Powder"; // REDSTONE_BLAZE_POWDER
    case CraftItem::SlowFallingPotion:
        return "Potion of Slow Falling"; // REDSTONE_SLOW_FALLING
    case CraftItem::SlimeBall:
        return "Slime Ball"; // SLIME_LOOT
    case CraftItem::RawCod:
        return "Raw Cod"; // FISH_ITEMS
    case CraftItem::RawSalmon:
        return "Raw Salmon"; // FISH_ITEMS
    case CraftItem::TropicalFish:
        return "Tropical Fish"; // FISH_ITEMS
    case CraftItem::CookedCod:
        return "Cooked Cod"; // FISH_ITEMS
    case CraftItem::CookedSalmon:
        return "Cooked Salmon"; // FISH_ITEMS
    case CraftItem::InkSac:
        return "Ink Sac"; // FISH_ITEMS
    case CraftItem::ItemFrame:
        return "Item Frame"; // ITEM_FRAME
    case CraftItem::Lead:
        return "Lead"; // LEADS
    case CraftItem::ArmorStand:
        return "Armor Stand"; // ARMOR_STAND
    case CraftItem::GlowInkSac:
        return "Glow Ink Sac"; // GLOW_INK
    case CraftItem::OminousBottle:
        return "Ominous Bottle";
    case CraftItem::LapisLazuli:
        return "Lapis Lazuli";
    case CraftItem::RedstoneDust:
        return "Redstone Dust";
    case CraftItem::EmptyGlassBottle:
        return "Glass Bottle";
    case CraftItem::NetherWart:
        return "Nether Wart";
    case CraftItem::WaterBottle:
        return "Water Bottle";
    case CraftItem::AwkwardPotion:
        return "Awkward Potion";
    case CraftItem::Sugar:
        return "Sugar";
    case CraftItem::SugarCane:
        return "Sugar Cane";
    case CraftItem::SpeedPotion:
        return "Potion of Speed";
    case CraftItem::MelonSeeds: // MELON_STEMS
        return "Melon Seeds";
    case CraftItem::PumpkinSeeds:
        return "Pumpkin Seeds";
    case CraftItem::MelonSlice:
        return "Melon Slice";
    case CraftItem::GoldNugget:
        return "Gold Nugget";
    case CraftItem::CopperNugget:
        return "Copper Nugget";
    case CraftItem::IronNugget:
        return "Iron Nugget";
    case CraftItem::Book:
        return "Book";
    case CraftItem::EnchantedBook:
        return "Enchanted Book";
    case CraftItem::HoneyBottle:
        return "Honey Bottle"; // HONEY_BOTTLE
    case CraftItem::GlisteringMelonSlice:
        return "Glistering Melon Slice";
    case CraftItem::HealingPotion:
        return "Potion of Healing";
    case CraftItem::MagmaCream:
        return "Magma Cream";
    case CraftItem::FireResistancePotion:
        return "Potion of Fire Resistance";
    case CraftItem::WhiteDye:
        return "White Dye"; // DYES
    case CraftItem::OrangeDye:
        return "Orange Dye"; // DYES
    case CraftItem::MagentaDye:
        return "Magenta Dye"; // DYES
    case CraftItem::LightBlueDye:
        return "Light Blue Dye"; // DYES
    case CraftItem::YellowDye:
        return "Yellow Dye"; // DYES
    case CraftItem::LimeDye:
        return "Lime Dye"; // DYES
    case CraftItem::PinkDye:
        return "Pink Dye"; // DYES
    case CraftItem::GrayDye:
        return "Gray Dye"; // DYES
    case CraftItem::LightGrayDye:
        return "Light Gray Dye"; // DYES
    case CraftItem::CyanDye:
        return "Cyan Dye"; // DYES
    case CraftItem::PurpleDye:
        return "Purple Dye"; // DYES
    case CraftItem::BlueDye:
        return "Blue Dye"; // DYES
    case CraftItem::BrownDye:
        return "Brown Dye"; // DYES
    case CraftItem::GreenDye:
        return "Green Dye"; // DYES
    case CraftItem::RedDye:
        return "Red Dye"; // DYES
    case CraftItem::BlackDye:
        return "Black Dye"; // DYES
    case CraftItem::ClayBall:
        return "Clay Ball";
    case CraftItem::Brick:
        return "Brick";
    case CraftItem::FlowerPot:
        return "Flower Pot";
    case CraftItem::BrewingStand:
        return "Brewing Stand"; // BREWING_STAND
    case CraftItem::Hopper:
        return "Hopper"; // HOPPER_BLOCK
    case CraftItem::PrismarineShard:
        return "Prismarine Shard"; // PRISMARINE
    case CraftItem::PrismarineCrystals:
        return "Prismarine Crystals"; // PRISMARINE
    case CraftItem::Quartz:
        return "Nether Quartz"; // REDSTONE_COMPARATOR
    case CraftItem::Comparator:
        return "Redstone Comparator"; // REDSTONE_COMPARATOR
    case CraftItem::OakDoor:
        return "Oak Door";
    case CraftItem::SpruceDoor:
        return "Spruce Door";
    case CraftItem::BirchDoor:
        return "Birch Door";
    case CraftItem::JungleDoor:
        return "Jungle Door";
    case CraftItem::AcaciaDoor:
        return "Acacia Door";
    case CraftItem::DarkOakDoor:
        return "Dark Oak Door";
    case CraftItem::MangroveDoor:
        return "Mangrove Door";
    case CraftItem::CherryDoor:
        return "Cherry Door";
    case CraftItem::PaleOakDoor:
        return "Pale Oak Door";
    case CraftItem::BambooDoor:
        return "Bamboo Door";
    case CraftItem::CrimsonDoor:
        return "Crimson Door";
    case CraftItem::WarpedDoor:
        return "Warped Door";
    case CraftItem::PoplarDoor:
        return "Poplar Door";
    case CraftItem::IronDoor:
        return "Iron Door";
    case CraftItem::CopperDoor:
        return "Copper Door";
    case CraftItem::ExposedCopperDoor:
        return "Exposed Copper Door";
    case CraftItem::WeatheredCopperDoor:
        return "Weathered Copper Door";
    case CraftItem::OxidizedCopperDoor:
        return "Oxidized Copper Door";
    case CraftItem::WaxedOxidizedCopperDoor:
        return "Waxed Oxidized Copper Door";
    case CraftItem::Snowball:
        return "Snowball"; // SNOWBALL
    case CraftItem::EnderPearl:
        return "Ender Pearl"; // REDSTONE_ENDER_PEARL
    case CraftItem::Emerald:
        return "Emerald"; // VILLAGER_TRADES
    case CraftItem::BeetrootSeeds:
        return "Beetroot Seeds";   // BEETROOT_SEEDS
    case CraftItem::ChestMinecart: // CHEST_MINECART
        return "Minecart with Chest";
    case CraftItem::Minecart:
        return "Minecart"; // RAILS
    case CraftItem::OakBoat:
        return "Oak Boat";
    case CraftItem::OakChestBoat:
        return "Oak Boat with Chest";
    case CraftItem::SpruceBoat:
        return "Spruce Boat";
    case CraftItem::SpruceChestBoat:
        return "Spruce Boat with Chest";
    case CraftItem::BirchBoat:
        return "Birch Boat";
    case CraftItem::BirchChestBoat:
        return "Birch Boat with Chest";
    case CraftItem::JungleBoat:
        return "Jungle Boat";
    case CraftItem::JungleChestBoat:
        return "Jungle Boat with Chest";
    case CraftItem::AcaciaBoat:
        return "Acacia Boat";
    case CraftItem::AcaciaChestBoat:
        return "Acacia Boat with Chest";
    case CraftItem::DarkOakBoat:
        return "Dark Oak Boat";
    case CraftItem::DarkOakChestBoat:
        return "Dark Oak Boat with Chest";
    case CraftItem::MangroveBoat:
        return "Mangrove Boat";
    case CraftItem::MangroveChestBoat:
        return "Mangrove Boat with Chest";
    case CraftItem::CherryBoat:
        return "Cherry Boat";
    case CraftItem::CherryChestBoat:
        return "Cherry Boat with Chest";
    case CraftItem::PaleOakBoat:
        return "Pale Oak Boat";
    case CraftItem::PaleOakChestBoat:
        return "Pale Oak Boat with Chest";
    case CraftItem::PoplarBoat:
        return "Poplar Boat";
    case CraftItem::PoplarChestBoat:
        return "Poplar Boat with Chest";
    case CraftItem::Beetroot:
        return "Beetroot"; // VILLAGER_TRADES
    case CraftItem::DriedKelp:
        return "Dried Kelp";
    case CraftItem::Kelp:
        return "Kelp";
    case CraftItem::Coal:
        return "Coal";
    case CraftItem::RawIron:
        return "Raw Iron";
    case CraftItem::Diamond:
        return "Diamond";
    case CraftItem::IronIngot:
        return "Iron Ingot";
    case CraftItem::Furnace:
        return "Furnace";
    case CraftItem::Charcoal:
        return "Charcoal";
    case CraftItem::RawBeef:
        return "Raw Beef";
    case CraftItem::RawMutton:
        return "Raw Mutton";
    case CraftItem::CookedBeef:
        return "Cooked Beef";
    case CraftItem::CookedMutton:
        return "Cooked Mutton";
    case CraftItem::RottenFlesh:
        return "Rotten Flesh";
    case CraftItem::WheatSeeds:
        return "Wheat Seeds";
    case CraftItem::Apple:
        return "Apple";
    case CraftItem::Shield:
        return "Shield";
    case CraftItem::Bed:
        return "Bed";
    case CraftItem::WhiteBed:
        return "White Bed";
    case CraftItem::OrangeBed:
        return "Orange Bed";
    case CraftItem::MagentaBed:
        return "Magenta Bed";
    case CraftItem::LightBlueBed:
        return "Light Blue Bed";
    case CraftItem::YellowBed:
        return "Yellow Bed";
    case CraftItem::LimeBed:
        return "Lime Bed";
    case CraftItem::PinkBed:
        return "Pink Bed";
    case CraftItem::GrayBed:
        return "Gray Bed";
    case CraftItem::LightGrayBed:
        return "Light Gray Bed";
    case CraftItem::CyanBed:
        return "Cyan Bed";
    case CraftItem::PurpleBed:
        return "Purple Bed";
    case CraftItem::BlueBed:
        return "Blue Bed";
    case CraftItem::BrownBed:
        return "Brown Bed";
    case CraftItem::GreenBed:
        return "Green Bed";
    case CraftItem::RedBed:
        return "Red Bed";
    case CraftItem::BlackBed:
        return "Black Bed";
    case CraftItem::Wool:
        return "Wool";
    case CraftItem::WhiteWool:
        return "White Wool";
    case CraftItem::OrangeWool:
        return "Orange Wool";
    case CraftItem::MagentaWool:
        return "Magenta Wool";
    case CraftItem::LightBlueWool:
        return "Light Blue Wool";
    case CraftItem::YellowWool:
        return "Yellow Wool";
    case CraftItem::LimeWool:
        return "Lime Wool";
    case CraftItem::PinkWool:
        return "Pink Wool";
    case CraftItem::GrayWool:
        return "Gray Wool";
    case CraftItem::LightGrayWool:
        return "Light Gray Wool";
    case CraftItem::CyanWool:
        return "Cyan Wool";
    case CraftItem::PurpleWool:
        return "Purple Wool";
    case CraftItem::BlueWool:
        return "Blue Wool";
    case CraftItem::BrownWool:
        return "Brown Wool";
    case CraftItem::GreenWool:
        return "Green Wool";
    case CraftItem::RedWool:
        return "Red Wool";
    case CraftItem::BlackWool:
        return "Black Wool";
    case CraftItem::Flint:
        return "Flint";
    case CraftItem::FlintAndSteel:
        return "Flint and Steel";
    case CraftItem::Gunpowder:
        return "Gunpowder";
    case CraftItem::Leather:
        return "Leather";
    case CraftItem::Bucket:
        return "Bucket";
    case CraftItem::WaterBucket:
        return "Water Bucket";
    case CraftItem::LavaBucket:
        return "Lava Bucket"; // LAVA_BUCKET
    case CraftItem::TadpoleBucket:
        return "Bucket of Tadpole"; // TADPOLE_BUCKET
    case CraftItem::CodBucket:
        return "Bucket of Cod"; // FISH_BUCKET
    case CraftItem::SalmonBucket:
        return "Bucket of Salmon"; // FISH_BUCKET
    case CraftItem::PufferfishBucket:
        return "Bucket of Pufferfish"; // FISH_BUCKET
    case CraftItem::TropicalFishBucket:
        return "Bucket of Tropical Fish"; // FISH_BUCKET
    case CraftItem::AxolotlBucket:
        return "Bucket of Axolotl"; // AXOLOTL_BUCKET
    case CraftItem::ArmadilloScute:
        return "Armadillo Scute";
    case CraftItem::RabbitHide:
        return "Rabbit Hide";
    case CraftItem::PumpkinPie:
        return "Pumpkin Pie";
    case CraftItem::RabbitStew:
        return "Rabbit Stew";
    case CraftItem::AncientDebris: // NETHERITE
        return "Ancient Debris";
    case CraftItem::NetheriteScrap:
        return "Netherite Scrap";
    case CraftItem::NetheriteIngot:
        return "Netherite Ingot";
    case CraftItem::TotemOfUndying:
        return "Totem of Undying";
    case CraftItem::Clock:
        return "Clock";
    case static_cast<CraftItem>(239):
        return "Creeper Banner Pattern"; // BANNER_PATTERN_ITEMS
    case static_cast<CraftItem>(240):
        return "Skull Banner Pattern";
    case static_cast<CraftItem>(241):
        return "Flower Banner Pattern";
    case static_cast<CraftItem>(242):
        return "Thing Banner Pattern";
    case static_cast<CraftItem>(243):
        return "Globe Banner Pattern";
    case static_cast<CraftItem>(244):
        return "Snout Banner Pattern";
    case static_cast<CraftItem>(245):
        return "Flow Banner Pattern";
    case static_cast<CraftItem>(246):
        return "Guster Banner Pattern";
    case static_cast<CraftItem>(247):
        return "Field Masoned Banner Pattern";
    case static_cast<CraftItem>(248):
        return "Bordure Indented Banner Pattern";
    case CraftItem::Paper:
        return "Paper"; // CARTOGRAPHY_TABLE
    case CraftItem::Compass:
        return "Compass"; // MAPS
    case CraftItem::EmptyMap:
        return "Empty Map"; // MAPS
    case CraftItem::FilledMap:
        return "Map"; // MAPS
    case CraftItem::TurtleScute:
        return "Turtle Scute"; // TURTLE_SCUTE
    case CraftItem::RawPorkchop:
        return "Raw Porkchop";
    case CraftItem::CookedPorkchop:
        return "Cooked Porkchop";
    case CraftItem::RawChicken:
        return "Raw Chicken";
    case CraftItem::CookedChicken:
        return "Cooked Chicken";
    case CraftItem::RawRabbit:
        return "Raw Rabbit";
    case CraftItem::CookedRabbit:
        return "Cooked Rabbit";
    case CraftItem::Bread:
        return "Bread";
    case CraftItem::BakedPotato:
        return "Baked Potato";
    case CraftItem::PoisonousPotato:
        return "Poisonous Potato";
    case CraftItem::RabbitFoot:
        return "Rabbit Foot";
    case CraftItem::RawCopper:
        return "Raw Copper";
    case CraftItem::CopperIngot:
        return "Copper Ingot";
    case CraftItem::RawGold:
        return "Raw Gold";
    case CraftItem::GoldIngot:
        return "Gold Ingot";
    case CraftItem::Wheat:
        return "Wheat";
    case CraftItem::Carrot:
        return "Carrot";
    case CraftItem::Potato:
        return "Potato";
    case CraftItem::Feather:
        return "Feather";
    case CraftItem::Egg:
        return "Egg";
    case CraftItem::NautilusShell:
        return "Nautilus shell";
    case CraftItem::Pufferfish:
        return "Pufferfish";
    case CraftItem::Saddle:
        return "Saddle";
    case CraftItem::NightVisionPotion:
        return "Potion of Night Vision"; // POTIONS_2
    case CraftItem::RegenerationPotion:
        return "Potion of Regeneration"; // POTIONS_2
    case CraftItem::WaterBreathingPotion:
        return "Potion of Water Breathing"; // POTIONS_3
    case CraftItem::JumpBoostPotion:
        return "Potion of Leaping"; // POTIONS_3 (the Jump Boost potion)
    case CraftItem::MilkBucket:
        return "Milk Bucket"; // MILK_BUCKET
    case CraftItem::HorseArmorLeather:
        return "Leather Horse Armor";
    case CraftItem::HorseArmorCopper:
        return "Copper Horse Armor";
    case CraftItem::HorseArmorIron:
        return "Iron Horse Armor";
    case CraftItem::HorseArmorGold:
        return "Golden Horse Armor";
    case CraftItem::HorseArmorDiamond:
        return "Diamond Horse Armor";
    case CraftItem::HorseArmorNetherite:
        return "Netherite Horse Armor";
    case CraftItem::GoldenCarrot:
        return "Golden Carrot"; // GOLDEN_CARROT
    case CraftItem::None:
        return "";
    case CraftItem::Count:
        break;
    }
    return "Unknown Item";
}
