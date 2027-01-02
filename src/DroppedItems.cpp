#include "BoatTypes.hpp"
#include "BellShape.hpp"
#include "BannerShape.hpp"
#include "DroppedItems.hpp"
#include "CompassIcon.hpp" // COMPASS
#include "TextureAtlas.hpp"
#include "TextureAtlasLayout.hpp"

#include "Chunk.hpp"
#include "ShapedShape.hpp" // SHAPED_BLOCKS
#include "World.hpp"

#include <algorithm>
#include <array>
#include <chrono>
#include <cmath>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <iostream>
#include <limits>
#include <random>
#include <system_error>

namespace {

constexpr std::array<std::uint8_t, 8> Magic{{'M', 'V', 'D', 'R', 'O', 'P', '0', '1'}};
constexpr std::uint32_t PreviousVersion = 4;
constexpr std::uint32_t DimensionVersion = 5;
constexpr std::uint32_t LegacyEnchantVersion = 6;   // REDSTONE_TRIDENT_ENCHANTS: 7 (or 11) enchantment bytes
constexpr std::uint32_t PreviousEnchantVersion = 7;   // REDSTONE_TRIDENT_RIPTIDE: 13 enchantment bytes
constexpr std::uint32_t ByteItemVersion = 8; // CraftItem saved in one byte
constexpr std::uint32_t Version = 9;   // REDSTONE_TRIDENT_RIPTIDE: SavedEnchantmentSlots bytes
constexpr std::uint32_t MaximumSavedItems = 100000;
constexpr float ItemHalfSize = 0.16f;
constexpr float ItemHalfHeight = 0.16f;

int craftItemTile(CraftItem item) {
    if (isBannerPatternItem(item)) // BANNER_PATTERN_ITEMS
        return static_cast<int>(UiTextureTile::BannerPatternItem) + bannerPatternItemIndex(item);
    switch (item) {
    case CraftItem::WoodenPlanks:
        return static_cast<int>(UiTextureTile::WoodenPlanks);
    case CraftItem::JunglePlanks:
        return static_cast<int>(UiTextureTile::JunglePlanks);
    case CraftItem::AcaciaPlanks:
        return static_cast<int>(UiTextureTile::AcaciaPlanks);
    case CraftItem::BirchPlanks:
        return static_cast<int>(UiTextureTile::BirchPlanks);
    case CraftItem::DarkOakPlanks:
        return static_cast<int>(UiTextureTile::DarkOakPlanks);
    case CraftItem::SprucePlanks:
        return static_cast<int>(UiTextureTile::SprucePlanks);
    case CraftItem::MangrovePlanks:
        return static_cast<int>(UiTextureTile::MangrovePlanks);
    case CraftItem::CherryPlanks:
        return static_cast<int>(UiTextureTile::CherryPlanks);
    case CraftItem::PaleOakPlanks:
        return static_cast<int>(UiTextureTile::PaleOakPlanks);
    case CraftItem::BambooPlanks:
        return static_cast<int>(UiTextureTile::BambooPlanks);
    case CraftItem::CrimsonPlanks:
        return static_cast<int>(UiTextureTile::CrimsonPlanks);
    case CraftItem::WarpedPlanks:
        return static_cast<int>(UiTextureTile::WarpedPlanks);
    case CraftItem::PoplarPlanks:
        return static_cast<int>(UiTextureTile::PoplarPlanks);
    case CraftItem::SweetBerries:
        return static_cast<int>(UiTextureTile::SweetBerries);
    case CraftItem::CocoaBeans: // COCOA
        return static_cast<int>(UiTextureTile::CocoaBeans);
    case CraftItem::Cookie: // COCOA_RECIPES
        return static_cast<int>(UiTextureTile::Cookie);
    case CraftItem::GlowBerries:
        return static_cast<int>(UiTextureTile::GlowBerries); // LUSH_GLOW_BERRIES
    case CraftItem::Bow:
        return static_cast<int>(UiTextureTile::Bow); // PLAYER_BOW
    case CraftItem::Bone:
        return static_cast<int>(UiTextureTile::Bone); // SKELETON
    case CraftItem::BoneMeal:
        return static_cast<int>(UiTextureTile::WhiteDye); // COMPOSTER
    case CraftItem::EnchantedBook:
        return static_cast<int>(UiTextureTile::EnchantedBook);
    case CraftItem::Arrow:
        return static_cast<int>(UiTextureTile::Arrow); // SKELETON
    case CraftItem::SlimeBall:
        return static_cast<int>(UiTextureTile::SlimeBall); // SLIME_LOOT
    case CraftItem::GoldenCarrot:
        return static_cast<int>(UiTextureTile::GoldenCarrot); // GOLDEN_CARROT
    case CraftItem::NightVisionPotion:
        return static_cast<int>(UiTextureTile::NightVisionPotion); // POTIONS_2
    case CraftItem::RegenerationPotion:
        return static_cast<int>(UiTextureTile::RegenerationPotion); // POTIONS_2
    case CraftItem::WaterBreathingPotion:
        return static_cast<int>(UiTextureTile::WaterBreathingPotion); // POTIONS_3
    case CraftItem::JumpBoostPotion:
        return static_cast<int>(UiTextureTile::JumpBoostPotion); // POTIONS_3
    case CraftItem::MilkBucket:
        return static_cast<int>(UiTextureTile::MilkBucket); // MILK_BUCKET
    case CraftItem::String:
        return static_cast<int>(UiTextureTile::String); // SPIDER_LOOT
    case CraftItem::SpiderEye:
        return static_cast<int>(UiTextureTile::SpiderEye); // SPIDER_LOOT
    case CraftItem::GoldenApple:
        return static_cast<int>(UiTextureTile::GoldenApple); // GOLDEN_APPLE
    case CraftItem::GlowstoneDust:
        return static_cast<int>(UiTextureTile::GlowstoneDust); // GLOWSTONE_DUST
    case CraftItem::FermentedSpiderEye:
        return static_cast<int>(UiTextureTile::FermentedSpiderEye); // FERMENTED_SPIDER_EYE
    case CraftItem::SlownessPotion:
        return static_cast<int>(UiTextureTile::SlownessPotion); // FERMENTED_SPIDER_EYE
    case CraftItem::SplashSpeedPotion:
        return static_cast<int>(UiTextureTile::SplashSpeedPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashFireResistancePotion:
        return static_cast<int>(UiTextureTile::SplashFireResistancePotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashNightVisionPotion:
        return static_cast<int>(UiTextureTile::SplashNightVisionPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashRegenerationPotion:
        return static_cast<int>(UiTextureTile::SplashRegenerationPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashWaterBreathingPotion:
        return static_cast<int>(UiTextureTile::SplashWaterBreathingPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashJumpBoostPotion:
        return static_cast<int>(UiTextureTile::SplashJumpBoostPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashSlownessPotion:
        return static_cast<int>(UiTextureTile::SplashSlownessPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashInvisibilityPotion:
        return static_cast<int>(UiTextureTile::SplashInvisibilityPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashWeaknessPotion:
        return static_cast<int>(UiTextureTile::SplashWeaknessPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashHarmingPotion:
        return static_cast<int>(UiTextureTile::SplashHarmingPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::SplashHealingPotion:
        return static_cast<int>(UiTextureTile::SplashHealingPotion); // REDSTONE_SPLASH_ICONS
    case CraftItem::PoisonPotion: return static_cast<int>(UiTextureTile::PoisonPotion);   // REDSTONE_POISON_POTION
    case CraftItem::SplashPoisonPotion: return static_cast<int>(UiTextureTile::SplashPoisonPotion);   // REDSTONE_POISON_POTION
    case CraftItem::StrengthPotion: return static_cast<int>(UiTextureTile::StrengthPotion);   // REDSTONE_STRENGTH_POTION
    case CraftItem::SplashStrengthPotion: return static_cast<int>(UiTextureTile::SplashStrengthPotion);   // REDSTONE_STRENGTH_POTION
    case CraftItem::Trident: return static_cast<int>(UiTextureTile::Trident);   // REDSTONE_TRIDENT_ITEM
    case CraftItem::HarmingPotion:
        return static_cast<int>(UiTextureTile::HarmingPotion); // FERMENTED_SPIDER_EYE
    case CraftItem::WeaknessPotion:
        return static_cast<int>(UiTextureTile::WeaknessPotion); // FERMENTED_SPIDER_EYE
    case CraftItem::InvisibilityPotion:
        return static_cast<int>(UiTextureTile::InvisibilityPotion); // INVISIBILITY
    case CraftItem::PhantomMembrane:
        return static_cast<int>(UiTextureTile::PhantomMembrane); // REDSTONE_SLOW_FALLING
    case CraftItem::BlazeRod:
        return static_cast<int>(UiTextureTile::BlazeRod); // REDSTONE_BLAZE_GHAST_ITEMS
    case CraftItem::GhastTear:
        return static_cast<int>(UiTextureTile::GhastTear); // REDSTONE_BLAZE_GHAST_ITEMS
    case CraftItem::BlazePowder:
        return static_cast<int>(UiTextureTile::BlazePowder); // REDSTONE_BLAZE_POWDER
    case CraftItem::SlowFallingPotion:
        return static_cast<int>(UiTextureTile::SlowFallingPotion); // REDSTONE_SLOW_FALLING
    case CraftItem::Bread:
        return static_cast<int>(UiTextureTile::Bread);
    case CraftItem::BakedPotato:
        return static_cast<int>(UiTextureTile::BakedPotato);
    case CraftItem::PoisonousPotato:
        return static_cast<int>(UiTextureTile::PoisonousPotato);
    case CraftItem::HorseArmorLeather:
        return static_cast<int>(UiTextureTile::HorseArmorLeather);
    case CraftItem::HorseArmorCopper:
        return static_cast<int>(UiTextureTile::HorseArmorCopper);
    case CraftItem::HorseArmorIron:
        return static_cast<int>(UiTextureTile::HorseArmorIron);
    case CraftItem::HorseArmorGold:
        return static_cast<int>(UiTextureTile::HorseArmorGold);
    case CraftItem::HorseArmorDiamond:
        return static_cast<int>(UiTextureTile::HorseArmorDiamond);
    case CraftItem::HorseArmorNetherite:
        return static_cast<int>(UiTextureTile::HorseArmorNetherite);
    case CraftItem::RawCod:
        return static_cast<int>(UiTextureTile::RawCod); // FISH_ITEMS
    case CraftItem::RawSalmon:
        return static_cast<int>(UiTextureTile::RawSalmon); // FISH_ITEMS
    case CraftItem::TropicalFish:
        return static_cast<int>(UiTextureTile::TropicalFish); // FISH_ITEMS
    case CraftItem::CookedCod:
        return static_cast<int>(UiTextureTile::CookedCod); // FISH_ITEMS
    case CraftItem::CookedSalmon:
        return static_cast<int>(UiTextureTile::CookedSalmon); // FISH_ITEMS
    case CraftItem::InkSac:
        return static_cast<int>(UiTextureTile::InkSac); // FISH_ITEMS
    case CraftItem::Snowball:
        return static_cast<int>(UiTextureTile::Snowball); // SNOWBALL
    case CraftItem::EnderPearl:
        return static_cast<int>(UiTextureTile::EnderPearl); // REDSTONE_ENDER_PEARL
    case CraftItem::ChestMinecart:                          // CHEST_MINECART
        return 320;
    case CraftItem::OakBoat:
            return boatUiTile(CraftItem::OakBoat);
        case CraftItem::OakChestBoat:
            return boatUiTile(CraftItem::OakChestBoat);
        case CraftItem::SpruceBoat:
            return boatUiTile(CraftItem::SpruceBoat);
        case CraftItem::SpruceChestBoat:
            return boatUiTile(CraftItem::SpruceChestBoat);
        case CraftItem::BirchBoat:
            return boatUiTile(CraftItem::BirchBoat);
        case CraftItem::BirchChestBoat:
            return boatUiTile(CraftItem::BirchChestBoat);
        case CraftItem::JungleBoat:
            return boatUiTile(CraftItem::JungleBoat);
        case CraftItem::JungleChestBoat:
            return boatUiTile(CraftItem::JungleChestBoat);
        case CraftItem::AcaciaBoat:
            return boatUiTile(CraftItem::AcaciaBoat);
        case CraftItem::AcaciaChestBoat:
            return boatUiTile(CraftItem::AcaciaChestBoat);
        case CraftItem::DarkOakBoat:
            return boatUiTile(CraftItem::DarkOakBoat);
        case CraftItem::DarkOakChestBoat:
            return boatUiTile(CraftItem::DarkOakChestBoat);
        case CraftItem::MangroveBoat:
            return boatUiTile(CraftItem::MangroveBoat);
        case CraftItem::MangroveChestBoat:
            return boatUiTile(CraftItem::MangroveChestBoat);
        case CraftItem::CherryBoat:
            return boatUiTile(CraftItem::CherryBoat);
        case CraftItem::CherryChestBoat:
            return boatUiTile(CraftItem::CherryChestBoat);
        case CraftItem::PaleOakBoat:
            return boatUiTile(CraftItem::PaleOakBoat);
        case CraftItem::PaleOakChestBoat:
            return boatUiTile(CraftItem::PaleOakChestBoat);
        case CraftItem::PoplarBoat:
            return boatUiTile(CraftItem::PoplarBoat);
        case CraftItem::PoplarChestBoat:
            return boatUiTile(CraftItem::PoplarChestBoat);
        case CraftItem::Minecart:
        return static_cast<int>(UiTextureTile::MinecartIcon); // RAILS
    case CraftItem::DriedKelp:
        return static_cast<int>(UiTextureTile::DriedKelp);
    case CraftItem::ClayBall:
        return static_cast<int>(UiTextureTile::ClayBall);
    case CraftItem::Brick:
        return static_cast<int>(UiTextureTile::Brick);
    case CraftItem::FlowerPot:
        return static_cast<int>(UiTextureTile::FlowerPot);
    case CraftItem::BrewingStand:
        return static_cast<int>(UiTextureTile::BrewingStand); // BREWING_STAND
    case CraftItem::Hopper:
        return static_cast<int>(UiTextureTile::Hopper); // HOPPER_BLOCK
    case CraftItem::HoneyBottle:
        return static_cast<int>(UiTextureTile::HoneyBottle); // HONEY_BOTTLE
    case CraftItem::PrismarineShard:
        return static_cast<int>(UiTextureTile::PrismarineShard); // PRISMARINE
    case CraftItem::PrismarineCrystals:
        return static_cast<int>(UiTextureTile::PrismarineCrystals); // PRISMARINE
    case CraftItem::Quartz:
        return static_cast<int>(UiTextureTile::Quartz); // REDSTONE_COMPARATOR
    case CraftItem::Comparator:
        return static_cast<int>(UiTextureTile::Comparator); // REDSTONE_COMPARATOR
    case CraftItem::OakDoor:
        return static_cast<int>(UiTextureTile::OakDoor);
    case CraftItem::SpruceDoor:
        return static_cast<int>(UiTextureTile::SpruceDoor);
    case CraftItem::BirchDoor:
        return static_cast<int>(UiTextureTile::BirchDoor);
    case CraftItem::JungleDoor:
        return static_cast<int>(UiTextureTile::JungleDoor);
    case CraftItem::AcaciaDoor:
        return static_cast<int>(UiTextureTile::AcaciaDoor);
    case CraftItem::DarkOakDoor:
        return static_cast<int>(UiTextureTile::DarkOakDoor);
    case CraftItem::MangroveDoor:
        return static_cast<int>(UiTextureTile::MangroveDoor);
    case CraftItem::CherryDoor:
        return static_cast<int>(UiTextureTile::CherryDoor);
    case CraftItem::PaleOakDoor:
        return static_cast<int>(UiTextureTile::PaleOakDoor);
    case CraftItem::BambooDoor:
        return static_cast<int>(UiTextureTile::BambooDoor);
    case CraftItem::CrimsonDoor:
        return static_cast<int>(UiTextureTile::CrimsonDoor);
    case CraftItem::WarpedDoor:
        return static_cast<int>(UiTextureTile::WarpedDoor);
    case CraftItem::PoplarDoor:
        return static_cast<int>(UiTextureTile::PoplarDoor);
    case CraftItem::IronDoor:
        return static_cast<int>(UiTextureTile::IronDoor);
    case CraftItem::CopperDoor:
        return static_cast<int>(UiTextureTile::CopperDoor);
    case CraftItem::ExposedCopperDoor:
        return static_cast<int>(UiTextureTile::ExposedCopperDoor);
    case CraftItem::WeatheredCopperDoor:
        return static_cast<int>(UiTextureTile::WeatheredCopperDoor);
    case CraftItem::OxidizedCopperDoor:
        return static_cast<int>(UiTextureTile::OxidizedCopperDoor);
    case CraftItem::LapisLazuli:
        return static_cast<int>(UiTextureTile::LapisLazuli);
    case CraftItem::RedstoneDust:
        return static_cast<int>(UiTextureTile::RedstoneDust);
    case CraftItem::EmptyGlassBottle:
        return static_cast<int>(UiTextureTile::EmptyGlassBottle);
    case CraftItem::NetherWart:
        return static_cast<int>(UiTextureTile::NetherWart);
    case CraftItem::WaterBottle:
        return static_cast<int>(UiTextureTile::WaterBottle);
    case CraftItem::AwkwardPotion:
        return static_cast<int>(UiTextureTile::AwkwardPotion);
    case CraftItem::SpeedPotion:
        return static_cast<int>(UiTextureTile::SpeedPotion);
    case CraftItem::MelonSlice:
        return static_cast<int>(UiTextureTile::MelonSlice);
    case CraftItem::GoldNugget:
        return static_cast<int>(UiTextureTile::GoldNugget);
    case CraftItem::CopperNugget:
        return static_cast<int>(UiTextureTile::CopperNugget);
    case CraftItem::IronNugget:
        return static_cast<int>(UiTextureTile::IronNugget);
    case CraftItem::Book:
        return static_cast<int>(UiTextureTile::Book);
    case CraftItem::GlisteringMelonSlice:
        return static_cast<int>(UiTextureTile::GlisteringMelonSlice);
    case CraftItem::HealingPotion:
        return static_cast<int>(UiTextureTile::HealingPotion);
    case CraftItem::MagmaCream:
        return static_cast<int>(UiTextureTile::MagmaCream);
    case CraftItem::FireResistancePotion:
        return static_cast<int>(UiTextureTile::FireResistancePotion);
    case CraftItem::Sugar:
        return static_cast<int>(UiTextureTile::Sugar);
    case CraftItem::SugarCane:
        return static_cast<int>(UiTextureTile::SugarCane);
    case CraftItem::Kelp:
        return static_cast<int>(UiTextureTile::Kelp);
    case CraftItem::Stick:
        return static_cast<int>(UiTextureTile::Stick);
    case CraftItem::Coal:
        return static_cast<int>(UiTextureTile::Coal);
    case CraftItem::RawIron:
        return static_cast<int>(UiTextureTile::RawIron);
    case CraftItem::RawCopper:
        return static_cast<int>(UiTextureTile::RawCopper);
    case CraftItem::CopperIngot:
        return static_cast<int>(UiTextureTile::CopperIngot);
    case CraftItem::RawGold:
        return static_cast<int>(UiTextureTile::RawGold);
    case CraftItem::GoldIngot:
        return static_cast<int>(UiTextureTile::GoldIngot);
    case CraftItem::Wheat:
        return static_cast<int>(UiTextureTile::Wheat);
    case CraftItem::Carrot:
        return static_cast<int>(UiTextureTile::Carrot);
    case CraftItem::Potato:
        return static_cast<int>(UiTextureTile::Potato);
    case CraftItem::Diamond:
        return static_cast<int>(UiTextureTile::Diamond);
    case CraftItem::IronIngot:
        return static_cast<int>(UiTextureTile::IronIngot);
    case CraftItem::Charcoal:
        return static_cast<int>(UiTextureTile::Charcoal);
    case CraftItem::RawBeef:
        return static_cast<int>(UiTextureTile::RawBeef);
    case CraftItem::CookedBeef:
        return static_cast<int>(UiTextureTile::CookedBeef);
    case CraftItem::RawMutton:
        return static_cast<int>(UiTextureTile::RawMutton);
    case CraftItem::CookedMutton:
        return static_cast<int>(UiTextureTile::CookedMutton);
    case CraftItem::RottenFlesh:
        return static_cast<int>(UiTextureTile::RottenFlesh);
    case CraftItem::WheatSeeds:
        return static_cast<int>(UiTextureTile::WheatSeeds);
    case CraftItem::MelonSeeds: // MELON_STEMS
        return 318;
    case CraftItem::PumpkinSeeds:
        return 319;
    case CraftItem::Beetroot:
        return 311; // BEETROOT_SEEDS
    case CraftItem::BeetrootSeeds:
        return 312;
    case CraftItem::Apple:
        return static_cast<int>(UiTextureTile::Apple);
    case CraftItem::Shield:
        return static_cast<int>(UiTextureTile::Shield);
    case CraftItem::Bed:
        return static_cast<int>(UiTextureTile::Bed);
    case CraftItem::WhiteBed:
    case CraftItem::OrangeBed:
    case CraftItem::MagentaBed:
    case CraftItem::LightBlueBed:
    case CraftItem::YellowBed:
    case CraftItem::LimeBed:
    case CraftItem::PinkBed:
    case CraftItem::GrayBed:
    case CraftItem::LightGrayBed:
    case CraftItem::CyanBed:
    case CraftItem::PurpleBed:
    case CraftItem::BlueBed:
    case CraftItem::BrownBed:
    case CraftItem::GreenBed:
    case CraftItem::RedBed:
    case CraftItem::BlackBed:
        return static_cast<int>(UiTextureTile::Bed);
    case CraftItem::Wool:
        return static_cast<int>(UiTextureTile::Wool);
    case CraftItem::WhiteWool:
    case CraftItem::OrangeWool:
    case CraftItem::MagentaWool:
    case CraftItem::LightBlueWool:
    case CraftItem::YellowWool:
    case CraftItem::LimeWool:
    case CraftItem::PinkWool:
    case CraftItem::GrayWool:
    case CraftItem::LightGrayWool:
    case CraftItem::CyanWool:
    case CraftItem::PurpleWool:
    case CraftItem::BlueWool:
    case CraftItem::BrownWool:
    case CraftItem::GreenWool:
    case CraftItem::RedWool:
    case CraftItem::BlackWool:
        return static_cast<int>(UiTextureTile::WhiteWool) + static_cast<int>(woolItemColor(item));
    case CraftItem::Flint:
        return static_cast<int>(UiTextureTile::Flint);
    case CraftItem::FlintAndSteel:
        return static_cast<int>(UiTextureTile::FlintAndSteel);
    case CraftItem::Gunpowder:
        return static_cast<int>(UiTextureTile::Gunpowder);
    case CraftItem::Leather:
        return static_cast<int>(UiTextureTile::Leather);
    case CraftItem::Bucket:
        return static_cast<int>(UiTextureTile::Bucket);
    case CraftItem::WaterBucket:
        return static_cast<int>(UiTextureTile::WaterBucket);
    case CraftItem::LavaBucket:
        return static_cast<int>(UiTextureTile::LavaBucket); // LAVA_BUCKET
    case CraftItem::RawPorkchop:
        return static_cast<int>(UiTextureTile::RawBeef);
    case CraftItem::CookedPorkchop:
        return static_cast<int>(UiTextureTile::CookedBeef);
    case CraftItem::RawChicken:
        return static_cast<int>(UiTextureTile::RawChicken);
    case CraftItem::CookedChicken:
        return static_cast<int>(UiTextureTile::CookedChicken);
    case CraftItem::Feather:
        return static_cast<int>(UiTextureTile::Feather);
    case CraftItem::Egg:
        return static_cast<int>(UiTextureTile::Egg);
    case CraftItem::NautilusShell:
        return static_cast<int>(UiTextureTile::NautilusShell);
    case CraftItem::Pufferfish:
        return static_cast<int>(UiTextureTile::Pufferfish);
    case CraftItem::Saddle:
        return static_cast<int>(UiTextureTile::Saddle);
    case CraftItem::RawRabbit:
        return static_cast<int>(UiTextureTile::RawRabbit);
    case CraftItem::CookedRabbit:
        return static_cast<int>(UiTextureTile::CookedRabbit);
    case CraftItem::RabbitFoot:
        return static_cast<int>(UiTextureTile::RabbitFoot);
    case CraftItem::TadpoleBucket:
        return static_cast<int>(UiTextureTile::TadpoleBucket); // TADPOLE_BUCKET
    case CraftItem::CodBucket:
        return static_cast<int>(UiTextureTile::CodBucket); // FISH_BUCKET
    case CraftItem::SalmonBucket:
        return static_cast<int>(UiTextureTile::SalmonBucket); // FISH_BUCKET
    case CraftItem::PufferfishBucket:
        return static_cast<int>(UiTextureTile::PufferfishBucket); // FISH_BUCKET
    case CraftItem::TropicalFishBucket:
        return static_cast<int>(UiTextureTile::TropicalFishBucket); // FISH_BUCKET
    case CraftItem::AxolotlBucket:
        return static_cast<int>(UiTextureTile::AxolotlBucket); // AXOLOTL_BUCKET
    case CraftItem::ArmadilloScute:
        return static_cast<int>(UiTextureTile::ArmadilloScute);
    case CraftItem::RabbitHide:
        return static_cast<int>(UiTextureTile::RabbitHide);
    case CraftItem::PumpkinPie:
        return static_cast<int>(UiTextureTile::PumpkinPie);
    case CraftItem::RabbitStew:
        return static_cast<int>(UiTextureTile::RabbitStew);
    case CraftItem::AncientDebris: // NETHERITE
        return static_cast<int>(UiTextureTile::AncientDebris);
    case CraftItem::NetheriteScrap: // NETHERITE
        return static_cast<int>(UiTextureTile::NetheriteScrap);
    case CraftItem::OminousBottle: // OMINOUS_BOTTLE
        return static_cast<int>(UiTextureTile::OminousBottle);
    case CraftItem::GlowInkSac: // GLOW_INK
        return static_cast<int>(UiTextureTile::GlowInkSac);
    case CraftItem::ItemFrame: // ITEM_FRAME
        return static_cast<int>(UiTextureTile::ItemFrame);
    case CraftItem::Lead: // LEADS
        return static_cast<int>(UiTextureTile::Lead);
    case CraftItem::ArmorStand: // ARMOR_STAND
        return static_cast<int>(UiTextureTile::ArmorStand);
    case CraftItem::NetheriteIngot: // NETHERITE
        return static_cast<int>(UiTextureTile::NetheriteIngot);
    case CraftItem::TotemOfUndying:
        return static_cast<int>(UiTextureTile::Totem);
    case CraftItem::Clock:
        return static_cast<int>(UiTextureTile::Clock);
    case CraftItem::Paper:
        return static_cast<int>(UiTextureTile::Paper); // CARTOGRAPHY_TABLE
    case CraftItem::Compass:
        return compassUiTile(); // MAPS
    case CraftItem::EmptyMap:
        return static_cast<int>(UiTextureTile::EmptyMap); // MAPS
    case CraftItem::FilledMap:
        return static_cast<int>(UiTextureTile::FilledMap); // MAPS
    case CraftItem::TurtleScute:
        return static_cast<int>(UiTextureTile::TurtleScute); // TURTLE_SCUTE
    case CraftItem::WhiteDye:
        return static_cast<int>(UiTextureTile::WhiteDye);
    case CraftItem::OrangeDye:
        return static_cast<int>(UiTextureTile::OrangeDye);
    case CraftItem::MagentaDye:
        return static_cast<int>(UiTextureTile::MagentaDye);
    case CraftItem::LightBlueDye:
        return static_cast<int>(UiTextureTile::LightBlueDye);
    case CraftItem::YellowDye:
        return static_cast<int>(UiTextureTile::YellowDye);
    case CraftItem::LimeDye:
        return static_cast<int>(UiTextureTile::LimeDye);
    case CraftItem::PinkDye:
        return static_cast<int>(UiTextureTile::PinkDye);
    case CraftItem::GrayDye:
        return static_cast<int>(UiTextureTile::GrayDye);
    case CraftItem::LightGrayDye:
        return static_cast<int>(UiTextureTile::LightGrayDye);
    case CraftItem::CyanDye:
        return static_cast<int>(UiTextureTile::CyanDye);
    case CraftItem::PurpleDye:
        return static_cast<int>(UiTextureTile::PurpleDye);
    case CraftItem::BlueDye:
        return static_cast<int>(UiTextureTile::BlueDye);
    case CraftItem::BrownDye:
        return static_cast<int>(UiTextureTile::BrownDye);
    case CraftItem::GreenDye:
        return static_cast<int>(UiTextureTile::GreenDye);
    case CraftItem::RedDye:
        return static_cast<int>(UiTextureTile::RedDye);
    case CraftItem::BlackDye:
        return static_cast<int>(UiTextureTile::BlackDye);
    case CraftItem::Emerald: // VILLAGER_TRADES
        return static_cast<int>(UiTextureTile::Emerald);
    case CraftItem::None:
    case CraftItem::CraftingTable:
    case CraftItem::Chest:
    case CraftItem::Furnace:
    case CraftItem::Count:
        return -1;
    }
    return -1;
}

std::array<float, 3> toolTint(ToolType tool) {
    switch (tool) {
    case ToolType::WoodenPickaxe:
    case ToolType::WoodenAxe:
    case ToolType::WoodenShovel:
    case ToolType::WoodenHoe:
    case ToolType::WoodenSword:
    case ToolType::WoodenSpear: // SPEARS_RENDER
        return {0.72f, 0.48f, 0.22f};
    case ToolType::StonePickaxe:
    case ToolType::StoneAxe:
    case ToolType::StoneShovel:
    case ToolType::StoneHoe:
    case ToolType::StoneSword:
    case ToolType::Shears:
    case ToolType::Brush:
    case ToolType::StoneSpear:
        return {0.38f, 0.40f, 0.43f};
    case ToolType::IronPickaxe:
    case ToolType::IronAxe:
    case ToolType::IronShovel:
    case ToolType::IronHoe:
    case ToolType::IronSword:
    case ToolType::IronSpear:
        return {0.36f, 0.40f, 0.44f};
    case ToolType::GoldPickaxe:
    case ToolType::GoldAxe:
    case ToolType::GoldShovel:
    case ToolType::GoldHoe:
    case ToolType::GoldSword:
    case ToolType::GoldSpear:
        return {0.94f, 0.70f, 0.20f};
    case ToolType::DiamondPickaxe:
    case ToolType::DiamondAxe:
    case ToolType::DiamondShovel:
    case ToolType::DiamondHoe:
    case ToolType::DiamondSword:
    case ToolType::DiamondSpear:
        return {0.24f, 0.88f, 0.78f};
    case ToolType::CopperPickaxe:
    case ToolType::CopperAxe:
    case ToolType::CopperShovel:
    case ToolType::CopperHoe:
    case ToolType::CopperSword:
    case ToolType::CopperSpear:
        return {0.88f, 0.43f, 0.30f};
    case ToolType::NetheritePickaxe:
    case ToolType::NetheriteAxe:
    case ToolType::NetheriteShovel:
    case ToolType::NetheriteHoe:
    case ToolType::NetheriteSword:
        return {0.36f, 0.31f, 0.38f};
    default:
        return {0.78f, 0.80f, 0.82f};
    }
}

std::array<float, 3> armorTint(ArmorType armor) {
    switch (armor) {
    case ArmorType::LeatherHelmet:
    case ArmorType::LeatherChestplate:
    case ArmorType::LeatherLeggings:
    case ArmorType::LeatherBoots:
        return {0.72f, 0.39f, 0.22f};
    case ArmorType::DiamondHelmet:
    case ArmorType::DiamondChestplate:
    case ArmorType::DiamondLeggings:
    case ArmorType::DiamondBoots:
        return {0.24f, 0.88f, 0.78f};
    case ArmorType::GoldHelmet:
    case ArmorType::GoldChestplate:
    case ArmorType::GoldLeggings:
    case ArmorType::GoldBoots:
        return {0.94f, 0.70f, 0.20f};
    case ArmorType::NetheriteHelmet:
    case ArmorType::NetheriteChestplate:
    case ArmorType::NetheriteLeggings:
    case ArmorType::NetheriteBoots:
        return {0.36f, 0.31f, 0.38f};
    case ArmorType::TurtleShell:
        return {0.30f, 0.62f, 0.27f};
    default:
        return {0.72f, 0.75f, 0.78f};
    }
}

enum class ToolShape { Pickaxe, Axe, Shovel, Hoe, Sword, Shears };
enum class ArmorShape { Helmet, Chestplate, Leggings, Boots };

ToolShape toolShape(ToolType tool) {
    switch (tool) {
    case ToolType::WoodenAxe:
    case ToolType::StoneAxe:
    case ToolType::IronAxe:
    case ToolType::DiamondAxe:
    case ToolType::GoldAxe:
    case ToolType::CopperAxe:
    case ToolType::NetheriteAxe:
        return ToolShape::Axe;
    case ToolType::WoodenShovel:
    case ToolType::StoneShovel:
    case ToolType::IronShovel:
    case ToolType::DiamondShovel:
    case ToolType::GoldShovel:
    case ToolType::CopperShovel:
    case ToolType::NetheriteShovel:
        return ToolShape::Shovel;
    case ToolType::WoodenHoe:
    case ToolType::StoneHoe:
    case ToolType::IronHoe:
    case ToolType::DiamondHoe:
    case ToolType::GoldHoe:
    case ToolType::CopperHoe:
    case ToolType::NetheriteHoe:
        return ToolShape::Hoe;
    case ToolType::WoodenSword:
    case ToolType::StoneSword:
    case ToolType::IronSword:
    case ToolType::DiamondSword:
    case ToolType::GoldSword:
    case ToolType::CopperSword:
    case ToolType::NetheriteSword:
    case ToolType::WoodenSpear:
    case ToolType::StoneSpear:
    case ToolType::CopperSpear:
    case ToolType::IronSpear:
    case ToolType::GoldSpear:
    case ToolType::DiamondSpear:
        return ToolShape::Sword;
    case ToolType::Shears:
        return ToolShape::Shears;
    default:
        return ToolShape::Pickaxe;
    }
}

ArmorShape armorShape(ArmorType armor) {
    if (isHelmet(armor))
        return ArmorShape::Helmet;
    if (isChestplate(armor))
        return ArmorShape::Chestplate;
    if (isLeggings(armor))
        return ArmorShape::Leggings;
    return ArmorShape::Boots;
}

void appendCuboid(std::vector<float>& vertices, float centerX, float centerY, float centerZ,
                  float halfX, float halfY, float halfZ, const std::array<float, 3>& tint) {
    constexpr float corners[6][4][3] = {{{-1, -1, -1}, {-1, 1, -1}, {-1, 1, 1}, {-1, -1, 1}},
                                        {{1, -1, 1}, {1, 1, 1}, {1, 1, -1}, {1, -1, -1}},
                                        {{-1, 1, 1}, {-1, 1, -1}, {1, 1, -1}, {1, 1, 1}},
                                        {{-1, -1, -1}, {-1, -1, 1}, {1, -1, 1}, {1, -1, -1}},
                                        {{1, -1, -1}, {1, 1, -1}, {-1, 1, -1}, {-1, -1, -1}},
                                        {{-1, -1, 1}, {-1, 1, 1}, {1, 1, 1}, {1, -1, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float faceShade[6] = {0.65f, 0.78f, 1.0f, 0.48f, 0.70f, 0.88f};
    const AtlasUvRect neutral =
        TextureAtlasLayout::uiTileUv(static_cast<int>(UiTextureTile::IronIngot));
    const float neutralU = (neutral.u0 + neutral.u1) * 0.5f;
    const float neutralV = (neutral.vTop + neutral.vBottom) * 0.5f;
    for (int face = 0; face < 6; ++face) {
        for (int corner : order) {
            vertices.insert(vertices.end(),
                            {centerX + corners[face][corner][0] * halfX,
                             centerY + corners[face][corner][1] * halfY,
                             centerZ + corners[face][corner][2] * halfZ, neutralU, neutralV, 1.0f,
                             tint[0] * faceShade[face], tint[1] * faceShade[face],
                             tint[2] * faceShade[face], 1.0f});
        }
    }
}

void buildToolMesh(std::vector<float>& vertices, ToolType tool) {
    vertices.clear();
    const std::array<float, 3> materialTint = toolTint(tool);
    constexpr std::array<float, 3> handleTint{0.38f, 0.24f, 0.10f};
    if (toolShape(tool) != ToolShape::Sword) {
        appendCuboid(vertices, 0.0f, -0.02f, 0.0f, 0.045f, 0.31f, 0.045f, handleTint);
    }
    switch (toolShape(tool)) {
    case ToolShape::Pickaxe:
        appendCuboid(vertices, 0.0f, 0.25f, 0.0f, 0.27f, 0.055f, 0.075f, materialTint);
        appendCuboid(vertices, 0.0f, 0.19f, 0.0f, 0.075f, 0.12f, 0.075f, materialTint);
        break;
    case ToolShape::Axe:
        appendCuboid(vertices, -0.16f, 0.20f, 0.0f, 0.13f, 0.17f, 0.07f, materialTint);
        appendCuboid(vertices, -0.055f, 0.20f, 0.0f, 0.07f, 0.08f, 0.075f, materialTint);
        break;
    case ToolShape::Shovel:
        appendCuboid(vertices, 0.0f, 0.29f, 0.0f, 0.15f, 0.12f, 0.065f, materialTint);
        break;
    case ToolShape::Hoe:
        appendCuboid(vertices, 0.0f, 0.29f, 0.0f, 0.21f, 0.055f, 0.065f, materialTint);
        appendCuboid(vertices, -0.15f, 0.22f, 0.0f, 0.06f, 0.10f, 0.065f, materialTint);
        break;
    case ToolShape::Sword:
        appendCuboid(vertices, 0.0f, 0.28f, 0.0f, 0.14f, 0.28f, 0.055f, materialTint);
        appendCuboid(vertices, 0.0f, 0.57f, 0.0f, 0.10f, 0.09f, 0.045f, materialTint);
        appendCuboid(vertices, 0.0f, 0.68f, 0.0f, 0.045f, 0.035f, 0.035f, materialTint);
        appendCuboid(vertices, 0.0f, 0.005f, 0.0f, 0.22f, 0.045f, 0.07f,
                     {materialTint[0] * 0.72f, materialTint[1] * 0.72f, materialTint[2] * 0.72f});
        appendCuboid(vertices, 0.0f, -0.18f, 0.0f, 0.045f, 0.15f, 0.045f, handleTint);
        appendCuboid(vertices, 0.0f, -0.37f, 0.0f, 0.065f, 0.045f, 0.05f, handleTint);
        break;
    case ToolShape::Shears:
        appendCuboid(vertices, -0.105f, 0.18f, 0.0f, 0.14f, 0.035f, 0.045f, materialTint);
        appendCuboid(vertices, 0.105f, 0.18f, 0.0f, 0.14f, 0.035f, 0.045f, materialTint);
        appendCuboid(vertices, -0.075f, -0.15f, 0.0f, 0.035f, 0.14f, 0.045f, handleTint);
        appendCuboid(vertices, 0.075f, -0.15f, 0.0f, 0.035f, 0.14f, 0.045f, handleTint);
        break;
    }
}

void buildArmorMesh(std::vector<float>& vertices, ArmorType armor) {
    vertices.clear();
    const std::array<float, 3> tint = armorTint(armor);
    switch (armorShape(armor)) {
    case ArmorShape::Helmet:
        appendCuboid(vertices, 0.0f, 0.12f, 0.0f, 0.21f, 0.19f, 0.18f, tint);
        appendCuboid(vertices, 0.0f, -0.035f, 0.13f, 0.22f, 0.045f, 0.07f, tint);
        appendCuboid(vertices, 0.0f, 0.30f, 0.0f, 0.17f, 0.045f, 0.15f, tint);
        break;
    case ArmorShape::Chestplate:
        appendCuboid(vertices, 0.0f, 0.0f, 0.0f, 0.22f, 0.25f, 0.13f, tint);
        appendCuboid(vertices, -0.28f, 0.14f, 0.0f, 0.10f, 0.17f, 0.12f, tint);
        appendCuboid(vertices, 0.28f, 0.14f, 0.0f, 0.10f, 0.17f, 0.12f, tint);
        break;
    case ArmorShape::Leggings:
        appendCuboid(vertices, 0.0f, 0.19f, 0.0f, 0.23f, 0.11f, 0.13f, tint);
        appendCuboid(vertices, -0.12f, -0.12f, 0.0f, 0.10f, 0.22f, 0.12f, tint);
        appendCuboid(vertices, 0.12f, -0.12f, 0.0f, 0.10f, 0.22f, 0.12f, tint);
        break;
    case ArmorShape::Boots:
        appendCuboid(vertices, -0.12f, -0.12f, 0.04f, 0.11f, 0.15f, 0.18f, tint);
        appendCuboid(vertices, 0.12f, -0.12f, 0.04f, 0.11f, 0.15f, 0.18f, tint);
        break;
    }
}

void append32(std::vector<std::uint8_t>& bytes, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        bytes.push_back(static_cast<std::uint8_t>((value >> shift) & 0xffU));
    }
}

void append16(std::vector<std::uint8_t>& bytes, std::uint16_t value) {
    bytes.push_back(static_cast<std::uint8_t>(value & 0xffU));
    bytes.push_back(static_cast<std::uint8_t>((value >> 8U) & 0xffU));
}

bool read32(const std::vector<std::uint8_t>& bytes, std::size_t& offset, std::uint32_t& value) {
    if (offset + 4 > bytes.size())
        return false;
    value = 0;
    for (unsigned shift = 0; shift < 32; shift += 8) {
        value |= static_cast<std::uint32_t>(bytes[offset++]) << shift;
    }
    return true;
}

bool read16(const std::vector<std::uint8_t>& bytes, std::size_t& offset, std::uint16_t& value) {
    if (offset + 2U > bytes.size())
        return false;
    value = static_cast<std::uint16_t>(bytes[offset]) |
            static_cast<std::uint16_t>(static_cast<std::uint16_t>(bytes[offset + 1]) << 8U);
    offset += 2U;
    return true;
}

void appendFloat(std::vector<std::uint8_t>& bytes, float value) {
    std::uint32_t bits = 0;
    static_assert(sizeof(bits) == sizeof(value), "32-bit float required");
    std::memcpy(&bits, &value, sizeof(bits));
    append32(bytes, bits);
}

bool readFloat(const std::vector<std::uint8_t>& bytes, std::size_t& offset, float& value) {
    std::uint32_t bits = 0;
    if (!read32(bytes, offset, bits))
        return false;
    std::memcpy(&value, &bits, sizeof(value));
    return std::isfinite(value);
}

bool validItem(const DroppedItem& item) {
    const auto validVector = [](Vec3 value, float limit) {
        return std::isfinite(value.x) && std::isfinite(value.y) && std::isfinite(value.z) &&
               std::abs(value.x) <= limit && std::abs(value.y) <= limit &&
               std::abs(value.z) <= limit;
    };
    const bool validBlock = item.craftItem == CraftItem::None && item.tool == ToolType::None &&
                            item.armor == ArmorType::None && Inventory::isValidBlock(item.type) &&
                            item.type != Block::Air;
    const bool validCraftItem =
        item.type == Block::Air && item.tool == ToolType::None && item.armor == ArmorType::None &&
        craftItemTile(item.craftItem) >= 0 && isValidCraftItem(item.craftItem);
    const bool extraEnchantmentsValid = validEnchantmentLevels(item.extraEnchantments);
    const ToolDefinition* tool = toolDefinition(item.tool);
    const bool validTool = item.type == Block::Air && item.craftItem == CraftItem::None &&
                           item.armor == ArmorType::None && tool != nullptr && item.count == 1 &&
                           item.durability > 0 && item.durability <= tool->maximumDurability &&
                           item.unbreakingLevel <= 3 && item.efficiencyLevel <= 5;
    const int maximumArmorDurability = armorMaximumDurability(item.armor);
    const bool validArmor = item.type == Block::Air && item.craftItem == CraftItem::None &&
                            item.tool == ToolType::None && isValidArmorType(item.armor) &&
                            item.count == 1 && item.durability > 0 &&
                            item.durability <= maximumArmorDurability &&
                            item.unbreakingLevel <= 3 && item.efficiencyLevel == 0;
    // BOW_PICKUP_DURABILITY: a dropped bow keeps its durability
    const bool validBow = item.type == Block::Air && item.craftItem == CraftItem::Bow &&
                          item.tool == ToolType::None && item.armor == ArmorType::None &&
                          item.count == 1 && item.durability > 0 && item.durability <= 384 &&
                          item.unbreakingLevel <= 3 && item.efficiencyLevel == 0;
    // MAPS: a dropped filled map keeps the id of its picture in durability
    const bool validMap = item.type == Block::Air && item.craftItem == CraftItem::FilledMap &&
                          item.tool == ToolType::None && item.armor == ArmorType::None &&
                          item.count == 1 && item.durability > 0 && item.unbreakingLevel == 0 &&
                          item.efficiencyLevel == 0;
    const bool validEnchantedBook =
        item.type == Block::Air && item.craftItem == CraftItem::EnchantedBook &&
        item.tool == ToolType::None && item.armor == ArmorType::None && item.count == 1 &&
        item.durability == 0 && item.unbreakingLevel <= 3 && item.efficiencyLevel <= 5 &&
        (item.unbreakingLevel != 0 || item.mending || item.efficiencyLevel != 0 ||
         std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                     [](std::uint8_t level) { return level != 0; }));
    const bool validOrdinaryItem = (validBlock || validCraftItem) && item.durability == 0 &&
                                   item.unbreakingLevel == 0 && !item.mending &&
                                   item.efficiencyLevel == 0;
    return extraEnchantmentsValid &&
           (validOrdinaryItem || validTool || validArmor || validBow || validMap ||
            validEnchantedBook) &&
           item.count > 0 &&
           item.count <= (item.craftItem != CraftItem::None ? craftItemStackLimit(item.craftItem)
                                                            : Inventory::MaximumStackSize) &&
           validVector(item.position, 10000000.0f) && validVector(item.velocity, 100.0f) &&
           std::isfinite(item.age) && item.age >= 0.0f && item.age <= 1.0e8f;
}

// VOXEL_ITEMS-BEGIN
// Every flat item (tools, armor, materials, food, ...) is drawn as a thin slab made of
// small cubes: one per opaque pixel of its icon, like Minecraft's dropped items.
constexpr float VoxelHalfThickness = 0.5f / 16.0f;

void appendSlabQuad(std::vector<float>& vertices, const float (&corner)[4][3], float u, float v,
                    float light) {
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int index : order) {
        vertices.insert(vertices.end(), {corner[index][0], corner[index][1], corner[index][2], u, v,
                                         light, 1.0f, 1.0f, 1.0f, 0.0f});
    }
}

// The slab for the pixels of `image` inside the region. u, v point at the centre of each
// texel of `image`, so the mesh is drawn with the texture that holds `image`.
std::vector<float> buildIconSlab(const LoadedImage& image, int regionX, int regionY,
                                 int regionWidth, int regionHeight) {
    std::vector<float> vertices;
    if (image.width <= 0 || image.height <= 0 || regionWidth <= 0 || regionHeight <= 0 ||
        regionX < 0 || regionY < 0 || regionX + regionWidth > image.width ||
        regionY + regionHeight > image.height ||
        image.rgba.size() < static_cast<std::size_t>(image.width) * image.height * 4) {
        return vertices;
    }
    const auto opaque = [&](int column, int row) {
        if (column < 0 || row < 0 || column >= regionWidth || row >= regionHeight) {
            return false;
        }
        return image.rgba[(static_cast<std::size_t>(regionY + row) * image.width +
                           static_cast<std::size_t>(regionX + column)) *
                              4 +
                          3] >= 128;
    };
    const float unit = 1.0f / static_cast<float>(std::max(regionWidth, regionHeight));
    const float t = VoxelHalfThickness;
    for (int row = 0; row < regionHeight; ++row) {
        for (int column = 0; column < regionWidth; ++column) {
            if (!opaque(column, row))
                continue;
            const float u =
                (static_cast<float>(regionX + column) + 0.5f) / static_cast<float>(image.width);
            const float v =
                (static_cast<float>(regionY + row) + 0.5f) / static_cast<float>(image.height);
            const float x0 =
                (static_cast<float>(column) - static_cast<float>(regionWidth) * 0.5f) * unit;
            const float x1 = x0 + unit;
            const float y1 =
                (static_cast<float>(regionHeight) * 0.5f - static_cast<float>(row)) * unit;
            const float y0 = y1 - unit;
            const float front[4][3] = {{x0, y0, t}, {x1, y0, t}, {x1, y1, t}, {x0, y1, t}};
            const float back[4][3] = {{x1, y0, -t}, {x0, y0, -t}, {x0, y1, -t}, {x1, y1, -t}};
            appendSlabQuad(vertices, front, u, v, 1.0f);
            appendSlabQuad(vertices, back, u, v, 0.9f);
            if (!opaque(column - 1, row)) {
                const float quad[4][3] = {{x0, y0, -t}, {x0, y0, t}, {x0, y1, t}, {x0, y1, -t}};
                appendSlabQuad(vertices, quad, u, v, 0.8f);
            }
            if (!opaque(column + 1, row)) {
                const float quad[4][3] = {{x1, y0, t}, {x1, y0, -t}, {x1, y1, -t}, {x1, y1, t}};
                appendSlabQuad(vertices, quad, u, v, 0.8f);
            }
            if (!opaque(column, row - 1)) {
                const float quad[4][3] = {{x0, y1, t}, {x1, y1, t}, {x1, y1, -t}, {x0, y1, -t}};
                appendSlabQuad(vertices, quad, u, v, 0.95f);
            }
            if (!opaque(column, row + 1)) {
                const float quad[4][3] = {{x0, y0, -t}, {x1, y0, -t}, {x1, y0, t}, {x0, y0, t}};
                appendSlabQuad(vertices, quad, u, v, 0.7f);
            }
        }
    }
    return vertices;
}

// File names (without ".png", in assets/textures/items) of the icon of a tool / armor piece.
std::vector<std::string> toolIconNames(ToolType tool) {
    switch (tool) {
    case ToolType::WoodenPickaxe:
        return {"wooden_pickaxe"};
    case ToolType::WoodenAxe:
        return {"wooden_axe"};
    case ToolType::StonePickaxe:
        return {"stone_pickaxe"};
    case ToolType::StoneAxe:
        return {"stone_axe"};
    case ToolType::IronPickaxe:
        return {"iron_pickaxe"};
    case ToolType::IronAxe:
        return {"iron_axe"};
    case ToolType::IronSword:
        return {"iron_sword"};
    case ToolType::DiamondPickaxe:
        return {"diamond_pickaxe"};
    case ToolType::DiamondAxe:
        return {"diamond_axe"};
    case ToolType::DiamondSword:
        return {"diamond_sword"};
    case ToolType::Shears:
        return {"shears"};
    case ToolType::Brush:
        return {"brush"};
    case ToolType::GoldPickaxe:
        return {"gold_pickaxe", "golden_pickaxe"};
    case ToolType::GoldAxe:
        return {"gold_axe", "golden_axe"};
    case ToolType::GoldShovel:
        return {"gold_shovel", "golden_shovel"};
    case ToolType::GoldHoe:
        return {"gold_hoe", "golden_hoe"};
    case ToolType::GoldSword:
        return {"gold_sword", "golden_sword"};
    case ToolType::WoodenShovel:
        return {"wooden_shovel"};
    case ToolType::WoodenHoe:
        return {"wooden_hoe"};
    case ToolType::WoodenSword:
        return {"wooden_sword"};
    case ToolType::StoneShovel:
        return {"stone_shovel"};
    case ToolType::StoneHoe:
        return {"stone_hoe"};
    case ToolType::StoneSword:
        return {"stone_sword"};
    case ToolType::IronShovel:
        return {"iron_shovel"};
    case ToolType::IronHoe:
        return {"iron_hoe"};
    case ToolType::DiamondShovel:
        return {"diamond_shovel"};
    case ToolType::DiamondHoe:
        return {"diamond_hoe"};
    case ToolType::CopperPickaxe:
        return {"copper_pickaxe"};
    case ToolType::CopperAxe:
        return {"copper_axe"};
    case ToolType::CopperShovel:
        return {"copper_shovel"};
    case ToolType::CopperHoe:
        return {"copper_hoe"};
    case ToolType::CopperSword:
        return {"copper_sword"};
    case ToolType::NetheritePickaxe:
        return {"netherite_pickaxe"};
    case ToolType::NetheriteAxe:
        return {"netherite_axe"};
    case ToolType::NetheriteShovel:
        return {"netherite_shovel"};
    case ToolType::NetheriteHoe:
        return {"netherite_hoe"};
    case ToolType::NetheriteSword:
        return {"netherite_sword"};
    case ToolType::WoodenSpear:
        return {"wooden_spear"};
    case ToolType::StoneSpear:
        return {"stone_spear"};
    case ToolType::CopperSpear:
        return {"copper_spear"};
    case ToolType::IronSpear:
        return {"iron_spear"};
    case ToolType::GoldSpear:
        return {"golden_spear", "gold_spear"};
    case ToolType::DiamondSpear:
        return {"diamond_spear"};
    default:
        return {};
    }
}

std::vector<std::string> armorIconNames(ArmorType armor) {
    switch (armor) {
    case ArmorType::IronHelmet:
        return {"iron_helmet"};
    case ArmorType::IronChestplate:
        return {"iron_chestplate"};
    case ArmorType::IronLeggings:
        return {"iron_leggings"};
    case ArmorType::IronBoots:
        return {"iron_boots"};
    case ArmorType::DiamondHelmet:
        return {"diamond_helmet"};
    case ArmorType::DiamondChestplate:
        return {"diamond_chestplate"};
    case ArmorType::DiamondLeggings:
        return {"diamond_leggings"};
    case ArmorType::DiamondBoots:
        return {"diamond_boots"};
    case ArmorType::LeatherHelmet:
        return {"leather_helmet"};
    case ArmorType::LeatherChestplate:
        return {"leather_chestplate"};
    case ArmorType::LeatherLeggings:
        return {"leather_leggings"};
    case ArmorType::LeatherBoots:
        return {"leather_boots"};
    case ArmorType::GoldHelmet:
        return {"gold_helmet", "golden_helmet"};
    case ArmorType::GoldChestplate:
        return {"gold_chestplate", "golden_chestplate"};
    case ArmorType::GoldLeggings:
        return {"gold_leggings", "golden_leggings"};
    case ArmorType::GoldBoots:
        return {"gold_boots", "golden_boots"};
    case ArmorType::ChainmailHelmet:
        return {"chainmail_helmet"};
    case ArmorType::ChainmailChestplate:
        return {"chainmail_chestplate"};
    case ArmorType::ChainmailLeggings:
        return {"chainmail_leggings"};
    case ArmorType::ChainmailBoots:
        return {"chainmail_boots"};
    case ArmorType::NetheriteHelmet:
        return {"netherite_helmet"};
    case ArmorType::NetheriteChestplate:
        return {"netherite_chestplate"};
    case ArmorType::NetheriteLeggings:
        return {"netherite_leggings"};
    case ArmorType::NetheriteBoots:
        return {"netherite_boots"};
    case ArmorType::TurtleShell:
        return {"turtle_helmet", "turtle_shell"};
    case ArmorType::CopperHelmet:
        return {"copper_helmet"};
    case ArmorType::CopperChestplate:
        return {"copper_chestplate"};
    case ArmorType::CopperLeggings:
        return {"copper_leggings"};
    case ArmorType::CopperBoots:
        return {"copper_boots"};
    default:
        return {};
    }
}

LoadedImage makeFallbackIcon(ToolType tool) {
    LoadedImage image;
    image.width = image.height = 16;
    image.rgba.assign(static_cast<std::size_t>(16 * 16 * 4), 0);
    const auto setPixel = [&image](int x, int y, unsigned char r, unsigned char g,
                                   unsigned char b) {
        if (x < 0 || y < 0 || x >= 16 || y >= 16)
            return;
        const std::size_t at = (static_cast<std::size_t>(y) * 16 + static_cast<std::size_t>(x)) * 4;
        image.rgba[at] = r;
        image.rgba[at + 1] = g;
        image.rgba[at + 2] = b;
        image.rgba[at + 3] = 255;
    };
    const bool isSword = tool == ToolType::WoodenSword || tool == ToolType::StoneSword ||
                         tool == ToolType::IronSword || tool == ToolType::DiamondSword ||
                         tool == ToolType::GoldSword || tool == ToolType::CopperSword ||
                         tool == ToolType::NetheriteSword;
    const bool isAxe = tool == ToolType::WoodenAxe || tool == ToolType::StoneAxe ||
                       tool == ToolType::IronAxe || tool == ToolType::DiamondAxe ||
                       tool == ToolType::GoldAxe || tool == ToolType::CopperAxe ||
                       tool == ToolType::NetheriteAxe;
    const bool isShovel = tool == ToolType::WoodenShovel || tool == ToolType::StoneShovel ||
                          tool == ToolType::IronShovel || tool == ToolType::DiamondShovel ||
                          tool == ToolType::GoldShovel || tool == ToolType::CopperShovel ||
                          tool == ToolType::NetheriteShovel;
    const bool isHoe = tool == ToolType::WoodenHoe || tool == ToolType::StoneHoe ||
                       tool == ToolType::IronHoe || tool == ToolType::DiamondHoe ||
                       tool == ToolType::GoldHoe || tool == ToolType::CopperHoe ||
                       tool == ToolType::NetheriteHoe;
    unsigned char metalR = 170, metalG = 170, metalB = 170;
    if (tool == ToolType::DiamondPickaxe || tool == ToolType::DiamondAxe ||
        tool == ToolType::DiamondShovel || tool == ToolType::DiamondHoe ||
        tool == ToolType::DiamondSword) {
        metalR = 72;
        metalG = 220;
        metalB = 220;
    } else if (tool == ToolType::GoldPickaxe || tool == ToolType::GoldAxe ||
               tool == ToolType::GoldShovel || tool == ToolType::GoldHoe ||
               tool == ToolType::GoldSword) {
        metalR = 230;
        metalG = 210;
        metalB = 70;
    } else if (tool == ToolType::CopperPickaxe || tool == ToolType::CopperAxe ||
               tool == ToolType::CopperShovel || tool == ToolType::CopperHoe ||
               tool == ToolType::CopperSword) {
        metalR = 210;
        metalG = 125;
        metalB = 75;
    } else if (tool == ToolType::NetheritePickaxe || tool == ToolType::NetheriteAxe ||
               tool == ToolType::NetheriteShovel || tool == ToolType::NetheriteHoe ||
               tool == ToolType::NetheriteSword) {
        metalR = 72;
        metalG = 58;
        metalB = 72;
    }
    for (int y = 6; y < 15; ++y)
        setPixel(y - 6, y, 150, 95, 45);
    if (isSword) {
        for (int y = 1; y < 10; ++y) {
            setPixel(14 - y, y, metalR, metalG, metalB);
            setPixel(13 - y, y, metalR, metalG, metalB);
        }
        for (int x = 5; x <= 9; ++x)
            setPixel(x, 10, metalR, metalG, metalB);
    } else if (isAxe) {
        for (int y = 2; y < 9; ++y)
            for (int x = 7; x <= 13 - y / 3; ++x)
                setPixel(x, y, metalR, metalG, metalB);
    } else if (isShovel) {
        for (int y = 2; y < 10; ++y)
            setPixel(12 - y / 2, y, metalR, metalG, metalB);
        for (int x = 7; x <= 11; ++x)
            setPixel(x, 9, metalR, metalG, metalB);
    } else if (isHoe) {
        for (int y = 2; y < 8; ++y)
            setPixel(11 - y, y, metalR, metalG, metalB);
        for (int x = 5; x <= 11; ++x)
            setPixel(x, 2, metalR, metalG, metalB);
    } else {
        for (int y = 2; y < 7; ++y)
            for (int x = 5; x <= 13 - y; ++x)
                setPixel(x, y, metalR, metalG, metalB);
    }
    return image;
}

LoadedImage makeFallbackArmorIcon(ArmorType armor) {
    LoadedImage image;
    image.width = image.height = 16;
    image.rgba.assign(static_cast<std::size_t>(16 * 16 * 4), 0);
    unsigned char r = 170, g = 170, b = 170;
    if (armor >= ArmorType::DiamondHelmet && armor <= ArmorType::DiamondBoots) {
        r = 72;
        g = 220;
        b = 220;
    } else if (armor >= ArmorType::GoldHelmet && armor <= ArmorType::GoldBoots) {
        r = 230;
        g = 210;
        b = 70;
    } else if (armor >= ArmorType::CopperHelmet && armor <= ArmorType::CopperBoots) {
        r = 210;
        g = 125;
        b = 75;
    } else if (armor >= ArmorType::LeatherHelmet && armor <= ArmorType::LeatherBoots) {
        r = 150;
        g = 95;
        b = 45;
    } else if (armor >= ArmorType::NetheriteHelmet && armor <= ArmorType::NetheriteBoots) {
        r = 72;
        g = 58;
        b = 72;
    } else if (armor >= ArmorType::ChainmailHelmet && armor <= ArmorType::ChainmailBoots) {
        r = 145;
        g = 155;
        b = 165;
    }
    const auto setPixel = [&image](int x, int y, unsigned char red, unsigned char green,
                                   unsigned char blue) {
        if (x < 0 || y < 0 || x >= 16 || y >= 16)
            return;
        const std::size_t at = (static_cast<std::size_t>(y) * 16 + static_cast<std::size_t>(x)) * 4;
        image.rgba[at] = red;
        image.rgba[at + 1] = green;
        image.rgba[at + 2] = blue;
        image.rgba[at + 3] = 255;
    };
    if (isHelmet(armor)) {
        for (int y = 3; y < 8; ++y)
            for (int x = 4; x < 12; ++x)
                setPixel(x, y, r, g, b);
    } else if (isChestplate(armor)) {
        for (int y = 3; y < 12; ++y)
            for (int x = 4; x < 12; ++x)
                setPixel(x, y, r, g, b);
        for (int y = 4; y < 8; ++y) {
            setPixel(2, y, r, g, b);
            setPixel(13, y, r, g, b);
        }
    } else if (isLeggings(armor)) {
        for (int y = 2; y < 14; ++y) {
            setPixel(5, y, r, g, b);
            setPixel(6, y, r, g, b);
            setPixel(9, y, r, g, b);
            setPixel(10, y, r, g, b);
        }
    } else {
        for (int y = 10; y < 14; ++y) {
            for (int x = 3; x < 7; ++x)
                setPixel(x, y, r, g, b);
            for (int x = 9; x < 13; ++x)
                setPixel(x, y, r, g, b);
        }
    }
    return image;
}
// VOXEL_ITEMS-END

Mat4 itemModel(Vec3 position, float angle, float scale = 0.32f, float tilt = 0.0f) {
    const float c = std::cos(angle);
    const float s = std::sin(angle);
    const float tiltCos = std::cos(tilt);
    const float tiltSin = std::sin(tilt);
    Mat4 model{};
    model.value = {c * scale,           0.0f,
                   -s * scale,          0.0f,
                   s * tiltSin * scale, tiltCos * scale,
                   c * tiltSin * scale, 0.0f,
                   s * tiltCos * scale, -tiltSin * scale,
                   c * tiltCos * scale, 0.0f,
                   position.x,          position.y,
                   position.z,          1.0f};
    return model;
}

} // namespace

DroppedItems::~DroppedItems() = default;

void DroppedItems::refreshBannerModel(Block item) { // BANNER_DESIGNS
    const auto index = static_cast<std::size_t>(item);
    if (index >= vbos.size() || vbos[index] == 0)
        return;
    std::vector<float> vertices;
    emitBannerModel(bannerBlock(bannerColor(item)),
                    [&](float x, float y, float z, float u, float v, int, float) {
                        vertices.insert(vertices.end(), {(x - 0.5f) * 0.54f, (y - 0.917f) * 0.54f,
                                                         (z - 0.5f) * 0.54f, u, v});
                    },
                    bannerItemLayers(item));
    GLint previous = 0;
    glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previous);
    glBindBuffer(GL_ARRAY_BUFFER, vbos[index]);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                 vertices.data(), GL_STATIC_DRAW);
    glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previous));
    blockVertexCounts[index] = static_cast<GLsizei>(vertices.size() / 5);
}

bool DroppedItems::initializeRenderer() {
    if (vaos[static_cast<std::size_t>(Block::Grass)] != 0)
        return true;
    std::vector<float> vertices;
    constexpr float corners[6][4][3] = {
        {{-0.5f, -0.5f, -0.5f}, {-0.5f, 0.5f, -0.5f}, {-0.5f, 0.5f, 0.5f}, {-0.5f, -0.5f, 0.5f}},
        {{0.5f, -0.5f, 0.5f}, {0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, -0.5f}, {0.5f, -0.5f, -0.5f}},
        {{-0.5f, 0.5f, 0.5f}, {-0.5f, 0.5f, -0.5f}, {0.5f, 0.5f, -0.5f}, {0.5f, 0.5f, 0.5f}},
        {{-0.5f, -0.5f, -0.5f}, {-0.5f, -0.5f, 0.5f}, {0.5f, -0.5f, 0.5f}, {0.5f, -0.5f, -0.5f}},
        {{0.5f, -0.5f, -0.5f}, {0.5f, 0.5f, -0.5f}, {-0.5f, 0.5f, -0.5f}, {-0.5f, -0.5f, -0.5f}},
        {{-0.5f, -0.5f, 0.5f}, {-0.5f, 0.5f, 0.5f}, {0.5f, 0.5f, 0.5f}, {0.5f, -0.5f, 0.5f}}};
    constexpr int triangleOrder[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uv[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};
    for (int blockId = static_cast<int>(Block::Grass); blockId < static_cast<int>(BlockCount);
         ++blockId) {
        vertices.clear();
        const Block block = static_cast<Block>(blockId);
        // DOOR_ITEMS: a dropped trapdoor is a thin slab, not a cube.
        const float slabHeight = isOakTrapdoorBlock(block) ? 0.1875f : 1.0f;
        const float barThickness = 2.0f / 16.0f;
        const float ironShapes[2][6] = {
            {0.5f - barThickness * 0.5f, 0.0f, 0.0f, 0.5f + barThickness * 0.5f, 1.0f, 1.0f},
            {0.0f, 0.0f, 0.5f - barThickness * 0.5f, 1.0f, 1.0f, 0.5f + barThickness * 0.5f}};
        const int shapeCount = block == Block::IronBars ? 2 : 1;
        const bool ironShape = block == Block::IronBars || block == Block::IronChain;
        const bool torchShape = block == Block::Torch;
        const bool customShape = ironShape || torchShape;
        // BARS_CHAIN_FIX: the chain item is drawn below as two crossed strips.
        const bool shapedModel = isShapedFamilyBlock(block); // SHAPED_BLOCKS
        if (shapedModel) {
            emitShapedModel(block, [&](float x, float y, float z, float u, float v, int) {
                vertices.insert(vertices.end(), {x, y, z, u, v});
            });
        }
        for (int face = 0; face < ((block == Block::IronChain || shapedModel || isBellBlock(block) || isBannerBlock(block)) ? 0 : 6); ++face) {
            const TextureTile tile = Chunk::textureForBlock(block, face);
            const int tileIndex = static_cast<int>(tile);
            const AtlasUvRect uvRect = TextureAtlasLayout::blockTileUv(tileIndex);
            const bool sideFace = face != 2 && face != 3;
            const int boxes = ironShape ? shapeCount : 1;
            for (int box = 0; box < boxes; ++box) {
                const float minX = torchShape                  ? 0.43f
                                   : block == Block::IronChain ? 0.5f - barThickness * 0.5f
                                                               : ironShapes[box][0];
                const float minY = torchShape                  ? 0.02f
                                   : block == Block::IronChain ? 0.0f
                                                               : ironShapes[box][1];
                const float minZ = torchShape                  ? 0.43f
                                   : block == Block::IronChain ? 0.5f - barThickness * 0.5f
                                                               : ironShapes[box][2];
                const float maxX = torchShape                  ? 0.57f
                                   : block == Block::IronChain ? 0.5f + barThickness * 0.5f
                                                               : ironShapes[box][3];
                const float maxY = torchShape                  ? 0.72f
                                   : block == Block::IronChain ? 1.0f
                                                               : ironShapes[box][4];
                const float maxZ = torchShape                  ? 0.57f
                                   : block == Block::IronChain ? 0.5f + barThickness * 0.5f
                                                               : ironShapes[box][5];
                for (int index : triangleOrder) {
                    float v = uv[index][1] == 0.0f ? uvRect.vBottom : uvRect.vTop;
                    if (!customShape && sideFace && slabHeight < 1.0f && uv[index][1] != 0.0f) {
                        v = uvRect.vBottom + (uvRect.vTop - uvRect.vBottom) * slabHeight;
                    }
                    const float x =
                        customShape
                            ? minX + Chunk::FaceCornerOffsets[face][index][0] * (maxX - minX) - 0.5f
                            : corners[face][index][0];
                    const float y =
                        customShape
                            ? minY + Chunk::FaceCornerOffsets[face][index][1] * (maxY - minY) - 0.5f
                            : corners[face][index][1] * slabHeight;
                    const float z =
                        customShape
                            ? minZ + Chunk::FaceCornerOffsets[face][index][2] * (maxZ - minZ) - 0.5f
                            : corners[face][index][2];
                    vertices.insert(vertices.end(),
                                    {x, y, z, uv[index][0] == 0.0f ? uvRect.u0 : uvRect.u1, v});
                }
            }
        }
        if (isBannerBlock(block)) { // BANNER: the standing model, made to fit
            emitBannerModel(bannerBlock(bannerColor(block)),
                            [&](float x, float y, float z, float u, float v, int, float) {
                                vertices.insert(vertices.end(),
                                                {(x - 0.5f) * 0.54f, (y - 0.917f) * 0.54f,
                                                 (z - 0.5f) * 0.54f, u, v});
                            },
                            bannerItemLayers(block));
        }
        if (isBellBlock(block)) { // BELL: the body only
            BellBox bell[5];
            bellBoxes(bellWithRinging(block, false), bell);
            for (int box = 0; box < 2; ++box) {
                const BellBox& b = bell[box];
                for (int face = 0; face < 6; ++face) {
                    const AtlasUvRect uvRect = TextureAtlasLayout::blockTileUv(
                        static_cast<int>(bellPartTile(b.part, face)));
                    for (int index : triangleOrder) {
                        const float* c = Chunk::FaceCornerOffsets[face][index];
                        const float px = (b.x0 + c[0] * (b.x1 - b.x0)) / 16.0f;
                        const float py = (b.y0 + c[1] * (b.y1 - b.y0)) / 16.0f;
                        const float pz = (b.z0 + c[2] * (b.z1 - b.z0)) / 16.0f;
                        const float tu = face == 0   ? pz
                                         : face == 1 ? 1.0f - pz
                                         : face == 4 ? 1.0f - px
                                                     : px;
                        const float tv = face == 2 ? 1.0f - pz : face == 3 ? pz : py;
                        vertices.insert(vertices.end(),
                                        {px - 0.5f, py - 0.5f, pz - 0.5f,
                                         uvRect.u0 + (uvRect.u1 - uvRect.u0) * tu,
                                         uvRect.vBottom + (uvRect.vTop - uvRect.vBottom) * tv});
                    }
                }
            }
        }
        if (fenceItemIndex(block) >= 0) { // WOOD_FENCE_MODELS
            // A dropped fence or gate: the same boxes as in the hand, planks texture of its wood.
            vertices.clear(); // the cube built above is not wanted
            BlockBox boxes[MaxShapeBoxes];
            const int boxCount = fenceItemBoxes(block, boxes);
            const AtlasUvRect fenceUv =
                TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, 0)));
            for (int boxIndex = 0; boxIndex < boxCount; ++boxIndex) {
                const BlockBox& b = boxes[boxIndex];
                const float lo[3] = {b.minX, b.minY, b.minZ};
                const float hi[3] = {b.maxX, b.maxY, b.maxZ};
                for (int face = 0; face < 6; ++face) {
                    for (int index : triangleOrder) {
                        float p[3];
                        for (int axis = 0; axis < 3; ++axis) {
                            p[axis] = Chunk::FaceCornerOffsets[face][index][axis] > 0.5f ? hi[axis]
                                                                                         : lo[axis];
                        }
                        float tu = 0.0f;
                        float tv = 0.0f;
                        fenceBoxFaceUv(face, p, tu, tv);
                        vertices.insert(vertices.end(),
                                        {p[0] - 0.5f, p[1] - 0.5f, p[2] - 0.5f,
                                         fenceUv.u0 + (fenceUv.u1 - fenceUv.u0) * tu,
                                         fenceUv.vBottom + (fenceUv.vTop - fenceUv.vBottom) * tv});
                    }
                }
            }
        }
        if (block == Block::IronChain) { // BARS_CHAIN_FIX
            const AtlasUvRect chainUv =
                TextureAtlasLayout::blockTileUv(static_cast<int>(Chunk::textureForBlock(block, 0)));
            constexpr float chainHalf = 1.5f / 16.0f;
            constexpr float chainDiagonal = 0.70710678f;
            constexpr int chainFront[6] = {0, 1, 2, 2, 3, 0};
            constexpr int chainBack[6] = {2, 1, 0, 0, 3, 2};
            for (int strip = 0; strip < 2; ++strip) {
                const float dx = chainDiagonal * chainHalf;
                const float dz = (strip == 0 ? chainDiagonal : -chainDiagonal) * chainHalf;
                const float chainCorners[4][3] = {
                    {-dx, -0.5f, -dz}, {-dx, 0.5f, -dz}, {dx, 0.5f, dz}, {dx, -0.5f, dz}};
                const float uLeft = strip == 0 ? 0.0f : 3.0f / 16.0f;
                const float uRight = uLeft + 3.0f / 16.0f;
                const float chainU[4] = {uLeft, uLeft, uRight, uRight};
                const float chainV[4] = {0.0f, 1.0f, 1.0f, 0.0f};
                for (const int* order : {chainFront, chainBack}) {
                    for (int i = 0; i < 6; ++i) {
                        const int corner = order[i];
                        vertices.insert(
                            vertices.end(),
                            {chainCorners[corner][0], chainCorners[corner][1],
                             chainCorners[corner][2],
                             chainUv.u0 + (chainUv.u1 - chainUv.u0) * chainU[corner],
                             chainUv.vBottom + (chainUv.vTop - chainUv.vBottom) * chainV[corner]});
                    }
                }
            }
        }
        const std::size_t blockIndex = static_cast<std::size_t>(blockId);
        std::vector<float> blockVertices;
        blockVertices.reserve(vertices.size() / 5 * 10);
        for (std::size_t offset = 0; offset + 4 < vertices.size(); offset += 5) {
            blockVertices.insert(blockVertices.end(),
                                 {vertices[offset], vertices[offset + 1], vertices[offset + 2],
                                  vertices[offset + 3], vertices[offset + 4], 1.0f, 1.0f, 1.0f,
                                  1.0f, 0.0f});
        }
        blockVertexCounts[blockIndex] = static_cast<GLsizei>(blockVertices.size() / 10);
        glGenVertexArrays(1, &vaos[blockIndex]);
        glGenBuffers(1, &vbos[blockIndex]);
        glBindVertexArray(vaos[blockIndex]);
        glBindBuffer(GL_ARRAY_BUFFER, vbos[blockIndex]);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(blockVertices.size() * sizeof(float)),
                     blockVertices.data(), GL_STATIC_DRAW);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 10 * sizeof(float), nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(4);
        glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                              reinterpret_cast<void*>(6 * sizeof(float)));
        glEnableVertexAttribArray(5);
    }
    constexpr float halfWidth = 0.42f;
    constexpr float halfHeight = 0.42f;
    constexpr float halfDepth = 0.10f;
    constexpr float faces[6][4][3] = {{{-halfWidth, -halfHeight, halfDepth},
                                       {-halfWidth, halfHeight, halfDepth},
                                       {halfWidth, halfHeight, halfDepth},
                                       {halfWidth, -halfHeight, halfDepth}},
                                      {{halfWidth, -halfHeight, -halfDepth},
                                       {halfWidth, halfHeight, -halfDepth},
                                       {-halfWidth, halfHeight, -halfDepth},
                                       {-halfWidth, -halfHeight, -halfDepth}},
                                      {{-halfWidth, -halfHeight, -halfDepth},
                                       {-halfWidth, halfHeight, -halfDepth},
                                       {-halfWidth, halfHeight, halfDepth},
                                       {-halfWidth, -halfHeight, halfDepth}},
                                      {{halfWidth, -halfHeight, halfDepth},
                                       {halfWidth, halfHeight, halfDepth},
                                       {halfWidth, halfHeight, -halfDepth},
                                       {halfWidth, -halfHeight, -halfDepth}},
                                      {{-halfWidth, halfHeight, halfDepth},
                                       {-halfWidth, halfHeight, -halfDepth},
                                       {halfWidth, halfHeight, -halfDepth},
                                       {halfWidth, halfHeight, halfDepth}},
                                      {{-halfWidth, -halfHeight, -halfDepth},
                                       {-halfWidth, -halfHeight, halfDepth},
                                       {halfWidth, -halfHeight, halfDepth},
                                       {halfWidth, -halfHeight, -halfDepth}}};
    constexpr int faceOrder[6] = {0, 1, 2, 2, 3, 0};
    constexpr float quadUv[4][2] = {{0, 1}, {0, 0}, {1, 0}, {1, 1}};
    craftVertexCount = 36;
    for (int itemId = 1; itemId < static_cast<int>(CraftItem::Count); ++itemId) {
        const CraftItem item = static_cast<CraftItem>(itemId);
        const int tileIndex = craftItemTile(item);
        if (tileIndex < 0)
            continue;
        vertices.clear();
        const AtlasUvRect rect = TextureAtlasLayout::uiTileUv(tileIndex);
        for (int face = 0; face < 6; ++face) {
            for (int corner : faceOrder) {
                float u = quadUv[corner][0];
                float v = quadUv[corner][1];
                if (face == 2) {
                    u = 0.0f;
                } else if (face == 3) {
                    u = 1.0f;
                } else if (face == 4) {
                    v = 0.0f;
                } else if (face == 5) {
                    v = 1.0f;
                }
                vertices.insert(vertices.end(),
                                {faces[face][corner][0], faces[face][corner][1],
                                 faces[face][corner][2], rect.u0 + (rect.u1 - rect.u0) * u,
                                 rect.vTop + (rect.vBottom - rect.vTop) * v});
            }
        }
        const std::size_t itemIndex = static_cast<std::size_t>(itemId);
        glGenVertexArrays(1, &craftVaos[itemIndex]);
        glGenBuffers(1, &craftVbos[itemIndex]);
        glBindVertexArray(craftVaos[itemIndex]);
        glBindBuffer(GL_ARRAY_BUFFER, craftVbos[itemIndex]);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STATIC_DRAW);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 5 * sizeof(float), nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 5 * sizeof(float),
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
    }
    toolVertexCount = 0;
    for (int toolId = static_cast<int>(ToolType::WoodenPickaxe);
         toolId <= static_cast<int>(ToolType::DiamondSpear); ++toolId) { // SPEARS_RENDER
        const ToolType tool = static_cast<ToolType>(toolId);
        if (toolDefinition(tool) == nullptr)
            continue;
        buildToolMesh(vertices, tool);
        const std::size_t toolIndex = static_cast<std::size_t>(toolId);
        glGenVertexArrays(1, &toolVaos[toolIndex]);
        glGenBuffers(1, &toolVbos[toolIndex]);
        glBindVertexArray(toolVaos[toolIndex]);
        glBindBuffer(GL_ARRAY_BUFFER, toolVbos[toolIndex]);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STATIC_DRAW);
        constexpr GLsizei stride = 10 * sizeof(float);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(4);
        glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(6 * sizeof(float)));
        glEnableVertexAttribArray(5);
        toolVertexCount = static_cast<GLsizei>(vertices.size() / 10);
    }
    armorVertexCount = 0;
    for (int armorId = static_cast<int>(ArmorType::IronHelmet);
         armorId <= static_cast<int>(ArmorType::CopperBoots); ++armorId) {
        const ArmorType armor = static_cast<ArmorType>(armorId);
        if (armorMaximumDurability(armor) <= 0)
            continue;
        buildArmorMesh(vertices, armor);
        const std::size_t armorIndex = static_cast<std::size_t>(armorId);
        glGenVertexArrays(1, &armorVaos[armorIndex]);
        glGenBuffers(1, &armorVbos[armorIndex]);
        glBindVertexArray(armorVaos[armorIndex]);
        glBindBuffer(GL_ARRAY_BUFFER, armorVbos[armorIndex]);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STATIC_DRAW);
        constexpr GLsizei stride = 10 * sizeof(float);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(4);
        glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(6 * sizeof(float)));
        glEnableVertexAttribArray(5);
        armorVertexCount = static_cast<GLsizei>(vertices.size() / 10);
    }
    buildVoxelModels();
    glBindVertexArray(0);
    const bool blockModelsReady =
        std::all_of(vaos.begin() + 1, vaos.end(), [](GLuint id) { return id != 0; });
    bool craftModelsReady = true;
    for (int itemId = 1; itemId < static_cast<int>(CraftItem::Count); ++itemId) {
        const CraftItem item = static_cast<CraftItem>(itemId);
        if (craftItemTile(item) < 0)
            continue;
        craftModelsReady &= craftVaos[static_cast<std::size_t>(itemId)] != 0;
    }
    bool toolModelsReady = true;
    for (int toolId = static_cast<int>(ToolType::WoodenPickaxe);
         toolId <= static_cast<int>(ToolType::DiamondSpear); ++toolId) { // SPEARS_RENDER
        if (toolDefinition(static_cast<ToolType>(toolId)) != nullptr) {
            toolModelsReady &= toolVaos[static_cast<std::size_t>(toolId)] != 0;
        }
    }
    bool armorModelsReady = true;
    for (int armorId = static_cast<int>(ArmorType::IronHelmet);
         armorId <= static_cast<int>(ArmorType::CopperBoots); ++armorId) {
        armorModelsReady &= armorVaos[static_cast<std::size_t>(armorId)] != 0;
    }
    return blockModelsReady && craftModelsReady && toolModelsReady && armorModelsReady;
}

