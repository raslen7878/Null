#pragma once

#include "Inventory.hpp"

#include <array>
#include <cstddef>

enum class CraftRecipeId : std::size_t {
    WoodenPlanks,
    Sticks,
    CraftingTable,
    Chest,
    WoodenPickaxe,
    WoodenAxe,
    JunglePlanks,
    AcaciaPlanks,
    StonePickaxe,
    StoneAxe,
    IronPickaxe,
    IronAxe,
    IronSword,
    DiamondPickaxe,
    DiamondAxe,
    DiamondSword,
    IronHelmet,
    IronChestplate,
    IronLeggings,
    IronBoots,
    DiamondHelmet,
    DiamondChestplate,
    DiamondLeggings,
    DiamondBoots,
    Furnace,
    Shield,
    Bed,
    FlintAndSteel,
    Shears,
    WoodenShovel,
    WoodenHoe,
    WoodenSword,
    StoneShovel,
    StoneHoe,
    StoneSword,
    IronShovel,
    IronHoe,
    DiamondShovel,
    DiamondHoe,
    LeatherHelmet,
    LeatherChestplate,
    LeatherLeggings,
    LeatherBoots,
    GoldPickaxe,
    GoldAxe,
    GoldShovel,
    GoldHoe,
    GoldSword,
    CopperPickaxe,
    CopperAxe,
    CopperShovel,
    CopperHoe,
    CopperSword,
    CopperHelmet,
    CopperChestplate,
    CopperLeggings,
    CopperBoots,
    GoldHelmet,
    GoldChestplate,
    GoldLeggings,
    GoldBoots,
    Bucket,
    BirchPlanks,
    Brush,
    SnowBlock, // SNOWBALL_THROW
    DriedKelpBlock,
    DarkOakPlanks,
    // DYES
    RedDyeFromPoppy,
    RedDyeFromRedTulip,
    RedDyeFromRoseBush,
    YellowDyeFromDandelion,
    YellowDyeFromSunflower,
    OrangeDyeFromOrangeTulip,
    OrangeDyeFromMix,
    PinkDyeFromPinkTulip,
    PinkDyeFromPeony,
    PinkDyeFromMix,
    MagentaDyeFromAllium,
    MagentaDyeFromLilac,
    MagentaDyeFromMix,
    BlueDyeFromCornflower,
    LightGrayDyeFromAzureBluet,
    LightGrayDyeFromOxeyeDaisy,
    LightGrayDyeFromWhiteTulip,
    LightGrayDyeFromMix,
    WhiteDyeFromLilyOfTheValley,
    LightBlueDyeFromMix,
    LimeDyeFromMix,
    GrayDyeFromMix,
    CyanDyeFromMix,
    PurpleDyeFromMix,
    BlackDyeFromInkSac,
    BrickBlock,
    FlowerPot,
    OakDoor,
    OakTrapdoor,
    CopperBlock,
    CutCopper,
    ChiseledCopper,
    WhiteBedDye,
    OrangeBedDye,
    MagentaBedDye,
    LightBlueBedDye,
    YellowBedDye,
    LimeBedDye,
    PinkBedDye,
    GrayBedDye,
    LightGrayBedDye,
    CyanBedDye,
    PurpleBedDye,
    BlueBedDye,
    BrownBedDye,
    GreenBedDye,
    RedBedDye,
    BlackBedDye,
    DyeWhiteWool,
    DyeOrangeWool,
    DyeMagentaWool,
    DyeLightBlueWool,
    DyeYellowWool,
    DyeLimeWool,
    DyePinkWool,
    DyeGrayWool,
    DyeLightGrayWool,
    DyeCyanWool,
    DyePurpleWool,
    DyeBlueWool,
    DyeBrownWool,
    DyeGreenWool,
    DyeRedWool,
    DyeBlackWool,
    DiamondBlock,
    DiamondFromBlock,
    CoalBlock,
    CoalFromBlock,
    IronBlock,
    IronFromBlock,
    RawIronBlock,
    RawIronFromBlock,
    LapisBlock,
    LapisFromBlock,
    RedstoneBlock,
    RedstoneFromBlock,
    IronBars,
    IronChain,
    ConcretePowderWhite,
    ConcretePowderOrange,
    ConcretePowderMagenta,
    ConcretePowderLightBlue,
    ConcretePowderYellow,
    ConcretePowderLime,
    ConcretePowderPink,
    ConcretePowderGray,
    ConcretePowderLightGray,
    ConcretePowderCyan,
    ConcretePowderPurple,
    ConcretePowderBlue,
    ConcretePowderBrown,
    ConcretePowderGreen,
    ConcretePowderRed,
    ConcretePowderBlack,
    // WOOD_DOORS
    SprucePlanks,
    MangrovePlanks,
    CherryPlanks,
    PaleOakPlanks,
    BambooPlanks,
    CrimsonPlanks,
    WarpedPlanks,
    PoplarPlanks,
    SpruceDoor,
    BirchDoor,
    JungleDoor,
    AcaciaDoor,
    DarkOakDoor,
    MangroveDoor,
    CherryDoor,
    PaleOakDoor,
    BambooDoor,
    CrimsonDoor,
    WarpedDoor,
    PoplarDoor,
    SpruceTrapdoor,
    BirchTrapdoor,
    JungleTrapdoor,
    AcaciaTrapdoor,
    DarkOakTrapdoor,
    MangroveTrapdoor,
    CherryTrapdoor,
    PaleOakTrapdoor,
    BambooTrapdoor,
    CrimsonTrapdoor,
    WarpedTrapdoor,
    PoplarTrapdoor,
    // BREWING_STAND
    BrewingStand,
    EmptyGlassBottle,
    // METAL_DOORS
    IronDoor,
    IronTrapdoor,
    CopperDoor,
    CopperTrapdoor,
    SugarFromSugarCane,
    GoldNuggetsFromIngot,
    GoldIngotFromNuggets,
    GlisteringMelonSlice,
    SlimeBlock, // SLIME_BLOCK
    SlimeBallsFromBlock,
    GoldenCarrot, // GOLDEN_CARROT
    // WOOD_FENCES
    OakFence,
    SpruceFence,
    BirchFence,
    JungleFence,
    AcaciaFence,
    DarkOakFence,
    MangroveFence,
    CherryFence,
    PaleOakFence,
    BambooFence,
    CrimsonFence,
    WarpedFence,
    PoplarFence,
    OakFenceGate,
    SpruceFenceGate,
    BirchFenceGate,
    JungleFenceGate,
    AcaciaFenceGate,
    DarkOakFenceGate,
    MangroveFenceGate,
    CherryFenceGate,
    PaleOakFenceGate,
    BambooFenceGate,
    CrimsonFenceGate,
    WarpedFenceGate,
    PoplarFenceGate,
    Stonecutter,
    HayBlock, // HAY_BALE
    WheatFromHayBlock,
    RedSandstone,
    Torch,
    HorseArmorLeather,
    HorseArmorCopper,
    HorseArmorIron,
    HorseArmorGold,
    HorseArmorDiamond,
    FermentedSpiderEye, // FERMENTED_SPIDER_EYE
    Bread,
    DyeTerracottaOrange,
    DyeTerracottaYellow,
    DyeTerracottaWhite,
    DyeTerracottaRed,
    DyeTerracottaBrown,
    DyeTerracottaLightGray,
    DyeTerracottaMagenta,
    DyeTerracottaLightBlue,
    DyeTerracottaLime,
    DyeTerracottaPink,
    DyeTerracottaGray,
    DyeTerracottaCyan,
    DyeTerracottaPurple,
    DyeTerracottaBlue,
    DyeTerracottaGreen,
    DyeTerracottaBlack,
    Bow, // BOW_RECIPES
    Arrow,
    // WOOD_SIGNS
    OakSign,
    SpruceSign,
    BirchSign,
    JungleSign,
    AcaciaSign,
    DarkOakSign,
    MangroveSign,
    CherrySign,
    PaleOakSign,
    BambooSign,
    CrimsonSign,
    WarpedSign,
    PoplarSign,
    GoldenApple,      // GOLDEN_APPLE
    CartographyTable, // CARTOGRAPHY_TABLE
    Paper,
    Compass, // MAPS
    EmptyMap,
    CopperNuggetsFromIngot,
    CopperIngotFromNuggets,
    IronNuggetsFromIngot,
    IronIngotFromNuggets,
    Book,
    Bookshelf,
    Lantern,
    RedstoneLever,
    RedstoneLamp,
    RedstoneRepeater,
    RedstoneTorch,
    RedstoneButtonOak,
    RedstoneButtonSpruce,
    RedstoneButtonBirch,
    RedstoneButtonJungle,
    RedstoneButtonAcacia,
    RedstoneButtonDarkOak,
    RedstoneButtonMangrove,
    RedstoneButtonCherry,
    RedstoneButtonPaleOak,
    RedstoneButtonBamboo,
    RedstoneButtonCrimson,
    RedstoneButtonWarped,
    RedstoneButtonPolishedBlackstone,
    RedstoneButtonStone,
    RedstonePlateOak,
    RedstonePlateSpruce,
    RedstonePlateBirch,
    RedstonePlateJungle,
    RedstonePlateAcacia,
    RedstonePlateDarkOak,
    RedstonePlateMangrove,
    RedstonePlateCherry,
    RedstonePlatePaleOak,
    RedstonePlateBamboo,
    RedstonePlateCrimson,
    RedstonePlateWarped,
    RedstonePlatePolishedBlackstone,
    RedstonePlateStone,
    RedstonePlateLightWeighted,
    RedstonePlateHeavyWeighted,
    // SPEARS
    WoodenSpear,
    StoneSpear,
    CopperSpear,
    IronSpear,
    GoldSpear,
    DiamondSpear,
    // HOPPER_BLOCK
    Hopper,
    Piston,
    StickyPiston, // REDSTONE_PISTON_RECIPES
    NoteBlock,
    DaylightSensor, // REDSTONE_NOTE_DAYLIGHT_ITEMS
    ObserverBlock,
    TargetBlock, // REDSTONE_OBSERVER_TARGET_ITEMS
    // PRISMARINE: appended to preserve existing recipe IDs.
    PrismarineFromShards,
    PrismarineBricksFromShards,
    DarkPrismarineFromShards,
    SeaLanternFromMaterials,
    Dispenser,
    Dropper,            // REDSTONE_DISPENSER_RECIPES
    RedstoneComparator, // REDSTONE_COMPARATOR
    Rail,
    PoweredRail,
    DetectorRail,
    ActivatorRail,
    Minecart, // RAILS
    WaxedOxidizedCopperDoor,
    BrownDyeFromCocoa, // COCOA_RECIPES
    Cookie,
    SmithingTable,   // SMITHING_TABLE
    NetheriteIngot,  // NETHERITE
    ArmorStand,      // ARMOR_STAND
    Lead,            // LEADS
    ItemFrame,       // ITEM_FRAME
    Ladder,          // LADDER
    Count
};

