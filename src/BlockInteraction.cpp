#include "BlockInteraction.hpp"
#include "BannerPatterns.hpp"
#include "BannerShape.hpp"
#include <cstdlib>
#include <iostream> // REDSTONE_PORTAL_CORNERS
#include <vector>

#include "SignShape.hpp" // WOOD_SIGNS
#include "Tools.hpp"
#include "World.hpp"

#include <algorithm>
#include <chrono> // HONEY_BOTTLE
#include <cmath>
#include <map>
#include <random>
#include <tuple>

// BANNER_DESIGNS: the item a placed banner gives back.
static Block bannerDrop(int x, int y, int z, Block placed) {
    const int color = bannerColor(placed);
    const auto layers = BannerPatterns::instance().get(x, y, z);
    const int design = layers.empty() ? -1 : BannerPatterns::instance().design(color, layers);
    return design < 0 ? bannerBlock(color)
                      : static_cast<Block>(static_cast<int>(Block::BannerDesign0) + design);
}

// BELL: a floor bell stands on a block, a wall or ceiling bell hangs from one.
static bool bellSupported(const World& world, Block bell, int x, int y, int z) {
    static const int dirX[4] = {0, 1, 0, -1};
    static const int dirZ[4] = {-1, 0, 1, 0};
    if (bellAttach(bell) == BellFloor)
        return world.isSolidAtBlock(x, y - 1, z);
    if (bellAttach(bell) == BellCeiling)
        return world.isSolidAtBlock(x, y + 1, z);
    return world.isSolidAtBlock(x - dirX[bellFacing(bell)], y, z - dirZ[bellFacing(bell)]);
}

namespace {

bool randomDrop(int chanceDenominator) {
    static thread_local std::mt19937 generator{std::random_device{}()};
    return std::uniform_int_distribution<int>(1, chanceDenominator)(generator) == 1;
}

int randomInt(int minimum, int maximum) {
    static thread_local std::mt19937 generator{std::random_device{}()};
    return std::uniform_int_distribution<int>(minimum, maximum)(generator);
}

bool randomPercent(int chancePercent) {
    static thread_local std::mt19937 generator{std::random_device{}()};
    return std::uniform_int_distribution<int>(1, 100)(generator) <= chancePercent;
}

int compostingChance(const ItemStack& stack) {
    if (stack.isCraftItem()) {
        switch (stack.craftItem) {
        case CraftItem::MelonSeeds: // MELON_STEMS
        case CraftItem::PumpkinSeeds:
        case CraftItem::BeetrootSeeds: // BEETROOT_SEEDS
        case CraftItem::WheatSeeds:
        case CraftItem::DriedKelp:
        case CraftItem::SweetBerries:
        case CraftItem::GlowBerries:
            return 30;
        case CraftItem::Kelp:
        case CraftItem::SugarCane:
        case CraftItem::MelonSlice:
            return 50;
        case CraftItem::Apple:
        case CraftItem::Wheat:
        case CraftItem::Carrot:
        case CraftItem::Potato:
        case CraftItem::Beetroot: // BEETROOT_FOOD
        case CraftItem::PoisonousPotato:
            return 65;
        case CraftItem::Bread:
        case CraftItem::BakedPotato:
            return 85;
        default:
            return 0;
        }
    }

    if (stack.type == Block::HayBlock)
        return 85;
    if (isLeavesBlock(stack.type))
        return 30;
    if (stack.type == Block::Kelp || stack.type == Block::DriedKelpBlock ||
        stack.type == Block::SugarCane || stack.type == Block::ShortGrass ||
        stack.type == Block::Fern || stack.type == Block::LargeFern ||
        stack.type == Block::LeafLitter || stack.type == Block::Bush) {
        return 50;
    }
    if (stack.type == Block::Dandelion || stack.type == Block::Poppy ||
        (stack.type >= Block::AzureBluet && stack.type <= Block::Allium) ||
        stack.type == Block::LilyOfTheValley ||
        (stack.type >= Block::PinkTulip && stack.type <= Block::WhiteTulip) ||
        stack.type == Block::Lilac || stack.type == Block::Peony || stack.type == Block::RoseBush ||
        stack.type == Block::Sunflower || stack.type == Block::BlueOrchid ||
        stack.type == Block::CactusFlower || stack.type == Block::Wildflowers) {
        return 65;
    }
    return 0;
}

CraftItem cropItem(Block crop) {
    if (isWheatCrop(crop))
        return CraftItem::Wheat;
    if (isCarrotCrop(crop))
        return CraftItem::Carrot;
    if (isPotatoCrop(crop))
        return CraftItem::Potato;
    if (crop >= Block::BeetrootStage0 && crop <= Block::BeetrootStage3)
        return CraftItem::Beetroot; // FARM_FIXES
    if (isNetherWartCrop(crop))
        return CraftItem::NetherWart;
    return CraftItem::None;
}

int dropCrop(DroppedItems& droppedItems, Block crop, Vec3 position) {
    const int stage = cropGrowthStage(crop);
    if (stage < 0)
        return 0;
    if (isStemBlock(crop)) { // MELON_STEMS: a broken stem gives one seed
        const CraftItem seed =
            crop <= Block::MelonStem7 ? CraftItem::MelonSeeds : CraftItem::PumpkinSeeds;
        return droppedItems.spawnCraftStack(seed, 1, position) ? 1 : -1;
    }
    if (crop >= Block::BeetrootStage0 && crop <= Block::BeetrootStage3) { // FARM_FIXES
        if (stage < 3) {                                                  // BEETROOT_SEEDS
            return droppedItems.spawnCraftStack(CraftItem::BeetrootSeeds, 1, position) ? 1 : -1;
        }
        if (!droppedItems.spawnCraftStack(CraftItem::Beetroot, 1, position))
            return -1;
        if (droppedItems.spawnCraftStack(CraftItem::BeetrootSeeds, randomInt(1, 4), position)) {
            return 2;
        }
        droppedItems.removeLast();
        return -1;
    }
    if (isNetherWartCrop(crop)) {
        const int count = stage < 3 ? 1 : randomInt(2, 4);
        return droppedItems.spawnCraftStack(CraftItem::NetherWart, count, position) ? 1 : -1;
    }
    if (isWheatCrop(crop)) {
        if (stage < 7) {
            return droppedItems.spawnCraftStack(CraftItem::WheatSeeds, 1, position) ? 1 : -1;
        }
        const int seedCount = 1 + (randomDrop(2) ? 1 : 0) + (randomDrop(2) ? 1 : 0);
        if (!droppedItems.spawnCraftStack(CraftItem::Wheat, 1, position))
            return -1;
        if (droppedItems.spawnCraftStack(CraftItem::WheatSeeds, seedCount, position)) {
            return 2;
        }
        droppedItems.removeLast();
        return -1;
    }

    const int count =
        stage < cropMaxGrowthStage(crop)
            ? 1
            : (1 + (randomDrop(3) ? 1 : 0) + (randomDrop(3) ? 1 : 0) + (randomDrop(3) ? 1 : 0));
    if (!droppedItems.spawnCraftStack(cropItem(crop), count, position))
        return -1;
    if (isPotatoCrop(crop) && stage == 7 && randomDrop(50)) {
        if (droppedItems.spawnCraftStack(CraftItem::PoisonousPotato, 1, position)) {
            return 2;
        }
        droppedItems.removeLast();
        return -1;
    }
    return 1;
}

bool isHoe(ToolType tool) {
    return tool == ToolType::WoodenHoe || tool == ToolType::StoneHoe || tool == ToolType::IronHoe ||
           tool == ToolType::GoldHoe || tool == ToolType::CopperHoe ||
           tool == ToolType::DiamondHoe || tool == ToolType::NetheriteHoe;
}

// SNOWBALL: any shovel turns snow into snowballs.
bool isShovelTool(ToolType tool) {
    return tool == ToolType::WoodenShovel || tool == ToolType::StoneShovel ||
           tool == ToolType::IronShovel || tool == ToolType::GoldShovel ||
           tool == ToolType::CopperShovel || tool == ToolType::DiamondShovel ||
           tool == ToolType::NetheriteShovel;
}

bool isPlantableCrop(CraftItem item) {
    return item == CraftItem::WheatSeeds || item == CraftItem::Carrot ||
           item == CraftItem::Potato || item == CraftItem::SweetBerries ||
           item == CraftItem::MelonSeeds || item == CraftItem::PumpkinSeeds || // MELON_STEMS
           item == CraftItem::BeetrootSeeds || item == CraftItem::NetherWart;  // NETHER_WART
}

Block cropForItem(CraftItem item) {
    if (item == CraftItem::WheatSeeds)
        return Block::WheatStage0;
    if (item == CraftItem::Carrot)
        return Block::CarrotStage0;
    if (item == CraftItem::Potato)
        return Block::PotatoStage0;
    if (item == CraftItem::SweetBerries)
        return Block::SweetBerryBush0;
    if (item == CraftItem::MelonSeeds)
        return Block::MelonStem0; // MELON_STEMS
    if (item == CraftItem::PumpkinSeeds)
        return Block::PumpkinStem0;
    if (item == CraftItem::BeetrootSeeds)
        return Block::BeetrootStage0; // BEETROOT_SEEDS
    if (item == CraftItem::NetherWart)
        return Block::NetherWartStage0;
    return Block::Air;
}

bool supportsSweetBerryBush(Block block) {
    return block == Block::Grass || block == Block::Dirt || block == Block::CoarseDirt ||
           block == Block::Podzol || isFarmlandBlock(block);
}

bool isSapling(Block block) {
    return isAnySapling(block);
}

Block saplingLog(Block sapling) {
    switch (sapling) {
    case Block::SpruceSapling:
        return Block::SpruceLog;
    case Block::BirchSapling:
        return Block::BirchLog;
    case Block::DarkOakSapling:
        return Block::DarkOakLog;
    case Block::CherrySapling:
        return Block::CherryLog;
    case Block::PaleOakSapling:
        return Block::PaleOakLog;
    case Block::JungleSapling:
        return Block::JungleLog; // REDSTONE_NEW_SAPLINGS
    case Block::AcaciaSapling:
        return Block::AcaciaLog;
    default:
        return Block::Wood;
    }
}

Block saplingLeaves(Block sapling) {
    switch (sapling) {
    case Block::SpruceSapling:
        return Block::SpruceLeaves;
    case Block::BirchSapling:
        return Block::BirchLeaves;
    case Block::DarkOakSapling:
        return Block::DarkOakLeaves;
    case Block::CherrySapling:
        return Block::CherryLeaves;
    case Block::PaleOakSapling:
        return Block::PaleOakLeaves;
    case Block::JungleSapling:
        return Block::JungleLeaves; // REDSTONE_NEW_SAPLINGS
    case Block::AcaciaSapling:
        return Block::AcaciaLeaves;
    default:
        return Block::Leaves;
    }
}

bool canGrowOn(Block block) {
    return block == Block::Grass || block == Block::Dirt || block == Block::CoarseDirt ||
           block == Block::Podzol || block == Block::RootedDirt || block == Block::MossBlock;
}

// REDSTONE_SAPLING_UNIFY: real tree shapes. Dark oak and pale oak require the 2x2 sapling
// arrangement used by Minecraft.
unsigned treeRandomState = 88172645u;
int treeRand(int n) {
    treeRandomState ^= treeRandomState << 13;
    treeRandomState ^= treeRandomState >> 17;
    treeRandomState ^= treeRandomState << 5;
    return static_cast<int>(treeRandomState % static_cast<unsigned>(n));
}

// Free for a trunk or for leaves: nothing there, a small plant, or a sapling.
bool treeCellFree(Block b) {
    return b == Block::Air || isSapling(b) || b == Block::ShortGrass || b == Block::ShortDryGrass ||
           b == Block::TallDryGrass || b == Block::TallDryGrassTop || b == Block::TallGrass ||
           b == Block::Snow;
}

struct TreeCell {
    int x, y, z;
};

bool growSapling(World& world, int x, int y, int z, Block sapling) {
    if (!isSapling(sapling))
        return false;
    const bool big = sapling == Block::DarkOakSapling || sapling == Block::PaleOakSapling;
    const Block log = saplingLog(sapling);
    const Block leaves = saplingLeaves(sapling);

    // Trunk columns: one, or a 2x2 square of the same sapling that contains this one.
    std::vector<TreeCell> columns;
    float centerX = static_cast<float>(x) + 0.5f;
    float centerZ = static_cast<float>(z) + 0.5f;
    if (big) {
        bool found = false;
        for (int ox = x - 1; ox <= x && !found; ++ox) {
            for (int oz = z - 1; oz <= z && !found; ++oz) {
                bool all = true;
                for (int i = 0; i < 4 && all; ++i) {
                    Block b = Block::Air;
                    all =
                        world.tryGetBlockAtWorld(ox + (i & 1), y, oz + (i >> 1), b) && b == sapling;
                }
                if (!all)
                    continue;
                found = true;
                for (int i = 0; i < 4; ++i)
                    columns.push_back({ox + (i & 1), y, oz + (i >> 1)});
                centerX = static_cast<float>(ox) + 1.0f;
                centerZ = static_cast<float>(oz) + 1.0f;
            }
        }
        if (!found)
            return false;
    } else {
        columns.push_back({x, y, z});
    }

    Block soil = Block::Air;
    if (!world.tryGetBlockAtWorld(columns[0].x, y - 1, columns[0].z, soil) || !canGrowOn(soil)) {
        return false;
    }

    int height = 5;
    switch (sapling) {
    case Block::OakSapling:
        height = 4 + treeRand(3);
        break;
    case Block::BirchSapling:
        height = 5 + treeRand(3);
        break;
    case Block::SpruceSapling:
        height = 6 + treeRand(4);
        break;
    case Block::CherrySapling:
        height = 5 + treeRand(3);
        break;
    case Block::JungleSapling:
        height = 6 + treeRand(4);
        break; // REDSTONE_NEW_SAPLINGS
    case Block::AcaciaSapling:
        height = 4 + treeRand(2);
        break;
    default:
        height = 6 + treeRand(3);
        break;
    }
    const int top = y + height - 1; // the highest trunk cell
    if (top + 3 >= Chunk::Height)
        return false;

    // The trunk needs room all the way up.
    for (const TreeCell& column : columns) {
        for (int yy = y; yy <= top; ++yy) {
            Block b = Block::Air;
            if (!world.tryGetBlockAtWorld(column.x, yy, column.z, b))
                return false;
            if (!treeCellFree(b) && !isLeavesBlock(b))
                return false;
        }
    }

    std::vector<TreeCell> leafCells;
    if (big) {
        for (int ly = top - 3; ly <= top + 1; ++ly) {
            const float radius = ly == top + 1   ? 2.2f
                                 : ly == top     ? 3.2f
                                 : ly == top - 1 ? 3.6f
                                 : ly == top - 2 ? 3.4f
                                                 : 2.8f;
            for (int px = x - 5; px <= x + 5; ++px) {
                for (int pz = z - 5; pz <= z + 5; ++pz) {
                    const float dx = static_cast<float>(px) + 0.5f - centerX;
                    const float dz = static_cast<float>(pz) + 0.5f - centerZ;
                    const float d2 = dx * dx + dz * dz;
                    if (d2 > radius * radius)
                        continue;
                    const float inner = radius - 0.9f;
                    if (d2 > inner * inner && treeRand(3) == 0)
                        continue;
                    leafCells.push_back({px, ly, pz});
                }
            }
        }
    } else if (sapling == Block::SpruceSapling) {
        for (int ly = top + 1; ly >= y + 2; --ly) {
            const int k = top + 1 - ly;
            const int r = std::min(3, (k + 1) / 2);
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    if (std::abs(dx) + std::abs(dz) > r + (r >= 2 ? 1 : 0))
                        continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    } else if (sapling == Block::AcaciaSapling) { // REDSTONE_NEW_SAPLINGS: a wide, flat top
        for (int ly = top; ly <= top + 1; ++ly) {
            const int r = ly == top ? 3 : 2;
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    if (std::abs(dx) == r && std::abs(dz) == r)
                        continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    } else if (sapling == Block::CherrySapling) {
        for (int ly = top - 1; ly <= top + 1; ++ly) {
            const int r = ly == top + 1 ? 2 : 3;
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    if (std::abs(dx) == r && std::abs(dz) == r)
                        continue;
                    if ((std::abs(dx) == r || std::abs(dz) == r) && treeRand(4) == 0)
                        continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    } else {
        for (int ly = top - 2; ly <= top + 1; ++ly) {
            const int r = ly <= top - 1 ? 2 : 1;
            for (int dx = -r; dx <= r; ++dx) {
                for (int dz = -r; dz <= r; ++dz) {
                    const bool corner = std::abs(dx) == r && std::abs(dz) == r;
                    if (corner && (ly == top + 1 || treeRand(2) == 0))
                        continue;
                    leafCells.push_back({x + dx, ly, z + dz});
                }
            }
        }
    }

    for (const TreeCell& cell : leafCells) {
        Block b = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, b) || !treeCellFree(b))
            continue;
        world.setBlockAtWorld(cell.x, cell.y, cell.z, leaves);
    }
    for (const TreeCell& column : columns) {
        for (int yy = y; yy <= top; ++yy) {
            if (!world.setBlockAtWorld(column.x, yy, column.z, log))
                return false;
        }
    }
    return true;
}

bool hasNearbyWater(const World& world, int x, int y, int z) {
    for (int dx = -4; dx <= 4; ++dx) {
        for (int dz = -4; dz <= 4; ++dz) {
            for (int dy = -1; dy <= 1; ++dy) {
                Block block = Block::Air;
                if (world.tryGetBlockAtWorld(x + dx, y + dy, z + dz, block) && isAnyWater(block)) {
                    return true;
                }
            }
        }
    }
    return false;
}

// BIOME_EXPANSION_V9_BLOCKS: every tall plant is a bottom block with its top at +1.
bool isTallPlantBottom(Block block) {
    return block == Block::TallGrass || block == Block::LargeFern || block == Block::Lilac ||
           block == Block::Peony || block == Block::RoseBush || block == Block::Sunflower ||
           block == Block::TallSeagrass || block == Block::TallDryGrass; // SEAGRASS / DRY_GRASS
}

bool isTallPlantTop(Block block) {
    return block == Block::TallGrassTop || block == Block::LargeFernTop ||
           block == Block::LilacTop || block == Block::PeonyTop || block == Block::RoseBushTop ||
           block == Block::SunflowerTop || block == Block::TallSeagrassTop ||
           block == Block::TallDryGrassTop; // SEAGRASS / DRY_GRASS
}

// Blocks that survive breaking as a placeable item.  The upper half of tall
// flowers and every berry stage deliberately become the same base item.
Block plantDrop(Block block) {
    if (isLadderBlock(block)) // LADDER
        return Block::LadderNorth;
    if (isWallTorch(block)) // WALL_TORCH
        return Block::Torch;
    switch (block) {
    case Block::Dandelion:
    case Block::Poppy:
    case Block::AzureBluet:
    case Block::OxeyeDaisy:
    case Block::Cornflower:
    case Block::RedTulip:
    case Block::OrangeTulip:
    case Block::WhiteTulip:
    case Block::PinkTulip:
    case Block::Allium:
    case Block::LilyOfTheValley:
    case Block::Bush:
    case Block::BlueOrchid: // BLUE_ORCHID
    case Block::CactusFlower:
    case Block::FireflyBush:
    case Block::SugarCane:
    case Block::Wildflowers:
    case Block::CrimsonFungus:
    case Block::WarpedFungus:
    case Block::CrimsonRoots:
    case Block::WarpedRoots:
    case Block::NetherSprouts:
    case Block::TwistingVines:
    case Block::RedMushroom:
    case Block::BrownMushroom:
        return block;
    case Block::ShortDryGrass:
        return block;
    case Block::TallDryGrass:
    case Block::TallDryGrassTop:
        return Block::ShortDryGrass;
    case Block::TubeCoral:
    case Block::BrainCoral:
    case Block::BubbleCoral:
    case Block::FireCoral:
    case Block::HornCoral:
    case Block::TubeCoralFan:
    case Block::BrainCoralFan:
    case Block::BubbleCoralFan:
    case Block::FireCoralFan:
    case Block::HornCoralFan:
    case Block::DeadTubeCoral:
    case Block::DeadBrainCoral:
    case Block::DeadBubbleCoral:
    case Block::DeadFireCoral:
    case Block::DeadHornCoral:
    case Block::DeadTubeCoralFan:
    case Block::DeadBrainCoralFan:
    case Block::DeadBubbleCoralFan:
    case Block::DeadFireCoralFan:
    case Block::DeadHornCoralFan:
        return block;
    case Block::Lilac:
    case Block::LilacTop:
        return Block::Lilac;
    case Block::Peony:
    case Block::PeonyTop:
        return Block::Peony;
    case Block::RoseBush:
    case Block::RoseBushTop:
        return Block::RoseBush;
    case Block::Sunflower:
    case Block::SunflowerTop:
        return Block::Sunflower;
    case Block::SweetBerryBush0:
    case Block::SweetBerryBush1:
    case Block::SweetBerryBush2:
    case Block::SweetBerryBush3:
        return Block::SweetBerryBush0;
    default:
        return Block::Air;
    }
}

// BIOME_SNOW_LAYER: a layer of snow cannot hang in the air.
void clearSnowLayer(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (world.tryGetBlockAtWorld(x, y, z, block) && block == Block::SnowLayer) {
        world.setBlockAtWorld(x, y, z, Block::Air);
    }
}

// Removes the plant in this cell together with the other half of a tall plant.
void clearPlantCell(World& world, int x, int y, int z) {
    { // DRIPSTONE_ITEM: pointed dripstone has its own rules (breakPointedDripstone)
        Block pointedCell = Block::Air;
        if (world.tryGetBlockAtWorld(x, y, z, pointedCell) && isPointedDripstone(pointedCell)) {
            return;
        }
    }
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPlantBlock(block))
        return;
    // Aquatic plants leave their water cell behind instead of creating a hole.
    world.setBlockAtWorld(x, y, z, isWaterPlantBlock(block) ? Block::Water : Block::Air);
    Block other = Block::Air;
    if (isTallPlantBottom(block)) {
        if (world.tryGetBlockAtWorld(x, y + 1, z, other) &&
            other == static_cast<Block>(static_cast<int>(block) + 1)) {
            clearPlantCell(world, x, y + 1, z);
        }
    } else if (isTallPlantTop(block)) {
        if (world.tryGetBlockAtWorld(x, y - 1, z, other) &&
            other == static_cast<Block>(static_cast<int>(block) - 1)) {
            clearPlantCell(world, x, y - 1, z);
        }
    }
}

// DRIPSTONE_V2: the shape of a cell of pointed dripstone follows its neighbours in the
// column, like in Minecraft:
//   * in front of the tip there is the tip of the opposite kind: a merged tip (or a plain
//     tip when the merge was undone);
//   * in front of it there is nothing of the same kind: a tip;
//   * in front of it there is a tip: a frustum;
//   * otherwise a base when nothing of the same kind is behind it (the root), else a middle.
// False when a neighbour is in a chunk that is not loaded (then nothing is changed).
bool pointedShapeAt(World& world, int x, int y, int z, bool up, bool mergeOpposing,
                    PointedThickness& shape) {
    const int tipStep = up ? 1 : -1;
    Block inFront = Block::Air;
    Block behind = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + tipStep, z, inFront) ||
        !world.tryGetBlockAtWorld(x, y - tipStep, z, behind)) {
        return false;
    }
    const bool frontIsPointed = isPointedDripstone(inFront);
    if (frontIsPointed && isStalagmiteBlock(inFront) != up) {
        shape = (mergeOpposing || pointedThickness(inFront) == PointedThickness::TipMerge)
                    ? PointedThickness::TipMerge
                    : PointedThickness::Tip;
        return true;
    }
    if (!frontIsPointed) {
        shape = PointedThickness::Tip;
        return true;
    }
    const PointedThickness frontShape = pointedThickness(inFront);
    if (frontShape == PointedThickness::Tip || frontShape == PointedThickness::TipMerge) {
        shape = PointedThickness::Frustum;
        return true;
    }
    const bool behindIsSame = isPointedDripstone(behind) && isStalagmiteBlock(behind) == up;
    shape = behindIsSame ? PointedThickness::Middle : PointedThickness::Base;
    return true;
}

