#pragma once

#include "Chunk.hpp"
#include "DyeColor.hpp" // DYES
#include "Enchantments.hpp"
#include "TextureAtlas.hpp" // WOOD_DOORS: UiTextureTile for the new items
#include "Tools.hpp"

#include <array>
#include <cstddef>

// Armor pieces are unstackable equipment items.
enum class ArmorType : unsigned char {
    None = 0,
    IronHelmet,
    IronChestplate,
    IronLeggings,
    IronBoots,
    DiamondHelmet,
    DiamondChestplate,
    DiamondLeggings,
    DiamondBoots,
    LeatherHelmet,
    LeatherChestplate,
    LeatherLeggings,
    LeatherBoots,
    GoldHelmet,
    GoldChestplate,
    GoldLeggings,
    GoldBoots,
    ChainmailHelmet,
    ChainmailChestplate,
    ChainmailLeggings,
    ChainmailBoots,
    NetheriteHelmet,
    NetheriteChestplate,
    NetheriteLeggings,
    NetheriteBoots,
    TurtleShell,
    CopperHelmet,
    CopperChestplate,
    CopperLeggings,
    CopperBoots
};

inline bool isValidArmorType(ArmorType type) {
    return type >= ArmorType::IronHelmet && type <= ArmorType::CopperBoots;
}

struct ArmorDefinition {
    int maximumDurability;
    int protectionPoints;
};

const ArmorDefinition* armorDefinition(ArmorType armor);
int armorMaximumDurability(ArmorType armor);
int armorProtection(ArmorType armor);
float armorToughness(ArmorType armor);

inline bool isLeatherArmor(ArmorType type) {
    return type >= ArmorType::LeatherHelmet && type <= ArmorType::LeatherBoots;
}

inline bool isHelmet(ArmorType type) {
    return type == ArmorType::IronHelmet || type == ArmorType::DiamondHelmet ||
           type == ArmorType::LeatherHelmet || type == ArmorType::GoldHelmet ||
           type == ArmorType::ChainmailHelmet || type == ArmorType::NetheriteHelmet ||
           type == ArmorType::CopperHelmet || type == ArmorType::TurtleShell;
}

inline bool isChestplate(ArmorType type) {
    return type == ArmorType::IronChestplate || type == ArmorType::DiamondChestplate ||
           type == ArmorType::LeatherChestplate || type == ArmorType::GoldChestplate ||
           type == ArmorType::ChainmailChestplate || type == ArmorType::NetheriteChestplate ||
           type == ArmorType::CopperChestplate;
}

inline bool isLeggings(ArmorType type) {
    return type == ArmorType::IronLeggings || type == ArmorType::DiamondLeggings ||
           type == ArmorType::LeatherLeggings || type == ArmorType::GoldLeggings ||
           type == ArmorType::ChainmailLeggings || type == ArmorType::NetheriteLeggings ||
           type == ArmorType::CopperLeggings;
}

inline bool isBoots(ArmorType type) {
    return type == ArmorType::IronBoots || type == ArmorType::DiamondBoots ||
           type == ArmorType::LeatherBoots || type == ArmorType::GoldBoots ||
           type == ArmorType::ChainmailBoots || type == ArmorType::NetheriteBoots ||
           type == ArmorType::CopperBoots;
}

enum class ArmorSlot : std::size_t { Helmet = 0, Chestplate, Leggings, Boots, Count };

inline constexpr std::size_t ArmorSlotCount = static_cast<std::size_t>(ArmorSlot::Count);