void DroppedItems::releaseVoxelModels() {
    const auto release = [](VoxelModel& model) {
        if (model.vbo != 0)
            glDeleteBuffers(1, &model.vbo);
        if (model.vao != 0)
            glDeleteVertexArrays(1, &model.vao);
        if (model.texture != 0)
            glDeleteTextures(1, &model.texture);
        model = VoxelModel{};
    };
    for (VoxelModel& model : toolVoxels)
        release(model);
    for (VoxelModel& model : armorVoxels)
        release(model);
    for (VoxelModel& model : craftVoxels)
        release(model);
    for (VoxelModel& model : bowPullingVoxels) // BOW_PULLING
        release(model);
    release(pointedDripstoneVoxel); // DRIPSTONE_ITEM
    for (VoxelModel& model : signVoxels)
        release(model); // WOOD_SIGN_ITEMS
}

void DroppedItems::buildVoxelModels() {
    releaseVoxelModels();
    const char* configuredAtlas = std::getenv("MINI_VOXEL_UI_ATLAS");
    const std::filesystem::path atlasPath =
        configuredAtlas != nullptr ? std::filesystem::path(configuredAtlas)
                                   : std::filesystem::path("assets/textures/ui_atlas.png");
    const std::filesystem::path itemDirectory = atlasPath.parent_path() / "items";

    const auto upload = [](VoxelModel& model, const std::vector<float>& vertices, GLuint texture) {
        if (vertices.empty())
            return false;
        glGenVertexArrays(1, &model.vao);
        glGenBuffers(1, &model.vbo);
        glBindVertexArray(model.vao);
        glBindBuffer(GL_ARRAY_BUFFER, model.vbo);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STATIC_DRAW);
        constexpr GLsizei stride = 10 * sizeof(float);
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, stride, nullptr);
        glEnableVertexAttribArray(0);
        glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(3 * sizeof(float)));
        glEnableVertexAttribArray(1);
        glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(5 * sizeof(float)));
        glEnableVertexAttribArray(4);
        glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, stride,
                              reinterpret_cast<void*>(6 * sizeof(float)));
        glEnableVertexAttribArray(5);
        model.count = static_cast<GLsizei>(vertices.size() / 10);
        model.texture = texture;
        return true;
    };
    // Reads the first icon file that exists and turns it into a model with its own texture.
    const auto fromFiles = [&](VoxelModel& model, const std::vector<std::string>& names) {
        for (const std::string& name : names) {
            const std::filesystem::path path = itemDirectory / (name + ".png");
            std::error_code ignored;
            if (!std::filesystem::exists(path, ignored))
                continue;
            LoadedImage image;
            if (!loadPngRgba(path.string(), image))
                continue;
            const std::vector<float> vertices =
                buildIconSlab(image, 0, 0, image.width, image.height);
            if (vertices.empty())
                continue;
            const GLuint texture = createTexture(image);
            if (texture == 0)
                continue;
            if (upload(model, vertices, texture))
                return;
            glDeleteTextures(1, &texture);
        }
    };

    LoadedImage atlasImage;
    std::error_code ignored;
    const bool atlasLoaded =
        std::filesystem::exists(atlasPath, ignored) && loadPngRgba(atlasPath.string(), atlasImage);
    if (atlasLoaded && atlasImage.width == TextureAtlasLayout::UiWidth &&
        atlasImage.height < TextureAtlasLayout::UiHeight &&
        (TextureAtlasLayout::UiHeight - atlasImage.height) % TextureAtlasLayout::UiCellSize == 0) {
        atlasImage.rgba.resize(static_cast<std::size_t>(TextureAtlasLayout::UiWidth) *
                                   TextureAtlasLayout::UiHeight * 4,
                               0);
        atlasImage.height = TextureAtlasLayout::UiHeight;
    }
    if (atlasLoaded && atlasImage.width == TextureAtlasLayout::UiWidth &&
        atlasImage.height == TextureAtlasLayout::UiHeight) {
        for (int itemId = 1; itemId < static_cast<int>(CraftItem::Count); ++itemId) {
            const CraftItem item = static_cast<CraftItem>(itemId);
            if (item == CraftItem::ClayBall || item == CraftItem::Brick ||
                item == CraftItem::FlowerPot)
                continue;
            const int tile = craftItemTile(item);
            if (tile < 0)
                continue;
            const int column = tile % TextureAtlasLayout::UiColumns;
            const int row = tile / TextureAtlasLayout::UiColumns;
            upload(craftVoxels[static_cast<std::size_t>(itemId)],
                   buildIconSlab(
                       atlasImage,
                       column * TextureAtlasLayout::UiCellSize + TextureAtlasLayout::UiPadding,
                       row * TextureAtlasLayout::UiCellSize + TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiTileSize),
                   0);
        }
        // BOW_PULLING: the bow's three drawing pictures (the plain bow is built above)
        const UiTextureTile pullingTiles[3] = {UiTextureTile::BowPulling0,
                                               UiTextureTile::BowPulling1,
                                               UiTextureTile::BowPulling2};
        for (std::size_t pulling = 0; pulling < 3; ++pulling) {
            const int tile = static_cast<int>(pullingTiles[pulling]);
            const int column = tile % TextureAtlasLayout::UiColumns;
            const int row = tile / TextureAtlasLayout::UiColumns;
            upload(bowPullingVoxels[pulling],
                   buildIconSlab(
                       atlasImage,
                       column * TextureAtlasLayout::UiCellSize + TextureAtlasLayout::UiPadding,
                       row * TextureAtlasLayout::UiCellSize + TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiTileSize),
                   0);
        }
    } else {
        std::cerr << "Voxel items: ui atlas not readable, materials keep the flat model\n";
    }
    // SLIME_BALL_MODEL: the slime ball is not in the ui_atlas.png file, so build its model from its
    // own png
    {
        VoxelModel& slimeBall = craftVoxels[static_cast<std::size_t>(CraftItem::SlimeBall)];
        if (slimeBall.vbo != 0)
            glDeleteBuffers(1, &slimeBall.vbo);
        if (slimeBall.vao != 0)
            glDeleteVertexArrays(1, &slimeBall.vao);
        if (slimeBall.texture != 0)
            glDeleteTextures(1, &slimeBall.texture);
        slimeBall = VoxelModel{};
        fromFiles(slimeBall, {"slime_ball"});
    }
    // ITEM_ICON_MODELS: these items are not (or not correctly) in the ui_atlas.png
    // file, so their dropped / held model is built from their own png: the carrot
    // (the atlas file has the crop stage), the golden carrot and the newer potions.
    // If the png is missing, the model from the atlas (or the fallback) stays.
    {
        struct IconModel {
            CraftItem item;
            std::vector<std::string> names;
        };
        const IconModel overrides[] = {
            {CraftItem::Wheat, {"wheat"}},
            {CraftItem::Carrot, {"carrot"}},
            {CraftItem::GoldenCarrot, {"golden_carrot"}},
            {CraftItem::NightVisionPotion, {"night_vision_potion", "speed_potion"}},
            {CraftItem::RegenerationPotion, {"regeneration_potion", "speed_potion"}},
            {CraftItem::WaterBreathingPotion, {"water_breathing_potion", "speed_potion"}},
            {CraftItem::JumpBoostPotion, {"jump_boost_potion", "speed_potion"}},
            {CraftItem::MilkBucket, {"milk_bucket", "water_bucket"}},
            {CraftItem::String, {"string"}},
            {CraftItem::SpiderEye, {"spider_eye"}},
            {CraftItem::GoldenApple, {"golden_apple"}},
            {CraftItem::GlowstoneDust, {"glowstone_dust"}},
            {CraftItem::FermentedSpiderEye, {"fermented_spider_eye"}},
            {CraftItem::SlownessPotion, {"slowness_potion", "speed_potion"}},
            {CraftItem::HarmingPotion, {"harming_potion", "healing_potion"}},
            {CraftItem::WeaknessPotion, {"weakness_potion", "speed_potion"}},
            {CraftItem::InvisibilityPotion,
             {"invisibility_potion", "night_vision_potion", "speed_potion"}},
            {CraftItem::SlowFallingPotion,
             {"slow_falling_potion", "speed_potion"}},          // REDSTONE_SLOW_FALLING
            {CraftItem::PhantomMembrane, {"phantom_membrane"}}, // REDSTONE_SLOW_FALLING
            {CraftItem::BlazeRod, {"blaze_rod"}},   // REDSTONE_BLAZE_GHAST_ITEMS
            {CraftItem::GhastTear, {"ghast_tear"}},   // REDSTONE_BLAZE_GHAST_ITEMS
            {CraftItem::BlazePowder, {"blaze_powder"}},   // REDSTONE_BLAZE_POWDER
            {CraftItem::Bread, {"bread"}},
            {CraftItem::BakedPotato, {"baked_potato"}},
            {CraftItem::PoisonousPotato, {"poisonous_potato"}},
            {CraftItem::SplashSpeedPotion,
             {"splash_speed_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashFireResistancePotion,
             {"splash_fire_resistance_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashNightVisionPotion,
             {"splash_night_vision_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashRegenerationPotion,
             {"splash_regeneration_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashWaterBreathingPotion,
             {"splash_water_breathing_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashJumpBoostPotion,
             {"splash_jump_boost_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashSlownessPotion,
             {"splash_slowness_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashInvisibilityPotion,
             {"splash_invisibility_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashWeaknessPotion,
             {"splash_weakness_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashHarmingPotion,
             {"splash_harming_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::SplashHealingPotion,
             {"splash_healing_potion", "splash_speed_potion"}}, // REDSTONE_SPLASH_ICONS
            {CraftItem::PoisonPotion, {"poison_potion", "speed_potion"}},   // REDSTONE_POISON_POTION
            {CraftItem::SplashPoisonPotion, {"splash_poison_potion", "splash_speed_potion"}},   // REDSTONE_POISON_POTION
            {CraftItem::StrengthPotion, {"strength_potion", "speed_potion"}},   // REDSTONE_STRENGTH_POTION
            {CraftItem::SplashStrengthPotion, {"splash_strength_potion", "splash_speed_potion"}},   // REDSTONE_STRENGTH_POTION
        };
        for (const IconModel& entry : overrides) {
            VoxelModel& model = craftVoxels[static_cast<std::size_t>(entry.item)];
            const VoxelModel previous = model;
            model = VoxelModel{};
            fromFiles(model, entry.names);
            if (model.vao == 0) {
                model = previous;
                continue;
            }
            if (previous.vbo != 0)
                glDeleteBuffers(1, &previous.vbo);
            if (previous.vao != 0)
                glDeleteVertexArrays(1, &previous.vao);
            if (previous.texture != 0)
                glDeleteTextures(1, &previous.texture);
        }
    }
    // If the UI atlas is missing or a craft item has no atlas tile, create a
    // small 3D pixel model instead of falling back to the old flat mesh.
    for (int itemId = 1; itemId < static_cast<int>(CraftItem::Count); ++itemId) {
        VoxelModel& model = craftVoxels[static_cast<std::size_t>(itemId)];
        if (model.vao != 0)
            continue;
        const CraftItem item = static_cast<CraftItem>(itemId);
        if (item == CraftItem::ClayBall || item == CraftItem::Brick || item == CraftItem::FlowerPot)
            continue;
        const int tile = craftItemTile(item);
        if (tile < 0)
            continue;
        LoadedImage fallback;
        fallback.width = fallback.height = 16;
        fallback.rgba.assign(static_cast<std::size_t>(16 * 16 * 4), 0);
        const std::uint32_t hash = static_cast<std::uint32_t>(itemId) * 1103515245U + 12345U;
        const unsigned char r = 90 + static_cast<unsigned char>(hash & 0x7fU);
        const unsigned char g = 90 + static_cast<unsigned char>((hash >> 7) & 0x7fU);
        const unsigned char b = 90 + static_cast<unsigned char>((hash >> 14) & 0x7fU);
        for (int y = 3; y < 13; ++y) {
            for (int x = 3; x < 13; ++x) {
                const std::size_t at =
                    (static_cast<std::size_t>(y) * 16 + static_cast<std::size_t>(x)) * 4;
                fallback.rgba[at] = r;
                fallback.rgba[at + 1] = g;
                fallback.rgba[at + 2] = b;
                fallback.rgba[at + 3] = 255;
            }
        }
        const GLuint texture = createTexture(fallback);
        if (texture != 0 &&
            !upload(model, buildIconSlab(fallback, 0, 0, fallback.width, fallback.height),
                    texture)) {
            glDeleteTextures(1, &texture);
        }
    }
    fromFiles(craftVoxels[static_cast<std::size_t>(CraftItem::ClayBall)], {"clay_ball"});
    fromFiles(craftVoxels[static_cast<std::size_t>(CraftItem::Brick)], {"brick"});
    fromFiles(craftVoxels[static_cast<std::size_t>(CraftItem::FlowerPot)], {"flower_pot"});
    // WOOD_SIGN_ITEMS: a dropped sign is its flat icon from items/, as a slab of cubes.
    // Poplar has no icon of its own yet: it takes the oak one.
    for (int index = 0; index < SignItemCount; ++index) {
        const std::string name = signItemFileName(index);
        std::vector<std::string> names{name};
        if (name.rfind("poplar_", 0) == 0)
            names.push_back("oak_sign");
        fromFiles(signVoxels[static_cast<std::size_t>(index)], names);
    }
    for (int toolId = static_cast<int>(ToolType::WoodenPickaxe);
         toolId <= static_cast<int>(ToolType::DiamondSpear); ++toolId) { // SPEARS_RENDER
        const ToolType tool = static_cast<ToolType>(toolId);
        if (toolDefinition(tool) == nullptr)
            continue;
        fromFiles(toolVoxels[static_cast<std::size_t>(toolId)], toolIconNames(tool));
        VoxelModel& model = toolVoxels[static_cast<std::size_t>(toolId)];
        if (model.vao == 0) {
            LoadedImage fallback = makeFallbackIcon(tool);
            const GLuint texture = createTexture(fallback);
            if (texture != 0 &&
                !upload(model, buildIconSlab(fallback, 0, 0, fallback.width, fallback.height),
                        texture)) {
                glDeleteTextures(1, &texture);
            }
        }
    }
    for (int armorId = static_cast<int>(ArmorType::IronHelmet);
         armorId <= static_cast<int>(ArmorType::CopperBoots); ++armorId) {
        const ArmorType armor = static_cast<ArmorType>(armorId);
        if (armorMaximumDurability(armor) <= 0)
            continue;
        fromFiles(armorVoxels[static_cast<std::size_t>(armorId)], armorIconNames(armor));
        VoxelModel& model = armorVoxels[static_cast<std::size_t>(armorId)];
        if (model.vao == 0) {
            LoadedImage fallback = makeFallbackArmorIcon(armor);
            const GLuint texture = createTexture(fallback);
            if (texture != 0 &&
                !upload(model, buildIconSlab(fallback, 0, 0, fallback.width, fallback.height),
                        texture)) {
                glDeleteTextures(1, &texture);
            }
        }
    }
    // DRIPSTONE_ITEM: pointed dripstone is a flat item: a slab of small cubes cut from the block
    // tile of the stalagmite tip (the block atlas is read once, here).
    {
        const char* configuredBlockAtlas = std::getenv("MINI_VOXEL_BLOCK_ATLAS");
        const std::filesystem::path blockAtlasPath =
            configuredBlockAtlas != nullptr ? std::filesystem::path(configuredBlockAtlas)
                                            : std::filesystem::path("assets/textures/atlas.png");
        LoadedImage blockAtlasImage;
        if (std::filesystem::exists(blockAtlasPath, ignored) &&
            loadPngRgba(blockAtlasPath.string(), blockAtlasImage) &&
            blockAtlasImage.width == TextureAtlasLayout::BlockWidth &&
            blockAtlasImage.height == TextureAtlasLayout::BlockHeight) {
            const int tile =
                static_cast<int>(Chunk::textureForBlock(Block::PointedDripstoneUpTip, 0));
            const int column = tile % TextureAtlasLayout::BlockColumns;
            const int row = tile / TextureAtlasLayout::BlockColumns;
            const GLuint texture = createTexture(blockAtlasImage);
            if (texture != 0 && !upload(pointedDripstoneVoxel,
                                        buildIconSlab(blockAtlasImage,
                                                      column * TextureAtlasLayout::BlockCellSize +
                                                          TextureAtlasLayout::BlockPadding,
                                                      row * TextureAtlasLayout::BlockCellSize +
                                                          TextureAtlasLayout::BlockPadding,
                                                      TextureAtlasLayout::BlockTileSize,
                                                      TextureAtlasLayout::BlockTileSize),
                                        texture)) {
                glDeleteTextures(1, &texture);
            }
        } else {
            std::cerr << "Voxel items: the block atlas is missing or has another size, pointed "
                         "dripstone keeps the cube model\n";
        }
    }
}

const DroppedItems::VoxelModel* DroppedItems::voxelModelFor(const DroppedItem& item) const {
    const VoxelModel* model = nullptr;
    if (item.tool != ToolType::None) {
        const std::size_t index = static_cast<std::size_t>(item.tool);
        if (index < toolVoxels.size())
            model = &toolVoxels[index];
    } else if (item.armor != ArmorType::None) {
        const std::size_t index = static_cast<std::size_t>(item.armor);
        if (index < armorVoxels.size())
            model = &armorVoxels[index];
    } else if (item.craftItem != CraftItem::None) {
        const std::size_t index = static_cast<std::size_t>(item.craftItem);
        if (index < craftVoxels.size())
            model = &craftVoxels[index];
    } else if (isPointedDripstone(item.type)) { // DRIPSTONE_ITEM
        model = &pointedDripstoneVoxel;
    } else if (const int signIndex = signItemIndex(item.type); signIndex >= 0) { // WOOD_SIGN_ITEMS
        model = &signVoxels[static_cast<std::size_t>(signIndex)];
    }
    return model != nullptr && model->vao != 0 ? model : nullptr;
}

void DroppedItems::clearRenderer() {
    releaseVoxelModels();
    glDeleteBuffers(static_cast<GLsizei>(vbos.size()), vbos.data());
    glDeleteVertexArrays(static_cast<GLsizei>(vaos.size()), vaos.data());
    glDeleteBuffers(static_cast<GLsizei>(craftVbos.size()), craftVbos.data());
    glDeleteVertexArrays(static_cast<GLsizei>(craftVaos.size()), craftVaos.data());
    glDeleteBuffers(static_cast<GLsizei>(toolVbos.size()), toolVbos.data());
    glDeleteVertexArrays(static_cast<GLsizei>(toolVaos.size()), toolVaos.data());
    glDeleteBuffers(static_cast<GLsizei>(armorVbos.size()), armorVbos.data());
    glDeleteVertexArrays(static_cast<GLsizei>(armorVaos.size()), armorVaos.data());
    vbos.fill(0);
    vaos.fill(0);
    craftVbos.fill(0);
    craftVaos.fill(0);
    toolVbos.fill(0);
    toolVaos.fill(0);
    armorVbos.fill(0);
    armorVaos.fill(0);
    blockVertexCounts.fill(0);
    craftVertexCount = 0;
    toolVertexCount = 0;
    armorVertexCount = 0;
}

bool DroppedItems::spawn(Block type, Vec3 position) {
    static thread_local std::mt19937 generator(std::random_device{}());
    std::uniform_real_distribution<float> horizontal(-0.75f, 0.75f);
    std::uniform_real_distribution<float> upward(1.2f, 2.1f);
    return spawnStack(type, 1, position,
                      {horizontal(generator), upward(generator), horizontal(generator)});
}

bool DroppedItems::spawnNether(Block type, Vec3 position) {
    if (!spawn(type, position))
        return false;
    dropped.back().netherDimension = true;
    dropped.back().pickupDelay = 0.25f;
    return true;
}

bool DroppedItems::spawnNetherCraftStack(CraftItem type, int count, Vec3 position) {
    if (!spawnCraftStack(type, count, position))
        return false;
    dropped.back().netherDimension = true;
    return true;
}

void DroppedItems::markLastAsNether(bool netherDimension) {
    if (!dropped.empty())
        dropped.back().netherDimension = netherDimension;
}

bool DroppedItems::spawnCraftStack(CraftItem type, int count, Vec3 position) {
    static thread_local std::mt19937 generator(std::random_device{}());
    std::uniform_real_distribution<float> horizontal(-0.75f, 0.75f);
    std::uniform_real_distribution<float> upward(1.2f, 2.1f);
    return spawnCraftStack(type, count, position,
                           {horizontal(generator), upward(generator), horizontal(generator)}, false,
                           0.0f, 0.25f);
}

bool DroppedItems::spawnCraftStack(CraftItem type, int count, Vec3 position, Vec3 velocity,
                                   bool grounded, float age, float pickupDelay) {
    DroppedItem item;
    item.craftItem = type;
    item.count = count;
    item.position = position;
    item.velocity = velocity;
    item.grounded = grounded;
    item.age = age;
    item.pickupDelay = std::max(0.0f, pickupDelay);
    if (!validItem(item) || dropped.size() >= MaximumSavedItems)
        return false;
    dropped.push_back(item);
    return true;
}

bool DroppedItems::spawnStack(const ItemStack& stack, Vec3 position, Vec3 velocity, bool grounded,
                              float age, float pickupDelay) {
    DroppedItem item;
    item.type = stack.type;
    item.count = stack.count;
    item.position = position;
    item.velocity = velocity;
    item.grounded = grounded;
    item.age = age;
    item.pickupDelay = std::max(0.0f, pickupDelay);
    item.craftItem = stack.craftItem;
    item.tool = stack.tool;
    item.armor = stack.armor;
    item.durability = stack.durability;
    item.unbreakingLevel = stack.unbreakingLevel;
    item.mending = stack.mending;
    item.efficiencyLevel = stack.efficiencyLevel;
    item.extraEnchantments = stack.extraEnchantments;
    if (!validItem(item) || (stack.isCraftItem() && stack.craftItem != CraftItem::EnchantedBook) ||
        dropped.size() >= MaximumSavedItems) {
        return false;
    }
    dropped.push_back(item);
    return true;
}

bool DroppedItems::spawnStack(Block type, int count, Vec3 position, Vec3 velocity, bool grounded,
                              float age, float pickupDelay) {
    DroppedItem item;
    item.type = type;
    item.count = count;
    item.position = position;
    item.velocity = velocity;
    item.age = age;
    item.grounded = grounded;
    item.pickupDelay = std::max(0.0f, pickupDelay);
    if (!validItem(item) || dropped.size() >= MaximumSavedItems)
        return false;
    dropped.push_back(item);
    return true;
}

void DroppedItems::removeLast() {
    if (!dropped.empty())
        dropped.pop_back();
}

// REDSTONE_ENDER_PEARL
void DroppedItems::spawnProjectile(CraftItem type, Vec3 position, Vec3 velocity) {
    DroppedItem item;
    item.craftItem = type;
    item.count = 1;
    item.position = position;
    item.velocity = velocity;
    item.pickupDelay = 1000.0f;
    item.projectile = true;
    dropped.push_back(item);
}

// SNOWBALL_THROW
void DroppedItems::spawnSnowballProjectile(Vec3 position, Vec3 velocity) {
    DroppedItem item;
    item.craftItem = CraftItem::Snowball;
    item.count = 1;
    item.position = position;
    item.velocity = velocity;
    item.pickupDelay = 1000.0f;
    item.projectile = true;
    dropped.push_back(item);
}

void DroppedItems::updateProjectiles(const World& world, float deltaTime,
                                     const std::function<bool(Vec3, Vec3)>& hitEntity) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    for (std::size_t index = 0; index < dropped.size();) {
        DroppedItem& item = dropped[index];
        if (!item.projectile) {
            ++index;
            continue;
        }
        item.age += dt;
        item.velocity.y -=
            (isSplashPotion(item.craftItem) ? 20.0f : 12.0f) * dt; // REDSTONE_SPLASH_POTIONS
        const Vec3 movement = item.velocity * dt;
        const float maxDistance =
            std::max({std::abs(movement.x), std::abs(movement.y), std::abs(movement.z)});
        const int steps = std::max(1, static_cast<int>(std::ceil(maxDistance / 0.1f)));
        const Vec3 step = movement * (1.0f / static_cast<float>(steps));
        bool finished = item.age > 6.0f;
        for (int i = 0; i < steps && !finished; ++i) {
            item.position.x += step.x;
            item.position.y += step.y;
            item.position.z += step.z;
            if (collides(world, item.position)) {
                finished = true;
                projectileImpacts.push_back(
                    {item.position, item.velocity, item.craftItem}); // PROJECTILE_IMPACT
            } else if (hitEntity && hitEntity(item.position, item.velocity)) {
                finished = true;
                projectileImpacts.push_back(
                    {item.position, item.velocity, item.craftItem}); // PROJECTILE_IMPACT
            }
        }
        if (finished) {
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
            continue;
        }
        ++index;
    }
}

bool DroppedItems::collides(const World& world, Vec3 center) {
    const int minX = static_cast<int>(std::floor(center.x - ItemHalfSize));
    const int maxX = static_cast<int>(std::floor(center.x + ItemHalfSize));
    const int minY = static_cast<int>(std::floor(center.y - ItemHalfHeight));
    const int maxY = static_cast<int>(std::floor(center.y + ItemHalfHeight));
    const int minZ = static_cast<int>(std::floor(center.z - ItemHalfSize));
    const int maxZ = static_cast<int>(std::floor(center.z + ItemHalfSize));
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            for (int y = minY; y <= maxY; ++y) {
                if (y < 0 || y >= Chunk::Height)
                    return true;
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, block) ||
                    (block != Block::Air && block != Block::SnowLayer)) {
                    return true;
                }
            }
        }
    }
    return false;
}

// LAVA_MOBS: dropped items that touch lava are destroyed.
// REDSTONE_PISTON_PUSH
void DroppedItems::pushInBox(Vec3 boxMin, Vec3 boxMax, Vec3 velocityChange) {
    for (DroppedItem& item : dropped) {
        if (item.projectile || item.netherDimension)
            continue;
        if (item.position.x < boxMin.x || item.position.x > boxMax.x ||
            item.position.y < boxMin.y || item.position.y > boxMax.y ||
            item.position.z < boxMin.z || item.position.z > boxMax.z)
            continue;
        item.velocity.x += velocityChange.x;
        item.velocity.y = std::max(item.velocity.y, velocityChange.y);
        item.velocity.z += velocityChange.z;
        item.grounded = false;
    }
}

namespace {

// NETHERITE_FIREPROOF: these items do not burn, they rise to the lava surface.
bool floatsInLava(const DroppedItem& item) {
    return item.craftItem == CraftItem::HorseArmorNetherite ||
           item.craftItem == CraftItem::AncientDebris ||
           item.craftItem == CraftItem::NetheriteScrap ||
           item.craftItem == CraftItem::NetheriteIngot ||
           item.type == Block::AncientDebris ||
           item.tool == ToolType::NetheritePickaxe ||
           item.tool == ToolType::NetheriteAxe ||
           item.tool == ToolType::NetheriteShovel ||
           item.tool == ToolType::NetheriteHoe ||
           item.tool == ToolType::NetheriteSword ||
           item.armor == ArmorType::NetheriteHelmet ||
           item.armor == ArmorType::NetheriteChestplate ||
           item.armor == ArmorType::NetheriteLeggings ||
           item.armor == ArmorType::NetheriteBoots;
}

void floatUp(DroppedItem& item) {
    item.velocity.x *= 0.9f;
    item.velocity.z *= 0.9f;
    item.velocity.y = 1.5f;
    item.grounded = false;
}

} // namespace

void DroppedItems::burnInLava(const World& world) {
    for (std::size_t index = 0; index < dropped.size();) {
        DroppedItem& item = dropped[index];
        Block cell = Block::Air;
        if (!item.netherDimension && !item.projectile &&
            world.tryGetBlockAtWorld(static_cast<int>(std::floor(item.position.x)),
                                     static_cast<int>(std::floor(item.position.y)),
                                     static_cast<int>(std::floor(item.position.z)), cell) &&
            isAnyLava(cell)) {
            if (floatsInLava(item)) {
                floatUp(item);
                ++index;
                continue;
            }
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
        } else {
            ++index;
        }
    }
}

// NETHER_LAVA: Nether items that touch lava are destroyed.
void DroppedItems::burnInLavaNether(const std::function<bool(Vec3)>& inLava) {
    for (std::size_t index = 0; index < dropped.size();) {
        DroppedItem& item = dropped[index];
        if (item.netherDimension && !item.projectile && inLava(item.position)) {
            if (floatsInLava(item)) {
                floatUp(item);
                ++index;
                continue;
            }
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
        } else {
            ++index;
        }
    }
}

bool DroppedItems::update(const World& world, Inventory& inventory, Vec3 playerPosition,
                          float deltaTime) {
    return update(
        inventory, playerPosition, deltaTime, [&](Vec3 center) { return collides(world, center); },
        false);
}

bool DroppedItems::update(Inventory& inventory, Vec3 playerPosition, float deltaTime,
                          const std::function<bool(Vec3)>& collidesAt, bool netherDimension) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.05f);
    bool collectedAny = false;
    for (std::size_t index = 0; index < dropped.size();) {
        DroppedItem& item = dropped[index];
        if (item.netherDimension != netherDimension) {
            ++index;
            continue;
        }
        if (item.projectile) { // SNOWBALL_THROW: moved by updateProjectiles
            ++index;
            continue;
        }
        item.age += dt;
        item.pickupDelay = std::max(0.0f, item.pickupDelay - dt);
        item.velocity.y = std::max(item.velocity.y - 22.0f * dt, -35.0f);
        const Vec3 movement = item.velocity * dt;
        const float maxDistance =
            std::max({std::abs(movement.x), std::abs(movement.y), std::abs(movement.z)});
        const int steps = std::max(1, static_cast<int>(std::ceil(maxDistance / 0.08f)));
        const Vec3 step = movement * (1.0f / static_cast<float>(steps));
        for (int i = 0; i < steps; ++i) {
            Vec3 candidate = item.position;
            candidate.x += step.x;
            if (!collidesAt(candidate))
                item.position.x = candidate.x;
            else
                item.velocity.x = 0.0f;
            candidate = item.position;
            candidate.z += step.z;
            if (!collidesAt(candidate))
                item.position.z = candidate.z;
            else
                item.velocity.z = 0.0f;
            candidate = item.position;
            candidate.y += step.y;
            if (!collidesAt(candidate)) {
                item.position.y = candidate.y;
                item.grounded = false;
            } else {
                if (step.y < 0.0f) {
                    item.position.y =
                        std::floor(candidate.y - ItemHalfHeight) + 1.0f + ItemHalfHeight;
                    item.grounded = true;
                }
                item.velocity.y = 0.0f;
            }
        }
        if (item.grounded) {
            item.velocity.x *= std::max(0.0f, 1.0f - 8.0f * dt);
            item.velocity.z *= std::max(0.0f, 1.0f - 8.0f * dt);
        }

        const Vec3 pickupCenter{playerPosition.x, playerPosition.y + 0.65f, playerPosition.z};
        const Vec3 delta = item.position - pickupCenter;
        if (item.pickupDelay <= 0.0f && dot(delta, delta) <= 1.35f * 1.35f) {
            const int inserted = collectDroppedItem(inventory, item);
            collectedAny = collectedAny || inserted > 0;
            if (item.count == 0) {
                dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
                continue;
            }
            if (inserted == 0) {
                ++index;
                continue;
            }
        }
        ++index;
    }
    return collectedAny;
}

void DroppedItems::draw(GLuint program, const Mat4& projection, const Mat4& view, GLuint blockAtlas,
                        GLuint uiAtlas, bool netherDimension, GLuint glintTexture) const {
    if (dropped.empty())
        return;
    glUseProgram(program);
    // ENCHANT_ITEM_GLINT: the world shader draws the glint when glintPass is 1.
    const GLint glintPassLocation = glGetUniformLocation(program, "glintPass");
    const bool glintReady = glintTexture != 0 && glintPassLocation >= 0;
    GLint previousDepthFunction = GL_LESS;
    GLint previousBlendSource = GL_SRC_ALPHA;
    GLint previousBlendDestination = GL_ONE_MINUS_SRC_ALPHA;
    GLint previousBlendSourceAlpha = GL_ONE;
    GLint previousBlendDestinationAlpha = GL_ONE_MINUS_SRC_ALPHA;
    GLboolean blendWasEnabled = GL_FALSE;
    if (glintReady) {
        glUniform1i(glGetUniformLocation(program, "glintTexture"), 1);
        const float glintSeconds =
            std::fmod(static_cast<float>(std::chrono::duration<double>(
                                             std::chrono::steady_clock::now().time_since_epoch())
                                             .count()),
                      4096.0f);
        glUniform1f(glGetUniformLocation(program, "glintTime"), glintSeconds);
        glGetIntegerv(GL_DEPTH_FUNC, &previousDepthFunction);
        glGetIntegerv(GL_BLEND_SRC_RGB, &previousBlendSource);
        glGetIntegerv(GL_BLEND_DST_RGB, &previousBlendDestination);
        glGetIntegerv(GL_BLEND_SRC_ALPHA, &previousBlendSourceAlpha);
        glGetIntegerv(GL_BLEND_DST_ALPHA, &previousBlendDestinationAlpha);
        blendWasEnabled = glIsEnabled(GL_BLEND);
    }
    const auto enchantedItem = [](const DroppedItem& item) {
        return item.efficiencyLevel != 0 || item.unbreakingLevel != 0 || item.mending ||
               item.craftItem == CraftItem::EnchantedBook ||
               std::any_of(item.extraEnchantments.begin(), item.extraEnchantments.end(),
                           [](std::uint8_t level) { return level != 0; });
    };
    const GLint foliageLocation = glGetUniformLocation(program, "foliageUvBounds");
    const GLint jungleLocation = glGetUniformLocation(program, "jungleFoliageUvBounds");
    const GLint acaciaLocation = glGetUniformLocation(program, "acaciaFoliageUvBounds");
    GLfloat savedFoliage[4]{};
    GLfloat savedJungle[4]{};
    GLfloat savedAcacia[4]{};
    glGetUniformfv(program, foliageLocation, savedFoliage);
    glGetUniformfv(program, jungleLocation, savedJungle);
    glGetUniformfv(program, acaciaLocation, savedAcacia);
    glUniform4f(foliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(jungleLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(acaciaLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
    if (netherDimension) {
        glUniform1f(glGetUniformLocation(program, "daylight"), 1.0f);
        glUniform1f(glGetUniformLocation(program, "nightVision"), 0.0f);
        glUniform1f(glGetUniformLocation(program, "shadowsEnabled"), 0.0f);
        glUniform1f(glGetUniformLocation(program, "fogStart"), 1.0e6f);
        glUniform1f(glGetUniformLocation(program, "fogEnd"), 2.0e6f);
    }
    glVertexAttrib1f(4, 1.0f);
    glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
    glActiveTexture(GL_TEXTURE0);
    for (const DroppedItem& item : dropped) {
        if (item.netherDimension != netherDimension)
            continue;
        Vec3 visualPosition = item.position;
        if (item.grounded)
            visualPosition.y += std::sin(item.age * 3.0f) * 0.035f;
        const bool craftItem = item.craftItem != CraftItem::None;
        const bool equipment = item.tool != ToolType::None || item.armor != ArmorType::None;
        const float scale = (equipment   ? 0.82f
                             : craftItem ? 0.42f
                                         : 0.32f) *
                            (craftItem && (item.craftItem == CraftItem::Sugar ||
                                           item.craftItem == CraftItem::SugarCane)
                                 ? 0.92f
                                 : 1.0f);
        if (craftItem || equipment)
            visualPosition.y -= 0.10f;
        const int copies = item.count >= 32 ? 3 : item.count >= 2 ? 2 : 1;
        if (const VoxelModel* voxel = voxelModelFor(item)) {
            // VOXEL_ITEMS: a slab of small cubes cut from the icon, standing upright.
            const float voxelScale = (item.projectile ? 0.28f // SNOWBALL_THROW
                                                      : (equipment ? 0.62f : 0.50f)) *
                                     (craftItem && (item.craftItem == CraftItem::Sugar ||
                                                    item.craftItem == CraftItem::SugarCane)
                                          ? 0.92f
                                          : 1.0f);
            Vec3 voxelPosition = item.position;
            voxelPosition.y += (item.grounded ? std::sin(item.age * 3.0f) * 0.035f : 0.0f) -
                               ItemHalfHeight + 0.5f * voxelScale + 0.10f;
            glBindTexture(GL_TEXTURE_2D, voxel->texture != 0 ? voxel->texture : uiAtlas);
            glBindVertexArray(voxel->vao);
            for (int copy = 0; copy < copies; ++copy) {
                Vec3 copyPosition = voxelPosition;
                copyPosition.x += (static_cast<float>(copy) - (copies - 1) * 0.5f) * 0.07f;
                copyPosition.y += static_cast<float>(copy) * 0.025f;
                float angle = item.age * 0.55f + static_cast<float>(copy) * 0.12f;
                float tilt = 0.0f;
                if (item.projectile) { // SNOWBALL_FACE: flat side towards the thrower
                    const float speed = std::sqrt(item.velocity.x * item.velocity.x +
                                                  item.velocity.y * item.velocity.y +
                                                  item.velocity.z * item.velocity.z);
                    if (speed > 0.001f) {
                        angle = std::atan2(item.velocity.x, item.velocity.z);
                        tilt = -std::asin(std::clamp(item.velocity.y / speed, -1.0f, 1.0f));
                    }
                }
                const Mat4 model = itemModel(copyPosition, angle, voxelScale, tilt);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0, voxel->count);
                if (glintReady &&
                    enchantedItem(item)) { // ENCHANT_ITEM_GLINT: same model, glint on top
                    glUniform1i(glintPassLocation, 1);
                    glActiveTexture(GL_TEXTURE1);
                    glBindTexture(GL_TEXTURE_2D, glintTexture);
                    glActiveTexture(GL_TEXTURE0);
                    glEnable(GL_BLEND);
                    glBlendFunc(GL_SRC_ALPHA, GL_ONE);
                    glDepthFunc(GL_LEQUAL);
                    glDrawArrays(GL_TRIANGLES, 0, voxel->count);
                    glDepthFunc(static_cast<GLenum>(previousDepthFunction));
                    glBlendFuncSeparate(static_cast<GLenum>(previousBlendSource),
                                        static_cast<GLenum>(previousBlendDestination),
                                        static_cast<GLenum>(previousBlendSourceAlpha),
                                        static_cast<GLenum>(previousBlendDestinationAlpha));
                    if (!blendWasEnabled)
                        glDisable(GL_BLEND);
                    glUniform1i(glintPassLocation, 0);
                }
            }
            continue;
        }
        if (equipment) {
            const GLuint vao = item.tool != ToolType::None
                                   ? (static_cast<std::size_t>(item.tool) < toolVaos.size()
                                          ? toolVaos[static_cast<std::size_t>(item.tool)]
                                          : 0)
                                   : (static_cast<std::size_t>(item.armor) < armorVaos.size()
                                          ? armorVaos[static_cast<std::size_t>(item.armor)]
                                          : 0);
            if (vao == 0)
                continue;
            glBindTexture(GL_TEXTURE_2D, uiAtlas);
            glBindVertexArray(vao);
            for (int copy = 0; copy < copies; ++copy) {
                Vec3 copyPosition = visualPosition;
                copyPosition.x += (static_cast<float>(copy) - (copies - 1) * 0.5f) * 0.07f;
                copyPosition.y += static_cast<float>(copy) * 0.025f;
                const Mat4 model = itemModel(
                    copyPosition, item.age * 0.55f + static_cast<float>(copy) * 0.12f, scale, 0.0f);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0,
                             item.tool != ToolType::None ? toolVertexCount : armorVertexCount);
            }
        } else if (item.craftItem != CraftItem::None) {
            const std::size_t itemIndex = static_cast<std::size_t>(item.craftItem);
            if (itemIndex >= craftVaos.size() || craftVaos[itemIndex] == 0)
                continue;
            glBindTexture(GL_TEXTURE_2D, uiAtlas);
            glBindVertexArray(craftVaos[itemIndex]);
            for (int copy = 0; copy < copies; ++copy) {
                Vec3 copyPosition = visualPosition;
                copyPosition.x += (static_cast<float>(copy) - (copies - 1) * 0.5f) * 0.07f;
                copyPosition.y += static_cast<float>(copy) * 0.025f;
                const Mat4 model = itemModel(
                    copyPosition, item.age * 0.55f + static_cast<float>(copy) * 0.12f, scale, 0.0f);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0, craftVertexCount);
            }
        } else {
            const std::size_t blockIndex = static_cast<std::size_t>(item.type);
            if (blockIndex >= vaos.size() || vaos[blockIndex] == 0)
                continue;
            glBindTexture(GL_TEXTURE_2D, blockAtlas);
            glBindVertexArray(vaos[blockIndex]);
            for (int copy = 0; copy < copies; ++copy) {
                Vec3 copyPosition = visualPosition;
                copyPosition.x += (static_cast<float>(copy) - (copies - 1) * 0.5f) * 0.07f;
                copyPosition.y += static_cast<float>(copy) * 0.025f;
                const Mat4 model = itemModel(
                    copyPosition, item.age * 0.55f + static_cast<float>(copy) * 0.12f, scale);
                glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                                   model.value.data());
                glDrawArrays(GL_TRIANGLES, 0, blockVertexCounts[blockIndex]);
            }
        }
    }
    glBindVertexArray(0);
    glUniform4fv(foliageLocation, 1, savedFoliage);
    glUniform4fv(jungleLocation, 1, savedJungle);
    glUniform4fv(acaciaLocation, 1, savedAcacia);
}

// ITEM_IN_HAND: one stack held in the right hand of the third-person avatar, drawn with the same
// meshes as dropped items. armModel is the model matrix of the right arm (the pivot is the
// shoulder, the arm hangs along -y, units are blocks). Like Minecraft's ItemInHandLayer the item
// sits 10 px down the arm (and 1 px in, 2 px forward), turned so that the icon's top points
// forward; then the item's thirdperson_righthand display transform is applied.
// REDSTONE_TRIDENT_3P_HELPER: the vanilla trident (TridentModel.java, texture 32 x 32) drawn in the avatar's hand.
namespace {
struct HeldTridentMesh {
    GLuint vao = 0;
    GLuint vbo = 0;
    GLuint texture = 0;
    GLsizei count = 0;
    bool tried = false;
};
HeldTridentMesh g_heldTrident;

bool buildHeldTrident() {
    HeldTridentMesh& mesh = g_heldTrident;
    if (mesh.tried)
        return mesh.vao != 0;
    mesh.tried = true;
    LoadedImage image;
    if (!loadPngRgba("assets/textures/entity/trident/trident.png", image) || image.width != 32 ||
        image.height != 32) {
        std::cerr << "Could not load the held trident skin\n";
        return false;
    }
    while (glGetError() != GL_NO_ERROR) {
    } // drop stale errors so createTexture does not take them for its own
    mesh.texture = createTexture(image);
    if (mesh.texture == 0)
        return false;
    struct Part { float mn[3]; float mx[3]; float u; float v; };
    // y-up: the prongs point to +Y, the shaft hangs below the origin (same boxes as the thrown one).
    const Part parts[5] = {{{-0.5f, -27.0f, -0.5f}, {0.5f, -2.0f, 0.5f}, 0.0f, 6.0f},
                           {{-1.5f, -2.0f, -0.5f}, {1.5f, 0.0f, 0.5f}, 4.0f, 0.0f},
                           {{-2.5f, -1.0f, -0.5f}, {-1.5f, 3.0f, 0.5f}, 4.0f, 3.0f},
                           {{-0.5f, 0.0f, -0.5f}, {0.5f, 4.0f, 0.5f}, 0.0f, 0.0f},
                           {{1.5f, -1.0f, -0.5f}, {2.5f, 3.0f, 0.5f}, 4.0f, 3.0f}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
    std::vector<float> data;
    for (const Part& part : parts) {
        const float w = part.mx[0] - part.mn[0], h = part.mx[1] - part.mn[1], d = part.mx[2] - part.mn[2];
        const float u = part.u, v = part.v;
        // -x, +x, +y, -y, -z, +z (x, y, width, height) in the 32 px layout
        const float regions[6][4] = {{u, v + d, d, h}, {u + d + w, v + d, d, h}, {u + d, v, w, d},
                                      {u + d + w, v, w, d}, {u + 2.0f * d + w, v + d, w, h},
                                      {u + d, v + d, w, h}};
        for (int face = 0; face < 6; ++face) {
            const float u0 = regions[face][0] / 32.0f;
            const float u1 = (regions[face][0] + regions[face][2]) / 32.0f;
            const float vTop = regions[face][1] / 32.0f;
            const float vBottom = (regions[face][1] + regions[face][3]) / 32.0f;
            float corner[4][3];
            for (int index = 0; index < 4; ++index)
                for (int axis = 0; axis < 3; ++axis)
                    corner[index][axis] = (Chunk::FaceCornerOffsets[face][index][axis] > 0.5f
                                               ? part.mx[axis]
                                               : part.mn[axis]) / 16.0f;
            for (int index : order) {
                data.insert(data.end(), {corner[index][0], corner[index][1], corner[index][2],
                                         uvCorners[index][0] == 0.0f ? u0 : u1,
                                         uvCorners[index][1] == 0.0f ? vBottom : vTop,
                                         1.0f, 1.0f, 1.0f, 1.0f, 0.0f});
            }
        }
    }
    mesh.count = static_cast<GLsizei>(data.size() / 10);
    glGenVertexArrays(1, &mesh.vao);
    glGenBuffers(1, &mesh.vbo);
    glBindVertexArray(mesh.vao);
    glBindBuffer(GL_ARRAY_BUFFER, mesh.vbo);
    glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(data.size() * sizeof(float)), data.data(),
                 GL_STATIC_DRAW);
    glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 10 * sizeof(float), nullptr);
    glEnableVertexAttribArray(0);
    glVertexAttribPointer(1, 2, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                          reinterpret_cast<void*>(3 * sizeof(float)));
    glEnableVertexAttribArray(1);
    glVertexAttribPointer(4, 1, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                          reinterpret_cast<void*>(5 * sizeof(float)));
    glEnableVertexAttribArray(4);
    glVertexAttribPointer(5, 4, GL_FLOAT, GL_FALSE, 10 * sizeof(float),
                          reinterpret_cast<void*>(6 * sizeof(float)));
    glEnableVertexAttribArray(5);
    glBindVertexArray(0);
    return true;
}
} // namespace