// Gives a cell of pointed dripstone the shape its neighbours ask for (nothing happens to
// other blocks). True when the cell changed.
bool refreshPointedCell(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block))
        return false;
    const bool up = isStalagmiteBlock(block);
    PointedThickness shape = PointedThickness::Tip;
    if (!pointedShapeAt(world, x, y, z, up, pointedThickness(block) == PointedThickness::TipMerge,
                        shape)) {
        return false;
    }
    const Block wanted = makePointedDripstone(up, shape);
    if (wanted == block)
        return false;
    return world.setBlockAtWorld(x, y, z, wanted);
}

// Like Minecraft, a change runs down the column: when a cell changes its shape, the cell
// behind it (towards the root, `step` cells at a time) may have to change as well.
void refreshPointedColumn(World& world, int x, int y, int z, int step) {
    for (int i = 0; i < 24; ++i) {
        if (!refreshPointedCell(world, x, y, z))
            return;
        y += step;
    }
}

// DRIPSTONE: pointed dripstone cannot hang in the air or stand on nothing. Starting at
// (x, y, z), removes a column of pointed dripstone: direction +1 goes up (stalagmites
// standing on a block that was broken), -1 goes down (stalactites hanging from it).
// The cell where the column ended (for example a tip of the opposite kind that touched it)
// gets its shape back.
// DRIPSTONE_ITEM: every cell of pointed dripstone that goes while it is broken drops one item
// (Block::PointedDripstoneUpTip is the item). The cells are remembered here and the caller drops
// them once the block is really gone.
std::vector<Vec3>& pointedDropList() {
    static std::vector<Vec3> list;
    return list;
}

void rememberPointedDrop(int x, int y, int z) {
    pointedDropList().push_back(
        {static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.4f, static_cast<float>(z) + 0.5f});
}

void dropPointedDripstone(DroppedItems& droppedItems) {
    std::vector<Vec3>& list = pointedDropList();
    for (const Vec3& position : list)
        droppedItems.spawn(Block::PointedDripstoneUpTip, position);
    list.clear();
}

// DRIPSTONE_FALLING: stalactites that lose their rock fall as a column (defined further down).
bool stalactitesFall();
bool startStalactiteFall(World& world, int x, int topY, int z, int length);
bool dripIsStalactite(Block block);

// DRIPSTONE_INTERACTION: a stalactite fell. The cells are already gone; tell the game where it
// landed (the first block under the tip that is not air, water or a plant).
void announceStalactiteFall(World& world, int x, int z, int topY, int tipY) {
    const DripstoneEvents& events = dripstoneEvents();
    if (!events.onStalactiteFall)
        return;
    int landingY = tipY - 1;
    for (int y = tipY - 1; y >= 0; --y) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block))
            break;
        landingY = y;
        if (block != Block::Air && !isAnyWater(block) &&
            (!isPlantBlock(block) || isPointedDripstone(block))) {
            break;
        }
    }
    events.onStalactiteFall(x, z, topY, tipY, landingY, topY - tipY + 1);
}

void clearDripstoneColumn(World& world, int x, int y, int z, int direction) {
    if (direction < 0 && stalactitesFall()) { // DRIPSTONE_FALLING: it falls, it does not vanish
        int length = 0;
        for (int yy = y; length < 24; --yy) {
            Block cell = Block::Air;
            if (!world.tryGetBlockAtWorld(x, yy, z, cell) || !dripIsStalactite(cell))
                break;
            ++length;
        }
        if (length > 0 && startStalactiteFall(world, x, y, z, length)) {
            refreshPointedCell(world, x, y - length,
                               z); // a tip below that touched it is plain again
            return;
        }
    }
    const int firstY = y;
    int removed = 0;
    for (int step = 0; step < 24; ++step) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block))
            break;
        if (isStalagmiteBlock(block) != (direction > 0))
            break;
        world.setBlockAtWorld(x, y, z, Block::Air);
        rememberPointedDrop(x, y, z); // DRIPSTONE_ITEM
        ++removed;
        y += direction;
    }
    if (removed > 0 && direction < 0)
        announceStalactiteFall(world, x, z, firstY, firstY - removed + 1);
    refreshPointedCell(world, x, y, z);
}

// DRIPSTONE_V2: breaking a cell of pointed dripstone. A stalagmite takes the cells above
// it with it, a stalactite the cells below it (they would fall); the cell on the root side
// becomes the new tip.
void breakPointedDripstone(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isPointedDripstone(block))
        return;
    const bool up = isStalagmiteBlock(block);
    const int tipStep = up ? 1 : -1;
    world.setBlockAtWorld(x, y, z, Block::Air);
    rememberPointedDrop(x, y, z); // DRIPSTONE_ITEM
    clearDripstoneColumn(world, x, y + tipStep, z, tipStep);
    refreshPointedColumn(world, x, y - tipStep, z, -tipStep);
}

// DRIPSTONE_ITEM: placing pointed dripstone. The tip points away from the rock it stands on or
// hangs from: up when there is a solid block (or a stalagmite) under the cell, down when there is
// one above it; the clicked face decides which is tried first (the bottom face: down first). A
// plant in the cell is built over. It needs no room for the player (no collision).
bool placePointedDripstone(World& world, Inventory& inventory, const BlockRayHit& hit) {
    const BlockPosition at = hit.placement;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination))
        return false;
    const bool plant = isPlantBlock(destination) && !isPointedDripstone(destination);
    if (destination != Block::Air && !plant)
        return false;

    const auto hasRoot = [&](bool up) {
        const int rootY = at.y + (up ? -1 : 1);
        Block root = Block::Air;
        if (!world.tryGetBlockAtWorld(at.x, rootY, at.z, root))
            return false;
        if (isPointedDripstone(root))
            return isStalagmiteBlock(root) == up;
        return world.isSolidAtBlock(at.x, rootY, at.z);
    };
    const bool firstTry = hit.face != BlockFace::Bottom; // up first, unless the bottom face
    bool up = firstTry;
    if (!hasRoot(firstTry)) {
        if (!hasRoot(!firstTry))
            return false;
        up = !firstTry;
    }

    if (plant)
        clearPlantCell(world, at.x, at.y, at.z);
    const int tipStep = up ? 1 : -1;
    if (!world.setBlockAtWorld(at.x, at.y, at.z, makePointedDripstone(up, PointedThickness::Tip))) {
        return false;
    }
    PointedThickness shape = PointedThickness::Tip;
    if (pointedShapeAt(world, at.x, at.y, at.z, up, true, shape)) { // true: join the opposite tip
        world.setBlockAtWorld(at.x, at.y, at.z, makePointedDripstone(up, shape));
    }
    refreshPointedColumn(world, at.x, at.y - tipStep, at.z,
                         -tipStep);                        // the old tip is not a tip now
    refreshPointedCell(world, at.x, at.y + tipStep, at.z); // a tip in front joins in
    return inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
}

int doorFacingFromLook(Vec3 lookDirection) {
    if (std::abs(lookDirection.x) > std::abs(lookDirection.z)) {
        return lookDirection.x > 0.0f ? 1 : 3;
    }
    return lookDirection.z > 0.0f ? 2 : 0;
}

} // namespace

bool placeOakDoor(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
                  const std::function<bool(int, int, int)>& blockedByPlayer) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack& stack = inventory.slot(slot);
    if (!stack.isCraftItem() || !isDoorItem(stack.craftItem) || stack.count <= 0)
        return false;
    const int doorWood = doorItemWoodType(stack.craftItem); // WOOD_DOORS

    const BlockPosition at = isPlantBlock(hit.blockType) ? hit.block : hit.placement;
    Block lower = Block::Air;
    Block upper = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, lower) ||
        !world.tryGetBlockAtWorld(at.x, at.y + 1, at.z, upper) ||
        (lower != Block::Air && !isPlantBlock(lower)) ||
        (upper != Block::Air && !isPlantBlock(upper)) ||
        !world.isSolidAtBlock(at.x, at.y - 1, at.z) ||
        (blockedByPlayer &&
         (blockedByPlayer(at.x, at.y, at.z) || blockedByPlayer(at.x, at.y + 1, at.z)))) {
        return false;
    }

    const int facing = doorFacingFromLook(lookDirection);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, makeWoodDoorBlock(doorWood, false, facing, false)))
        return false;
    if (!world.setBlockAtWorld(at.x, at.y + 1, at.z,
                               makeWoodDoorBlock(doorWood, true, facing, false))) {
        world.setBlockAtWorld(at.x, at.y, at.z, lower);
        return false;
    }
    if (inventory.remove(slot, 1))
        return true;
    world.setBlockAtWorld(at.x, at.y, at.z, lower);
    world.setBlockAtWorld(at.x, at.y + 1, at.z, upper);
    return false;
}

// WOOD_FENCES: places the fence gate of the selected slot. It faces the way the player looks
// (the rails run across that direction). A plant in the cell is built over.
bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
                    const std::function<bool(int, int, int)>& blockedByPlayer) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack stack = inventory.slot(slot);
    if (stack.isCraftItem() || stack.count <= 0 || !isFenceGateItemBlock(stack.type)) {
        return false;
    }
    const BlockPosition at = isPlantBlock(hit.blockType) ? hit.block : hit.placement;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination) ||
        (destination != Block::Air && !isPlantBlock(destination)) ||
        (blockedByPlayer && blockedByPlayer(at.x, at.y, at.z))) {
        return false;
    }
    if (isPlantBlock(destination))
        clearPlantCell(world, at.x, at.y, at.z);
    const Block gate =
        makeFenceGateBlock(fenceGateWoodType(stack.type), doorFacingFromLook(lookDirection), false);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, gate))
        return false;
    if (!inventory.remove(slot, 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, destination);
        return false;
    }
    return true;
}

// SHAPED_BLOCKS: places the slab, stairs or wall in the selected slot, like Minecraft:
//  * slab: bottom half when the top face of a block is clicked, top half for the bottom face,
//    and for a side face the half that was clicked; a slab clicked on its free half becomes a
//    double slab;
//  * stairs: facing the way the player looks, upside down like the slab rule;
//  * wall: its arms come from the neighbours.
bool placeShapedBlock(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 origin,
                      Vec3 lookDirection,
                      const std::function<bool(int, int, int)>& blockedByPlayer) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack stack = inventory.slot(slot);
    if (stack.isCraftItem() || stack.isTool() || stack.isArmor() || stack.count <= 0 ||
        !isShapedItemBlock(stack.type)) {
        return false;
    }
    const int family = shapedFamilyIndex(stack.type);
    const ShapedKind kind = shapedKindOf(stack.type);

    // Height (0 .. 1) at which the ray touched the block it hit.
    const Vec3 direction = normalize(lookDirection);
    const float hitY = origin.y + direction.y * hit.distance - static_cast<float>(hit.block.y);
    const bool sideFace = hit.face != BlockFace::Top && hit.face != BlockFace::Bottom;

    if (kind == ShapedKind::Slab && isShapedSlab(hit.blockType) &&
        !isShapedDoubleSlab(hit.blockType) && shapedFamilyIndex(hit.blockType) == family) {
        const int half = shapedSlabHalf(hit.blockType);
        const bool merges = half == ShapedBottom
                                ? (hit.face == BlockFace::Top || (sideFace && hitY > 0.5f))
                                : (hit.face == BlockFace::Bottom || (sideFace && hitY < 0.5f));
        if (merges) {
            if (blockedByPlayer && blockedByPlayer(hit.block.x, hit.block.y, hit.block.z)) {
                return false;
            }
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                       shapedSlabBlock(family, ShapedDouble))) {
                return false;
            }
            if (!inventory.remove(slot, 1)) {
                world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, hit.blockType);
                return false;
            }
            return true;
        }
    }

    // Plants and snow layers are built over: the block goes into their own cell.
    const bool replaceHit = (isPlantBlock(hit.blockType) && !isPointedDripstone(hit.blockType)) ||
                            hit.blockType == Block::SnowLayer;
    const BlockPosition at = replaceHit ? hit.block : hit.placement;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination) ||
        (destination != Block::Air && !isPlantBlock(destination) &&
         destination != Block::SnowLayer && !isAnyWater(destination)) ||
        isPointedDripstone(destination) || (blockedByPlayer && blockedByPlayer(at.x, at.y, at.z))) {
        return false;
    }

    int half = ShapedBottom;
    if (!replaceHit) {
        half = hit.face == BlockFace::Top      ? ShapedBottom
               : hit.face == BlockFace::Bottom ? ShapedTop
                                               : (hitY > 0.5f ? ShapedTop : ShapedBottom);
    }
    const int facing = std::abs(direction.x) > std::abs(direction.z) ? (direction.x > 0.0f ? 1 : 3)
                                                                     : (direction.z > 0.0f ? 2 : 0);
    const Block placed = kind == ShapedKind::Slab     ? shapedSlabBlock(family, half)
                         : kind == ShapedKind::Stairs ? shapedStairsBlock(family, facing, half)
                                                      : shapedWallBlock(family);

    clearPlantCell(world, at.x, at.y, at.z);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, placed))
        return false;
    if (!inventory.remove(slot, 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, destination);
        return false;
    }
    return true;
}

// WOOD_SIGNS: places the sign of the selected slot. On top of a block it stands, its front turned
// towards the player (22.5 degree steps); on the side of a block it hangs flat on the wall. It
// needs a solid block under it / behind it. A plant in the cell is built over.
bool placeSign(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack stack = inventory.slot(slot);
    if (stack.isCraftItem() || stack.count <= 0 || !isSignItemBlock(stack.type))
        return false;
    const int woodType = signWoodType(stack.type);
    const auto sturdy = [&world](int x, int y, int z) {
        Block block = Block::Air;
        return world.tryGetBlockAtWorld(x, y, z, block) && world.isSolidAtBlock(x, y, z) &&
               !isOakDoorBlock(block) && !isOakTrapdoorBlock(block) && !isFenceBlock(block) &&
               !isFenceGateBlock(block) && !isSignBlock(block);
    };
    const int standingRotation = signRotationFromLook(lookDirection.x, lookDirection.z);
    BlockPosition at = hit.placement;
    Block sign = Block::Air;
    if (isPlantBlock(hit.blockType)) {
        // Aiming at a plant: the sign takes its cell and stands on what is below it.
        at = hit.block;
        if (!sturdy(at.x, at.y - 1, at.z))
            return false;
        sign = makeStandingSign(woodType, standingRotation);
    } else if (hit.face == BlockFace::Top) {
        if (!sturdy(hit.block.x, hit.block.y, hit.block.z))
            return false;
        sign = makeStandingSign(woodType, standingRotation);
    } else if (hit.face == BlockFace::Bottom) {
        return false;
    } else {
        if (!sturdy(hit.block.x, hit.block.y, hit.block.z))
            return false;
        // The front looks away from the wall, the way the face that was clicked looks.
        int facing = 0; // Front: +z, south
        if (hit.face == BlockFace::Right)
            facing = 1; // +x, east
        else if (hit.face == BlockFace::Back)
            facing = 2; // -z, north
        else if (hit.face == BlockFace::Left)
            facing = 3; // -x, west
        sign = makeWallSign(woodType, facing);
    }
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination) ||
        (destination != Block::Air && !isPlantBlock(destination))) {
        return false;
    }
    if (isPlantBlock(destination))
        clearPlantCell(world, at.x, at.y, at.z);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, sign))
        return false;
    if (!inventory.remove(slot, 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, destination);
        return false;
    }
    return true;
}

bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, block))
        return false;
    if (isCandleBlock(block))
        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                     candleWithLit(block, !isCandleLit(block)));
    if (redstone::isRedstoneLever(block))
        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                     redstone::toggleLever(block));
    if (redstone::isRedstoneButton(block))
        return world.activateRedstoneButton(hit.block.x, hit.block.y, hit.block.z);
    if (redstone::isRepeater(block))
        return world.cycleRedstoneRepeater(hit.block.x, hit.block.y, hit.block.z);
    if (redstone::isComparator(block))
        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                     redstone::cycleComparatorMode(block));
    if (redstone::isNoteBlock(block)) // REDSTONE_NOTE_DAYLIGHT: next note
        return world.setBlockAtWorld(
            hit.block.x, hit.block.y, hit.block.z,
            redstone::noteBlockBlock((redstone::noteBlockNote(block) + 1) % 25,
                                     redstone::noteBlockPowered(block)));
    if (redstone::isDaylightSensor(block)) // normal <-> inverted (the power is recomputed)
        return world.setBlockAtWorld(
            hit.block.x, hit.block.y, hit.block.z,
            redstone::daylightSensorBlock(!redstone::daylightSensorInverted(block),
                                          redstone::daylightSensorPower(block)));
    if (isOakDoorBlock(block)) {
        const int lowerY = isOakDoorTop(block) ? hit.block.y - 1 : hit.block.y;
        Block lower = Block::Air;
        Block upper = Block::Air;
        if (!world.tryGetBlockAtWorld(hit.block.x, lowerY, hit.block.z, lower) ||
            !world.tryGetBlockAtWorld(hit.block.x, lowerY + 1, hit.block.z, upper) ||
            !isOakDoorBlock(lower) || isOakDoorTop(lower) || !isOakDoorBlock(upper) ||
            !isOakDoorTop(upper) || oakDoorFacing(lower) != oakDoorFacing(upper) ||
            isOakDoorOpen(lower) != isOakDoorOpen(upper))
            return false;
        const bool open = !isOakDoorOpen(lower);
        if (!world.setBlockAtWorld(
                hit.block.x, lowerY, hit.block.z,
                makeWoodDoorBlock(woodDoorType(lower), false, oakDoorFacing(lower), open))) {
            return false;
        }
        if (!world.setBlockAtWorld(
                hit.block.x, lowerY + 1, hit.block.z,
                makeWoodDoorBlock(woodDoorType(lower), true, oakDoorFacing(lower), open))) {
            world.setBlockAtWorld(hit.block.x, lowerY, hit.block.z, lower);
            return false;
        }
        return true;
    }
    if (isOakTrapdoorBlock(block)) {
        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                     makeWoodTrapdoorBlock(woodTrapdoorType(block),
                                                           oakTrapdoorFacing(block),
                                                           !isOakTrapdoorOpen(block)));
    }
    if (isFenceGateBlock(block)) { // WOOD_FENCES
        return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                     makeFenceGateBlock(fenceGateWoodType(block),
                                                        fenceGateFacing(block),
                                                        !isFenceGateOpen(block)));
    }
    return false;
}

bool igniteNetherPortal(World& world, const BlockRayHit& hit) {
    Block clicked = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, clicked) ||
        clicked != Block::Obsidian) {
        std::cerr << "[PORTAL] the clicked block is not obsidian\n"; // REDSTONE_PORTAL_CORNERS
        return false;
    }

    // Find a 4x5 perimeter with a 2x3 opening that contains the clicked frame block.
    for (int axis = 0; axis < 2; ++axis) {
        for (int widthOffset = 0; widthOffset < 4; ++widthOffset) {
            const int startX = axis == 0 ? hit.block.x - widthOffset : hit.block.x;
            const int startZ = axis == 1 ? hit.block.z - widthOffset : hit.block.z;
            for (int heightOffset = 0; heightOffset < 5; ++heightOffset) {
                const int bottomY = hit.block.y - heightOffset;
                bool valid = true;
                bool needsIgnition = false;
                for (int w = 0; w < 4 && valid; ++w) {
                    for (int h = 0; h < 5; ++h) {
                        const bool frame = w == 0 || w == 3 || h == 0 || h == 4;
                        if ((w == 0 || w == 3) && (h == 0 || h == 4))
                            continue; // REDSTONE_PORTAL_CORNERS: corners are optional
                        const int x = startX + (axis == 0 ? w : 0);
                        const int z = startZ + (axis == 1 ? w : 0);
                        Block found = Block::Air;
                        if (!world.tryGetBlockAtWorld(x, bottomY + h, z, found) ||
                            (frame ? found != Block::Obsidian
                                   : (found != Block::Air && found != Block::NetherPortalX &&
                                      found != Block::NetherPortalZ))) {
                            valid = false;
                            break;
                        }
                        if (!frame && found == Block::Air)
                            needsIgnition = true;
                    }
                }
                if (!valid || !needsIgnition)
                    continue;
                const Block portal = axis == 0 ? Block::NetherPortalX : Block::NetherPortalZ;
                for (int w = 1; w <= 2; ++w) {
                    for (int h = 1; h <= 3; ++h) {
                        const int x = startX + (axis == 0 ? w : 0);
                        const int z = startZ + (axis == 1 ? w : 0);
                        if (!world.setBlockAtWorld(x, bottomY + h, z, portal))
                            return false;
                    }
                }
                return true;
            }
        }
    }
    std::cerr << "[PORTAL] no valid frame: needs obsidian 4 wide x 5 tall (corners optional), "
                 "an empty 2x3 inside, click an obsidian frame block\n"; // REDSTONE_PORTAL_CORNERS
    return false;
}

// WOOD_SIGNS: a standing sign needs a block under it, a wall sign a block behind it. Called when
// the block at x, y, z has just been removed: the signs that were on it drop as items.
void dropUnsupportedSigns(World& world, DroppedItems& droppedItems, int x, int y, int z) {
    const auto pop = [&world, &droppedItems](int signX, int signY, int signZ, Block sign) {
        if (!world.setBlockAtWorld(signX, signY, signZ, Block::Air))
            return;
        droppedItems.spawn(makeStandingSign(signWoodType(sign), 0),
                           Vec3{static_cast<float>(signX) + 0.5f, static_cast<float>(signY) + 0.5f,
                                static_cast<float>(signZ) + 0.5f});
    };
    Block above = Block::Air;
    if (world.tryGetBlockAtWorld(x, y + 1, z, above) && isStandingSignBlock(above)) {
        pop(x, y + 1, z, above);
    }
    // wall signs next to the block: the one on the +z side looks +z (facing 0), and so on
    constexpr int sideX[4] = {0, 1, 0, -1};
    constexpr int sideZ[4] = {1, 0, -1, 0};
    for (int facing = 0; facing < 4; ++facing) {
        Block side = Block::Air;
        if (world.tryGetBlockAtWorld(x + sideX[facing], y, z + sideZ[facing], side) &&
            isWallSignBlock(side) && signRotation(side) == facing * 4) {
            pop(x + sideX[facing], y, z + sideZ[facing], side);
        }
    }
    // BANNER: the one standing on the block, and the wall banners hanging on it.
    Block top = Block::Air;
    if (world.tryGetBlockAtWorld(x, y + 1, z, top) && isBannerBlock(top) && !isWallBanner(top) &&
        world.setBlockAtWorld(x, y + 1, z, Block::Air))
        droppedItems.spawn(bannerDrop(x, y + 1, z, top), Vec3{x + 0.5f, y + 1.5f, z + 0.5f});
    for (int facing = 0; facing < 4; ++facing) {
        Block side = Block::Air;
        const int bx = x + sideX[facing], bz = z + sideZ[facing];
        if (world.tryGetBlockAtWorld(bx, y, bz, side) && isBannerBlock(side) &&
            bannerState(side) == 16 + facing && world.setBlockAtWorld(bx, y, bz, Block::Air))
            droppedItems.spawn(bannerDrop(bx, y, bz, side), Vec3{bx + 0.5f, y + 0.5f, bz + 0.5f});
    }
    // BELL: the bells around that hung on or stood on this block drop too.
    constexpr int near[6][3] = {{1, 0, 0},  {-1, 0, 0}, {0, 1, 0},
                                {0, -1, 0}, {0, 0, 1},  {0, 0, -1}};
    for (const auto& d : near) {
        const int bx = x + d[0], by = y + d[1], bz = z + d[2];
        Block bell = Block::Air;
        if (world.tryGetBlockAtWorld(bx, by, bz, bell) && isBellBlock(bell) &&
            !bellSupported(world, bell, bx, by, bz) &&
            world.setBlockAtWorld(bx, by, bz, Block::Air)) {
            droppedItems.spawn(Block::BellState0, Vec3{bx + 0.5f, by + 0.5f, bz + 0.5f});
        }
    }
}

