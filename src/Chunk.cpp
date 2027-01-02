#include "Chunk.hpp"
#include "BellShape.hpp"
#include "BannerShape.hpp"
#include "FenceShape.hpp"  // WOOD_FENCES
#include "ShapedShape.hpp" // SHAPED_BLOCKS
#include "SignShape.hpp"   // WOOD_SIGNS
#include "TextureAtlasLayout.hpp"
#include <algorithm>
#include <cmath>

namespace {

constexpr float WhiteTint[4][4] = {{1.0f, 1.0f, 1.0f, 0.0f},
                                   {1.0f, 1.0f, 1.0f, 0.0f},
                                   {1.0f, 1.0f, 1.0f, 0.0f},
                                   {1.0f, 1.0f, 1.0f, 0.0f}};

}

static_assert(static_cast<int>(TextureTile::DriedKelpBottom) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Dried kelp block texture tiles exceed the block atlas");
static_assert(static_cast<int>(TextureTile::OxidizedCopperLanternTexture) == 745 &&
                  static_cast<int>(TextureTile::WaxedCutCopperStairsTexture) == 747 &&
                  static_cast<int>(TextureTile::YellowStainedGlassPaneTexture) == 749 &&
                  static_cast<int>(TextureTile::NetherWartStage2Texture) == 752 &&
                  static_cast<int>(TextureTile::NetherWartStage2Texture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Oxidized copper lantern / waxed cut copper textures must fit the block atlas");
static_assert(static_cast<int>(TextureTile::Mud) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Mud block texture tile exceeds the block atlas");
static_assert(static_cast<int>(TextureTile::Bricks) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Bricks block texture tile exceeds the block atlas");
static_assert(static_cast<int>(TextureTile::FlowerPot) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Flower pot texture tile exceeds the block atlas");
static_assert(static_cast<int>(TextureTile::OakTrapdoor) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Oak trapdoor texture tile exceeds the block atlas");
static_assert(static_cast<int>(TextureTile::OxidizedChiseledCopperBlockTexture) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Copper block texture tiles exceed the block atlas");
static_assert(static_cast<int>(TextureTile::MyceliumSide) // MUSHROOM_FIELDS
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Mycelium texture tiles exceed the block atlas");
static_assert(static_cast<int>(TextureTile::BrewingStandBase) // BREWING_STAND
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Brewing stand texture tiles exceed the block atlas");
static_assert(static_cast<int>(TextureTile::HopperTop) // HOPPER_BLOCK
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Hopper texture tiles exceed the block atlas (raise BlockRows)");
static_assert(static_cast<int>(TextureTile::StrippedDarkOakLogTop) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Stripped log texture tiles exceed the block atlas");
static_assert(static_cast<int>(TextureTile::CoalBlockTexture) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Diamond and coal block textures exceed the block atlas");
static_assert(static_cast<int>(TextureTile::IronChainTexture) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Iron block textures exceed the block atlas");
static_assert(static_cast<int>(TextureTile::BlackConcretePowderTexture) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Concrete textures exceed the block atlas");

static_assert(static_cast<int>(TextureTile::MangrovePropaguleHanging) // MANGROVE_WOOD
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Mangrove texture tiles exceed the block atlas");

static_assert(static_cast<int>(TextureTile::OpenEyeblossom) // PALE_GARDEN
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Pale Garden texture tiles exceed the block atlas");

static_assert(static_cast<int>(TextureTile::CreakingHeartAwakeTop) // CREAKING_HEART
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Creaking Heart texture tiles exceed the block atlas");

static_assert(static_cast<int>(TextureTile::TurtleEggVeryCracked) // TURTLE_EGGS
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Turtle egg texture tiles exceed the block atlas");

static_assert(static_cast<int>(TextureTile::SmallDripleafSide) // LUSH_CAVES
                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Lush Caves texture tiles exceed the block atlas");
static_assert(static_cast<int>(TextureTile::ComposterSide) == 477 &&
                  static_cast<int>(TextureTile::ComposterReady) == 481 &&
                  static_cast<int>(TextureTile::ComposterReady) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Composter texture tiles must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::BlackstoneTopTexture) <
                  TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Blackstone texture tiles exceed the block atlas"); // BLACKSTONE
static_assert(static_cast<int>(TextureTile::TntSideTexture) == 611 &&
                  static_cast<int>(TextureTile::TntTopTexture) == 612 &&
                  static_cast<int>(TextureTile::TntBottomTexture) == 613 &&
                  static_cast<int>(TextureTile::TntFlashSideTexture) == 614 &&
                  static_cast<int>(TextureTile::TntFlashTopTexture) == 615 &&
                  static_cast<int>(TextureTile::TntFlashBottomTexture) == 616 &&
                  static_cast<int>(TextureTile::TntFlashBottomTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "TNT texture tiles must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::PrismarineTexture) == 617 &&
                  static_cast<int>(TextureTile::PrismarineBricksTexture) == 618 &&
                  static_cast<int>(TextureTile::DarkPrismarineTexture) == 619 &&
                  static_cast<int>(TextureTile::SeaLanternTexture) == 620 &&
                  static_cast<int>(TextureTile::SeaLanternTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Prismarine texture tiles must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::DeadTubeCoralBlock) == 629 &&
                  static_cast<int>(TextureTile::DeadHornCoralFan) == 643 &&
                  static_cast<int>(TextureTile::DeadHornCoralFan) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Dead coral tiles must match generate_atlas.py and fit the block atlas");
static_assert(static_cast<int>(TextureTile::ComparatorTexture) == 644 &&
                  static_cast<int>(TextureTile::ComparatorOnTexture) == 645 &&
                  static_cast<int>(TextureTile::ComparatorOnTexture) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Comparator textures must match generate_atlas.py and fit the block atlas");

static_assert(static_cast<int>(TextureTile::CryingObsidian) == 646 &&
                  static_cast<int>(TextureTile::CryingObsidian) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Crying obsidain texture tile must match generate_atlas.pt and fit the block atlas");
static_assert(static_cast<int>(TextureTile::QuartzBottom) == 647 &&
                  static_cast<int>(TextureTile::QuartzSide) == 648 &&
                  static_cast<int>(TextureTile::QuartzTop) == 649 &&
                  static_cast<int>(TextureTile::QuartzTop) <
                      TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,
              "Quartz block texture tiles must match generate_atlas.py and fit the block atlas");

Chunk::Chunk(int chunkX, int chunkZ) : x(chunkX), z(chunkZ) {
    // Plain green until the generator supplies the real biome colours.
    for (int i = 0; i < TintCells; ++i) {
        const std::size_t at = static_cast<std::size_t>(i) * 3;
        grassTint[at] = 0.57f;
        grassTint[at + 1] = 0.74f;
        grassTint[at + 2] = 0.35f;
        foliageTint[at] = 0.47f; // VANILLA_COLOR: plains foliage #77AB2F
        foliageTint[at + 1] = 0.67f;
        foliageTint[at + 2] = 0.18f;
        waterTint[at] = waterTint[at + 1] = waterTint[at + 2] = 1.0f; // WATER_TINT
    }
}

void Chunk::setTint(int localX, int localZ, const float* grass, const float* foliage) {
    if (localX < -1 || localX > Size || localZ < -1 || localZ > Size)
        return;
    const std::size_t at = static_cast<std::size_t>(tintIndex(localX, localZ));
    for (std::size_t i = 0; i < 3; ++i) {
        grassTint[at + i] = grass[i];
        foliageTint[at + i] = foliage[i];
    }
}

void Chunk::setWaterTint(int localX, int localZ, const float* water) { // WATER_TINT
    if (localX < -1 || localX > Size || localZ < -1 || localZ > Size)
        return;
    const std::size_t at = static_cast<std::size_t>(tintIndex(localX, localZ));
    for (std::size_t i = 0; i < 3; ++i)
        waterTint[at + i] = water[i];
}

Chunk::~Chunk() {
#if !defined(MINI_VOXEL_HEADLESS_TESTS)
    cancelPendingUpload(); // SLICED_UPLOAD
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
#endif
}

Block Chunk::get(int localX, int y, int localZ) const {
    if (localX < 0 || localX >= Size || y < 0 || y >= Height || localZ < 0 || localZ >= Size) {
        return Block::Air;
    }
    return blocks[index(localX, y, localZ)];
}

void Chunk::set(int localX, int y, int localZ, Block block) {
    if (localX < 0 || localX >= Size || y < 0 || y >= Height || localZ < 0 || localZ >= Size) {
        return;
    }
    blocks[index(localX, y, localZ)] = block;
}

TextureTile Chunk::textureForBlock(Block block, int face) {
    if (isLyingLog(block)) { // LYING_LOGS: end grain at the two ends
        const bool end = lyingAlongX(block) ? face < 2 : face >= 4;
        return textureForBlock(uprightLog(block),
                               static_cast<int>(end ? BlockFace::Top : BlockFace::Left));
    }
    if (isCandleBlock(block)) {
        const int offset = static_cast<int>(block) - static_cast<int>(Block::Candle);
        return static_cast<TextureTile>(static_cast<int>(TextureTile::CandleTexture) + offset);
    }
    if (block == Block::ShortDryGrass || block == Block::TallDryGrass ||
        block == Block::TallDryGrassTop)
        return TextureTile::ShortDryGrassTexture;
    if (isRailBlock(block)) {
        const int shape = railShape(block);
        switch (railKind(block)) {
        case RailKind::Normal:
            return shape >= 6 ? TextureTile::RailCornerTexture : TextureTile::RailTexture;
        case RailKind::Powered:
            return railPowered(block) ? TextureTile::PoweredRailOnTexture
                                      : TextureTile::PoweredRailTexture;
        case RailKind::Detector:
            return railPowered(block) ? TextureTile::DetectorRailOnTexture
                                      : TextureTile::DetectorRailTexture;
        case RailKind::Activator:
            return railPowered(block) ? TextureTile::ActivatorRailOnTexture
                                      : TextureTile::ActivatorRailTexture;
        }
    }
    // BAMBOO_JUNGLE
    if (block == Block::Bamboo)
        return TextureTile::BambooStalk;
    if (block == Block::BambooSmallLeaves)
        return TextureTile::BambooSmallLeaves;
    if (block == Block::BambooLargeLeaves)
        return TextureTile::BambooLargeLeaves;
    if (block == Block::BambooSapling)
        return TextureTile::BambooSapling;
    // REDSTONE_NOTE_DAYLIGHT: note block and daylight sensor. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4
    // -z, 5 +z.
    if (redstone::isCrafter(
            block)) { // CRAFTER: north = the mouth, south = the back, top = the grid
        const int crafterSide = redstone::crafterFacing(block);
        const bool lit = redstone::crafterTriggered(block);
        if (face == crafterSide)
            return TextureTile::CrafterNorth;
        if (face == (crafterSide ^ 1))
            return lit ? TextureTile::CrafterSouthTriggered : TextureTile::CrafterSouth;
        if (face == 2)
            return lit ? TextureTile::CrafterTopTriggered : TextureTile::CrafterTop;
        if (face == 3)
            return TextureTile::CrafterBottom;
        if (face <= 1)
            return lit ? TextureTile::CrafterEastTriggered : TextureTile::CrafterEast;
        return lit ? TextureTile::CrafterWestTriggered : TextureTile::CrafterWest;
    }
    if (block == Block::Basalt) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::BasaltTop;
        return TextureTile::BasaltSide;
    }
    if (redstone::isDispenser(
            block)) { // REDSTONE_DISPENSER: mouth on the facing side, furnace pictures elsewhere
        const int facing = redstone::dispenserFacing(block);
        const bool dropper = redstone::dispenserIsDropper(block);
        if (face == facing) {
            const bool vertical = facing == 2 || facing == 3;
            if (dropper)
                return vertical ? TextureTile::DropperFrontVerticalTexture
                                : TextureTile::DropperFrontTexture;
            return vertical ? TextureTile::DispenserFrontVerticalTexture
                            : TextureTile::DispenserFrontTexture;
        }
        return (face == 2 || face == 3) ? TextureTile::FurnaceTop : TextureTile::FurnaceSide;
    }
    // REDSTONE_OBSERVER_TARGET: observer (eye / back / sides) and target block. Faces: 0 -x, 1 +x,
    // 2 top, 3 bottom, 4 -z, 5 +z.
    if (redstone::isObserver(block)) {
        const int facing = redstone::observerFacing(block);
        if (face == facing)
            return TextureTile::ObserverFrontTexture;
        if (face == (facing ^ 1))
            return redstone::observerPowered(block) ? TextureTile::ObserverBackOnTexture
                                                    : TextureTile::ObserverBackTexture;
        return (face == 2 || face == 3) ? TextureTile::ObserverTopTexture
                                        : TextureTile::ObserverSideTexture;
    }
    if (redstone::isTargetBlock(block))
        return (face == 2 || face == 3) ? TextureTile::TargetTopTexture
                                        : TextureTile::TargetSideTexture;
    if (redstone::isComparator(block))
        return redstone::comparatorOutput(block) > 0 ? TextureTile::ComparatorOnTexture
                                                     : TextureTile::ComparatorTexture;
    if (redstone::isNoteBlock(block))
        return TextureTile::NoteBlockTexture;
    if (redstone::isDaylightSensor(block)) {
        if (face != 2)
            return TextureTile::DaylightSensorSideTexture;
        return redstone::daylightSensorInverted(block)
                   ? TextureTile::DaylightSensorInvertedTopTexture
                   : TextureTile::DaylightSensorTopTexture;
    }
    // REDSTONE_PISTON_RENDER: pistons. Faces: 0 -x, 1 +x, 2 top, 3 bottom, 4 -z, 5 +z.
    if (redstone::isPiston(block) || redstone::isPistonHead(block)) {
        static constexpr int frontFace[6] = {3, 2, 4,
                                             5, 0, 1}; // facing: down, up, north, south, west, east
        const int front = frontFace[redstone::pistonFacing(block) % 6];
        const bool sticky = redstone::pistonSticky(block);
        if (face == front) {
            if (redstone::pistonExtended(block))
                return TextureTile::PistonInnerTexture;
            return sticky ? TextureTile::PistonTopStickyTexture : TextureTile::PistonTopTexture;
        }
        if (redstone::isPiston(block) && face == (front ^ 1))
            return TextureTile::PistonBottomTexture;
        return TextureTile::PistonSideTexture;
    }
    if (redstone::isRedstoneDust(block))
        return TextureTile::RedstoneDustTexture;
    if (redstone::isRedstoneLever(block))
        return TextureTile::LeverTexture;
    if (block == Block::RedstoneLamp)
        return TextureTile::RedstoneLampTexture;
    if (block == Block::RedstoneLampLit)
        return TextureTile::RedstoneLampLitTexture;
    if (redstone::isRepeater(block))
        return redstone::repeaterPowered(block) ? TextureTile::RepeaterLitTexture
                                                : TextureTile::RepeaterTexture;
    if (redstone::isRedstoneTorch(block))
        return redstone::redstoneTorchLit(block) ? TextureTile::RedstoneTorchLitTexture
                                                 : TextureTile::RedstoneTorchOffTexture;
    if (redstone::isRedstoneButton(block))
        return static_cast<TextureTile>(static_cast<int>(TextureTile::OakButtonTexture) +
                                        static_cast<int>(redstone::buttonVariant(block)));
    if (redstone::isRedstonePressurePlate(block))
        return static_cast<TextureTile>(static_cast<int>(TextureTile::OakPressurePlateTexture) +
                                        static_cast<int>(redstone::pressurePlateVariant(block)));
    if (isTntBlock(block)) {
        const bool flashing = block == Block::TntFlashing;
        if (face == static_cast<int>(BlockFace::Top))
            return flashing ? TextureTile::TntFlashTopTexture : TextureTile::TntTopTexture;
        if (face == static_cast<int>(BlockFace::Bottom))
            return flashing ? TextureTile::TntFlashBottomTexture : TextureTile::TntBottomTexture;
        return flashing ? TextureTile::TntFlashSideTexture : TextureTile::TntSideTexture;
    }
    if (block == Block::Prismarine)
        return TextureTile::PrismarineTexture;
    if (block == Block::PrismarineBricks)
        return TextureTile::PrismarineBricksTexture;
    if (block == Block::DarkPrismarine)
        return TextureTile::DarkPrismarineTexture;
    if (block == Block::SeaLantern)
        return TextureTile::SeaLanternTexture;
    if (block >= Block::WhiteWool && block <= Block::BlackWool)
        return static_cast<TextureTile>(static_cast<int>(TextureTile::WhiteWoolTexture) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::WhiteWool));
    if (isCocoaBlock(block)) // COCOA
        return static_cast<TextureTile>(
            static_cast<int>(TextureTile::CocoaStage0Texture) + cocoaStage(block));
    if (block == Block::JungleSapling)
        return TextureTile::JungleSaplingTexture; // REDSTONE_NEW_SAPLINGS
    if (block == Block::AcaciaSapling)
        return TextureTile::AcaciaSaplingTexture;
    if (block >= Block::OakSapling && block <= Block::PaleOakSapling)
        return static_cast<TextureTile>(static_cast<int>(TextureTile::OakSaplingTexture) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::OakSapling));
    if (isStemBlock(block))
        return TextureTile::StemTexture; // MELON_STEMS
    if (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3)
        return static_cast<TextureTile>(static_cast<int>(TextureTile::BeetrootStage0) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::BeetrootStage0));
    if (isNetherWartCrop(block))
        return static_cast<TextureTile>(static_cast<int>(TextureTile::NetherWartStage0Texture) +
                                        std::min(cropGrowthStage(block), 2));
    if (block == Block::SmoothStone)
        return TextureTile::SmoothStoneTexture;
    if (block == Block::SmoothStoneSlab)
        return face == static_cast<int>(BlockFace::Top) ||
                       face == static_cast<int>(BlockFace::Bottom)
                   ? TextureTile::SmoothStoneTexture
                   : TextureTile::SmoothStoneSlabSide;
    if (block == Block::Pumpkin || block == Block::CarvedPumpkin || block == Block::JackOLantern) {
        if (block == Block::Pumpkin)
            return face == static_cast<int>(BlockFace::Top) ||
                           face == static_cast<int>(BlockFace::Bottom)
                       ? TextureTile::PumpkinTop
                       : TextureTile::PumpkinSide;
        return block == Block::CarvedPumpkin ? TextureTile::CarvedPumpkinTexture
                                             : TextureTile::JackOLanternTexture;
    }
    if (block == Block::BlastFurnace || block == Block::LitBlastFurnace || block == Block::Smoker ||
        block == Block::LitSmoker) {
        const bool blast = block == Block::BlastFurnace || block == Block::LitBlastFurnace;
        const bool lit = block == Block::LitBlastFurnace || block == Block::LitSmoker;
        if (face == static_cast<int>(BlockFace::Top))
            return blast ? TextureTile::BlastFurnaceTop : TextureTile::SmokerTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return blast ? TextureTile::BlastFurnaceTop : TextureTile::SmokerBottom;
        if (face == static_cast<int>(BlockFace::Front))
            return blast ? lit ? TextureTile::BlastFurnaceFrontOn : TextureTile::BlastFurnaceFront
                   : lit ? TextureTile::SmokerFrontOn
                         : TextureTile::SmokerFront;
        return blast ? TextureTile::BlastFurnaceSide : TextureTile::SmokerSide;
    }
    if (block == Block::FletchingTable)
        return face == static_cast<int>(BlockFace::Top)     ? TextureTile::FletchingTableTop
               : face == static_cast<int>(BlockFace::Front) ? TextureTile::FletchingTableFront
                                                            : TextureTile::FletchingTableSide;
    if (isBannerBlock(block)) // BANNER: particles and fallbacks show the cloth
        return static_cast<TextureTile>(static_cast<int>(TextureTile::WhiteWoolTexture) +
                                        bannerColor(block));
    if (isBellBlock(block)) // BELL
        return bellPartTile(BellPart::Body, face);
    if (isAnvilBlock(block)) { // ANVIL
        if (face != static_cast<int>(BlockFace::Top)) return TextureTile::AnvilSide;
        return anvilDamage(block) == 0   ? TextureTile::AnvilTop
               : anvilDamage(block) == 1 ? TextureTile::ChippedAnvilTop
                                         : TextureTile::DamagedAnvilTop;
    }
    if (block == Block::Grindstone)
        return face == static_cast<int>(BlockFace::Top) ? TextureTile::GrindstoneRound
                                                        : TextureTile::GrindstoneSide;
    if (block == Block::Loom)
        return face == static_cast<int>(BlockFace::Top)      ? TextureTile::LoomTop
               : face == static_cast<int>(BlockFace::Bottom) ? TextureTile::LoomBottom
               : face == static_cast<int>(BlockFace::Front)  ? TextureTile::LoomFront
                                                             : TextureTile::LoomSide;
    if (block == Block::Lectern)
        return face == static_cast<int>(BlockFace::Top)      ? TextureTile::LecternTop
               : face == static_cast<int>(BlockFace::Bottom) ? TextureTile::LecternBase
               : face == static_cast<int>(BlockFace::Front)  ? TextureTile::LecternFront
                                                             : TextureTile::LecternSides;
    if (isCauldron(block))
        return face == static_cast<int>(BlockFace::Top)      ? TextureTile::CauldronInner
               : face == static_cast<int>(BlockFace::Bottom) ? TextureTile::CauldronBottom
                                                             : TextureTile::CauldronSide;
    if (block == Block::Lantern)
        return TextureTile::LanternTexture;
    if (block == Block::OxidizedCopperLantern)
        return TextureTile::OxidizedCopperLanternTexture;
    if (block == Block::Bookshelf)
        return TextureTile::BookshelfTexture;
    if (block == Block::EnchantingTable) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::EnchantingTableTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::EnchantingTableBottom;
        return TextureTile::EnchantingTableSide;
    }
    if (block == Block::Obsidian)
        return TextureTile::ObsidianTexture;
    if (block == Block::CryingObsidian)
        return TextureTile::CryingObsidian;
    if (block == Block::QuartzBlock) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::QuartzTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::QuartzBottom;
        return TextureTile::QuartzSide;
    }
    if (block == Block::PolishedBlackstoneBricks)
        return TextureTile::PolishedBlackstoneBricks;
    if (block == Block::Netherrack)
        return TextureTile::NetherrackTexture;
    if (block == Block::Blackstone) {
        return (face == 2 || face == 3) ? TextureTile::BlackstoneTopTexture
                                        : TextureTile::BlackstoneSideTexture;
    }
    if (block == Block::NetherPortalX || block == Block::NetherPortalZ) {
        return TextureTile::NetherPortalTexture;
    }
    // LUSH_CAVES
    if (block == Block::MossBlock)
        return TextureTile::MossBlock;
    if (block == Block::MossCarpet)
        return TextureTile::MossCarpet;
    if (block == Block::RootedDirt)
        return TextureTile::RootedDirt;
    if (block == Block::HangingRoots)
        return TextureTile::HangingRoots;
    if (block == Block::Azalea)
        return TextureTile::AzaleaSide;
    if (block == Block::FloweringAzalea)
        return TextureTile::FloweringAzaleaSide;
    if (block == Block::AzaleaLeaves)
        return TextureTile::AzaleaLeaves;
    if (block == Block::FloweringAzaleaLeaves)
        return TextureTile::FloweringAzaleaLeaves;
    if (block == Block::CaveVines)
        return TextureTile::CaveVines;
    if (block == Block::CaveVinesLit)
        return TextureTile::CaveVinesLit;
    if (block == Block::CaveVinesPlant)
        return TextureTile::CaveVinesPlant;
    if (block == Block::CaveVinesPlantLit)
        return TextureTile::CaveVinesPlantLit;
    if (block == Block::SporeBlossom)
        return TextureTile::SporeBlossom;
    if (block == Block::BigDripleaf)
        return TextureTile::BigDripleafTop;
    if (block == Block::BigDripleafTilted)
        return TextureTile::BigDripleafTop; // LUSH_PHASE3
    if (block == Block::BigDripleafStem)
        return TextureTile::BigDripleafStem;
    if (block == Block::SmallDripleaf)
        return TextureTile::SmallDripleafStemBottom;
    if (block == Block::SmallDripleafTop)
        return TextureTile::SmallDripleafSide;
    if (isShapedFamilyBlock(block)) { // SHAPED_BLOCKS: the texture of the material
        const ShapedFamily& family = shapedFamilyOf(block);
        return family.woodType >= 0 ? woodPlanksTile(family.woodType)
                                    : textureForBlock(family.source, face);
    }
    if (block == Block::MangroveLog || block == Block::StrippedMangroveLog // MANGROVE_WOOD
        || block == Block::MangroveRoots || block == Block::MuddyMangroveRoots) {
        const bool endGrain =
            face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::MangroveLog) {
            return endGrain ? TextureTile::MangroveLogTop : TextureTile::MangroveLogSide;
        }
        if (block == Block::StrippedMangroveLog) {
            return endGrain ? TextureTile::StrippedMangroveLogTop
                            : TextureTile::StrippedMangroveLogSide;
        }
        if (block == Block::MangroveRoots) {
            return endGrain ? TextureTile::MangroveRootsTop : TextureTile::MangroveRootsSide;
        }
        return endGrain ? TextureTile::MuddyMangroveRootsTop : TextureTile::MuddyMangroveRootsSide;
    }
    if (block == Block::MangroveLeaves)
        return TextureTile::MangroveLeaves;
    if (block == Block::MangrovePropagule)
        return TextureTile::MangrovePropaguleHanging;
    if (block == Block::CreakingHeart || block == Block::CreakingHeartDormant ||
        block == Block::CreakingHeartAwake) { // CREAKING_HEART
        const bool endGrain =
            face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::CreakingHeartAwake) {
            return endGrain ? TextureTile::CreakingHeartAwakeTop
                            : TextureTile::CreakingHeartAwakeSide;
        }
        if (block == Block::CreakingHeartDormant) {
            return endGrain ? TextureTile::CreakingHeartDormantTop
                            : TextureTile::CreakingHeartDormantSide;
        }
        return endGrain ? TextureTile::CreakingHeartTop : TextureTile::CreakingHeartSide;
    }
    // PALE_OAK_WOOD: bark on every face (the side texture of the log)
    if (block == Block::PaleOakWood)
        return TextureTile::PaleOakLogSide;
    if (block == Block::StrippedPaleOakWood)
        return TextureTile::StrippedPaleOakLogSide;
    if (block == Block::PaleOakLog || block == Block::StrippedPaleOakLog) { // PALE_GARDEN
        const bool endGrain =
            face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::PaleOakLog) {
            return endGrain ? TextureTile::PaleOakLogTop : TextureTile::PaleOakLogSide;
        }
        return endGrain ? TextureTile::StrippedPaleOakLogTop : TextureTile::StrippedPaleOakLogSide;
    }
    if (block == Block::PaleOakLeaves)
        return TextureTile::PaleOakLeaves;
    if (block == Block::PaleMossBlock)
        return TextureTile::PaleMossBlock;
    if (block == Block::PaleMossCarpet)
        return TextureTile::PaleMossCarpet;
    if (block == Block::PaleHangingMoss)
        return TextureTile::PaleHangingMoss;
    if (block == Block::PaleHangingMossTip)
        return TextureTile::PaleHangingMossTip;
    if (block == Block::ClosedEyeblossom)
        return TextureTile::ClosedEyeblossom;
    if (block == Block::OpenEyeblossom)
        return TextureTile::OpenEyeblossom;
    if (isStrippedLogBlock(block)) {
        int species = static_cast<int>(block) - static_cast<int>(Block::StrippedOakLog);
        const bool endGrain =
            face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
        return static_cast<TextureTile>(static_cast<int>(TextureTile::StrippedOakLogSide) +
                                        species * 2 + (endGrain ? 1 : 0));
    }
    if (block == Block::Grass) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::GrassTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::Dirt;
        return TextureTile::GrassSide;
    }
    if (block == Block::Dirt)
        return TextureTile::Dirt;
    if (block == Block::DirtPath) {
        return face == static_cast<int>(BlockFace::Top) ? TextureTile::DirtPath : TextureTile::Dirt;
    }
    if (isFarmlandBlock(block)) {
        if (face != static_cast<int>(BlockFace::Top))
            return TextureTile::Dirt;
        return block == Block::MoistFarmland ? TextureTile::MoistFarmland : TextureTile::Farmland;
    }
    if (isWheatCrop(block)) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::WheatStage0) +
                                        cropGrowthStage(block));
    }
    if (isCarrotCrop(block)) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::CarrotStage0) +
                                        cropGrowthStage(block) / 2);
    }
    if (isPotatoCrop(block)) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::PotatoStage0) +
                                        cropGrowthStage(block) / 2);
    }
    // SLIME_LOOT
    if (block == Block::SlimeBlock)
        return TextureTile::SlimeBlock;
    if (block == Block::OchreFroglight) {
        return (face == static_cast<int>(BlockFace::Top) ||
                face == static_cast<int>(BlockFace::Bottom))
                   ? TextureTile::OchreFroglightTop
                   : TextureTile::OchreFroglightSide;
    }
    if (block == Block::PearlescentFroglight) {
        return (face == static_cast<int>(BlockFace::Top) ||
                face == static_cast<int>(BlockFace::Bottom))
                   ? TextureTile::PearlescentFroglightTop
                   : TextureTile::PearlescentFroglightSide;
    }
    if (block == Block::VerdantFroglight) {
        return (face == static_cast<int>(BlockFace::Top) ||
                face == static_cast<int>(BlockFace::Bottom))
                   ? TextureTile::VerdantFroglightTop
                   : TextureTile::VerdantFroglightSide;
    }
    // HAY_BALE
    if (block == Block::HayBlock) {
        return (face == static_cast<int>(BlockFace::Top) ||
                face == static_cast<int>(BlockFace::Bottom))
                   ? TextureTile::HayBlockTop
                   : TextureTile::HayBlockSide;
    }
    if (block == Block::Cactus) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::CactusTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::CactusBottom;
        return TextureTile::CactusSide;
    }
    if (block == Block::Stone)
        return TextureTile::Stone;
    if (block == Block::StoneBricks)
        return TextureTile::StoneBricks;
    if (block == Block::ChiseledStoneBricks)
        return TextureTile::ChiseledStoneBricks;
    if (block == Block::ChiseledSandstone)
        return TextureTile::ChiseledSandstoneTexture;
    if (block == Block::CutSandstone)
        return TextureTile::CutSandstoneTexture;
    if (block == Block::SmoothSandstone)
        return TextureTile::SandstoneTop;
    if (block == Block::ChiseledRedSandstone)
        return TextureTile::ChiseledRedSandstoneTexture;
    if (block == Block::CutRedSandstone)
        return TextureTile::CutRedSandstoneTexture;
    if (block == Block::CobbledDeepslate)
        return TextureTile::CobbledDeepslateTexture;
    if (block == Block::ChiseledDeepslate)
        return TextureTile::ChiseledDeepslateTexture;
    if (block == Block::PolishedDeepslate)
        return TextureTile::PolishedDeepslateTexture;
    if (block == Block::DeepslateBricks)
        return TextureTile::DeepslateBricksTexture;
    if (block == Block::CrackedDeepslateBricks)
        return TextureTile::CrackedDeepslateBricksTexture;
    if (block == Block::DeepslateTiles)
        return TextureTile::DeepslateTilesTexture;
    if (block == Block::CrackedDeepslateTiles)
        return TextureTile::CrackedDeepslateTilesTexture;
    if (block == Block::PolishedGranite)
        return TextureTile::PolishedGraniteTexture;
    if (block == Block::PolishedAndesite)
        return TextureTile::PolishedAndesiteTexture;
    if (block == Block::PolishedDiorite)
        return TextureTile::PolishedDioriteTexture;
    if (block == Block::ChiseledTuff)
        return TextureTile::ChiseledTuffTexture;
    if (block == Block::PolishedTuff)
        return TextureTile::PolishedTuffTexture;
    if (block == Block::TuffBricks)
        return TextureTile::TuffBricksTexture;
    if (block == Block::ChiseledTuffBricks)
        return TextureTile::ChiseledTuffBricksTexture;
    if (block == Block::BlueIce)
        return TextureTile::BlueIceTexture;
    if (block == Block::PackedIce)
        return TextureTile::PackedIceTexture;
    if (block == Block::PowderSnow)
        return TextureTile::PowderSnowTexture;
    if (block == Block::RawCopperBlock)
        return TextureTile::RawCopperBlockTexture;
    if (block == Block::RedstoneBlock)
        return TextureTile::RedstoneBlockTexture;
    if (block == Block::LapisBlock)
        return TextureTile::LapisBlockTexture;
    if (block == Block::Torch || isWallTorch(block))
        return TextureTile::TorchTexture;
    if (block >= Block::CopperGrate && block <= Block::OxidizedCopperGrate) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::CopperGrateTexture) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::CopperGrate));
    }
    if (block == Block::Deepslate)
        return TextureTile::Deepslate;
    if (block == Block::Sand)
        return TextureTile::Sand;
    if (block == Block::BirchPlanks)
        return TextureTile::BirchPlanks;
    if (block == Block::MudBrick)
        return TextureTile::MudBrick;
    if (block == Block::LeafLitter)
        return TextureTile::LeafLitter;
    if (block == Block::Bush)
        return TextureTile::Bush;
    if (redstone::isBeeNest(block)) { // BEE_NEST_HONEY: the honey face shows at level 5
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::BeeNestTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::BeeNestBottom;
        if (face != static_cast<int>(BlockFace::Front))
            return TextureTile::BeeNestSide;
        return redstone::beeNestHoneyLevel(block) >= 5 ? TextureTile::BeeNestFrontHoney
                                                       : TextureTile::BeeNestFront;
    }
    if (block == Block::CactusFlower)
        return TextureTile::CactusFlower;
    if (block == Block::FireflyBush)
        return TextureTile::FireflyBush;
    if (block == Block::SugarCane)
        return TextureTile::SugarCane;
    if (block == Block::SweetBerryBush0)
        return TextureTile::SweetBerryBush0;
    if (block == Block::SweetBerryBush1)
        return TextureTile::SweetBerryBush1;
    if (block == Block::SweetBerryBush2)
        return TextureTile::SweetBerryBush2;
    if (block == Block::SweetBerryBush3)
        return TextureTile::SweetBerryBush3;
    if (block == Block::Wildflowers)
        return TextureTile::Wildflowers;
    if (block == Block::RedMushroom)
        return TextureTile::RedMushroom;
    if (block == Block::BrownMushroom)
        return TextureTile::BrownMushroom;
    if (block == Block::DarkOakLog) {
        return face == static_cast<int>(BlockFace::Top) ||
                       face == static_cast<int>(BlockFace::Bottom)
                   ? TextureTile::DarkOakLogTop
                   : TextureTile::DarkOakLogSide;
    }
    if (block == Block::DarkOakLeaves)
        return TextureTile::DarkOakLeaves;
    if (block == Block::DarkOakPlanks)
        return TextureTile::DarkOakPlanks;
    if (block == Block::OakPlanks) // OAK_PLANKS
        return TextureTile::OakPlanks;
    if (isExtraPlanksBlock(block)) { // WOOD_DOORS
        return static_cast<TextureTile>(static_cast<int>(TextureTile::SprucePlanks) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::SprucePlanks));
    }
    if (block == Block::BrownMushroomBlock)
        return TextureTile::BrownMushroomBlock;
    if (block == Block::RedMushroomBlock)
        return TextureTile::RedMushroomBlock;
    if (block == Block::MushroomStem)
        return TextureTile::MushroomStem;
    if (block == Block::MushroomBlockInside)
        return TextureTile::MushroomBlockInside;
    if (block == Block::Wood) {
        return face == static_cast<int>(BlockFace::Top) ||
                       face == static_cast<int>(BlockFace::Bottom)
                   ? TextureTile::WoodTop
                   : TextureTile::WoodSide;
    }
    if (block == Block::CraftingTable) {
        if (face == static_cast<int>(BlockFace::Top)) {
            return TextureTile::CraftingTableTop;
        }
        if (face == static_cast<int>(BlockFace::Front)) {
            return TextureTile::CraftingTableFront;
        }
        return TextureTile::CraftingTableSide;
    }
    if (block == Block::CartographyTable) { // CARTOGRAPHY_TABLE
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::CartographyTableTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::DarkOakPlanks;
        if (face == static_cast<int>(BlockFace::Front))
            return TextureTile::CartographyTableSide1;
        if (face == static_cast<int>(BlockFace::Left))
            return TextureTile::CartographyTableSide2;
        return TextureTile::CartographyTableSide3; // right and back
    }
    if (isComposterBlock(block)) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::ComposterTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::ComposterBottom;
        return TextureTile::ComposterSide;
    }
    if (isBarrelBlock(block)) {
        if (face == static_cast<int>(BlockFace::Top)) {
            return block == Block::BarrelOpen ? TextureTile::BarrelTopOpen : TextureTile::BarrelTop;
        }
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::BarrelBottom;
        return TextureTile::BarrelSide;
    }
    if (block == Block::SmithingTable) {   // SMITHING_TABLE
        if (face == static_cast<int>(BlockFace::Top)) return TextureTile::SmithingTableTop;
        if (face == static_cast<int>(BlockFace::Bottom)) return TextureTile::SmithingTableBottom;
        if (face == static_cast<int>(BlockFace::Front)) return TextureTile::SmithingTableFront;
        return TextureTile::SmithingTableSide;
    }
    if (block == Block::Stonecutter) {
        if (face == static_cast<int>(BlockFace::Top)) {
            return TextureTile::StonecutterTop;
        }
        if (face == static_cast<int>(BlockFace::Bottom)) {
            return TextureTile::StonecutterBottom;
        }
        return TextureTile::StonecutterSide;
    }
    if (block == Block::JungleLog || block == Block::AcaciaLog) {
        const bool endGrain =
            face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::JungleLog) {
            return endGrain ? TextureTile::JungleLogTop : TextureTile::JungleLogSide;
        }
        return endGrain ? TextureTile::AcaciaLogTop : TextureTile::AcaciaLogSide;
    }
    if (block == Block::JungleLeaves)
        return TextureTile::JungleLeaves;
    if (block == Block::AcaciaLeaves)
        return TextureTile::AcaciaLeaves;
    if (block == Block::Cobblestone)
        return TextureTile::Cobblestone;
    if (block == Block::CoalOre)
        return TextureTile::CoalOre;
    if (block == Block::IronOre)
        return TextureTile::IronOre;
    if (block == Block::DeepslateCoalOre)
        return TextureTile::DeepslateCoalOre;
    if (block == Block::DeepslateIronOre)
        return TextureTile::DeepslateIronOre;
    if (block == Block::Gravel)
        return TextureTile::Gravel;
    if (block == Block::DiamondOre)
        return TextureTile::DiamondOre;
    if (block == Block::DeepslateDiamondOre)
        return TextureTile::DeepslateDiamondOre;
    if (block == Block::CopperOre)
        return TextureTile::CopperOre;
    if (block == Block::DeepslateCopperOre)
        return TextureTile::DeepslateCopperOre;
    if (block == Block::GoldOre)
        return TextureTile::GoldOre;
    if (block == Block::DeepslateGoldOre)
        return TextureTile::DeepslateGoldOre;
    if (block == Block::Granite)
        return TextureTile::Granite;
    if (block == Block::Diorite)
        return TextureTile::Diorite;
    if (block == Block::Andesite)
        return TextureTile::Andesite;
    if (block == Block::Tuff)
        return TextureTile::Tuff;
    if (block == Block::Melon) {
        return face == static_cast<int>(BlockFace::Top) ||
                       face == static_cast<int>(BlockFace::Bottom)
                   ? TextureTile::MelonTop
                   : TextureTile::MelonSide;
    }
    if (block == Block::LapisOre)
        return TextureTile::LapisOre;
    if (block == Block::DeepslateLapisOre)
        return TextureTile::DeepslateLapisOre;
    if (block == Block::RedstoneOre)
        return TextureTile::RedstoneOre;
    if (block == Block::DeepslateRedstoneOre)
        return TextureTile::DeepslateRedstoneOre;
    if (block == Block::Bedrock)
        return TextureTile::Bedrock;
    if (redstone::isTrappedChest(block)) { // TRAPPED_CHEST_TEXTURES
        if (face == static_cast<int>(BlockFace::Top) ||
            face == static_cast<int>(BlockFace::Bottom)) {
            return TextureTile::TrappedChestTop;
        }
        return face == static_cast<int>(BlockFace::Front) ? TextureTile::TrappedChestFront
                                                          : TextureTile::TrappedChestSide;
    }
    if (block == Block::Chest) {
        if (face == static_cast<int>(BlockFace::Top) ||
            face == static_cast<int>(BlockFace::Bottom)) {
            return TextureTile::ChestTop;
        }
        return face == static_cast<int>(BlockFace::Front) ? TextureTile::ChestFront
                                                          : TextureTile::ChestSide;
    }
    if (block == Block::Glass)
        return TextureTile::Glass;
    if (block == Block::Furnace || block == Block::LitFurnace) {
        if (face == static_cast<int>(BlockFace::Top) ||
            face == static_cast<int>(BlockFace::Bottom)) {
            return TextureTile::FurnaceTop;
        }
        if (face == static_cast<int>(BlockFace::Front)) {
            return block == Block::LitFurnace ? TextureTile::FurnaceFrontOn
                                              : TextureTile::FurnaceFront;
        }
        return TextureTile::FurnaceSide;
    }
    if (block == Block::ShortGrass)
        return TextureTile::ShortGrass;
    if (block == Block::TallGrass)
        return TextureTile::TallGrassBottom;
    if (block == Block::TallGrassTop)
        return TextureTile::TallGrassTop;
    if (block == Block::Dandelion)
        return TextureTile::Dandelion;
    if (block == Block::Poppy)
        return TextureTile::Poppy;
    if (block == Block::Fern)
        return TextureTile::Fern;
    if (block == Block::DeadBush)
        return TextureTile::DeadBush;
    if (block == Block::AzureBluet)
        return TextureTile::AzureBluet;
    if (block == Block::OxeyeDaisy)
        return TextureTile::OxeyeDaisy;
    if (block == Block::Cornflower)
        return TextureTile::Cornflower;
    if (block == Block::BlueOrchid)
        return TextureTile::BlueOrchid; // BLUE_ORCHID
    if (block == Block::RedTulip)
        return TextureTile::RedTulip;
    if (block == Block::Allium)
        return TextureTile::Allium;
    if (block == Block::Snow)
        return TextureTile::SnowBlock;
    if (block == Block::SnowyGrass) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::SnowBlock;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::Dirt;
        return TextureTile::SnowyGrassSide;
    }
    if (block == Block::Podzol) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::PodzolTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::Dirt;
        return TextureTile::PodzolSide;
    }
    if (block == Block::Mycelium) { // MUSHROOM_FIELDS
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::MyceliumTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::Dirt;
        return TextureTile::MyceliumSide;
    }