struct RecipeIngredient {
    Block block{Block::Air};
    CraftItem craftItem{CraftItem::None};
    int quantity{0};
    // WOOD_DOORS: with craftItem == WoodenPlanks, true means oak planks only; false keeps
    // the old meaning "any planks".
    bool exact{false};
};
struct CraftRecipe {
    CraftRecipeId id;
    const char* displayName;
    RecipeIngredient first;
    RecipeIngredient second;
    CraftItem outputItem{CraftItem::None};
    ToolType outputTool{ToolType::None};
    int outputQuantity{0};
    ArmorType outputArmor{ArmorType::None};
    // A third ingredient (only the brush needs one). Appended so that the existing
    // aggregate initializers keep working.
    RecipeIngredient third{};
    // SNOWBALL_THROW: a recipe may output a placeable block (outputItem stays None).
    Block outputBlock{Block::Air};
    // REDSTONE_PISTON_RECIPE_FULL: a fourth ingredient (the piston needs planks, cobblestone, iron
    // and redstone).
    RecipeIngredient fourth{};
};
// Layout of a recipe inside the crafting grid.
//  - shaped: a width x height rectangle (row-major in `cells`) that may sit at any
//    offset of the grid; mirrored left/right when `mirrorable`.
//  - shapeless: `cells[0 .. width*height)` is just the list of ingredients; they may
//    be placed anywhere in the grid in any order.
struct CraftPattern {
    int width{1};
    int height{1};
    bool shapeless{false};
    bool mirrorable{true};
    std::array<RecipeIngredient, 9> cells{};
};