// REDSTONE_DROWNED_HOLD
void drawHeldTridentModel(GLuint program, const Mat4& model) {
    if (!buildHeldTrident())
        return;
    glUseProgram(program);
    const GLint modelLoc = glGetUniformLocation(program, "model");
    const GLint foliageLoc = glGetUniformLocation(program, "foliageUvBounds");
    const GLint jungleLoc = glGetUniformLocation(program, "jungleFoliageUvBounds");
    const GLint acaciaLoc = glGetUniformLocation(program, "acaciaFoliageUvBounds");
    GLfloat savedModel[16]{}, savedF[4]{}, savedJ[4]{}, savedA[4]{};
    GLint previousTexture = 0;
    glGetUniformfv(program, modelLoc, savedModel);
    glGetUniformfv(program, foliageLoc, savedF);
    glGetUniformfv(program, jungleLoc, savedJ);
    glGetUniformfv(program, acaciaLoc, savedA);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
    glUniform4f(foliageLoc, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(jungleLoc, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(acaciaLoc, -1.0f, -1.0f, -1.0f, -1.0f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, g_heldTrident.texture);
    glBindVertexArray(g_heldTrident.vao);
    glVertexAttrib1f(4, 1.0f);
    glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
    glUniformMatrix4fv(modelLoc, 1, GL_FALSE, model.value.data());
    glDrawArrays(GL_TRIANGLES, 0, g_heldTrident.count);
    glBindVertexArray(0);
    glUniformMatrix4fv(modelLoc, 1, GL_FALSE, savedModel);
    glUniform4fv(foliageLoc, 1, savedF);
    glUniform4fv(jungleLoc, 1, savedJ);
    glUniform4fv(acaciaLoc, 1, savedA);
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
}

void DroppedItems::drawHeld(GLuint program, const Mat4& projection, const Mat4& view,
                            GLuint blockAtlas, GLuint uiAtlas, const ItemStack& stack,
                            const Mat4& armModel, int bowFrame, bool framed) const {
    DroppedItem item;
    item.type = stack.type;
    item.count = stack.count;
    item.craftItem = stack.craftItem;
    item.tool = stack.tool;
    item.armor = stack.armor;
    if (item.count <= 0 || (item.type == Block::Air && item.craftItem == CraftItem::None &&
                            item.tool == ToolType::None && item.armor == ArmorType::None)) {
        return;
    }
    enum class Display { Cube, Generated, Handheld, Bow };
    Display display = Display::Cube;
    GLuint vao = 0;
    GLsizei vertexCount = 0;
    GLuint texture = 0;
    if (const VoxelModel* voxel = voxelModelFor(item)) {
        // A slab of small cubes cut from the icon (tools, armor, items, signs).
        vao = voxel->vao;
        vertexCount = voxel->count;
        texture = voxel->texture != 0 ? voxel->texture : uiAtlas;
        display = Display::Generated;
    } else if (item.tool != ToolType::None) {
        const std::size_t index = static_cast<std::size_t>(item.tool);
        vao = index < toolVaos.size() ? toolVaos[index] : 0;
        vertexCount = toolVertexCount;
        texture = uiAtlas;
        display = Display::Generated;
    } else if (item.armor != ArmorType::None) {
        const std::size_t index = static_cast<std::size_t>(item.armor);
        vao = index < armorVaos.size() ? armorVaos[index] : 0;
        vertexCount = armorVertexCount;
        texture = uiAtlas;
        display = Display::Generated;
    } else if (item.craftItem != CraftItem::None) {
        const std::size_t index = static_cast<std::size_t>(item.craftItem);
        vao = index < craftVaos.size() ? craftVaos[index] : 0;
        vertexCount = craftVertexCount;
        texture = uiAtlas;
        display = Display::Generated;
    } else {
        const std::size_t index = static_cast<std::size_t>(item.type);
        vao = index < vaos.size() ? vaos[index] : 0;
        vertexCount = index < blockVertexCounts.size() ? blockVertexCounts[index] : 0;
        texture = blockAtlas;
        display = item.type == Block::Torch ? Display::Generated : Display::Cube;
    }
    if (item.tool != ToolType::None && item.tool != ToolType::Shears)
        display = Display::Handheld;
    if (item.craftItem == CraftItem::Bow) {
        display = Display::Bow;
        if (bowFrame >= 1 && bowFrame <= 3) { // BOW_PULLING: the drawing picture
            const VoxelModel& pulling = bowPullingVoxels[static_cast<std::size_t>(bowFrame - 1)];
            if (pulling.vao != 0) {
                vao = pulling.vao;
                vertexCount = pulling.count;
                texture = pulling.texture != 0 ? pulling.texture : uiAtlas;
            }
        }
    }
    if (item.craftItem == CraftItem::Trident && buildHeldTrident()) { // REDSTONE_TRIDENT_3P
    constexpr float TridentTwist = 60.000f, TridentTilt = 0.000f, TridentGrip = 10.000f, TridentScale = 1.000f; // REDSTONE_TRIDENT_3P_POSE
        Mat4 tridentScale = Mat4::identity();
        tridentScale.value[0] = TridentScale;
        tridentScale.value[5] = TridentScale;
        tridentScale.value[10] = TridentScale;
        Mat4 tridentToArm{};
        tridentToArm.value = {-1.0f,          0.0f,           0.0f,         0.0f,
                              0.0f,           0.0f,           1.0f,         0.0f,
                              0.0f,           1.0f,           0.0f,         0.0f,
                              -1.0f / 16.0f, -10.0f / 16.0f,  2.0f / 16.0f, 1.0f};
        const Mat4 tridentModel =
            armModel * tridentToArm * rotationXMatrix(TridentTilt + (bowFrame == 9 ? 180.0f : 0.0f)) /* REDSTONE_TRIDENT_CHARGE */ *
            Mat4::translationYaw(Vec3{0.0f, 0.0f, 0.0f}, TridentTwist) * tridentScale *
            translationMatrix(Vec3{0.0f, TridentGrip / 16.0f, 0.0f});
        glUseProgram(program);
        const GLint foliageLoc = glGetUniformLocation(program, "foliageUvBounds");
        const GLint jungleLoc = glGetUniformLocation(program, "jungleFoliageUvBounds");
        const GLint acaciaLoc = glGetUniformLocation(program, "acaciaFoliageUvBounds");
        GLfloat savedF[4]{}, savedJ[4]{}, savedA[4]{};
        glGetUniformfv(program, foliageLoc, savedF);
        glGetUniformfv(program, jungleLoc, savedJ);
        glGetUniformfv(program, acaciaLoc, savedA);
        glUniform4f(foliageLoc, -1.0f, -1.0f, -1.0f, -1.0f);
        glUniform4f(jungleLoc, -1.0f, -1.0f, -1.0f, -1.0f);
        glUniform4f(acaciaLoc, -1.0f, -1.0f, -1.0f, -1.0f);
        glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                           projection.value.data());
        glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
        glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
        glVertexAttrib1f(4, 1.0f);
        glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
        glActiveTexture(GL_TEXTURE0);
        glBindTexture(GL_TEXTURE_2D, g_heldTrident.texture);
        glBindVertexArray(g_heldTrident.vao);
        glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                           tridentModel.value.data());
        glDrawArrays(GL_TRIANGLES, 0, g_heldTrident.count);
        glBindVertexArray(0);
        glUniform4fv(foliageLoc, 1, savedF);
        glUniform4fv(jungleLoc, 1, savedJ);
        glUniform4fv(acaciaLoc, 1, savedA);
        return;
    }
    if (item.craftItem == CraftItem::Shield)
        return; // the shield has its own model; not drawn yet
    if (vao == 0 || vertexCount <= 0)
        return;

    // thirdperson_righthand display transforms: translation in 1/16 blocks, rotation in degrees.
    Vec3 translation{0.0f, 3.0f, 1.0f}; // item/generated
    Vec3 rotation{0.0f, 0.0f, 0.0f};
    float displayScale = 0.55f;
    switch (display) {
    case Display::Cube: // block/block
        translation = Vec3{0.0f, 2.5f, 0.0f};
        rotation = Vec3{75.0f, 45.0f, 0.0f};
        displayScale = 0.375f;
        break;
    case Display::Handheld: // item/handheld (tools, swords)
        translation = Vec3{0.0f, 4.0f, 0.5f};
        rotation = Vec3{0.0f, -90.0f, 55.0f};
        displayScale = 0.85f;
        break;
    case Display::Bow: // item/bow
        translation = Vec3{-1.0f, -2.0f, 2.5f};
        rotation = Vec3{-80.0f, 260.0f, -40.0f};
        displayScale = 0.9f;
        break;
    case Display::Generated:
        break;
    }
    Mat4 scaling = Mat4::identity();
    scaling.value[0] = displayScale;
    scaling.value[5] = displayScale;
    scaling.value[10] = displayScale;
    // Minecraft applies translation, then the rotation X * Y * Z, then the scale.
    const Mat4 displayTransform =
        translationMatrix(translation * (1.0f / 16.0f)) * rotationXMatrix(rotation.x) *
        Mat4::translationYaw(Vec3{0.0f, 0.0f, 0.0f}, rotation.y) * rotationZMatrix(rotation.z) *
        scaling;
    // ItemInHandLayer (rotate X -90, rotate Y 180, translate 1/16, 2/16, -10/16 in model space)
    // written in this engine's axes: item x -> -x, item y (icon top) -> +z (forward), item z
    // (icon front) -> +y (up); the hand is 1 px in, 10 px down the arm, 2 px forward.
    Mat4 itemToArm{};
    itemToArm.value = {-1.0f,         0.0f,          0.0f,         0.0f,
                       0.0f,          0.0f,          1.0f,         0.0f,
                       0.0f,          1.0f,          0.0f,         0.0f,
                       -1.0f / 16.0f, -10.0f / 16.0f, 2.0f / 16.0f, 1.0f};
    const Mat4 model = framed ? armModel : armModel * itemToArm * displayTransform;

    glUseProgram(program);
    const GLint foliageLocation = glGetUniformLocation(program, "foliageUvBounds");
    const GLint jungleLocation = glGetUniformLocation(program, "jungleFoliageUvBounds");
    const GLint acaciaLocation = glGetUniformLocation(program, "acaciaFoliageUvBounds");
    GLfloat savedFoliage[4]{};
    GLfloat savedJungle[4]{};
    GLfloat savedAcacia[4]{};
    glGetUniformfv(program, foliageLocation, savedFoliage);
    glGetUniformfv(program, jungleLocation, savedJungle);
    glGetUniformfv(program, acaciaLocation, savedAcacia);
    glUniform4f(foliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(jungleLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(acaciaLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
    glVertexAttrib1f(4, 1.0f);
    glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    glBindVertexArray(vao);
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, model.value.data());
    glDrawArrays(GL_TRIANGLES, 0, vertexCount);
    glBindVertexArray(0);
    glUniform4fv(foliageLocation, 1, savedFoliage);
    glUniform4fv(jungleLocation, 1, savedJungle);
    glUniform4fv(acaciaLocation, 1, savedAcacia);
}

void DroppedItems::drawInventoryModel(Block type, float centerX, float centerY, float pixelSize,
                                      int viewportWidth, int viewportHeight, GLuint program,
                                      GLuint atlas) const {
    const std::size_t blockIndex = static_cast<std::size_t>(type);
    if (blockIndex >= vaos.size() || vaos[blockIndex] == 0 || pixelSize <= 0.0f ||
        viewportWidth <= 0 || viewportHeight <= 0) {
        return;
    }

    GLint previousProgram = 0;
    GLint previousVao = 0;
    GLint previousActiveTexture = 0;
    GLint previousTexture = 0;
    GLboolean previousDepth = glIsEnabled(GL_DEPTH_TEST);
    GLboolean previousBlend = glIsEnabled(GL_BLEND);
    GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
    GLboolean previousDepthMask = GL_TRUE;
    glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
    glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
    glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
    glGetBooleanv(GL_DEPTH_WRITEMASK, &previousDepthMask);
    glActiveTexture(GL_TEXTURE0);
    glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);

    glDisable(GL_DEPTH_TEST);
    glDepthMask(GL_FALSE);
    glDisable(GL_BLEND);
    glDisable(GL_CULL_FACE);
    glUseProgram(program);
    const Mat4 identity = Mat4::identity();
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       identity.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, identity.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, identity.value.data());
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, atlas);

    const float angleY = 0.68f;
    const float angleX = -0.48f;
    const float cy = std::cos(angleY);
    const float sy = std::sin(angleY);
    const float cx = std::cos(angleX);
    const float sx = std::sin(angleX);
    const float scaleX = 2.0f * pixelSize / static_cast<float>(viewportWidth);
    const float scaleY = 2.0f * pixelSize / static_cast<float>(viewportHeight);
    const float scaleZ = std::min(scaleX, scaleY) * 0.72f;
    const float ndcX = centerX / static_cast<float>(viewportWidth) * 2.0f - 1.0f;
    const float ndcY = 1.0f - centerY / static_cast<float>(viewportHeight) * 2.0f;
    Mat4 model{};
    model.value = {cy * scaleX,
                   0.0f,
                   -sy * scaleX,
                   0.0f,
                   sy * sx * scaleY,
                   cx * scaleY,
                   cy * sx * scaleY,
                   0.0f,
                   sy * cx * scaleZ,
                   -sx * scaleZ,
                   cy * cx * scaleZ,
                   0.0f,
                   ndcX,
                   ndcY,
                   -0.2f,
                   1.0f};
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, model.value.data());
    glBindVertexArray(vaos[blockIndex]);
    glDrawArrays(GL_TRIANGLES, 0, blockVertexCounts[blockIndex]);

    glBindVertexArray(static_cast<GLuint>(previousVao));
    glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
    glActiveTexture(static_cast<GLenum>(previousActiveTexture));
    glUseProgram(static_cast<GLuint>(previousProgram));
    glDepthMask(previousDepthMask);
    if (previousDepth == GL_TRUE)
        glEnable(GL_DEPTH_TEST);
    if (previousDepth == GL_FALSE)
        glDisable(GL_DEPTH_TEST);
    if (previousBlend == GL_TRUE)
        glEnable(GL_BLEND);
    if (previousBlend == GL_FALSE)
        glDisable(GL_BLEND);
    if (previousCull == GL_TRUE)
        glEnable(GL_CULL_FACE);
    if (previousCull == GL_FALSE)
        glDisable(GL_CULL_FACE);
}