// OVERWORLD_FULL_BLOCKS_TEXTURES
    if (block == Block::EmeraldOre)
        return TextureTile::EmeraldOreTexture;
    if (block == Block::DeepslateEmeraldOre)
        return TextureTile::DeepslateEmeraldOreTexture;
    if (block == Block::EmeraldBlock)
        return TextureTile::EmeraldBlockTexture;
    if (block == Block::RawGoldBlock)
        return TextureTile::RawGoldBlockTexture;
    if (block == Block::SmoothRedSandstone)
        return TextureTile::SmoothRedSandstoneTexture;
    if (block == Block::InfestedStone)
        return TextureTile::InfestedStoneTexture;
    if (block == Block::InfestedCobblestone)
        return TextureTile::InfestedCobblestoneTexture;
    if (block == Block::InfestedStoneBricks)
        return TextureTile::InfestedStoneBricksTexture;
    if (block == Block::InfestedMossyStoneBricks)
        return TextureTile::InfestedMossyStoneBricksTexture;
    if (block == Block::InfestedCrackedStoneBricks)
        return TextureTile::InfestedCrackedStoneBricksTexture;
    if (block == Block::InfestedChiseledStoneBricks)
        return TextureTile::InfestedChiseledStoneBricksTexture;
    if (block == Block::InfestedDeepslate)
        return TextureTile::InfestedDeepslateTexture;

    if (block == Block::OakWood || block == Block::SpruceWood || block == Block::BirchWood ||
        block == Block::JungleWood || block == Block::DarkOakWood || block == Block::MangroveWood ||
        block == Block::CherryWood || block == Block::BambooBlock) {
        const bool endGrain = face == static_cast<int>(BlockFace::Top) ||
                              face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::OakWood)
            return endGrain ? TextureTile::OakWoodTop : TextureTile::OakWoodSide;
        if (block == Block::SpruceWood)
            return endGrain ? TextureTile::SpruceWoodTop : TextureTile::SpruceWoodSide;
        if (block == Block::BirchWood)
            return endGrain ? TextureTile::BirchWoodTop : TextureTile::BirchWoodSide;
        if (block == Block::JungleWood)
            return endGrain ? TextureTile::JungleWoodTop : TextureTile::JungleWoodSide;
        if (block == Block::DarkOakWood)
            return endGrain ? TextureTile::DarkOakWoodTop : TextureTile::DarkOakWoodSide;
        if (block == Block::MangroveWood)
            return endGrain ? TextureTile::MangroveWoodTop : TextureTile::MangroveWoodSide;
        if (block == Block::CherryWood)
            return endGrain ? TextureTile::CherryWoodTop : TextureTile::CherryWoodSide;
        return endGrain ? TextureTile::BambooBlockTop : TextureTile::BambooBlockSide;
    }

    if (block == Block::StrippedBambooBlock || block == Block::StrippedOakWood ||
        block == Block::StrippedSpruceWood || block == Block::StrippedBirchWood ||
        block == Block::StrippedJungleWood || block == Block::StrippedDarkOakWood ||
        block == Block::StrippedMangroveWood || block == Block::StrippedCherryWood) {
        const bool endGrain = face == static_cast<int>(BlockFace::Top) ||
                              face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::StrippedBambooBlock)
            return endGrain ? TextureTile::StrippedBambooBlockTop
                            : TextureTile::StrippedBambooBlockSide;
        if (block == Block::StrippedOakWood)
            return endGrain ? TextureTile::StrippedOakWoodTop : TextureTile::StrippedOakWoodSide;
        if (block == Block::StrippedSpruceWood)
            return endGrain ? TextureTile::StrippedSpruceWoodTop
                            : TextureTile::StrippedSpruceWoodSide;
        if (block == Block::StrippedBirchWood)
            return endGrain ? TextureTile::StrippedBirchWoodTop
                            : TextureTile::StrippedBirchWoodSide;
        if (block == Block::StrippedJungleWood)
            return endGrain ? TextureTile::StrippedJungleWoodTop
                            : TextureTile::StrippedJungleWoodSide;
        if (block == Block::StrippedDarkOakWood)
            return endGrain ? TextureTile::StrippedDarkOakWoodTop
                            : TextureTile::StrippedDarkOakWoodSide;
        if (block == Block::StrippedMangroveWood)
            return endGrain ? TextureTile::StrippedMangroveWoodTop
                            : TextureTile::StrippedMangroveWoodSide;
        return endGrain ? TextureTile::StrippedCherryWoodTop : TextureTile::StrippedCherryWoodSide;
    }

    if (block == Block::Jukebox) {
        return (face == static_cast<int>(BlockFace::Top) ||
                face == static_cast<int>(BlockFace::Bottom))
                   ? TextureTile::JukeboxTop
                   : TextureTile::JukeboxSide;
    }
    if (block == Block::Lodestone) {
        return (face == static_cast<int>(BlockFace::Top) ||
                face == static_cast<int>(BlockFace::Bottom))
                   ? TextureTile::LodestoneTop
                   : TextureTile::LodestoneSide;
    }
    if (block == Block::CoarseDirt)
        return TextureTile::CoarseDirt;
    if (block == Block::SpruceLog || block == Block::BirchLog || block == Block::CherryLog) {
        const bool endGrain =
            face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
        if (block == Block::SpruceLog) {
            return endGrain ? TextureTile::SpruceLogTop : TextureTile::SpruceLogSide;
        }
        if (block == Block::BirchLog) {
            return endGrain ? TextureTile::BirchLogTop : TextureTile::BirchLogSide;
        }
        return endGrain ? TextureTile::CherryLogTop : TextureTile::CherryLogSide;
    }
    if (block == Block::SpruceLeaves)
        return TextureTile::SpruceLeaves;
    if (block == Block::BirchLeaves)
        return TextureTile::BirchLeaves;
    if (block == Block::CherryLeaves)
        return TextureTile::CherryLeaves;
    if (block == Block::Sandstone) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::SandstoneTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::SandstoneBottom;
        return TextureTile::Sandstone;
    }
    if (block == Block::RedSandstone) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::RedSandstoneTopTexture;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::RedSandstoneBottomTexture;
        return TextureTile::RedSandstoneTexture;
    }
    if (block == Block::RedSand)
        return TextureTile::RedSand;
    if (block == Block::Terracotta)
        return TextureTile::Terracotta;
    if (block == Block::OrangeTerracotta)
        return TextureTile::OrangeTerracotta;
    if (block == Block::YellowTerracotta)
        return TextureTile::YellowTerracotta;
    if (block == Block::WhiteTerracotta)
        return TextureTile::WhiteTerracotta;
    if (block == Block::RedTerracotta)
        return TextureTile::RedTerracotta;
    if (block == Block::BrownTerracotta)
        return TextureTile::BrownTerracotta;
    if (block == Block::LightGrayTerracotta)
        return TextureTile::LightGrayTerracotta;
    if (block == Block::MagentaTerracotta)
        return TextureTile::MagentaTerracottaTexture;
    if (block == Block::LightBlueTerracotta)
        return TextureTile::LightBlueTerracottaTexture;
    if (block == Block::LimeTerracotta)
        return TextureTile::LimeTerracottaTexture;
    if (block == Block::PinkTerracotta)
        return TextureTile::PinkTerracottaTexture;
    if (block == Block::GrayTerracotta)
        return TextureTile::GrayTerracottaTexture;
    if (block == Block::CyanTerracotta)
        return TextureTile::CyanTerracottaTexture;
    if (block == Block::PurpleTerracotta)
        return TextureTile::PurpleTerracottaTexture;
    if (block == Block::BlueTerracotta)
        return TextureTile::BlueTerracottaTexture;
    if (block == Block::GreenTerracotta)
        return TextureTile::GreenTerracottaTexture;
    if (block == Block::BlackTerracotta)
        return TextureTile::BlackTerracottaTexture;
    if (block >= Block::WhiteGlazedTerracotta && block <= Block::BlackGlazedTerracotta) {
        return static_cast<TextureTile>(
            static_cast<int>(TextureTile::WhiteGlazedTerracottaTexture) + static_cast<int>(block) -
            static_cast<int>(Block::WhiteGlazedTerracotta));
    }
    // BIOME_EXPANSION_V9
    if (block == Block::MossyCobblestone)
        return TextureTile::MossyCobblestone;
    if (block == Block::LargeFern)
        return TextureTile::LargeFernBottom;
    if (block == Block::LargeFernTop)
        return TextureTile::LargeFernTop;
    if (block == Block::LilyOfTheValley)
        return TextureTile::LilyOfTheValley;
    if (block == Block::PinkTulip)
        return TextureTile::PinkTulip;
    if (block == Block::OrangeTulip)
        return TextureTile::OrangeTulip;
    if (block == Block::WhiteTulip)
        return TextureTile::WhiteTulip;
    if (block == Block::Lilac)
        return TextureTile::LilacBottom;
    if (block == Block::LilacTop)
        return TextureTile::LilacTop;
    if (block == Block::Peony)
        return TextureTile::PeonyBottom;
    if (block == Block::PeonyTop)
        return TextureTile::PeonyTop;
    if (block == Block::RoseBush)
        return TextureTile::RoseBushBottom;
    if (block == Block::RoseBushTop)
        return TextureTile::RoseBushTop;
    if (block == Block::Sunflower)
        return TextureTile::SunflowerBottom;
    if (block == Block::SunflowerTop)
        return TextureTile::SunflowerTop;
    if (block == Block::SnowLayer)
        return TextureTile::SnowBlock; // BIOME_SNOW_LAYER
    if (block == Block::Seagrass)
        return TextureTile::Seagrass; // SEAGRASS
    if (block == Block::TallSeagrass)
        return TextureTile::TallSeagrassBottom;
    if (block == Block::TallSeagrassTop)
        return TextureTile::TallSeagrassTop;
    if (block == Block::Fire)
        return TextureTile::Fire; // FIRE
    if (isBedBlock(block))
        return bedFaceTile(block, face);
    if (block == Block::Water)
        return TextureTile::Water;
    if (isFlowingWater(block))
        return TextureTile::WaterFlow; // WATER_TILE
    // DRIPSTONE
    if (block == Block::PointedDripstoneUpTip)
        return TextureTile::PointedDripstoneUpTip;
    if (block == Block::PointedDripstoneUpFrustum)
        return TextureTile::PointedDripstoneUpFrustum;
    if (block == Block::PointedDripstoneDownTip)
        return TextureTile::PointedDripstoneDownTip;
    if (block == Block::PointedDripstoneDownFrustum)
        return TextureTile::PointedDripstoneDownFrustum;
    if (block == Block::DripstoneBlock)
        return TextureTile::DripstoneBlock;
    if (block == Block::LilyPad)
        return TextureTile::LilyPad;
    if (block == Block::Vine)
        return TextureTile::Vine;
    if (block == Block::Ice)
        return TextureTile::Ice;
    // DRIPSTONE_V2
    if (block == Block::PointedDripstoneUpTipMerge)
        return TextureTile::PointedDripstoneUpTipMerge;
    if (block == Block::PointedDripstoneUpMiddle)
        return TextureTile::PointedDripstoneUpMiddle;
    if (block == Block::PointedDripstoneUpBase)
        return TextureTile::PointedDripstoneUpBase;
    if (block == Block::PointedDripstoneDownTipMerge)
        return TextureTile::PointedDripstoneDownTipMerge;
    if (block == Block::PointedDripstoneDownMiddle)
        return TextureTile::PointedDripstoneDownMiddle;
    if (block == Block::PointedDripstoneDownBase)
        return TextureTile::PointedDripstoneDownBase;
    // GEODES
    if (block == Block::AmethystBlock)
        return TextureTile::AmethystBlock;
    if (block == Block::BuddingAmethyst)
        return TextureTile::BuddingAmethyst;
    if (block == Block::Calcite)
        return TextureTile::Calcite;
    if (block == Block::SmoothBasalt)
        return TextureTile::SmoothBasalt;
    if (block == Block::SmallAmethystBud)
        return TextureTile::SmallAmethystBud;
    if (block == Block::MediumAmethystBud)
        return TextureTile::MediumAmethystBud;
    if (block == Block::LargeAmethystBud)
        return TextureTile::LargeAmethystBud;
    if (block == Block::AmethystCluster)
        return TextureTile::AmethystCluster;
    if (block == Block::CrackedPolishedBlackStoneBrick)
        return TextureTile::PolishedBlackstoneBricks;
    if (block == Block::GoldBlock)
        return TextureTile::GoldBlock;
    if (block == Block::BoneBlock){
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::BoneBlockTop;
    return TextureTile::BoneBlockSide;
    if (block == Block::GildedBlackstone)
        return TextureTile::GildedBlackstone;
    }
    if (block == Block::PackedMud)
        return TextureTile::PackedMud;

    if (block == Block::SouldSand)
        return TextureTile::SoulSand;

    if (block == Block::ReinforcedDeepslate){
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::ReinforcedDeepslateBottom;
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::ReinforcedDeepslateTop;
        return TextureTile::ReinforcedDeepslateSide;
    }

    if (block == Block::glowstone)
        return TextureTile::glowstone;

    if (block == Block::CrackedStoneBrick)
        return TextureTile::CrakedStoneBrick;

    if (block == Block::MossyStoneBrick)
        return TextureTile::MossyStoneBrick;

    if (block == Block::PolishedBasalt){
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::PolishedBasaltTop;
        return TextureTile::PolishedBasaltSide;
    }

    if (block == Block::ChiseldPolishedBlackstone)
        return TextureTile::ChiseledPolishedBlackstone;

    if (block == Block::WaxedCopperBlock)
        return TextureTile::WaxedCopperBlock;

    if (block == Block::WaxedOxidizedCopper)
        return TextureTile::WaxedCopperBlock;

    if (block == Block::WaxedOxidizedCutCopper)
        return TextureTile::WaxedOxidizedCutCopper;

    if (block == Block::WaxedCutCopper)
        return TextureTile::WaxedCutCopperTexture;

    if (block == Block::Sulfer)
        return TextureTile::Sulfer;

    if (block == Block::Cinnabar)
        return TextureTile::Cinnebar;

    if (block == Block::WaxedOxidizedCutCopperStairs)
        return TextureTile::WaxedOxidizedCopper;

    if (block == Block::AcaciaWood)
        return TextureTile::AcaciaWood;

    if (block == Block::WaxedChiseledCopper)
        return TextureTile::WaxedChiseledCopper;

    if (block == Block::RedPopularLeaves)
        return TextureTile::RedPoplarLaeves;

    if (block == Block::PoplarLog){
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::PoplarlLogTop;
        return TextureTile::PoplarLog;
    }

    if (block == Block::PotentSulfer)
        return TextureTile::PotentSulfer;

    if (block == Block::SmitingTable) {
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::SmitingTableBottom;
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::SmitingTableTop;
        if (face == static_cast<int>(BlockFace::Front))
            return TextureTile::SmitingTableFront;
    return TextureTile::SmitingTableSide;
}

    if (block == Block::SmoothQuartz)
        return TextureTile::SmoothQuartz;
    // SEA_FLOOR: block ids and tiles are in the same order
    if (block == Block::Clay)
        return TextureTile::Clay;
    if (block >= Block::TubeCoralBlock && block <= Block::HornCoralBlock) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::TubeCoralBlock) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::TubeCoralBlock));
    }
    if (block >= Block::Kelp && block <= Block::HornCoralFan) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::Kelp) +
                                        static_cast<int>(block) - static_cast<int>(Block::Kelp));
    }
    if (block >= Block::DeadTubeCoralBlock && block <= Block::DeadHornCoralFan) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::DeadTubeCoralBlock) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::DeadTubeCoralBlock));
    }
    if (block == Block::DriedKelpBlock) {
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::DriedKelpTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::DriedKelpBottom;
        return TextureTile::DriedKelpSide;
    }
    if (block == Block::MudBlock)
        return TextureTile::Mud;
    if (block == Block::BrickBlock)
        return TextureTile::Bricks;
    if (block == Block::FlowerPot)
        return TextureTile::FlowerPot;
    if (isTurtleEgg(block)) { // TURTLE_EGGS
        return static_cast<TextureTile>(static_cast<int>(TextureTile::TurtleEgg) +
                                        turtleEggCrack(block));
    }
    if (block == Block::BrewingStand)
        return TextureTile::BrewingStand; // BREWING_STAND
    if (block == Block::HoneyBlock) {     // HONEY_BLOCK
        if (face == static_cast<int>(BlockFace::Top))
            return TextureTile::HoneyBlockTop;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::HoneyBlockBottom;
        return TextureTile::HoneyBlockSide;
    }
    if (redstone::isCopperBulb(block)) { // COPPER_BULB: one tile per state, same on every face
        return static_cast<TextureTile>(
            static_cast<int>(TextureTile::CopperBulbTile0) +
            (static_cast<int>(block) - static_cast<int>(Block::CopperBulbState0)));
    }
    if (redstone::isTripwireHook(block))
        return TextureTile::TripwireHookTexture; // TRIPWIRE
    if (redstone::isTripwire(block))
        return TextureTile::TripwireTexture;
    if (redstone::isHopper(block)) // HOPPER_BLOCK
        return face == static_cast<int>(BlockFace::Top) ? TextureTile::HopperTop
                                                        : TextureTile::HopperOutside;
    if (block == Block::DiamondBlock)
        return TextureTile::DiamondBlockTexture;
    if (block == Block::CoalBlock)
        return TextureTile::CoalBlockTexture;
    if (block == Block::IronBlock)
        return TextureTile::IronBlockTexture;
    if (block == Block::RawIronBlock)
        return TextureTile::RawIronBlockTexture;
    if (block == Block::IronBars)
        return TextureTile::IronBarsTexture;
    if (isGlassPaneBlock(block)) {
        if (block == Block::WhiteStainedGlassPane)
            return TextureTile::WhiteStainedGlassPaneTexture;
        if (block == Block::YellowStainedGlassPane)
            return TextureTile::YellowStainedGlassPaneTexture;
        return TextureTile::GlassPaneTexture;
    }
    if (block == Block::IronChain)
        return TextureTile::IronChainTexture;
    if (isConcreteBlock(block)) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::WhiteConcreteTexture) +
                                        concreteColorIndex(block));
    }
    if (isConcretePowderBlock(block)) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::WhiteConcretePowderTexture) +
                                        concreteColorIndex(block));
    }
    // WOOD_FENCES: a fence or a gate shows the planks of its wood.
    if (isSignBlock(block))
        return woodPlanksTile(signWoodType(block)); // WOOD_SIGNS
    if (isFenceBlock(block))
        return woodPlanksTile(fenceWoodType(block));
    if (isFenceGateBlock(block))
        return woodPlanksTile(fenceGateWoodType(block));
    if (isOakDoorBlock(block)) { // WOOD_DOORS
        return woodDoorTile(woodDoorType(block), isOakDoorTop(block));
    }
    if (isOakTrapdoorBlock(block))
        return woodTrapdoorTile(woodTrapdoorType(block));
    if (isCopperBlock(block)) {
        return static_cast<TextureTile>(static_cast<int>(TextureTile::CopperBlockTexture) +
                                        static_cast<int>(block) -
                                        static_cast<int>(Block::CopperBlock));
    }