const CraftRecipe& craftRecipeDefinition(CraftRecipeId id);
const CraftPattern& craftRecipePattern(CraftRecipeId id);
bool craftRecipeFitsGrid(CraftRecipeId id, int gridSize);
bool craftingPatternMatches(const std::array<ItemStack, 9>& grid, int gridSize,
                            const CraftPattern& pattern);
std::size_t craftRecipeCount();
int availableIngredientCount(const Inventory& inventory, const RecipeIngredient& ingredient);
bool canCraftRecipe(const Inventory& inventory, CraftRecipeId id);
bool craftRecipe(Inventory& inventory, CraftRecipeId id);
bool prepareCraftingRecipe(Inventory& inventory, std::array<ItemStack, 9>& grid, CraftRecipeId id,
                           int gridSize);
bool craftingGridMatchesRecipe(const std::array<ItemStack, 9>& grid, int gridSize,
                               CraftRecipeId id);
ItemStack craftingGridResult(const std::array<ItemStack, 9>& grid, int gridSize);
bool craftFromGrid(Inventory& inventory, std::array<ItemStack, 9>& grid, int gridSize);
// Takes the crafted result into the carried stack (Minecraft behaviour).
bool craftToCarried(std::array<ItemStack, 9>& grid, int gridSize, ItemStack& carried);
bool returnCraftingGrid(Inventory& inventory, std::array<ItemStack, 9>& grid);
