#pragma once

#include <GL/glew.h>

#include <string>
#include <vector>

enum class UiTextureTile : int {
    WoodenPickaxe,
    WoodenAxe,
    Stick,
    Slot,
    WoodenPlanks,
    RecipeSlotCraftable,
    RecipeSlotUncraftable,
    RecipeBookButton,
    RecipeBookButtonHighlighted,
    JunglePlanks,
    AcaciaPlanks,
    StonePickaxe,
    StoneAxe,
    IronPickaxe,
    IronAxe,
    IronSword,
    Coal,
    RawIron,
    Diamond,
    DiamondPickaxe,
    DiamondAxe,
    DiamondSword,
    IronIngot,
    Charcoal,
    RawBeef,
    CookedBeef,
    RawMutton,
    CookedMutton,
    RottenFlesh,
    WheatSeeds,
    Apple,
    Shield,
    Bed,
    Wool,
    Flint,
    FlintAndSteel,
    Gunpowder,
    Leather,
    Shears,
    RawCopper,
    CopperIngot,
    RawGold,
    GoldIngot,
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
    GoldenPickaxe,
    GoldenAxe,
    GoldenShovel,
    GoldenHoe,
    GoldenSword,
    CopperPickaxe,
    CopperAxe,
    CopperShovel,
    CopperHoe,
    CopperSword,
    NetheritePickaxe,
    NetheriteAxe,
    NetheriteShovel,
    NetheriteHoe,
    NetheriteSword,
    Wheat,
    Carrot,
    Potato,
    RawRabbit,
    CookedRabbit,
    RabbitFoot,
    Bucket,
    WaterBucket,
    RawChicken,
    CookedChicken,
    Feather,
    Egg,
    BirchPlanks,
    SweetBerries,
    DarkOakPlanks,
    Brush,
    ArmadilloScute,
    DriedKelp,    // DRIED_KELP
    Snowball,     // SNOWBALL
    Kelp,         // KELP
    RawCod,       // FISH_ITEMS
    RawSalmon,    // FISH_ITEMS
    TropicalFish, // FISH_ITEMS
    CookedCod,    // FISH_ITEMS
    CookedSalmon, // FISH_ITEMS
    InkSac,       // FISH_ITEMS
    // DYES: DyeColor order
    WhiteDye,
    OrangeDye,
    MagentaDye,
    LightBlueDye,
    YellowDye,
    LimeDye,
    PinkDye,
    GrayDye,
    LightGrayDye,
    CyanDye,
    PurpleDye,
    BlueDye,
    BrownDye,
    GreenDye,
    RedDye,
    BlackDye,
    ClayBall,
    Brick,
    FlowerPot,
    OakDoor,
    WhiteWool,
    OrangeWool,
    MagentaWool,
    LightBlueWool,
    YellowWool,
    LimeWool,
    PinkWool,
    GrayWool,
    LightGrayWool,
    CyanWool,
    PurpleWool,
    BlueWool,
    BrownWool,
    GreenWool,
    RedWool,
    BlackWool,
    // WOOD_DOORS: planks icons of the new woods, then one door icon per wood (1..12).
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
    BrewingStand, // BREWING_STAND,
    // METAL_DOORS: one door icon per metal.
    IronDoor,
    CopperDoor,
    ExposedCopperDoor,
    WeatheredCopperDoor,
    OxidizedCopperDoor,
    LapisLazuli,
    RedstoneDust,
    EmptyGlassBottle,
    NetherWart,
    WaterBottle,
    AwkwardPotion,
    Sugar,
    SugarCane,
    SpeedPotion,
    MelonSlice,
    GoldNugget,
    GlisteringMelonSlice,
    HealingPotion,
    MagmaCream,
    FireResistancePotion,