inline ArmorSlot armorSlotFor(ArmorType type) {
    if (isHelmet(type))
        return ArmorSlot::Helmet;
    if (isChestplate(type))
        return ArmorSlot::Chestplate;
    if (isLeggings(type))
        return ArmorSlot::Leggings;
    return ArmorSlot::Boots;
}
enum class CraftItem : std::uint16_t {
    None = 0,
    WoodenPlanks = 1,
    Stick = 2,
    CraftingTable = 3,
    Chest = 4,
    JunglePlanks = 5,
    AcaciaPlanks = 6,
    Coal = 7,
    RawIron = 8,
    Diamond = 9,
    IronIngot = 10,
    Furnace = 11,
    Charcoal = 12,
    RawBeef = 13,
    RawMutton = 14,
    CookedBeef = 15,
    CookedMutton = 16,
    RottenFlesh = 17,
    WheatSeeds = 18,
    Apple = 19,
    Shield = 20,
    Bed = 21,
    Wool = 22,
    Flint = 23,
    FlintAndSteel = 24,
    Gunpowder = 25,
    Leather = 26,
    RawPorkchop = 27,
    CookedPorkchop = 28,
    RawChicken = 29,
    CookedChicken = 30,
    RawRabbit = 31,
    CookedRabbit = 32,
    RawCopper = 33,
    CopperIngot = 34,
    RawGold = 35,
    GoldIngot = 36,
    Wheat = 37,
    Carrot = 38,
    Potato = 39,
    RabbitFoot = 40,
    Bucket = 41,
    WaterBucket = 42,
    Feather = 43,
    Egg = 44,
    // Appended to preserve numeric IDs in saved item stacks.
    BirchPlanks = 45,
    SweetBerries = 46,
    ArmadilloScute = 47,
    Snowball = 48, // SNOWBALL
    DriedKelp = 49,
    Kelp = 50,
    // DARK_FOREST: appended to preserve saved item IDs.
    DarkOakPlanks = 51,
    RawCod = 52,       // FISH_ITEMS
    RawSalmon = 53,    // FISH_ITEMS
    TropicalFish = 54, // FISH_ITEMS
    CookedCod = 55,    // FISH_ITEMS
    CookedSalmon = 56, // FISH_ITEMS
    InkSac = 57,       // FISH_ITEMS
    // DYES: 16 dyes in DyeColor order; appended to preserve saved item IDs.
    WhiteDye = 58,
    OrangeDye = 59,
    MagentaDye = 60,
    LightBlueDye = 61,
    YellowDye = 62,
    LimeDye = 63,
    PinkDye = 64,
    GrayDye = 65,
    LightGrayDye = 66,
    CyanDye = 67,
    PurpleDye = 68,
    BlueDye = 69,
    BrownDye = 70,
    GreenDye = 71,
    RedDye = 72,
    BlackDye = 73,
    ClayBall = 74,
    Brick = 75,
    FlowerPot = 76,
    OakDoor = 77,
    WhiteBed = 78,
    OrangeBed = 79,
    MagentaBed = 80,
    LightBlueBed = 81,
    YellowBed = 82,
    LimeBed = 83,
    PinkBed = 84,
    GrayBed = 85,
    LightGrayBed = 86,
    CyanBed = 87,
    PurpleBed = 88,
    BlueBed = 89,
    BrownBed = 90,
    GreenBed = 91,
    RedBed = 92,
    BlackBed = 93,
    WhiteWool = 94,
    OrangeWool = 95,
    MagentaWool = 96,
    LightBlueWool = 97,
    YellowWool = 98,
    LimeWool = 99,
    PinkWool = 100,
    GrayWool = 101,
    LightGrayWool = 102,
    CyanWool = 103,
    PurpleWool = 104,
    BlueWool = 105,
    BrownWool = 106,
    GreenWool = 107,
    RedWool = 108,
    BlackWool = 109,
    // WOOD_DOORS: appended to preserve saved item IDs. Plank kinds, then one door per wood.
    SprucePlanks = 110,
    MangrovePlanks = 111,
    CherryPlanks = 112,
    PaleOakPlanks = 113,
    BambooPlanks = 114,
    CrimsonPlanks = 115,
    WarpedPlanks = 116,
    PoplarPlanks = 117,
    SpruceDoor = 118,
    BirchDoor = 119,
    JungleDoor = 120,
    AcaciaDoor = 121,
    DarkOakDoor = 122,
    MangroveDoor = 123,
    CherryDoor = 124,
    PaleOakDoor = 125,
    BambooDoor = 126,
    CrimsonDoor = 127,
    WarpedDoor = 128,
    PoplarDoor = 129,
    // BREWING_STAND: appended to preserve saved item IDs.
    BrewingStand = 130,
    // METAL_DOORS: appended to preserve saved item IDs.
    IronDoor = 131,
    CopperDoor = 132,
    ExposedCopperDoor = 133,
    WeatheredCopperDoor = 134,
    OxidizedCopperDoor = 135,
    LapisLazuli = 136,
    RedstoneDust = 137,
    EmptyGlassBottle = 138,
    NetherWart = 139,
    WaterBottle = 140,
    AwkwardPotion = 141,
    Sugar = 142,
    SugarCane = 143,
    SpeedPotion = 144,
    MelonSlice = 145,
    GoldNugget = 146,
    GlisteringMelonSlice = 147,
    HealingPotion = 148,
    MagmaCream = 149,
    FireResistancePotion = 150,
    NautilusShell = 151,
    SlimeBall = 152,    // SLIME_LOOT
    GoldenCarrot = 153, // GOLDEN_CARROT
    Pufferfish = 154,
    Saddle = 155,
    NightVisionPotion = 156,    // POTIONS_2
    RegenerationPotion = 157,   // POTIONS_2
    WaterBreathingPotion = 158, // POTIONS_3
    JumpBoostPotion = 159,      // POTIONS_3
    MilkBucket = 160,           // MILK_BUCKET
    HorseArmorLeather = 161,
    HorseArmorCopper = 162,
    HorseArmorIron = 163,
    HorseArmorGold = 164,
    HorseArmorDiamond = 165,
    HorseArmorNetherite = 166,
    Bone = 167,               // SKELETON
    Arrow = 168,              // SKELETON
    String = 169,             // SPIDER_LOOT
    SpiderEye = 170,          // SPIDER_LOOT
    FermentedSpiderEye = 171, // FERMENTED_SPIDER_EYE
    SlownessPotion = 172,     // FERMENTED_SPIDER_EYE
    HarmingPotion = 173,      // FERMENTED_SPIDER_EYE
    WeaknessPotion = 174,     // FERMENTED_SPIDER_EYE
    InvisibilityPotion = 175, // INVISIBILITY
    Bread = 176,
    BakedPotato = 177,
    PoisonousPotato = 178,
    Bow = 179,                // PLAYER_BOW
    TurtleScute = 180,        // TURTLE_SCUTE
    GlowstoneDust = 181,      // GLOWSTONE_DUST
    AxolotlBucket = 182,      // AXOLOTL_BUCKET
    CodBucket = 183,          // FISH_BUCKET
    SalmonBucket = 184,       // FISH_BUCKET
    PufferfishBucket = 185,   // FISH_BUCKET
    TropicalFishBucket = 186, // FISH_BUCKET
    GlowBerries = 187,        // LUSH_GLOW_BERRIES
    TadpoleBucket = 188,      // TADPOLE_BUCKET
    GoldenApple = 189,        // GOLDEN_APPLE
    Paper = 190,              // CARTOGRAPHY_TABLE
    BoneMeal = 191,           // COMPOSTER
    LavaBucket = 192,         // LAVA_BUCKET
    CopperNugget = 193,
    IronNugget = 194,
    Book = 195,
    Compass = 196,   // MAPS
    EmptyMap = 197,  // MAPS
    FilledMap = 198, // MAPS
    // HOPPER_BLOCK: appended to preserve saved item IDs.
    Hopper = 199,
    // PRISMARINE: appended to preserve saved item IDs.
    PrismarineShard = 200,
    PrismarineCrystals = 201,
    Quartz = 202,
    Comparator = 203,
    EnchantedBook = 204,
    // HONEY_BOTTLE: appended to preserve saved item IDs.
    HoneyBottle = 205,
    EnderPearl = 206, // REDSTONE_ENDER_PEARL
    // VILLAGER_TRADES: appended to preserve saved item IDs.
    Emerald = 207,
    Beetroot = 208,
    BeetrootSeeds = 209, // BEETROOT_SEEDS
    Minecart = 210,      // RAILS
    MelonSeeds = 211,    // MELON_STEMS
    PumpkinSeeds = 212,
    ChestMinecart = 213,              // CHEST_MINECART
    PhantomMembrane = 214,            // REDSTONE_SLOW_FALLING
    SlowFallingPotion = 215,          // REDSTONE_SLOW_FALLING
    SplashSpeedPotion = 216,          // REDSTONE_SPLASH_POTIONS
    SplashFireResistancePotion = 217, // REDSTONE_SPLASH_POTIONS
    SplashNightVisionPotion = 218,    // REDSTONE_SPLASH_POTIONS
    SplashRegenerationPotion = 219,   // REDSTONE_SPLASH_POTIONS
    SplashWaterBreathingPotion = 220, // REDSTONE_SPLASH_POTIONS
    SplashJumpBoostPotion = 221,      // REDSTONE_SPLASH_POTIONS
    SplashSlownessPotion = 222,       // REDSTONE_SPLASH_POTIONS
    SplashInvisibilityPotion = 223,   // REDSTONE_SPLASH_POTIONS
    SplashWeaknessPotion = 224,       // REDSTONE_SPLASH_POTIONS
    SplashHarmingPotion = 225,        // REDSTONE_SPLASH_POTIONS
    SplashHealingPotion = 226,        // REDSTONE_SPLASH_POTIONS
    WaxedOxidizedCopperDoor = 227,
    CocoaBeans = 228, // COCOA
    PoisonPotion = 229,   // REDSTONE_POISON_POTION
    SplashPoisonPotion = 230,   // REDSTONE_POISON_POTION
    Cookie = 231, // COCOA_RECIPES
    Trident = 232,   // REDSTONE_TRIDENT_ITEM
    RabbitHide = 233,
    PumpkinPie = 234,
    RabbitStew = 235,
    Clock = 236,
    OakBoat = 237, // BOAT
    OakChestBoat = 238,
    // BANNER_PATTERN_ITEMS: ten items, the order of BannerPatternItemFiles
    BannerPatternFirst = 239,
    BannerPatternLast = 248,
    SpruceBoat = 249,
    BirchBoat = 250,
    JungleBoat = 251,
    AcaciaBoat = 252,
    DarkOakBoat = 253,
    MangroveBoat = 254,
    CherryBoat = 255,
    PaleOakBoat = 256,
    PoplarBoat = 257,
    SpruceChestBoat = 258,
    BirchChestBoat = 259,
    JungleChestBoat = 260,
    AcaciaChestBoat = 261,
    DarkOakChestBoat = 262,
    MangroveChestBoat = 263,
    CherryChestBoat = 264,
    PaleOakChestBoat = 265,
    PoplarChestBoat = 266,
    BlazeRod = 267,    // REDSTONE_BLAZE_GHAST_ITEMS
    GhastTear = 268,   // REDSTONE_BLAZE_GHAST_ITEMS
    BlazePowder = 269, // REDSTONE_BLAZE_POWDER
    TotemOfUndying = 270, // RAID
    AncientDebris = 271,  // NETHERITE
    NetheriteScrap = 272,
    NetheriteIngot = 273,
    StrengthPotion = 274,       // REDSTONE_STRENGTH_POTION
    SplashStrengthPotion = 275, // REDSTONE_STRENGTH_POTION
    GlowInkSac = 276, // GLOW_INK
    ArmorStand = 277, // ARMOR_STAND
    OminousBottle = 278, // OMINOUS_BOTTLE
    Lead = 279, // LEADS
    ItemFrame = 280, // ITEM_FRAME
    Count = 281
};