static bool breakTargetedBlockOnly(World& world, DroppedItems& droppedItems, BlockBreakParticles& particles,
                        Inventory& inventory, std::size_t toolSlot, const BlockRayHit& hit) {
    const auto spawnBreakBurst = [&](Block type, Vec3 position) {
        particles.spawnBurst(type, position,
                             world.breakParticleTint(type, hit.block.x, hit.block.z));
    };
    Block actual = Block::Air;
    // BIOME_SNOW_LAYER: breaks instantly and leaves nothing behind.
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        actual == Block::SnowLayer) {
        world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air);
        { // SNOWBALL: a shovel gets a snowball from the layer
            const ItemStack& layerTool = inventory.slot(toolSlot);
            if (layerTool.isTool() && isShovelTool(layerTool.tool)) {
                droppedItems.spawnCraftStack(CraftItem::Snowball, 1,
                                             {static_cast<float>(hit.block.x) + 0.5f,
                                              static_cast<float>(hit.block.y) + 0.4f,
                                              static_cast<float>(hit.block.z) + 0.5f});
            }
        }
        spawnBreakBurst(Block::Snow,
                        {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                         static_cast<float>(hit.block.z)});
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isOakDoorBlock(actual)) {
        const int lowerY = isOakDoorTop(actual) ? hit.block.y - 1 : hit.block.y;
        Block lower = Block::Air;
        Block upper = Block::Air;
        if (!world.tryGetBlockAtWorld(hit.block.x, lowerY, hit.block.z, lower) ||
            !world.tryGetBlockAtWorld(hit.block.x, lowerY + 1, hit.block.z, upper) ||
            !isOakDoorBlock(lower) || isOakDoorTop(lower) || !isOakDoorBlock(upper) ||
            !isOakDoorTop(upper))
            return false;
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.4f,
                            static_cast<float>(hit.block.z) + 0.5f};
        if (!droppedItems.spawnCraftStack(doorItemOf(woodDoorType(actual)), 1, position))
            return false;
        if (!world.setBlockAtWorld(hit.block.x, lowerY, hit.block.z, Block::Air) ||
            !world.setBlockAtWorld(hit.block.x, lowerY + 1, hit.block.z, Block::Air)) {
            world.setBlockAtWorld(hit.block.x, lowerY, hit.block.z, lower);
            world.setBlockAtWorld(hit.block.x, lowerY + 1, hit.block.z, upper);
            droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                                 static_cast<float>(hit.block.z)});
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isOakTrapdoorBlock(actual)) {
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.4f,
                            static_cast<float>(hit.block.z) + 0.5f};
        if (!droppedItems.spawn(makeWoodTrapdoorBlock(woodTrapdoorType(actual), 0, false),
                                position))
            return false;
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                                 static_cast<float>(hit.block.z)});
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isSignBlock(actual)) { // WOOD_SIGNS: the item is always the standing sign, turn 0
        const Block dropped = makeStandingSign(signWoodType(actual), 0);
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.5f,
                            static_cast<float>(hit.block.z) + 0.5f};
        if (!droppedItems.spawn(dropped, position))
            return false;
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, position);
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        (isFenceBlock(actual) || isFenceGateBlock(actual))) { // WOOD_FENCES
        // A gate always drops the north / closed gate, like the trapdoors.
        const Block dropped = isFenceGateBlock(actual)
                                  ? makeFenceGateBlock(fenceGateWoodType(actual), 0, false)
                                  : actual;
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.5f,
                            static_cast<float>(hit.block.z) + 0.5f};
        if (!droppedItems.spawn(dropped, position))
            return false;
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, position);
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isShapedFamilyBlock(actual)) { // SHAPED_BLOCKS
        // Gives its item (a double slab gives two); stone-like materials need a pickaxe.
        const ItemStack& usedItem = inventory.slot(toolSlot);
        const Block material = shapedBaseBlock(actual);
        const bool gives = blockCategory(material) != BlockCategory::Stone ||
                           (usedItem.isTool() && toolCanHarvestBlock(usedItem.tool, material));
        const int drops = gives ? shapedDropCount(actual) : 0;
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.65f,
                            static_cast<float>(hit.block.z) + 0.5f};
        for (int index = 0; index < drops; ++index) {
            if (!droppedItems.spawn(shapedItemOf(actual), position)) {
                while (index-- > 0)
                    droppedItems.removeLast();
                return false;
            }
        }
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            for (int index = 0; index < drops; ++index)
                droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                                 static_cast<float>(hit.block.z)});
        if (usedItem.isTool() && toolCanMine(usedItem.tool, material) &&
            blockHardness(material) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isBedBlock(actual)) {
        // BED: breaking either half removes both and drops one bed.
        const int facing = bedFacing(actual);
        const int direction = isBedHead(actual) ? -1 : 1; // towards the other half
        const int otherX = hit.block.x + direction * bedDx(facing);
        const int otherZ = hit.block.z + direction * bedDz(facing);
        if (!droppedItems.spawnCraftStack(
                isDyedBedBlock(actual) ? dyedBedItemOf(dyedBedColor(actual)) : CraftItem::Bed, 1,
                {static_cast<float>(hit.block.x) + 0.5f, static_cast<float>(hit.block.y) + 0.4f,
                 static_cast<float>(hit.block.z) + 0.5f})) {
            return false;
        }
        world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air);
        Block other = Block::Air;
        if (world.tryGetBlockAtWorld(otherX, hit.block.y, otherZ, other) && isBedBlock(other)) {
            world.setBlockAtWorld(otherX, hit.block.y, otherZ, Block::Air);
        }
        spawnBreakBurst(Block::Wood,
                        {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                         static_cast<float>(hit.block.z)});
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        (redstone::isRedstoneDust(actual) || redstone::isRedstoneLever(actual) ||
         redstone::isRedstoneLamp(actual) || redstone::isRepeater(actual) ||
         redstone::isComparator(actual) || redstone::isRedstoneTorch(actual) ||
         redstone::isRedstoneButton(actual) || redstone::isRedstonePressurePlate(actual) ||
         redstone::isDaylightSensor(actual) ||
         redstone::isNoteBlock(actual) /* REDSTONE_NOTE_DAYLIGHT */
         || redstone::isObserver(actual) ||
         redstone::isTargetBlock(actual) /* REDSTONE_OBSERVER_TARGET */
         || redstone::isPiston(actual) || redstone::isPistonHead(actual) ||
         redstone::isDispenser(actual))) { // REDSTONE_PISTON_PLACE, REDSTONE_DISPENSER
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.4f,
                            static_cast<float>(hit.block.z) + 0.5f};
        Block drop = Block::Air;
        if (redstone::isComparator(actual)) {
            if (!droppedItems.spawnCraftStack(CraftItem::Comparator, 1, position))
                return false;
        } else if (redstone::isRedstoneDust(actual)) {
            if (!droppedItems.spawnCraftStack(CraftItem::RedstoneDust, 1, position))
                return false;
        } else {
            if (redstone::isRedstoneLever(actual))
                drop = Block::RedstoneLeverFloorXOff;
            else if (redstone::isRedstoneLamp(actual))
                drop = Block::RedstoneLamp;
            else if (redstone::isRepeater(actual))
                drop = redstone::repeaterBlock(redstone::RepeaterFacing::North, 1, false);
            else if (redstone::isRedstoneTorch(actual))
                drop = redstone::redstoneTorchBlock(redstone::TorchMount::Floor, true);
            else if (redstone::isRedstoneButton(actual))
                drop = redstone::redstoneButtonBlock(redstone::buttonVariant(actual),
                                                     redstone::LeverMount::FloorX, false);
            else if (redstone::isPiston(actual))
                drop = redstone::pistonBlock(1, redstone::pistonSticky(actual), false);
            else if (redstone::isPistonHead(actual))
                drop = Block::Air;
            else if (redstone::isDaylightSensor(actual))
                drop = redstone::daylightSensorBlock(false, 0);
            else if (redstone::isNoteBlock(actual))
                drop = redstone::noteBlockBlock(0, false);
            else if (redstone::isObserver(actual))
                drop = redstone::observerBlock(0, false); // REDSTONE_OBSERVER_TARGET
            else if (redstone::isCrafter(actual))
                drop = redstone::crafterBlock(0, false); // CRAFTER
            else if (redstone::isDispenser(actual))      // REDSTONE_DISPENSER
                drop = redstone::dispenserBlock(redstone::dispenserIsDropper(actual), 0, false);
            else if (redstone::isTargetBlock(actual))
                drop = redstone::targetBlock(0);
            else
                drop = redstone::pressurePlateBlock(redstone::pressurePlateVariant(actual), 0);
            if (drop != Block::Air && !droppedItems.spawn(drop, position))
                return false;
        }
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            if (!redstone::isPistonHead(actual))
                droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                                 static_cast<float>(hit.block.z)});
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isPlantBlock(actual)) {
        // Sugar cane grows as repeated copies of one block. Breaking any segment
        // knocks down that segment and every segment above it as item drops.
        if (actual == Block::SugarCane) {
            int segments = 0;
            Block segment = Block::Air;
            for (int y = hit.block.y;; ++y) {
                if (!world.tryGetBlockAtWorld(hit.block.x, y, hit.block.z, segment) ||
                    segment != Block::SugarCane)
                    break;
                if (!droppedItems.spawnCraftStack(CraftItem::SugarCane, 1,
                                                  {static_cast<float>(hit.block.x) + 0.5f,
                                                   static_cast<float>(y) + 0.5f,
                                                   static_cast<float>(hit.block.z) + 0.5f})) {
                    while (segments-- > 0)
                        droppedItems.removeLast();
                    return false;
                }
                ++segments;
            }
            for (int y = hit.block.y; y < hit.block.y + segments; ++y) {
                spawnBreakBurst(Block::SugarCane,
                                {static_cast<float>(hit.block.x), static_cast<float>(y),
                                 static_cast<float>(hit.block.z)});
                world.setBlockAtWorld(hit.block.x, y, hit.block.z, Block::Air);
            }
            return segments > 0;
        }
        if (isCocoaBlock(actual)) { // COCOA: one bean, three when ripe
            const Vec3 podCentre{static_cast<float>(hit.block.x) + 0.5f,
                                 static_cast<float>(hit.block.y) + 0.5f,
                                 static_cast<float>(hit.block.z) + 0.5f};
            if (!droppedItems.spawnCraftStack(CraftItem::CocoaBeans,
                                              cocoaStage(actual) >= 2 ? 3 : 1, podCentre)) {
                return false;
            }
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
                droppedItems.removeLast();
                return false;
            }
            spawnBreakBurst(actual,
                            {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                             static_cast<float>(hit.block.z)});
            return true;
        }
        if (isCropBlock(actual)) {
            const int cropDrops = dropCrop(droppedItems, actual,
                                           {static_cast<float>(hit.block.x) + 0.5f,
                                            static_cast<float>(hit.block.y) + 0.5f,
                                            static_cast<float>(hit.block.z) + 0.5f});
            if (cropDrops < 0)
                return false;
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
                for (int i = 0; i < cropDrops; ++i)
                    droppedItems.removeLast();
                return false;
            }
            spawnBreakBurst(actual,
                            {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                             static_cast<float>(hit.block.z)});
            return true;
        }
        if ((actual == Block::ShortGrass || actual == Block::TallGrass ||
             actual == Block::TallGrassTop) &&
            randomDrop(8)) {
            droppedItems.spawnCraftStack(CraftItem::WheatSeeds, 1,
                                         {static_cast<float>(hit.block.x) + 0.5f,
                                          static_cast<float>(hit.block.y) + 0.5f,
                                          static_cast<float>(hit.block.z) + 0.5f});
        }
        if ((actual == Block::ShortGrass || actual == Block::TallGrass ||
             actual == Block::TallGrassTop) &&
            randomDrop(40)) { // BEETROOT_SEEDS
            droppedItems.spawnCraftStack(CraftItem::BeetrootSeeds, 1,
                                         {static_cast<float>(hit.block.x) + 0.5f,
                                          static_cast<float>(hit.block.y) + 0.5f,
                                          static_cast<float>(hit.block.z) + 0.5f});
        }
        if (actual == Block::Kelp || actual == Block::KelpPlant) {
            int kelpSegments = 0;
            Block segment = actual;
            for (int y = hit.block.y;; ++y) {
                if (!world.tryGetBlockAtWorld(hit.block.x, y, hit.block.z, segment) ||
                    (segment != Block::Kelp && segment != Block::KelpPlant)) {
                    break;
                }
                if (!droppedItems.spawnCraftStack(CraftItem::Kelp, 1,
                                                  {static_cast<float>(hit.block.x) + 0.5f,
                                                   static_cast<float>(y) + 0.5f,
                                                   static_cast<float>(hit.block.z) + 0.5f})) {
                    while (kelpSegments > 0) {
                        droppedItems.removeLast();
                        --kelpSegments;
                    }
                    return false;
                }
                ++kelpSegments;
            }
            for (int y = hit.block.y; y < hit.block.y + kelpSegments; ++y) {
                Block particleType = Block::KelpPlant;
                world.tryGetBlockAtWorld(hit.block.x, y, hit.block.z, particleType);
                spawnBreakBurst(particleType,
                                {static_cast<float>(hit.block.x), static_cast<float>(y),
                                 static_cast<float>(hit.block.z)});
                clearPlantCell(world, hit.block.x, y, hit.block.z);
            }
            return kelpSegments > 0;
        }
        const Block droppedPlant = plantDrop(actual);
        const Vec3 plantDropPosition{static_cast<float>(hit.block.x) + 0.5f,
                                     static_cast<float>(hit.block.y) + 0.5f,
                                     static_cast<float>(hit.block.z) + 0.5f};
        if (droppedPlant != Block::Air && !droppedItems.spawn(droppedPlant, plantDropPosition)) {
            return false;
        }
        if (isPointedDripstone(actual)) { // DRIPSTONE_V2
            breakPointedDripstone(world, hit.block.x, hit.block.y, hit.block.z);
            dropPointedDripstone(droppedItems); // DRIPSTONE_ITEM
        } else {
            clearPlantCell(world, hit.block.x, hit.block.y, hit.block.z);
        }
        spawnBreakBurst(actual, {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                                 static_cast<float>(hit.block.z)});
        return true;
    }
    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) &&
        isFarmlandBlock(actual)) {
        const Vec3 dropPosition{static_cast<float>(hit.block.x) + 0.5f,
                                static_cast<float>(hit.block.y) + 0.65f,
                                static_cast<float>(hit.block.z) + 0.5f};
        Block crop = Block::Air;
        if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z, crop)) {
            return false;
        }
        const int cropDrops = isCropBlock(crop) ? dropCrop(droppedItems, crop, dropPosition) : 0;
        if (cropDrops < 0)
            return false;
        if (!droppedItems.spawn(Block::Dirt, dropPosition)) {
            for (int i = 0; i < cropDrops; ++i)
                droppedItems.removeLast();
            return false;
        }
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air) ||
            (isCropBlock(crop) &&
             !world.setBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z, Block::Air))) {
            droppedItems.removeLast();
            for (int i = 0; i < cropDrops; ++i)
                droppedItems.removeLast();
            return false;
        }
        spawnBreakBurst(actual, {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                                 static_cast<float>(hit.block.z)});
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) ||
        actual == Block::Air ||
        !Inventory::isValidBlock(isFurnaceLikeBlock(actual)  ? unlitFurnaceBlock(actual)
                                 : actual == Block::DirtPath ? Block::Dirt
                                                             : actual)) {
        return false;
    }

    const ItemStack& toolStack = inventory.slot(toolSlot);
    const bool diamondOre = actual == Block::DiamondOre || actual == Block::DeepslateDiamondOre;
    const bool oreBlock = diamondOre || actual == Block::CoalOre ||
                          actual == Block::DeepslateCoalOre || actual == Block::IronOre ||
                          actual == Block::DeepslateIronOre || actual == Block::CopperOre ||
                          actual == Block::DeepslateCopperOre || actual == Block::GoldOre ||
                          actual == Block::DeepslateGoldOre || actual == Block::LapisOre ||
                          actual == Block::DeepslateLapisOre || actual == Block::RedstoneOre ||
                          actual == Block::DeepslateRedstoneOre || actual == Block::Granite ||
                          actual == Block::PolishedGranite || actual == Block::Diorite ||
                          actual == Block::PolishedDiorite || actual == Block::Andesite ||
                          actual == Block::PolishedAndesite || actual == Block::Tuff ||
                          (actual >= Block::ChiseledTuff && actual <= Block::ChiseledTuffBricks);
    const bool pickaxeBlock =
        oreBlock || isCopperBlock(actual) || actual == Block::Obsidian ||
        actual == Block::Granite || actual == Block::PolishedGranite || actual == Block::Diorite ||
        actual == Block::PolishedDiorite || actual == Block::Andesite ||
        actual == Block::PolishedAndesite || actual == Block::Tuff ||
        (actual >= Block::ChiseledTuff && actual <= Block::ChiseledTuffBricks) ||
        actual == Block::DiamondBlock || actual == Block::CoalBlock ||
        actual == Block::RedstoneBlock || actual == Block::LapisBlock ||
        actual == Block::IronBlock || actual == Block::RawIronBlock ||
        actual == Block::RawCopperBlock || actual == Block::BlueIce || actual == Block::PackedIce ||
        actual == Block::IronBars || actual == Block::IronChain || actual == Block::Stonecutter ||
        isAnvilBlock(actual) || actual == Block::StoneBricks ||
        actual == Block::ChiseledStoneBricks || actual == Block::Sandstone ||
        actual == Block::ChiseledSandstone || actual == Block::CutSandstone ||
        actual == Block::SmoothSandstone || actual == Block::RedSandstone ||
        actual == Block::ChiseledRedSandstone || actual == Block::CutRedSandstone ||
        (actual >= Block::CobbledDeepslate && actual <= Block::CrackedDeepslateTiles);
    const bool canHarvest = toolStack.isTool() && toolCanHarvestBlock(toolStack.tool, actual);

    const Vec3 dropPosition{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.65f,
                            static_cast<float>(hit.block.z) + 0.5f};

    // ENCHANT_SILK_TOUCH: stone, ores, gravel, clay, snow, bookshelves and melons drop the
    // block itself instead of cobblestone / items.
    const bool silkTouch =
        toolStack.isTool() &&
        toolStack.extraEnchantments[enchantmentIndex(EnchantmentId::SilkTouch)] > 0;
    // Like Minecraft: stone drops cobblestone (stone itself with Silk Touch).
    const Block dropped =
        isCandleBlock(actual)                    ? candleWithLit(actual, false)
        : (actual == Block::Stone && !silkTouch) ? Block::Cobblestone
        : actual == Block::DirtPath              ? Block::Dirt
        : actual == Block::SnowyGrass            ? Block::Dirt
        : isFurnaceLikeBlock(actual)             ? unlitFurnaceBlock(actual)
        : isAnvilBlock(actual)                   ? Block::AnvilState0 // ANVIL
        : isBellBlock(actual)                    ? Block::BellState0  // BELL
        : isLyingLog(actual)                     ? uprightLog(actual) // LYING_LOGS
        : isWaterCauldron(actual)                ? Block::Cauldron    // WATER_CAULDRON
        : isBannerBlock(actual)    ? bannerDrop(hit.block.x, hit.block.y, hit.block.z, actual)
        : isComposterBlock(actual) ? Block::Composter // COMPOSTER
        : isBarrelBlock(actual)    ? Block::Barrel    // BARREL
        : redstone::isBeeNest(actual)
            ? Block::BeeNest             // BEE_NEST_HONEY: any level drops a plain nest
        : redstone::isCopperBulb(actual) // COPPER_BULB: it drops unlit, with its oxidation stage
            ? redstone::copperBulbBlock(redstone::copperBulbOxidation(actual), false, false)
            : redstone::isTripwireHook(actual)
                  ? redstone::tripwireHookBlock(0, false, false)        // TRIPWIRE
              : actual == Block::TrappedChestOpen ? Block::TrappedChest // TRAPPED_CHEST
              : (actual == Block::CreakingHeartDormant || actual == Block::CreakingHeartAwake)
                  ? Block::CreakingHeart // CREAKING_HEART
                  : actual;

    // SNOWBALL: a shovel turns a snow block into 4 snowballs instead of the block itself.
    const bool snowballDrop =
        actual == Block::Snow && toolStack.isTool() && isShovelTool(toolStack.tool) && !silkTouch;
    const bool clayBallDrop = actual == Block::Clay && !silkTouch;
    const bool flowerPotDrop = actual == Block::FlowerPot;
    const bool brewingStandDrop =
        actual == Block::BrewingStand ||
        redstone::isTripwire(actual)   // TRIPWIRE: the string drops as a string item
        || redstone::isHopper(actual); // BREWING_STAND / HOPPER_BLOCK (drops its own item)
    const bool bookshelfBooksDrop = actual == Block::Bookshelf && !silkTouch;
    const bool melonSliceDrop = actual == Block::Melon && !silkTouch;
    int melonSliceCount = 0;
    if (melonSliceDrop) {
        melonSliceCount = 3 + static_cast<int>(randomDrop(2)) + static_cast<int>(randomDrop(2)) +
                          static_cast<int>(randomDrop(2)) + static_cast<int>(randomDrop(2));
    }

    // Ores and flint go directly into the inventory.
    CraftItem oreItem = CraftItem::None;
    int oreCount = 1;

    if ((actual == Block::CoalOre || actual == Block::DeepslateCoalOre) && canHarvest) {
        oreItem = CraftItem::Coal;
    } else if (actual == Block::IronOre || actual == Block::DeepslateIronOre) {
        if (canHarvest)
            oreItem = CraftItem::RawIron;
    } else if (diamondOre) {
        if (canHarvest)
            oreItem = CraftItem::Diamond;
    } else if (actual == Block::CopperOre || actual == Block::DeepslateCopperOre) {
        if (canHarvest)
            oreItem = CraftItem::RawCopper;
    } else if (actual == Block::GoldOre || actual == Block::DeepslateGoldOre) {
        if (canHarvest)
            oreItem = CraftItem::RawGold;
    } else if (actual == Block::LapisOre || actual == Block::DeepslateLapisOre) {
        if (canHarvest) {
            oreItem = CraftItem::LapisLazuli;
            oreCount = 4 + static_cast<int>(randomDrop(2)) + static_cast<int>(randomDrop(2)) +
                       static_cast<int>(randomDrop(2)) + static_cast<int>(randomDrop(2)) +
                       static_cast<int>(randomDrop(2));
        }
    } else if (actual == Block::RedstoneOre || actual == Block::DeepslateRedstoneOre) {
        if (canHarvest) {
            oreItem = CraftItem::RedstoneDust;
            oreCount = 4 + static_cast<int>(randomDrop(2));
        }
    } else if (actual == Block::Gravel && randomDrop(10)) {
        oreItem = CraftItem::Flint;
    }

    // ENCHANT_SILK_TOUCH: no raw ore / dust / flint: the ore block (or gravel) itself drops
    if (silkTouch && oreItem != CraftItem::None)
        oreItem = CraftItem::None;

    if (oreItem != CraftItem::None && oreItem != CraftItem::Flint && toolStack.isTool()) {
        const int fortune = toolStack.extraEnchantments[enchantmentIndex(EnchantmentId::Fortune)];
        if (fortune > 0) {
            const int bonusRoll = randomInt(0, fortune);
            if (bonusRoll > 0)
                oreCount *= bonusRoll + 1;
        }
    }

    const bool dropsBlock = !bookshelfBooksDrop && !(pickaxeBlock && !canHarvest) &&
                            (actual != Block::Stone || canHarvest) &&
                            !isTurtleEgg(actual); // TURTLE_EGGS: like vanilla, no item
    if (actual == Block::Stone && canHarvest) {
        // Mining stone with a pickaxe yields cobblestone.
    } else if (actual == Block::Stone) {
        oreItem = CraftItem::None;
    }

    const bool dropsApple = (actual == Block::Leaves || actual == Block::JungleLeaves ||
                             actual == Block::AcaciaLeaves || actual == Block::BirchLeaves ||
                             actual == Block::DarkOakLeaves) &&
                            randomDrop(20);
    if (dropsApple && !droppedItems.spawnCraftStack(CraftItem::Apple, 1, dropPosition)) {
        return false;
    }

    if (melonSliceDrop) {
        if (!droppedItems.spawnCraftStack(CraftItem::MelonSlice, melonSliceCount, dropPosition)) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (oreItem != CraftItem::None) {
        Inventory candidate = inventory;
        if (candidate.add(oreItem, oreCount) != 0) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (actual == Block::OakPlanks) { // OAK_PLANKS
        if (!droppedItems.spawnCraftStack(CraftItem::WoodenPlanks, 1, dropPosition)) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (flowerPotDrop) {
        if (!droppedItems.spawnCraftStack(CraftItem::FlowerPot, 1, dropPosition)) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (brewingStandDrop) { // BREWING_STAND
        if (!droppedItems.spawnCraftStack(redstone::isTripwire(actual)
                                              ? CraftItem::String // TRIPWIRE
                                          : redstone::isHopper(actual) ? CraftItem::Hopper
                                                                       : CraftItem::BrewingStand,
                                          1, dropPosition)) { // HOPPER_BLOCK
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (bookshelfBooksDrop) {
        if (!droppedItems.spawnCraftStack(CraftItem::Book, 3, dropPosition)) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (snowballDrop) { // SNOWBALL
        if (!droppedItems.spawnCraftStack(CraftItem::Snowball, 4, dropPosition)) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (clayBallDrop) {
        if (!droppedItems.spawnCraftStack(CraftItem::ClayBall, 4, dropPosition)) {
            if (dropsApple)
                droppedItems.removeLast();
            return false;
        }
    } else if (dropsBlock && !droppedItems.spawn(dropped, dropPosition)) {
        if (dropsApple)
            droppedItems.removeLast();
        return false;
    }

    if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
        if (oreItem == CraftItem::None &&
            (dropsBlock || snowballDrop || clayBallDrop || flowerPotDrop || brewingStandDrop ||
             bookshelfBooksDrop)) {
            droppedItems.removeLast();
        }
        if (dropsApple)
            droppedItems.removeLast();
        return false;
    }

    { // REDSTONE_NEW_SAPLINGS: leaves sometimes drop their own sapling
        Block sapling = Block::Air;
        int chance = 20;
        switch (actual) {
        case Block::Leaves:
            sapling = Block::OakSapling;
            break;
        case Block::SpruceLeaves:
            sapling = Block::SpruceSapling;
            break;
        case Block::BirchLeaves:
            sapling = Block::BirchSapling;
            break;
        case Block::DarkOakLeaves:
            sapling = Block::DarkOakSapling;
            break;
        case Block::CherryLeaves:
            sapling = Block::CherrySapling;
            break;
        case Block::PaleOakLeaves:
            sapling = Block::PaleOakSapling;
            break;
        case Block::AcaciaLeaves:
            sapling = Block::AcaciaSapling;
            break;
        case Block::JungleLeaves:
            sapling = Block::JungleSapling;
            chance = 40;
            break;
        default:
            break;
        }
        if (sapling != Block::Air && randomDrop(chance))
            droppedItems.spawn(sapling, dropPosition);
    }
    if (oreItem != CraftItem::None) {
        inventory.add(oreItem, oreCount);
    }
    // A plant cannot hang in the air once the block under it is gone.
    clearDripstoneColumn(world, hit.block.x, hit.block.y + 1, hit.block.z, 1); // DRIPSTONE
    clearDripstoneColumn(world, hit.block.x, hit.block.y - 1, hit.block.z, -1);
    dropPointedDripstone(droppedItems); // DRIPSTONE_ITEM
    Block over = Block::Air; // WALL_TORCH: it hangs on a wall, not on the block below
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z, over) ||
        (!isWallTorch(over) && !isLadderBlock(over)))
        clearPlantCell(world, hit.block.x, hit.block.y + 1, hit.block.z);
    clearSnowLayer(world, hit.block.x, hit.block.y + 1, hit.block.z);
    dropUnsupportedSigns(world, droppedItems, hit.block.x, hit.block.y, hit.block.z); // WOOD_SIGNS

    spawnBreakBurst(isFurnaceLikeBlock(actual) ? unlitFurnaceBlock(actual) : actual,
                    {static_cast<float>(hit.block.x), static_cast<float>(hit.block.y),
                     static_cast<float>(hit.block.z)});

    if (toolStack.isTool() && toolCanMine(toolStack.tool, actual) && blockHardness(actual) > 0.0f) {
        inventory.damageTool(toolSlot, toolStack.tool);
    }

    return true;
}

bool stripLog(World& world, Inventory& inventory, std::size_t toolSlot, const BlockRayHit& hit) {
    if (toolSlot >= Inventory::SlotCount || !isLogBlock(hit.blockType) ||
        isStrippedLogBlock(hit.blockType) || isLyingLog(hit.blockType)) {
        return false;
    }
    Block actual = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual) ||
        actual != hit.blockType) {
        return false;
    }
    const ItemStack& held = inventory.slot(toolSlot);
    if (!held.isTool())
        return false;
    switch (held.tool) {
    case ToolType::WoodenAxe:
    case ToolType::StoneAxe:
    case ToolType::IronAxe:
    case ToolType::DiamondAxe:
    case ToolType::GoldAxe:
    case ToolType::CopperAxe:
    case ToolType::NetheriteAxe:
        break;
    default:
        return false;
    }
    if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                               strippedLogBlock(hit.blockType))) {
        return false;
    }
    inventory.damageTool(toolSlot, held.tool);
    return true;
}