    NautilusShell,
    SlimeBall,    // SLIME_LOOT
    GoldenCarrot, // GOLDEN_CARROT: tile 173, the last free cell of the atlas
    Pufferfish,
    Saddle,
    NightVisionPotion,    // POTIONS_2: tile 176
    RegenerationPotion,   // POTIONS_2: tile 177 (UiRows is 30 = 180 tiles)
    WaterBreathingPotion, // POTIONS_3: tile 178
    JumpBoostPotion,      // POTIONS_3: tile 179, the last cell of the 30-row atlas,
    // WOOD_FENCE_ITEMS: icons of the fences (13) and the fence gates (13)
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
    MilkBucket, // MILK_BUCKET: tile 206 (UiRows is 36 = 216 tiles)
    HorseArmorLeather,
    HorseArmorCopper,
    HorseArmorIron,
    HorseArmorGold,
    HorseArmorDiamond,
    HorseArmorNetherite,
    Bone,               // SKELETON
    Arrow,              // SKELETON
    String,             // SPIDER_LOOT: tile 215
    SpiderEye,          // SPIDER_LOOT: tile 216 (UiRows raised to 37 = 222 tiles)
    FermentedSpiderEye, // FERMENTED_SPIDER_EYE: tile 217
    SlownessPotion,     // FERMENTED_SPIDER_EYE: tile 218
    HarmingPotion,      // FERMENTED_SPIDER_EYE: tile 219
    WeaknessPotion,     // FERMENTED_SPIDER_EYE: tile 220
    InvisibilityPotion, // INVISIBILITY: tile 221
    Bread,
    BakedPotato,
    PoisonousPotato, // tile 224, requires 38 UI atlas rows
    Bow,             // PLAYER_BOW,
    // WOOD_SIGN_ITEMS: the sign icons, one per wood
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
    TurtleScute,        // TURTLE_SCUTE: the last tile, so no other icon moves
    BowPulling0,        // BOW_ANIM
    BowPulling1,        // BOW_ANIM
    BowPulling2,        // BOW_ANIM
    GlowstoneDust,      // GLOWSTONE_DUST: tile 243
    AxolotlBucket,      // AXOLOTL_BUCKET: the last tile, so no other icon moves
    CodBucket,          // FISH_BUCKET
    SalmonBucket,       // FISH_BUCKET
    PufferfishBucket,   // FISH_BUCKET
    TropicalFishBucket, // FISH_BUCKET
    GlowBerries,        // LUSH_GLOW_BERRIES
    TadpoleBucket,      // TADPOLE_BUCKET
    GoldenApple,        // GOLDEN_APPLE: tile 251
    Paper,              // CARTOGRAPHY_TABLE: the last tile, so no other icon moves
    LavaBucket,         // LAVA_BUCKET
    CopperNugget,
    IronNugget,
    Book,
    Compass, // MAPS: the last tiles, so no other icon moves
    EmptyMap,
    FilledMap,
    RepeaterItem = 264,
    RedstoneTorchItem,
    CompassFrame1,
    CompassFrame2,
    CompassFrame3,
    CompassFrame4,
    CompassFrame5,
    CompassFrame6,
    CompassFrame7,
    CompassFrame8,
    CompassFrame9,
    CompassFrame10,
    CompassFrame11,
    CompassFrame12,
    CompassFrame13,
    CompassFrame14,
    CompassFrame15,
    CompassFrame16,
    CompassFrame17,
    CompassFrame18,
    CompassFrame19,
    CompassFrame20,
    CompassFrame21,
    CompassFrame22,
    CompassFrame23,
    CompassFrame24,
    CompassFrame25,
    CompassFrame26,
    CompassFrame27,
    CompassFrame28,
    CompassFrame29,
    CompassFrame30,
    CompassFrame31,
    // SPEARS: tiles 297..302, the last tiles so no other icon moves
    WoodenSpear,
    StoneSpear,
    CopperSpear,
    IronSpear,
    GoldenSpear,
    DiamondSpear,
    // HOPPER_BLOCK: item icon, tile 303 (items/hopper.png, loaded at runtime like the brewing
    // stand)
    Hopper,
    // PRISMARINE: preserve all previous UI tile indices.
    PrismarineShard,
    PrismarineCrystals,
    // REDSTONE_COMPARATOR: quartz ingredient and comparator item.
    Quartz,
    Comparator,
    EnchantedBook,
    // HONEY_BOTTLE: item icon, tile 309 (items/honey_bottle.png)
    HoneyBottle,
    EnderPearl, // REDSTONE_ENDER_PEARL (tile 310)
    MinecartIcon,
    PhantomMembrane = 321,            // REDSTONE_SLOW_FALLING: tile 321
    SlowFallingPotion = 322,          // REDSTONE_SLOW_FALLING: tile 322
    SplashSpeedPotion = 323,          // REDSTONE_SPLASH_ICONS
    SplashFireResistancePotion = 324, // REDSTONE_SPLASH_ICONS
    SplashNightVisionPotion = 325,    // REDSTONE_SPLASH_ICONS
    SplashRegenerationPotion = 326,   // REDSTONE_SPLASH_ICONS
    SplashWaterBreathingPotion = 327, // REDSTONE_SPLASH_ICONS
    SplashJumpBoostPotion = 328,      // REDSTONE_SPLASH_ICONS
    SplashSlownessPotion = 329,       // REDSTONE_SPLASH_ICONS
    SplashInvisibilityPotion = 330,   // REDSTONE_SPLASH_ICONS
    SplashWeaknessPotion = 331,       // REDSTONE_SPLASH_ICONS
    SplashHarmingPotion = 332,        // REDSTONE_SPLASH_ICONS
    SplashHealingPotion = 333,        // REDSTONE_SPLASH_ICONS
    CocoaBeans = 335,                 // COCOA
    PoisonPotion = 336,               // REDSTONE_POISON_POTION
    SplashPoisonPotion = 337,         // REDSTONE_POISON_POTION
    Emerald = 338,                    // VILLAGER_TRADES: assets/textures/items/emerald.png
    Beetroot = 339,                   // VILLAGER_TRADES: assets/textures/items/beetroot.png
    Cookie = 340,                     // COCOA_RECIPES
    Trident = 341,                    // REDSTONE_TRIDENT_ITEM
    RabbitHide,
    PumpkinPie,
    RabbitStew,
    Clock,
    BannerPatternItem, // BANNER_PATTERN_ITEMS: ten tiles, 346..355
    BannerPatternItemLast = BannerPatternItem + 9,
    FirstBoat = 1342, // BOAT: tiles 1342..1361, see BoatTypes.hpp
    Boat = 1361,
    BlazeRod = 1362,    // REDSTONE_BLAZE_GHAST_ITEMS
    GhastTear = 1363,   // REDSTONE_BLAZE_GHAST_ITEMS
    BlazePowder = 1364, // REDSTONE_BLAZE_POWDER
    Totem = 1365,       // RAID
    AncientDebris = 1366, // NETHERITE
    NetheriteScrap = 1367,
    NetheriteIngot = 1368,
    StrengthPotion = 1369,       // REDSTONE_STRENGTH_POTION
    SplashStrengthPotion = 1370, // REDSTONE_STRENGTH_POTION
    GlowInkSac = 1371, // GLOW_INK
    ArmorStand = 1372, // ARMOR_STAND
    OminousBottle = 1373, // OMINOUS_BOTTLE
    Lead = 1374, // LEADS
    ItemFrame = 1375, // ITEM_FRAME
};

// BOW_ANIM: which picture the bow in the hand shows: 0 = at rest, 1..3 = being drawn.
// main.cpp sets it every frame, HandRenderer reads it.
inline int bowHandFrame = 0;

struct LoadedImage {
    int width{0};
    int height{0};
    std::vector<unsigned char> rgba; // width * height * 4, top row first
};

// Decodes any PNG (palette, grey, RGB...) to RGBA8.
bool loadPngRgba(const std::string& path, LoadedImage& image);
// Uploads an image with nearest filtering and edge clamping; 0 on failure.
GLuint createTexture(const LoadedImage& image);
GLuint loadTextureAtlas(const std::string& path);