inline bool isValidCraftItem(CraftItem item) {
    return item >= CraftItem::WoodenPlanks && item < CraftItem::Count;
}

// BANNER_PATTERN_ITEMS
inline constexpr int BannerPatternItemCount = 10;
inline bool isBannerPatternItem(CraftItem item) {
    return item >= CraftItem::BannerPatternFirst && item <= CraftItem::BannerPatternLast;
}
inline int bannerPatternItemIndex(CraftItem item) {
    return static_cast<int>(item) - static_cast<int>(CraftItem::BannerPatternFirst);
}
inline CraftItem bannerPatternItem(int index) {
    return static_cast<CraftItem>(static_cast<int>(CraftItem::BannerPatternFirst) + index);
}
// textures/items/<name>_banner_pattern.png
inline constexpr const char* BannerPatternItemFiles[BannerPatternItemCount] = {
    "creeper", "skull", "flower",        "mojang",           "globe",
    "piglin",  "flow",  "guster",        "field_masoned",    "bordure_indented"};

inline int craftItemStackLimit(CraftItem item) {
    if (isBannerPatternItem(item))
        return 1;
    if (item == CraftItem::EnderPearl)
        return 16; // REDSTONE_ENDER_PEARL
    if (item == CraftItem::HoneyBottle)
        return 16; // HONEY_BOTTLE
    return (item >= CraftItem::HorseArmorLeather && item <= CraftItem::HorseArmorNetherite) ||
                   item == CraftItem::FilledMap || item == CraftItem::EnchantedBook || item == CraftItem::Trident /* REDSTONE_TRIDENT_ENCHANTS */
               ? 1
               : 64;
}