// CARPETS
if (isCarpetBlock(block)) {
    return static_cast<TextureTile>(
        static_cast<int>(TextureTile::WhiteCarpetTexture) + 
        static_cast<int>(block) - static_cast<int>(Block::WhiteCarpet));
}
// STAINED_GLASS
if (isStainedGlassBlock(block)) {
    return static_cast<TextureTile>(
        static_cast<int>(TextureTile::WhiteStainedGlassTexture) +
        stainedGlassColorIndex(block));
}
    if (block == Block::MagmaBlock)
        return TextureTile::MagmaBlock;
    if (block == Block::CrimsonFungus)
        return TextureTile::CrimsonFungus;
    if (block == Block::WarpedFungus)
        return TextureTile::WarpedFungus;
    if (block == Block::CrimsonRoots)
        return TextureTile::CrimsonRoots;
    if (block == Block::WarpedRoots)
        return TextureTile::WarpedRoots;
    if (block == Block::NetherSprouts)
        return TextureTile::NetherSprouts;
    if (isLadderBlock(block))
        return TextureTile::Ladder;
    if (block == Block::TwistingVines)
        return TextureTile::TwistingVines;
    if (block == Block::NetherWartBlock)
        return TextureTile::NetherWartBlock;
    if (block == Block::WarpedNylium || block == Block::CrimsonNylium) {
        const bool warped = block == Block::WarpedNylium;
        if (face == static_cast<int>(BlockFace::Top))
            return warped ? TextureTile::WarpedNylium : TextureTile::CrimsonNylium;
        if (face == static_cast<int>(BlockFace::Bottom))
            return TextureTile::NetherrackTexture;
        return warped ? TextureTile::WarpedNyliumSide : TextureTile::CrimsonNyliumSide;
    }
    if (block == Block::AncientDebris)
        return face == static_cast<int>(BlockFace::Top) ||
                       face == static_cast<int>(BlockFace::Bottom)
                   ? TextureTile::AncientDebrisTop
                   : TextureTile::AncientDebrisSide;
    if (block == Block::SoulSoil)
        return TextureTile::SoulSoil;

    if (block == Block::WarpedNylium) {
        if (face == static_cast<int>(BlockFace::Right))
            return TextureTile::WarpedNyliumSide;
        return TextureTile::WarpedNylium;
    }

    if (block == Block::WarpedWartBlock)
        return TextureTile::WarpedWartBlock;

    if (block == Block::Shroomlight)
        return TextureTile::Shroomlight;

    if (block == Block::CrimsonNylium) {
        if (face == static_cast<int>(BlockFace::Right))
            return TextureTile::CrimsonNyliumSide;
        return TextureTile::CrimsonNylium;
    }

    if (block == Block::WarpedWartBlock)
        return TextureTile::WarpedWartBlock;

    if (block == Block::AncientDebris) {
        if (face == static_cast<int>(BlockFace::Right))
            return TextureTile::AncientDebrisSide;
        return TextureTile::AncientDebrisTop;
    }

    if (block == Block::NetherBricks)
        return TextureTile::NetherBricks;
    
    return TextureTile::Leaves;
}