bool saveDroppedItems(const std::filesystem::path& worldDirectory,
                      const std::vector<DroppedItem>& items, std::string& error) {
    if (items.size() > MaximumSavedItems) {
        error = "Too many dropped items to save";
        return false;
    }
    std::vector<std::uint8_t> bytes(Magic.begin(), Magic.end());
    append32(bytes, Version);
    append32(bytes, static_cast<std::uint32_t>(items.size()));
    for (const DroppedItem& item : items) {
        if (!validItem(item)) {
            error = "Invalid dropped item state";
            return false;
        }
        append16(bytes, static_cast<std::uint16_t>(item.type));
        append16(bytes, static_cast<std::uint16_t>(item.craftItem));
        bytes.push_back(static_cast<std::uint8_t>(item.tool));
        bytes.push_back(static_cast<std::uint8_t>(item.armor));
        append32(bytes, static_cast<std::uint32_t>(item.count));
        append32(bytes, static_cast<std::uint32_t>(item.durability));
        bytes.push_back(item.unbreakingLevel);
        bytes.push_back(item.mending ? 1U : 0U);
        bytes.push_back(item.efficiencyLevel);
        appendFloat(bytes, item.position.x);
        appendFloat(bytes, item.position.y);
        appendFloat(bytes, item.position.z);
        appendFloat(bytes, item.velocity.x);
        appendFloat(bytes, item.velocity.y);
        appendFloat(bytes, item.velocity.z);
        appendFloat(bytes, item.age);
        bytes.push_back(item.grounded ? 1U : 0U);
        bytes.push_back(item.netherDimension ? 1U : 0U);
        bytes.insert(bytes.end(), item.extraEnchantments.begin(), item.extraEnchantments.end());
        bytes.insert(bytes.end(), SavedEnchantmentSlots - item.extraEnchantments.size(), 0); /* REDSTONE_TRIDENT_RIPTIDE */
    }

    std::error_code ec;
    std::filesystem::create_directories(worldDirectory, ec);
    if (ec) {
        error = "Could not create dropped-item directory: " + ec.message();
        return false;
    }
    const auto path = worldDirectory / "dropped_items.dat";
    const auto temporary = std::filesystem::path(path.string() + ".tmp");
    {
        std::ofstream output(temporary, std::ios::binary | std::ios::trunc);
        if (!output) {
            error = "Could not open temporary dropped-item save";
            return false;
        }
        output.write(reinterpret_cast<const char*>(bytes.data()),
                     static_cast<std::streamsize>(bytes.size()));
        output.flush();
        if (!output) {
            error = "Could not write complete dropped-item save";
            output.close();
            std::filesystem::remove(temporary, ec);
            return false;
        }
    }
    std::filesystem::rename(temporary, path, ec);
    if (ec) {
        error = "Could not replace dropped-item save: " + ec.message();
        std::error_code ignored;
        std::filesystem::remove(temporary, ignored);
        return false;
    }
    return true;
}