// POTIONS: filled bottles that can be drunk...
inline bool isDrinkablePotion(CraftItem item) {
    return item == CraftItem::SpeedPotion || item == CraftItem::HealingPotion ||
           item == CraftItem::FireResistancePotion || item == CraftItem::NightVisionPotion ||
           item == CraftItem::RegenerationPotion || item == CraftItem::WaterBreathingPotion ||
           item == CraftItem::JumpBoostPotion || item == CraftItem::SlownessPotion ||
           item == CraftItem::HarmingPotion || item == CraftItem::WeaknessPotion ||
           item == CraftItem::InvisibilityPotion || item == CraftItem::SlowFallingPotion
        || item == CraftItem::PoisonPotion   // REDSTONE_POISON_POTION
        || item == CraftItem::StrengthPotion;   // REDSTONE_STRENGTH_POTION
}
// ...and everything that fits in a brewing stand's three bottle slots.
inline bool isBrewingBottle(CraftItem item) {
    return item == CraftItem::EmptyGlassBottle || item == CraftItem::WaterBottle ||
           item == CraftItem::AwkwardPotion || isDrinkablePotion(item);
}

// REDSTONE_SPLASH_POTIONS: a splash potion is a drinkable potion + gunpowder (brewing stand).
inline CraftItem splashFromPotion(CraftItem potion) {
    switch (potion) {
    case CraftItem::PoisonPotion: return CraftItem::SplashPoisonPotion;   // REDSTONE_POISON_POTION
    case CraftItem::StrengthPotion: return CraftItem::SplashStrengthPotion;   // REDSTONE_STRENGTH_POTION
    case CraftItem::SpeedPotion:
        return CraftItem::SplashSpeedPotion;
    case CraftItem::FireResistancePotion:
        return CraftItem::SplashFireResistancePotion;
    case CraftItem::NightVisionPotion:
        return CraftItem::SplashNightVisionPotion;
    case CraftItem::RegenerationPotion:
        return CraftItem::SplashRegenerationPotion;
    case CraftItem::WaterBreathingPotion:
        return CraftItem::SplashWaterBreathingPotion;
    case CraftItem::JumpBoostPotion:
        return CraftItem::SplashJumpBoostPotion;
    case CraftItem::SlownessPotion:
        return CraftItem::SplashSlownessPotion;
    case CraftItem::InvisibilityPotion:
        return CraftItem::SplashInvisibilityPotion;
    case CraftItem::WeaknessPotion:
        return CraftItem::SplashWeaknessPotion;
    case CraftItem::HarmingPotion:
        return CraftItem::SplashHarmingPotion;
    case CraftItem::HealingPotion:
        return CraftItem::SplashHealingPotion;
    default:
        return CraftItem::None;
    }
}
inline CraftItem potionFromSplash(CraftItem splash) {
    switch (splash) {
    case CraftItem::SplashPoisonPotion: return CraftItem::PoisonPotion;   // REDSTONE_POISON_POTION
    case CraftItem::SplashStrengthPotion: return CraftItem::StrengthPotion;   // REDSTONE_STRENGTH_POTION
    case CraftItem::SplashSpeedPotion:
        return CraftItem::SpeedPotion;
    case CraftItem::SplashFireResistancePotion:
        return CraftItem::FireResistancePotion;
    case CraftItem::SplashNightVisionPotion:
        return CraftItem::NightVisionPotion;
    case CraftItem::SplashRegenerationPotion:
        return CraftItem::RegenerationPotion;
    case CraftItem::SplashWaterBreathingPotion:
        return CraftItem::WaterBreathingPotion;
    case CraftItem::SplashJumpBoostPotion:
        return CraftItem::JumpBoostPotion;
    case CraftItem::SplashSlownessPotion:
        return CraftItem::SlownessPotion;
    case CraftItem::SplashInvisibilityPotion:
        return CraftItem::InvisibilityPotion;
    case CraftItem::SplashWeaknessPotion:
        return CraftItem::WeaknessPotion;
    case CraftItem::SplashHarmingPotion:
        return CraftItem::HarmingPotion;
    case CraftItem::SplashHealingPotion:
        return CraftItem::HealingPotion;
    default:
        return CraftItem::None;
    }
}
inline bool isSplashPotion(CraftItem item) {
    return potionFromSplash(item) != CraftItem::None;
}