void Chunk::addFace(std::vector<float>& vertices, float x, float y, float z, int face,
                    TextureTile tile, const float* cornerLight, const float (*cornerTint)[4], bool turned) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr std::array<int, 6> defaultOrder{{0, 1, 2, 2, 3, 0}};
    constexpr std::array<int, 6> flippedOrder{{1, 2, 3, 3, 0, 1}};
    // Split the quad along the diagonal through the darker corner so the
    // ambient-occlusion gradient does not show a one-sided seam.
    const bool flip = cornerLight[0] + cornerLight[2] > cornerLight[1] + cornerLight[3];
    const std::array<int, 6>& order = flip ? flippedOrder : defaultOrder;
    const int tileIndex = static_cast<int>(tile);
    // MESH_FAST: UV rectangles come from a table built once.
    constexpr int TileCount = TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows;
    static const std::array<AtlasUvRect, TileCount> uvTable = [] {
        std::array<AtlasUvRect, TileCount> table{};
        for (int index = 0; index < TileCount; ++index) {
            table[static_cast<std::size_t>(index)] = TextureAtlasLayout::blockTileUv(index);
        }
        return table;
    }();
    const AtlasUvRect uv = (tileIndex >= 0 && tileIndex < TileCount)
                               ? uvTable[static_cast<std::size_t>(tileIndex)]
                               : TextureAtlasLayout::blockTileUv(tileIndex);
    constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};

    // WIND_FLAGS: leaves sway a tiny bit (headless tests keep plain light values).
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    const float leafFlag = 0.0f;
#else
    const bool isLeafTile =
        tile == TextureTile::Leaves || tile == TextureTile::JungleLeaves ||
        tile == TextureTile::AcaciaLeaves || tile == TextureTile::SpruceLeaves ||
        tile == TextureTile::BirchLeaves || tile == TextureTile::CherryLeaves ||
        tile == TextureTile::MangroveLeaves || tile == TextureTile::PaleOakLeaves ||
        tile == TextureTile::AzaleaLeaves ||
        tile == TextureTile::FloweringAzaleaLeaves; // LUSH_CAVES
    const float leafFlag = isLeafTile ? 6.0f : 0.0f;
#endif
    // The 6 vertices are built in a local buffer and appended at once.
    float buffer[60];
    float* out = buffer;
    for (int corner : order) {
        out[0] = x + offsets[face][corner][0];
        out[1] = y + offsets[face][corner][1];
        out[2] = z + offsets[face][corner][2];
        out[3] = uvCorners[corner][turned ? 1 : 0] == 0.0f ? uv.u0 : uv.u1;
        out[4] = uvCorners[corner][turned ? 0 : 1] == 0.0f ? uv.vBottom : uv.vTop;
        out[5] = cornerLight[corner] + leafFlag;
        out[6] = cornerTint[corner][0];
        out[7] = cornerTint[corner][1];
        out[8] = cornerTint[corner][2];
        out[9] = cornerTint[corner][3];
        out += 10;
    }
    vertices.insert(vertices.end(), buffer, buffer + 60);
}

void Chunk::addLodFace(std::vector<float>& vertices, float x, float y, float z, int face,
                       TextureTile tile, float width, float height, float depth, float light,
                       const float (*cornerTint)[4]) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    for (int corner : order) {
        const float u = uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1;
        const float v = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;
        vertices.insert(vertices.end(),
                        {x + offsets[face][corner][0] * width,
                         y + offsets[face][corner][1] * height,
                         z + offsets[face][corner][2] * depth, u, v, light, cornerTint[corner][0],
                         cornerTint[corner][1], cornerTint[corner][2], cornerTint[corner][3]});
    }
}

// DOOR_SHAPE: a box inside one block (x0..x1, y0..y1, z0..z1, each from 0 to 1) with all six
// faces. Every vertex takes its texture coordinate from where it sits in the block, so a thin
// board shows the whole tile on its two big faces and only a thin strip on its edges.
static void addTextureBox(std::vector<float>& vertices, int worldX, int y, int worldZ, float x0,
                          float y0, float z0, float x1, float y1, float z1, TextureTile tile,
                          float light) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float lo[3] = {x0, y0, z0};
    const float hi[3] = {x1, y1, z1};
    for (int face = 0; face < 6; ++face) {
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
            }
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
            case 0:
                tu = p[2];
                tv = p[1];
                break;
            case 1:
                tu = 1.0f - p[2];
                tv = p[1];
                break;
            case 2:
                tu = p[0];
                tv = 1.0f - p[2];
                break;
            case 3:
                tu = p[0];
                tv = p[2];
                break;
            case 4:
                tu = 1.0f - p[0];
                tv = p[1];
                break;
            default:
                tu = p[0];
                tv = p[1];
                break;
            }
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + p[0], static_cast<float>(y) + p[1],
                             static_cast<float>(worldZ) + p[2], uv.u0 + (uv.u1 - uv.u0) * tu,
                             uv.vBottom + (uv.vTop - uv.vBottom) * tv, light, WhiteTint[corner][0],
                             WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
        }
    }
}

// REDSTONE_DUST_SHAPE: one flat quad just above the floor. arm: -1 = the whole block (dot picture),
// 0 north, 1 east, 2 south, 3 west = the half of the block towards that side (line picture).
static void addDustQuad(std::vector<float>& vertices, int worldX, int y, int worldZ, float x0,
                        float z0, float x1, float z1, int arm, TextureTile tile,
                        const float* tint) {
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float cornerX[4] = {x0, x0, x1, x1};
    const float cornerZ[4] = {z1, z0, z0, z1};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int k : order) {
        const float x = cornerX[k];
        const float z = cornerZ[k];
        float tu = x;
        float tv = 1.0f - z;
        if (arm == 0) {
            tu = x;
            tv = z;
        } else if (arm == 2) {
            tu = x;
            tv = 1.0f - z;
        } else if (arm == 1) {
            tu = z;
            tv = 1.0f - x;
        } else if (arm == 3) {
            tu = z;
            tv = x;
        }
        vertices.insert(vertices.end(),
                        {static_cast<float>(worldX) + x, static_cast<float>(y) + 0.015f,
                         static_cast<float>(worldZ) + z, uv.u0 + (uv.u1 - uv.u0) * tu,
                         uv.vBottom + (uv.vTop - uv.vBottom) * tv, 1.0f, tint[0], tint[1], tint[2],
                         1.0f});
    }
}

void Chunk::addRedstoneDust(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            int connections, int strength) {
    // Vanilla colour: dark red when unpowered, bright red at 15.
    const float s = static_cast<float>(strength) / 15.0f;
    const auto clamp01 = [](float v) { return v < 0.0f ? 0.0f : (v > 1.0f ? 1.0f : v); };
    const float tint[4] = {clamp01(s * 0.6f + (strength > 0 ? 0.4f : 0.3f)),
                           clamp01(s * s * 0.7f - 0.5f), clamp01(s * s * 0.6f - 0.7f), 1.0f};
    int sides = connections & 15; // 1 north, 2 east, 4 south, 8 west
    const bool single = sides != 0 && (sides & (sides - 1)) == 0;
    if (single)
        sides |= ((sides << 2) | (sides >> 2)) & 15; // a lone arm continues to the other side
    const bool straight = sides != 0 && ((sides & 10) == 0 || (sides & 5) == 0);
    if (!straight) {
        addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.0f, 1.0f, 1.0f, -1,
                    TextureTile::DustDotTexture, tint);
    }
    if (sides & 1)
        addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.0f, 1.0f, 0.5f, 0,
                    TextureTile::DustLine0Texture, tint);
    if (sides & 2)
        addDustQuad(vertices, worldX, y, worldZ, 0.5f, 0.0f, 1.0f, 1.0f, 1,
                    TextureTile::DustLine0Texture, tint);
    if (sides & 4)
        addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.5f, 1.0f, 1.0f, 2,
                    TextureTile::DustLine1Texture, tint);
    if (sides & 8)
        addDustQuad(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.5f, 1.0f, 3,
                    TextureTile::DustLine1Texture, tint);
}

void Chunk::addWallRedstoneDust(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                Block state) {
    const float strength = static_cast<float>(redstone::dustStrength(state)) / 15.0f;
    const float tint[4] = {std::min(1.0f, strength * 0.6f + (strength > 0.0f ? 0.4f : 0.3f)),
                           std::max(0.0f, strength * strength * 0.7f - 0.5f),
                           std::max(0.0f, strength * strength * 0.6f - 0.7f), 1.0f};
    const auto mount = redstone::dustMount(state);
    const TextureTile tile =
        (mount == redstone::DustMount::North || mount == redstone::DustMount::South)
            ? TextureTile::DustLine0Texture
            : TextureTile::DustLine1Texture;
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int side = 0; side < 2; ++side) {
        for (int corner : order) {
            const float a = corner == 0 || corner == 1 ? 0.0f : 1.0f;
            const float b = corner == 0 || corner == 3 ? 0.0f : 1.0f;
            float x = 0.0f, z = 0.0f;
            float v = b;
            switch (mount) {
            case redstone::DustMount::North:
                x = a;
                z = 0.01f;
                break;
            case redstone::DustMount::South:
                x = a;
                z = 0.99f;
                break;
            case redstone::DustMount::East:
                x = 0.99f;
                z = a;
                break;
            case redstone::DustMount::West:
                x = 0.01f;
                z = a;
                break;
            }
            if (side != 0)
                v = 1.0f - v;
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + x, static_cast<float>(y) + b,
                             static_cast<float>(worldZ) + z, uv.u0 + (uv.u1 - uv.u0) * a,
                             uv.vBottom + (uv.vTop - uv.vBottom) * v, 0.95f, tint[0], tint[1],
                             tint[2], tint[3]});
        }
    }
}

void Chunk::addRedstoneLever(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             Block state) { // REDSTONE_SHAPES
    const bool on = redstone::leverPowered(state);
    const float light = on ? 1.0f : 0.85f;
    using Mount = redstone::LeverMount;
    const Mount mount = redstone::leverMount(state);
    // Local frame: u = along the tilt (0.5 = centre), v = out of the surface it sits on, w =
    // across.
    auto emit = [&](float u0, float v0, float w0, float u1, float v1, float w1, TextureTile tile) {
        float a[3], b[3];
        auto map = [&](float u, float v, float w, float* o) {
            switch (mount) {
            case Mount::FloorX:
                o[0] = u;
                o[1] = v;
                o[2] = w;
                break;
            case Mount::FloorZ:
                o[0] = w;
                o[1] = v;
                o[2] = u;
                break;
            case Mount::CeilingX:
                o[0] = u;
                o[1] = 1.0f - v;
                o[2] = w;
                break;
            case Mount::CeilingZ:
                o[0] = w;
                o[1] = 1.0f - v;
                o[2] = u;
                break;
            case Mount::WallNorth:
                o[0] = w;
                o[1] = u;
                o[2] = v;
                break;
            case Mount::WallSouth:
                o[0] = w;
                o[1] = u;
                o[2] = 1.0f - v;
                break;
            case Mount::WallWest:
                o[0] = v;
                o[1] = u;
                o[2] = w;
                break;
            case Mount::WallEast:
                o[0] = 1.0f - v;
                o[1] = u;
                o[2] = w;
                break;
            }
        };
        map(u0, v0, w0, a);
        map(u1, v1, w1, b);
        addTextureBox(vertices, worldX, y, worldZ, std::min(a[0], b[0]), std::min(a[1], b[1]),
                      std::min(a[2], b[2]), std::max(a[0], b[0]), std::max(a[1], b[1]),
                      std::max(a[2], b[2]), tile, light);
    };
    // base: 8 x 3 x 6 pixels, cobblestone
    emit(0.25f, 0.0f, 0.3125f, 0.75f, 0.1875f, 0.6875f, TextureTile::Cobblestone);
    // handle: 2 pixels thick, built from thin slices so that it leans (a staircase of boxes)
    constexpr int slices = 8;
    const float lean = on ? 0.30f : -0.30f;
    const float length = 0.42f;
    for (int i = 0; i < slices; ++i) {
        const float t0 = static_cast<float>(i) / slices;
        const float t1 = static_cast<float>(i + 1) / slices;
        const float c = 0.5f + lean * (t0 + t1) * 0.5f;
        const float half = 0.0625f + std::fabs(lean) / slices * 0.5f; // overlap so no gaps show
        emit(c - half, 0.1875f + length * t0, 0.4375f, c + half, 0.1875f + length * t1, 0.5625f,
             TextureTile::LeverTexture);
    }
}

