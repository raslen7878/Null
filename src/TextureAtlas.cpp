#include "Inventory.hpp" // BANNER_PATTERN_ITEMS
#include "TextureAtlas.hpp"
#include "BoatTypes.hpp"
#include "Chunk.hpp"
#include "CompassIcon.hpp" // COMPASS
#include "FenceIcons.hpp"  // WOOD_FENCE_ITEMS
#include "MapSystem.hpp"   // MAPS
#include "SignIcons.hpp"   // WOOD_SIGN_ITEMS
#include "TextureAtlasLayout.hpp"

#include <png.h>

#include <algorithm>
#include <array>
#include <filesystem>
#include <iostream>
#include <iterator>
#include <string>
#include <utility>
#include <vector>

static_assert(static_cast<int>(UiTextureTile::FlowerPot) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Flower pot item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::OakDoor) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Oak door item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::BlackWool) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Dyed wool item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::PoplarDoor) // WOOD_DOORS
                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Wood door item texture tiles exceed the UI atlas");
static_assert(static_cast<int>(TextureTile::PoplarTrapdoor) // WOOD_DOORS
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Wood door block textures exceed the block atlas");
static_assert(static_cast<int>(TextureTile::OxidizedCopperTrapdoor) // METAL_DOORS
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Metal door block textures exceed the block atlas");
static_assert(static_cast<int>(TextureTile::HeavyWeightedPressurePlateTexture) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Redstone component textures exceed the block atlas");
static_assert(static_cast<int>(UiTextureTile::RedstoneTorchItem) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Redstone component item textures exceed the UI atlas");
static_assert(static_cast<int>(TextureTile::DeepslateRedstoneOre) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Underground block textures exceed the block atlas");
static_assert(static_cast<int>(TextureTile::MelonTop) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Melon textures exceed the block atlas");
static_assert(static_cast<int>(TextureTile::MelonSide) == 341 &&
                  static_cast<int>(TextureTile::MelonTop) == 342,
              "Melon tile indices must match generate_atlas.py");
static_assert(static_cast<int>(TextureTile::CandleTexture) == 701 &&
                  static_cast<int>(TextureTile::BlackCandleLitTexture) == 734 &&
                  static_cast<int>(TextureTile::ShortDryGrassTexture) == 736 &&
                  static_cast<int>(TextureTile::ShortDryGrassTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Candle tile indices must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::OxidizedCopperLanternTexture) == 745 &&
                  static_cast<int>(TextureTile::WaxedCutCopperTexture) == 746 &&
                  static_cast<int>(TextureTile::WaxedCutCopperStairsTexture) == 747 &&
                  static_cast<int>(TextureTile::WaxedCutCopperStairsTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Copper lantern and waxed cut copper tiles must match generate_atlas.py");
static_assert(static_cast<int>(TextureTile::WhiteStainedGlassPaneTexture) == 748 &&
                  static_cast<int>(TextureTile::YellowStainedGlassPaneTexture) == 749 &&
                  static_cast<int>(TextureTile::YellowStainedGlassPaneTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Stained glass pane tiles must match generate_atlas.py and fit the atlas");
static_assert(static_cast<int>(TextureTile::NetherWartStage0Texture) == 750 &&
                  static_cast<int>(TextureTile::NetherWartStage1Texture) == 751 &&
                  static_cast<int>(TextureTile::NetherWartStage2Texture) == 752 &&
                  static_cast<int>(TextureTile::NetherWartStage2Texture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Nether wart stage tiles must match generate_atlas.py and fit the atlas");
static_assert(
    static_cast<int>(TextureTile::StoneBricks) == 369 &&
        static_cast<int>(TextureTile::ChiseledStoneBricks) == 370 &&
        static_cast<int>(TextureTile::CopperGrateTexture) == 371 &&
        static_cast<int>(TextureTile::OxidizedCopperGrateTexture) == 374 &&
        static_cast<int>(TextureTile::ChiseledSandstoneTexture) == 375 &&
        static_cast<int>(TextureTile::CutSandstoneTexture) == 376 &&
        static_cast<int>(TextureTile::RedSandstoneTexture) == 377 &&
        static_cast<int>(TextureTile::CutRedSandstoneTexture) == 381 &&
        static_cast<int>(TextureTile::CobbledDeepslateTexture) == 382 &&
        static_cast<int>(TextureTile::CrackedDeepslateTilesTexture) == 388 &&
        static_cast<int>(TextureTile::PolishedGraniteTexture) == 389 &&
        static_cast<int>(TextureTile::PolishedAndesiteTexture) == 390 &&
        static_cast<int>(TextureTile::PolishedDioriteTexture) == 391 &&
        static_cast<int>(TextureTile::ChiseledTuffTexture) == 392 &&
        static_cast<int>(TextureTile::ChiseledTuffBricksTexture) == 395 &&
        static_cast<int>(TextureTile::BlueIceTexture) == 396 &&
        static_cast<int>(TextureTile::RawCopperBlockTexture) == 399 &&
        static_cast<int>(TextureTile::TorchTexture) == 402 &&
        static_cast<int>(TextureTile::MagentaTerracottaTexture) == 403 &&
        static_cast<int>(TextureTile::BlackTerracottaTexture) == 412 &&
        static_cast<int>(TextureTile::WhiteGlazedTerracottaTexture) == 413 &&
        static_cast<int>(TextureTile::BlackGlazedTerracottaTexture) == 428 &&
        static_cast<int>(TextureTile::BlackGlazedTerracottaTexture) <
            TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
    "Stonecutter result tile indices must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(UiTextureTile::OxidizedCopperDoor) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Metal door item textures exceed the UI atlas");
static_assert(static_cast<int>(UiTextureTile::BrewingStand) // BREWING_STAND
                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Brewing stand item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::Hopper) // HOPPER_BLOCK
                  < TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Hopper item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::EmptyGlassBottle) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Glass bottle item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::NetherWart) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Nether wart item texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::AwkwardPotion) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Potion item texture tiles exceed the UI atlas");
static_assert(static_cast<int>(UiTextureTile::SugarCane) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Sugar item texture tiles exceed the UI atlas");
static_assert(static_cast<int>(UiTextureTile::SpeedPotion) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Speed potion texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::GoldNugget) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Gold nugget texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::CopperNugget) == 254 &&
                  static_cast<int>(UiTextureTile::IronNugget) == 255 &&
                  static_cast<int>(UiTextureTile::Book) == 256 &&
                  static_cast<int>(UiTextureTile::Book) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Nugget and book texture tiles must fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::GlisteringMelonSlice) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Glistering melon texture tile exceeds the UI atlas");
static_assert(static_cast<int>(UiTextureTile::HealingPotion) == 168 &&
                  static_cast<int>(UiTextureTile::HealingPotion) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Healing potion tile must match generate_atlas.py and fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::MagmaCream) == 169 &&
                  static_cast<int>(UiTextureTile::MagmaCream) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Magma cream tile must match generate_atlas.py and fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::FireResistancePotion) == 170 &&
                  static_cast<int>(UiTextureTile::FireResistancePotion) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Fire resistance potion tile must match generate_atlas.py and fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::GoldenCarrot) == 173 &&
                  static_cast<int>(UiTextureTile::GoldenCarrot) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Golden carrot tile must fit the UI atlas (raise UiRows before adding more tiles)");
static_assert(static_cast<int>(UiTextureTile::PoisonousPotato) == 224 &&
                  static_cast<int>(UiTextureTile::PoisonousPotato) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Food item tiles must fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::NightVisionPotion) == 176 &&
                  static_cast<int>(UiTextureTile::RegenerationPotion) == 177 &&
                  static_cast<int>(UiTextureTile::RegenerationPotion) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Potion tiles must fit the UI atlas (raise UiRows before adding more tiles)");
static_assert(static_cast<int>(UiTextureTile::WaterBreathingPotion) == 178 &&
                  static_cast<int>(UiTextureTile::JumpBoostPotion) == 179 &&
                  static_cast<int>(UiTextureTile::JumpBoostPotion) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Water breathing / leaping tiles must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::MilkBucket) == 206 &&
                  static_cast<int>(UiTextureTile::MilkBucket) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Milk bucket tile must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::HorseArmorLeather) == 207 &&
                  static_cast<int>(UiTextureTile::HorseArmorNetherite) == 212 &&
                  static_cast<int>(UiTextureTile::HorseArmorNetherite) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Horse armor item tiles must match generate_atlas.py and fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::String) == 215 &&
                  static_cast<int>(UiTextureTile::SpiderEye) == 216 &&
                  static_cast<int>(UiTextureTile::SpiderEye) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "String / spider eye tiles must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::FermentedSpiderEye) == 217 &&
                  static_cast<int>(UiTextureTile::WeaknessPotion) == 220 &&
                  static_cast<int>(UiTextureTile::WeaknessPotion) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Fermented spider eye tiles must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::GoldenApple) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Golden apple tile must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::GlowstoneDust) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Glowstone dust tile must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::InvisibilityPotion) == 221 &&
                  static_cast<int>(UiTextureTile::InvisibilityPotion) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Invisibility potion tile must fit the UI atlas (raise UiRows first)");
static_assert(static_cast<int>(UiTextureTile::MelonSlice) == 165 &&
                  static_cast<int>(UiTextureTile::GoldNugget) == 166 &&
                  static_cast<int>(UiTextureTile::GlisteringMelonSlice) == 167,
              "Reward item texture tiles must match generate_atlas.py");

static_assert(static_cast<int>(TextureTile::AcaciaPlanks) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Fence planks block textures exceed the block atlas"); // WOOD_FENCES

static_assert(static_cast<int>(UiTextureTile::PoplarFenceGate) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Fence icons exceed the UI atlas"); // WOOD_FENCE_ITEMS

static_assert(static_cast<int>(UiTextureTile::PoplarSign) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Sign icons exceed the UI atlas"); // WOOD_SIGN_ITEMS

static_assert(static_cast<int>(UiTextureTile::TurtleScute) <
                  TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Turtle scute icon exceeds the UI atlas (raise UiRows)"); // TURTLE_SCUTE

static_assert(static_cast<int>(UiTextureTile::DiamondSpear) == 302 &&
                  static_cast<int>(UiTextureTile::DiamondSpear) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Spear icons must be tiles 297..302 and fit the UI atlas"); // SPEARS
static_assert(static_cast<int>(UiTextureTile::PrismarineShard) == 304 &&
                  static_cast<int>(UiTextureTile::PrismarineCrystals) == 305 &&
                  static_cast<int>(UiTextureTile::PrismarineCrystals) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Prismarine item icons must match generate_atlas.py and fit the UI atlas");
static_assert(static_cast<int>(UiTextureTile::Quartz) == 306 &&
                  static_cast<int>(UiTextureTile::Comparator) == 307 &&
                  static_cast<int>(UiTextureTile::EnchantedBook) == 308 &&
                  static_cast<int>(UiTextureTile::EnchantedBook) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Comparator and quartz UI tiles must match generate_atlas.py and fit the atlas");
static_assert(static_cast<int>(TextureTile::QuartzBottom) == 647 &&
                  static_cast<int>(TextureTile::QuartzSide) == 648 &&
                  static_cast<int>(TextureTile::QuartzTop) == 649 &&
                  static_cast<int>(TextureTile::QuartzTop) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Quartz block texture tiles must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::EnchantingTableTop) == 652 &&
                  static_cast<int>(TextureTile::EnchantingTableBottom) == 653 &&
                  static_cast<int>(TextureTile::EnchantingTableSide) == 654 &&
                  static_cast<int>(TextureTile::EnchantingTableSide) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Enchanting table textures must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::RailTexture) == 689 &&
                  static_cast<int>(TextureTile::ActivatorRailOnTexture) == 696 &&
                  static_cast<int>(TextureTile::ActivatorRailOnTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Rail textures must fit the block atlas");
static_assert(static_cast<int>(UiTextureTile::MinecartIcon) == 311 &&
                  static_cast<int>(UiTextureTile::MinecartIcon) <
                      TextureAtlasLayout::UiColumns * TextureAtlasLayout::UiRows,
              "Minecart icon must fit the UI atlas");

namespace {

bool copyAtlasTile(LoadedImage& atlas, const LoadedImage& source, int tileIndex, int tileSize,
                   int padding, int columns) {
    if (source.width <= 0 || source.height <= 0)
        return false;
    const int cellSize = tileSize + 2 * padding;
    const int originX = tileIndex % columns * cellSize;
    const int originY = tileIndex / columns * cellSize;
    const bool uiIcon = tileSize == TextureAtlasLayout::UiTileSize;
    const int sourceTileSize = tileSize - (uiIcon ? 2 : 0);
    if (originX + cellSize > atlas.width || originY + cellSize > atlas.height) {
        return false;
    }
    for (int y = -padding; y < tileSize + padding; ++y) {
        const int atlasY = originY + y + padding;
        const int tileY = std::clamp(y, 0, tileSize - 1);
        for (int x = -padding; x < tileSize + padding; ++x) {
            const int atlasX = originX + x + padding;
            const int tileX = std::clamp(x, 0, tileSize - 1);
            const std::size_t atlasOffset =
                (static_cast<std::size_t>(atlasY) * atlas.width + atlasX) * 4;
            if (uiIcon && (tileX == 0 || tileY == 0 || tileX == tileSize - 1 ||
                           tileY == tileSize - 1)) {
                std::fill_n(atlas.rgba.begin() + static_cast<std::ptrdiff_t>(atlasOffset), 4, 0);
                continue;
            }
            const int sourceY = (tileY - (uiIcon ? 1 : 0)) * source.height / sourceTileSize;
            const int sourceX = (tileX - (uiIcon ? 1 : 0)) * source.width / sourceTileSize;
            const std::size_t sourceOffset =
                (static_cast<std::size_t>(sourceY) * source.width + sourceX) * 4;
            std::copy_n(source.rgba.begin() + static_cast<std::ptrdiff_t>(sourceOffset), 4,
                        atlas.rgba.begin() + static_cast<std::ptrdiff_t>(atlasOffset));
        }
    }
    return true;
}

bool patchBlockAtlas(LoadedImage& atlas, const std::filesystem::path& directory) {
    constexpr int tiles[] = {static_cast<int>(TextureTile::DriedKelpTop),
                             static_cast<int>(TextureTile::DriedKelpSide),
                             static_cast<int>(TextureTile::DriedKelpBottom),
                             static_cast<int>(TextureTile::Mud),
                             static_cast<int>(TextureTile::Bricks),
                             static_cast<int>(TextureTile::FlowerPot),
                             static_cast<int>(TextureTile::OakDoorTop),
                             static_cast<int>(TextureTile::OakDoorBottom),
                             static_cast<int>(TextureTile::OakTrapdoor),
                             static_cast<int>(TextureTile::CopperBlockTexture),
                             static_cast<int>(TextureTile::ExposedCopperBlockTexture),
                             static_cast<int>(TextureTile::WeatheredCopperBlockTexture),
                             static_cast<int>(TextureTile::OxidizedCopperBlockTexture),
                             static_cast<int>(TextureTile::CutCopperBlockTexture),
                             static_cast<int>(TextureTile::ExposedCutCopperBlockTexture),
                             static_cast<int>(TextureTile::WeatheredCutCopperBlockTexture),
                             static_cast<int>(TextureTile::OxidizedCutCopperBlockTexture),
                             static_cast<int>(TextureTile::ChiseledCopperBlockTexture),
                             static_cast<int>(TextureTile::ExposedChiseledCopperBlockTexture),
                             static_cast<int>(TextureTile::WeatheredChiseledCopperBlockTexture),
                             static_cast<int>(TextureTile::OxidizedChiseledCopperBlockTexture),
                             static_cast<int>(TextureTile::StrippedOakLogSide),
                             static_cast<int>(TextureTile::StrippedOakLogTop),
                             static_cast<int>(TextureTile::StrippedJungleLogSide),
                             static_cast<int>(TextureTile::StrippedJungleLogTop),
                             static_cast<int>(TextureTile::StrippedAcaciaLogSide),
                             static_cast<int>(TextureTile::StrippedAcaciaLogTop),
                             static_cast<int>(TextureTile::StrippedSpruceLogSide),
                             static_cast<int>(TextureTile::StrippedSpruceLogTop),
                             static_cast<int>(TextureTile::StrippedBirchLogSide),
                             static_cast<int>(TextureTile::StrippedBirchLogTop),
                             static_cast<int>(TextureTile::StrippedCherryLogSide),
                             static_cast<int>(TextureTile::StrippedCherryLogTop),
                             static_cast<int>(TextureTile::StrippedDarkOakLogSide),
                             static_cast<int>(TextureTile::StrippedDarkOakLogTop),
                             static_cast<int>(TextureTile::MyceliumTop), // MUSHROOM_FIELDS
                             static_cast<int>(TextureTile::MyceliumSide),
                             static_cast<int>(TextureTile::BrewingStand), // BREWING_STAND
                             static_cast<int>(TextureTile::BrewingStandBase),
                             static_cast<int>(TextureTile::HopperOutside), // HOPPER_BLOCK
                             static_cast<int>(TextureTile::HopperInside),
                             static_cast<int>(TextureTile::HopperTop),
                             static_cast<int>(TextureTile::StonecutterTop),
                             static_cast<int>(TextureTile::StonecutterSide),
                             static_cast<int>(TextureTile::StonecutterBottom),
                             static_cast<int>(TextureTile::StonecutterSaw),
                             static_cast<int>(TextureTile::ObsidianTexture),
                             static_cast<int>(TextureTile::NetherPortalTexture),
                             static_cast<int>(TextureTile::NetherrackTexture),
                             static_cast<int>(TextureTile::ComposterSide),
                             static_cast<int>(TextureTile::ComposterTop),
                             static_cast<int>(TextureTile::ComposterBottom),
                             static_cast<int>(TextureTile::ComposterCompost),
                             static_cast<int>(TextureTile::ComposterReady),
                             static_cast<int>(TextureTile::BarrelSide),
                             static_cast<int>(TextureTile::BarrelTop),
                             static_cast<int>(TextureTile::BarrelBottom),
                             static_cast<int>(TextureTile::BarrelTopOpen),
                             static_cast<int>(TextureTile::BlackstoneSideTexture),
                             static_cast<int>(TextureTile::BlackstoneTopTexture),
                             static_cast<int>(TextureTile::CryingObsidian),
                             static_cast<int>(TextureTile::QuartzBottom),
                             static_cast<int>(TextureTile::QuartzSide),
                             static_cast<int>(TextureTile::QuartzTop),
                             static_cast<int>(TextureTile::GlassPaneTexture),
                             static_cast<int>(TextureTile::WaxedOxidizedCopperTrapdoor),
                             static_cast<int>(TextureTile::OxidizedCopperLanternTexture),
                             static_cast<int>(TextureTile::WaxedCutCopperTexture),
                             static_cast<int>(TextureTile::WaxedCutCopperStairsTexture)};
    const char* names[] = {"dried_kelp_top.png",
                           "dried_kelp_side.png",
                           "dried_kelp_bottom.png",
                           "mud.png",
                           "bricks.png",
                           "flower_pot.png",
                           "oak_door_top.png",
                           "oak_door_bottom.png",
                           "oak_trapdoor.png",
                           "copper_block.png",
                           "exposed_copper.png",
                           "weathered_copper.png",
                           "oxidized_copper.png",
                           "cut_copper.png",
                           "exposed_cut_copper.png",
                           "weathered_cut_copper.png",
                           "oxidized_cut_copper.png",
                           "chiseled_copper.png",
                           "exposed_chiseled_copper.png",
                           "weathered_chiseled_copper.png",
                           "oxidized_chiseled_copper.png",
                           "stripped_oak_log.png",
                           "stripped_oak_log_top.png",
                           "stripped_jungle_log.png",
                           "stripped_jungle_log_top.png",
                           "stripped_acacia_log.png",
                           "stripped_acacia_log_top.png",
                           "stripped_spruce_log.png",
                           "stripped_spruce_log_top.png",
                           "stripped_birch_log.png",
                           "stripped_birch_log_top.png",
                           "stripped_cherry_log.png",
                           "stripped_cherry_log_top.png",
                           "stripped_dark_oak_log.png",
                           "stripped_dark_oak_log_top.png",
                           "mycelium_top.png",
                           "mycelium_side.png",
                           "brewing_stand.png",
                           "brewing_stand_base.png",
                           "hopper_outside.png",
                           "hopper_inside.png",
                           "hopper_top.png",
                           "stonecutter_top.png",
                           "stonecutter_side.png",
                           "stonecutter_bottom.png",
                           "stonecutter_saw.png",
                           "obsidian.png",
                           "nether_portal.png",
                           "netherrack.png",

                           "composter_side.png",
                           "composter_top.png",
                           "composter_bottom.png",
                           "composter_compost.png",
                           "composter_ready.png",
                           "barrel_side.png",
                           "barrel_top.png",
                           "barrel_bottom.png",
                           "barrel_top_open.png",
                           "blackstone.png",
                           "blackstone_top.png",
                           "crying_obsidian.png",
                           "quartz_block_bottom.png",
                           "quartz_block_side.png",
                           "quartz_block_top.png",
                           "glass_pane.png",
                           "waxed_oxidized_copper_trapdoor.png",
                           "oxidized_copper_lantern.png",
                           "waxed_cut_copper_slab.png",
                           "waxed_cut_copper_stairs.png"};
    constexpr const char* storageBlockNames[] = {"diamond_block.png", "coal_block.png",
                                                 "iron_block.png",    "raw_iron_block.png",
                                                 "iron_bars.png",     "iron_chain.png"};
    constexpr const char* concreteColors[] = {
        "white",      "orange", "magenta", "light_blue", "yellow", "lime",  "pink", "gray",
        "light_gray", "cyan",   "purple",  "blue",       "brown",  "green", "red",  "black"};
    for (std::size_t index = 0; index < std::size(tiles); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / names[index];
        if (!loadPngRgba(path.string(), tile)) {
            std::cerr << "Could not add block texture '" << path << "'\n";
            return false;
        }
        if ((tiles[index] == static_cast<int>(TextureTile::StonecutterSaw) ||
             tiles[index] == static_cast<int>(TextureTile::NetherPortalTexture) ||
             tiles[index] == static_cast<int>(TextureTile::OxidizedCopperLanternTexture)) &&
            tile.width == TextureAtlasLayout::BlockTileSize &&
            tile.height > TextureAtlasLayout::BlockTileSize &&
            tile.height % TextureAtlasLayout::BlockTileSize == 0) {
            tile.rgba.resize(static_cast<std::size_t>(tile.width) *
                             TextureAtlasLayout::BlockTileSize * 4);
            tile.height = TextureAtlasLayout::BlockTileSize;
        }
        if (tile.width != TextureAtlasLayout::BlockTileSize ||
            tile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, tile, tiles[index], TextureAtlasLayout::BlockTileSize,
                           TextureAtlasLayout::BlockPadding, TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add block texture '" << path << "'\n";
            return false;
        }
    }
    // CANDLES: unlit/lit textures are adjacent in Block and TextureTile order.
    {
        constexpr const char* candleColors[] = {
            "", "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink",
            "gray", "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"};
        for (int color = 0; color < static_cast<int>(std::size(candleColors)); ++color) {
            for (int lit = 0; lit < 2; ++lit) {
                std::string filename = candleColors[color];
                if (!filename.empty()) filename += "_";
                filename += "candle";
                if (lit) filename += "_lit";
                filename += ".png";
                LoadedImage candleTile;
                const auto candlePath = directory / filename;
                const int tile = static_cast<int>(TextureTile::CandleTexture) + color * 2 + lit;
                if (!loadPngRgba(candlePath.string(), candleTile) ||
                    candleTile.width != TextureAtlasLayout::BlockTileSize ||
                    candleTile.height != TextureAtlasLayout::BlockTileSize ||
                    !copyAtlasTile(atlas, candleTile, tile, TextureAtlasLayout::BlockTileSize,
                                   TextureAtlasLayout::BlockPadding,
                                   TextureAtlasLayout::BlockColumns)) {
                    std::cerr << "Could not add block texture '" << candlePath << "'\n";
                    return false;
                }
            }
        }
    }
    // DRY_GRASS: only the short-variant texture is available; both tall halves reuse it.
    {
        LoadedImage dryGrassTile;
        const auto dryGrassPath = directory / "short_dry_grass.png";
        if (!loadPngRgba(dryGrassPath.string(), dryGrassTile) ||
            dryGrassTile.width != TextureAtlasLayout::BlockTileSize ||
            dryGrassTile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, dryGrassTile,
                           static_cast<int>(TextureTile::ShortDryGrassTexture),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add block texture '" << dryGrassPath << "'\n";
            return false;
        }
    }
    // SMITHING_TABLE: a missing texture only leaves that tile blank.
    {
        constexpr const char* smithingFiles[] = {
            "smithing_table_top.png", "smithing_table_bottom.png",
            "smithing_table_front.png", "smithing_table_side.png"
        };
        for (std::size_t index = 0; index < std::size(smithingFiles); ++index) {
            LoadedImage smithingTile;
            const std::filesystem::path smithingPath = directory / smithingFiles[index];
            if (!loadPngRgba(smithingPath.string(), smithingTile)
                || !copyAtlasTile(atlas, smithingTile,
                                  static_cast<int>(TextureTile::SmithingTableTop)
                                      + static_cast<int>(index),
                                  TextureAtlasLayout::BlockTileSize,
                                  TextureAtlasLayout::BlockPadding,
                                  TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add smithing table texture " << smithingPath << "\n";
            }
        }
    }
    // NETHER_PLANTS: Nether block textures. A missing file only leaves that tile blank.
    {
        const std::pair<TextureTile, const char*> netherTiles[] = {
            {TextureTile::SoulSoil, "soul_soil.png"},
            {TextureTile::WarpedNyliumSide, "warped_nylium_side.png"},
            {TextureTile::WarpedNylium, "warped_nylium.png"},
            {TextureTile::WarpedWartBlock, "warped_wart_block.png"},
            {TextureTile::Shroomlight, "shroomlight.png"},
            {TextureTile::CrimsonNyliumSide, "crimson_nylium_side.png"},
            {TextureTile::CrimsonNylium, "crimson_nylium.png"},
            {TextureTile::NetherWartBlock, "nether_wart_block.png"},
            {TextureTile::AncientDebrisTop, "ancient_debris_top.png"},
            {TextureTile::AncientDebrisSide, "ancient_debris_side.png"},
            {TextureTile::NetherBricks, "nether_bricks.png"},
            {TextureTile::MagmaBlock, "magma.png"},
            {TextureTile::CrimsonFungus, "crimson_fungus.png"},
            {TextureTile::WarpedFungus, "warped_fungus.png"},
            {TextureTile::CrimsonRoots, "crimson_roots.png"},
            {TextureTile::WarpedRoots, "warped_roots.png"},
            {TextureTile::NetherSprouts, "nether_sprouts.png"},
            {TextureTile::TwistingVines, "twisting_vines.png"},
            {TextureTile::TwistingVinesPlant, "twisting_vines_plant.png"},
            {TextureTile::Ladder, "ladder.png"}};
        for (const auto& [tile, file] : netherTiles) {
            std::filesystem::path path = directory / file;
            if (!std::filesystem::exists(path)) // the Nether has its own copy
                path = std::filesystem::path("nether/assets/textures/block") / file;
            LoadedImage image;
            if (!loadPngRgba(path.string(), image)) {
                std::cerr << "Could not add Nether block texture '" << file << "'\n";
                continue;
            }
            if (image.height > image.width) { // animated strip: keep the first frame
                image.height = image.width;
                image.rgba.resize(static_cast<std::size_t>(image.width) * image.width * 4);
            }
            if (!copyAtlasTile(atlas, image, static_cast<int>(tile),
                               TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns))
                std::cerr << "Nether block texture does not fit the atlas: " << file << "\n";
        }
    }
    // CARTOGRAPHY_TABLE: a missing texture only leaves that tile blank.
    {
        constexpr const char* cartographyFiles[] = {
            "cartography_table_top.png", "cartography_table_side1.png",
            "cartography_table_side2.png", "cartography_table_side3.png"};
        for (std::size_t index = 0; index < std::size(cartographyFiles); ++index) {
            LoadedImage cartographyTile;
            const std::filesystem::path cartographyPath = directory / cartographyFiles[index];
            if (!loadPngRgba(cartographyPath.string(), cartographyTile) ||
                !copyAtlasTile(atlas, cartographyTile,
                               static_cast<int>(TextureTile::CartographyTableTop) +
                                   static_cast<int>(index),
                               TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add cartography table texture '" << cartographyPath
                          << "'\n";
            }
        }
    }
    // TURTLE_EGGS: a missing texture only leaves that tile blank.
    {
        constexpr const char* eggFiles[] = {"turtle_egg.png", "turtle_egg_slightly_cracked.png",
                                            "turtle_egg_very_cracked.png"};
        for (std::size_t index = 0; index < std::size(eggFiles); ++index) {
            LoadedImage eggTile;
            const std::filesystem::path eggPath = directory / eggFiles[index];
            if (!loadPngRgba(eggPath.string(), eggTile) ||
                eggTile.width != TextureAtlasLayout::BlockTileSize ||
                eggTile.height != TextureAtlasLayout::BlockTileSize ||
                !copyAtlasTile(atlas, eggTile,
                               static_cast<int>(TextureTile::TurtleEgg) + static_cast<int>(index),
                               TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add turtle egg texture '" << eggPath << "'\n";
            }
        }
    }
    for (std::size_t index = 0; index < std::size(storageBlockNames); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / storageBlockNames[index];
        if (!loadPngRgba(path.string(), tile) || tile.width != TextureAtlasLayout::BlockTileSize ||
            tile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, tile,
                           static_cast<int>(TextureTile::DiamondBlockTexture) +
                               static_cast<int>(index),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add block texture '" << path << "'\n";
            return false;
        }
    }
    for (std::size_t color = 0; color < std::size(concreteColors); ++color) {
        const std::string colorName = concreteColors[color];
        for (int powder = 0; powder < 2; ++powder) {
            const std::string filename =
                colorName + (powder == 0 ? "_concrete.png" : "_concrete_powder.png");
            LoadedImage tile;
            const std::filesystem::path path = directory / filename;
            const int tileIndex =
                static_cast<int>(powder == 0 ? TextureTile::WhiteConcreteTexture
                                             : TextureTile::WhiteConcretePowderTexture) +
                static_cast<int>(color);
            if (!loadPngRgba(path.string(), tile) ||
                tile.width != TextureAtlasLayout::BlockTileSize ||
                tile.height != TextureAtlasLayout::BlockTileSize ||
                !copyAtlasTile(atlas, tile, tileIndex, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
                return false;
            }
        }
    }
    // WOOD_DOORS: planks of the new woods, then door top / door bottom / trapdoor per wood
    // (the order of TextureTile::SprucePlanks ...). A missing file only leaves its tile empty.
    constexpr const char* woodTileNames[] = {
        "spruce_planks.png",        "mangrove_planks.png",   "cherry_planks.png",
        "pale_oak_planks.png",      "bamboo_planks.png",     "crimson_planks.png",
        "warped_planks.png",        "poplar_planks.png",     "spruce_door_top.png",
        "spruce_door_bottom.png",   "spruce_trapdoor.png",   "birch_door_top.png",
        "birch_door_bottom.png",    "birch_trapdoor.png",    "jungle_door_top.png",
        "jungle_door_bottom.png",   "jungle_trapdoor.png",   "acacia_door_top.png",
        "acacia_door_bottom.png",   "acacia_trapdoor.png",   "dark_oak_door_top.png",
        "dark_oak_door_bottom.png", "dark_oak_trapdoor.png", "mangrove_door_top.png",
        "mangrove_door_bottom.png", "mangrove_trapdoor.png", "cherry_door_top.png",
        "cherry_door_bottom.png",   "cherry_trapdoor.png",   "pale_oak_door_top.png",
        "pale_oak_door_bottom.png", "pale_oak_trapdoor.png", "bamboo_door_top.png",
        "bamboo_door_bottom.png",   "bamboo_trapdoor.png",   "crimson_door_top.png",
        "crimson_door_bottom.png",  "crimson_trapdoor.png",  "warped_door_top.png",
        "warped_door_bottom.png",   "warped_trapdoor.png",   "poplar_door_top.png",
        "poplar_door_bottom.png",   "poplar_trapdoor.png"};
    for (std::size_t index = 0; index < std::size(woodTileNames); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / woodTileNames[index];
        if (!loadPngRgba(path.string(), tile) || tile.width != TextureAtlasLayout::BlockTileSize ||
            tile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, tile,
                           static_cast<int>(TextureTile::SprucePlanks) + static_cast<int>(index),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add wood block texture '" << path << "'\n";
        }
    }
    // METAL_DOORS: door top / door bottom / trapdoor per metal (the order of
    // TextureTile::IronDoorTop ...). A missing file only leaves its tile empty.
    constexpr const char* metalTileNames[] = {"iron_door_top.png",
                                              "iron_door_bottom.png",
                                              "iron_trapdoor.png",
                                              "copper_door_top.png",
                                              "copper_door_bottom.png",
                                              "copper_trapdoor.png",
                                              "exposed_copper_door_top.png",
                                              "exposed_copper_door_bottom.png",
                                              "exposed_copper_trapdoor.png",
                                              "weathered_copper_door_top.png",
                                              "weathered_copper_door_bottom.png",
                                              "weathered_copper_trapdoor.png",
                                              "oxidized_copper_door_top.png",
                                              "oxidized_copper_door_bottom.png",
                                              "oxidized_copper_trapdoor.png"};
    for (std::size_t index = 0; index < std::size(metalTileNames); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / metalTileNames[index];
        if (!loadPngRgba(path.string(), tile) || tile.width != TextureAtlasLayout::BlockTileSize ||
            tile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, tile,
                           static_cast<int>(TextureTile::IronDoorTop) + static_cast<int>(index),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add metal block texture '" << path << "'\n";
        }
    }
    // CAVE_EXPANSION: keep these after every existing patched tile so old atlas indices stay
    // stable.
    constexpr const char* caveTileNames[] = {"granite.png",      "diorite.png",
                                             "andesite.png",     "tuff.png",
                                             "lapis_ore.png",    "deepslate_lapis_ore.png",
                                             "redstone_ore.png", "deepslate_redstone_ore.png",
                                             "melon_side.png",   "melon_top.png"};
    for (std::size_t index = 0; index < std::size(caveTileNames); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / caveTileNames[index];
        if (!loadPngRgba(path.string(), tile) || tile.width != TextureAtlasLayout::BlockTileSize ||
            tile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, tile,
                           static_cast<int>(TextureTile::Granite) + static_cast<int>(index),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add underground block texture '" << path << "'\n";
            return false;
        }
    }
    // SLIME_LOOT: slime block and the three froglights, by enum index. A missing file only blanks
    // its tile.
    struct SlimeLootTile {
        int tile;
        const char* file;
    };
    const SlimeLootTile slimeLootTiles[] = {
        {static_cast<int>(TextureTile::SlimeBlock), "slime_block.png"},
        {static_cast<int>(TextureTile::OchreFroglightSide), "ochre_froglight_side.png"},
        {static_cast<int>(TextureTile::OchreFroglightTop), "ochre_froglight_top.png"},
        {static_cast<int>(TextureTile::PearlescentFroglightSide), "pearlescent_froglight_side.png"},
        {static_cast<int>(TextureTile::PearlescentFroglightTop), "pearlescent_froglight_top.png"},
        {static_cast<int>(TextureTile::VerdantFroglightSide), "verdant_froglight_side.png"},
        {static_cast<int>(TextureTile::VerdantFroglightTop), "verdant_froglight_top.png"},
    };
    for (const SlimeLootTile& entry : slimeLootTiles) {
        LoadedImage tile;
        const std::filesystem::path path = directory / entry.file;
        if (!loadPngRgba(path.string(), tile) ||
            !copyAtlasTile(atlas, tile, entry.tile, TextureAtlasLayout::BlockTileSize,
                           TextureAtlasLayout::BlockPadding, TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add block texture '" << path << "'\n";
        }
    }
    { // BLUE_ORCHID is loaded here too, by its enum index, so it can never be misplaced
        LoadedImage tile;
        const std::filesystem::path path = directory.parent_path() / "plants" / "blue_orchid.png";
        if (!loadPngRgba(path.string(), tile) ||
            !copyAtlasTile(atlas, tile, static_cast<int>(TextureTile::BlueOrchid),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add blue orchid texture '" << path << "'\n";
        }
    }
    // WOOD_FENCES: block tiles for the planks of Oak, Jungle and Acacia (fences and gates).
    // A missing file only leaves its tile empty.
    constexpr const char* fencePlanks[] = {"oak_planks.png", "jungle_planks.png",
                                           "acacia_planks.png"};
    for (std::size_t index = 0; index < std::size(fencePlanks); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / fencePlanks[index];
        if (!loadPngRgba(path.string(), tile) || tile.width != TextureAtlasLayout::BlockTileSize ||
            tile.height != TextureAtlasLayout::BlockTileSize ||
            !copyAtlasTile(atlas, tile,
                           static_cast<int>(TextureTile::OakPlanks) + static_cast<int>(index),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add planks block texture '" << path << "'\n";
        }
    }
    // HAY_BALE: hay bale tiles, by enum index. A missing file only blanks its tile.
    {
        const struct {
            int tile;
            const char* file;
        } hayTiles[] = {
            {static_cast<int>(TextureTile::HayBlockSide), "hay_block_side.png"},
            {static_cast<int>(TextureTile::HayBlockTop), "hay_block_top.png"},
        };
        for (const auto& entry : hayTiles) {
            LoadedImage tile;
            const std::filesystem::path path = directory / entry.file;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.tile, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    // STONECUTTER: full-cube block and inventory textures, appended after existing tile IDs.
    {
        const struct {
            int tile;
            const char* file;
        } stonecutterTiles[] = {
            {static_cast<int>(TextureTile::StoneBricks), "stone_bricks.png"},
            {static_cast<int>(TextureTile::ChiseledStoneBricks), "chiseled_stone_bricks.png"},
            {static_cast<int>(TextureTile::CopperGrateTexture), "copper_grate.png"},
            {static_cast<int>(TextureTile::ExposedCopperGrateTexture), "exposed_copper_grate.png"},
            {static_cast<int>(TextureTile::WeatheredCopperGrateTexture),
             "weathered_copper_grate.png"},
            {static_cast<int>(TextureTile::OxidizedCopperGrateTexture),
             "oxidized_copper_grate.png"},
            {static_cast<int>(TextureTile::ChiseledSandstoneTexture), "chiseled_sandstone.png"},
            {static_cast<int>(TextureTile::CutSandstoneTexture), "cut_sandstone.png"},
            {static_cast<int>(TextureTile::RedSandstoneTexture), "red_sandstone.png"},
            {static_cast<int>(TextureTile::RedSandstoneTopTexture), "red_sandstone_top.png"},
            {static_cast<int>(TextureTile::RedSandstoneBottomTexture), "red_sandstone_bottom.png"},
            {static_cast<int>(TextureTile::ChiseledRedSandstoneTexture),
             "chiseled_red_sandstone.png"},
            {static_cast<int>(TextureTile::CutRedSandstoneTexture), "cut_red_sandstone.png"},
            {static_cast<int>(TextureTile::CobbledDeepslateTexture), "cobbled_deepslate.png"},
            {static_cast<int>(TextureTile::ChiseledDeepslateTexture), "chiseled_deepslate.png"},
            {static_cast<int>(TextureTile::PolishedDeepslateTexture), "polished_deepslate.png"},
            {static_cast<int>(TextureTile::DeepslateBricksTexture), "deepslate_bricks.png"},
            {static_cast<int>(TextureTile::CrackedDeepslateBricksTexture),
             "cracked_deepslate_bricks.png"},
            {static_cast<int>(TextureTile::DeepslateTilesTexture), "deepslate_tiles.png"},
            {static_cast<int>(TextureTile::CrackedDeepslateTilesTexture),
             "cracked_deepslate_tiles.png"},
            {static_cast<int>(TextureTile::PolishedGraniteTexture), "polished_granite.png"},
            {static_cast<int>(TextureTile::PolishedAndesiteTexture), "polished_andesite.png"},
            {static_cast<int>(TextureTile::PolishedDioriteTexture), "polished_diorite.png"},
            {static_cast<int>(TextureTile::ChiseledTuffTexture), "chiseled_tuff.png"},
            {static_cast<int>(TextureTile::PolishedTuffTexture), "polished_tuff.png"},
            {static_cast<int>(TextureTile::TuffBricksTexture), "tuff_bricks.png"},
            {static_cast<int>(TextureTile::ChiseledTuffBricksTexture), "chiseled_tuff_bricks.png"},
            {static_cast<int>(TextureTile::BlueIceTexture), "blue_ice.png"},
            {static_cast<int>(TextureTile::PackedIceTexture), "packed_ice.png"},
            {static_cast<int>(TextureTile::PowderSnowTexture), "powder_snow.png"},
            {static_cast<int>(TextureTile::RawCopperBlockTexture), "raw_copper_block.png"},
            {static_cast<int>(TextureTile::RedstoneBlockTexture), "redstone_block.png"},
            {static_cast<int>(TextureTile::LapisBlockTexture), "lapis_block.png"},
            {static_cast<int>(TextureTile::TorchTexture), "torch.png"},
            {static_cast<int>(TextureTile::MagentaTerracottaTexture), "magenta_terracotta.png"},
            {static_cast<int>(TextureTile::LightBlueTerracottaTexture),
             "light_blue_terracotta.png"},
            {static_cast<int>(TextureTile::LimeTerracottaTexture), "lime_terracotta.png"},
            {static_cast<int>(TextureTile::PinkTerracottaTexture), "pink_terracotta.png"},
            {static_cast<int>(TextureTile::GrayTerracottaTexture), "gray_terracotta.png"},
            {static_cast<int>(TextureTile::CyanTerracottaTexture), "cyan_terracotta.png"},
            {static_cast<int>(TextureTile::PurpleTerracottaTexture), "purple_terracotta.png"},
            {static_cast<int>(TextureTile::BlueTerracottaTexture), "blue_terracotta.png"},
            {static_cast<int>(TextureTile::GreenTerracottaTexture), "green_terracotta.png"},
            {static_cast<int>(TextureTile::BlackTerracottaTexture), "black_terracotta.png"},
            {static_cast<int>(TextureTile::WhiteGlazedTerracottaTexture),
             "white_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::OrangeGlazedTerracottaTexture),
             "orange_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::MagentaGlazedTerracottaTexture),
             "magenta_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::LightBlueGlazedTerracottaTexture),
             "light_blue_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::YellowGlazedTerracottaTexture),
             "yellow_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::LimeGlazedTerracottaTexture),
             "lime_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::PinkGlazedTerracottaTexture),
             "pink_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::GrayGlazedTerracottaTexture),
             "gray_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::LightGrayGlazedTerracottaTexture),
             "light_gray_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::CyanGlazedTerracottaTexture),
             "cyan_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::PurpleGlazedTerracottaTexture),
             "purple_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::BlueGlazedTerracottaTexture),
             "blue_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::BrownGlazedTerracottaTexture),
             "brown_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::GreenGlazedTerracottaTexture),
             "green_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::RedGlazedTerracottaTexture),
             "red_glazed_terracotta.png"},
            {static_cast<int>(TextureTile::BlackGlazedTerracottaTexture),
             "black_glazed_terracotta.png"},
            };
        for (const auto& entry : stonecutterTiles) {
            LoadedImage tile;
            const std::filesystem::path path = directory / entry.file;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.tile, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add stonecutter block texture '" << path << "'\n";
            }
        }
    }
    // LAVA: lava tile, by enum index. A missing file only blanks its tile.
    {
        LoadedImage lavaTile;
        const std::filesystem::path lavaPath = directory / "lava.png";
        if (!loadPngRgba(lavaPath.string(), lavaTile) ||
            !copyAtlasTile(atlas, lavaTile, static_cast<int>(TextureTile::LavaStill),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add block texture '" << lavaPath << "'\n";
        }
    }
    // LAVA_ANIM: the side look of lava, by enum index.
    {
        LoadedImage lavaSide;
        const std::filesystem::path sidePath = directory / "lava_side.png";
        if (!loadPngRgba(sidePath.string(), lavaSide) ||
            !copyAtlasTile(atlas, lavaSide, static_cast<int>(TextureTile::LavaFlowTile),
                           TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                           TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add block texture '" << sidePath << "'\n";
        }
    }
    // REDSTONE_CORE: state variants share existing, verified block textures.
    {
        constexpr std::array<std::pair<int, const char*>, 4> files{{{548, "redstone.png"},
                                                                    {549, "lever.png"},
                                                                    {550, "redstone_lamp.png"},
                                                                    {551, "redstone_lamp_on.png"}}};
        for (const auto& entry : files) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    {
        constexpr std::array<std::pair<int, const char*>, 34> files{
            {{552, "repeater.png"},
             {553, "repeater_on.png"},
             {554, "redstone_torch_off.png"},
             {555, "redstone_torch.png"},
             {556, "oak_button.png"},
             {557, "spruce_button.png"},
             {558, "birch_button.png"},
             {559, "jungle_button.png"},
             {560, "acacia_button.png"},
             {561, "dark_oak_button.png"},
             {562, "mangrove_button.png"},
             {563, "cherry_button.png"},
             {564, "pale_oak_button.png"},
             {565, "bamboo_button.png"},
             {566, "crimson_button.png"},
             {567, "warped_button.png"},
             {568, "polished_blackstone_button.png"},
             {569, "stone_button.png"},
             {570, "oak_planks.png"} /* PLATE_RUNTIME_FIX: plates use flat material textures */
             ,                       // oak_pressure_plate.png is missing; explicit wood fallback
             {571, "spruce_planks.png"},
             {572, "birch_planks.png"},
             {573, "jungle_planks.png"},
             {574, "acacia_planks.png"},
             {575, "dark_oak_planks.png"},
             {576, "mangrove_planks.png"},
             {577, "cherry_planks.png"},
             {578, "pale_oak_planks.png"},
             {579, "bamboo_planks.png"},
             {580, "crimson_planks.png"},
             {581, "warped_planks.png"},
             {582, "polished_blackstone_pressure_plate.png"},
             {583, "stone.png"},
             {584, "light_weighted_pressure_plate.png"},
             {585, "iron_block.png"}}};
        for (const auto& entry : files) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    { // REDSTONE_PISTON_RENDER: piston textures, tiles 586..590
        static_assert(static_cast<int>(TextureTile::PistonTopTexture) == 586 &&
                          static_cast<int>(TextureTile::PistonSideTexture) == 590,
                      "Piston tile indices must match generate_atlas.py");
        static_assert(590 < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
                      "Piston textures exceed the block atlas");
        constexpr std::array<std::pair<int, const char*>, 5> pistonFiles{
            {{586, "piston_top.png"},
             {587, "piston_top_sticky.png"},
             {588, "piston_bottom.png"},
             {589, "piston_inner.png"},
             {590, "piston_side.png"}}};
        for (const auto& entry : pistonFiles) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    { // REDSTONE_NOTE_DAYLIGHT: note block + daylight sensor textures, tiles 597..600
        static_assert(static_cast<int>(TextureTile::NoteBlockTexture) == 597 &&
                          static_cast<int>(TextureTile::DaylightSensorInvertedTopTexture) == 600,
                      "Tile indices must match generate_atlas.py");
        static_assert(600 < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
                      "Textures exceed the block atlas");
        constexpr std::array<std::pair<int, const char*>, 4> noteDaylightFiles{
            {{597, "note_block.png"},
             {598, "daylight_detector_top.png"},
             {599, "daylight_detector_side.png"},
             {600, "daylight_detector_inverted_top.png"}}};
        for (const auto& entry : noteDaylightFiles) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    { // REDSTONE_DUST_SHAPE: dust pictures, tiles 601..603
        static_assert(static_cast<int>(TextureTile::DustDotTexture) == 601 &&
                          static_cast<int>(TextureTile::DustLine1Texture) == 603,
                      "Dust tile indices must match generate_atlas.py");
        static_assert(603 < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
                      "Dust textures exceed the block atlas");
        constexpr std::array<std::pair<int, const char*>, 3> dustFiles{
            {{601, "redstone_dust_dot.png"},
             {602, "redstone_dust_line0.png"},
             {603, "redstone_dust_line1.png"}}};
        for (const auto& entry : dustFiles) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    { // REDSTONE_OBSERVER_TARGET: observer + target textures, tiles 604..610
        static_assert(static_cast<int>(TextureTile::ObserverFrontTexture) == 604 &&
                          static_cast<int>(TextureTile::TargetTopTexture) == 610,
                      "Tile indices must match generate_atlas.py");
        static_assert(610 < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
                      "Textures exceed the block atlas");
        constexpr std::array<std::pair<int, const char*>, 7> observerTargetFiles{
            {{604, "observer_front.png"},
             {605, "observer_back.png"},
             {606, "observer_back_on.png"},
             {607, "observer_side.png"},
             {608, "observer_top.png"},
             {609, "target_side.png"},
             {610, "target_top.png"}}};
        for (const auto& entry : observerTargetFiles) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    { // REDSTONE_DISPENSER: dispenser / dropper pictures, tiles 621..624
        static_assert(static_cast<int>(TextureTile::DispenserFrontTexture) == 621 &&
                          static_cast<int>(TextureTile::DropperFrontVerticalTexture) == 624,
                      "Dispenser tile indices must match generate_atlas.py");
        static_assert(624 < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
                      "Dispenser textures exceed the block atlas");
        constexpr std::array<std::pair<int, const char*>, 4> dispenserFiles{
            {{621, "dispenser_front.png"},
             {622, "dispenser_front_vertical.png"},
             {623, "dropper_front.png"},
             {624, "dropper_front_vertical.png"}}};
        for (const auto& entry : dispenserFiles) {
            LoadedImage tile;
            const auto path = directory / entry.second;
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile, entry.first, TextureAtlasLayout::BlockTileSize,
                               TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add block texture '" << path << "'\n";
            }
        }
    }
    { // RAILS: transparent top-view rail textures, 689..696.
        constexpr std::array<const char*, 8> railFiles{
            {"rail.png", "rail_corner.png", "powered_rail.png", "powered_rail_on.png",
             "detector_rail.png", "detector_rail_on.png", "activator_rail.png",
             "activator_rail_on.png"}};
        for (std::size_t index = 0; index < railFiles.size(); ++index) {
            LoadedImage tile;
            const auto path = directory / railFiles[index];
            if (!loadPngRgba(path.string(), tile) ||
                !copyAtlasTile(atlas, tile,
                               static_cast<int>(TextureTile::RailTexture) + static_cast<int>(index),
                               TextureAtlasLayout::BlockTileSize, TextureAtlasLayout::BlockPadding,
                               TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add rail texture '" << path << "'\n";
            }
        }
    }
// CARPETS: 16 تيكستر
constexpr const char* carpetColors[] = {
    "white", "orange", "magenta", "light_blue", "yellow", "lime", "pink", "gray",
    "light_gray", "cyan", "purple", "blue", "brown", "green", "red", "black"
};

for (std::size_t color = 0; color < std::size(carpetColors); ++color) {
    const std::string filename = std::string(carpetColors[color]) + "_carpet.png";
    LoadedImage tile;
    const std::filesystem::path path = directory / filename;
    if (!loadPngRgba(path.string(), tile) ||
        tile.width != TextureAtlasLayout::BlockTileSize ||
        tile.height != TextureAtlasLayout::BlockTileSize ||
        !copyAtlasTile(atlas, tile,
            static_cast<int>(TextureTile::WhiteCarpetTexture) + static_cast<int>(color),
            TextureAtlasLayout::BlockTileSize,
            TextureAtlasLayout::BlockPadding,
            TextureAtlasLayout::BlockColumns)) {
        std::cerr << "Could not add carpet texture '" << path << "'\n";
    }
}
// STAINED_GLASS: 4 تيكسترات
constexpr const char* stainedGlassFiles[] = {
    "white_stained_glass.png",
    "light_gray_stained_glass.png",
    "black_stained_glass.png",
    "brown_stained_glass.png"
};
for (std::size_t i = 0; i < std::size(stainedGlassFiles); ++i) {
    LoadedImage tile;
    const std::filesystem::path path = directory / stainedGlassFiles[i];
    if (!loadPngRgba(path.string(), tile) ||
        tile.width != TextureAtlasLayout::BlockTileSize ||
        tile.height != TextureAtlasLayout::BlockTileSize ||
        !copyAtlasTile(atlas, tile,
            static_cast<int>(TextureTile::WhiteStainedGlassTexture) + static_cast<int>(i),
            TextureAtlasLayout::BlockTileSize,
            TextureAtlasLayout::BlockPadding,
            TextureAtlasLayout::BlockColumns)) {
        std::cerr << "Could not add stained glass texture '" << path << "'\n";
    }
}
// STAINED_GLASS_PANES: side strips are exported at high resolution; copyAtlasTile downsamples.
constexpr const char* stainedGlassPaneFiles[] = {
    "white_stained_glass_pane.png", "yellow_stained_glass_pane.png"};
for (std::size_t i = 0; i < std::size(stainedGlassPaneFiles); ++i) {
    LoadedImage tile;
    const std::filesystem::path path = directory / stainedGlassPaneFiles[i];
    const int tileIndex = static_cast<int>(TextureTile::WhiteStainedGlassPaneTexture) +
                          static_cast<int>(i);
    if (!loadPngRgba(path.string(), tile) ||
        !copyAtlasTile(atlas, tile, tileIndex, TextureAtlasLayout::BlockTileSize,
                       TextureAtlasLayout::BlockPadding, TextureAtlasLayout::BlockColumns)) {
        std::cerr << "Could not add stained glass pane texture '" << path << "'\n";
    }
}
// NETHER_WART: four growth states share the three vanilla stage textures.
constexpr const char* netherWartStageFiles[] = {
    "nether_wart_stage0.png", "nether_wart_stage1.png", "nether_wart_stage2.png"};
for (std::size_t i = 0; i < std::size(netherWartStageFiles); ++i) {
    LoadedImage tile;
    const std::filesystem::path path = directory / netherWartStageFiles[i];
    const int tileIndex = static_cast<int>(TextureTile::NetherWartStage0Texture) +
                          static_cast<int>(i);
    if (!loadPngRgba(path.string(), tile) ||
        !copyAtlasTile(atlas, tile, tileIndex, TextureAtlasLayout::BlockTileSize,
                       TextureAtlasLayout::BlockPadding, TextureAtlasLayout::BlockColumns)) {
        std::cerr << "Could not add Nether wart texture '" << path << "'\n";
    }
}
    return true;
}

bool patchUiAtlas(LoadedImage& atlas, const std::filesystem::path& directory) {
    constexpr const char* woolFiles[] = {
        "white_wool.png",      "orange_wool.png", "magenta_wool.png", "light_blue_wool.png",
        "yellow_wool.png",     "lime_wool.png",   "pink_wool.png",    "gray_wool.png",
        "light_gray_wool.png", "cyan_wool.png",   "purple_wool.png",  "blue_wool.png",
        "brown_wool.png",      "green_wool.png",  "red_wool.png",     "black_wool.png"};
    for (std::size_t index = 0; index < std::size(woolFiles); ++index) {
        LoadedImage wool;
        const std::filesystem::path woolPath = directory / "blocks" / woolFiles[index];
        if (!loadPngRgba(woolPath.string(), wool) ||
            !copyAtlasTile(atlas, wool,
                           static_cast<int>(UiTextureTile::WhiteWool) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add dyed wool item texture '" << woolPath << "'\n";
        }
    }
    LoadedImage flowerPot;
    const std::filesystem::path flowerPotPath = directory / "items" / "flower_pot.png";
    if (!loadPngRgba(flowerPotPath.string(), flowerPot) ||
        !copyAtlasTile(atlas, flowerPot, static_cast<int>(UiTextureTile::FlowerPot),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add flower pot item texture '" << flowerPotPath << "'\n";
        return false;
    }

    // BREWING_STAND: a missing icon only blanks its tile.
    LoadedImage brewingStand;
    const std::filesystem::path brewingStandPath = directory / "items" / "brewing_stand.png";
    if (!loadPngRgba(brewingStandPath.string(), brewingStand) ||
        !copyAtlasTile(atlas, brewingStand, static_cast<int>(UiTextureTile::BrewingStand),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add brewing stand item texture '" << brewingStandPath << "'\n";
    }

    // HOPPER_BLOCK: a missing icon only blanks its tile.
    LoadedImage hopperIcon;
    const std::filesystem::path hopperIconPath = directory / "items" / "hopper.png";
    if (!loadPngRgba(hopperIconPath.string(), hopperIcon) ||
        !copyAtlasTile(atlas, hopperIcon, static_cast<int>(UiTextureTile::Hopper),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add hopper item texture '" << hopperIconPath << "'\n";
    }

    LoadedImage oakDoor;
    const std::filesystem::path oakDoorPath = directory / "items" / "oak_door.png";
    if (!loadPngRgba(oakDoorPath.string(), oakDoor) ||
        !copyAtlasTile(atlas, oakDoor, static_cast<int>(UiTextureTile::OakDoor),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add oak door item texture '" << oakDoorPath << "'\n";
        return false;
    }

    LoadedImage brick;
    const std::filesystem::path brickPath = directory / "items" / "brick.png";
    if (!loadPngRgba(brickPath.string(), brick) ||
        !copyAtlasTile(atlas, brick, static_cast<int>(UiTextureTile::Brick),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add brick item texture '" << brickPath << "'\n";
        return false;
    }

    LoadedImage clayBall;
    const std::filesystem::path clayBallPath = directory / "items" / "clay_ball.png";
    if (!loadPngRgba(clayBallPath.string(), clayBall) ||
        !copyAtlasTile(atlas, clayBall, static_cast<int>(UiTextureTile::ClayBall),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add clay ball item texture '" << clayBallPath << "'\n";
        return false;
    }

    LoadedImage driedKelp;
    const std::filesystem::path driedKelpPath = directory / "items" / "dried_kelp.png";
    if (!loadPngRgba(driedKelpPath.string(), driedKelp) ||
        !copyAtlasTile(atlas, driedKelp, static_cast<int>(UiTextureTile::DriedKelp),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add dried kelp item texture '" << driedKelpPath << "'\n";
        return false;
    }

    // TURTLE_SCUTE: a missing icon only blanks that tile.
    LoadedImage turtleScute;
    const std::filesystem::path turtleScutePath = directory / "items" / "turtle_scute.png";
    if (!loadPngRgba(turtleScutePath.string(), turtleScute) ||
        !copyAtlasTile(atlas, turtleScute, static_cast<int>(UiTextureTile::TurtleScute),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add turtle scute item texture '" << turtleScutePath << "'\n";
    }

    // TADPOLE_BUCKET: a missing icon only blanks that tile.
    LoadedImage tadpoleBucketIcon;
    const std::filesystem::path tadpoleBucketPath = directory / "items" / "tadpole_bucket.png";
    if (!loadPngRgba(tadpoleBucketPath.string(), tadpoleBucketIcon) ||
        !copyAtlasTile(atlas, tadpoleBucketIcon, static_cast<int>(UiTextureTile::TadpoleBucket),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add bucket item texture '" << tadpoleBucketPath << "'\n";
    }

    // FISH_BUCKET: a missing icon only blanks that tile.
    LoadedImage codBucketIcon;
    const std::filesystem::path codBucketPath = directory / "items" / "cod_bucket.png";
    if (!loadPngRgba(codBucketPath.string(), codBucketIcon) ||
        !copyAtlasTile(atlas, codBucketIcon, static_cast<int>(UiTextureTile::CodBucket),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add bucket item texture '" << codBucketPath << "'\n";
    }

    // FISH_BUCKET: a missing icon only blanks that tile.
    LoadedImage salmonBucketIcon;
    const std::filesystem::path salmonBucketPath = directory / "items" / "salmon_bucket.png";
    if (!loadPngRgba(salmonBucketPath.string(), salmonBucketIcon) ||
        !copyAtlasTile(atlas, salmonBucketIcon, static_cast<int>(UiTextureTile::SalmonBucket),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add bucket item texture '" << salmonBucketPath << "'\n";
    }

    // FISH_BUCKET: a missing icon only blanks that tile.
    LoadedImage pufferfishBucketIcon;
    const std::filesystem::path pufferfishBucketPath =
        directory / "items" / "pufferfish_bucket.png";
    if (!loadPngRgba(pufferfishBucketPath.string(), pufferfishBucketIcon) ||
        !copyAtlasTile(atlas, pufferfishBucketIcon,
                       static_cast<int>(UiTextureTile::PufferfishBucket),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add bucket item texture '" << pufferfishBucketPath << "'\n";
    }

    // FISH_BUCKET: a missing icon only blanks that tile.
    LoadedImage tropicalFishBucketIcon;
    const std::filesystem::path tropicalFishBucketPath =
        directory / "items" / "tropical_fish_bucket.png";
    if (!loadPngRgba(tropicalFishBucketPath.string(), tropicalFishBucketIcon) ||
        !copyAtlasTile(atlas, tropicalFishBucketIcon,
                       static_cast<int>(UiTextureTile::TropicalFishBucket),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add bucket item texture '" << tropicalFishBucketPath << "'\n";
    }

    // AXOLOTL_BUCKET: a missing icon only blanks that tile.
    LoadedImage axolotlBucketIcon;
    const std::filesystem::path axolotlBucketPath = directory / "items" / "axolotl_bucket.png";
    if (!loadPngRgba(axolotlBucketPath.string(), axolotlBucketIcon) ||
        !copyAtlasTile(atlas, axolotlBucketIcon, static_cast<int>(UiTextureTile::AxolotlBucket),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add axolotl bucket item texture '" << axolotlBucketPath << "'\n";
    }

    // NETHERITE: item icons
    for (const auto& [file, tile] : {std::pair{"ancient_debris.png", UiTextureTile::AncientDebris},
                                     std::pair{"netherite_scrap.png", UiTextureTile::NetheriteScrap},
                                     std::pair{"netherite_ingot.png", UiTextureTile::NetheriteIngot},
                                     std::pair{"glow_ink_sac.png", UiTextureTile::GlowInkSac},
                                     std::pair{"armor_stand.png", UiTextureTile::ArmorStand},
                                     std::pair{"lead.png", UiTextureTile::Lead},
                                     std::pair{"item_frame.png", UiTextureTile::ItemFrame}}) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / (tile == UiTextureTile::AncientDebris ? "block_icons" : "items") / file;
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(tile), TextureAtlasLayout::UiTileSize,
                              TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }

    // OMINOUS_BOTTLE: items/ominous_bottle.png, or a small drawn flask when it is missing.
    {
        LoadedImage icon;
        if (!loadPngRgba((directory / "items" / "ominous_bottle.png").string(), icon)) {
            constexpr const char* Art[16] = {
                "................", "......cccc......", "......cccc......", "......g..g......",
                "......g..g......", ".....g....g.....", "....g......g....", "...gppppppppg...",
                "...gpPpppppPg...", "...gppppPpppg...", "...gpppppppPg...", "...gpPpppPppg...",
                "....gppppppg....", ".....gggggg.....", "................", "................"};
            icon.width = 16;
            icon.height = 16;
            icon.rgba.assign(16 * 16 * 4, 0);
            for (int y = 0; y < 16; ++y) {
                for (int x = 0; x < 16; ++x) {
                    const char c = Art[y][x];
                    if (c == '.')
                        continue;
                    const unsigned char color[3] = {
                        static_cast<unsigned char>(c == 'c' ? 130 : c == 'g' ? 190 : c == 'P' ? 80 : 45),
                        static_cast<unsigned char>(c == 'c' ? 95 : c == 'g' ? 215 : c == 'P' ? 130 : 75),
                        static_cast<unsigned char>(c == 'c' ? 60 : c == 'g' ? 220 : c == 'P' ? 120 : 75)};
                    const int at = (y * 16 + x) * 4;
                    icon.rgba[at] = color[0];
                    icon.rgba[at + 1] = color[1];
                    icon.rgba[at + 2] = color[2];
                    icon.rgba[at + 3] = 255;
                }
            }
        }
        if (!copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::OminousBottle),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add the ominous bottle texture\n";
        }
    }
    // RAID: the totem icon
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "totem_of_undying.png";
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::Totem),
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }
    // VILLAGER_ITEMS: a missing icon only blanks that tile.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "rabbit_hide.png";
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::RabbitHide),
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }
    // VILLAGER_ITEMS: a missing icon only blanks that tile.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "pumpkin_pie.png";
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::PumpkinPie),
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }
    // VILLAGER_ITEMS: a missing icon only blanks that tile.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "rabbit_stew.png";
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::RabbitStew),
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }
    // VILLAGER_ITEMS: a missing icon only blanks that tile.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "clock.png";
        if (!loadPngRgba(iconPath.string(), icon)
            || !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::Clock),
                              TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                              TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }
    // BANNER_PATTERN_ITEMS: a missing icon only blanks that tile.
    for (int index = 0; index < BannerPatternItemCount; ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath =
            directory / "items" /
            (std::string(BannerPatternItemFiles[index]) + "_banner_pattern.png");
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::BannerPatternItem) + index,
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture " << iconPath << "\n";
        }
    }
    // CARTOGRAPHY_TABLE: a missing icon only blanks that tile.
    LoadedImage paperIcon;
    const std::filesystem::path paperPath = directory / "items" / "paper.png";
    if (!loadPngRgba(paperPath.string(), paperIcon) ||
        !copyAtlasTile(atlas, paperIcon, static_cast<int>(UiTextureTile::Paper),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add paper item texture '" << paperPath << "'\n";
    }

    // COMPASS: the other 31 pictures of the needle (compass_01.png .. compass_31.png)
    for (int frame = 1; frame < 32; ++frame) {
        const std::string frameName =
            std::string("compass_") + (frame < 10 ? "0" : "") + std::to_string(frame) + ".png";
        LoadedImage frameIcon;
        const std::filesystem::path framePath = directory / "items" / frameName;
        if (!loadPngRgba(framePath.string(), frameIcon) ||
            !copyAtlasTile(atlas, frameIcon,
                           static_cast<int>(UiTextureTile::CompassFrame1) + frame - 1,
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add compass texture '" << framePath << "'\n";
        }
    }
    // MAPS: a missing icon only blanks that tile.
    {
        const struct {
            UiTextureTile tile;
            const char* file;
        } mapIcons[] = {{UiTextureTile::Compass, "compass_00.png"},
                        {UiTextureTile::EmptyMap, "map.png"},
                        {UiTextureTile::FilledMap, "filled_map.png"}};
        for (const auto& mapIcon : mapIcons) {
            LoadedImage icon;
            const std::filesystem::path iconPath = directory / "items" / mapIcon.file;
            if (!loadPngRgba(iconPath.string(), icon) ||
                !copyAtlasTile(atlas, icon, static_cast<int>(mapIcon.tile),
                               TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                               TextureAtlasLayout::UiColumns)) {
                std::cerr << "Could not add map item texture '" << iconPath << "'\n";
            }
        }
    }

    LoadedImage kelp;
    const std::filesystem::path kelpPath = directory / "blocks" / "kelp.png";
    if (!loadPngRgba(kelpPath.string(), kelp) ||
        !copyAtlasTile(atlas, kelp, static_cast<int>(UiTextureTile::Kelp),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add kelp item texture '" << kelpPath << "'\n";
        return false;
    }

    // DYES: one icon per dye, in DyeColor order. A missing icon only blanks that tile.
    constexpr const char* dyeFiles[] = {
        "white_dye.png",      "orange_dye.png", "magenta_dye.png", "light_blue_dye.png",
        "yellow_dye.png",     "lime_dye.png",   "pink_dye.png",    "gray_dye.png",
        "light_gray_dye.png", "cyan_dye.png",   "purple_dye.png",  "blue_dye.png",
        "brown_dye.png",      "green_dye.png",  "red_dye.png",     "black_dye.png"};
    for (std::size_t index = 0; index < std::size(dyeFiles); ++index) {
        LoadedImage dye;
        const std::filesystem::path dyePath = directory / "items" / dyeFiles[index];
        if (!loadPngRgba(dyePath.string(), dye) ||
            !copyAtlasTile(atlas, dye,
                           static_cast<int>(UiTextureTile::WhiteDye) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add dye item texture '" << dyePath << "'\n";
        }
    }
    // WOOD_DOORS: plank icons are the block textures, door icons come from items/.
    constexpr const char* woodPlankIcons[] = {
        "spruce_planks.png", "mangrove_planks.png", "cherry_planks.png", "pale_oak_planks.png",
        "bamboo_planks.png", "crimson_planks.png",  "warped_planks.png", "poplar_planks.png"};
    for (std::size_t index = 0; index < std::size(woodPlankIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "blocks" / woodPlankIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::SprucePlanks) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add planks item texture '" << iconPath << "'\n";
        }
    }
    constexpr const char* woodDoorIcons[] = {
        "spruce_door.png",   "birch_door.png",    "jungle_door.png", "acacia_door.png",
        "dark_oak_door.png", "mangrove_door.png", "cherry_door.png", "pale_oak_door.png",
        "bamboo_door.png",   "crimson_door.png",  "warped_door.png", "poplar_door.png"};
    for (std::size_t index = 0; index < std::size(woodDoorIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / woodDoorIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::SpruceDoor) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add door item texture '" << iconPath << "'\n";
        }
    }
    // METAL_DOORS: door icons come from items/.
    constexpr const char* metalDoorIcons[] = {
        "iron_door.png", "copper_door.png", "exposed_copper_door.png", "weathered_copper_door.png",
        "oxidized_copper_door.png"};
    for (std::size_t index = 0; index < std::size(metalDoorIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / metalDoorIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::IronDoor) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add metal door icon '" << iconPath << "'\n";
        }
    }
    LoadedImage netherWart;
    const std::filesystem::path netherWartPath = directory / "items" / "nether_wart.png";
    if (!loadPngRgba(netherWartPath.string(), netherWart) ||
        !copyAtlasTile(atlas, netherWart, static_cast<int>(UiTextureTile::NetherWart),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add nether wart item texture '" << netherWartPath << "'\n";
    }
    constexpr const char* brewingItemIcons[] = {"water_bottle.png", "awkward_potion.png"};
    for (std::size_t index = 0; index < std::size(brewingItemIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / brewingItemIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::WaterBottle) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add brewing item texture '" << iconPath << "'\n";
        }
    }
    constexpr const char* potionIcons[] = {"speed_potion.png", "healing_potion.png"};
    for (std::size_t index = 0; index < std::size(potionIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / potionIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::SpeedPotion) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
        }
    }
    constexpr const char* sugarIcons[] = {"sugar.png", "sugar_cane.png"};
    for (std::size_t index = 0; index < std::size(sugarIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / sugarIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::Sugar) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add sugar item texture '" << iconPath << "'\n";
        }
    }
    constexpr const char* rewardIcons[] = {"melon_slice.png", "gold_nugget.png",
                                           "glistering_melon_slice.png"};
    for (std::size_t index = 0; index < std::size(rewardIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / rewardIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::MelonSlice) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture '" << iconPath << "'\n";
        }
    }
    LoadedImage magmaCream;
    const std::filesystem::path magmaCreamPath = directory / "items" / "magma_cream.png";
    if (!loadPngRgba(magmaCreamPath.string(), magmaCream) ||
        !copyAtlasTile(atlas, magmaCream, static_cast<int>(UiTextureTile::MagmaCream),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add magma cream item texture '" << magmaCreamPath << "'\n";
    }
    LoadedImage fireResistancePotion;
    const std::filesystem::path fireResistancePotionPath =
        directory / "items" / "fire_resistance_potion.png";
    if (!loadPngRgba(fireResistancePotionPath.string(), fireResistancePotion) ||
        !copyAtlasTile(atlas, fireResistancePotion,
                       static_cast<int>(UiTextureTile::FireResistancePotion),
                       TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                       TextureAtlasLayout::UiColumns)) {
        std::cerr << "Could not add fire resistance potion texture '" << fireResistancePotionPath
                  << "'\n";
    }
    // CAVE_EXPANSION / BREWING: appended after all earlier patched item tile IDs.
    constexpr const char* mineralAndBottleItems[] = {"lapis_lazuli.png", "redstone.png",
                                                     "glass_bottle.png"};
    for (std::size_t index = 0; index < std::size(mineralAndBottleItems); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / mineralAndBottleItems[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::LapisLazuli) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture '" << iconPath << "'\n";
        }
    }
    // SLIME_LOOT: slime ball icon, by enum index.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "slime_ball.png";
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::SlimeBall),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add slime ball item texture '" << iconPath << "'\n";
        }
    }
    // CARROT_ICON: the carrot item uses items/carrot.png (the atlas file only has the
    // crop growth stage there). A missing file keeps the old tile.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "carrot.png";
        if (std::filesystem::exists(iconPath) && loadPngRgba(iconPath.string(), icon) &&
            !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::Carrot),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add carrot item texture '" << iconPath << "'\n";
        }
    }
    // WHEAT_ICON: use the item sprite instead of the mature crop texture.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "wheat.png";
        if (std::filesystem::exists(iconPath) && loadPngRgba(iconPath.string(), icon) &&
            !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::Wheat),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add wheat item texture '" << iconPath << "'\n";
        }
    }
    // GOLDEN_CARROT: golden carrot icon, by enum index.
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "golden_carrot.png";
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::GoldenCarrot),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add golden carrot item texture '" << iconPath << "'\n";
        }
    }
    // VILLAGER_TRADES: emerald and beetroot item icons, by enum index. A missing file only
    // leaves its tile empty.
    {
        struct TradeItemIcon {
            int tile;
            const char* file;
        };
        const TradeItemIcon tradeItemIcons[] = {
            {static_cast<int>(UiTextureTile::Emerald), "emerald.png"},
            {static_cast<int>(UiTextureTile::Beetroot), "beetroot.png"},
        };
        for (const TradeItemIcon& entry : tradeItemIcons) {
            LoadedImage icon;
            const std::filesystem::path iconPath = directory / "items" / entry.file;
            if (!loadPngRgba(iconPath.string(), icon) ||
                !copyAtlasTile(atlas, icon, entry.tile, TextureAtlasLayout::UiTileSize,
                               TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
                std::cerr << "Could not add trade item texture '" << iconPath << "'\n";
            }
        }
    }
    // POTIONS_2: night vision and regeneration potion icons. A missing file falls
    // back to the speed potion icon so the potion is never invisible.
    constexpr const char* extraPotionIcons[] = {
        "night_vision_potion.png", "regeneration_potion.png", "water_breathing_potion.png",
        "jump_boost_potion.png"};
    for (std::size_t index = 0; index < std::size(extraPotionIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / extraPotionIcons[index];
        if (!loadPngRgba(iconPath.string(), icon)) {
            std::cerr << "Using the speed potion icon instead of '" << iconPath << "'\n";
            (void)loadPngRgba((directory / "items" / "speed_potion.png").string(), icon);
        }
        if (!copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::NightVisionPotion) +
                               static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
        }
    }
    // WOOD_FENCE_ITEMS: fence and fence gate icons from items/. Poplar has no icon of its own
    // yet: it takes the oak one. A missing file only leaves its tile empty.
    for (int index = 0; index < FenceItemCount; ++index) {
        std::string name = fenceItemFileName(index);
        std::filesystem::path iconPath = directory / "items" / (name + ".png");
        std::error_code ignored;
        if (!std::filesystem::exists(iconPath, ignored) && name.rfind("poplar_", 0) == 0) {
            iconPath = directory / "items" /
                       (index < FenceWoodCount ? "oak_fence.png" : "oak_fence_gate.png");
        }
        LoadedImage icon;
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::OakFence) + index,
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add fence item icon '" << iconPath << "'\n";
        }
    }
    // MILK_BUCKET: milk bucket icon (the water bucket icon if the file is missing).
    {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / "milk_bucket.png";
        if (!loadPngRgba(iconPath.string(), icon)) {
            std::cerr << "Using the water bucket icon instead of '" << iconPath << "'\n";
            (void)loadPngRgba((directory / "items" / "water_bucket.png").string(), icon);
        }
        if (!copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::MilkBucket),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add milk bucket item texture '" << iconPath << "'\n";
        }
    }
    // SKELETON: bone and arrow icons, by enum index. A missing file only blanks its tile.
    struct SkeletonIcon {
        int tile;
        const char* file;
    };
    const SkeletonIcon skeletonIcons[] = {
        {static_cast<int>(UiTextureTile::Bone), "bone.png"},
        {static_cast<int>(UiTextureTile::Arrow), "arrow.png"},
        {static_cast<int>(UiTextureTile::String), "string.png"},                // SPIDER_LOOT
        {static_cast<int>(UiTextureTile::SpiderEye), "spider_eye.png"},         // SPIDER_LOOT
        {static_cast<int>(UiTextureTile::GoldenApple), "golden_apple.png"},     // GOLDEN_APPLE
        {static_cast<int>(UiTextureTile::GlowstoneDust), "glowstone_dust.png"}, // GLOWSTONE_DUST
        {static_cast<int>(UiTextureTile::FermentedSpiderEye),
         "fermented_spider_eye.png"}, // FERMENTED_SPIDER_EYE
    };
    for (const SkeletonIcon& entry : skeletonIcons) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / entry.file;
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon, entry.tile, TextureAtlasLayout::UiTileSize,
                           TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture '" << iconPath << "'\n";
        }
    }
    // FERMENTED_SPIDER_EYE: the three potions it makes. A missing png falls back to a
    // similar potion so they are never invisible.
    struct FermentedPotionIcon {
        int tile;
        const char* file;
        const char* fallback;
    };
    const FermentedPotionIcon fermentedPotions[] = {
        {static_cast<int>(UiTextureTile::SlownessPotion), "slowness_potion.png",
         "speed_potion.png"},
        {static_cast<int>(UiTextureTile::HarmingPotion), "harming_potion.png",
         "healing_potion.png"},
        {static_cast<int>(UiTextureTile::WeaknessPotion), "weakness_potion.png",
         "speed_potion.png"},
        {static_cast<int>(UiTextureTile::InvisibilityPotion), "invisibility_potion.png",
         "night_vision_potion.png"},
    };
    for (const FermentedPotionIcon& entry : fermentedPotions) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / entry.file;
        if (!loadPngRgba(iconPath.string(), icon)) {
            std::cerr << "Using " << entry.fallback << " instead of '" << iconPath << "'\n";
            (void)loadPngRgba((directory / "items" / entry.fallback).string(), icon);
        }
        if (!copyAtlasTile(atlas, icon, entry.tile, TextureAtlasLayout::UiTileSize,
                           TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add potion item texture '" << iconPath << "'\n";
        }
    }
    constexpr const char* foodIcons[] = {"bread.png", "baked_potato.png", "poisonous_potato.png"};
    for (std::size_t index = 0; index < std::size(foodIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / foodIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::Bread) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add food item texture '" << iconPath << "'\n";
        }
    }
    // PLAYER_BOW: bow icon, by enum index. A missing file only blanks its tile.
    struct PlayerBowIcon {
        int tile;
        const char* file;
    };
    const PlayerBowIcon playerBowIcons[] = {
        {static_cast<int>(UiTextureTile::Bow), "bow.png"},
        {static_cast<int>(UiTextureTile::BowPulling0), "bow_pulling_0.png"}, // BOW_ANIM
        {static_cast<int>(UiTextureTile::BowPulling1), "bow_pulling_1.png"}, // BOW_ANIM
        {static_cast<int>(UiTextureTile::BowPulling2), "bow_pulling_2.png"}, // BOW_ANIM
    };
    for (const PlayerBowIcon& bowEntry : playerBowIcons) {
        LoadedImage bowIcon;
        const std::filesystem::path bowIconPath = directory / "items" / bowEntry.file;
        if (!loadPngRgba(bowIconPath.string(), bowIcon) ||
            !copyAtlasTile(atlas, bowIcon, bowEntry.tile, TextureAtlasLayout::UiTileSize,
                           TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture '" << bowIconPath << "'\n";
        }
    }
    // WOOD_SIGN_ITEMS: sign icons from items/. Poplar has no icon of its own yet: it takes the
    // oak one. A missing file only leaves its tile empty.
    for (int index = 0; index < SignItemCount; ++index) {
        std::string name = signItemFileName(index);
        std::filesystem::path iconPath = directory / "items" / (name + ".png");
        std::error_code ignored;
        if (!std::filesystem::exists(iconPath, ignored) && name.rfind("poplar_", 0) == 0) {
            iconPath = directory / "items" / "oak_sign.png";
        }
        LoadedImage icon;
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon, static_cast<int>(UiTextureTile::OakSign) + index,
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add sign item icon '" << iconPath << "'\n";
        }
    }
    // LAVA_BUCKET: lava bucket icon, by enum index. A missing file only blanks its tile.
    {
        LoadedImage lavaBucketIcon;
        const std::filesystem::path lavaBucketPath = directory / "items" / "lava_bucket.png";
        if (!loadPngRgba(lavaBucketPath.string(), lavaBucketIcon) ||
            !copyAtlasTile(atlas, lavaBucketIcon, static_cast<int>(UiTextureTile::LavaBucket),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture '" << lavaBucketPath << "'\n";
        }
    }
    constexpr const char* nuggetAndBookIcons[] = {"copper_nugget.png", "iron_nugget.png",
                                                  "book.png"};
    for (std::size_t index = 0; index < std::size(nuggetAndBookIcons); ++index) {
        LoadedImage icon;
        const std::filesystem::path iconPath = directory / "items" / nuggetAndBookIcons[index];
        if (!loadPngRgba(iconPath.string(), icon) ||
            !copyAtlasTile(atlas, icon,
                           static_cast<int>(UiTextureTile::CopperNugget) + static_cast<int>(index),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns)) {
            std::cerr << "Could not add item texture '" << iconPath << "'\n";
        }
    }
    {
        LoadedImage repeaterIcon;
        const auto repeaterPath = directory / "items" / "repeater.png";
        if (!loadPngRgba(repeaterPath.string(), repeaterIcon) ||
            !copyAtlasTile(atlas, repeaterIcon, static_cast<int>(UiTextureTile::RepeaterItem),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns))
            std::cerr << "Could not add item texture '" << repeaterPath << "'\n";
        // The item-specific redstone torch icon is absent; use the verified lit block tile.
        LoadedImage torchIcon;
        const auto torchPath = directory / "blocks" / "redstone_torch.png";
        if (!loadPngRgba(torchPath.string(), torchIcon) ||
            !copyAtlasTile(atlas, torchIcon, static_cast<int>(UiTextureTile::RedstoneTorchItem),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns))
            std::cerr << "Could not add item texture '" << torchPath << "'\n";
    }
    for (const BoatType& type : BoatTypes) { // BOAT
        for (const CraftItem item : {type.boat, type.chestBoat}) {
            if (item == CraftItem::None)
                continue;
            LoadedImage icon;
            const auto path = directory / "items" /
                              (std::string(type.file) +
                               (item == type.boat ? "_boat.png" : "_chest_boat.png"));
            if (!loadPngRgba(path.string(), icon) ||
                !copyAtlasTile(atlas, icon, boatUiTile(item), TextureAtlasLayout::UiTileSize,
                               TextureAtlasLayout::UiPadding, TextureAtlasLayout::UiColumns))
                std::cerr << "Could not add boat item texture '" << path << "'\n";
        }
    }
    {
        LoadedImage minecartIcon;
        const auto minecartPath = directory / "items" / "minecart.png";
        if (!loadPngRgba(minecartPath.string(), minecartIcon) ||
            !copyAtlasTile(atlas, minecartIcon, static_cast<int>(UiTextureTile::MinecartIcon),
                           TextureAtlasLayout::UiTileSize, TextureAtlasLayout::UiPadding,
                           TextureAtlasLayout::UiColumns))
            std::cerr << "Could not add minecart item texture '" << minecartPath << "'\n";
    }
    return true;
}

} // namespace

bool loadPngRgba(const std::string& path, LoadedImage& image) {
    png_image source{};
    source.version = PNG_IMAGE_VERSION;
    if (png_image_begin_read_from_file(&source, path.c_str()) == 0) {
        std::cerr << "Could not open texture '" << path << "': " << source.message << '\n';
        png_image_free(&source);
        return false;
    }

    source.format = PNG_FORMAT_RGBA;
    std::vector<unsigned char> pixels(PNG_IMAGE_SIZE(source));
    if (png_image_finish_read(&source, nullptr, pixels.data(), 0, nullptr) == 0) {
        std::cerr << "Could not decode texture '" << path << "': " << source.message << '\n';
        png_image_free(&source);
        return false;
    }
    image.width = static_cast<int>(source.width);
    image.height = static_cast<int>(source.height);
    image.rgba = std::move(pixels);
    png_image_free(&source);
    return true;
}

GLuint createTexture(const LoadedImage& image) {
    if (image.width <= 0 || image.height <= 0 ||
        image.rgba.size() < static_cast<std::size_t>(image.width) * image.height * 4) {
        return 0;
    }
    // TEXTURE_ERROR_FIX: an older error (from drawing code) must not be blamed on this upload
    for (GLenum stale = glGetError(), n = 0; stale != GL_NO_ERROR && n < 16;
         stale = glGetError(), ++n) {
        std::cerr << "Earlier OpenGL error 0x" << std::hex << stale << std::dec
                  << " (found before uploading a texture)\n";
    }
    GLuint texture = 0;
    glGenTextures(1, &texture);
    glBindTexture(GL_TEXTURE_2D, texture);
    GLint previousUnpackAlignment = 4;
    glGetIntegerv(GL_UNPACK_ALIGNMENT, &previousUnpackAlignment);
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1);
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA8, static_cast<GLsizei>(image.width),
                 static_cast<GLsizei>(image.height), 0, GL_RGBA, GL_UNSIGNED_BYTE,
                 image.rgba.data());
    glPixelStorei(GL_UNPACK_ALIGNMENT, previousUnpackAlignment);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_NEAREST);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE);
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE);
    if (const GLenum error = glGetError(); error != GL_NO_ERROR) {
        std::cerr << "OpenGL could not upload a texture: error 0x" << std::hex << error
                  << std::dec << ", size " << image.width << "x" << image.height << "\n";
        glDeleteTextures(1, &texture);
        return 0;
    }
    return texture;
}

GLuint loadTextureAtlas(const std::string& path) {
    LoadedImage image;
    if (!loadPngRgba(path, image))
        return 0;
    if (image.width == TextureAtlasLayout::BlockWidth &&
        image.height < TextureAtlasLayout::BlockHeight &&
        (TextureAtlasLayout::BlockHeight - image.height) % TextureAtlasLayout::BlockCellSize == 0) {
        image.rgba.resize(static_cast<std::size_t>(TextureAtlasLayout::BlockWidth) *
                              TextureAtlasLayout::BlockHeight * 4,
                          0);
        image.height = TextureAtlasLayout::BlockHeight;
    }
    // DYES: the UI atlas grew. Pad an older atlas PNG with empty rows
    // so the new tiles have somewhere to go.
    if (image.width == TextureAtlasLayout::UiWidth && image.height < TextureAtlasLayout::UiHeight &&
        (TextureAtlasLayout::UiHeight - image.height) % TextureAtlasLayout::UiCellSize == 0) {
        image.rgba.resize(static_cast<std::size_t>(TextureAtlasLayout::UiWidth) *
                              TextureAtlasLayout::UiHeight * 4,
                          0);
        image.height = TextureAtlasLayout::UiHeight;
    }
    if (image.width == TextureAtlasLayout::BlockWidth &&
        image.height == TextureAtlasLayout::BlockHeight) {
        if (!patchBlockAtlas(image, std::filesystem::path(path).parent_path() / "blocks")) {
            return 0;
        }
        MapSystem::captureBlockAtlas( // MAPS
            reinterpret_cast<const unsigned char*>(image.rgba.data()), image.width, image.height);
    } else if (image.width == TextureAtlasLayout::UiWidth &&
               image.height == TextureAtlasLayout::UiHeight) {
        if (!patchUiAtlas(image, std::filesystem::path(path).parent_path()))
            return 0;
    }
    const GLuint texture = createTexture(image);
    if (texture == 0) {
        std::cerr << "OpenGL could not upload texture atlas '" << path << "'\n";
    }
    return texture;
}