// DYES
inline bool isDyeItem(CraftItem item) {
    return item >= CraftItem::WhiteDye && item <= CraftItem::BlackDye;
}
inline DyeColor dyeColorOf(CraftItem item) {
    return static_cast<DyeColor>(static_cast<int>(item) - static_cast<int>(CraftItem::WhiteDye));
}
inline CraftItem dyeItemOf(DyeColor color) {
    return static_cast<CraftItem>(static_cast<int>(CraftItem::WhiteDye) + static_cast<int>(color));
}

inline bool isDyedBedItem(CraftItem item) {
    return item >= CraftItem::WhiteBed && item <= CraftItem::BlackBed;
}

inline DyeColor bedItemColor(CraftItem item) {
    if (!isDyedBedItem(item))
        return DyeColor::White;
    return static_cast<DyeColor>(static_cast<int>(item) - static_cast<int>(CraftItem::WhiteBed));
}

inline CraftItem dyedBedItemOf(DyeColor color) {
    const int index = std::clamp(static_cast<int>(color), 0, 15);
    return static_cast<CraftItem>(static_cast<int>(CraftItem::WhiteBed) + index);
}

inline bool isDyedWoolItem(CraftItem item) {
    return item >= CraftItem::WhiteWool && item <= CraftItem::BlackWool;
}