// REDSTONE_REPEATER_SHAPE: local frame of a repeater: a = across (0..1), t = along (0 = output
// edge, 1 = input edge).
static void repeaterLocalToWorld(int facing, float a, float t, float& x, float& z) {
    switch (facing) {
    case 1:
        x = 1.0f - t;
        z = a;
        break; // east
    case 2:
        x = 1.0f - a;
        z = 1.0f - t;
        break; // south
    case 3:
        x = t;
        z = 1.0f - a;
        break; // west
    default:
        x = a;
        z = t;
        break; // north
    }
}

static void repeaterWorldToLocal(int facing, float x, float z, float& a, float& t) {
    switch (facing) {
    case 1:
        a = z;
        t = 1.0f - x;
        break;
    case 2:
        a = 1.0f - x;
        t = 1.0f - z;
        break;
    case 3:
        a = 1.0f - z;
        t = x;
        break;
    default:
        a = x;
        t = z;
        break;
    }
}

// A 2 x 2 pixel torch whose picture is the middle of the torch tile (flame on top of the stick).
static void addRepeaterTorch(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             float centerX, float centerZ, TextureTile tile) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float half = 1.0f / 16.0f;
    const float lo[3] = {centerX - half, 0.125f, centerZ - half};
    const float hi[3] = {centerX + half, 0.4375f, centerZ + half};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    for (int face = 0; face < 6; ++face) {
        if (face == 3)
            continue; // the bottom is hidden by the slab
        for (int corner : order) {
            const float* o = offsets[face][corner];
            const float px = o[0] > 0.5f ? hi[0] : lo[0];
            const float py = o[1] > 0.5f ? hi[1] : lo[1];
            const float pz = o[2] > 0.5f ? hi[2] : lo[2];
            float across = 0.0f;
            float down = 0.0f;
            if (face == 2) {
                across = o[0];
                down = o[2];
            } else {
                across = face == 0   ? o[2]
                         : face == 1 ? 1.0f - o[2]
                         : face == 4 ? 1.0f - o[0]
                                     : o[0];
                down = o[1];
            }
            const float tu = 0.4375f + 0.125f * across;
            const float tv =
                face == 2 ? 0.5625f + 0.0625f * (1.0f - down) : 0.3125f + 0.3125f * down;
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + px, static_cast<float>(y) + py,
                             static_cast<float>(worldZ) + pz, uv.u0 + (uv.u1 - uv.u0) * tu,
                             uv.vBottom + (uv.vTop - uv.vBottom) * tv, 1.0f, WhiteTint[corner][0],
                             WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
        }
    }
}

void Chunk::addRedstoneRepeater(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                Block state) {
    const bool powered = redstone::repeaterPowered(state);
    const int facing = static_cast<int>(redstone::repeaterFacing(state)) & 3;
    const TextureTile tile =
        powered ? TextureTile::RepeaterLitTexture : TextureTile::RepeaterTexture;
    constexpr float slab = 0.125f;
    // slab: stone on the sides and underneath
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, slab, 1.0f,
                  Chunk::textureForBlock(Block::Stone, 0), 0.9f);
    // the repeater picture flat on top, its upper edge towards the output
    {
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
        const float cornerX[4] = {0.0f, 0.0f, 1.0f, 1.0f};
        const float cornerZ[4] = {1.0f, 0.0f, 0.0f, 1.0f};
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        for (int k : order) {
            float a = 0.0f;
            float t = 0.0f;
            repeaterWorldToLocal(facing, cornerX[k], cornerZ[k], a, t);
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + cornerX[k],
                             static_cast<float>(y) + slab + 0.001f,
                             static_cast<float>(worldZ) + cornerZ[k], uv.u0 + (uv.u1 - uv.u0) * a,
                             uv.vBottom + (uv.vTop - uv.vBottom) * (1.0f - t), 0.95f,
                             WhiteTint[k][0], WhiteTint[k][1], WhiteTint[k][2], WhiteTint[k][3]});
        }
    }
    const TextureTile torch =
        powered ? TextureTile::RedstoneTorchLitTexture : TextureTile::RedstoneTorchOffTexture;
    float fixedX = 0.0f;
    float fixedZ = 0.0f;
    repeaterLocalToWorld(facing, 0.5f, 0.1875f, fixedX, fixedZ);
    addRepeaterTorch(vertices, worldX, y, worldZ, fixedX, fixedZ, torch);
    float movingX = 0.0f;
    float movingZ = 0.0f;
    const float along = 0.4375f + 0.125f * static_cast<float>(redstone::repeaterDelay(state) - 1);
    repeaterLocalToWorld(facing, 0.5f, along, movingX, movingZ);
    addRepeaterTorch(vertices, worldX, y, worldZ, movingX, movingZ, torch);
}

void Chunk::addRedstoneComparator(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                  Block state) {
    constexpr float slab = 0.125f;
    const int facing = static_cast<int>(redstone::comparatorFacing(state)) & 3;
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, slab, 1.0f,
                  Chunk::textureForBlock(Block::Stone, 0), 0.9f);
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
        static_cast<int>(redstone::comparatorOutput(state) > 0 ? TextureTile::ComparatorOnTexture
                                                               : TextureTile::ComparatorTexture));
    constexpr float cx[4] = {0.0f, 0.0f, 1.0f, 1.0f};
    constexpr float cz[4] = {1.0f, 0.0f, 0.0f, 1.0f};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    for (int k : order) {
        float a = 0.0f, t = 0.0f;
        repeaterWorldToLocal(facing, cx[k], cz[k], a, t);
        vertices.insert(vertices.end(),
                        {static_cast<float>(worldX) + cx[k], static_cast<float>(y) + slab + 0.001f,
                         static_cast<float>(worldZ) + cz[k], uv.u0 + (uv.u1 - uv.u0) * a,
                         uv.vBottom + (uv.vTop - uv.vBottom) * (1.0f - t), 0.95f, WhiteTint[k][0],
                         WhiteTint[k][1], WhiteTint[k][2], WhiteTint[k][3]});
    }
    const TextureTile lit = redstone::comparatorOutput(state) > 0
                                ? TextureTile::RedstoneTorchLitTexture
                                : TextureTile::RedstoneTorchOffTexture;
    const TextureTile mode = redstone::comparatorMode(state) == redstone::ComparatorMode::Subtract
                                 ? TextureTile::RedstoneTorchLitTexture
                                 : TextureTile::RedstoneTorchOffTexture;
    float x = 0.0f, z = 0.0f;
    repeaterLocalToWorld(facing, 0.5f, 0.1875f, x, z);
    addRepeaterTorch(vertices, worldX, y, worldZ, x, z, lit);
    repeaterLocalToWorld(facing, 0.25f, 0.75f, x, z);
    addRepeaterTorch(vertices, worldX, y, worldZ, x, z, mode);
    repeaterLocalToWorld(facing, 0.75f, 0.75f, x, z);
    addRepeaterTorch(vertices, worldX, y, worldZ, x, z, mode);
}

// LADDER: a thin sheet near the wall
void Chunk::addLadder(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block) {
    constexpr float Near = 0.02f, Far = 0.08f;
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    if (block == Block::LadderNorth) {
        z0 = 1.0f - Far;
        z1 = 1.0f - Near;
    } else if (block == Block::LadderSouth) {
        z0 = Near;
        z1 = Far;
    } else if (block == Block::LadderEast) {
        x0 = Near;
        x1 = Far;
    } else {
        x0 = 1.0f - Far;
        x1 = 1.0f - Near;
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1, TextureTile::Ladder, 1.0f);
}

void Chunk::addRedstoneTorch(std::vector<float>& vertices, int worldX, int y, int worldZ,
                             Block state) { // REDSTONE_SHAPES
    const bool plain = isWallTorch(state); // WALL_TORCH: same shape, the normal torch texture
    const TextureTile tile = plain ? TextureTile::TorchTexture
                             : redstone::redstoneTorchLit(state)
                                 ? TextureTile::RedstoneTorchLitTexture
                                 : TextureTile::RedstoneTorchOffTexture;
    constexpr redstone::TorchMount walls[4] = {
        redstone::TorchMount::WallNorth, redstone::TorchMount::WallEast,
        redstone::TorchMount::WallSouth, redstone::TorchMount::WallWest};
    // WALL_TORCH_GLOW: 8 * block light level + sky light, as the mesher packs it
    const float glow = plain ? 8.0f * 15.0f + 1.0f : 1.0f;
    const auto mount =
        plain ? walls[static_cast<int>(state) - static_cast<int>(Block::WallTorchNorth)]
              : redstone::redstoneTorchMount(state);
    constexpr float half = 0.0625f; // 2 pixels wide
    if (mount == redstone::TorchMount::Floor) {
        addTextureBox(vertices, worldX, y, worldZ, 0.5f - half, 0.0f, 0.5f - half, 0.5f + half,
                      0.625f, 0.5f + half, tile, glow);
        return;
    }
    // wall torch: the foot touches the wall, the flame leans away from it
    float dx = 0.0f, dz = 0.0f; // direction away from the wall
    if (mount == redstone::TorchMount::WallNorth)
        dz = 1.0f;
    if (mount == redstone::TorchMount::WallSouth)
        dz = -1.0f;
    if (mount == redstone::TorchMount::WallWest)
        dx = 1.0f;
    if (mount == redstone::TorchMount::WallEast)
        dx = -1.0f;
    constexpr int slices = 6;
    for (int i = 0; i < slices; ++i) {
        const float t0 = static_cast<float>(i) / slices;
        const float t1 = static_cast<float>(i + 1) / slices;
        const float out = 0.12f + 0.20f * (t0 + t1) * 0.5f; // distance of the centre from the wall
        const float cx = dx > 0 ? out : dx < 0 ? 1.0f - out : 0.5f;
        const float cz = dz > 0 ? out : dz < 0 ? 1.0f - out : 0.5f;
        const float yy0 = 0.20f + 0.55f * t0;
        const float yy1 = 0.20f + 0.55f * t1;
        addTextureBox(vertices, worldX, y, worldZ, cx - half, yy0, cz - half, cx + half, yy1,
                      cz + half, tile, glow);
    }
}

void Chunk::addRedstoneButton(std::vector<float>& vertices, int worldX, int y, int worldZ,
                              Block state) { // REDSTONE_SHAPES
    const TextureTile tile = textureForBlock(state, 0);
    const bool pressed = redstone::buttonPressed(state);
    const float depth = pressed ? 0.0625f : 0.125f; // 1 or 2 pixels
    const auto mount = redstone::buttonMount(state);
    using Mount = redstone::LeverMount;
    float x0 = 0.3125f, x1 = 0.6875f; // 6 pixels
    float y0 = 0.0f, y1 = depth;
    float z0 = 0.375f, z1 = 0.625f; // 4 pixels
    if (mount == Mount::FloorZ || mount == Mount::CeilingZ) {
        x0 = 0.375f;
        x1 = 0.625f;
        z0 = 0.3125f;
        z1 = 0.6875f;
    }
    if (mount == Mount::CeilingX || mount == Mount::CeilingZ) {
        y0 = 1.0f - depth;
        y1 = 1.0f;
    } else if (mount == Mount::WallNorth) {
        x0 = 0.3125f;
        x1 = 0.6875f;
        y0 = 0.375f;
        y1 = 0.625f;
        z0 = 0.0f;
        z1 = depth;
    } else if (mount == Mount::WallSouth) {
        x0 = 0.3125f;
        x1 = 0.6875f;
        y0 = 0.375f;
        y1 = 0.625f;
        z0 = 1.0f - depth;
        z1 = 1.0f;
    } else if (mount == Mount::WallWest) {
        z0 = 0.3125f;
        z1 = 0.6875f;
        y0 = 0.375f;
        y1 = 0.625f;
        x0 = 0.0f;
        x1 = depth;
    } else if (mount == Mount::WallEast) {
        z0 = 0.3125f;
        z1 = 0.6875f;
        y0 = 0.375f;
        y1 = 0.625f;
        x0 = 1.0f - depth;
        x1 = 1.0f;
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, y0, z0, x1, y1, z1, tile, 1.0f);
}

void Chunk::addRedstonePressurePlate(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                     Block state) {
    const float height = redstone::pressurePlateStrength(state) > 0 ? 0.025f : 0.0625f;
    addTextureBox(vertices, worldX, y, worldZ, 0.0625f, 0.0f, 0.0625f, 0.9375f, height, 0.9375f,
                  textureForBlock(state, 0), 1.0f);
}

// TRIPWIRE: a flat plate on the wall behind the hook (its texture is a cut-out of the hook).
void Chunk::addTripwireHook(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            Block state) {
    constexpr float thickness = 0.0625f;
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    switch (redstone::tripwireHookFacing(state)) {
    case 0:
        z0 = 1.0f - thickness;
        break; // looks north: the wall is behind it, to the south
    case 1:
        x1 = thickness;
        break; // looks east: the wall is to the west
    case 2:
        z1 = thickness;
        break; // looks south: the wall is to the north
    default:
        x0 = 1.0f - thickness;
        break; // looks west: the wall is to the east
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1,
                  textureForBlock(state, 0), 1.0f);
}

// TRIPWIRE: a thin ribbon along the string; a touched string sags a little.
void Chunk::addTripwire(std::vector<float>& vertices, int worldX, int y, int worldZ, Block state) {
    const bool alongX = redstone::tripwireAxis(state) == 0;
    const float low = redstone::tripwirePowered(state) ? 0.03125f : 0.09375f;
    const float x0 = alongX ? 0.0f : 0.4375f;
    const float x1 = alongX ? 1.0f : 0.5625f;
    const float z0 = alongX ? 0.4375f : 0.0f;
    const float z1 = alongX ? 0.5625f : 1.0f;
    addTextureBox(vertices, worldX, y, worldZ, x0, low, z0, x1, low + 0.015625f, z1,
                  textureForBlock(state, 0), 1.0f);
}

// LUSH_EXTRAS: a box inside one block, like addTextureBox, but the top, the bottom and the four
// sides can take different tiles (the azalea has a leafy top and a different side).
static void addTextureBoxTiles(std::vector<float>& vertices, int worldX, int y, int worldZ,
                               float x0, float y0, float z0, float x1, float y1, float z1,
                               TextureTile sideTile, TextureTile topTile, TextureTile bottomTile,
                               float light) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const float lo[3] = {x0, y0, z0};
    const float hi[3] = {x1, y1, z1};
    for (int face = 0; face < 6; ++face) {
        const TextureTile tile = face == 2 ? topTile : (face == 3 ? bottomTile : sideTile);
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
            }
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
            case 0:
                tu = p[2];
                tv = p[1];
                break;
            case 1:
                tu = 1.0f - p[2];
                tv = p[1];
                break;
            case 2:
                tu = p[0];
                tv = 1.0f - p[2];
                break;
            case 3:
                tu = p[0];
                tv = p[2];
                break;
            case 4:
                tu = 1.0f - p[0];
                tv = p[1];
                break;
            default:
                tu = p[0];
                tv = p[1];
                break;
            }
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + p[0], static_cast<float>(y) + p[1],
                             static_cast<float>(worldZ) + p[2], uv.u0 + (uv.u1 - uv.u0) * tu,
                             uv.vBottom + (uv.vTop - uv.vBottom) * tv, light, WhiteTint[corner][0],
                             WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
        }
    }
}

// LUSH_EXTRAS: the azalea as in Minecraft: a leafy 16 x 8 x 16 top on a thin 4 x 8 x 4 stem. The
// side texture shows its upper half on the top part and the stem texture its lower half on the
// stem, exactly the texture regions of the vanilla model.
void Chunk::addAzalea(std::vector<float>& vertices, int worldX, int y, int worldZ, bool flowering,
                      float light) {
    const TextureTile side = flowering ? TextureTile::FloweringAzaleaSide : TextureTile::AzaleaSide;
    const TextureTile top = flowering ? TextureTile::FloweringAzaleaTop : TextureTile::AzaleaTop;
    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f, side, top,
                       top, light);
    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.375f, 0.0f, 0.375f, 0.625f, 0.5f, 0.625f,
                       TextureTile::AzaleaPlant, TextureTile::AzaleaPlant, TextureTile::AzaleaPlant,
                       light);
}

// REDSTONE_NOTE_DAYLIGHT: daylight sensor = a 6/16 high slab with the sensor picture on top.
void Chunk::addDaylightSensor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                              Block state) {
    constexpr float height = 6.0f / 16.0f;
    constexpr float whiteTint[4][4] = {{1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}};
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, height, 1.0f,
                  textureForBlock(state, 0), 1.0f);
    addLodFace(vertices, static_cast<float>(worldX), static_cast<float>(y) + height,
               static_cast<float>(worldZ), static_cast<int>(BlockFace::Top),
               textureForBlock(state, 2), 1.0f, 0.015f, 1.0f, 1.0f, whiteTint);
}