bool placeBanner(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection) {
    const Block held = inventory.selectedStack().type;
    const BlockPosition at = hit.placement;
    int state = 0;
    BlockPosition support = at;
    if (hit.face == BlockFace::Top) {
        state = signRotationFromLook(lookDirection.x, lookDirection.z);
        --support.y;
    } else if (hit.face != BlockFace::Bottom) {
        state = hit.face == BlockFace::Front   ? 16
                : hit.face == BlockFace::Right ? 17
                : hit.face == BlockFace::Back  ? 18
                                               : 19;
        support = hit.block;
    } else {
        return false;
    }
    Block spot = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, spot) || spot != Block::Air ||
        !world.isSolidAtBlock(support.x, support.y, support.z))
        return false;
    // the layers first: the chunk may be meshed as soon as the block is set
    BannerPatterns::instance().set(at.x, at.y, at.z, bannerItemLayers(held));
    if (!world.setBlockAtWorld(at.x, at.y, at.z, bannerBlock(bannerColor(held), state)))
        return false;
    if (!inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, Block::Air);
        return false;
    }
    return true;
}

bool placeBell(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection) {
    int attach = BellWall;
    int facing = 0;
    switch (hit.face) {
    case BlockFace::Top:
    case BlockFace::Bottom:
        attach = hit.face == BlockFace::Top ? BellFloor : BellCeiling;
        if (std::abs(lookDirection.x) > std::abs(lookDirection.z))
            facing = lookDirection.x > 0.0f ? 3 : 1;
        else
            facing = lookDirection.z > 0.0f ? 0 : 2;
        break;
    case BlockFace::Back:
        facing = 0;
        break;
    case BlockFace::Right:
        facing = 1;
        break;
    case BlockFace::Front:
        facing = 2;
        break;
    case BlockFace::Left:
        facing = 3;
        break;
    }
    const Block bell = bellBlock(attach, facing);
    const BlockPosition at = hit.placement;
    Block spot = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, spot) || spot != Block::Air ||
        !bellSupported(world, bell, at.x, at.y, at.z))
        return false;
    if (!world.setBlockAtWorld(at.x, at.y, at.z, bell))
        return false;
    if (!inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, Block::Air);
        return false;
    }
    return true;
}

bool placeSelectedBlock(World& world, Inventory& inventory, const BlockRayHit& hit,
                        bool intersectsPlayer) {
    const ItemStack stack = inventory.selectedStack();
    if (stack.empty() || stack.count <= 0)
        return false;
    if (stack.isCraftItem() && isDoorItem(stack.craftItem)) {
        if (intersectsPlayer)
            return false;
        return placeOakDoor(world, inventory, hit, {0.0f, 0.0f, -1.0f},
                            [](int, int, int) { return false; });
    }
    if (!stack.isCraftItem() && isPointedDripstone(stack.type)) { // DRIPSTONE_ITEM
        return placePointedDripstone(world, inventory, hit);
    }
    if (intersectsPlayer)
        return false;

    Block placementBlock = stack.type;
    if (stack.isCraftItem()) {
        if (stack.craftItem == CraftItem::CraftingTable) {
            placementBlock = Block::CraftingTable;
        } else if (stack.craftItem == CraftItem::Furnace) {
            placementBlock = Block::Furnace;
        } else if (stack.craftItem == CraftItem::Chest) {
            placementBlock = Block::Chest;
        } else if (stack.craftItem == CraftItem::WoodenPlanks) { // OAK_PLANKS
            placementBlock = Block::OakPlanks;
        } else if (stack.craftItem == CraftItem::BirchPlanks) {
            placementBlock = Block::BirchPlanks;
        } else if (stack.craftItem == CraftItem::DarkOakPlanks) {
            placementBlock = Block::DarkOakPlanks;
        } else if (isExtraPlanksItem(stack.craftItem)) { // WOOD_DOORS
            placementBlock = planksBlockOf(stack.craftItem);
        } else if (stack.craftItem == CraftItem::Kelp) {
            placementBlock = Block::Kelp;
        } else if (stack.craftItem == CraftItem::SugarCane) {
            placementBlock = Block::SugarCane;
        } else if (stack.craftItem == CraftItem::FlowerPot) {
            placementBlock = Block::FlowerPot;
        } else if (stack.craftItem == CraftItem::Hopper) { // HOPPER_BLOCK: facing down for now
            placementBlock = redstone::hopperBlock(0);
        } else if (stack.craftItem ==
                   CraftItem::String) { // TRIPWIRE: the string lies on the ground
            placementBlock = redstone::tripwireBlock(1, false);
        } else if (stack.craftItem == CraftItem::BrewingStand) { // BREWING_STAND
            placementBlock = Block::BrewingStand;
        } else if (stack.craftItem == CraftItem::RedstoneDust) {
            placementBlock = Block::RedstoneDust0;
        } else if (stack.craftItem == CraftItem::Comparator) {
            placementBlock = redstone::comparatorBlock(redstone::RepeaterFacing::North,
                                                       redstone::ComparatorMode::Compare, 0);
        }
    }

    if (!Inventory::isValidBlock(placementBlock)) {
        return false;
    }

    if (placementBlock == Block::Bamboo && isBambooBlock(hit.blockType) // BAMBOO_FIX
        && hit.blockType != Block::BambooSapling) {
        int topY = hit.block.y; // the top of the clicked stalk
        Block above = Block::Air;
        while (world.tryGetBlockAtWorld(hit.block.x, topY + 1, hit.block.z, above) &&
               above >= Block::Bamboo && above <= Block::BambooLargeLeaves) {
            ++topY;
        }
        if (!growBambooStalk(world, hit.block.x, topY, hit.block.z))
            return false;
        return inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
    }
    // Plants can be built over: clicking one places the block in its own cell.
    BlockPosition placeAt = hit.placement;
    if ((isPlantBlock(hit.blockType) && !isPointedDripstone(hit.blockType) &&
         !isLadderBlock(hit.blockType)) // DRIPSTONE_ITEM / LADDER
        || hit.blockType == Block::SnowLayer) {
        placeAt = hit.block;
    }
    if (isCandleBlock(placementBlock) && !isCandleLit(placementBlock) &&
        !world.isSolidAtBlock(placeAt.x, placeAt.y - 1, placeAt.z))
        return false;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, destination) ||
        (destination != Block::Air && !isPlantBlock(destination) &&
         destination != Block::SnowLayer && !isAnyWater(destination) &&
         !isAnyLava(destination))) { // WATER_GEN / LAVA
        return false;
    }
    if (isLadderBlock(destination)) // LADDER
        return false;
    if (isLadderBlock(placementBlock)) { // only on the side of a solid block
        int sx = 0, sz = 0;
        if (hit.face == BlockFace::Left) {
            placementBlock = Block::LadderWest;
            sx = 1;
        } else if (hit.face == BlockFace::Right) {
            placementBlock = Block::LadderEast;
            sx = -1;
        } else if (hit.face == BlockFace::Back) {
            placementBlock = Block::LadderNorth;
            sz = 1;
        } else if (hit.face == BlockFace::Front) {
            placementBlock = Block::LadderSouth;
            sz = -1;
        } else {
            return false;
        }
        if (!world.isSolidAtBlock(placeAt.x + sx, placeAt.y, placeAt.z + sz))
            return false;
    }
    if (placementBlock == Block::Torch && hit.face != BlockFace::Top &&
        hit.face != BlockFace::Bottom) { // WALL_TORCH
        int sx = 0, sz = 0;
        Block wall = Block::WallTorchNorth;
        if (hit.face == BlockFace::Left) {
            wall = Block::WallTorchEast;
            sx = 1;
        } else if (hit.face == BlockFace::Right) {
            wall = Block::WallTorchWest;
            sx = -1;
        } else if (hit.face == BlockFace::Back) {
            wall = Block::WallTorchSouth;
            sz = 1;
        } else {
            sz = -1;
        }
        if (world.isSolidAtBlock(placeAt.x + sx, placeAt.y, placeAt.z + sz))
            placementBlock = wall;
    }
    if (placementBlock == Block::Torch &&
        !world.isSolidAtBlock(placeAt.x, placeAt.y - 1, placeAt.z))
        return false;
    if (redstone::isRedstoneDust(placementBlock)) {
        if (hit.face != BlockFace::Top && hit.face != BlockFace::Bottom) {
            redstone::DustMount mount = redstone::DustMount::North;
            switch (redstone::supportFaceMount(static_cast<int>(hit.face))) {
            case redstone::LeverMount::WallNorth:
                mount = redstone::DustMount::North;
                break;
            case redstone::LeverMount::WallEast:
                mount = redstone::DustMount::East;
                break;
            case redstone::LeverMount::WallSouth:
                mount = redstone::DustMount::South;
                break;
            case redstone::LeverMount::WallWest:
                mount = redstone::DustMount::West;
                break;
            default:
                return false;
            }
            Block support = Block::Air;
            if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, support) ||
                !redstone::Redstone::supportsRedstone(support))
                return false;
            placementBlock = redstone::wallDustBlock(mount, 0);
        } else {
            Block support = Block::Air;
            if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y - 1, placeAt.z, support) ||
                !redstone::Redstone::supportsRedstone(support))
                return false;
        }
    }
    if (redstone::isTripwireHook(
            placementBlock)) { // TRIPWIRE: on the side of a block, looking away from it
        int hookFacing = -1;
        switch (hit.face) {
        case BlockFace::Back:
            hookFacing = 0;
            break; // clicked the north side: looks north
        case BlockFace::Right:
            hookFacing = 1;
            break; // east side
        case BlockFace::Front:
            hookFacing = 2;
            break; // south side
        case BlockFace::Left:
            hookFacing = 3;
            break; // west side
        default:
            return false; // never on the top or the bottom
        }
        int dx = 0, dz = 0;
        redstone::tripwireDirection(hookFacing, dx, dz);
        Block wall = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x - dx, placeAt.y, placeAt.z - dz, wall) ||
            !redstone::Redstone::supportsRedstone(wall))
            return false;
        placementBlock = redstone::tripwireHookBlock(hookFacing, false, false);
    }
    if (redstone::isTripwire(placementBlock)) { // TRIPWIRE: along a hook / string next to it, else
                                                // away from the click
        const auto lineBlock = [&](int dx, int dz) {
            Block neighbor = Block::Air;
            return world.tryGetBlockAtWorld(placeAt.x + dx, placeAt.y, placeAt.z + dz, neighbor) &&
                   (redstone::isTripwire(neighbor) || redstone::isTripwireHook(neighbor));
        };
        const bool alongX = lineBlock(1, 0) || lineBlock(-1, 0);
        const bool alongZ = lineBlock(0, 1) || lineBlock(0, -1);
        int axis = (hit.face == BlockFace::Left || hit.face == BlockFace::Right) ? 0 : 1;
        if (alongX && !alongZ)
            axis = 0;
        else if (alongZ && !alongX)
            axis = 1;
        placementBlock = redstone::tripwireBlock(axis, false);
    }
    if (isRailBlock(placementBlock)) { // RAILS: support and choose a state from nearby track
        if (!world.isSolidAtBlock(placeAt.x, placeAt.y - 1, placeAt.z))
            return false;
        const auto hasRail = [&world, &placeAt](int dx, int dy, int dz) {
            Block neighbor = Block::Air;
            return world.tryGetBlockAtWorld(placeAt.x + dx, placeAt.y + dy, placeAt.z + dz,
                                            neighbor) &&
                   isRailBlock(neighbor);
        };
        const bool north = hasRail(0, 0, -1) || hasRail(0, -1, -1);
        const bool east = hasRail(1, 0, 0) || hasRail(1, -1, 0);
        const bool south = hasRail(0, 0, 1) || hasRail(0, -1, 1);
        const bool west = hasRail(-1, 0, 0) || hasRail(-1, -1, 0);
        const bool northUp = hasRail(0, 1, -1);
        const bool eastUp = hasRail(1, 1, 0);
        const bool southUp = hasRail(0, 1, 1);
        const bool westUp = hasRail(-1, 1, 0);
        int shape = north || south ? 0 : 1;
        if (railKind(placementBlock) == RailKind::Normal) {
            if (south && east && !north && !west)
                shape = 6;
            else if (south && west && !north && !east)
                shape = 7;
            else if (north && west && !south && !east)
                shape = 8;
            else if (north && east && !south && !west)
                shape = 9;
        }
        if (northUp)
            shape = 4;
        else if (southUp)
            shape = 5;
        else if (eastUp)
            shape = 2;
        else if (westUp)
            shape = 3;
        placementBlock = railBlock(railKind(placementBlock), shape, railPowered(placementBlock));
    }
    if (redstone::isRedstoneLever(placementBlock)) {
        placementBlock = redstone::leverBlock(
            redstone::Redstone::leverMountForSupportFace(static_cast<int>(hit.face)), false);
    }
    if (redstone::isRepeater(placementBlock)) {
        const auto facing = hit.face == BlockFace::Left    ? redstone::RepeaterFacing::West
                            : hit.face == BlockFace::Right ? redstone::RepeaterFacing::East
                            : hit.face == BlockFace::Front ? redstone::RepeaterFacing::South
                                                           : redstone::RepeaterFacing::North;
        placementBlock = redstone::repeaterBlock(facing, 1, false);
        Block support = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y - 1, placeAt.z, support) ||
            !redstone::Redstone::supportsRedstone(support))
            return false;
    }
    if (redstone::isComparator(placementBlock)) {
        const auto facing = hit.face == BlockFace::Left    ? redstone::RepeaterFacing::West
                            : hit.face == BlockFace::Right ? redstone::RepeaterFacing::East
                            : hit.face == BlockFace::Front ? redstone::RepeaterFacing::South
                                                           : redstone::RepeaterFacing::North;
        placementBlock = redstone::comparatorBlock(facing, redstone::ComparatorMode::Compare, 0);
        Block support = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y - 1, placeAt.z, support) ||
            !redstone::Redstone::supportsRedstone(support))
            return false;
    }
    if (redstone::isRedstoneTorch(placementBlock)) {
        redstone::TorchMount mount = redstone::TorchMount::Floor;
        if (hit.face == BlockFace::Left)
            mount = redstone::TorchMount::WallEast;
        else if (hit.face == BlockFace::Right)
            mount = redstone::TorchMount::WallWest;
        else if (hit.face == BlockFace::Back)
            mount = redstone::TorchMount::WallSouth;
        else if (hit.face == BlockFace::Front)
            mount = redstone::TorchMount::WallNorth;
        if (hit.face == BlockFace::Bottom)
            return false;
        placementBlock = redstone::redstoneTorchBlock(mount, true);
        int sx = 0, sy = 0, sz = 0;
        switch (mount) {
        case redstone::TorchMount::Floor:
            sy = -1;
            break;
        case redstone::TorchMount::WallNorth:
            sz = -1;
            break;
        case redstone::TorchMount::WallEast:
            sx = 1;
            break;
        case redstone::TorchMount::WallSouth:
            sz = 1;
            break;
        case redstone::TorchMount::WallWest:
            sx = -1;
            break;
        }
        Block support = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x + sx, placeAt.y + sy, placeAt.z + sz, support) ||
            !redstone::Redstone::supportsRedstone(support))
            return false;
    }
    if (redstone::isRedstoneButton(placementBlock)) {
        const auto mount = redstone::supportFaceMount(static_cast<int>(hit.face));
        placementBlock =
            redstone::redstoneButtonBlock(redstone::buttonVariant(placementBlock), mount, false);
        int sx = 0, sy = 0, sz = 0;
        redstone::supportOffset(mount, sx, sy, sz);
        Block support = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x + sx, placeAt.y + sy, placeAt.z + sz, support) ||
            !redstone::Redstone::supportsRedstone(support))
            return false;
    }
    if (redstone::isRedstonePressurePlate(placementBlock)) {
        Block support = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y - 1, placeAt.z, support) ||
            !redstone::Redstone::supportsRedstone(support))
            return false;
    }
    if (redstone::isRedstoneLever(placementBlock)) {
        int sx = 0, sy = 0, sz = 0;
        redstone::leverSupportOffset(placementBlock, sx, sy, sz);
        Block support = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x + sx, placeAt.y + sy, placeAt.z + sz, support) ||
            !redstone::Redstone::supportsRedstone(support))
            return false;
    }
    // HOPPER_POLISH: the spout points away from the clicked side, and never up (face order:
    // -x +x top bottom -z +z; hopper facing: 0 down 1 north 2 east 3 south 4 west)
    if (redstone::isHopper(placementBlock)) {
        constexpr int hopperFacingOfFace[6] = {2, 4, 0, 0, 3, 1};
        placementBlock = redstone::hopperBlock(hopperFacingOfFace[static_cast<int>(hit.face)]);
    }
    // REDSTONE_PISTON_PLACE: the piston faces the clicked side (face order: -x +x top bottom -z +z)
    if (redstone::isPiston(placementBlock)) {
        constexpr int facingOfFace[6] = {4, 5, 1, 0, 2, 3};
        placementBlock = redstone::pistonBlock(facingOfFace[static_cast<int>(hit.face)],
                                               redstone::pistonSticky(placementBlock), false);
    }
    // REDSTONE_OBSERVER_TARGET: the observer's eye looks at the clicked side (face order: -x +x top
    // bottom -z +z)
    if (redstone::isObserver(placementBlock))
        placementBlock = redstone::observerBlock(static_cast<int>(hit.face), false);
    // REDSTONE_DISPENSER: the mouth looks at the clicked side (face order: -x +x top bottom -z +z)
    if (redstone::isCrafter(placementBlock)) // CRAFTER: the mouth looks at the clicked side too
        placementBlock = redstone::crafterBlock(static_cast<int>(hit.face), false);
    else if (redstone::isDispenser(placementBlock))
        placementBlock = redstone::dispenserBlock(redstone::dispenserIsDropper(placementBlock),
                                                  static_cast<int>(hit.face), false);
    if (placementBlock == Block::Kelp && !isAnyWater(destination) &&
        !isWaterPlantBlock(destination)) {
        return false;
    }
    if (isLivingCoralPlant(placementBlock) && !isAnyWater(destination) &&
        !isWaterPlantBlock(destination)) {
        return false;
    }
    if (isPointedDripstone(destination))
        return false; // DRIPSTONE_ITEM: not built over
    if (placementBlock ==
        Block::Bamboo) { // BAMBOO_FIX: it stands on soil; the first one is a sapling
        Block soil = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y - 1, placeAt.z, soil) ||
            !isBambooSoil(soil)) {
            return false;
        }
        placementBlock = Block::BambooSapling;
    }
    if ((placementBlock == Block::ShortDryGrass || placementBlock == Block::TallDryGrass) &&
        !world.isSolidAtBlock(placeAt.x, placeAt.y - 1, placeAt.z))
        return false;
    clearPlantCell(world, placeAt.x, placeAt.y, placeAt.z);

    const bool tallPlant =
        isTallPlantBottom(placementBlock) && placementBlock != Block::TallSeagrass;
    if (tallPlant) {
        Block above = Block::Air;
        if (!world.tryGetBlockAtWorld(placeAt.x, placeAt.y + 1, placeAt.z, above) ||
            above != Block::Air) {
            return false;
        }
    }
    if (!world.setBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, placementBlock)) {
        return false;
    }
    if (tallPlant &&
        !world.setBlockAtWorld(placeAt.x, placeAt.y + 1, placeAt.z,
                               static_cast<Block>(static_cast<int>(placementBlock) + 1))) {
        world.setBlockAtWorld(placeAt.x, placeAt.y, placeAt.z, Block::Air);
        return false;
    }
    if (inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1)) {
        return true;
    }
    clearPlantCell(world, placeAt.x, placeAt.y, placeAt.z);
    return false;
}