inline DyeColor woolItemColor(CraftItem item) {
    if (!isDyedWoolItem(item))
        return DyeColor::White;
    return static_cast<DyeColor>(static_cast<int>(item) - static_cast<int>(CraftItem::WhiteWool));
}

inline CraftItem dyedWoolItemOf(DyeColor color) {
    const int index = std::clamp(static_cast<int>(color), 0, 15);
    return static_cast<CraftItem>(static_cast<int>(CraftItem::WhiteWool) + index);
}

// WOOD_DOORS: the extra plank kinds (the same order as Block::SprucePlanks ... PoplarPlanks).
inline bool isExtraPlanksItem(CraftItem item) {
    return item >= CraftItem::SprucePlanks && item <= CraftItem::PoplarPlanks;
}

// Every kind of planks. Recipes written with CraftItem::WoodenPlanks accept any of them.
inline bool isPlanksItem(CraftItem item) {
    return item == CraftItem::WoodenPlanks || item == CraftItem::JunglePlanks ||
           item == CraftItem::AcaciaPlanks || item == CraftItem::BirchPlanks ||
           item == CraftItem::DarkOakPlanks || isExtraPlanksItem(item);
}

// The block a planks item places (Air for oak / jungle / acacia planks, which have none).
inline Block planksBlockOf(CraftItem item) {
    if (item == CraftItem::WoodenPlanks) // OAK_PLANKS
        return Block::OakPlanks;
    if (item == CraftItem::BirchPlanks)
        return Block::BirchPlanks;
    if (item == CraftItem::DarkOakPlanks)
        return Block::DarkOakPlanks;
    if (isExtraPlanksItem(item)) {
        return static_cast<Block>(static_cast<int>(Block::SprucePlanks) + static_cast<int>(item) -
                                  static_cast<int>(CraftItem::SprucePlanks));
    }
    return Block::Air;
}