// BAMBOO_JUNGLE: the bamboo stalk, a 3 x 16 x 3 pixel pole in the middle of the block. Like the
// vanilla model, the sides show the first 3 pixel columns of bamboo_stalk and the top and bottom
// its 3 x 3 corner. The leaves of the upper blocks are drawn afterwards as crossed quads (the plant
// mesher).
// COCOA: a pod hanging on the side of a jungle log. The stage (0..2) sets its size and the
// picture; facing = the way it looks away from the log. Pixels: the 16 x 16 skin of the stage
// holds the top picture (top left), the side picture (bottom) and the stem (top right).
void Chunk::addCocoa(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                     float light) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float podSize[3] = {4.0f, 6.0f, 8.0f};
    constexpr float podHeight[3] = {5.0f, 7.0f, 9.0f};
    constexpr float sideStart[3] = {11.0f, 9.0f, 8.0f};
    int stage = cocoaStage(block);
    stage = stage < 0 ? 0 : (stage > 2 ? 2 : stage);
    const int facing = cocoaFacing(block);
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
        static_cast<int>(TextureTile::CocoaStage0Texture) + stage);
    const float w = podSize[stage];
    const float h = podHeight[stage];
    const float gap = stage == 0 ? 1.0f : 0.0f;

    // Boxes in pixels for a pod whose log is to the south (+z); turned below.
    // side picture: left, top row, width, height. top picture: left, top row, size.
    struct Part {
        float lo[3];
        float hi[3];
        float sideX, sideY, sideW, sideH;
        float topX, topY, topSize;
    };
    const Part parts[2] = {
        {{8.0f - w * 0.5f, 12.0f - h, 16.0f - gap - w},
         {8.0f + w * 0.5f, 12.0f, 16.0f - gap},
         sideStart[stage], 4.0f, w, h, 0.0f, 0.0f, w},
        {{6.0f, 12.0f, 15.4f}, {10.0f, 16.0f, 15.9f}, 12.0f, 0.0f, 4.0f, 4.0f, 12.0f, 0.0f, 4.0f}};

    const auto turn = [facing](const float in[3], float out[3]) {
        const float cx = in[0] - 8.0f;
        const float cz = in[2] - 8.0f;
        float rx = cx;
        float rz = cz;
        if (facing == 1) {
            rx = -cz;
            rz = cx;
        } else if (facing == 2) {
            rx = -cx;
            rz = -cz;
        } else if (facing == 3) {
            rx = cz;
            rz = -cx;
        }
        out[0] = rx + 8.0f;
        out[1] = in[1];
        out[2] = rz + 8.0f;
    };

    for (const Part& part : parts) {
        float a[3];
        float b[3];
        turn(part.lo, a);
        turn(part.hi, b);
        float lo[3];
        float hi[3];
        for (int axis = 0; axis < 3; ++axis) {
            lo[axis] = a[axis] < b[axis] ? a[axis] : b[axis];
            hi[axis] = a[axis] < b[axis] ? b[axis] : a[axis];
        }
        for (int face = 0; face < 6; ++face) {
            for (int corner : order) {
                float p[3];
                for (int axis = 0; axis < 3; ++axis) {
                    p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
                }
                const float acrossX = (p[0] - lo[0]) / (hi[0] - lo[0]);
                const float acrossZ = (p[2] - lo[2]) / (hi[2] - lo[2]);
                const float up = (p[1] - lo[1]) / (hi[1] - lo[1]);
                float px = 0.0f;
                float py = 0.0f;
                if (face == 2 || face == 3) { // top / bottom
                    px = part.topX + acrossX * part.topSize;
                    py = part.topY + (face == 2 ? 1.0f - acrossZ : acrossZ) * part.topSize;
                } else {
                    const float across = face == 0   ? acrossZ
                                         : face == 1 ? 1.0f - acrossZ
                                         : face == 4 ? 1.0f - acrossX
                                                     : acrossX;
                    px = part.sideX + across * part.sideW;
                    py = part.sideY + (1.0f - up) * part.sideH;
                }
                vertices.insert(
                    vertices.end(),
                    {static_cast<float>(worldX) + p[0] / 16.0f,
                     static_cast<float>(y) + p[1] / 16.0f,
                     static_cast<float>(worldZ) + p[2] / 16.0f, uv.u0 + (uv.u1 - uv.u0) * px / 16.0f,
                     uv.vTop + (uv.vBottom - uv.vTop) * py / 16.0f, light, WhiteTint[corner][0],
                     WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
            }
        }
    }
}

void Chunk::addBambooStalk(std::vector<float>& vertices, int worldX, int y, int worldZ,
                           float light) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float lo = 6.5f / 16.0f;
    constexpr float hi = 9.5f / 16.0f;
    constexpr float third = 3.0f / 16.0f;
    const AtlasUvRect uv =
        TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::BambooStalk));
    const float low[3] = {lo, 0.0f, lo};
    const float high[3] = {hi, 1.0f, hi};
    for (int face = 0; face < 6; ++face) {
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? high[axis] : low[axis];
            }
            const float acrossX = (p[0] - lo) / (hi - lo);
            const float acrossZ = (p[2] - lo) / (hi - lo);
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
            case 0:
                tu = acrossZ * third;
                tv = p[1];
                break;
            case 1:
                tu = (1.0f - acrossZ) * third;
                tv = p[1];
                break;
            case 2:
                tu = acrossX * third;
                tv = third * (1.0f - acrossZ);
                break;
            case 3:
                tu = acrossX * third;
                tv = third * acrossZ;
                break;
            case 4:
                tu = (1.0f - acrossX) * third;
                tv = p[1];
                break;
            default:
                tu = acrossX * third;
                tv = p[1];
                break;
            }
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + p[0], static_cast<float>(y) + p[1],
                             static_cast<float>(worldZ) + p[2], uv.u0 + (uv.u1 - uv.u0) * tu,
                             uv.vBottom + (uv.vTop - uv.vBottom) * tv, light, WhiteTint[corner][0],
                             WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
        }
    }
}

void Chunk::addAnvil(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                     float light) {
    const bool alongZ = anvilAxis(block) == 1;
    // Sizes in pixels: "length" runs along the long side, "width" across it.
    const auto box = [&](float length, float width, float y0, float y1) {
        const float hx = (alongZ ? width : length) / 32.0f;
        const float hz = (alongZ ? length : width) / 32.0f;
        addTextureBox(vertices, worldX, y, worldZ, 0.5f - hx, y0 / 16.0f, 0.5f - hz,
                      0.5f + hx, y1 / 16.0f, 0.5f + hz, TextureTile::AnvilSide, light);
    };
    box(12.0f, 12.0f, 0.0f, 4.0f); // base
    box(10.0f, 8.0f, 4.0f, 5.0f);
    box(8.0f, 4.0f, 5.0f, 10.0f);  // neck
    box(16.0f, 10.0f, 10.0f, 16.0f); // head
    constexpr float tint[4][4] = {{1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}};
    const float sx = alongZ ? 0.625f : 1.0f;
    const float sz = alongZ ? 1.0f : 0.625f;
    addLodFace(vertices, worldX + 0.5f - sx / 2, y + 1.0f, worldZ + 0.5f - sz / 2,
               static_cast<int>(BlockFace::Top),
               textureForBlock(block, static_cast<int>(BlockFace::Top)), sx, 0.002f, sz,
               light, tint);
}

void Chunk::addStonecutter(std::vector<float>& vertices, int worldX, int y, int worldZ,
                           float light) {
    constexpr float bodyHeight = 0.58f;
    constexpr float whiteTint[4][4] = {{1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}, {1, 1, 1, 0}};
    constexpr float sawTint[4][4] = {{1, 1, 1, 3}, {1, 1, 1, 3}, {1, 1, 1, 3}, {1, 1, 1, 3}};
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, bodyHeight, 1.0f,
                  TextureTile::StonecutterSide, light);
    addLodFace(vertices, static_cast<float>(worldX), static_cast<float>(y) + bodyHeight,
               static_cast<float>(worldZ), static_cast<int>(BlockFace::Top),
               TextureTile::StonecutterTop, 1.0f, 0.015f, 1.0f, light, whiteTint);
    addLodFace(vertices, static_cast<float>(worldX) + 0.12f,
               static_cast<float>(y) + bodyHeight + 0.045f, static_cast<float>(worldZ) + 0.40f,
               static_cast<int>(BlockFace::Top), TextureTile::StonecutterSaw, 0.76f, 0.018f, 0.20f,
               light, sawTint);
}

// facing: 0 = placed looking north (-z), 1 = east (+x), 2 = south (+z), 3 = west (-x).
// Closed: the board sits on the near edge (the side the player stands on).
// Open: it swings 90 degrees around the left hinge, like Minecraft.
void Chunk::addOakDoor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                       TextureTile tile, float light, int facing, bool open) {
    constexpr float T = 0.1875f; // 3/16 of a block
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    if (!open) {
        switch (facing & 3) {
        case 0:
            z0 = 1.0f - T;
            break;
        case 1:
            x1 = T;
            break;
        case 2:
            z1 = T;
            break;
        default:
            x0 = 1.0f - T;
            break;
        }
    } else {
        switch (facing & 3) {
        case 0:
            x1 = T;
            break;
        case 1:
            z1 = T;
            break;
        case 2:
            x0 = 1.0f - T;
            break;
        default:
            z0 = 1.0f - T;
            break;
        }
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1, tile, light);
}

// Closed: a flat board on the bottom of the block. Open: it stands up on the far edge
// (the side the player was looking at when placing it).
void Chunk::addOakTrapdoor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                           TextureTile tile, float light, int facing, bool open) {
    constexpr float T = 0.1875f;
    if (!open) {
        addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, T, 1.0f, tile, light);
        return;
    }
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    switch (facing & 3) {
    case 0:
        z1 = T;
        break;
    case 1:
        x0 = 1.0f - T;
        break;
    case 2:
        z0 = 1.0f - T;
        break;
    default:
        x1 = T;
        break;
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1, tile, light);
}

// WOOD_FENCES: a fence is a post plus two rails towards every neighbour it joins; a gate is two
// posts with the rails between them (closed) or folded out (open). The boxes come from
// FenceShape.hpp, the texture of each face follows where it sits in the block.
// SHAPED_BLOCKS: a slab, a stairs or a wall. `code` is stairsShapeAt() / wallCodeAt();
// `hiddenFaces` has bit `face` set when the neighbour on that side is a whole block, so the
// faces of the shape that lie on the border of the cell are not drawn. Faces that are inside
// the shape (a step on top of the base of a stair) are left out as well.
void Chunk::addShaped(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                      int code, float skyLight, unsigned hiddenFaces) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float epsilon = 0.0001f;
    BlockBox boxes[MaxShapeBoxes];
    const int count = shapedBoxes(block, code, ShapedUse::Visual, boxes);
    for (int index = 0; index < count; ++index) {
        const float lo[3] = {boxes[index].minX, boxes[index].minY, boxes[index].minZ};
        const float hi[3] = {boxes[index].maxX, boxes[index].maxY, boxes[index].maxZ};
        for (int face = 0; face < 6; ++face) {
            const int axis = face < 2 ? 0 : face < 4 ? 1 : 2;
            const bool positive = face == 1 || face == 2 || face == 5;
            const float plane = positive ? hi[axis] : lo[axis];
            if ((positive ? plane > 1.0f - epsilon : plane < epsilon) &&
                (hiddenFaces & (1u << face)) != 0) {
                continue;
            }
            bool covered = false;
            for (int other = 0; other < count && !covered; ++other) {
                if (other == index)
                    continue;
                const float otherLo[3] = {boxes[other].minX, boxes[other].minY, boxes[other].minZ};
                const float otherHi[3] = {boxes[other].maxX, boxes[other].maxY, boxes[other].maxZ};
                const float otherPlane = positive ? otherLo[axis] : otherHi[axis];
                const float gap = otherPlane - plane;
                if (gap > epsilon || gap < -epsilon)
                    continue;
                const int a = (axis + 1) % 3;
                const int b = (axis + 2) % 3;
                covered = lo[a] >= otherLo[a] - epsilon && hi[a] <= otherHi[a] + epsilon &&
                          lo[b] >= otherLo[b] - epsilon && hi[b] <= otherHi[b] + epsilon;
            }
            if (covered)
                continue;
            const AtlasUvRect uv =
                TextureAtlasLayout::blockTileUv(static_cast<int>(cachedTexture(block, face)));
            const float light = blockFaceLight(static_cast<BlockFace>(face), skyLight);
            for (int corner : order) {
                float p[3];
                for (int k = 0; k < 3; ++k) {
                    p[k] = offsets[face][corner][k] > 0.5f ? hi[k] : lo[k];
                }
                float tu = 0.0f;
                float tv = 0.0f;
                switch (face) {
                case 0:
                    tu = p[2];
                    tv = p[1];
                    break;
                case 1:
                    tu = 1.0f - p[2];
                    tv = p[1];
                    break;
                case 2:
                    tu = p[0];
                    tv = 1.0f - p[2];
                    break;
                case 3:
                    tu = p[0];
                    tv = p[2];
                    break;
                case 4:
                    tu = 1.0f - p[0];
                    tv = p[1];
                    break;
                default:
                    tu = p[0];
                    tv = p[1];
                    break;
                }
                vertices.insert(vertices.end(),
                                {static_cast<float>(worldX) + p[0], static_cast<float>(y) + p[1],
                                 static_cast<float>(worldZ) + p[2], uv.u0 + (uv.u1 - uv.u0) * tu,
                                 uv.vBottom + (uv.vTop - uv.vBottom) * tv, light,
                                 WhiteTint[corner][0], WhiteTint[corner][1], WhiteTint[corner][2],
                                 WhiteTint[corner][3]});
            }
        }
    }
}

void Chunk::addFence(std::vector<float>& vertices, int worldX, int y, int worldZ, TextureTile tile,
                     float light, int joins) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = fenceVisualBoxes(joins, boxes);
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        addTextureBox(vertices, worldX, y, worldZ, b.minX, b.minY, b.minZ, b.maxX, b.maxY, b.maxZ,
                      tile, light);
    }
}

void Chunk::addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light, int facing, bool open) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = gateVisualBoxes(facing, open, boxes);
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        addTextureBox(vertices, worldX, y, worldZ, b.minX, b.minY, b.minZ, b.maxX, b.maxY, b.maxZ,
                      tile, light);
    }
}

// WOOD_SIGNS: a box (see SignShape.hpp) turned round the middle of the cell by `steps` x 22.5
// degrees. The texture of each face follows where it sits in the box, like addTextureBox.
static void addRotatedTextureBox(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                 const BlockBox& box, int steps, TextureTile tile, float light) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float lo[3] = {box.minX, box.minY, box.minZ};
    const float hi[3] = {box.maxX, box.maxY, box.maxZ};
    for (int face = 0; face < 6; ++face) {
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
            }
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
            case 0:
                tu = p[2];
                tv = p[1];
                break;
            case 1:
                tu = 1.0f - p[2];
                tv = p[1];
                break;
            case 2:
                tu = p[0];
                tv = 1.0f - p[2];
                break;
            case 3:
                tu = p[0];
                tv = p[2];
                break;
            case 4:
                tu = 1.0f - p[0];
                tv = p[1];
                break;
            default:
                tu = p[0];
                tv = p[1];
                break;
            }
            float turnedX = 0.0f;
            float turnedZ = 0.0f;
            signRotatePoint(steps, p[0], p[2], turnedX, turnedZ);
            vertices.insert(vertices.end(),
                            {static_cast<float>(worldX) + turnedX, static_cast<float>(y) + p[1],
                             static_cast<float>(worldZ) + turnedZ, uv.u0 + (uv.u1 - uv.u0) * tu,
                             uv.vBottom + (uv.vTop - uv.vBottom) * tv, light, WhiteTint[corner][0],
                             WhiteTint[corner][1], WhiteTint[corner][2], WhiteTint[corner][3]});
        }
    }
}

// A standing sign is a post with a board on top; a wall sign is just the board. rotation = the
// way the front looks (0..15, 22.5 degrees each).
void Chunk::addSign(std::vector<float>& vertices, int worldX, int y, int worldZ, TextureTile tile,
                    float light, bool standing, int rotation) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = signLocalBoxes(standing, boxes);
    for (int index = 0; index < count; ++index) {
        addRotatedTextureBox(vertices, worldX, y, worldZ, boxes[index], rotation, tile, light);
    }
}

// BARS_CHAIN_FIX: a 2/16 post in the middle (full height) plus a 2/16 arm to every
// side listed in `connections`. addTextureBox maps the tile by position, so each arm
// shows the half of the bars texture next to its own edge, like Minecraft.
void Chunk::addIronBars(std::vector<float>& vertices, int worldX, int y, int worldZ,
                        TextureTile tile, float light, int connections) {
    constexpr float lo = 7.0f / 16.0f;
    constexpr float hi = 9.0f / 16.0f;
    addTextureBox(vertices, worldX, y, worldZ, lo, 0.0f, lo, hi, 1.0f, hi, tile, light);
    if (connections & 1) { // north (-z)
        addTextureBox(vertices, worldX, y, worldZ, lo, 0.0f, 0.0f, hi, 1.0f, lo, tile, light);
    }
    if (connections & 2) { // east (+x)
        addTextureBox(vertices, worldX, y, worldZ, hi, 0.0f, lo, 1.0f, 1.0f, hi, tile, light);
    }
    if (connections & 4) { // south (+z)
        addTextureBox(vertices, worldX, y, worldZ, lo, 0.0f, hi, hi, 1.0f, 1.0f, tile, light);
    }
    if (connections & 8) { // west (-x)
        addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, lo, lo, 1.0f, hi, tile, light);
    }
}

// BARS_CHAIN_FIX: like Minecraft, two flat strips crossed in an X, each 3/16 wide, visible
// from both sides. The first strip shows pixels 0..3 of the tile, the second pixels 3..6.
void Chunk::addIronChain(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light) {
    constexpr float halfWidth = 1.5f / 16.0f;
    constexpr float diagonal = 0.70710678f;
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float centerX = static_cast<float>(worldX) + 0.5f;
    const float centerZ = static_cast<float>(worldZ) + 0.5f;
    const float bottom = static_cast<float>(y);
    constexpr int front[6] = {0, 1, 2, 2, 3, 0};
    constexpr int back[6] = {2, 1, 0, 0, 3, 2};
    for (int strip = 0; strip < 2; ++strip) {
        const float dx = diagonal * halfWidth;
        const float dz = (strip == 0 ? diagonal : -diagonal) * halfWidth;
        const float corners[4][3] = {{centerX - dx, bottom, centerZ - dz},
                                     {centerX - dx, bottom + 1.0f, centerZ - dz},
                                     {centerX + dx, bottom + 1.0f, centerZ + dz},
                                     {centerX + dx, bottom, centerZ + dz}};
        const float uLeft = strip == 0 ? 0.0f : 3.0f / 16.0f;
        const float uRight = uLeft + 3.0f / 16.0f;
        const float cornerU[4] = {uLeft, uLeft, uRight, uRight};
        const float cornerV[4] = {0.0f, 1.0f, 1.0f, 0.0f}; // fraction of the height
        for (const int* order : {front, back}) {
            for (int i = 0; i < 6; ++i) {
                const int corner = order[i];
                vertices.insert(vertices.end(),
                                {corners[corner][0], corners[corner][1], corners[corner][2],
                                 uv.u0 + (uv.u1 - uv.u0) * cornerU[corner],
                                 uv.vBottom + (uv.vTop - uv.vBottom) * cornerV[corner], light,
                                 WhiteTint[corner][0], WhiteTint[corner][1], WhiteTint[corner][2],
                                 WhiteTint[corner][3]});
            }
        }
    }
}

// TURTLE_EGGS: 1-4 small eggs lying on the ground. Every egg is a 5x5 base (5/16 tall) with a
// narrower cap (up to 7/16). addTextureBox maps a tile by position, so each box shows the part
// of the egg texture that lies at the same place in the block.
void Chunk::addTurtleEgg(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, int count, float light) {
    constexpr float p = 1.0f / 16.0f;
    struct Spot {
        float x;
        float z;
    };
    constexpr Spot single[1] = {{5.0f, 5.0f}};
    constexpr Spot many[4] = {{2.0f, 3.0f}, {9.0f, 8.0f}, {8.0f, 1.0f}, {2.0f, 9.0f}};
    const Spot* spots = count <= 1 ? single : many;
    const int eggs = count <= 1 ? 1 : std::min(count, 4);
    for (int index = 0; index < eggs; ++index) {
        const float x = spots[index].x;
        const float z = spots[index].z;
        addTextureBox(vertices, worldX, y, worldZ, x * p, 0.0f, z * p, (x + 5.0f) * p, 5 * p,
                      (z + 5.0f) * p, tile, light);
        addTextureBox(vertices, worldX, y, worldZ, (x + 1.0f) * p, 5 * p, (z + 1.0f) * p,
                      (x + 4.0f) * p, 7 * p, (z + 4.0f) * p, tile, light);
    }
}

// BREWING_STAND: like Minecraft, a 2/16 rod (14/16 tall) in the middle and three plates
// (6/16 x 2/16 x 6/16) for the bottles. addTextureBox maps a tile by position, so the rod and
// the plates show the part of their texture that lies at the same place in the block.
void Chunk::addBrewingStand(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            TextureTile standTile, TextureTile baseTile, float light) {
    constexpr float p = 1.0f / 16.0f;
    addTextureBox(vertices, worldX, y, worldZ, 7 * p, 0.0f, 7 * p, 9 * p, 14 * p, 9 * p, standTile,
                  light);
    addTextureBox(vertices, worldX, y, worldZ, 9 * p, 0.0f, 5 * p, 15 * p, 2 * p, 11 * p, baseTile,
                  light); // east plate
    addTextureBox(vertices, worldX, y, worldZ, 2 * p, 0.0f, 1 * p, 8 * p, 2 * p, 7 * p, baseTile,
                  light); // north-west plate
    addTextureBox(vertices, worldX, y, worldZ, 2 * p, 0.0f, 9 * p, 8 * p, 2 * p, 15 * p, baseTile,
                  light); // south-west plate
}