bool loadDroppedItems(const std::filesystem::path& worldDirectory, std::vector<DroppedItem>& items,
                      std::string& error) {
    const auto path = worldDirectory / "dropped_items.dat";
    std::error_code ec;
    if (!std::filesystem::exists(path, ec)) {
        if (ec) {
            error = "Could not inspect dropped-item save: " + ec.message();
            return false;
        }
        items.clear();
        return true;
    }
    const std::uintmax_t fileSize = std::filesystem::file_size(path, ec);
    if (ec || fileSize < 16U || fileSize > 16U + MaximumSavedItems * 53U) {
        error = ec ? "Could not inspect dropped-item save: " + ec.message()
                   : "Invalid dropped-item save length";
        return false;
    }
    std::ifstream input(path, std::ios::binary);
    if (!input) {
        error = "Could not open dropped-item save";
        return false;
    }
    std::vector<std::uint8_t> bytes((std::istreambuf_iterator<char>(input)), {});
    if (bytes.size() != fileSize || !std::equal(Magic.begin(), Magic.end(), bytes.begin())) {
        error = "Invalid dropped-item save header or length";
        return false;
    }
    std::size_t offset = Magic.size();
    std::uint32_t version = 0;
    std::uint32_t count = 0;
    if (!read32(bytes, offset, version) || !read32(bytes, offset, count) ||
        (version != 1U && version != 2U && version != 3U && version != PreviousVersion &&
         version != DimensionVersion && version != LegacyEnchantVersion && version != PreviousEnchantVersion && version != ByteItemVersion && version != Version) /* REDSTONE_TRIDENT_ENCHANTS */ ||
        count > MaximumSavedItems ||
        bytes.size() != 16U + static_cast<std::size_t>(count) * (version == 1U                ? 34U
                                                                 : version == 2U              ? 35U
                                                                 : version == 3U              ? 44U
                                                                 : version == PreviousVersion ? 45U
                                                                 : version == DimensionVersion
                                                                     ? 46U
                                                                     : version == LegacyEnchantVersion
                                                                           ? (bytes.size() == 16U + static_cast<std::size_t>(count) * 57U ? 57U : 53U)
                                                                           : version == PreviousEnchantVersion ? 46U + 13U
                                                                           : version == ByteItemVersion ? 46U + static_cast<unsigned>(SavedEnchantmentSlots)
                                                                           : 47U + static_cast<unsigned>(SavedEnchantmentSlots))) /* REDSTONE_TRIDENT_RIPTIDE */ { /* REDSTONE_TRIDENT_ENCHANTS */
        error = "Unsupported dropped-item save version or count";
        return false;
    }
    std::vector<DroppedItem> loaded;
    loaded.reserve(count);
    for (std::uint32_t i = 0; i < count; ++i) {
        DroppedItem item;
        if (version >= 4U) {
            std::uint16_t block = 0;
            if (!read16(bytes, offset, block)) {
                error = "Truncated dropped-item block type";
                return false;
            }
            item.type = static_cast<Block>(block);
        } else {
            if (offset >= bytes.size())
                break;
            item.type = static_cast<Block>(bytes[offset++]);
        }
        if (version >= 2U) {
            if (offset >= bytes.size()) {
                error = "Truncated dropped-item craft type";
                return false;
            }
            if (version >= Version) {
                std::uint16_t id = 0;
                if (!read16(bytes, offset, id)) {
                    error = "Truncated dropped-item craft type";
                    return false;
                }
                item.craftItem = static_cast<CraftItem>(id);
            } else {
                item.craftItem = static_cast<CraftItem>(bytes[offset++]);
            }
        }
        std::uint32_t itemCount = 0;
        if (version >= 3U) {
            std::uint32_t durability = 0;
            if (offset + 2U > bytes.size()) {
                error = "Truncated dropped-item equipment type";
                return false;
            }
            item.tool = static_cast<ToolType>(bytes[offset++]);
            item.armor = static_cast<ArmorType>(bytes[offset++]);
            // Version 3 writes count before the equipment state.  Keep the read
            // order identical so block, craft-item and equipment drops round-trip.
            if (!read32(bytes, offset, itemCount) || !read32(bytes, offset, durability) ||
                offset + 3U > bytes.size()) {
                error = "Truncated dropped-item equipment state";
                return false;
            }
            item.durability = static_cast<int>(durability);
            item.unbreakingLevel = bytes[offset++];
            const std::uint8_t mending = bytes[offset++];
            item.efficiencyLevel = bytes[offset++];
            if (mending > 1U) {
                error = "Invalid dropped-item enchantment state";
                return false;
            }
            item.mending = mending != 0;
        }
        if ((version < 3U && !read32(bytes, offset, itemCount)) ||
            !readFloat(bytes, offset, item.position.x) ||
            !readFloat(bytes, offset, item.position.y) ||
            !readFloat(bytes, offset, item.position.z) ||
            !readFloat(bytes, offset, item.velocity.x) ||
            !readFloat(bytes, offset, item.velocity.y) ||
            !readFloat(bytes, offset, item.velocity.z) || !readFloat(bytes, offset, item.age) ||
            offset >= bytes.size()) {
            error = "Truncated dropped-item record";
            return false;
        }
        item.count = static_cast<int>(itemCount);
        const std::uint8_t grounded = bytes[offset++];
        if (grounded > 1U) {
            error = "Invalid dropped-item grounded flag";
            return false;
        }
        item.grounded = grounded != 0;
        if (version >= DimensionVersion) {
            if (offset >= bytes.size() || bytes[offset] > 1U) {
                error = "Invalid dropped-item dimension flag";
                return false;
            }
            item.netherDimension = bytes[offset++] != 0;
        }
        if (version >= LegacyEnchantVersion) { // REDSTONE_TRIDENT_ENCHANTS
            const std::size_t savedEnchantments =
                version >= ByteItemVersion ? SavedEnchantmentSlots
                                   : version == PreviousEnchantVersion ? 13U
                                   : (bytes.size() == 16U + static_cast<std::size_t>(count) * 57U ? 11U : 7U);
            if (offset + savedEnchantments > bytes.size()) {
                error = "Truncated dropped-item enchantments";
                return false;
            }
            for (std::size_t slot = 0; slot < savedEnchantments; ++slot) {
                const std::uint8_t level = bytes[offset++];
                if (slot < item.extraEnchantments.size())
                    item.extraEnchantments[slot] = level;
            }
        }
        if (!validItem(item)) {
            error = "Invalid dropped-item type, count, or numeric state";
            return false;
        }
        loaded.push_back(item);
    }
    items = std::move(loaded);
    return true;
}