inline bool isDoorItem(CraftItem item) {
    return item == CraftItem::OakDoor ||
           (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor) ||
           (item >= CraftItem::IronDoor && item <= CraftItem::OxidizedCopperDoor) ||
           item == CraftItem::WaxedOxidizedCopperDoor;
}

// Wood type of a door item: 0 = oak, 1..12 as in Chunk.hpp.
inline int doorItemWoodType(CraftItem item) {
    if (item == CraftItem::WaxedOxidizedCopperDoor)
        return FirstMetalDoorType + 5;
    if (item >= CraftItem::IronDoor && item <= CraftItem::OxidizedCopperDoor) {
        return FirstMetalDoorType + static_cast<int>(item) - static_cast<int>(CraftItem::IronDoor);
    }
    if (item >= CraftItem::SpruceDoor && item <= CraftItem::PoplarDoor) {
        return 1 + static_cast<int>(item) - static_cast<int>(CraftItem::SpruceDoor);
    }
    return 0;
}

inline CraftItem doorItemOf(int woodType) {
    if (woodType <= 0 || woodType >= WoodTypeCount)
        return CraftItem::OakDoor;
    if (woodType == FirstMetalDoorType + 5)
        return CraftItem::WaxedOxidizedCopperDoor;
    if (woodType >= FirstMetalDoorType) {
        return static_cast<CraftItem>(static_cast<int>(CraftItem::IronDoor) + woodType -
                                      FirstMetalDoorType);
    }
    return static_cast<CraftItem>(static_cast<int>(CraftItem::SpruceDoor) + woodType - 1);
}

inline UiTextureTile doorItemUiTile(CraftItem item) {
    const int type = doorItemWoodType(item);
    if (type == FirstMetalDoorType + 5)
        return UiTextureTile::OxidizedCopperDoor;
    if (type >= FirstMetalDoorType) {
        return static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::IronDoor) + type -
                                          FirstMetalDoorType);
    }
    return type <= 0
               ? UiTextureTile::OakDoor
               : static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::SpruceDoor) + type - 1);
}

inline UiTextureTile extraPlanksUiTile(CraftItem item) {
    return static_cast<UiTextureTile>(static_cast<int>(UiTextureTile::SprucePlanks) +
                                      static_cast<int>(item) -
                                      static_cast<int>(CraftItem::SprucePlanks));
}

struct ItemStack {
    Block type{Block::Air};
    int count{0};
    ToolType tool{ToolType::None};
    int durability{0};
    CraftItem craftItem{CraftItem::None};
    // Appended to preserve existing aggregate initializers.
    ArmorType armor{ArmorType::None};
    std::uint8_t unbreakingLevel{0};
    bool mending{false};
    std::uint8_t efficiencyLevel{0};
    EnchantmentLevels extraEnchantments{};

    bool empty() const {
        return type == Block::Air && tool == ToolType::None && craftItem == CraftItem::None &&
               armor == ArmorType::None;
    }
    bool isTool() const {
        return tool != ToolType::None;
    }
    bool isCraftItem() const {
        return craftItem != CraftItem::None;
    }
    bool isArmor() const {
        return armor != ArmorType::None;
    }
};

class Inventory {
  public:
    static constexpr std::size_t MainSlotCount = 27;
    static constexpr std::size_t HotbarSlotCount = 9;
    static constexpr std::size_t SlotCount = MainSlotCount + HotbarSlotCount;
    static constexpr int MaximumStackSize = 64;

    Inventory();