// HOPPER_BLOCK: like the vanilla model. Bowl: a plate at 10..11 (the inside texture on top)
// with four walls 11..16 (the top texture on their rim); under it the funnel 4..10 and the
// spout, which points down or sideways.
void Chunk::addHopper(std::vector<float>& vertices, int worldX, int y, int worldZ, int facing,
                      float light) {
    constexpr float p = 1.0f / 16.0f;
    const TextureTile outside = TextureTile::HopperOutside;
    const TextureTile inside = TextureTile::HopperInside;
    const TextureTile rim = TextureTile::HopperTop;
    // plate with the funnel opening shown on its top face
    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 10 * p, 0.0f, 1.0f, 11 * p, 1.0f, outside,
                       inside, outside, light);
    // four walls
    addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 11 * p, 0.0f, 2 * p, 1.0f, 1.0f, outside,
                       rim, outside, light);
    addTextureBoxTiles(vertices, worldX, y, worldZ, 14 * p, 11 * p, 0.0f, 1.0f, 1.0f, 1.0f, outside,
                       rim, outside, light);
    addTextureBoxTiles(vertices, worldX, y, worldZ, 2 * p, 11 * p, 0.0f, 14 * p, 1.0f, 2 * p,
                       outside, rim, outside, light);
    addTextureBoxTiles(vertices, worldX, y, worldZ, 2 * p, 11 * p, 14 * p, 14 * p, 1.0f, 1.0f,
                       outside, rim, outside, light);
    // funnel
    addTextureBoxTiles(vertices, worldX, y, worldZ, 4 * p, 4 * p, 4 * p, 12 * p, 10 * p, 12 * p,
                       outside, outside, outside, light);
    // spout
    switch (facing) {
    case 1: // north (-z)
        addTextureBoxTiles(vertices, worldX, y, worldZ, 6 * p, 4 * p, 0.0f, 10 * p, 8 * p, 4 * p,
                           outside, outside, outside, light);
        break;
    case 2: // east (+x)
        addTextureBoxTiles(vertices, worldX, y, worldZ, 12 * p, 4 * p, 6 * p, 1.0f, 8 * p, 10 * p,
                           outside, outside, outside, light);
        break;
    case 3: // south (+z)
        addTextureBoxTiles(vertices, worldX, y, worldZ, 6 * p, 4 * p, 12 * p, 10 * p, 8 * p, 1.0f,
                           outside, outside, outside, light);
        break;
    case 4: // west (-x)
        addTextureBoxTiles(vertices, worldX, y, worldZ, 0.0f, 4 * p, 6 * p, 4 * p, 8 * p, 10 * p,
                           outside, outside, outside, light);
        break;
    default: // down
        addTextureBoxTiles(vertices, worldX, y, worldZ, 6 * p, 0.0f, 6 * p, 10 * p, 4 * p, 10 * p,
                           outside, outside, outside, light);
        break;
    }
}

// REDSTONE_PISTON_SHAPE: a box in the piston's own frame. a, b = the two sideways axes, t = along
// the piston (0 = back, 1 = front, the side the head comes out of). tiles: 0 -a, 1 +a, 2 -b, 3 +b,
// 4 back, 5 front. The texture of a side face runs along the piston (its top = the front), like the
// vanilla model.
static void addPistonBox(std::vector<float>& vertices, int worldX, int y, int worldZ, int facing,
                         float a0, float b0, float t0, float a1, float b1, float t1,
                         const TextureTile tiles[6], float light) {
    const auto toWorld = [facing](float a, float b, float t, float out[3]) {
        switch (facing) {
        case 0:
            out[0] = a;
            out[1] = 1.0f - t;
            out[2] = b;
            break; // down
        case 1:
            out[0] = a;
            out[1] = t;
            out[2] = b;
            break; // up
        case 2:
            out[0] = a;
            out[1] = b;
            out[2] = 1.0f - t;
            break; // north (-z)
        case 3:
            out[0] = a;
            out[1] = b;
            out[2] = t;
            break; // south (+z)
        case 4:
            out[0] = 1.0f - t;
            out[1] = b;
            out[2] = a;
            break; // west (-x)
        default:
            out[0] = t;
            out[1] = b;
            out[2] = a;
            break; // east (+x)
        }
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const float lo[3] = {a0, b0, t0};
    const float hi[3] = {a1, b1, t1};
    for (int face = 0; face < 6; ++face) {
        const int axis = face / 2;
        const int side = face % 2;
        const int uAxis = axis == 0 ? 1 : 0;
        const int vAxis = axis == 2 ? 1 : 2;
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tiles[face]));
        float corner[4][5]; // world x, y, z, tu, tv
        const int uSel[4] = {0, 1, 1, 0};
        const int vSel[4] = {0, 0, 1, 1};
        for (int k = 0; k < 4; ++k) {
            float local[3];
            local[axis] = side ? hi[axis] : lo[axis];
            local[uAxis] = uSel[k] ? hi[uAxis] : lo[uAxis];
            local[vAxis] = vSel[k] ? hi[vAxis] : lo[vAxis];
            float w[3];
            toWorld(local[0], local[1], local[2], w);
            corner[k][0] = w[0];
            corner[k][1] = w[1];
            corner[k][2] = w[2];
            corner[k][3] = local[uAxis];
            corner[k][4] = local[vAxis];
        }
        // The engine expects (p1 - p0) x (p3 - p0) to point INTO the block; flip when it does not.
        float origin[3], normal[3];
        toWorld(0.0f, 0.0f, 0.0f, origin);
        float unit[3] = {0.0f, 0.0f, 0.0f};
        unit[axis] = side ? 1.0f : -1.0f;
        toWorld(unit[0], unit[1], unit[2], normal);
        for (int i = 0; i < 3; ++i)
            normal[i] -= origin[i];
        const float e1[3] = {corner[1][0] - corner[0][0], corner[1][1] - corner[0][1],
                             corner[1][2] - corner[0][2]};
        const float e3[3] = {corner[3][0] - corner[0][0], corner[3][1] - corner[0][1],
                             corner[3][2] - corner[0][2]};
        const float cross[3] = {e1[1] * e3[2] - e1[2] * e3[1], e1[2] * e3[0] - e1[0] * e3[2],
                                e1[0] * e3[1] - e1[1] * e3[0]};
        if (cross[0] * normal[0] + cross[1] * normal[1] + cross[2] * normal[2] > 0.0f) {
            for (int i = 0; i < 5; ++i)
                std::swap(corner[1][i], corner[3][i]);
        }
        for (int k : order) {
            vertices.insert(
                vertices.end(),
                {static_cast<float>(worldX) + corner[k][0], static_cast<float>(y) + corner[k][1],
                 static_cast<float>(worldZ) + corner[k][2], uv.u0 + (uv.u1 - uv.u0) * corner[k][3],
                 uv.vBottom + (uv.vTop - uv.vBottom) * corner[k][4], light, WhiteTint[k][0],
                 WhiteTint[k][1], WhiteTint[k][2], WhiteTint[k][3]});
        }
    }
}

void Chunk::addPiston(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                      float light) {
    constexpr float p = 1.0f / 16.0f;
    const int facing = redstone::pistonFacing(block);
    const TextureTile side = TextureTile::PistonSideTexture;
    if (redstone::isPistonHead(block)) {
        const TextureTile front = redstone::pistonSticky(block)
                                      ? TextureTile::PistonTopStickyTexture
                                      : TextureTile::PistonTopTexture;
        const TextureTile plate[6] = {side, side, side, side, side, front};
        addPistonBox(vertices, worldX, y, worldZ, facing, 0.0f, 0.0f, 12 * p, 1.0f, 1.0f, 1.0f,
                     plate, light);
        const TextureTile rod[6] = {side, side, side, side, side, side};
        addPistonBox(vertices, worldX, y, worldZ, facing, 6 * p, 6 * p, 0.0f, 10 * p, 10 * p,
                     12 * p, rod, light);
        return;
    }
    const TextureTile body[6] = {
        side, side, side, side, TextureTile::PistonBottomTexture, TextureTile::PistonInnerTexture};
    addPistonBox(vertices, worldX, y, worldZ, facing, 0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 12 * p, body,
                 light);
    const TextureTile rod[6] = {side, side, side, side, side, side};
    addPistonBox(vertices, worldX, y, worldZ, facing, 6 * p, 6 * p, 12 * p, 10 * p, 10 * p, 1.0f,
                 rod, light);
}

void Chunk::addBanner(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                      float light) {
    int corner = 0;
    // the way the cloth faces: it swings out that way, away from the pole and the wall
    float ax = 0.0f, az = 0.0f, bx = 0.0f, bz = 0.0f;
    signRotatePoint(bannerRotation(block), 0.5f, 0.5f, ax, az);
    signRotatePoint(bannerRotation(block), 0.5f, 1.5f, bx, bz);
    emitBannerModel(block, [&](float x, float py, float z, float u, float v, int, float sway) {
        const auto& plain = WhiteTint[corner++ % 4];
        // BANNER_WAVE: a tint alpha below -0.5 means cloth: -(1 + sway), rg = its direction
        const bool waves = sway > 0.0f;
        const float tint[4] = {waves ? bx - ax : plain[0], waves ? bz - az : plain[1], plain[2],
                               waves ? -1.0f - sway : plain[3]};
        vertices.insert(vertices.end(),
                        {static_cast<float>(worldX) + x, static_cast<float>(y) + py,
                         static_cast<float>(worldZ) + z, u, v, light, tint[0], tint[1], tint[2],
                         tint[3]});
    }, BannerPatterns::instance().get(worldX, y, worldZ));
}

void Chunk::addCauldron(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                        float light) {
    const float u = 1.0f / 16.0f;
    const auto box = [&](float x0, float y0, float z0, float x1, float y1, float z1,
                         TextureTile side, TextureTile top) {
        addTextureBoxTiles(vertices, worldX, y, worldZ, x0 * u, y0 * u, z0 * u, x1 * u, y1 * u,
                           z1 * u, side, top, TextureTile::CauldronBottom, light);
    };
    const TextureTile side = TextureTile::CauldronSide;
    const TextureTile rim = TextureTile::CauldronTop;
    // four walls, open at the top
    box(0, 3, 0, 2, 16, 16, side, rim);
    box(14, 3, 0, 16, 16, 16, side, rim);
    box(2, 3, 0, 14, 16, 2, side, rim);
    box(2, 3, 14, 14, 16, 16, side, rim);
    box(2, 3, 2, 14, 4, 14, TextureTile::CauldronInner, TextureTile::CauldronInner); // floor
    // an L-shaped leg in each corner
    for (float x : {0.0f, 12.0f}) {
        for (float z : {0.0f, 12.0f}) {
            const float wx = x < 8.0f ? 0.0f : 14.0f;
            const float wz = z < 8.0f ? 0.0f : 14.0f;
            box(x, 0, wz, x + 4, 3, wz + 2, side, side);
            box(wx, 0, z < 8.0f ? 2.0f : 12.0f, wx + 2, 3, z < 8.0f ? 4.0f : 14.0f, side, side);
        }
    }
    const int level = cauldronWater(block);
    if (level == 0)
        return;
    // the water surface: 9, 12 or 15 pixels high, blue like the world's water
    const float height = static_cast<float>(6 + 3 * level) * u;
    const AtlasUvRect uv =
        TextureAtlasLayout::blockTileUv(static_cast<int>(TextureTile::Water));
    constexpr float corners[6][2] = {{0, 1}, {0, 0}, {1, 0}, {1, 0}, {1, 1}, {0, 1}};
    for (const auto& corner : corners) {
        const float x = (2.0f + 12.0f * corner[0]) * u;
        const float z = (2.0f + 12.0f * corner[1]) * u;
        vertices.insert(vertices.end(),
                        {static_cast<float>(worldX) + x, static_cast<float>(y) + height,
                         static_cast<float>(worldZ) + z, uv.u0 + (uv.u1 - uv.u0) * x,
                         uv.vBottom + (uv.vTop - uv.vBottom) * z, light, 0.25f, 0.46f, 0.89f,
                         1.0f});
    }
}

void Chunk::addBell(std::vector<float>& vertices, int worldX, int y, int worldZ, Block block,
                    float light) {
    BellBox boxes[5];
    const int count = bellBoxes(block, boxes);
    for (int i = 0; i < count; ++i) {
        const BellBox& b = boxes[i];
        addTextureBox(vertices, worldX, y, worldZ, b.x0 / 16.0f, b.y0 / 16.0f, b.z0 / 16.0f,
                      b.x1 / 16.0f, b.y1 / 16.0f, b.z1 / 16.0f, bellPartTile(b.part, 0), light);
    }
}

void Chunk::addComposter(std::vector<float>& vertices, int worldX, int y, int worldZ, int level,
                         float light) {
    constexpr float wall = 2.0f / 16.0f;
    constexpr float floorHeight = 2.0f / 16.0f;
    constexpr float rimBottom = 14.0f / 16.0f;
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, floorHeight, 1.0f,
                  TextureTile::ComposterBottom, light);
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, floorHeight, 0.0f, wall, rimBottom, 1.0f,
                  TextureTile::ComposterSide, light);
    addTextureBox(vertices, worldX, y, worldZ, 1.0f - wall, floorHeight, 0.0f, 1.0f, rimBottom,
                  1.0f, TextureTile::ComposterSide, light);
    addTextureBox(vertices, worldX, y, worldZ, wall, floorHeight, 0.0f, 1.0f - wall, rimBottom,
                  wall, TextureTile::ComposterSide, light);
    addTextureBox(vertices, worldX, y, worldZ, wall, floorHeight, 1.0f - wall, 1.0f - wall,
                  rimBottom, 1.0f, TextureTile::ComposterSide, light);
    addTextureBox(vertices, worldX, y, worldZ, 0.0f, rimBottom, 0.0f, 1.0f, 1.0f, 1.0f,
                  TextureTile::ComposterTop, light);

    if (level > 0) {
        constexpr float inset = 0.001f;
        const float fillTop =
            floorHeight + static_cast<float>(level) * (rimBottom - floorHeight) / 7.0f;
        const TextureTile compostTile =
            level >= 7 ? TextureTile::ComposterReady : TextureTile::ComposterCompost;
        addTextureBox(vertices, worldX, y, worldZ, wall + inset, floorHeight + inset, wall + inset,
                      1.0f - wall - inset, fillTop, 1.0f - wall - inset, compostTile, light);
    }
}

// Two crossed quads, visible from both sides, nudged randomly like Minecraft.
void Chunk::addPlant(std::vector<float>& vertices, int worldX, int y, int worldZ, TextureTile tile,
                     float light, const float* tint, float height) {
    std::uint32_t hash = static_cast<std::uint32_t>(worldX) * 3129871U ^
                         static_cast<std::uint32_t>(worldZ) * 116129781U;
    hash ^= hash >> 15U;
    hash *= 0x2c1b3c6dU;
    hash ^= hash >> 12U;
    const bool torch = tile == TextureTile::TorchTexture;
    const bool candle = tile >= TextureTile::CandleTexture &&
                        tile <= TextureTile::BlackCandleLitTexture;
    const float offsetX = (torch || candle) ? 0.0f
                                           : (static_cast<float>(hash & 0xffU) / 255.0f - 0.5f) * 0.5f;
    const float offsetZ =
        (torch || candle) ? 0.0f
                          : (static_cast<float>((hash >> 8U) & 0xffU) / 255.0f - 0.5f) * 0.5f;
    const float baseX = static_cast<float>(worldX) + offsetX;
    const float baseZ = static_cast<float>(worldZ) + offsetZ;
    const float baseY = static_cast<float>(y);
    // WIND_FLAGS: the vertex shader moves the top of plants in the wind (headless
    // tests keep plain light values).
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    const bool sways = false;
#else
    const bool sways =
        tile != TextureTile::Fire && tile != TextureTile::Fire2 &&
        tile != TextureTile::TorchTexture && !candle &&
        !((tile >= TextureTile::SeaPickle && tile <= TextureTile::HornCoralFan) ||
          (tile >= TextureTile::DeadTubeCoralBlock &&
           tile <= TextureTile::DeadHornCoralFan))      // SEA_FLOOR
        && !(tile >= TextureTile::PointedDripstoneUpTip // DRIPSTONE_V2: rock does not sway
             && tile <= TextureTile::PointedDripstoneDownFrustum) &&
        !(tile >= TextureTile::PointedDripstoneUpTipMerge &&
          tile <= TextureTile::PointedDripstoneDownBase);
#endif
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float low = torch ? 0.42f : 0.1f;
    const float high = torch ? 0.58f : 0.9f;
    // (x0, z0) -> (x1, z1) for the two diagonals.
    const float diagonals[2][4] = {{low, low, high, high}, {low, high, high, low}};
    for (const auto& d : diagonals) {
        const float corners[4][3] = {{baseX + d[0], baseY, baseZ + d[1]},
                                     {baseX + d[0], baseY + height, baseZ + d[1]},
                                     {baseX + d[2], baseY + height, baseZ + d[3]},
                                     {baseX + d[2], baseY, baseZ + d[3]}};
        constexpr float u[4] = {0.0f, 0.0f, 1.0f, 1.0f};
        constexpr float v[4] = {1.0f, 0.0f, 0.0f, 1.0f};
        constexpr int front[6] = {0, 1, 2, 2, 3, 0};
        constexpr int back[6] = {2, 1, 0, 0, 3, 2};
        for (const int* order : {front, back}) {
            for (int i = 0; i < 6; ++i) {
                const int corner = order[i];
                vertices.insert(
                    vertices.end(),
                    {corners[corner][0], corners[corner][1], corners[corner][2],
                     uv.u0 + (uv.u1 - uv.u0) * u[corner],
                     uv.vTop + (uv.vBottom - uv.vTop) * v[corner],
                     light + (sways ? ((corner == 1 || corner == 2) ? 4.0f : 2.0f) : 0.0f), tint[0],
                     tint[1], tint[2], tint[3]});
            }
        }
    }
}

void Chunk::addNetherPortal(std::vector<float>& vertices, int worldX, int y, int worldZ,
                            TextureTile tile, float light, const float* tint, bool planeAlongX) {
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    constexpr float inset = 0.025f;
    const float x0 = static_cast<float>(worldX) + (planeAlongX ? inset : 0.5f);
    const float x1 = static_cast<float>(worldX) + (planeAlongX ? 1.0f - inset : 0.5f);
    const float z0 = static_cast<float>(worldZ) + (planeAlongX ? 0.5f : inset);
    const float z1 = static_cast<float>(worldZ) + (planeAlongX ? 0.5f : 1.0f - inset);
    const float corners[4][3] = {{x0, static_cast<float>(y), z0},
                                 {x0, static_cast<float>(y + 1), z0},
                                 {x1, static_cast<float>(y + 1), z1},
                                 {x1, static_cast<float>(y), z1}};
    constexpr float u[4] = {0.0f, 0.0f, 1.0f, 1.0f};
    constexpr float v[4] = {1.0f, 0.0f, 0.0f, 1.0f};
    constexpr int front[6] = {0, 1, 2, 2, 3, 0};
    constexpr int back[6] = {2, 1, 0, 0, 3, 2};
    for (const int* order : {front, back}) {
        for (int i = 0; i < 6; ++i) {
            const int corner = order[i];
            vertices.insert(vertices.end(),
                            {corners[corner][0], corners[corner][1], corners[corner][2],
                             uv.u0 + (uv.u1 - uv.u0) * u[corner],
                             uv.vTop + (uv.vBottom - uv.vTop) * v[corner], light, tint[0], tint[1],
                             tint[2], tint[3]});
        }
    }
}