// HOPPER_TRANSFER
bool DroppedItems::takeOneWith(Vec3 boxMin, Vec3 boxMax,
                               const std::function<bool(const ItemStack&)>& handler) {
    for (std::size_t index = 0; index < dropped.size(); ++index) {
        DroppedItem& item = dropped[index];
        if (item.projectile || item.count <= 0)
            continue;
        if (item.position.x < boxMin.x || item.position.x > boxMax.x ||
            item.position.y < boxMin.y || item.position.y > boxMax.y ||
            item.position.z < boxMin.z || item.position.z > boxMax.z)
            continue;
        ItemStack one;
        one.type = item.type;
        one.count = 1;
        one.tool = item.tool;
        one.craftItem = item.craftItem;
        one.armor = item.armor;
        one.durability = item.durability;
        one.unbreakingLevel = item.unbreakingLevel;
        one.mending = item.mending;
        one.efficiencyLevel = item.efficiencyLevel;
        one.extraEnchantments = item.extraEnchantments;
        if (!handler(one))
            continue;
        if (--item.count <= 0)
            dropped.erase(dropped.begin() + static_cast<std::ptrdiff_t>(index));
        return true;
    }
    return false;
}

int collectDroppedItem(Inventory& inventory, DroppedItem& item) {
    if (!validItem(item))
        return 0;
    int remainder = 0;
    if (item.tool != ToolType::None || item.armor != ArmorType::None ||
        item.craftItem == CraftItem::EnchantedBook ||
        (item.craftItem == CraftItem::Bow && item.durability > 0) ||
        (item.craftItem == CraftItem::FilledMap && item.durability > 0)) { // BOW_PICKUP_DURABILITY
        const ItemStack equipment{item.type,
                                  item.count,
                                  item.tool,
                                  item.durability,
                                  item.craftItem,
                                  item.armor,
                                  item.unbreakingLevel,
                                  item.mending,
                                  item.efficiencyLevel,
                                  item.extraEnchantments};
        bool inserted = false;
        for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
            if (!inventory.slot(slot).empty())
                continue;
            inserted = inventory.setSlot(slot, equipment);
            if (inserted)
                break;
        }
        remainder = inserted ? 0 : item.count;
    } else {
        remainder = item.craftItem == CraftItem::None ? inventory.add(item.type, item.count)
                                                      : inventory.add(item.craftItem, item.count);
    }
    const int inserted = item.count - remainder;
    item.count = remainder;
    if (item.count == 0) {
        item.type = Block::Air;
        item.craftItem = CraftItem::None;
        item.tool = ToolType::None;
        item.armor = ArmorType::None;
        item.durability = 0;
        item.unbreakingLevel = 0;
        item.mending = false;
        item.efficiencyLevel = 0;
        item.extraEnchantments = {};
    }
    return inserted;
}

// EATING_PARTICLES: ui atlas tile of an item for other files (-1 when it has none).
int craftItemUiTile(CraftItem item) {
    return craftItemTile(item);
}

// PROJECTILE_IMPACT: where thrown snowballs ended since the last call.
std::vector<DroppedItems::ProjectileImpact> DroppedItems::takeProjectileImpacts() {
    std::vector<ProjectileImpact> impacts;
    impacts.swap(projectileImpacts);
    return impacts;
}