    const ItemStack& slot(std::size_t index) const;
    bool setSlot(std::size_t index, ItemStack stack);
    int add(Block type, int count);
    int add(CraftItem type, int count);
    bool addTool(ToolType tool);
    bool addTool(ToolType tool, int durability);
    bool addFlintAndSteel(int durability = 64);
    bool damageTool(std::size_t index, ToolType expectedTool, int amount = 1);
    bool damageFlintAndSteel(std::size_t index);
    bool addBow(int durability = 384); // BOW_PICKUP_DURABILITY
    bool damageBow(std::size_t index); // BOW_PICKUP_DURABILITY
    bool damageArmor(std::size_t index, ArmorType expectedArmor, int amount = 1);
    bool setEnchantments(std::size_t index, int unbreakingLevel, bool mending);
    bool setEfficiencyLevel(std::size_t index, int efficiencyLevel);
    int repairMendingItems(int experiencePoints);
    bool remove(std::size_t index, int count);
    int remove(Block type, int count);
    int remove(CraftItem type, int count);
    int count(Block type) const;
    int count(CraftItem type) const;
    bool addArmor(ArmorType armor);
    bool addArmor(ItemStack stack);
    bool selectHotbar(std::size_t index);
    std::size_t selectedHotbar() const {
        return selected;
    }
    const ItemStack& selectedStack() const {
        return slots[MainSlotCount + selected];
    }
    bool transfer(std::size_t source, std::size_t destination);
    bool moveCarried(std::size_t destination, ItemStack& carried);
    bool moveCarriedOne(std::size_t destination, ItemStack& carried);
    // Right click: pick up half of a stack, or place a single carried item.
    bool moveCarriedSplit(std::size_t destination, ItemStack& carried);
    // Shift + click: main inventory <-> hotbar. Returns true if anything moved.
    bool quickMove(std::size_t source);
    // Double click: gather every compatible stack into the carried stack.
    bool collectToCarried(ItemStack& carried);
    // Number keys over a slot: swap it with a hotbar slot.
    bool swapWithHotbar(std::size_t slotIndex, std::size_t hotbarIndex);
    // Q / Ctrl+Q: remove one item (or the whole stack) from a slot.
    bool takeFromSlot(std::size_t index, bool wholeStack, ItemStack& taken);
    const std::array<ItemStack, SlotCount>& slotsView() const {
        return slots;
    }
    static bool isValidBlock(Block type);

    // Equipped armor slots: helmet, chestplate, leggings, boots.
    const ItemStack& equippedArmor(ArmorSlot slot) const;
    bool setEquippedArmor(ArmorSlot slot, ItemStack stack);
    // Left/right click on an armor slot while holding `carried`:
    //  - empty hand: take the equipped piece into the hand
    //  - matching armor piece in hand: equip it (swap if the slot is occupied)
    bool equipCarried(ArmorSlot slot, ItemStack& carried);
    // Shift/right click on an armor item in the inventory: equip it (swaps with
    // the piece already worn). Returns false if the slot does not hold armor.
    bool quickEquip(std::size_t slotIndex);
    // Shift click on an armor slot: move the worn piece back into the inventory.
    bool quickUnequip(ArmorSlot slot);

    const std::array<ItemStack, ArmorSlotCount>& equippedArmorView() const {
        return equipped;
    }
    bool damageEquippedArmor(int amount = 1);

  private:
    std::array<ItemStack, SlotCount> slots{};
    std::size_t selected{0};
    std::array<ItemStack, ArmorSlotCount> equipped{};

    static bool validStack(ItemStack stack);
};

// STACK_LIMIT: how many of this item one slot takes (banners stop at 16, as in Minecraft).
// Saves may still hold bigger old stacks: they are kept, but nothing is added to them.
inline int itemStackLimit(const ItemStack& stack) {
    if (stack.isCraftItem())
        return craftItemStackLimit(stack.craftItem);
    return isBannerBlock(stack.type) ? 16 : Inventory::MaximumStackSize;
}

const char* blockDisplayName(Block block);
const char* craftItemDisplayName(CraftItem item);
const char* armorDisplayName(ArmorType armor);
const char* itemDisplayName(const ItemStack& item);
bool shouldDisplayStackCount(int count);
bool moveOneCarried(ItemStack& target, ItemStack& carried);

// True when both stacks hold the same stackable (non-tool) item.
bool stacksMerge(const ItemStack& a, const ItemStack& b);
// Left click on any slot-like container (inventory slot or crafting cell).
bool placeCarried(ItemStack& target, ItemStack& carried);
// Right click on any slot-like container.
bool splitCarried(ItemStack& target, ItemStack& carried);
// Moves as much of `stack` as fits into the inventory; the remainder stays in
// `stack`. Returns true when the stack was inserted completely.
bool insertStack(Inventory& inventory, ItemStack& stack);