// FARM_FIXES: like Minecraft, the chance is (fall distance - 0.5).
bool trampleFarmland(World& world, DroppedItems& droppedItems, Vec3 feet, float fallDistance) {
    const int x = static_cast<int>(std::floor(feet.x));
    const int y = static_cast<int>(std::floor(feet.y - 0.2f));
    const int z = static_cast<int>(std::floor(feet.z));
    Block soil = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, soil) || !isFarmlandBlock(soil))
        return false;
    if (static_cast<float>(randomInt(0, 999)) >= (fallDistance - 0.5f) * 1000.0f)
        return false;
    Block crop = Block::Air;
    if (world.tryGetBlockAtWorld(x, y + 1, z, crop) && isCropBlock(crop)) {
        dropCrop(droppedItems, crop,
                 {static_cast<float>(x) + 0.5f, static_cast<float>(y) + 1.2f,
                  static_cast<float>(z) + 0.5f});
        world.setBlockAtWorld(x, y + 1, z, Block::Air);
    }
    return world.setBlockAtWorld(x, y, z, Block::Dirt);
}

bool useFarmingItem(World& world, Inventory& inventory, const BlockRayHit& hit,
                    std::size_t toolSlot) {
    if (toolSlot >= Inventory::SlotCount)
        return false;
    const ItemStack stack = inventory.slot(toolSlot);

    if (stack.craftItem == CraftItem::BoneMeal) { // COMPOSTER
        if (isCocoaBlock(hit.blockType)) {        // COCOA_BONEMEAL: ripens a pod by one stage
            const int podStage = cocoaStage(hit.blockType);
            if (podStage >= 2)
                return false;
            if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                       cocoaBlock(podStage + 1, cocoaFacing(hit.blockType))))
                return false;
            return inventory.remove(toolSlot, 1);
        }
        if (isBambooBlock(hit.blockType)) { // BAMBOO_FIX: bone meal makes bamboo grow 1-3 blocks
            if (hit.blockType == Block::BambooSapling) {
                if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                           Block::BambooLargeLeaves))
                    return false;
                return inventory.remove(toolSlot, 1);
            }
            int topY = hit.block.y;
            Block above = Block::Air;
            while (world.tryGetBlockAtWorld(hit.block.x, topY + 1, hit.block.z, above) &&
                   above >= Block::Bamboo && above <= Block::BambooLargeLeaves) {
                ++topY;
            }
            const int stages = 1 + static_cast<int>(randomDrop(3));
            bool grown = false;
            for (int i = 0; i < stages; ++i) {
                if (!growBambooStalk(world, hit.block.x, topY + i, hit.block.z))
                    break;
                grown = true;
            }
            return grown && inventory.remove(toolSlot, 1);
        }
        if (isSapling(hit.blockType)) {
            if (!randomPercent(45) ||
                !growSapling(world, hit.block.x, hit.block.y, hit.block.z, hit.blockType))
                return false;
            return inventory.remove(toolSlot, 1);
        }
        const int stage = cropGrowthStage(hit.blockType);
        const int maxStage = cropMaxGrowthStage(hit.blockType);
        if (stage < 0 || stage >= maxStage)
            return false;
        const int growth = 2 + static_cast<int>(randomDrop(2)) + static_cast<int>(randomDrop(2)) +
                           static_cast<int>(randomDrop(2));
        if (!world.setBlockAtWorld(
                hit.block.x, hit.block.y, hit.block.z,
                withCropGrowthStage(hit.blockType, std::min(7, stage + growth)))) {
            return false;
        }
        if (!inventory.remove(toolSlot, 1)) {
            world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, hit.blockType);
            return false;
        }
        return true;
    }

    if (stack.isCraftItem() && stack.craftItem == CraftItem::BoneMeal) { // REDSTONE_BONE_MEAL
        if (!applyBoneMeal(world, hit.block.x, hit.block.y, hit.block.z))
            return false;
        inventory.remove(toolSlot, 1);
        return true;
    }

    if (stack.isTool() && isHoe(stack.tool) && hit.face == BlockFace::Top &&
        (hit.blockType == Block::Grass || hit.blockType == Block::Dirt ||
         hit.blockType == Block::CoarseDirt)) {
        Block above = Block::Air;
        if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z, above) ||
            above != Block::Air) {
            return false;
        }
        const Block farmland = hasNearbyWater(world, hit.block.x, hit.block.y, hit.block.z)
                                   ? Block::MoistFarmland
                                   : Block::Farmland;
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, farmland)) {
            return false;
        }
        inventory.damageTool(toolSlot, stack.tool);
        return true;
    }

    const bool supportedSoil =
        stack.craftItem == CraftItem::SweetBerries ? supportsSweetBerryBush(hit.blockType)
        : stack.craftItem == CraftItem::NetherWart ? hit.blockType == Block::SouldSand
                                                   : isFarmlandBlock(hit.blockType);
    if (stack.isCraftItem() && stack.craftItem == CraftItem::CocoaBeans) { // COCOA
        int facing = -1;
        switch (hit.face) {
        case BlockFace::Back: // clicked the north side of the log: the pod hangs north of it
            facing = 0;
            break;
        case BlockFace::Right:
            facing = 1;
            break;
        case BlockFace::Front:
            facing = 2;
            break;
        case BlockFace::Left:
            facing = 3;
            break;
        default:
            break;
        }
        if (facing < 0 || !isCocoaLog(hit.blockType))
            return false;
        static const int podDirX[4] = {0, 1, 0, -1};
        static const int podDirZ[4] = {-1, 0, 1, 0};
        const int podX = hit.block.x + podDirX[facing];
        const int podZ = hit.block.z + podDirZ[facing];
        Block spot = Block::Air;
        if (!world.tryGetBlockAtWorld(podX, hit.block.y, podZ, spot) || spot != Block::Air)
            return false;
        if (!world.setBlockAtWorld(podX, hit.block.y, podZ, cocoaBlock(0, facing)))
            return false;
        if (!inventory.remove(toolSlot, 1)) {
            world.setBlockAtWorld(podX, hit.block.y, podZ, Block::Air);
            return false;
        }
        return true;
    }

    if (!stack.isCraftItem() || !isPlantableCrop(stack.craftItem) || hit.face != BlockFace::Top ||
        !supportedSoil) {
        return false;
    }
    Block above = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z, above) ||
        above != Block::Air) {
        return false;
    }
    if (!world.setBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z,
                               cropForItem(stack.craftItem))) {
        return false;
    }
    if (!inventory.remove(toolSlot, 1)) {
        world.setBlockAtWorld(hit.block.x, hit.block.y + 1, hit.block.z, Block::Air);
        return false;
    }
    return true;
}

bool useComposter(World& world, Inventory& inventory, const BlockRayHit& hit) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, block) ||
        !isComposterBlock(block)) {
        return false;
    }

    const int level = composterLevel(block);
    const std::size_t selectedSlot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack selected = inventory.slot(selectedSlot);
    if (level >= 7) {
        if (!selected.empty())
            return false;
        Inventory candidate = inventory;
        if (candidate.add(CraftItem::BoneMeal, 1) != 0 ||
            !world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Composter)) {
            return false;
        }
        inventory = candidate;
        return true;
    }

    const int chance = compostingChance(selected);
    if (chance == 0)
        return false;
    Inventory candidate = inventory;
    if (!candidate.remove(selectedSlot, 1))
        return false;

    if (randomPercent(chance) && !world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z,
                                                        composterBlockForLevel(level + 1))) {
        return false;
    }
    inventory = candidate;
    return true;
}

// REDSTONE_BONE_MEAL
bool applyBoneMeal(World& world, int x, int y, int z) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block))
        return false;
    if (isCropBlock(block)) {
        const int maxStage = cropMaxGrowthStage(block);
        const int stage = cropGrowthStage(block);
        if (stage < 0 || stage >= maxStage)
            return false;
        const int grow = 2 + (randomDrop(2) ? 1 : 0) + (randomDrop(2) ? 1 : 0);
        return world.setBlockAtWorld(x, y, z,
                                     withCropGrowthStage(block, std::min(maxStage, stage + grow)));
    }
    if (isSapling(block)) { // REDSTONE_SAPLING_UNIFY
        if (randomPercent(45))
            growSapling(world, x, y, z, block);
        return true;
    }
    if (block != Block::Grass)
        return false;
    Block above = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + 1, z, above) || above != Block::Air)
        return false;
    static unsigned state = 2463534242u;
    auto next = [&](int n) {
        state ^= state << 13;
        state ^= state >> 17;
        state ^= state << 5;
        return static_cast<int>(state % static_cast<unsigned>(n));
    };
    for (int attempt = 0; attempt < 14; ++attempt) {
        const int px = x + next(7) - 3;
        const int pz = z + next(7) - 3;
        for (int dy = 1; dy >= -1; --dy) {
            const int py = y + dy;
            Block soil = Block::Air;
            Block free = Block::Air;
            if (py < 0 || py + 1 >= Chunk::Height)
                continue;
            if (!world.tryGetBlockAtWorld(px, py, pz, soil) || soil != Block::Grass)
                continue;
            if (!world.tryGetBlockAtWorld(px, py + 1, pz, free) || free != Block::Air)
                continue;
            world.setBlockAtWorld(px, py + 1, pz, Block::ShortGrass);
            break;
        }
    }
    return true;
}

bool harvestSweetBerryBush(World& world, DroppedItems& droppedItems, const BlockRayHit& hit) {
    const int stage = hit.blockType == Block::SweetBerryBush2   ? 2
                      : hit.blockType == Block::SweetBerryBush3 ? 3
                                                                : -1;
    if (stage < 0)
        return false;
    const int count = stage == 2 ? 1 + (randomDrop(2) ? 1 : 0) : 2 + (randomDrop(2) ? 1 : 0);
    const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                        static_cast<float>(hit.block.y) + 0.45f,
                        static_cast<float>(hit.block.z) + 0.5f};
    if (!droppedItems.spawnCraftStack(CraftItem::SweetBerries, count, position))
        return false;
    return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::SweetBerryBush1);
}

void updateFarming(World& world, int centerX, int centerY, int centerZ, float deltaTime) {
    static float tickAccumulator = 0.0f;
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f)
        return;
    tickAccumulator += std::min(deltaTime, 0.1f);
    if (tickAccumulator < 1.0f)
        return;
    tickAccumulator -= 1.0f;

    constexpr int ScanRadius = 16;
    constexpr int ScanDepth = 12;
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(0, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, block) || !isFarmlandBlock(block)) {
                    continue;
                }
                const Block hydrated =
                    hasNearbyWater(world, x, y, z) ? Block::MoistFarmland : Block::Farmland;
                if (block != hydrated)
                    world.setBlockAtWorld(x, y, z, hydrated);
            }
        }
    }

    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block crop = Block::Air;
                Block soil = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, crop) || !isCropBlock(crop) ||
                    !world.tryGetBlockAtWorld(x, y - 1, z, soil) ||
                    cropGrowthStage(crop) >= cropMaxGrowthStage(crop)) {
                    continue;
                }
                const bool supported =
                    isNetherWartCrop(crop) ? soil == Block::SouldSand : isFarmlandBlock(soil);
                if (!supported)
                    continue;
                const int denominator = soil == Block::MoistFarmland ? 300 : 2100;
                if (randomDrop(denominator)) {
                    world.setBlockAtWorld(x, y, z,
                                          withCropGrowthStage(crop, cropGrowthStage(crop) + 1));
                }
            }
        }
    }

    // MELON_STEMS: a full-grown stem puts one fruit on a free side.
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block stem = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, stem) ||
                    (stem != Block::MelonStem7 && stem != Block::PumpkinStem7) || !randomDrop(300))
                    continue;
                const Block fruit = stem == Block::MelonStem7 ? Block::Melon : Block::Pumpkin;
                constexpr int Side[4][2] = {{1, 0}, {-1, 0}, {0, 1}, {0, -1}};
                bool hasFruit = false;
                for (const auto& s : Side) {
                    Block near = Block::Air;
                    if (world.tryGetBlockAtWorld(x + s[0], y, z + s[1], near) && near == fruit)
                        hasFruit = true;
                }
                if (hasFruit)
                    continue;
                const auto& side = Side[randomInt(0, 3)];
                Block space = Block::Air;
                Block ground = Block::Air;
                if (world.tryGetBlockAtWorld(x + side[0], y, z + side[1], space) &&
                    space == Block::Air &&
                    world.tryGetBlockAtWorld(x + side[0], y - 1, z + side[1], ground) &&
                    (ground == Block::Dirt || ground == Block::Grass ||
                     ground == Block::CoarseDirt || isFarmlandBlock(ground))) {
                    world.setBlockAtWorld(x + side[0], y, z + side[1], fruit);
                }
            }
        }
    }

    // Saplings grow on slower random ticks than crops. Dark/pale oak use the 2x2 rule.
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height - 10; ++y) {
                Block sapling = Block::Air;
                if (world.tryGetBlockAtWorld(x, y, z, sapling) && isSapling(sapling) &&
                    randomDrop(1200)) {
                    growSapling(world, x, y, z, sapling);
                }
            }
        }
    }

    // Sweet berry bushes grow on natural soil, independently from farmland hydration.
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block bush = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, bush) || bush < Block::SweetBerryBush0 ||
                    bush >= Block::SweetBerryBush3) {
                    continue;
                }
                if (randomDrop(240))
                    world.setBlockAtWorld(
                        x, y, z, static_cast<Block>(static_cast<unsigned char>(bush) + 1U));
            }
        }
    }

    // COCOA: pods grow on jungle logs; a pod whose log is gone falls off.
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height; ++y) {
                Block pod = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, pod) || !isCocoaBlock(pod))
                    continue;
                static const int podDirX[4] = {0, 1, 0, -1};
                static const int podDirZ[4] = {-1, 0, 1, 0};
                const int facing = cocoaFacing(pod);
                Block log = Block::Air;
                if (world.tryGetBlockAtWorld(x - podDirX[facing], y, z - podDirZ[facing], log) &&
                    !isCocoaLog(log)) {
                    world.setBlockAtWorld(x, y, z, Block::Air);
                    continue;
                }
                if (cocoaStage(pod) < 2 && randomDrop(160))
                    world.setBlockAtWorld(x, y, z, cocoaBlock(cocoaStage(pod) + 1, facing));
            }
        }
    }
}

// ----- dripstone behaviour (DRIPSTONE_INTERACTION) ----------------------------------
//
// Written from what pointed dripstone does in Minecraft (the idea, not its code): drops form at
// the tips of stalactites, stalactites with water over their rock grow very slowly (and grow
// stalagmites under them), and stalactites that lose their rock fall.
DripstoneEvents& dripstoneEvents() {
    static DripstoneEvents events;
    return events;
}

int stalactiteDamage(int length, float fallDistance) {
    const int perBlock = std::max(length, 6);
    const int distance = static_cast<int>(std::ceil(fallDistance - 1.0f));
    if (distance < 0)
        return 0;
    return std::min(distance * perBlock, 40);
}

namespace {

constexpr float DripStepSeconds = 1.0f;  // how often the stalactites are looked at
constexpr float DripChanceWet = 0.045f;  // per second, tip with water above its rock
constexpr float DripChanceDry = 0.0074f; // per second, any other free tip
// One random tick in 4096 per block per game tick, 3 per section, 20 ticks per second, and
// 0.011377778 per tick to grow: about once per 100 minutes. Multiply to speed it up.
constexpr float GrowthChancePerSecond = 0.0001667f;
constexpr float GrowthSpeed = 1.0f;
constexpr int GrowthMaxLength = 7;   // a stalactite longer than this does not grow
constexpr int StalagmiteSearch = 10; // blocks under the tip where a stalagmite grows
constexpr int WaterSearch = 11;      // blocks up the stalactite to its rock

bool dripIsStalactite(Block block) {
    return isPointedDripstone(block) && !isStalagmiteBlock(block);
}

float dripRandom() {
    static thread_local std::mt19937 generator{std::random_device{}()};
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(generator);
}

// A stalactite tip with nothing under it: a drop can form there.
bool dripFreeTip(World& world, int x, int y, int z, Block block) {
    if (!dripIsStalactite(block) || pointedThickness(block) != PointedThickness::Tip)
        return false;
    Block below = Block::Air;
    return world.tryGetBlockAtWorld(x, y - 1, z, below) && below == Block::Air;
}

// Is there a water source over the rock that the stalactite ending in the tip at (x, y, z)
// hangs from?
bool dripWaterOverRoot(World& world, int x, int y, int z) {
    for (int i = 1; i <= WaterSearch; ++i) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y + i, z, block))
            return false;
        if (dripIsStalactite(block))
            continue;
        if (isPointedDripstone(block))
            return false; // a stalagmite: this is not a stalactite
        Block over = Block::Air;
        return world.tryGetBlockAtWorld(x, y + i + 1, z, over) && over == Block::Water;
    }
    return false;
}

// The cell in front of a tip is free (air) or holds the unmerged tip of the opposite kind.
bool dripCanTipGrow(World& world, int x, int y, int z, bool up) {
    Block front = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + (up ? 1 : -1), z, front))
        return false;
    if (isAnyWater(front))
        return false;
    if (front == Block::Air)
        return true;
    return front == (up ? Block::PointedDripstoneDownTip : Block::PointedDripstoneUpTip);
}

// One cell longer from the tip at (x, y, z), in the direction of the tip: into free space, or
// into the tip of the opposite kind (then both become merged tips).
void dripGrowFrom(World& world, int x, int y, int z, bool up) {
    const int step = up ? 1 : -1;
    Block target = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + step, z, target))
        return;
    const Block opposite = up ? Block::PointedDripstoneDownTip : Block::PointedDripstoneUpTip;
    const DripstoneEvents& events = dripstoneEvents();
    if (target == opposite) {
        const int stalactiteY = up ? y + step : y;
        const int stalagmiteY = up ? y : y + step;
        world.setBlockAtWorld(x, stalactiteY, z, Block::PointedDripstoneDownTipMerge);
        world.setBlockAtWorld(x, stalagmiteY, z, Block::PointedDripstoneUpTipMerge);
        refreshPointedColumn(world, x, stalactiteY + 1, z, 1);
        refreshPointedColumn(world, x, stalagmiteY - 1, z, -1);
        if (events.onGrow)
            events.onGrow(x, y + step, z);
    } else if (target == Block::Air || target == Block::Water) {
        world.setBlockAtWorld(x, y + step, z,
                              up ? Block::PointedDripstoneUpTip : Block::PointedDripstoneDownTip);
        refreshPointedColumn(world, x, y, z, -step); // the old tip is not a tip any more
        if (events.onGrow)
            events.onGrow(x, y + step, z);
    }
}

// A stalagmite grows under the tip at (x, tipY, z): the tip of one that is already there gets
// one cell taller, or a new one starts on the first solid ground within a few blocks. Water
// or a solid block in the way stops the search.
void dripGrowStalagmiteBelow(World& world, int x, int tipY, int z) {
    for (int i = 1; i <= StalagmiteSearch; ++i) {
        const int y = tipY - i;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || isAnyWater(block))
            return;
        if (block == Block::PointedDripstoneUpTip && dripCanTipGrow(world, x, y, z, true)) {
            dripGrowFrom(world, x, y, z, true);
            return;
        }
        Block ground = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y - 1, z, ground))
            return;
        const bool sturdy = (world.isSolidAtBlock(x, y - 1, z) && !isPointedDripstone(ground)) ||
                            (isPointedDripstone(ground) && isStalagmiteBlock(ground));
        if (sturdy && !isAnyWater(ground)) {
            dripGrowFrom(world, x, y - 1, z, true); // grows into (x, y, z)
            return;
        }
        if (block != Block::Air && (!isPlantBlock(block) || isPointedDripstone(block)))
            return;
    }
}