// Lily pads are flat, double-sided water-surface plants rather than crossed foliage.
void Chunk::addLilyPad(std::vector<float>& vertices, int worldX, int y, int worldZ,
                       TextureTile tile, float light, const float* tint) {
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float top = static_cast<float>(y) + 0.94f;
    constexpr float inset = 0.04f;
    const float corners[4][3] = {
        {static_cast<float>(worldX) + inset, top, static_cast<float>(worldZ) + inset},
        {static_cast<float>(worldX) + inset, top, static_cast<float>(worldZ) + 1.0f - inset},
        {static_cast<float>(worldX) + 1.0f - inset, top, static_cast<float>(worldZ) + 1.0f - inset},
        {static_cast<float>(worldX) + 1.0f - inset, top, static_cast<float>(worldZ) + inset}};
    constexpr float u[4] = {0.0f, 0.0f, 1.0f, 1.0f};
    constexpr float v[4] = {1.0f, 0.0f, 0.0f, 1.0f};
    constexpr int front[6] = {0, 1, 2, 2, 3, 0};
    constexpr int back[6] = {2, 1, 0, 0, 3, 2};
    for (const int* order : {front, back}) {
        for (int i = 0; i < 6; ++i) {
            const int corner = order[i];
            vertices.insert(vertices.end(),
                            {corners[corner][0], corners[corner][1], corners[corner][2],
                             uv.u0 + (uv.u1 - uv.u0) * u[corner],
                             uv.vTop + (uv.vBottom - uv.vTop) * v[corner], light, tint[0], tint[1],
                             tint[2], tint[3]});
        }
    }
}

// CHEST_SHAPE: a 14 x 14 x 14 box and the latch on its front (+z).
void Chunk::addChest(std::vector<float>& vertices, int worldX, int y, int worldZ,
                     const TextureTile* tiles, float light) {
    constexpr float corners[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr float uvs[4][2] = {{0, 0}, {0, 1}, {1, 1}, {1, 0}};
    constexpr float shade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    // from / to in sixteenths; (u0, v0)-(u1, v1): the part of the picture
    const auto box = [&](float x0, float y0, float z0, float x1, float y1, float z1, float u0,
                         float v0, float u1, float v1, int picture = -1) { // CHEST_LATCH
        for (int face = 0; face < 6; ++face) {
            const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(tiles[picture < 0 ? face : picture]));
            for (int corner : order) {
                const float* c = corners[face][corner];
                const float u = u0 + (u1 - u0) * uvs[corner][0];
                const float v = v0 + (v1 - v0) * uvs[corner][1];
                vertices.insert(vertices.end(),
                                {static_cast<float>(worldX) + (c[0] > 0 ? x1 : x0) / 16.0f,
                                 static_cast<float>(y) + (c[1] > 0 ? y1 : y0) / 16.0f,
                                 static_cast<float>(worldZ) + (c[2] > 0 ? z1 : z0) / 16.0f,
                                 uv.u0 + (uv.u1 - uv.u0) * u,
                                 uv.vBottom + (uv.vTop - uv.vBottom) * v, light * shade[face], 1.0f,
                                 1.0f, 1.0f, 0.0f});
            }
        }
    };
    box(1, 0, 1, 15, 14, 15, 0.0f, 0.0f, 1.0f, 1.0f);
    box(7, 7, 15, 9, 11, 16, 7.0f / 16.0f, 8.0f / 16.0f, 9.0f / 16.0f, 12.0f / 16.0f,
        static_cast<int>(BlockFace::Front));
}

void Chunk::addFlowerPot(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light) {
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float u[4] = {0.0f, 0.0f, 1.0f, 1.0f};
    constexpr float v[4] = {1.0f, 0.0f, 0.0f, 1.0f};
    const float lower = 3.0f / 16.0f;
    const float upper = 4.0f / 16.0f;
    const float bottom = static_cast<float>(y) + 1.0f / 16.0f;
    const float top = static_cast<float>(y) + 7.0f / 16.0f;
    const float lowX = static_cast<float>(worldX) + 0.5f - lower;
    const float highX = static_cast<float>(worldX) + 0.5f + lower;
    const float topLowX = static_cast<float>(worldX) + 0.5f - upper;
    const float topHighX = static_cast<float>(worldX) + 0.5f + upper;
    const float lowZ = static_cast<float>(worldZ) + 0.5f - lower;
    const float highZ = static_cast<float>(worldZ) + 0.5f + lower;
    const float topLowZ = static_cast<float>(worldZ) + 0.5f - upper;
    const float topHighZ = static_cast<float>(worldZ) + 0.5f + upper;
    const float sides[4][4][3] = {{{lowX, bottom, highZ},
                                   {topLowX, top, topHighZ},
                                   {topHighX, top, topHighZ},
                                   {highX, bottom, highZ}},
                                  {{highX, bottom, lowZ},
                                   {topHighX, top, topLowZ},
                                   {topLowX, top, topLowZ},
                                   {lowX, bottom, lowZ}},
                                  {{lowX, bottom, lowZ},
                                   {topLowX, top, topLowZ},
                                   {topLowX, top, topHighZ},
                                   {lowX, bottom, highZ}},
                                  {{highX, bottom, highZ},
                                   {topHighX, top, topHighZ},
                                   {topHighX, top, topLowZ},
                                   {highX, bottom, lowZ}}};
    for (const auto& side : sides) {
        for (int corner : order) {
            vertices.insert(vertices.end(), {side[corner][0], side[corner][1], side[corner][2],
                                             uv.u0 + (uv.u1 - uv.u0) * u[corner],
                                             uv.vTop + (uv.vBottom - uv.vTop) * v[corner], light,
                                             1.0f, 1.0f, 1.0f, 0.0f});
        }
    }

    const float insideLowX = static_cast<float>(worldX) + 0.5f - 2.0f / 16.0f;
    const float insideHighX = static_cast<float>(worldX) + 0.5f + 2.0f / 16.0f;
    const float insideLowZ = static_cast<float>(worldZ) + 0.5f - 2.0f / 16.0f;
    const float insideHighZ = static_cast<float>(worldZ) + 0.5f + 2.0f / 16.0f;
    const float rim[4][4][3] = {{{topLowX, top, insideHighZ},
                                 {topLowX, top, topHighZ},
                                 {topHighX, top, topHighZ},
                                 {topHighX, top, insideHighZ}},
                                {{topLowX, top, topLowZ},
                                 {topLowX, top, insideLowZ},
                                 {topHighX, top, insideLowZ},
                                 {topHighX, top, topLowZ}},
                                {{topLowX, top, topHighZ},
                                 {topLowX, top, topLowZ},
                                 {insideLowX, top, insideLowZ},
                                 {insideLowX, top, insideHighZ}},
                                {{insideHighX, top, insideHighZ},
                                 {insideHighX, top, insideLowZ},
                                 {topHighX, top, topLowZ},
                                 {topHighX, top, topHighZ}}};
    for (const auto& strip : rim) {
        for (int corner : order) {
            vertices.insert(vertices.end(), {strip[corner][0], strip[corner][1], strip[corner][2],
                                             uv.u0 + (uv.u1 - uv.u0) * u[corner],
                                             uv.vTop + (uv.vBottom - uv.vTop) * v[corner], light,
                                             1.0f, 1.0f, 1.0f, 0.0f});
        }
    }

    const float cavity[4][3] = {{insideLowX, static_cast<float>(y) + 4.0f / 16.0f, insideHighZ},
                                {insideLowX, static_cast<float>(y) + 4.0f / 16.0f, insideLowZ},
                                {insideHighX, static_cast<float>(y) + 4.0f / 16.0f, insideLowZ},
                                {insideHighX, static_cast<float>(y) + 4.0f / 16.0f, insideHighZ}};
    for (int corner : order) {
        vertices.insert(vertices.end(), {cavity[corner][0], cavity[corner][1], cavity[corner][2],
                                         uv.u0 + (uv.u1 - uv.u0) * u[corner],
                                         uv.vTop + (uv.vBottom - uv.vTop) * v[corner], light, 0.18f,
                                         0.12f, 0.08f, 0.0f});
    }
}

// BIOME_SNOW_LAYER: one face of a box that is only `height` tall.
void Chunk::addLayerFace(std::vector<float>& vertices, float x, float y, float z, int face,
                         TextureTile tile, float light, float height) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const bool side =
        face != static_cast<int>(BlockFace::Top) && face != static_cast<int>(BlockFace::Bottom);
    for (int corner : order) {
        float v = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;
        // Side faces only show the bottom slice of the texture.
        if (side && uvCorners[corner][1] != 0.0f) {
            v = uv.vBottom + (uv.vTop - uv.vBottom) * height;
        }
        vertices.insert(vertices.end(),
                        {x + offsets[face][corner][0], y + offsets[face][corner][1] * height,
                         z + offsets[face][corner][2], uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1,
                         v, light, 1.0f, 1.0f, 1.0f, 0.0f});
    }
}

// RAILS: an alpha-cutout track sheet. Its four corners rise to meet the raised rail cell
// on ascending shapes; corner shapes use the dedicated curved-rail texture.
void Chunk::addRail(std::vector<float>& vertices, int worldX, int y, int worldZ, Block state,
                    float light) {
    constexpr float corner[4][2] = {{0.0f, 1.0f}, {0.0f, 0.0f}, {1.0f, 0.0f}, {1.0f, 1.0f}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const int shape = railShape(state);
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
        static_cast<int>(textureForBlock(state, static_cast<int>(BlockFace::Top))));
    for (int index : order) {
        float x = corner[index][0];
        float z = corner[index][1];
        float u = x;
        float v = 1.0f - z;
        if (shape == 1) {
            const float old = u;
            u = 1.0f - v;
            v = old;
        } else if (shape == 7 || shape == 9) {
            const float old = u;
            u = v;
            v = old;
        }
        float rise = 0.0f;
        switch (shape) {
        case 2:
            rise = x * 1.0f;
            break;
        case 3:
            rise = (1.0f - x) * 1.0f;
            break;
        case 4:
            rise = (1.0f - z) * 1.0f;
            break;
        case 5:
            rise = z * 1.0f;
            break;
        default:
            break;
        }
        vertices.insert(vertices.end(),
                        {static_cast<float>(worldX) + x, static_cast<float>(y) + 0.0625f + rise,
                         static_cast<float>(worldZ) + z, uv.u0 + (uv.u1 - uv.u0) * u,
                         uv.vBottom + (uv.vTop - uv.vBottom) * v, light, 1.0f, 1.0f, 1.0f, 0.0f});
    }
}

// BED: like addLayerFace, but the top and bottom texture is turned by `rotation` quarter
// turns (clockwise seen from above) so the pillow follows the facing of the bed.
void Chunk::addBedFace(std::vector<float>& vertices, float x, float y, float z, int face,
                       TextureTile tile, float light, float height, int rotation, float red,
                       float green, float blue) {
    const bool flat =
        face == static_cast<int>(BlockFace::Top) || face == static_cast<int>(BlockFace::Bottom);
    if (!flat) {
        addLayerFace(vertices, x, y, z, face, tile, light, height);
        return;
    }
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    for (int corner : order) {
        // Corner position inside the cell, centred, turned back into the texture's own
        // orientation (image up = north, image right = east).
        float a = offsets[face][corner][0] - 0.5f;
        float b = offsets[face][corner][2] - 0.5f;
        for (int turn = 0; turn < (rotation & 3); ++turn) {
            const float previousA = a;
            a = b;
            b = -previousA;
        }
        const float across = a + 0.5f; // 0 = left edge of the image
        const float down = b + 0.5f;   // 0 = top edge of the image
        vertices.insert(vertices.end(),
                        {x + offsets[face][corner][0], y + offsets[face][corner][1] * height,
                         z + offsets[face][corner][2], uv.u0 + (uv.u1 - uv.u0) * across,
                         uv.vTop + (uv.vBottom - uv.vTop) * down, light, red, green, blue, 0.0f});
    }
}

void Chunk::upload(const std::vector<float>& solid, const std::vector<float>& water) {
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    (void)solid;
    (void)water;
#else
    // WATER_GEN: solid vertices first, water after them in the same buffer.
    cancelPendingUpload(); // SLICED_UPLOAD
    waterFirst = static_cast<GLsizei>(solid.size() / 10);
    waterCount = static_cast<GLsizei>(water.size() / 10);
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);

    vertexCount = waterFirst;
    openVertexCount = waterFirst; // CAVE_CULL (applyMesh narrows it)
    glGenVertexArrays(1, &vao);
    glGenBuffers(1, &vbo);
    glBindVertexArray(vao);
    glBindBuffer(GL_ARRAY_BUFFER, vbo);
    // MESH_FAST: solid and water vertices go straight into one buffer (no copy).
    glBufferData(GL_ARRAY_BUFFER,
                 static_cast<GLsizeiptr>((solid.size() + water.size()) * sizeof(float)), nullptr,
                 GL_STATIC_DRAW);
    if (!solid.empty()) {
        glBufferSubData(GL_ARRAY_BUFFER, 0, static_cast<GLsizeiptr>(solid.size() * sizeof(float)),
                        solid.data());
    }
    if (!water.empty()) {
        glBufferSubData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(solid.size() * sizeof(float)),
                        static_cast<GLsizeiptr>(water.size() * sizeof(float)), water.data());
    }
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
#endif
}

// WATER_SMOOTH: one face of a water cell. The top vertices of the cell sit at the height of
// their corner; side faces only show the matching slice of the texture.
void Chunk::addWaterFace(std::vector<float>& vertices, float x, float y, float z, int face,
                         TextureTile tile, float light, const float* cornerHeights,
                         const float* tint) {
    constexpr float offsets[6][4][3] = {
        {{0, 0, 0}, {0, 1, 0}, {0, 1, 1}, {0, 0, 1}}, {{1, 0, 1}, {1, 1, 1}, {1, 1, 0}, {1, 0, 0}},
        {{0, 1, 1}, {0, 1, 0}, {1, 1, 0}, {1, 1, 1}}, {{0, 0, 0}, {0, 0, 1}, {1, 0, 1}, {1, 0, 0}},
        {{1, 0, 0}, {1, 1, 0}, {0, 1, 0}, {0, 0, 0}}, {{0, 0, 1}, {0, 1, 1}, {1, 1, 1}, {1, 0, 1}}};
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    constexpr float uvCorners[4][2] = {{0.0f, 0.0f}, {0.0f, 1.0f}, {1.0f, 1.0f}, {1.0f, 0.0f}};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const bool side =
        face != static_cast<int>(BlockFace::Top) && face != static_cast<int>(BlockFace::Bottom);
    for (int corner : order) {
        const float offsetX = offsets[face][corner][0];
        const float offsetY = offsets[face][corner][1];
        const float offsetZ = offsets[face][corner][2];
        const float cornerHeight =
            cornerHeights[(offsetZ > 0.5f ? 2 : 0) + (offsetX > 0.5f ? 1 : 0)];
        float v = uvCorners[corner][1] == 0.0f ? uv.vBottom : uv.vTop;
        if (side && uvCorners[corner][1] != 0.0f) {
            v = uv.vBottom + (uv.vTop - uv.vBottom) * cornerHeight;
        }
        vertices.insert(vertices.end(), {x + offsetX, y + (offsetY > 0.5f ? cornerHeight : 0.0f),
                                         z + offsetZ, uvCorners[corner][0] == 0.0f ? uv.u0 : uv.u1,
                                         v, light, tint[0], tint[1], tint[2], tint[3]});
    }
}
// SLICED_UPLOAD-BEGIN
void Chunk::cancelPendingUpload() {
#if !defined(MINI_VOXEL_HEADLESS_TESTS)
    if (pendingVbo != 0)
        glDeleteBuffers(1, &pendingVbo);
    if (pendingVao != 0)
        glDeleteVertexArrays(1, &pendingVao);
#endif
    pendingVbo = 0;
    pendingVao = 0;
    std::vector<float>().swap(pendingSolid);
    std::vector<float>().swap(pendingWater);
    pendingUploaded = 0;
    pendingOpenFloats = static_cast<std::size_t>(-1);
    pendingDrawRanges = {};
    pendingHasVerticalSections = false;
}

void Chunk::beginUpload(MeshData&& data, bool simplified) {
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    (void)data;
    (void)simplified;
#else
    cancelPendingUpload();
    pendingSolid = std::move(data.solid);
    pendingWater = std::move(data.water);
    pendingUploaded = 0;
    pendingSimplified = simplified;
    pendingOpenFloats = data.openFloats;
    pendingDrawRanges = data.sections;
    pendingHasVerticalSections = data.hasVerticalSections;
    glGenVertexArrays(1, &pendingVao);
    glGenBuffers(1, &pendingVbo);
    glBindVertexArray(pendingVao);
    glBindBuffer(GL_ARRAY_BUFFER, pendingVbo);
    glBufferData(
        GL_ARRAY_BUFFER,
        static_cast<GLsizeiptr>((pendingSolid.size() + pendingWater.size()) * sizeof(float)),
        nullptr, GL_STATIC_DRAW);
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
#endif
}

bool Chunk::continueUpload(std::size_t maxFloats) {
#if defined(MINI_VOXEL_HEADLESS_TESTS)
    (void)maxFloats;
    return true;
#else
    if (pendingVbo == 0)
        return true;
    const std::size_t solidSize = pendingSolid.size();
    const std::size_t total = solidSize + pendingWater.size();
    glBindBuffer(GL_ARRAY_BUFFER, pendingVbo);
    std::size_t budget = maxFloats;
    while (budget > 0 && pendingUploaded < total) {
        const float* source = nullptr;
        std::size_t available = 0;
        if (pendingUploaded < solidSize) {
            source = pendingSolid.data() + pendingUploaded;
            available = solidSize - pendingUploaded;
        } else {
            const std::size_t offset = pendingUploaded - solidSize;
            source = pendingWater.data() + offset;
            available = pendingWater.size() - offset;
        }
        const std::size_t count = available < budget ? available : budget;
        glBufferSubData(GL_ARRAY_BUFFER, static_cast<GLintptr>(pendingUploaded * sizeof(float)),
                        static_cast<GLsizeiptr>(count * sizeof(float)), source);
        pendingUploaded += count;
        budget -= count;
    }
    if (pendingUploaded < total)
        return false;

    // Complete: swap the new buffers in and drop the old ones.
    waterFirst = static_cast<GLsizei>(solidSize / 10);
    waterCount = static_cast<GLsizei>(pendingWater.size() / 10);
    vertexCount = waterFirst;
    openVertexCount = vertexCount;
    if (pendingOpenFloats / 10 < static_cast<std::size_t>(vertexCount)) {
        openVertexCount = static_cast<GLsizei>(pendingOpenFloats / 10);
    }
    drawRanges = pendingDrawRanges;
    hasVerticalSections = pendingHasVerticalSections;
    if (vao != 0)
        glDeleteVertexArrays(1, &vao);
    if (vbo != 0)
        glDeleteBuffers(1, &vbo);
    vao = pendingVao;
    vbo = pendingVbo;
    pendingVao = 0;
    pendingVbo = 0;
    simplifiedMesh = pendingSimplified;
    std::vector<float>().swap(pendingSolid);
    std::vector<float>().swap(pendingWater);
    pendingUploaded = 0;
    return true;
#endif
}
// SLICED_UPLOAD-END