// The stalactite whose top cell is (x, y, z) hangs from a dripstone block with a water source
// right over it: it may grow.
void dripTryGrow(World& world, int x, int y, int z, Block top, const std::function<float()>& unit) {
    Block rock = Block::Air;
    Block over = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y + 1, z, rock) || rock != Block::DripstoneBlock)
        return;
    if (!world.tryGetBlockAtWorld(x, y + 2, z, over) || over != Block::Water)
        return;

    int tipY = y;
    if (pointedThickness(top) != PointedThickness::Tip) {
        bool found = false;
        for (int i = 1; i < GrowthMaxLength; ++i) {
            Block cell = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y - i, z, cell) || !dripIsStalactite(cell))
                return;
            if (pointedThickness(cell) == PointedThickness::Tip) {
                tipY = y - i;
                found = true;
                break;
            }
        }
        if (!found)
            return; // a merged tip does not grow
    }
    if (!dripCanTipGrow(world, x, tipY, z, false))
        return;
    if (unit() < 0.5f) {
        dripGrowFrom(world, x, tipY, z, false);
    } else {
        dripGrowStalagmiteBelow(world, x, tipY, z);
    }
}

} // namespace

// ----- falling stalactites (DRIPSTONE_FALLING) --------------------------------------
//
// When the rock a stalactite hangs from is gone, the whole column falls like a falling block: after
// a short delay it moves down one cell at a time (real blocks, so the world draws it), hurts what
// it touches (once each) and breaks when it lands: the cells go, the game is told (sound, dust, one
// item per cell). It passes through air, water and plants and stops on anything else.
namespace {

constexpr float FallDelay = 0.1f;          // seconds before it lets go (2 ticks in Minecraft)
constexpr float FallGravity = 20.0f;       // blocks per second per second
constexpr std::size_t MaximumFalling = 24; // more than this vanish at once

struct FallingStalactite {
    int x{0};
    int z{0};
    int topY{0};              // the cell at the top of the column now
    int startTipY{0};         // where the tip was when it let go
    std::vector<Block> cells; // from the top cell down to the tip
    float delay{FallDelay};
    float velocity{0.0f};
    float pending{0.0f}; // distance fallen that has not become a step yet
    StalactiteImpact impact;
};

std::vector<FallingStalactite>& fallingStalactites() {
    static std::vector<FallingStalactite> list;
    return list;
}

// Without the landing event nobody would hear about the landing: then stalactites vanish at once.
bool stalactitesFall() {
    return static_cast<bool>(dripstoneEvents().onStalactiteFall);
}

bool stalactiteIsFalling(int x, int y, int z) {
    for (const FallingStalactite& fall : fallingStalactites()) {
        if (fall.x == x && fall.z == z && y <= fall.topY &&
            y > fall.topY - static_cast<int>(fall.cells.size())) {
            return true;
        }
    }
    return false;
}

bool startStalactiteFall(World& world, int x, int topY, int z, int length) {
    std::vector<FallingStalactite>& list = fallingStalactites();
    if (length <= 0)
        return false;
    if (stalactiteIsFalling(x, topY, z))
        return true;
    if (list.size() >= MaximumFalling)
        return false;
    FallingStalactite fall;
    fall.x = x;
    fall.z = z;
    fall.topY = topY;
    fall.startTipY = topY - length + 1;
    for (int i = 0; i < length; ++i) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, topY - i, z, block) || !dripIsStalactite(block))
            return false;
        fall.cells.push_back(block);
    }
    list.push_back(std::move(fall));
    return true;
}

// A stalactite with nothing above it (found by the look around the player): it falls.
void startLooseStalactite(World& world, int x, int topY, int z) {
    int length = 0;
    for (int y = topY; length < 24; --y) {
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block) || !dripIsStalactite(block))
            break;
        ++length;
    }
    startStalactiteFall(world, x, topY, z, length);
}

bool stalactiteCanFallInto(Block block) {
    return block == Block::Air || isAnyWater(block) ||
           (isPlantBlock(block) && !isPointedDripstone(block));
}

// The column breaks: the cells go and the game is told where it landed.
void landStalactite(World& world, const FallingStalactite& fall, int landingY) {
    const int length = static_cast<int>(fall.cells.size());
    const int tipY = fall.topY - length + 1;
    for (int i = 0; i < length; ++i) {
        Block block = Block::Air;
        if (world.tryGetBlockAtWorld(fall.x, fall.topY - i, fall.z, block) &&
            dripIsStalactite(block)) {
            world.setBlockAtWorld(fall.x, fall.topY - i, fall.z, Block::Air);
        }
    }
    const DripstoneEvents& events = dripstoneEvents();
    if (events.onStalactiteFall)
        events.onStalactiteFall(fall.x, fall.z, fall.topY, tipY, landingY, length);
}

void touchStalactite(FallingStalactite& fall) {
    const DripstoneEvents& events = dripstoneEvents();
    if (!events.onStalactiteTouch)
        return;
    const int length = static_cast<int>(fall.cells.size());
    const int tipY = fall.topY - length + 1;
    events.onStalactiteTouch(fall.x, fall.topY, tipY, fall.z,
                             static_cast<float>(fall.startTipY - tipY), length, fall.impact);
}

// One cell down: 1 = moved, 0 = landed (the column is gone), -1 = the chunk under it is not loaded.
int stepStalactiteDown(World& world, FallingStalactite& fall) {
    const int length = static_cast<int>(fall.cells.size());
    const int tipY = fall.topY - length + 1;
    Block top = Block::Air;
    Block below = Block::Air;
    if (!world.tryGetBlockAtWorld(fall.x, fall.topY, fall.z, top) ||
        !world.tryGetBlockAtWorld(fall.x, tipY - 1, fall.z, below)) {
        return -1;
    }
    if (!dripIsStalactite(top)) { // somebody broke part of it while it fell
        landStalactite(world, fall, tipY - 1);
        return 0;
    }
    if (!stalactiteCanFallInto(below)) {
        landStalactite(world, fall, tipY - 1);
        return 0;
    }
    for (int i = length - 1; i >= 0; --i) { // from the tip up, so that nothing is overwritten
        world.setBlockAtWorld(fall.x, fall.topY - 1 - i, fall.z,
                              fall.cells[static_cast<std::size_t>(i)]);
    }
    world.setBlockAtWorld(fall.x, fall.topY, fall.z, Block::Air);
    --fall.topY;
    return 1;
}

void stepFallingStalactites(World& world, float deltaTime) {
    std::vector<FallingStalactite>& list = fallingStalactites();
    for (std::size_t index = 0; index < list.size();) {
        FallingStalactite& fall = list[index];
        bool landed = false;
        if (fall.delay > 0.0f) {
            fall.delay -= deltaTime;
        } else {
            fall.velocity += FallGravity * deltaTime;
            fall.pending += fall.velocity * deltaTime;
            while (fall.pending >= 1.0f && !landed) {
                fall.pending -= 1.0f;
                const int result = stepStalactiteDown(world, fall);
                if (result == 0) {
                    landed = true;
                } else if (result < 0) {
                    fall.pending = 0.0f;
                    break;
                } else {
                    touchStalactite(fall);
                }
            }
        }
        if (landed)
            list.erase(list.begin() + static_cast<std::ptrdiff_t>(index));
        else
            ++index;
    }
}

} // namespace

// ----- falling anvils (ANVIL) ------------------------------------------------------
void updateFallingAnvils(World& world, int centerX, int centerY, int centerZ, float deltaTime,
                         const std::function<void(FallingAnvil&)>& onMove,
                         const std::function<void(const FallingAnvil&)>& onLand) {
    static std::vector<FallingAnvil> falling;
    static float scanTimer = 0.0f;
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f)
        return;
    deltaTime = std::min(deltaTime, 0.1f);

    // Look around the player for anvils that lost their support.
    scanTimer += deltaTime;
    if (scanTimer >= 0.2f) {
        scanTimer = 0.0f;
        for (int x = centerX - 16; x <= centerX + 16; ++x) {
            for (int z = centerZ - 16; z <= centerZ + 16; ++z) {
                for (int y = std::max(1, centerY - 16); y <= centerY + 24 && y < Chunk::Height;
                     ++y) {
                    Block block = Block::Air;
                    Block below = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isAnvilBlock(block) ||
                        !world.tryGetBlockAtWorld(x, y - 1, z, below) ||
                        !stalactiteCanFallInto(below))
                        continue;
                    const bool known =
                        std::any_of(falling.begin(), falling.end(), [&](const FallingAnvil& anvil) {
                            return anvil.x == x && anvil.y == y && anvil.z == z;
                        });
                    if (!known) {
                        FallingAnvil anvil;
                        anvil.x = x;
                        anvil.y = y;
                        anvil.z = z;
                        falling.push_back(anvil);
                    }
                }
            }
        }
    }

    for (std::size_t index = 0; index < falling.size();) {
        FallingAnvil& anvil = falling[index];
        bool finished = false;
        if (anvil.delay > 0.0f) {
            anvil.delay -= deltaTime;
        } else {
            anvil.velocity += FallGravity * deltaTime;
            anvil.pending += anvil.velocity * deltaTime;
            while (anvil.pending >= 1.0f && !finished) {
                anvil.pending -= 1.0f;
                Block block = Block::Air;
                Block below = Block::Air;
                if (!world.tryGetBlockAtWorld(anvil.x, anvil.y, anvil.z, block) ||
                    !isAnvilBlock(block)) {
                    finished = true; // somebody broke it in the air
                } else if (anvil.y <= 0 ||
                           !world.tryGetBlockAtWorld(anvil.x, anvil.y - 1, anvil.z, below)) {
                    anvil.pending = 0.0f; // wait for the chunk
                    break;
                } else if (!stalactiteCanFallInto(below)) {
                    onLand(anvil);
                    finished = true;
                } else {
                    world.setBlockAtWorld(anvil.x, anvil.y - 1, anvil.z, block);
                    world.setBlockAtWorld(anvil.x, anvil.y, anvil.z, Block::Air);
                    --anvil.y;
                    ++anvil.fallen;
                    onMove(anvil);
                }
            }
        }
        if (finished)
            falling.erase(falling.begin() + static_cast<std::ptrdiff_t>(index));
        else
            ++index;
    }
}

void DripstoneManager::scan(World& world, int centerX, int centerY, int centerZ,
                            const std::function<float()>& unit) const {
    constexpr int ScanRadius = 16;
    constexpr int ScanDepth = 12;
    const DripstoneEvents& events = dripstoneEvents();
    for (int x = centerX - ScanRadius; x <= centerX + ScanRadius; ++x) {
        for (int z = centerZ - ScanRadius; z <= centerZ + ScanRadius; ++z) {
            for (int y = std::max(1, centerY - ScanDepth);
                 y <= centerY + ScanDepth && y < Chunk::Height - 3; ++y) {
                Block block = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, block) || !dripIsStalactite(block))
                    continue;
                if (events.onDrip && dripFreeTip(world, x, y, z, block)) {
                    const float chance =
                        dripWaterOverRoot(world, x, y, z) ? DripChanceWet : DripChanceDry;
                    if (unit() < chance * DripStepSeconds)
                        events.onDrip(x, y, z, false);
                }
                Block above = Block::Air;
                if (world.tryGetBlockAtWorld(x, y + 1, z, above) && !dripIsStalactite(above)) {
                    if (above == Block::Air && stalactitesFall() && !stalactiteIsFalling(x, y, z)) {
                        startLooseStalactite(world, x, y, z); // DRIPSTONE_FALLING: nothing holds it
                        continue;
                    }
                    if (unit() < GrowthChancePerSecond * GrowthSpeed * DripStepSeconds) {
                        dripTryGrow(world, x, y, z, block, unit);
                    }
                }
            }
        }
    }
}

void DripstoneManager::update(World& world, int centerX, int centerY, int centerZ,
                              float deltaTime) {
    if (!std::isfinite(deltaTime) || deltaTime <= 0.0f)
        return;
    stepFallingStalactites(world, std::min(deltaTime, 0.1f)); // DRIPSTONE_FALLING
    timer += std::min(deltaTime, 0.25f);
    if (timer < DripStepSeconds)
        return;
    timer -= DripStepSeconds;
    static const std::function<float()> random = dripRandom;
    scan(world, centerX, centerY, centerZ, random);
}

// BED: places both halves; the head goes in the direction the player is looking.
bool placeBed(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
              const std::function<bool(int, int, int)>& blockedByPlayer) {
    const ItemStack stack = inventory.selectedStack();
    if (!stack.isCraftItem() ||
        (!isDyedBedItem(stack.craftItem) && stack.craftItem != CraftItem::Bed) ||
        stack.count <= 0) {
        return false;
    }
    BlockPosition foot = hit.placement;
    if (isPlantBlock(hit.blockType) || hit.blockType == Block::SnowLayer)
        foot = hit.block;
    const int facing = std::abs(lookDirection.x) > std::abs(lookDirection.z)
                           ? (lookDirection.x > 0.0f ? 1 : 3)
                           : (lookDirection.z > 0.0f ? 2 : 0);
    const int headX = foot.x + bedDx(facing);
    const int headZ = foot.z + bedDz(facing);
    const auto usable = [&](int x, int z) {
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(x, foot.y, z, here))
            return false;
        if (here != Block::Air && !isPlantBlock(here) && here != Block::SnowLayer) {
            return false;
        }
        if (!world.isSolidAtBlock(x, foot.y - 1, z))
            return false;
        return !blockedByPlayer(x, foot.y, z);
    };
    if (!usable(foot.x, foot.z) || !usable(headX, headZ))
        return false;
    clearPlantCell(world, foot.x, foot.y, foot.z);
    clearPlantCell(world, headX, foot.y, headZ);
    const DyeColor bedColor =
        isDyedBedItem(stack.craftItem) ? bedItemColor(stack.craftItem) : DyeColor::White;
    const Block footBlock = bedColor == DyeColor::White ? makeBedBlock(false, facing)
                                                        : makeDyedBedBlock(bedColor, false, facing);
    const Block headBlock = bedColor == DyeColor::White ? makeBedBlock(true, facing)
                                                        : makeDyedBedBlock(bedColor, true, facing);
    if (!world.setBlockAtWorld(foot.x, foot.y, foot.z, footBlock)) {
        return false;
    }
    if (!world.setBlockAtWorld(headX, foot.y, headZ, headBlock)) {
        world.setBlockAtWorld(foot.x, foot.y, foot.z, Block::Air);
        return false;
    }
    return inventory.remove(Inventory::MainSlotCount + inventory.selectedHotbar(), 1);
}

// FIRE-BEGIN
namespace {

bool isFlammable(Block block) {
    return isLeavesBlock(block) || isLogBlock(block) ||
           (block == Block::BirchPlanks || block == Block::OakPlanks) ||
           block == Block::DarkOakPlanks ||
           (isExtraPlanksBlock(block) && block != Block::CrimsonPlanks &&
            block != Block::WarpedPlanks) // WOOD_DOORS: nether wood does not burn
           || block == Block::ShortGrass || block == Block::ShortDryGrass ||
           block == Block::TallDryGrass || block == Block::TallDryGrassTop ||
           block == Block::Fern || block == Block::DeadBush;
}

float fireRandom() {
    static thread_local std::mt19937 generator(std::random_device{}());
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(generator);
}

constexpr int NeighbourOffsets[6][3] = {{-1, 0, 0}, {1, 0, 0},  {0, 1, 0},
                                        {0, -1, 0}, {0, 0, -1}, {0, 0, 1}};
constexpr std::size_t MaximumFires = 300;

bool touchesFlammable(const World& world, int x, int y, int z) {
    for (const auto& offset : NeighbourOffsets) {
        Block neighbour = Block::Air;
        if (world.tryGetBlockAtWorld(x + offset[0], y + offset[1], z + offset[2], neighbour) &&
            isFlammable(neighbour)) {
            return true;
        }
    }
    return false;
}

} // namespace

bool FireManager::addFire(World& world, int x, int y, int z) {
    if (fires.size() >= MaximumFires)
        return false;
    Block here = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, here))
        return false;
    const bool replaceable = here == Block::Air || here == Block::SnowLayer || isFlammable(here) ||
                             (isPlantBlock(here) && !isSeagrassBlock(here) && here != Block::Fire);
    if (!replaceable)
        return false;
    if (!world.setBlockAtWorld(x, y, z, Block::Fire))
        return false;
    fires.push_back({x, y, z, 0.0f, 4.0f + 5.0f * fireRandom(), 0.0f});
    return true;
}

bool FireManager::ignite(World& world, const BlockRayHit& hit) {
    BlockPosition cell = hit.placement;
    if (isPlantBlock(hit.blockType) || hit.blockType == Block::SnowLayer)
        cell = hit.block;
    Block here = Block::Air;
    if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here))
        return false;
    if (here != Block::Air && here != Block::SnowLayer &&
        !(isPlantBlock(here) && !isSeagrassBlock(here) && here != Block::Fire)) {
        return false;
    }
    if (!world.isSolidAtBlock(cell.x, cell.y - 1, cell.z) &&
        !touchesFlammable(world, cell.x, cell.y, cell.z)) {
        return false;
    }
    return addFire(world, cell.x, cell.y, cell.z);
}

void FireManager::update(World& world, float deltaTime) {
    const float dt = std::clamp(deltaTime, 0.0f, 0.1f);
    for (std::size_t i = 0; i < fires.size();) {
        FireCell cell = fires[i]; // a copy: addFire() below may reallocate the vector
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here) || here != Block::Fire) {
            fires[i] = fires.back(); // broken by the player, or its chunk is gone
            fires.pop_back();
            continue;
        }
        cell.age += dt;
        cell.tickTimer += dt;
        bool burnOut = false;
        if (cell.tickTimer >= 0.5f) {
            cell.tickTimer -= 0.5f;
            const bool fuel = touchesFlammable(world, cell.x, cell.y, cell.z);
            if (!fuel && !world.isSolidAtBlock(cell.x, cell.y - 1, cell.z)) {
                burnOut = true; // nothing to burn on
            } else {
                if (fuel) {
                    cell.lifetime = std::max(cell.lifetime, cell.age + 2.0f);
                    for (const auto& offset : NeighbourOffsets) {
                        const int nx = cell.x + offset[0];
                        const int ny = cell.y + offset[1];
                        const int nz = cell.z + offset[2];
                        Block neighbour = Block::Air;
                        if (world.tryGetBlockAtWorld(nx, ny, nz, neighbour) &&
                            isFlammable(neighbour) && fireRandom() < 0.25f) {
                            addFire(world, nx, ny, nz); // the block burns up into fire
                        }
                    }
                }
                for (const auto& offset : NeighbourOffsets) {
                    const int nx = cell.x + offset[0];
                    const int ny = cell.y + offset[1];
                    const int nz = cell.z + offset[2];
                    Block neighbour = Block::Air;
                    if (world.tryGetBlockAtWorld(nx, ny, nz, neighbour) &&
                        neighbour == Block::Air && touchesFlammable(world, nx, ny, nz) &&
                        fireRandom() < 0.12f) {
                        addFire(world, nx, ny, nz); // spreads to free cells next to fuel
                    }
                }
                if (cell.age >= cell.lifetime && !fuel)
                    burnOut = true;
            }
        }
        if (burnOut) {
            world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Air);
            fires[i] = fires.back();
            fires.pop_back();
            continue;
        }
        fires[i] = cell;
        ++i;
    }
}

void FireManager::extinguishAll(World& world) {
    for (const FireCell& cell : fires) {
        Block here = Block::Air;
        if (world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here) && here == Block::Fire) {
            world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Air);
        }
    }
    fires.clear();
}
// FIRE-END

// BUCKET: an empty bucket scoops up the water source you look at; a full one pours a
// source into the free cell in front of the block you aim at.
bool useBucket(World& world, Inventory& inventory, Vec3 origin, Vec3 direction, float reach,
               const BlockRayHit* solidHit) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack held = inventory.slot(slot);
    if (!held.isCraftItem())
        return false;
    const auto swapHeld = [&](Inventory& target, CraftItem result) {
        if (held.count == 1) {
            return target.setSlot(slot, {Block::Air, 1, ToolType::None, 0, result});
        }
        return target.remove(slot, 1) && target.add(result, 1) == 0;
    };

    // WATER_CAULDRON: a water bucket fills it, an empty one takes a full cauldron back
    if (solidHit != nullptr && isCauldron(solidHit->blockType) &&
        (held.craftItem == CraftItem::WaterBucket || held.craftItem == CraftItem::Bucket)) {
        const bool filling = held.craftItem == CraftItem::WaterBucket;
        const int water = cauldronWater(solidHit->blockType);
        if (filling ? water == 3 : water != 3)
            return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, filling ? CraftItem::Bucket : CraftItem::WaterBucket) ||
            !world.setBlockAtWorld(solidHit->block.x, solidHit->block.y, solidHit->block.z,
                                   cauldronWithWater(filling ? 3 : 0)))
            return false;
        inventory = candidate;
        return true;
    }

    if (held.craftItem == CraftItem::Bucket) {
        const Vec3 look = normalize(direction);
        const float limit = solidHit != nullptr ? std::min(reach, solidHit->distance) : reach;
        for (float distance = 0.0f; distance <= limit; distance += 0.05f) {
            const int x = static_cast<int>(std::floor(origin.x + look.x * distance));
            const int y = static_cast<int>(std::floor(origin.y + look.y * distance));
            const int z = static_cast<int>(std::floor(origin.z + look.z * distance));
            Block block = Block::Air;
            if (!world.tryGetBlockAtWorld(x, y, z, block))
                return false;
            if (block != Block::Water && block != Block::Lava)
                continue;                    // only source blocks can be scooped
            Inventory candidate = inventory; // LAVA_BUCKET
            if (!swapHeld(candidate,
                          block == Block::Lava ? CraftItem::LavaBucket : CraftItem::WaterBucket))
                return false;
            if (!world.setBlockAtWorld(x, y, z, Block::Air))
                return false;
            inventory = candidate;
            return true;
        }
        return false;
    }

    if (held.craftItem == CraftItem::TadpoleBucket) { // TADPOLE_BUCKET: pours like a water bucket
        if (solidHit == nullptr)
            return false;
        BlockPosition cell = solidHit->placement;
        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {
            cell = solidHit->block;
        }
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here))
            return false;
        const bool freeCell = here == Block::Air || here == Block::SnowLayer ||
                              isFlowingWater(here) ||
                              (isPlantBlock(here) && !isSeagrassBlock(here));
        if (!freeCell)
            return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, CraftItem::Bucket))
            return false;
        clearPlantCell(world, cell.x, cell.y, cell.z);
        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Water))
            return false;
        inventory = candidate;
        return true;
    }
    if (held.craftItem == CraftItem::CodBucket || held.craftItem == CraftItem::SalmonBucket ||
        held.craftItem == CraftItem::PufferfishBucket ||
        held.craftItem == CraftItem::TropicalFishBucket) { // FISH_BUCKET: pours like a water bucket
        if (solidHit == nullptr)
            return false;
        BlockPosition cell = solidHit->placement;
        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {
            cell = solidHit->block;
        }
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here))
            return false;
        const bool freeCell = here == Block::Air || here == Block::SnowLayer ||
                              isFlowingWater(here) ||
                              (isPlantBlock(here) && !isSeagrassBlock(here));
        if (!freeCell)
            return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, CraftItem::Bucket))
            return false;
        clearPlantCell(world, cell.x, cell.y, cell.z);
        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Water))
            return false;
        inventory = candidate;
        return true;
    }
    if (held.craftItem == CraftItem::WaterBucket ||
        held.craftItem == CraftItem::AxolotlBucket) { // AXOLOTL_BUCKET
        if (solidHit == nullptr)
            return false;
        BlockPosition cell = solidHit->placement;
        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {
            cell = solidHit->block;
        }
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here))
            return false;
        const bool freeCell = here == Block::Air || here == Block::SnowLayer ||
                              isFlowingWater(here) ||
                              (isPlantBlock(here) && !isSeagrassBlock(here));
        if (!freeCell)
            return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, CraftItem::Bucket))
            return false;
        clearPlantCell(world, cell.x, cell.y, cell.z); // also the other half of a tall plant
        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Water))
            return false;
        inventory = candidate;
        return true;
    }
    if (held.craftItem == CraftItem::LavaBucket) { // LAVA_BUCKET: pours a lava source
        if (solidHit == nullptr)
            return false;
        BlockPosition cell = solidHit->placement;
        if (isPlantBlock(solidHit->blockType) || solidHit->blockType == Block::SnowLayer) {
            cell = solidHit->block;
        }
        Block here = Block::Air;
        if (!world.tryGetBlockAtWorld(cell.x, cell.y, cell.z, here))
            return false;
        const bool freeCell = here == Block::Air || here == Block::SnowLayer ||
                              isFlowingLava(here) || (isPlantBlock(here) && !isSeagrassBlock(here));
        if (!freeCell)
            return false;
        Inventory candidate = inventory;
        if (!swapHeld(candidate, CraftItem::Bucket))
            return false;
        clearPlantCell(world, cell.x, cell.y, cell.z);
        if (!world.setBlockAtWorld(cell.x, cell.y, cell.z, Block::Lava))
            return false;
        inventory = candidate;
        return true;
    }
    return false;
}

// BREWING: filling a glass bottle leaves the water source in place.
bool useGlassBottle(World& world, Inventory& inventory, Vec3 origin, Vec3 direction, float reach,
                    const BlockRayHit* solidHit) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack held = inventory.slot(slot);
    if (!held.isCraftItem() || held.craftItem != CraftItem::EmptyGlassBottle)
        return false;

    // HONEY_BOTTLE: a bee nest gives honey. It has no honey levels, so each nest has to rest for
    // 3 minutes before it gives again (kept in memory: every nest is full again after a restart).
    if (solidHit != nullptr && redstone::isBeeNest(solidHit->blockType)) { // BEE_NEST_HONEY
        // only a full nest (honey level 5) gives its honey; the nest goes back to level 0
        if (redstone::beeNestHoneyLevel(solidHit->blockType) < 5)
            return false;
        Inventory candidate = inventory;
        if (held.count == 1) {
            if (!candidate.setSlot(slot,
                                   {Block::Air, 1, ToolType::None, 0, CraftItem::HoneyBottle})) {
                return false;
            }
        } else if (!candidate.remove(slot, 1) || candidate.add(CraftItem::HoneyBottle, 1) != 0) {
            return false;
        }
        if (!world.setBlockAtWorld(solidHit->block.x, solidHit->block.y, solidHit->block.z,
                                   redstone::beeNestBlock(0))) {
            return false;
        }
        inventory = candidate;
        return true;
    }

    const Vec3 look = normalize(direction);
    const float limit = solidHit != nullptr ? std::min(reach, solidHit->distance) : reach;
    for (float distance = 0.0f; distance <= limit; distance += 0.05f) {
        const int x = static_cast<int>(std::floor(origin.x + look.x * distance));
        const int y = static_cast<int>(std::floor(origin.y + look.y * distance));
        const int z = static_cast<int>(std::floor(origin.z + look.z * distance));
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, block))
            return false;
        if (block != Block::Water)
            continue;

        Inventory candidate = inventory;
        if (held.count == 1) {
            if (!candidate.setSlot(slot,
                                   {Block::Air, 1, ToolType::None, 0, CraftItem::WaterBottle})) {
                return false;
            }
        } else if (!candidate.remove(slot, 1) || candidate.add(CraftItem::WaterBottle, 1) != 0) {
            return false;
        }
        inventory = candidate;
        return true;
    }
    return false;
}

// LUSH_GLOW_BERRIES
bool pickGlowBerries(World& world, DroppedItems& droppedItems, const BlockRayHit& hit) {
    Block unlit = Block::Air;
    if (hit.blockType == Block::CaveVinesLit) {
        unlit = Block::CaveVines;
    } else if (hit.blockType == Block::CaveVinesPlantLit) {
        unlit = Block::CaveVinesPlant;
    } else {
        return false;
    }
    const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                        static_cast<float>(hit.block.y) + 0.5f,
                        static_cast<float>(hit.block.z) + 0.5f};
    if (!droppedItems.spawnCraftStack(CraftItem::GlowBerries, 1, position))
        return false;
    return world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, unlit);
}

bool placeGlowBerries(World& world, Inventory& inventory, std::size_t toolSlot,
                      const BlockRayHit& hit) {
    const ItemStack& stack = inventory.slot(toolSlot);
    if (!stack.isCraftItem() || stack.craftItem != CraftItem::GlowBerries)
        return false;
    // Cave vines hang from the underside of a solid block.
    if (hit.face != BlockFace::Bottom)
        return false;
    if (isPlantBlock(hit.blockType) || isThinGroundCover(hit.blockType) ||
        !world.isSolidAtBlock(hit.block.x, hit.block.y, hit.block.z)) {
        return false;
    }
    Block below = Block::Air;
    if (!world.tryGetBlockAtWorld(hit.block.x, hit.block.y - 1, hit.block.z, below) ||
        below != Block::Air) {
        return false;
    }
    if (!world.setBlockAtWorld(hit.block.x, hit.block.y - 1, hit.block.z, Block::CaveVines)) {
        return false;
    }
    if (!inventory.remove(toolSlot, 1)) {
        world.setBlockAtWorld(hit.block.x, hit.block.y - 1, hit.block.z, Block::Air);
        return false;
    }
    return true;
}

// ----- LUSH_PHASE3: lush plants that change while the game runs -------------------------------
//  * Big dripleaf: stand on a leaf for TiltDelay seconds and it tilts down (it becomes a passable,
//    lowered leaf, so you fall). A few seconds after you are gone it springs back. Tilting is a
//    temporary edit: it is never saved, a reloaded world has every leaf up again.
//  * Cave vines grow longer, slowly, up to MaxVineLength cells; new tips sometimes carry berries.
void LushPlantManager::update(World& world, Vec3 feet, float deltaTime) {
    updateLeaves(world, feet, deltaTime);
    growthTimer += deltaTime;
    if (growthTimer >= GrowthInterval) {
        growthTimer = 0.0f;
        growVines(world, static_cast<int>(std::floor(feet.x)), static_cast<int>(std::floor(feet.y)),
                  static_cast<int>(std::floor(feet.z)));
    }
}

void LushPlantManager::updateLeaves(World& world, Vec3 feet, float deltaTime) {
    const int footX = static_cast<int>(std::floor(feet.x));
    const int footZ = static_cast<int>(std::floor(feet.z));
    const int under = static_cast<int>(std::floor(feet.y - 0.05f));
    Block below = Block::Air;
    // The plate is the top of its cell, so a player standing on it has his feet at y + 1.
    const bool onLeaf = world.tryGetBlockAtWorld(footX, under, footZ, below) &&
                        below == Block::BigDripleaf &&
                        feet.y - static_cast<float>(under + 1) < 0.25f;
    if (onLeaf && leaves.size() < 64) {
        bool known = false;
        for (const Leaf& leaf : leaves) {
            if (leaf.x == footX && leaf.y == under && leaf.z == footZ) {
                known = true;
                break;
            }
        }
        if (!known)
            leaves.push_back(Leaf{footX, under, footZ, 0.0f, false});
    }
    for (std::size_t i = 0; i < leaves.size();) {
        Leaf& leaf = leaves[i];
        Block block = Block::Air;
        bool remove = !world.tryGetBlockAtWorld(leaf.x, leaf.y, leaf.z, block);
        if (!remove) {
            const bool playerOn = onLeaf && leaf.x == footX && leaf.y == under && leaf.z == footZ;
            if (!leaf.tilted) {
                if (block != Block::BigDripleaf || !playerOn) {
                    remove = true; // broken, or the player stepped off in time
                } else {
                    leaf.timer += deltaTime;
                    if (leaf.timer >= TiltDelay) {
                        world.setTransientBlockAtWorld(leaf.x, leaf.y, leaf.z,
                                                       Block::BigDripleafTilted);
                        leaf.tilted = true;
                        leaf.timer = 0.0f;
                    }
                }
            } else if (block != Block::BigDripleafTilted) {
                remove = true;
            } else {
                leaf.timer += deltaTime;
                const bool playerInside = footX == leaf.x && footZ == leaf.z &&
                                          feet.y > static_cast<float>(leaf.y) - 0.5f &&
                                          feet.y < static_cast<float>(leaf.y) + 1.5f;
                if (leaf.timer >= ResetDelay && !playerInside) {
                    world.setTransientBlockAtWorld(leaf.x, leaf.y, leaf.z, Block::BigDripleaf);
                    remove = true;
                }
            }
        }
        if (remove) {
            leaves.erase(leaves.begin() + static_cast<std::ptrdiff_t>(i));
        } else {
            ++i;
        }
    }
}

void LushPlantManager::growVines(World& world, int centerX, int centerY, int centerZ) {
    growBamboo(world, centerX, centerY, centerZ); // BAMBOO_FIX
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    for (int y = centerY - GrowthRadius; y <= centerY + GrowthRadius; ++y) {
        for (int z = centerZ - GrowthRadius; z <= centerZ + GrowthRadius; ++z) {
            for (int x = centerX - GrowthRadius; x <= centerX + GrowthRadius; ++x) {
                Block tip = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, tip) ||
                    (tip != Block::CaveVines && tip != Block::CaveVinesLit)) {
                    continue;
                }
                if (unit(random) >= GrowthChance)
                    continue;
                Block below = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y - 1, z, below) || below != Block::Air)
                    continue;
                int length = 1; // the tip itself, then the body cells above it
                for (int up = y + 1; up <= y + MaxVineLength; ++up) {
                    Block body = Block::Air;
                    if (!world.tryGetBlockAtWorld(x, up, z, body) ||
                        (body != Block::CaveVinesPlant && body != Block::CaveVinesPlantLit)) {
                        break;
                    }
                    ++length;
                }
                if (length >= MaxVineLength)
                    continue;
                world.setBlockAtWorld(x, y, z,
                                      tip == Block::CaveVinesLit ? Block::CaveVinesPlantLit
                                                                 : Block::CaveVinesPlant);
                world.setBlockAtWorld(x, y - 1, z,
                                      unit(random) < BerryChance ? Block::CaveVinesLit
                                                                 : Block::CaveVines);
            }
        }
    }
}

// REDSTONE_PISTON_PLACE

// ----- BAMBOO_FIX: bamboo grows, is planted on soil and likes bone meal ------------------------
namespace {
constexpr int MaxBambooHeight = 16;
bool isBambooStalkBlock(Block block) { // the stalk blocks, not the sapling
    return block >= Block::Bamboo && block <= Block::BambooLargeLeaves;
}
} // namespace

// Grows the stalk whose top block is at (x, topY, z) by one block (up to 16). The new top block
// carries the large leaves, the two below it the small leaves, the rest none, like the generated
// stalks.
bool growBambooStalk(World& world, int x, int topY, int z) {
    Block top = Block::Air;
    if (!world.tryGetBlockAtWorld(x, topY, z, top) || !isBambooStalkBlock(top))
        return false;
    Block above = Block::Air;
    if (!world.tryGetBlockAtWorld(x, topY + 1, z, above) ||
        (above != Block::Air && (!isPlantBlock(above) || isBambooBlock(above)))) {
        return false; // something is in the way
    }
    int height = 0;
    for (int y = topY; height < MaxBambooHeight; --y) {
        Block cell = Block::Air;
        if (!world.tryGetBlockAtWorld(x, y, z, cell) || !isBambooStalkBlock(cell))
            break;
        ++height;
    }
    if (height >= MaxBambooHeight)
        return false;
    if (!world.setBlockAtWorld(x, topY + 1, z, Block::BambooLargeLeaves))
        return false;
    for (int i = 1; i <= 3; ++i) {
        Block cell = Block::Air;
        if (!world.tryGetBlockAtWorld(x, topY + 1 - i, z, cell) || !isBambooStalkBlock(cell))
            break;
        world.setBlockAtWorld(x, topY + 1 - i, z,
                              i <= 2 ? Block::BambooSmallLeaves : Block::Bamboo);
    }
    return true;
}

// Looks at the bamboo around the player: stalks slowly grow taller and saplings become bamboo.
void LushPlantManager::growBamboo(World& world, int centerX, int centerY, int centerZ) {
    std::uniform_real_distribution<float> unit(0.0f, 1.0f);
    for (int y = centerY - GrowthRadius; y <= centerY + GrowthRadius; ++y) {
        for (int z = centerZ - GrowthRadius; z <= centerZ + GrowthRadius; ++z) {
            for (int x = centerX - GrowthRadius; x <= centerX + GrowthRadius; ++x) {
                Block cell = Block::Air;
                if (!world.tryGetBlockAtWorld(x, y, z, cell))
                    continue;
                if (cell == Block::BambooLargeLeaves) {
                    if (unit(random) < BambooGrowthChance)
                        growBambooStalk(world, x, y, z);
                } else if (cell == Block::BambooSapling) {
                    if (unit(random) < BambooGrowthChance * 1.5f) {
                        world.setBlockAtWorld(x, y, z, Block::BambooLargeLeaves);
                    }
                }
            }
        }
    }
}

// WALL_TORCH: after a block is broken, the torches that hung on it drop.
bool breakTargetedBlock(World& world, DroppedItems& droppedItems, BlockBreakParticles& particles,
                        Inventory& inventory, std::size_t toolSlot, const BlockRayHit& hit) {
    if (!breakTargetedBlockOnly(world, droppedItems, particles, inventory, toolSlot, hit))
        return false;
    if (world.isSolidAtBlock(hit.block.x, hit.block.y, hit.block.z))
        return true;
    // where a torch sits, seen from the wall it hangs on
    const struct { int x, z; Block torch; } sides[4] = {{0, 1, Block::WallTorchNorth},
                                                       {-1, 0, Block::WallTorchEast},
                                                       {0, -1, Block::WallTorchSouth},
                                                       {1, 0, Block::WallTorchWest}};
    const struct { int x, z; Block ladder; } ladders[4] = {{0, -1, Block::LadderNorth},
                                                          {1, 0, Block::LadderEast},
                                                          {0, 1, Block::LadderSouth},
                                                          {-1, 0, Block::LadderWest}};
    for (const auto& side : ladders) { // LADDER
        const int x = hit.block.x + side.x;
        const int z = hit.block.z + side.z;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, hit.block.y, z, block) || block != side.ladder)
            continue;
        if (droppedItems.spawn(Block::LadderNorth, {static_cast<float>(x) + 0.5f,
                                                    static_cast<float>(hit.block.y) + 0.5f,
                                                    static_cast<float>(z) + 0.5f}))
            world.setBlockAtWorld(x, hit.block.y, z, Block::Air);
    }
    for (const auto& side : sides) {
        const int x = hit.block.x + side.x;
        const int z = hit.block.z + side.z;
        Block block = Block::Air;
        if (!world.tryGetBlockAtWorld(x, hit.block.y, z, block) || block != side.torch)
            continue;
        if (droppedItems.spawn(Block::Torch, {static_cast<float>(x) + 0.5f,
                                              static_cast<float>(hit.block.y) + 0.5f,
                                              static_cast<float>(z) + 0.5f}))
            world.setBlockAtWorld(x, hit.block.y, z, Block::Air);
    }
    return true;
}
