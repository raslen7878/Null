#include "SoundManager.hpp"

#include <algorithm>
#include <cmath>
#include <cstring>
#include <dlfcn.h>
#include <iostream>
#include <limits>
#include <string>
#include <utility>

namespace {

using FrameCount = long long;
struct DecoderFile;

struct DecoderInfo {
    FrameCount frames;
    int sampleRate;
    int channels;
    int format;
    int sections;
    int seekable;
};

using DecoderOpen = DecoderFile* (*)(const char*, int, DecoderInfo*);
using DecoderReadFrames = FrameCount (*)(DecoderFile*, short*, FrameCount);
using DecoderClose = int (*)(DecoderFile*);

constexpr int DecoderReadMode = 0x10;

const char* categoryName(SoundCategory category) {
    switch (category) {
    case SoundCategory::Grass:
        return "grass";
    case SoundCategory::Stone:
        return "stone";
    case SoundCategory::Sand:
        return "sand";
    case SoundCategory::Wood:
        return "wood";
    case SoundCategory::Snow:
        return "snow";
    case SoundCategory::Deepslate:
        return "deepslate";
    case SoundCategory::Gravel:
        return "gravel";
    case SoundCategory::Glass:
        return "glass";
    case SoundCategory::Coral:
        return "coral";
    case SoundCategory::Dripstone:
        return "dripstone";
    case SoundCategory::Amethyst:
        return "amethyst";
    case SoundCategory::Mud:
        return "mud";
    case SoundCategory::Wool:
        return "wool";
    case SoundCategory::Crop:
        return "crop";
    case SoundCategory::Lantern:
        return "lantern";
    case SoundCategory::Slime:
        return "slime"; // SLIME_FEEL
    case SoundCategory::LeafLitter:
        return "leaf_litter";
    case SoundCategory::SweetBerries:
        return "sweet_berries";
    case SoundCategory::ShelfMushroom:
        return "shelf_mushroom";
    case SoundCategory::Copper:
        return "copper";
    case SoundCategory::Moss:
        return "moss"; // PALE_SOUNDS
    case SoundCategory::CreakingHeart:
        return "creaking_heart";
    case SoundCategory::Bamboo:
        return "bamboo"; // BAMBOO_FIX
    case SoundCategory::Azalea:
        return "azalea"; // BAMBOO_FIX
    case SoundCategory::AzaleaLeaves:
        return "azalea_leaves"; // BAMBOO_FIX
    case SoundCategory::CaveVines:
        return "cave_vines"; // BAMBOO_FIX
    case SoundCategory::RootedDirt:
        return "rooted_dirt"; // BAMBOO_FIX
    case SoundCategory::HangingRoots:
        return "hanging_roots"; // BAMBOO_FIX
    case SoundCategory::SporeBlossom:
        return "spore_blossom"; // BAMBOO_FIX
    case SoundCategory::BigDripleaf:
        return "big_dripleaf"; // BAMBOO_FIX
    case SoundCategory::SmallDripleaf:
        return "small_dripleaf"; // BAMBOO_FIX
    case SoundCategory::Count:
        break;
    }
    return "";
}

const char* eventName(SoundEvent event) {
    switch (event) {
    case SoundEvent::Break:
        return "break";
    case SoundEvent::Step:
        return "step";
    case SoundEvent::Place:
        return "place";
    case SoundEvent::Count:
        break;
    }
    return "";
}

const char* soundFilePrefix(SoundEvent event, SoundCategory category) {
    switch (category) {
    case SoundCategory::Grass:
        return "grass";
    case SoundCategory::Stone:
        return event == SoundEvent::Break || event == SoundEvent::Step ? "stone" : "place";
    case SoundCategory::Sand:
        return event == SoundEvent::Break || event == SoundEvent::Step ? "sand" : "place";
    case SoundCategory::Wood:
        return event == SoundEvent::Break || event == SoundEvent::Step ? "wood" : "place";
    case SoundCategory::Lantern:
        return event == SoundEvent::Place ? "place" : "break";
    case SoundCategory::Snow:
        return event == SoundEvent::Break || event == SoundEvent::Step ? "snow" : "place";
    case SoundCategory::Deepslate:
    case SoundCategory::Gravel:
    case SoundCategory::Coral:
    case SoundCategory::Dripstone:
    case SoundCategory::Amethyst:
    case SoundCategory::Mud:
    case SoundCategory::Crop:
    case SoundCategory::LeafLitter:
    case SoundCategory::SweetBerries:
    case SoundCategory::ShelfMushroom:
    case SoundCategory::Moss: // PALE_SOUNDS
    case SoundCategory::CreakingHeart:
        return eventName(event);
    case SoundCategory::Copper:
        return eventName(event);
    case SoundCategory::Glass:
        return event == SoundEvent::Break ? "glass" : eventName(event);
    case SoundCategory::Wool:
        return "cloth";
    case SoundCategory::Slime: // SLIME_FEEL: the slime mob sounds
        return event == SoundEvent::Step ? "small" : "big";
    case SoundCategory::Bamboo:        // BAMBOO_FIX
    case SoundCategory::Azalea:        // BAMBOO_FIX
    case SoundCategory::AzaleaLeaves:  // BAMBOO_FIX
    case SoundCategory::CaveVines:     // BAMBOO_FIX
    case SoundCategory::RootedDirt:    // BAMBOO_FIX
    case SoundCategory::HangingRoots:  // BAMBOO_FIX
    case SoundCategory::SporeBlossom:  // BAMBOO_FIX
    case SoundCategory::BigDripleaf:   // BAMBOO_FIX
    case SoundCategory::SmallDripleaf: // BAMBOO_FIX
        return eventName(event);
    case SoundCategory::Count:
        break;
    }
    return "";
}

std::filesystem::path sampleDirectory(const std::filesystem::path& audioDirectory, SoundEvent event,
                                      SoundCategory category) {
    // Leaf-litter assets are stored flat as break1.ogg, step1.ogg, etc.
    if (category == SoundCategory::LeafLitter || category == SoundCategory::SweetBerries ||
        category == SoundCategory::ShelfMushroom || category == SoundCategory::Moss ||
        category == SoundCategory::CreakingHeart) { // PALE_SOUNDS
        return audioDirectory / "blocks" / categoryName(category);
    }
    if (category == SoundCategory::Slime)
        return audioDirectory / "entities" / "slime"; // SLIME_FEEL
    return audioDirectory / "blocks" / categoryName(category) / eventName(event);
}

std::vector<std::filesystem::path> numberedSamples(const std::filesystem::path& directory,
                                                   const char* prefix) {
    std::vector<std::filesystem::path> files;
    std::error_code error;
    for (std::filesystem::directory_iterator it(directory, error), end; !error && it != end;
         it.increment(error)) {
        const std::filesystem::path path = it->path();
        const std::string filename = path.filename().string();
        const std::string stem = path.stem().string();
        const std::string prefixString(prefix);
        if (path.extension() != ".ogg" || filename.rfind(prefixString, 0) != 0 ||
            stem.size() == prefixString.size()) {
            continue;
        }
        const bool numbered = std::all_of(
            stem.begin() + static_cast<std::ptrdiff_t>(prefixString.size()), stem.end(),
            [](unsigned char character) { return character >= '0' && character <= '9'; });
        if (numbered)
            files.push_back(path);
    }
    std::sort(files.begin(), files.end());
    return files;
}

// CREAKING_SOUNDS: the .ogg files of `directory` called <prefix>.ogg or <prefix><number>.ogg, in
// number order.
std::vector<std::filesystem::path> filesWithPrefix(const std::filesystem::path& directory,
                                                   const std::string& prefix) {
    std::vector<std::pair<int, std::filesystem::path>> found;
    std::error_code error;
    if (!std::filesystem::is_directory(directory, error))
        return {};
    for (const auto& entry : std::filesystem::directory_iterator(directory, error)) {
        if (!entry.is_regular_file() || entry.path().extension() != ".ogg")
            continue;
        const std::string stem = entry.path().stem().string();
        if (stem.size() < prefix.size() || stem.compare(0, prefix.size(), prefix) != 0)
            continue;
        const std::string tail = stem.substr(prefix.size());
        if (!tail.empty() && tail.find_first_not_of("0123456789") != std::string::npos)
            continue;
        found.emplace_back(tail.empty() ? 0 : std::stoi(tail), entry.path());
    }
    std::sort(found.begin(), found.end());
    std::vector<std::filesystem::path> paths;
    for (auto& item : found)
        paths.push_back(std::move(item.second));
    return paths;
}

int clampSample(int value) {
    return std::clamp(value, static_cast<int>(std::numeric_limits<std::int16_t>::min()),
                      static_cast<int>(std::numeric_limits<std::int16_t>::max()));
}

} // namespace

bool soundCategoryForBlock(Block block, SoundCategory& category) {
    if (block == Block::MagmaBlock) {
        category = SoundCategory::Stone;
        return true;
    }
    if (block >= Block::CrimsonFungus && block <= Block::TwistingVines) {
        category = SoundCategory::Grass;
        return true;
    }
    if (isCocoaBlock(block)) { // COCOA
        category = SoundCategory::Wood;
        return true;
    }
    // BAMBOO_FIX: the lush and bamboo blocks have their own sound categories
    switch (block) {
    case Block::MossBlock:
        category = SoundCategory::Moss;
        return true;
    case Block::MossCarpet:
        category = SoundCategory::Moss;
        return true;
    case Block::Azalea:
        category = SoundCategory::Azalea;
        return true;
    case Block::FloweringAzalea:
        category = SoundCategory::Azalea;
        return true;
    case Block::AzaleaLeaves:
        category = SoundCategory::AzaleaLeaves;
        return true;
    case Block::FloweringAzaleaLeaves:
        category = SoundCategory::AzaleaLeaves;
        return true;
    case Block::CaveVines:
        category = SoundCategory::CaveVines;
        return true;
    case Block::CaveVinesLit:
        category = SoundCategory::CaveVines;
        return true;
    case Block::CaveVinesPlant:
        category = SoundCategory::CaveVines;
        return true;
    case Block::CaveVinesPlantLit:
        category = SoundCategory::CaveVines;
        return true;
    case Block::RootedDirt:
        category = SoundCategory::RootedDirt;
        return true;
    case Block::HangingRoots:
        category = SoundCategory::HangingRoots;
        return true;
    case Block::SporeBlossom:
        category = SoundCategory::SporeBlossom;
        return true;
    case Block::BigDripleaf:
        category = SoundCategory::BigDripleaf;
        return true;
    case Block::BigDripleafStem:
        category = SoundCategory::BigDripleaf;
        return true;
    case Block::BigDripleafTilted:
        category = SoundCategory::BigDripleaf;
        return true;
    case Block::SmallDripleaf:
        category = SoundCategory::SmallDripleaf;
        return true;
    case Block::SmallDripleafTop:
        category = SoundCategory::SmallDripleaf;
        return true;
    case Block::Bamboo:
        category = SoundCategory::Bamboo;
        return true;
    case Block::BambooSmallLeaves:
        category = SoundCategory::Bamboo;
        return true;
    case Block::BambooLargeLeaves:
        category = SoundCategory::Bamboo;
        return true;
    case Block::BambooSapling:
        category = SoundCategory::Bamboo;
        return true;
    default:
        break;
    }
    // BAMBOO_JUNGLE: grass sounds until bamboo sound files exist
    if (block >= Block::Bamboo && block <= Block::BambooSapling) {
        category = SoundCategory::Grass;
        return true;
    }
    if (isTntBlock(block)) {
        category = SoundCategory::Grass;
        return true;
    }
    if (block >= Block::Prismarine && block <= Block::SeaLantern) {
        category = SoundCategory::Stone;
        return true;
    }
    if (block == Block::Lantern) {
        category = SoundCategory::Lantern;
        return true;
    }
    block = unlitFurnaceBlock(block);
    if (block == Block::BlastFurnace || block == Block::Smoker || block == Block::Grindstone ||
        isBellBlock(block) || isAnvilBlock(block) || isCauldron(block) ||
        block == Block::SmoothStone || block == Block::SmoothStoneSlab) {
        category = SoundCategory::Stone;
        return true;
    }
    if (block == Block::FletchingTable || block == Block::Loom || block == Block::Lectern ||
        block == Block::Bookshelf || block == Block::Pumpkin || block == Block::CarvedPumpkin ||
        block == Block::JackOLantern) {
        category = SoundCategory::Wood;
        return true;
    }
    if (block >= Block::WhiteWool && block <= Block::BlackWool) {
        category = SoundCategory::Wool;
        return true;
    }
    if ((isAnySapling(block)) ||
        (block >= Block::BeetrootStage0 && block <= Block::BeetrootStage3)) {
        category = SoundCategory::Grass;
        return true;
    }
    if (isComposterBlock(block)) { // COMPOSTER
        category = SoundCategory::Wood;
        return true;
    }
    // LUSH_CAVES: grass sounds until moss / azalea / dripleaf sound files exist
    switch (block) {
    case Block::MossBlock:
    case Block::MossCarpet:
    case Block::RootedDirt:
    case Block::HangingRoots:
    case Block::Azalea:
    case Block::FloweringAzalea:
    case Block::AzaleaLeaves:
    case Block::FloweringAzaleaLeaves:
    case Block::CaveVines:
    case Block::CaveVinesLit:
    case Block::CaveVinesPlant:
    case Block::CaveVinesPlantLit:
    case Block::SporeBlossom:
    case Block::BigDripleaf:
    case Block::BigDripleafStem:
    case Block::BigDripleafTilted:
    case Block::SmallDripleaf:
    case Block::SmallDripleafTop:
        category = SoundCategory::Grass;
        return true;
    default:
        break;
    }
    block = shapedBaseBlock(block); // SHAPED_BLOCKS: sounds of the material
    if (isFenceBlock(block) || isFenceGateBlock(block) || isSignBlock(block) ||
        isBannerBlock(block)) { // WOOD_FENCES / WOOD_SIGNS
        category = SoundCategory::Wood;
        return true;
    }
    if (isLogBlock(block)) {
        category = SoundCategory::Wood;
        return true;
    }
    if ((isOakDoorBlock(block) && !isMetalDoorBlock(block)) ||
        (isOakTrapdoorBlock(block) && !isMetalTrapdoorBlock(block))) { // METAL_DOORS
        category = SoundCategory::Wood;
        return true;
    }
    if (isCopperBlock(block) || isMetalDoorBlock(block) || isMetalTrapdoorBlock(block)) {
        category = SoundCategory::Copper;
        return true;
    }
    if (block >= Block::WheatStage0 && block <= Block::PotatoStage7) {
        category = SoundCategory::Crop;
        return true;
    }
    switch (block) {
    case Block::Grass:
    case Block::Dirt:
    case Block::DirtPath:
    case Block::Cactus:
    case Block::Leaves:
    case Block::JungleLeaves:
    case Block::AcaciaLeaves:
    case Block::CoarseDirt:
    case Block::Podzol:
    case Block::Mycelium: // MUSHROOM_FIELDS
    case Block::SpruceLeaves:
    case Block::BirchLeaves:
    case Block::CherryLeaves:
    case Block::DarkOakLeaves:
    case Block::MangroveLeaves: // PALE_SOUNDS: were silent
    case Block::PaleOakLeaves:
    case Block::ClosedEyeblossom:
    case Block::OpenEyeblossom:
    case Block::ShortGrass:
    case Block::TallGrass:
    case Block::TallGrassTop:
    case Block::Dandelion:
    case Block::Poppy:
    case Block::Fern:
    case Block::DeadBush:
    case Block::AzureBluet:
    case Block::OxeyeDaisy:
    case Block::Cornflower:
    case Block::BlueOrchid: // BLUE_ORCHID
    case Block::RedTulip:
    case Block::Allium:
    case Block::LargeFern:
    case Block::LargeFernTop:
    case Block::LilyOfTheValley:
    case Block::PinkTulip:
    case Block::OrangeTulip:
    case Block::WhiteTulip:
    case Block::Lilac:
    case Block::LilacTop:
    case Block::Peony:
    case Block::PeonyTop:
    case Block::RoseBush:
    case Block::RoseBushTop:
    case Block::Sunflower:
    case Block::SunflowerTop:
    case Block::LilyPad:
    case Block::Vine:
    case Block::Bush:
        category = SoundCategory::Grass;
        return true;
    case Block::LeafLitter:
        category = SoundCategory::LeafLitter;
        return true;
    case Block::SweetBerryBush0:
    case Block::SweetBerryBush1:
    case Block::SweetBerryBush2:
    case Block::SweetBerryBush3:
        category = SoundCategory::SweetBerries;
        return true;
    case Block::RedMushroom:
    case Block::BrownMushroom:
    case Block::BrownMushroomBlock:
    case Block::RedMushroomBlock:
    case Block::MushroomStem:
    case Block::MushroomBlockInside:
        category = SoundCategory::ShelfMushroom;
        return true;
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
    case Block::Cobblestone:
    case Block::CoalOre:
    case Block::IronOre:
    case Block::CopperOre:
    case Block::GoldOre:
    case Block::DiamondOre:
    case Block::LapisOre:
    case Block::RedstoneOre:
    case Block::Bedrock:
    case Block::Furnace:
    case Block::LitFurnace:
    case Block::MossyCobblestone:
    case Block::Sandstone:
    case Block::ChiseledSandstone:
    case Block::CutSandstone:
    case Block::SmoothSandstone:
    case Block::RedSandstone:
    case Block::ChiseledRedSandstone:
    case Block::CutRedSandstone:
    case Block::BrickBlock:
    case Block::FlowerPot:
    case Block::DiamondBlock:
    case Block::CoalBlock:
    case Block::RedstoneBlock:
    case Block::LapisBlock:
    case Block::IronBlock:
    case Block::RawIronBlock:
    case Block::RawCopperBlock:
    case Block::IronBars:
    case Block::IronChain:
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
        category = SoundCategory::Stone;
        return true;
    case Block::Deepslate:
    case Block::DeepslateCoalOre:
    case Block::DeepslateIronOre:
    case Block::DeepslateDiamondOre:
    case Block::DeepslateCopperOre:
    case Block::DeepslateGoldOre:
    case Block::DeepslateLapisOre:
    case Block::DeepslateRedstoneOre:
    case Block::CobbledDeepslate:
    case Block::ChiseledDeepslate:
    case Block::PolishedDeepslate:
    case Block::DeepslateBricks:
    case Block::CrackedDeepslateBricks:
    case Block::DeepslateTiles:
    case Block::CrackedDeepslateTiles:
        category = SoundCategory::Deepslate;
        return true;
    case Block::Gravel:
        category = SoundCategory::Gravel;
        return true;
    case Block::Glass:
        category = SoundCategory::Glass;
        return true;
    case Block::TubeCoralBlock:
    case Block::BrainCoralBlock:
    case Block::BubbleCoralBlock:
    case Block::FireCoralBlock:
    case Block::HornCoralBlock:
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
    case Block::DeadTubeCoralBlock:
    case Block::DeadBrainCoralBlock:
    case Block::DeadBubbleCoralBlock:
    case Block::DeadFireCoralBlock:
    case Block::DeadHornCoralBlock:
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
    case Block::Seagrass:
    case Block::TallSeagrass:
    case Block::TallSeagrassTop:
    case Block::Kelp:
    case Block::KelpPlant:
    case Block::SeaPickle:
        category = SoundCategory::Coral;
        return true;
    case Block::DripstoneBlock:
    case Block::PointedDripstoneUpTip:
    case Block::PointedDripstoneUpFrustum:
    case Block::PointedDripstoneDownTip:
    case Block::PointedDripstoneDownFrustum:
    case Block::PointedDripstoneUpTipMerge:
    case Block::PointedDripstoneUpMiddle:
    case Block::PointedDripstoneUpBase:
    case Block::PointedDripstoneDownTipMerge:
    case Block::PointedDripstoneDownMiddle:
    case Block::PointedDripstoneDownBase:
        category = SoundCategory::Dripstone;
        return true;
    case Block::AmethystBlock:
    case Block::Prismarine:
    case Block::PrismarineBricks:
    case Block::DarkPrismarine:
    case Block::SeaLantern:
    case Block::BuddingAmethyst:
    case Block::Calcite:
    case Block::SmoothBasalt:
    case Block::SmallAmethystBud:
    case Block::MediumAmethystBud:
    case Block::LargeAmethystBud:
    case Block::AmethystCluster:
        category = SoundCategory::Amethyst;
        return true;
    case Block::Sand:
    case Block::RedSand:
        category = SoundCategory::Sand;
        return true;
    case Block::Clay:
    case Block::MudBlock:
    case Block::Farmland:
    case Block::MoistFarmland:
        category = SoundCategory::Mud;
        return true;
    case Block::CraftingTable:
    case Block::CartographyTable:
    case Block::SmithingTable: // CARTOGRAPHY_TABLE
    case Block::Chest:
    case Block::TrappedChest: // TRAPPED_CHEST
    case Block::TrappedChestOpen:
    case Block::Barrel:
    case Block::BarrelOpen:
    case Block::OakPlanks: // OAK_PLANKS
    case Block::BirchPlanks:
    case Block::DarkOakPlanks:
    case Block::SprucePlanks:   // WOOD_DOORS
    case Block::MangrovePlanks: // WOOD_DOORS
    case Block::CherryPlanks:   // WOOD_DOORS
    case Block::PaleOakPlanks:  // WOOD_DOORS
    case Block::BambooPlanks:   // WOOD_DOORS
    case Block::CrimsonPlanks:  // WOOD_DOORS
    case Block::WarpedPlanks:   // WOOD_DOORS
    case Block::PoplarPlanks:   // WOOD_DOORS
    case Block::BeeNest:
    case Block::BedFootNorth:
    case Block::BedFootEast:
    case Block::BedFootSouth:
    case Block::BedFootWest:
    case Block::BedHeadNorth:
    case Block::BedHeadEast:
    case Block::BedHeadSouth:
    case Block::BedHeadWest:
        category = SoundCategory::Wood;
        return true;
    case Block::Snow:
    case Block::SnowyGrass:
    case Block::SnowLayer:
        category = SoundCategory::Snow;
        return true;
    case Block::Ice:
    case Block::PackedIce:
    case Block::BlueIce:
        category = SoundCategory::Glass;
        return true;
    case Block::PowderSnow:
        category = SoundCategory::Snow;
        return true;
    case Block::LadderNorth: // LADDER
    case Block::LadderEast:
    case Block::LadderSouth:
    case Block::LadderWest:
    case Block::WallTorchNorth: // WALL_TORCH
    case Block::WallTorchEast:
    case Block::WallTorchSouth:
    case Block::WallTorchWest:
    case Block::Torch:
        category = SoundCategory::Wood;
        return true;
    case Block::HayBlock: // HAY_BALE
        category = SoundCategory::Grass;
        return true;
    case Block::SlimeBlock:              // SLIME_LOOT
        category = SoundCategory::Slime; // SLIME_FEEL
        return true;
    case Block::OchreFroglight:
    case Block::PearlescentFroglight:
    case Block::VerdantFroglight:
        category = SoundCategory::Glass;
        return true;
    case Block::PaleMossBlock: // PALE_SOUNDS
    case Block::PaleMossCarpet:
    case Block::PaleHangingMoss:
    case Block::PaleHangingMossTip:
        category = SoundCategory::Moss;
        return true;
    case Block::CreakingHeart: // PALE_SOUNDS
    case Block::CreakingHeartDormant:
    case Block::CreakingHeartAwake:
        category = SoundCategory::CreakingHeart;
        return true;
    case Block::Air:
        return false;
    default:
        break;
    }
    return false;
}

int chooseSoundVariant(std::mt19937& random, int count, int previous) {
    if (count <= 0)
        return -1;
    if (count == 1)
        return 0;
    std::uniform_int_distribution<int> distribution(0, count - 1);
    int selected = distribution(random);
    if (selected == previous) {
        const int offset = 1 + distribution(random) % (count - 1);
        selected = (selected + offset) % count;
    }
    return selected;
}

SoundManager::~SoundManager() {
    shutdown();
}

bool SoundManager::initialize(const std::filesystem::path& audioDirectory, float masterVolume) {
    shutdown();
    setMasterVolume(masterVolume);

    decoderLibrary = dlopen("libsndfile.so.1", RTLD_NOW | RTLD_LOCAL);
    if (decoderLibrary == nullptr) {
        std::cerr << "Warning: libsndfile is unavailable; sound will be disabled\n";
        return false;
    }
    if (!loadSamples(audioDirectory)) {
        shutdown();
        std::cerr << "Warning: no game sound assets could be loaded; continuing silently\n";
        return false;
    }

    if ((SDL_WasInit(SDL_INIT_AUDIO) & SDL_INIT_AUDIO) == 0) {
        if (SDL_InitSubSystem(SDL_INIT_AUDIO) != 0) {
            std::cerr << "Warning: could not initialize SDL audio: " << SDL_GetError()
                      << "; continuing silently\n";
            shutdown();
            return false;
        }
        initializedAudioSubsystem = true;
    }

    SDL_AudioSpec requested{};
    requested.freq = OutputRate;
    requested.format = AUDIO_S16SYS;
    requested.channels = 2;
    requested.samples = 1024;
    requested.callback = &SoundManager::audioCallback;
    requested.userdata = this;
    SDL_AudioSpec obtained{};
    audioDevice = SDL_OpenAudioDevice(nullptr, 0, &requested, &obtained, 0);
    if (audioDevice == 0) {
        std::cerr << "Warning: could not open an audio device: " << SDL_GetError()
                  << "; continuing silently\n";
        shutdown();
        return false;
    }
    SDL_PauseAudioDevice(audioDevice, 0);
    return true;
}

void SoundManager::shutdown() {
    if (audioDevice != 0) {
        SDL_CloseAudioDevice(audioDevice);
        audioDevice = 0;
    }
    if (initializedAudioSubsystem) {
        SDL_QuitSubSystem(SDL_INIT_AUDIO);
        initializedAudioSubsystem = false;
    }
    for (auto& eventSamples : samples) {
        for (SampleSet& sampleSet : eventSamples) {
            sampleSet.variants.clear();
            sampleSet.previousVariant = -1;
        }
    }
    for (SampleSet& sampleSet : mobSamples) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
    }
    dripSamples.variants.clear(); // DRIPSTONE_INTERACTION
    dripSamples.previousVariant = -1;
    rainSamples.variants.clear(); // WEATHER_SOUND
    rainSamples.previousVariant = -1;
    thunderSamples.variants.clear();
    thunderSamples.previousVariant = -1;
    stalactiteLandSamples.variants.clear();
    stalactiteLandSamples.previousVariant = -1;
    sweetBerryPickSamples.variants.clear();
    sweetBerryPickSamples.previousVariant = -1;
    stripSamples.variants.clear();
    stripSamples.previousVariant = -1;
    voices.fill({});
    if (decoderLibrary != nullptr) {
        dlclose(decoderLibrary);
        decoderLibrary = nullptr;
    }
}

void SoundManager::setMasterVolume(float value) {
    volume = std::isfinite(value) ? std::clamp(value, 0.0f, 1.0f) : 0.35f;
}

bool SoundManager::loadSamples(const std::filesystem::path& audioDirectory) {
    bool anyLoaded = false;
    for (int eventIndex = 0; eventIndex < static_cast<int>(SoundEvent::Count); ++eventIndex) {
        const auto event = static_cast<SoundEvent>(eventIndex);
        for (int categoryIndex = 0; categoryIndex < static_cast<int>(SoundCategory::Count);
             ++categoryIndex) {
            const auto category = static_cast<SoundCategory>(categoryIndex);
            anyLoaded =
                loadSampleSet(event, category, sampleDirectory(audioDirectory, event, category),
                              soundFilePrefix(event, category)) ||
                anyLoaded;
        }
    }
    for (const auto& footstep :
         {std::pair{SoundCategory::Grass, "grass"}, std::pair{SoundCategory::Gravel, "gravel"},
          std::pair{SoundCategory::Sand, "sand"}}) {
        SampleSet playerSamples;
        const auto directory = audioDirectory / "player" / "footsteps" / footstep.second;
        const auto files = numberedSamples(directory, footstep.second);
        for (const std::filesystem::path& path : files) {
            Sample sample;
            if (loadOgg(path, sample))
                playerSamples.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
        if (!playerSamples.variants.empty()) {
            samples[static_cast<std::size_t>(SoundEvent::Step)]
                   [static_cast<std::size_t>(footstep.first)] = std::move(playerSamples);
        }
    }
    for (const std::filesystem::path& path :
         numberedSamples(audioDirectory / "blocks" / "stript", "strip")) {
        Sample sample;
        if (loadOgg(path, sample))
            stripSamples.variants.push_back(std::move(sample));
        else
            std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
    }
    anyLoaded = !stripSamples.variants.empty() || anyLoaded;
    // PALE_SOUNDS: the ambient creaking of pale hanging moss
    for (const std::filesystem::path& path :
         numberedSamples(audioDirectory / "blocks" / "pale_hanging_moss", "pale_hanging_moss")) {
        Sample sample;
        if (loadOgg(path, sample))
            paleHangingMossSamples.variants.push_back(std::move(sample));
        else
            std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
    }
    anyLoaded = !paleHangingMossSamples.variants.empty() || anyLoaded;
    if (anyLoaded) {
        for (const std::filesystem::path& path :
             numberedSamples(audioDirectory / "blocks" / "sweet_berries", "pick_from_bush")) {
            Sample sample;
            if (loadOgg(path, sample))
                sweetBerryPickSamples.variants.push_back(std::move(sample));
        }
        loadMobSounds(audioDirectory);
        loadDripstoneSounds(audioDirectory); // DRIPSTONE_INTERACTION
        loadWeatherSounds(audioDirectory);   // WEATHER_SOUND
        loadInteractiveBlockSounds(audioDirectory);
    }
    return anyLoaded;
}

void SoundManager::playSweetBerryPick(float gain) {
    if (audioDevice == 0 || volume <= 0.0f || sweetBerryPickSamples.variants.empty())
        return;
    const int selected =
        chooseSoundVariant(random, static_cast<int>(sweetBerryPickSamples.variants.size()),
                           sweetBerryPickSamples.previousVariant);
    if (selected < 0)
        return;
    sweetBerryPickSamples.previousVariant = selected;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = {&sweetBerryPickSamples.variants[static_cast<std::size_t>(selected)], 0, volume * gain,
              volume * gain};
    SDL_UnlockAudioDevice(audioDevice);
}

bool SoundManager::loadSampleSet(SoundEvent event, SoundCategory category,
                                 const std::filesystem::path& directory, const char* filePrefix) {
    SampleSet& sampleSet =
        samples[static_cast<std::size_t>(event)][static_cast<std::size_t>(category)];
    sampleSet.variants.clear();
    sampleSet.previousVariant = -1;
    std::vector<std::filesystem::path> files = numberedSamples(directory, filePrefix);
    if (files.empty() &&
        (category == SoundCategory::Moss || category == SoundCategory::CreakingHeart)) {
        // CREAKING_SOUNDS: the layout of mcassets.py:
        // blocks/<name>/<name>_<event>/<name>_<event><number>.ogg
        const std::string stem = std::string(categoryName(category)) + "_" + eventName(event);
        files = filesWithPrefix(directory / stem, stem);
    }
    for (const std::filesystem::path& path : files) {
        Sample sample;
        if (loadOgg(path, sample))
            sampleSet.variants.push_back(std::move(sample));
        else
            std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
    }
    return !sampleSet.variants.empty();
}

bool SoundManager::loadOgg(const std::filesystem::path& path, Sample& sample) {
    void* openSymbol = dlsym(decoderLibrary, "sf_open");
    void* readSymbol = dlsym(decoderLibrary, "sf_readf_short");
    void* closeSymbol = dlsym(decoderLibrary, "sf_close");
    DecoderOpen open = nullptr;
    DecoderReadFrames readFrames = nullptr;
    DecoderClose close = nullptr;
    static_assert(sizeof(open) == sizeof(openSymbol));
    std::memcpy(&open, &openSymbol, sizeof(open));
    std::memcpy(&readFrames, &readSymbol, sizeof(readFrames));
    std::memcpy(&close, &closeSymbol, sizeof(close));
    if (open == nullptr || readFrames == nullptr || close == nullptr) {
        std::cerr << "Warning: libsndfile is missing required decoder functions\n";
        return false;
    }

    DecoderInfo info{};
    DecoderFile* file = open(path.c_str(), DecoderReadMode, &info);
    if (file == nullptr)
        return false;
    if (info.frames <= 0 || info.sampleRate <= 0 || info.channels <= 0 ||
        info.channels > MaximumChannels ||
        static_cast<unsigned long long>(info.frames) >
            std::numeric_limits<std::size_t>::max() / static_cast<std::size_t>(info.channels)) {
        close(file);
        return false;
    }

    const std::size_t frameCount = static_cast<std::size_t>(info.frames);
    std::vector<std::int16_t> decoded(frameCount * static_cast<std::size_t>(info.channels));
    const FrameCount framesRead = readFrames(file, decoded.data(), info.frames);
    close(file);
    if (framesRead <= 0)
        return false;
    decoded.resize(static_cast<std::size_t>(framesRead) * static_cast<std::size_t>(info.channels));

    const double resampleRatio = static_cast<double>(OutputRate) / info.sampleRate;
    const std::size_t outputFrames =
        std::max<std::size_t>(1, static_cast<std::size_t>(std::ceil(framesRead * resampleRatio)));
    if (outputFrames > std::numeric_limits<std::size_t>::max() / 2)
        return false;
    sample.stereoPcm.resize(outputFrames * 2);
    for (std::size_t frame = 0; frame < outputFrames; ++frame) {
        const std::size_t sourceFrame = std::min(static_cast<std::size_t>(framesRead - 1),
                                                 static_cast<std::size_t>(frame / resampleRatio));
        const std::size_t sourceOffset = sourceFrame * static_cast<std::size_t>(info.channels);
        int left = decoded[sourceOffset];
        int right = info.channels > 1 ? decoded[sourceOffset + 1] : left;
        if (info.channels > 2) {
            int sum = 0;
            for (int channel = 0; channel < info.channels; ++channel) {
                sum += decoded[sourceOffset + static_cast<std::size_t>(channel)];
            }
            left = right = sum / info.channels;
        }
        sample.stereoPcm[frame * 2] = static_cast<std::int16_t>(left);
        sample.stereoPcm[frame * 2 + 1] = static_cast<std::int16_t>(right);
    }
    return true;
}

void SoundManager::playBreak(Block block) {
    play(SoundEvent::Break, block, 0.75f);
}

void SoundManager::playFootstep(Block block) {
    play(SoundEvent::Step, block, 0.35f);
}

void SoundManager::playPlace(Block block) {
    play(SoundEvent::Place, block, 0.7f);
}

void SoundManager::playStrip() {
    playSampleSet(stripSamples, 0.8f);
}

void SoundManager::loadInteractiveBlockSounds(const std::filesystem::path& audioDirectory) {
    const auto load = [this, &audioDirectory](SampleSet& sampleSet, const char* group,
                                              const char* action) {
        const std::filesystem::path directory = audioDirectory / "blocks" / group / action;
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        for (const std::filesystem::path& path : numberedSamples(directory, action)) {
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
    };
    load(doorOpenSamples, "wooden_door", "open");
    load(doorCloseSamples, "wooden_door", "close");
    load(trapdoorOpenSamples, "wooden_trapdoor", "open");
    load(trapdoorCloseSamples, "wooden_trapdoor", "close");
    // WOOD_FENCE_ITEMS: the gate files lie straight in the folder: blocks/fence_gate/open1.ogg ...
    // Cherry wood has its own: blocks/cherrywood_fence_gate/toggle1.ogg ...
    const auto loadFlat = [this, &audioDirectory](SampleSet& sampleSet, const char* group,
                                                  const char* prefix) {
        const std::filesystem::path directory = audioDirectory / "blocks" / group;
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        for (const std::filesystem::path& path : numberedSamples(directory, prefix)) {
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
    };
    loadFlat(fenceGateOpenSamples, "fence_gate", "open");
    loadFlat(fenceGateCloseSamples, "fence_gate", "close");
    loadFlat(cherryGateSamples, "cherrywood_fence_gate", "toggle");
    const auto loadBarrel = [this, &audioDirectory](SampleSet& sampleSet, const char* action,
                                                    const char* filenamePrefix) {
        const std::filesystem::path directory = audioDirectory / "blocks" / "barrel" / action;
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        std::vector<std::filesystem::path> paths;
        if (filenamePrefix != nullptr) {
            paths = numberedSamples(directory, filenamePrefix);
        } else {
            paths.push_back(directory / "close.ogg");
        }
        for (const std::filesystem::path& path : paths) {
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
    };
    loadBarrel(barrelOpenSamples, "open", "open");
    loadBarrel(barrelCloseSamples, "close", nullptr);
    const auto loadFlatGroup = [this, &audioDirectory](SampleSet& set, const char* group,
                                                       const char* prefix) {
        set.variants.clear();
        set.previousVariant = -1;
        for (const std::filesystem::path& path :
             numberedSamples(audioDirectory / "blocks" / group, prefix)) {
            Sample sample;
            if (loadOgg(path, sample))
                set.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
    };
    loadFlatGroup(composterEmptySamples, "composter", "empty");
    loadFlatGroup(composterFillSamples, "composter", "fill");
    loadFlatGroup(composterFillSuccessSamples, "composter", "fill_success");
    loadFlatGroup(composterReadySamples, "composter", "ready");
    { // REDSTONE_PISTON_SOUND
        const std::filesystem::path pistonDirectory = audioDirectory / "blocks" / "piston";
        Sample pistonOut;
        if (loadOgg(pistonDirectory / "out.ogg", pistonOut))
            pistonOutSamples.variants.push_back(std::move(pistonOut));
        Sample pistonIn;
        if (loadOgg(pistonDirectory / "in.ogg", pistonIn))
            pistonInSamples.variants.push_back(std::move(pistonIn));
    }
    loadFlatGroup(grindstoneUseSamples, "grindstone", "grindstone");
    { // ANVIL
        Sample use;
        if (loadOgg(audioDirectory / "random" / "anvil_use.ogg", use))
            anvilUseSamples.variants.push_back(std::move(use));
        Sample broken;
        if (loadOgg(audioDirectory / "random" / "anvil_break.ogg", broken))
            anvilBreakSamples.variants.push_back(std::move(broken));
        Sample land;
        if (loadOgg(audioDirectory / "random" / "anvil_land.ogg", land))
            anvilLandSamples.variants.push_back(std::move(land));
    }
    loadFlatGroup(bellUseSamples, "bell/bell_use", "bell_use"); // BELL
    { // RAID: every horn in audio/event/raid, whatever its name
        raidHornSamples.variants.clear();
        std::error_code missing;
        for (const auto& entry :
             std::filesystem::directory_iterator(audioDirectory / "event" / "raid", missing)) {
            Sample horn;
            if (entry.path().extension() == ".ogg" && loadOgg(entry.path(), horn))
                raidHornSamples.variants.push_back(std::move(horn));
        }
    }
    loadFlatGroup(blastFurnaceSamples, "blastfurnace", "blastfurnace");
    loadFlatGroup(smokerSamples, "smoker/smoker", "smoker");
    loadFlatGroup(pumpkinCarveSamples, "pumpkin/carve", "carve");
    loadFlatGroup(enchantmentTableSamples, "enchantment_table", "enchant"); // ENCHANT_SOUND
    // NOTE_SOUND: assets/audio/blocks/note/<instrument>.ogg
    {
        static const char* const noteNames[16] = {
            "harp",       "bd",     "snare",    "hat",      "bass",           "flute",
            "bell",       "guitar", "icechime", "xylobone", "iron_xylophone", "cow_bell",
            "didgeridoo", "bit",    "banjo",    "pling"};
        for (int i = 0; i < 16; ++i) {
            noteSamples[static_cast<std::size_t>(i)].variants.clear();
            const std::filesystem::path path =
                audioDirectory / "blocks" / "note" / (std::string(noteNames[i]) + ".ogg");
            Sample sample;
            if (std::filesystem::exists(path) && loadOgg(path, sample))
                noteSamples[static_cast<std::size_t>(i)].variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load note sound '" << path.string() << "'\n";
        }
    }
}

void SoundManager::playSampleSet(SampleSet& sampleSet, float gain) {
    if (audioDevice == 0 || volume <= 0.0f || sampleSet.variants.empty())
        return;
    const int selected = chooseSoundVariant(random, static_cast<int>(sampleSet.variants.size()),
                                            sampleSet.previousVariant);
    if (selected < 0)
        return;
    sampleSet.previousVariant = selected;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = {&sampleSet.variants[static_cast<std::size_t>(selected)], 0, volume * gain,
              volume * gain};
    SDL_UnlockAudioDevice(audioDevice);
}

// NOTE_SOUND
void SoundManager::playNote(int instrument, int note, float gain) {
    if (audioDevice == 0 || volume <= 0.0f)
        return;
    if (instrument < 0 || instrument > 15)
        instrument = 0;
    note = std::max(0, std::min(24, note));
    SampleSet& set = noteSamples[static_cast<std::size_t>(instrument)];
    if (set.variants.empty())
        return;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = Voice{};
    voice->sample = &set.variants[0];
    voice->gainLeft = volume * gain;
    voice->gainRight = volume * gain;
    voice->rate = std::pow(2.0f, static_cast<float>(note - 12) / 12.0f);
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundManager::playDoor(bool open) {
    playSampleSet(open ? doorOpenSamples : doorCloseSamples, 0.8f);
}

void SoundManager::playTrapdoor(bool open) {
    playSampleSet(open ? trapdoorOpenSamples : trapdoorCloseSamples, 0.8f);
}

void SoundManager::playBarrel(bool open) {
    playSampleSet(open ? barrelOpenSamples : barrelCloseSamples, 0.75f);
}

void SoundManager::playComposter(const char* action) {
    if (action == nullptr)
        return;
    SampleSet* set = std::strcmp(action, "empty") == 0          ? &composterEmptySamples
                     : std::strcmp(action, "fill_success") == 0 ? &composterFillSuccessSamples
                     : std::strcmp(action, "ready") == 0        ? &composterReadySamples
                                                                : &composterFillSamples;
    playSampleSet(*set, 0.65f);
}

void SoundManager::playGrindstoneUse() {
    playSampleSet(grindstoneUseSamples, 0.8f);
}
void SoundManager::playAnvil(bool broke) {
    playSampleSet(broke ? anvilBreakSamples : anvilUseSamples, 0.8f);
}
void SoundManager::playAnvilLand() {
    playSampleSet(anvilLandSamples, 0.9f);
}

void SoundManager::playRaidHorn() {
    playSampleSet(raidHornSamples, 1.0f);
}

void SoundManager::playBellRing() {
    playSampleSet(bellUseSamples, 1.0f);
}
void SoundManager::playBlastFurnaceActive() {
    playSampleSet(blastFurnaceSamples, 0.55f);
}
void SoundManager::playSmokerActive() {
    playSampleSet(smokerSamples, 0.55f);
}
void SoundManager::playPumpkinCarve() {
    playSampleSet(pumpkinCarveSamples, 0.8f);
}

// ENCHANT_SOUND: like the game, one of the three files with a random pitch of 0.9 .. 1.0
// (the playback speed changes with the pitch, as for the note blocks).
void SoundManager::playEnchantmentTableUse(float gain) {
    if (audioDevice == 0 || volume <= 0.0f || gain <= 0.0f ||
        enchantmentTableSamples.variants.empty())
        return;
    const int selected =
        chooseSoundVariant(random, static_cast<int>(enchantmentTableSamples.variants.size()),
                           enchantmentTableSamples.previousVariant);
    if (selected < 0)
        return;
    enchantmentTableSamples.previousVariant = selected;
    const float pitch = 0.9f + std::uniform_real_distribution<float>(0.0f, 0.1f)(random);
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = Voice{};
    voice->sample = &enchantmentTableSamples.variants[static_cast<std::size_t>(selected)];
    voice->gainLeft = volume * gain;
    voice->gainRight = volume * gain;
    voice->rate = pitch;
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundManager::playPiston(bool extend, float gain) { // REDSTONE_PISTON_SOUND
    SampleSet& set = extend ? pistonOutSamples : pistonInSamples;
    if (set.variants.empty() || gain <= 0.0f)
        return;
    playSampleSet(set, 0.8f * gain);
}

// WOOD_FENCE_ITEMS: without the gate files it falls back to the door sounds.
void SoundManager::playFenceGate(bool open, int woodType) {
    constexpr int cherryWood = 7; // same numbering as the doors
    SampleSet* set = woodType == cherryWood && !cherryGateSamples.variants.empty()
                         ? &cherryGateSamples
                         : (open ? &fenceGateOpenSamples : &fenceGateCloseSamples);
    if (set->variants.empty())
        set = open ? &doorOpenSamples : &doorCloseSamples;
    playSampleSet(*set, 0.8f);
}

void SoundManager::play(SoundEvent event, Block block, float eventGain) {
    if (audioDevice == 0 || volume <= 0.0f)
        return;
    SoundCategory category{};
    if (!soundCategoryForBlock(block, category))
        return;
    SampleSet& sampleSet =
        samples[static_cast<std::size_t>(event)][static_cast<std::size_t>(category)];
    if (sampleSet.variants.empty() && category == SoundCategory::Copper &&
        event == SoundEvent::Place) {
        category = SoundCategory::Stone;
    }
    // PALE_SOUNDS: without the moss / creaking heart files: grass / wood sounds
    if (sampleSet.variants.empty() && category == SoundCategory::Moss) {
        category = SoundCategory::Grass;
    } else if (sampleSet.variants.empty() && category == SoundCategory::CreakingHeart) {
        category = SoundCategory::Wood;
    }
    // BAMBOO_FIX: a category without sound files uses the grass sounds
    if (category >= SoundCategory::Bamboo &&
        samples[static_cast<std::size_t>(event)][static_cast<std::size_t>(category)]
            .variants.empty()) {
        category = SoundCategory::Grass;
    }
    SampleSet& selectedSamples =
        samples[static_cast<std::size_t>(event)][static_cast<std::size_t>(category)];
    if (selectedSamples.variants.empty())
        return;

    const int selected = chooseSoundVariant(
        random, static_cast<int>(selectedSamples.variants.size()), selectedSamples.previousVariant);
    if (selected < 0)
        return;
    selectedSamples.previousVariant = selected;
    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = {&selectedSamples.variants[static_cast<std::size_t>(selected)], 0, volume * eventGain,
              volume * eventGain};
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundManager::audioCallback(void* userData, Uint8* stream, int length) {
    static_cast<SoundManager*>(userData)->mixAudio(stream, length);
}

void SoundManager::mixAudio(Uint8* stream, int length) {
    std::memset(stream, 0, static_cast<std::size_t>(length));
    auto* output = reinterpret_cast<std::int16_t*>(stream);
    const std::size_t outputSamples = static_cast<std::size_t>(length) / sizeof(*output);
    for (Voice& voice : voices) {
        if (voice.sample == nullptr)
            continue;
        const std::size_t sampleCount = voice.sample->stereoPcm.size();
        // NOTE_SOUND: a pitched voice (note block) is resampled with linear interpolation
        if (voice.rate != 1.0f) {
            const std::size_t frames = sampleCount / 2;
            std::size_t pos = 0;
            while (pos + 1 < outputSamples) {
                const std::size_t i0 = static_cast<std::size_t>(voice.position);
                if (i0 >= frames)
                    break;
                const std::size_t i1 = std::min(i0 + 1, frames - 1);
                const float t = static_cast<float>(voice.position - static_cast<double>(i0));
                const float left = voice.sample->stereoPcm[i0 * 2] * (1.0f - t) +
                                   voice.sample->stereoPcm[i1 * 2] * t;
                const float right = voice.sample->stereoPcm[i0 * 2 + 1] * (1.0f - t) +
                                    voice.sample->stereoPcm[i1 * 2 + 1] * t;
                output[pos] = static_cast<std::int16_t>(clampSample(
                    static_cast<int>(output[pos]) + static_cast<int>(left * voice.gainLeft)));
                output[pos + 1] = static_cast<std::int16_t>(clampSample(
                    static_cast<int>(output[pos + 1]) + static_cast<int>(right * voice.gainRight)));
                pos += 2;
                voice.position += voice.rate;
            }
            voice.frame = static_cast<std::size_t>(voice.position);
            if (voice.position >= static_cast<double>(frames))
                voice = {};
            continue;
        }
        std::size_t outputIndex = 0;
        while (outputIndex < outputSamples && voice.frame * 2 < sampleCount) {
            const int mixed =
                static_cast<int>(output[outputIndex]) +
                static_cast<int>(voice.sample->stereoPcm[voice.frame * 2] * voice.gainLeft);
            output[outputIndex] = static_cast<std::int16_t>(clampSample(mixed));
            ++outputIndex;
            if (outputIndex < outputSamples && voice.frame * 2 + 1 < sampleCount) {
                const int mixedRight =
                    static_cast<int>(output[outputIndex]) +
                    static_cast<int>(voice.sample->stereoPcm[voice.frame * 2 + 1] *
                                     voice.gainRight);
                output[outputIndex] = static_cast<std::int16_t>(clampSample(mixedRight));
                ++outputIndex;
            }
            ++voice.frame;
        }
        if (voice.frame * 2 >= sampleCount)
            voice = {};
    }
}

namespace {

constexpr float MobSoundRange = 24.0f; // blocks; silent beyond this

std::vector<std::string> numberedNames(const char* prefix, int count) {
    std::vector<std::string> names;
    for (int index = 1; index <= count; ++index) {
        names.push_back(std::string(prefix) + std::to_string(index) + ".ogg");
    }
    return names;
}

float mobBaseGain(MobSound sound) {
    switch (sound) {
    case MobSound::ZombieSay:
        return 0.9f;
    case MobSound::ZombieHurt:
        return 1.0f;
    case MobSound::ZombieDeath:
        return 1.0f;
    case MobSound::ZombieStep:
        return 0.4f;
    case MobSound::SheepSay:
        return 0.9f;
    case MobSound::SheepHurt:
        return 1.0f;
    case MobSound::SheepDeath:
        return 1.0f;
    case MobSound::SheepStep:
        return 0.4f;
    case MobSound::CowSay:
        return 0.9f;
    case MobSound::CowHurt:
        return 1.0f;
    case MobSound::CowDeath:
        return 1.0f;
    case MobSound::CowStep:
        return 0.4f;
    case MobSound::PlayerHit:
        return 0.8f;
    case MobSound::PlayerHurt:
        return 1.0f;
    case MobSound::PlayerEat:
        return 0.8f;
    case MobSound::PlayerLandSmall:
        return 0.7f;
    case MobSound::PlayerLandBig:
        return 1.0f;
    case MobSound::CamelSay:
        return 0.9f;
    case MobSound::CamelHurt:
        return 1.0f;
    case MobSound::CamelDeath:
        return 1.0f;
    case MobSound::CamelStep:
        return 0.45f;
    case MobSound::CamelSit:
    case MobSound::CamelStand:
        return 0.8f;
    case MobSound::SpiderSay:
        return 0.8f;
    case MobSound::SpiderHurt:
        return 1.0f;
    case MobSound::SpiderDeath:
        return 1.0f;
    case MobSound::SpiderStep:
        return 0.35f;
    case MobSound::CreeperHurt:
        return 1.0f;
    case MobSound::CreeperDeath:
        return 1.0f;
    case MobSound::CreeperFuse:
        return 1.0f;
    case MobSound::CreeperExplode:
        return 1.0f;
    case MobSound::TntPrimed:
        return 0.9f;
    case MobSound::TntExplode:
        return 1.0f;
    case MobSound::CreakingSay:
        return 0.8f; // CREAKING_SOUNDS
    case MobSound::CreakingStep:
        return 0.7f;
    case MobSound::CreakingAttack:
        return 1.0f;
    case MobSound::CreakingFreeze:
        return 0.9f;
    case MobSound::CreakingUnfreeze:
        return 0.9f;
    case MobSound::CreakingSway:
        return 0.7f;
    case MobSound::CreakingTwitch:
        return 0.9f;
    case MobSound::CreakingDeath:
        return 1.0f;
    case MobSound::CreakingSpawn:
        return 1.0f;
    case MobSound::CreakingActivate:
        return 1.0f;
    case MobSound::CreakingDeactivate:
        return 0.9f;
    case MobSound::PigSay:
        return 0.9f;
    case MobSound::PigHurt:
        return 1.0f;
    case MobSound::PigDeath:
        return 1.0f;
    case MobSound::PigStep:
        return 0.4f;
    case MobSound::FishHurt:
        return 0.8f;
    case MobSound::FishDeath:
        return 0.8f;
    case MobSound::FishSwim:
        return 0.45f;
    case MobSound::FishFlop:
        return 0.75f;
    case MobSound::FireCrackle:
        return 0.7f;
    case MobSound::FireIgnite:
        return 0.8f;
    case MobSound::BubbleBurst:
        return 0.6f;
    case MobSound::WaterAmbient:
        return 0.5f;
    case MobSound::LlamaSay:
        return 0.8f;
    case MobSound::LlamaHurt:
        return 1.0f;
    case MobSound::LlamaAngry:
        return 0.9f;
    case MobSound::LlamaDeath:
        return 1.0f;
    case MobSound::LlamaStep:
        return 0.5f;
    case MobSound::LlamaEat:
        return 0.6f;
    case MobSound::LlamaSpit:
        return 0.8f;
    case MobSound::DonkeySay:
        return 0.8f;
    case MobSound::DonkeyHurt:
        return 1.0f;
    case MobSound::DonkeyDeath:
        return 1.0f;
    case MobSound::DonkeyAngry:
        return 0.9f;
    case MobSound::HorseSay:
        return 0.8f;
    case MobSound::HorseHurt:
        return 1.0f;
    case MobSound::HorseDeath:
        return 1.0f;
    case MobSound::HorseStep:
        return 0.5f;
    case MobSound::HorseGallop:
        return 0.7f;
    case MobSound::HorseEat:
        return 0.6f;
    case MobSound::HorseAngry:
        return 0.9f;
    case MobSound::ArmadilloSay:
        return 0.8f;
    case MobSound::ArmadilloHurt:
        return 1.0f;
    case MobSound::ArmadilloHurtReduced:
        return 0.9f;
    case MobSound::ArmadilloDeath:
        return 1.0f;
    case MobSound::ArmadilloStep:
        return 0.35f;
    case MobSound::ArmadilloRoll:
    case MobSound::ArmadilloUnrollStart:
    case MobSound::ArmadilloUnrollFinish:
        return 0.8f;
    case MobSound::ArmadilloPeek:
        return 0.7f;
    case MobSound::ArmadilloLand:
        return 0.6f;
    case MobSound::ArmadilloBrush:
        return 0.8f;
    case MobSound::ArmadilloScuteDrop:
        return 0.8f;
    case MobSound::RabbitSay:
        return 0.65f;
    case MobSound::RabbitHurt:
        return 0.75f;
    case MobSound::RabbitDeath:
        return 0.75f;
    case MobSound::RabbitStep:
        return 0.25f;
    case MobSound::NautilusAmbient:
        return 0.7f;
    case MobSound::NautilusAmbientLand:
        return 0.7f;
    case MobSound::NautilusSwim:
        return 0.6f;
    case MobSound::NautilusDash:
        return 0.9f;
    case MobSound::NautilusDashLand:
        return 0.9f;
    case MobSound::NautilusDashReady:
        return 0.8f;
    case MobSound::NautilusDashReadyLand:
        return 0.8f;
    case MobSound::NautilusHurt:
        return 1.0f;
    case MobSound::NautilusHurtLand:
        return 1.0f;
    case MobSound::NautilusDeath:
        return 1.0f;
    case MobSound::NautilusDeathLand:
        return 1.0f;
    case MobSound::NautilusEat:
        return 0.8f;
    case MobSound::GoatSay:
        return 0.8f;
    case MobSound::GoatHurt:
        return 1.0f;
    case MobSound::GoatDeath:
        return 1.0f;
    case MobSound::GoatStep:
        return 0.4f;
    case MobSound::GoatJump:
        return 0.6f;
    case MobSound::GoatPreRam:
        return 0.9f;
    case MobSound::GoatImpact:
        return 1.0f;
    case MobSound::GoatScream:
        return 0.9f;
    case MobSound::GoatScreamHurt:
        return 1.0f;
    case MobSound::GoatScreamDeath:
        return 1.0f;
    case MobSound::GoatScreamPreRam:
        return 0.9f;
    case MobSound::FoxSay:
        return 0.8f;
    case MobSound::FoxHurt:
        return 1.0f;
    case MobSound::FoxDeath:
        return 1.0f;
    case MobSound::FoxBite:
        return 0.9f;
    case MobSound::FoxSleep:
        return 0.5f;
    case MobSound::ChickenSay:
        return 0.8f;
    case MobSound::ChickenHurt:
        return 0.9f;
    case MobSound::ChickenDeath:
        return 0.9f;
    case MobSound::ChickenStep:
        return 0.3f;
    case MobSound::ChickenBabySay:
        return 0.7f;
    case MobSound::ChickenBabyHurt:
        return 0.8f;
    case MobSound::ChickenBabyDeath:
        return 0.8f;
    case MobSound::ChickenBabyStep:
        return 0.25f;
    case MobSound::ChickenPlop:
        return 0.7f;
    case MobSound::BatIdle: // BAT
        return 0.25f;
    case MobSound::BatTakeoff:
        return 0.3f;
    case MobSound::BatHurt:
    case MobSound::BatDeath:
        return 0.5f;
    case MobSound::SquidHurt:
        return 0.6f;
    case MobSound::SquidDeath:
        return 0.55f;
    case MobSound::SquidSwim:
        return 0.25f;
    case MobSound::PlayerAttackStrong:
        return 0.8f;
    case MobSound::PlayerAttackCritical:
        return 0.9f;
    case MobSound::PlayerAttackSweep:
        return 0.8f;
    case MobSound::PlayerAttackKnockback:
        return 0.75f;
    case MobSound::PlayerEquipGeneric:
    case MobSound::PlayerEquipIron:
    case MobSound::PlayerEquipDiamond:
    case MobSound::PlayerEquipNetherite:
        return 0.8f;
    case MobSound::PlayerDrink:
        return 0.75f;
    case MobSound::ChestOpen:
        return 0.75f;
    case MobSound::ChestClose:
        return 0.75f;
    case MobSound::ItemPickup:
        return 0.6f;
    case MobSound::ExperiencePickup:
        return 0.65f;
    case MobSound::ShieldBlock:
        return 0.8f;
    case MobSound::WaterBucketFill:
    case MobSound::WaterBucketEmpty:
        return 0.8f;
    case MobSound::WolfSay:
        return 0.75f;
    case MobSound::WolfHurt:
        return 0.9f;
    case MobSound::WolfDeath:
        return 0.9f;
    case MobSound::WolfStep:
        return 0.3f;
    case MobSound::WolfShake:
        return 0.7f; // WOLF_SHAKE_SOUND
    case MobSound::WolfGrowl:
        return 0.8f; // WOLF_VOICES
    case MobSound::WolfPant:
        return 0.5f;
    case MobSound::WolfWhine:
        return 0.7f;
    case MobSound::BeeLoop:
        return 0.35f;
    case MobSound::BeeAngry:
        return 0.55f;
    case MobSound::BeeHurt:
        return 0.8f;
    case MobSound::BeeDeath:
        return 0.8f;
    case MobSound::BeeSting:
        return 0.65f;
    case MobSound::PolarBearSay:
        return 0.8f; // POLAR_BEAR
    case MobSound::PolarBearBabySay:
        return 0.7f;
    case MobSound::PolarBearHurt:
        return 1.0f;
    case MobSound::PolarBearDeath:
        return 1.0f;
    case MobSound::PolarBearStep:
        return 0.45f;
    case MobSound::PolarBearWarning:
        return 1.0f;
    case MobSound::ParrotSay:
        return 0.8f; // PARROT_V1
    case MobSound::ParrotHurt:
        return 1.0f; // PARROT_V1
    case MobSound::ParrotDeath:
        return 1.0f; // PARROT_V1
    case MobSound::ParrotStep:
        return 0.35f; // PARROT_V1
    case MobSound::ParrotFly:
        return 0.4f; // PARROT_V1
    case MobSound::ParrotEat:
        return 0.7f; // PARROT_V1
    case MobSound::ParrotImitateCreaking:
        return 0.9f; // PARROT_V1
    case MobSound::OcelotSay:
        return 0.8f; // OCELOT_SOUNDS
    case MobSound::OcelotHurt:
        return 1.0f; // OCELOT_SOUNDS
    case MobSound::OcelotDeath:
        return 1.0f; // OCELOT_SOUNDS
    case MobSound::OcelotHiss:
        return 0.8f; // OCELOT_SOUNDS
    case MobSound::PandaSay:
        return 0.8f; // PANDA_V2
    case MobSound::PandaWorriedSay:
        return 0.8f; // PANDA_V2
    case MobSound::PandaAggressiveSay:
        return 0.9f; // PANDA_V2
    case MobSound::PandaNoseBreath:
        return 0.35f; // PANDA_V2
    case MobSound::PandaPant:
        return 0.5f; // PANDA_V2
    case MobSound::PandaHurt:
        return 1.0f; // PANDA_V2
    case MobSound::PandaDeath:
        return 1.0f; // PANDA_V2
    case MobSound::PandaStep:
        return 0.4f; // PANDA_V2
    case MobSound::PandaEat:
        return 0.6f; // PANDA_V2
    case MobSound::PandaBite:
        return 1.0f; // PANDA_V2
    case MobSound::PandaPreSneeze:
        return 0.8f; // PANDA_V2
    case MobSound::PandaSneeze:
        return 0.9f; // PANDA_V2
    case MobSound::PandaCantBreed:
        return 0.8f; // PANDA_V2
    case MobSound::SlimeBig:
        return 0.8f; // SLIME_FROG
    case MobSound::SlimeSmall:
        return 0.8f;
    case MobSound::SlimeAttack:
        return 0.9f;
    case MobSound::FrogSay:
        return 0.8f;
    case MobSound::FrogHurt:
        return 0.9f;
    case MobSound::FrogDeath:
        return 0.9f;
    case MobSound::FrogStep:
        return 0.5f;
    case MobSound::FrogJump:
        return 0.7f;
    case MobSound::FrogEat:
        return 0.9f;
    case MobSound::FrogTongue:
        return 0.8f;
    case MobSound::SkeletonSay:
        return 0.9f; // SKELETON
    case MobSound::SkeletonHurt:
        return 1.0f;
    case MobSound::SkeletonDeath:
        return 1.0f;
    case MobSound::SkeletonStep:
        return 0.4f;
    case MobSound::BowShoot:
        return 0.9f;
    case MobSound::AxolotlIdle:
        return 0.7f; // AXOLOTL
    case MobSound::AxolotlIdleAir:
        return 0.7f;
    case MobSound::AxolotlHurt:
        return 0.9f;
    case MobSound::AxolotlDeath:
        return 0.9f;
    case MobSound::AxolotlAttack:
        return 0.8f;
    case MobSound::AxolotlBucketFill:
        return 0.9f; // AXOLOTL_BUCKET
    case MobSound::BowHit:
        return 0.8f;
    case MobSound::TurtleIdle:
        return 0.7f; // TURTLE
    case MobSound::TurtleHurt:
        return 0.9f;
    case MobSound::TurtleDeath:
        return 0.9f;
    case MobSound::TurtleLayEgg:
        return 0.8f; // TURTLE_EGGS
    case MobSound::TurtleEggCrack:
        return 0.8f;
    case MobSound::TurtleEggBreak:
        return 0.9f;
    case MobSound::TurtleEggHatch:
        return 0.9f;
    case MobSound::TurtleWalk:
        return 0.5f;
    case MobSound::TurtleSwim:
        return 0.4f;
    case MobSound::TurtleBabyHurt:
        return 0.9f;
    case MobSound::TurtleBabyDeath:
        return 0.9f;
    case MobSound::TurtleBabyWalk:
        return 0.4f;
    case MobSound::DolphinIdle:
        return 0.7f; // DOLPHIN
    case MobSound::DolphinIdleWater:
        return 0.7f;
    case MobSound::DolphinHurt:
        return 0.9f;
    case MobSound::DolphinDeath:
        return 0.9f;
    case MobSound::DolphinSwim:
        return 0.4f;
    case MobSound::DolphinJump:
        return 0.7f;
    case MobSound::DolphinSplash:
        return 0.8f;
    case MobSound::DolphinPlay:
        return 0.7f;
    case MobSound::DolphinEat:
        return 0.7f;
    case MobSound::DolphinAttack:
        return 0.8f;
    case MobSound::DolphinBlowhole:
        return 0.6f;
    case MobSound::TadpoleHurt:
        return 0.65f;
    case MobSound::TadpoleDeath:
        return 0.7f;
    case MobSound::EndermanIdle:
        return 0.75f;
    case MobSound::EndermanHurt:
        return 0.9f;
    case MobSound::EndermanDeath:
        return 1.0f;
    case MobSound::EndermanScream:
        return 0.9f;
    case MobSound::EndermanStare:
        return 0.8f;
    case MobSound::EndermanTeleport:
        return 0.9f;
    // REDSTONE_MOB_SOUNDS
    case MobSound::PhantomIdle:
        return 0.8f;
    case MobSound::PhantomHurt:
        return 0.9f;
    case MobSound::PhantomDeath:
        return 1.0f;
    case MobSound::PhantomBite:
        return 1.0f;
    case MobSound::PhantomSwoop:
        return 0.9f;
    case MobSound::VillagerIdle:
        return 0.7f;
    case MobSound::VillagerHurt:
        return 0.9f;
    case MobSound::VillagerDeath:
        return 1.0f;
    case MobSound::VillagerYes:
        return 0.8f;
    case MobSound::VillagerNo:
        return 0.8f;
    case MobSound::VillagerHaggle:
        return 0.8f;
    // REDSTONE_WITCH
    case MobSound::WitchIdle:
        return 0.8f;
    case MobSound::WitchHurt:
        return 0.9f;
    case MobSound::WitchDeath:
        return 1.0f;
    case MobSound::WitchDrink:
        return 0.8f;
    case MobSound::WitchThrow:
        return 0.9f;
    // IRON_GOLEM_SOUNDS
    case MobSound::IronGolemAttack:
        return 1.0f;
    case MobSound::IronGolemHurt:
        return 1.0f;
    case MobSound::IronGolemDamage:
        return 1.0f;
    case MobSound::IronGolemDeath:
        return 1.0f;
    case MobSound::IronGolemStep:
        return 0.6f;
    case MobSound::IronGolemRepair:
        return 1.0f;
    // SILVERFISH_SOUNDS
    case MobSound::SilverfishSay:
        return 0.8f;
    case MobSound::SilverfishHurt:
        return 1.0f;
    case MobSound::SilverfishDeath:
        return 1.0f;
    case MobSound::SilverfishStep:
        return 0.4f;
    case MobSound::EndermiteSay:
        return 0.8f;
    case MobSound::EndermiteHurt:
        return 1.0f;
    case MobSound::EndermiteDeath:
        return 1.0f;
    case MobSound::EndermiteStep:
        return 0.4f;
    // PILLAGER
    case MobSound::PillagerIdle:
        return 0.9f;
    case MobSound::PillagerHurt:
        return 1.0f;
    case MobSound::PillagerDeath:
        return 1.0f;
    case MobSound::VindicatorIdle:
    case MobSound::VindicatorHurt:
    case MobSound::VindicatorDeath:
    case MobSound::RavagerIdle:
    case MobSound::RavagerHurt:
    case MobSound::RavagerDeath:
    case MobSound::RavagerBite:
    case MobSound::EvokerIdle:
    case MobSound::EvokerHurt:
    case MobSound::EvokerDeath:
    case MobSound::EvokerCast:
    case MobSound::EvokerFangs:
    case MobSound::VexIdle:
    case MobSound::VexHurt:
    case MobSound::VexDeath:
    case MobSound::VexCharge:
    case MobSound::TotemUse:
        return 1.0f;
    // CAT_SOUNDS
    case MobSound::CatSay:
        return 0.9f;
    case MobSound::CatHurt:
        return 1.0f;
    case MobSound::CatDeath:
        return 1.0f;
    case MobSound::CatHiss:
        return 0.9f;
    case MobSound::CatPurr:
        return 0.7f;
    // PILLAGER_CROSSBOW
    case MobSound::PillagerCrossbowLoadStart:
        return 0.8f;
    case MobSound::PillagerCrossbowLoadMiddle:
        return 0.8f;
    case MobSound::PillagerCrossbowLoadEnd:
        return 0.9f;
    case MobSound::PillagerCrossbowShoot:
        return 1.0f;
    // SNOWMAN_SOUNDS
    case MobSound::SnowmanHurt:
        return 1.0f;
    case MobSound::SnowmanDeath:
        return 1.0f;
    case MobSound::SnowmanThrow:
        return 0.7f;
    case MobSound::TridentThrow:
        return 0.9f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::TridentHit:
        return 1.0f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::TridentHitGround:
        return 0.9f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::TridentReturn:
        return 0.8f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::TridentRiptide1:
        return 1.0f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::TridentRiptide2:
        return 1.0f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::TridentRiptide3:
        return 1.0f; // REDSTONE_TRIDENT_SOUNDS
    case MobSound::ArmorStandHit:
    case MobSound::ArmorStandBreak:
        return 0.8f;
    case MobSound::Count:
        break;
    }
    return 1.0f;
}

} // namespace

void SoundManager::loadMobSounds(const std::filesystem::path& audioDirectory) {
    struct Source {
        MobSound id;
        const char* directory;
        std::vector<std::string> files;
    };
    const std::vector<Source> sources = {
        {MobSound::ZombieSay, "entities/zombie", numberedNames("say", 3)},
        {MobSound::ZombieHurt, "entities/zombie", numberedNames("hurt", 2)},
        {MobSound::ZombieDeath, "entities/zombie", {"death.ogg"}},
        {MobSound::ZombieStep, "entities/zombie", numberedNames("step", 5)},
        {MobSound::SheepSay, "entities/sheep", numberedNames("say", 3)},
        {MobSound::SheepHurt, "entities/sheep", numberedNames("say", 3)},
        {MobSound::SheepDeath, "entities/sheep", numberedNames("say", 3)},
        {MobSound::SheepStep, "entities/sheep", numberedNames("step", 5)},
        {MobSound::CowSay, "entities/cow", numberedNames("say", 4)},
        {MobSound::CowHurt, "entities/cow", numberedNames("hurt", 3)},
        {MobSound::CowDeath, "entities/cow", numberedNames("say", 4)},
        {MobSound::CowStep, "entities/cow", numberedNames("step", 4)},
        {MobSound::PlayerHit, "player/attack", numberedNames("weak", 4)},
        {MobSound::PlayerAttackStrong, "player/attack", numberedNames("strong", 6)},
        {MobSound::PlayerAttackCritical, "player/attack", numberedNames("crit", 3)},
        {MobSound::PlayerAttackSweep, "player/attack", numberedNames("sweep", 7)},
        {MobSound::PlayerAttackKnockback, "player/attack", numberedNames("knockback", 4)},
        {MobSound::PlayerHurt, "player/hurt", numberedNames("hit", 3)},
        {MobSound::PlayerEat, "player/eat", numberedNames("eat", 3)},
        {MobSound::PlayerLandSmall, "player/land", {"fallsmall.ogg"}},
        {MobSound::PlayerLandBig, "player/land", {"fallbig.ogg"}},
        {MobSound::PlayerEquipGeneric, "player/armor/generic", numberedNames("equip_generic", 6)},
        {MobSound::PlayerEquipIron, "player/armor/iron", numberedNames("equip_iron", 6)},
        {MobSound::PlayerEquipDiamond, "player/armor/diamond", numberedNames("equip_diamond", 6)},
        {MobSound::PlayerEquipNetherite, "player/armor/netherite",
         numberedNames("equip_netherite", 4)},
        {MobSound::PlayerDrink, "player/drink", {"drink.ogg"}},
        {MobSound::ChestOpen, "ui/chest", {"chest_open.ogg"}},
        {MobSound::ItemPickup, "ui/loot", {"loot_pickup.ogg"}},
        {MobSound::ExperiencePickup, "ui/xp", {"xp_pickup.ogg"}},
        {MobSound::CamelSay, "entities/camel", {"ambient1.ogg"}},
        {MobSound::CamelHurt, "entities/camel", {"hurt1.ogg"}},
        {MobSound::CamelDeath, "entities/camel", {"death1.ogg"}},
        {MobSound::CamelStep, "entities/camel", {"step_sand1.ogg"}},
        {MobSound::CamelSit, "entities/camel", {"sit1.ogg"}},
        {MobSound::CamelStand, "entities/camel", {"stand1.ogg"}},
        {MobSound::SpiderSay, "entities/spider", {"say1.ogg", "say2.ogg"}},
        {MobSound::SpiderHurt, "entities/spider", {"say1.ogg", "say2.ogg"}},
        {MobSound::SpiderDeath, "entities/spider", {"death.ogg"}},
        {MobSound::SpiderStep, "entities/spider", {"step1.ogg", "step2.ogg"}},
        {MobSound::CreeperHurt, "entities/creeper",
         numberedNames("say", 4)}, // vanilla: say1-4 are the hurt sounds
        {MobSound::CreeperDeath, "entities/creeper", {"death.ogg"}},
        {MobSound::CreeperFuse, "entities/creeper", {"fuse.ogg"}},
        {MobSound::CreeperExplode, "entities/creeper", {"explode.ogg"}},
        {MobSound::TntPrimed, "entities/tnt", {"prime.ogg"}},
        {MobSound::TntExplode, "entities/tnt", {"explode1.ogg", "explode2.ogg"}},
        // CREAKING_SOUNDS
        {MobSound::CreakingSay, "entities/creaking", numberedNames("creaking_idle", 6)},
        {MobSound::CreakingStep, "entities/creaking", numberedNames("creaking_step", 5)},
        {MobSound::CreakingAttack, "entities/creaking", numberedNames("creaking_attack", 4)},
        {MobSound::CreakingFreeze, "entities/creaking", numberedNames("creaking_freeze", 4)},
        {MobSound::CreakingUnfreeze, "entities/creaking", numberedNames("creaking_unfreeze", 3)},
        {MobSound::CreakingSway, "entities/creaking", numberedNames("creaking_sway", 4)},
        {MobSound::CreakingTwitch, "entities/creaking", {"creaking_twitch.ogg"}},
        {MobSound::CreakingDeath, "entities/creaking", {"creaking_death.ogg"}},
        {MobSound::CreakingSpawn, "entities/creaking", {"creaking_spawn.ogg"}},
        {MobSound::CreakingActivate, "entities/creaking", {"creaking_activate.ogg"}},
        {MobSound::CreakingDeactivate, "entities/creaking", {"creaking_deactivate.ogg"}},
        {MobSound::PigSay, "entities/pig", numberedNames("say", 3)},
        {MobSound::PigHurt, "entities/pig", numberedNames("say", 3)},
        {MobSound::PigDeath, "entities/pig", {"death.ogg"}},
        {MobSound::PigStep, "entities/pig", numberedNames("step", 5)},
        {MobSound::FishHurt, "entities/fish", numberedNames("hurt", 4)},
        {MobSound::FishDeath, "entities/fish", numberedNames("flop", 4)},
        {MobSound::FishSwim, "entities/fish", numberedNames("swim", 7)},
        {MobSound::FishFlop, "entities/fish", numberedNames("flop", 4)},
        {MobSound::FireCrackle, "environment/fire", numberedNames("crackle", 4)},
        {MobSound::FireIgnite, "environment/fire", {"ignite.ogg"}},
        {MobSound::BubbleBurst, "environment/water", numberedNames("bubbles", 6)},
        {MobSound::WaterAmbient, "environment/water", {"water.ogg"}},
        {MobSound::LlamaSay, "entities/llama", numberedNames("idle", 5)},
        {MobSound::LlamaHurt, "entities/llama", numberedNames("hurt", 3)},
        {MobSound::LlamaAngry, "entities/llama", {"angry1.ogg"}},
        {MobSound::LlamaDeath, "entities/llama", numberedNames("death", 2)},
        {MobSound::LlamaStep, "entities/llama", numberedNames("step", 5)},
        {MobSound::LlamaEat, "entities/llama", numberedNames("eat", 3)},
        {MobSound::LlamaSpit, "entities/llama", numberedNames("spit", 3)},
        {MobSound::DonkeySay, "entities/donkey", numberedNames("idle", 3)},
        {MobSound::DonkeyHurt, "entities/donkey", numberedNames("hit", 3)},
        {MobSound::DonkeyDeath, "entities/donkey", {"death.ogg"}},
        {MobSound::DonkeyAngry, "entities/donkey", numberedNames("angry", 2)},
        {MobSound::HorseSay, "entities/horse", numberedNames("idle", 3)},
        {MobSound::HorseHurt, "entities/horse", numberedNames("hit", 4)},
        {MobSound::HorseDeath, "entities/horse", {"death.ogg"}},
        {MobSound::HorseStep, "entities/horse", numberedNames("soft", 6)},
        {MobSound::HorseGallop, "entities/horse", numberedNames("gallop", 4)},
        {MobSound::HorseEat, "entities/horse", numberedNames("eat", 5)},
        {MobSound::HorseAngry, "entities/horse", {"angry1.ogg"}},
        {MobSound::ArmadilloSay, "entities/armadillo", numberedNames("ambient", 8)},
        {MobSound::ArmadilloHurt, "entities/armadillo", numberedNames("hurt", 5)},
        {MobSound::ArmadilloHurtReduced, "entities/armadillo", numberedNames("hurt_reduced", 4)},
        {MobSound::ArmadilloDeath, "entities/armadillo", numberedNames("death", 4)},
        {MobSound::ArmadilloStep, "entities/armadillo", numberedNames("step", 5)},
        {MobSound::ArmadilloRoll, "entities/armadillo", numberedNames("roll", 4)},
        {MobSound::ArmadilloUnrollStart, "entities/armadillo", {"unroll_start.ogg"}},
        {MobSound::ArmadilloUnrollFinish, "entities/armadillo", numberedNames("unroll_finish", 2)},
        {MobSound::ArmadilloPeek, "entities/armadillo", {"peek.ogg"}},
        {MobSound::ArmadilloLand, "entities/armadillo", numberedNames("land", 4)},
        {MobSound::ArmadilloBrush, "entities/armadillo", numberedNames("brush_armadillo", 2)},
        {MobSound::ArmadilloScuteDrop, "entities/armadillo", numberedNames("scute_drop", 2)},
        {MobSound::RabbitSay, "entities/rabbit", numberedNames("idle", 4)},
        {MobSound::RabbitHurt, "entities/rabbit", numberedNames("hurt", 4)},
        {MobSound::RabbitDeath, "entities/rabbit", {"bunnymurder.ogg"}},
        {MobSound::RabbitStep, "entities/rabbit", numberedNames("hop", 4)},
        {MobSound::NautilusAmbient, "entities/nautilus", numberedNames("ambient", 8)},
        {MobSound::NautilusAmbientLand, "entities/nautilus", numberedNames("ambient_land", 7)},
        {MobSound::NautilusSwim, "entities/nautilus", numberedNames("swim", 9)},
        {MobSound::NautilusDash, "entities/nautilus", numberedNames("dash", 4)},
        {MobSound::NautilusDashLand, "entities/nautilus", numberedNames("dash_land", 4)},
        {MobSound::NautilusDashReady, "entities/nautilus", numberedNames("dash_ready", 3)},
        {MobSound::NautilusDashReadyLand, "entities/nautilus", numberedNames("dash_ready_land", 4)},
        {MobSound::NautilusHurt, "entities/nautilus", numberedNames("hurt", 4)},
        {MobSound::NautilusHurtLand, "entities/nautilus", numberedNames("hurt_land", 4)},
        {MobSound::NautilusDeath, "entities/nautilus", {"death.ogg"}},
        {MobSound::NautilusDeathLand, "entities/nautilus", {"death_land.ogg"}},
        {MobSound::NautilusEat, "entities/nautilus", numberedNames("eat", 2)},
        {MobSound::GoatSay, "entities/goat", numberedNames("idle", 8)},
        {MobSound::GoatHurt, "entities/goat", numberedNames("hurt", 4)},
        {MobSound::GoatDeath, "entities/goat", numberedNames("death", 5)},
        {MobSound::GoatStep, "entities/goat", numberedNames("step", 6)},
        {MobSound::GoatJump, "entities/goat", numberedNames("jump", 2)},
        {MobSound::GoatPreRam, "entities/goat", numberedNames("pre_ram", 4)},
        {MobSound::GoatImpact, "entities/goat", numberedNames("impact", 3)},
        {MobSound::GoatScream, "entities/goat", numberedNames("scream", 9)},
        {MobSound::GoatScreamHurt, "entities/goat", numberedNames("screaming_hurt", 3)},
        {MobSound::GoatScreamDeath, "entities/goat", numberedNames("screaming_death", 3)},
        {MobSound::GoatScreamPreRam, "entities/goat", numberedNames("screaming_pre_ram", 5)},
        {MobSound::FoxSay, "entities/fox", numberedNames("idle", 6)},
        {MobSound::FoxHurt, "entities/fox", numberedNames("hurt", 4)},
        {MobSound::FoxDeath, "entities/fox", numberedNames("death", 2)},
        {MobSound::FoxBite, "entities/fox", numberedNames("bite", 3)},
        {MobSound::FoxSleep, "entities/fox", numberedNames("sleep", 5)},
        {MobSound::ChickenSay, "entities/chicken", numberedNames("say", 3)},
        {MobSound::ChickenHurt, "entities/chicken", numberedNames("hurt", 2)},
        {MobSound::ChickenDeath, "entities/chicken", numberedNames("hurt", 2)},
        {MobSound::ChickenStep, "entities/chicken", numberedNames("step", 2)},
        {MobSound::ChickenBabySay, "entities/chicken/baby_chicken", numberedNames("ambient", 2)},
        {MobSound::ChickenBabyHurt, "entities/chicken/baby_chicken", numberedNames("hurt", 4)},
        {MobSound::ChickenBabyDeath, "entities/chicken/baby_chicken", {"death.ogg"}},
        {MobSound::ChickenBabyStep, "entities/chicken/baby_chicken", {"step.ogg"}},
        {MobSound::ChickenPlop, "entities/chicken", {"plop.ogg"}},
        {MobSound::BatIdle, "entities/bat", numberedNames("idle", 4)}, // BAT
        {MobSound::TraderIdle, "entities/wandering_trader", numberedNames("idle", 5)},
        {MobSound::TraderHurt, "entities/wandering_trader", numberedNames("hurt", 4)},
        {MobSound::TraderDeath, "entities/wandering_trader", {"death.ogg"}},
        {MobSound::TraderDrinkMilk, "entities/wandering_trader", numberedNames("drink_milk", 5)},
        {MobSound::TraderDrinkPotion, "entities/wandering_trader", {"drink_potion.ogg"}},
        {MobSound::FramePlace, "entities/item_frame", numberedNames("place", 4)},
        {MobSound::FrameBreak, "entities/item_frame", numberedNames("break", 3)},
        {MobSound::FrameAddItem, "entities/item_frame", numberedNames("add_item", 4)},
        {MobSound::FrameRemoveItem, "entities/item_frame", numberedNames("remove_item", 4)},
        {MobSound::FrameRotate, "entities/item_frame", numberedNames("rotate_item", 4)},
        {MobSound::TraderYes, "entities/wandering_trader", numberedNames("yes", 4)},
        {MobSound::TraderNo, "entities/wandering_trader", numberedNames("no", 5)},
        {MobSound::TraderAppeared, "entities/wandering_trader", numberedNames("appeared", 2)},
        {MobSound::TraderDisappeared, "entities/wandering_trader", numberedNames("disappeared", 2)},
        {MobSound::BatHurt, "entities/bat", numberedNames("hurt", 4)},
        {MobSound::BatDeath, "entities/bat", {"death.ogg"}},
        {MobSound::BatTakeoff, "entities/bat", {"takeoff.ogg"}},
        {MobSound::ArmorStandHit, "entities/armorstand", numberedNames("hit", 4)},
        {MobSound::ArmorStandBreak, "entities/armorstand", numberedNames("break", 4)},
        {MobSound::SquidHurt, "entities/squid", numberedNames("hurt", 4)},
        {MobSound::SquidDeath, "entities/squid", numberedNames("death", 3)},
        {MobSound::SquidSwim, "entities/squid", numberedNames("ambient", 5)},
        {MobSound::ChestClose, "ui/chest", numberedNames("close", 3)},
        {MobSound::ShieldBlock, "player/shield", numberedNames("block", 5)},
        {MobSound::WaterBucketFill, "player/bucket", numberedNames("fill", 3)},
        {MobSound::WaterBucketEmpty, "player/bucket", numberedNames("empty", 3)},
        {MobSound::WolfSay, "entities/wolf/big", numberedNames("bark", 3)},
        {MobSound::WolfHurt, "entities/wolf/big", numberedNames("hurt", 3)},
        {MobSound::WolfDeath, "entities/wolf/big", {"death.ogg"}},
        {MobSound::WolfStep, "entities/wolf", numberedNames("step", 5)},
        {MobSound::WolfShake, "entities/wolf", {"shake.ogg"}},                 // WOLF_SHAKE_SOUND
        {MobSound::WolfGrowl, "entities/wolf/big", numberedNames("growl", 3)}, // WOLF_VOICES
        {MobSound::WolfPant, "entities/wolf/big", {"panting.ogg"}},
        {MobSound::WolfWhine, "entities/wolf/big", {"whine.ogg"}},
        {MobSound::BeeLoop, "entities/bee", numberedNames("loop", 5)},
        {MobSound::BeeAngry, "entities/bee", numberedNames("aggressive", 3)},
        {MobSound::BeeHurt, "entities/bee", numberedNames("hurt", 3)},
        {MobSound::BeeDeath, "entities/bee", numberedNames("death", 2)},
        {MobSound::BeeSting, "entities/bee", {"sting.ogg"}},
        {MobSound::PolarBearSay, "entities/polarbear", numberedNames("idle", 4)}, // POLAR_BEAR
        {MobSound::PolarBearBabySay, "entities/polarbear_baby", numberedNames("idle", 4)},
        {MobSound::PolarBearHurt, "entities/polarbear", numberedNames("hurt", 4)},
        {MobSound::PolarBearDeath, "entities/polarbear", numberedNames("death", 3)},
        {MobSound::PolarBearStep, "entities/polarbear", numberedNames("step", 4)},
        {MobSound::PolarBearWarning, "entities/polarbear", numberedNames("warning", 3)},
        {MobSound::ParrotSay,
         "entities/parrot",
         {"idle1.ogg", "idle2.ogg", "idle3.ogg", "idle4.ogg", "idle5.ogg",
          "idle6.ogg"}},                                                       // PARROT_V1
        {MobSound::ParrotHurt, "entities/parrot", {"hurt1.ogg", "hurt2.ogg"}}, // PARROT_V1
        {MobSound::ParrotDeath,
         "entities/parrot",
         {"death1.ogg", "death2.ogg", "death3.ogg", "death4.ogg"}}, // PARROT_V1
        {MobSound::ParrotStep,
         "entities/parrot",
         {"step1.ogg", "step2.ogg", "step3.ogg", "step4.ogg", "step5.ogg"}}, // PARROT_V1
        {MobSound::ParrotFly,
         "entities/parrot",
         {"fly1.ogg", "fly2.ogg", "fly3.ogg", "fly4.ogg", "fly5.ogg", "fly6.ogg", "fly7.ogg",
          "fly8.ogg"}},                                                                 // PARROT_V1
        {MobSound::ParrotEat, "entities/parrot", {"eat1.ogg", "eat2.ogg", "eat3.ogg"}}, // PARROT_V1
        {MobSound::ParrotImitateCreaking,
         "entities/creaking",
         {"parrot_imitate_creaking.ogg"}}, // PARROT_V1
        {MobSound::OcelotSay,
         "entities/cat/ocelot",
         {"idle1.ogg", "idle2.ogg", "idle3.ogg", "idle4.ogg"}}, // OCELOT_SOUNDS
        {MobSound::OcelotHurt,
         "entities/cat",
         {"hitt1.ogg", "hitt2.ogg", "hitt3.ogg"}}, // OCELOT_SOUNDS
        {MobSound::OcelotDeath,
         "entities/cat/ocelot",
         {"death1.ogg", "death2.ogg", "death3.ogg"}}, // OCELOT_SOUNDS
        {MobSound::OcelotHiss,
         "entities/cat",
         {"hiss1.ogg", "hiss2.ogg", "hiss3.ogg"}}, // OCELOT_SOUNDS
        {MobSound::PandaSay,
         "entities/panda",
         {"idle1.ogg", "idle2.ogg", "idle3.ogg", "idle4.ogg"}}, // PANDA_V2
        {MobSound::PandaWorriedSay,
         "entities/panda/worried",
         {"worried1.ogg", "worried2.ogg", "worried3.ogg", "worried4.ogg", "worried5.ogg",
          "worried6.ogg"}}, // PANDA_V2
        {MobSound::PandaAggressiveSay,
         "entities/panda/aggressive",
         {"aggressive1.ogg", "aggressive2.ogg", "aggressive3.ogg", "aggressive4.ogg"}}, // PANDA_V2
        {MobSound::PandaNoseBreath,
         "entities/panda",
         {"nosebreath1.ogg", "nosebreath2.ogg", "nosebreath3.ogg"}},         // PANDA_V2
        {MobSound::PandaPant, "entities/panda", {"pant1.ogg", "pant2.ogg"}}, // PANDA_V2
        {MobSound::PandaHurt,
         "entities/panda",
         {"hurt1.ogg", "hurt2.ogg", "hurt3.ogg", "hurt4.ogg", "hurt5.ogg",
          "hurt6.ogg"}}, // PANDA_V2
        {MobSound::PandaDeath,
         "entities/panda",
         {"death1.ogg", "death2.ogg", "death3.ogg", "death4.ogg"}}, // PANDA_V2
        {MobSound::PandaStep,
         "entities/panda",
         {"step1.ogg", "step2.ogg", "step3.ogg", "step4.ogg", "step5.ogg"}}, // PANDA_V2
        {MobSound::PandaEat,
         "entities/panda",
         {"eat1.ogg", "eat2.ogg", "eat3.ogg", "eat4.ogg", "eat5.ogg", "eat6.ogg", "eat7.ogg",
          "eat8.ogg", "eat9.ogg", "eat10.ogg", "eat11.ogg", "eat12.ogg"}}, // PANDA_V2
        {MobSound::PandaBite,
         "entities/panda",
         {"bite1.ogg", "bite2.ogg", "bite3.ogg"}},                        // PANDA_V2
        {MobSound::PandaPreSneeze, "entities/panda", {"pre_sneeze.ogg"}}, // PANDA_V2
        {MobSound::PandaSneeze,
         "entities/panda",
         {"sneeze1.ogg", "sneeze2.ogg", "sneeze3.ogg"}}, // PANDA_V2
        {MobSound::PandaCantBreed,
         "entities/panda",
         {"cant_breed1.ogg", "cant_breed2.ogg", "cant_breed3.ogg", "cant_breed4.ogg",
          "cant_breed5.ogg"}},                                           // PANDA_V2
        {MobSound::SlimeBig, "entities/slime", numberedNames("big", 4)}, // SLIME_FROG
        {MobSound::SlimeSmall, "entities/slime", numberedNames("small", 5)},
        {MobSound::SlimeAttack, "entities/slime", numberedNames("attack", 2)},
        {MobSound::FrogSay, "entities/frog", numberedNames("idle", 3)},
        {MobSound::FrogHurt, "entities/frog", numberedNames("hurt", 2)},
        {MobSound::FrogDeath, "entities/frog", numberedNames("death", 1)},
        {MobSound::FrogStep, "entities/frog", numberedNames("step", 2)},
        {MobSound::FrogJump, "entities/frog", numberedNames("long_jump", 2)},
        {MobSound::FrogEat, "entities/frog", numberedNames("eat", 2)},
        {MobSound::FrogTongue, "entities/frog", numberedNames("tongue", 2)},
        {MobSound::SkeletonSay, "entities/skeleton", numberedNames("say", 3)}, // SKELETON
        {MobSound::SkeletonHurt, "entities/skeleton", numberedNames("hurt", 4)},
        {MobSound::SkeletonDeath, "entities/skeleton", {"death.ogg"}},
        {MobSound::SkeletonStep, "entities/skeleton", numberedNames("step", 4)},
        {MobSound::BowShoot, "entities/bow", {"bow.ogg"}},
        {MobSound::AxolotlIdle, "entities/axolotl", numberedNames("idle", 5)}, // AXOLOTL
        {MobSound::AxolotlIdleAir, "entities/axolotl", numberedNames("idle_air", 5)},
        {MobSound::AxolotlHurt, "entities/axolotl", numberedNames("hurt", 4)},
        {MobSound::AxolotlDeath, "entities/axolotl", numberedNames("death", 2)},
        {MobSound::AxolotlAttack, "entities/axolotl", numberedNames("attack", 4)},
        {MobSound::AxolotlBucketFill, "item/bucket",
         numberedNames("fill_axolotl", 3)}, // AXOLOTL_BUCKET
        {MobSound::BowHit, "entities/bow", numberedNames("bowhit", 4)},
        {MobSound::TurtleIdle, "entities/turtle", numberedNames("idle", 3)}, // TURTLE
        {MobSound::TurtleHurt, "entities/turtle", numberedNames("hurt", 5)},
        {MobSound::TurtleDeath, "entities/turtle", numberedNames("death", 3)},
        {MobSound::TurtleLayEgg, "entities/turtle/egg",
         numberedNames("drop_egg", 2)}, // TURTLE_EGGS
        {MobSound::TurtleEggCrack, "entities/turtle/egg", numberedNames("egg_crack", 5)},
        {MobSound::TurtleEggBreak, "entities/turtle/egg", numberedNames("egg_break", 2)},
        {MobSound::TurtleEggHatch, "entities/turtle/baby", numberedNames("egg_hatched", 3)},
        {MobSound::TurtleWalk, "entities/turtle", numberedNames("walk", 5)},
        {MobSound::TurtleSwim, "entities/turtle/swim", numberedNames("swim", 5)},
        {MobSound::TurtleBabyHurt, "entities/turtle/baby", numberedNames("hurt", 2)},
        {MobSound::TurtleBabyDeath, "entities/turtle/baby", numberedNames("death", 2)},
        {MobSound::TurtleBabyWalk, "entities/turtle/baby", numberedNames("shamble", 4)},
        {MobSound::DolphinIdle, "entities/dolphin", numberedNames("idle", 6)}, // DOLPHIN
        {MobSound::DolphinIdleWater, "entities/dolphin", numberedNames("idle_water", 10)},
        {MobSound::DolphinHurt, "entities/dolphin", numberedNames("hurt", 3)},
        {MobSound::DolphinDeath, "entities/dolphin", numberedNames("death", 2)},
        {MobSound::DolphinSwim, "entities/dolphin", numberedNames("swim", 4)},
        {MobSound::DolphinJump, "entities/dolphin", numberedNames("jump", 3)},
        {MobSound::DolphinSplash, "entities/dolphin", numberedNames("splash", 3)},
        {MobSound::DolphinPlay, "entities/dolphin", numberedNames("play", 2)},
        {MobSound::DolphinEat, "entities/dolphin", numberedNames("eat", 3)},
        {MobSound::DolphinAttack, "entities/dolphin", numberedNames("attack", 3)},
        {MobSound::DolphinBlowhole, "entities/dolphin", numberedNames("blowhole", 2)},
        {MobSound::TadpoleHurt, "entities/tadpole", numberedNames("hurt", 4)},
        {MobSound::TadpoleDeath, "entities/tadpole", numberedNames("death", 2)},
        {MobSound::EndermanIdle, "entities/endermen", numberedNames("idle", 5)},
        {MobSound::EndermanHurt, "entities/endermen", numberedNames("hit", 4)},
        {MobSound::EndermanDeath, "entities/endermen", {"death.ogg"}},
        {MobSound::EndermanScream, "entities/endermen", numberedNames("scream", 4)},
        {MobSound::EndermanStare, "entities/endermen", {"stare.ogg"}},
        {MobSound::EndermanTeleport, "entities/endermen", {"portal.ogg", "portal2.ogg"}},
        // REDSTONE_MOB_SOUNDS
        {MobSound::PhantomIdle, "entities/phantom", numberedNames("idle", 5)},
        {MobSound::PhantomHurt, "entities/phantom", numberedNames("hurt", 3)},
        {MobSound::PhantomDeath, "entities/phantom", numberedNames("death", 3)},
        {MobSound::PhantomBite, "entities/phantom", numberedNames("bite", 2)},
        {MobSound::PhantomSwoop, "entities/phantom", numberedNames("swoop", 4)},
        {MobSound::VillagerIdle, "entities/villager", numberedNames("idle", 3)},
        {MobSound::VillagerHurt, "entities/villager", numberedNames("hit", 4)},
        {MobSound::VillagerDeath, "entities/villager", {"death.ogg"}},
        {MobSound::VillagerYes, "entities/villager", numberedNames("yes", 3)},
        {MobSound::VillagerNo, "entities/villager", numberedNames("no", 3)},
        {MobSound::VillagerHaggle, "entities/villager", numberedNames("haggle", 3)},
        // REDSTONE_WITCH
        {MobSound::WitchIdle,
         "entities/witch",
         {"ambient1.ogg", "ambient2.ogg", "ambient3.ogg", "ambient4.ogg", "ambient5.ogg"}},
        {MobSound::WitchHurt, "entities/witch", {"hurt1.ogg", "hurt2.ogg", "hurt3.ogg"}},
        {MobSound::WitchDeath, "entities/witch", {"death1.ogg", "death2.ogg", "death3.ogg"}},
        {MobSound::WitchDrink,
         "entities/witch",
         {"drink1.ogg", "drink2.ogg", "drink3.ogg", "drink4.ogg"}},
        {MobSound::WitchThrow, "entities/witch", {"throw1.ogg", "throw2.ogg", "throw3.ogg"}},
        // IRON_GOLEM_SOUNDS
        {MobSound::IronGolemAttack, "entities/irongolem", {"throw.ogg"}},
        {MobSound::IronGolemHurt, "entities/irongolem", numberedNames("hit", 4)},
        {MobSound::IronGolemDamage, "entities/irongolem", numberedNames("damage", 2)},
        {MobSound::IronGolemDeath, "entities/irongolem", {"death.ogg"}},
        {MobSound::IronGolemStep, "entities/irongolem", numberedNames("walk", 4)},
        {MobSound::IronGolemRepair, "entities/irongolem", {"repair.ogg"}},
        // SILVERFISH_SOUNDS (every file is optional)
        {MobSound::SilverfishSay, "entities/silverfish", numberedNames("say", 3)},
        {MobSound::SilverfishHurt, "entities/silverfish", numberedNames("hit", 3)},
        {MobSound::SilverfishDeath, "entities/silverfish", {"kill.ogg", "death.ogg"}},
        {MobSound::SilverfishStep, "entities/silverfish", numberedNames("step", 4)},
        {MobSound::EndermiteSay, "entities/endermite", numberedNames("say", 4)},
        {MobSound::EndermiteHurt, "entities/endermite", numberedNames("hit", 4)},
        {MobSound::EndermiteDeath, "entities/endermite", {"kill.ogg", "death.ogg"}},
        {MobSound::EndermiteStep, "entities/endermite", numberedNames("step", 5)},
        // PILLAGER
        {MobSound::VindicatorIdle, "entities/vindicator", numberedNames("idle", 5)}, // RAID
        {MobSound::VindicatorHurt, "entities/vindicator", numberedNames("hurt", 3)},
        {MobSound::VindicatorDeath, "entities/vindicator", numberedNames("death", 2)},
        {MobSound::EvokerIdle, "entities/evoker", numberedNames("idle", 4)}, // RAID
        {MobSound::EvokerHurt, "entities/evoker", numberedNames("hurt", 2)},
        {MobSound::EvokerDeath, "entities/evoker", numberedNames("death", 2)},
        {MobSound::EvokerCast, "entities/evoker", numberedNames("cast", 2)},
        {MobSound::EvokerFangs, "entities/evoker", {"fangs.ogg"}},
        {MobSound::VexIdle, "entities/vex", numberedNames("idle", 4)},
        {MobSound::VexHurt, "entities/vex", numberedNames("hurt", 2)},
        {MobSound::VexDeath, "entities/vex", numberedNames("death", 2)},
        {MobSound::VexCharge, "entities/vex", numberedNames("charge", 3)},
        {MobSound::TotemUse, "items", {"use_totem.ogg"}},
        {MobSound::RavagerIdle, "entities/ravager", numberedNames("idle", 8)}, // RAID
        {MobSound::RavagerHurt, "entities/ravager", numberedNames("hurt", 4)},
        {MobSound::RavagerDeath, "entities/ravager", numberedNames("death", 3)},
        {MobSound::RavagerBite, "entities/ravager", numberedNames("bite", 3)},
        {MobSound::PillagerIdle, "entities/pillager", numberedNames("idle", 4)},
        {MobSound::PillagerHurt, "entities/pillager", numberedNames("hurt", 3)},
        {MobSound::PillagerDeath, "entities/pillager", numberedNames("death", 2)},
        // CAT_SOUNDS (every file is optional)
        {MobSound::CatSay, "entities/cat", numberedNames("meow", 4)},
        {MobSound::CatHurt, "entities/cat", numberedNames("hitt", 3)},
        {MobSound::CatDeath, "entities/cat", numberedNames("hitt", 3)},
        {MobSound::CatHiss, "entities/cat", numberedNames("hiss", 3)},
        {MobSound::CatPurr, "entities/cat", numberedNames("purr", 3)},
        // PILLAGER_CROSSBOW
        {MobSound::PillagerCrossbowLoadStart, "item/crossbow", {"loading_start.ogg"}},
        {MobSound::PillagerCrossbowLoadMiddle, "item/crossbow", numberedNames("loading_middle", 4)},
        {MobSound::PillagerCrossbowLoadEnd, "item/crossbow", {"loading_end.ogg"}},
        {MobSound::PillagerCrossbowShoot, "item/crossbow", numberedNames("shoot", 3)},
        // SNOWMAN_SOUNDS (every file is optional)
        {MobSound::SnowmanHurt, "entities/snowman", numberedNames("hurt", 4)},
        {MobSound::SnowmanDeath, "entities/snowman", numberedNames("death", 3)},
        {MobSound::SnowmanThrow, "entities/snowman", numberedNames("throw", 4)},
        {MobSound::TridentThrow, "item/trident",
         numberedNames("throw", 2)}, // REDSTONE_TRIDENT_SOUNDS
        {MobSound::TridentHit, "item/trident",
         numberedNames("pierce", 3)}, // REDSTONE_TRIDENT_SOUNDS
        {MobSound::TridentHitGround, "item/trident",
         numberedNames("ground_impact", 4)}, // REDSTONE_TRIDENT_SOUNDS
        {MobSound::TridentReturn, "item/trident",
         numberedNames("return", 3)},                                  // REDSTONE_TRIDENT_SOUNDS
        {MobSound::TridentRiptide1, "item/trident", {"riptide1.ogg"}}, // REDSTONE_TRIDENT_SOUNDS
        {MobSound::TridentRiptide2, "item/trident", {"riptide2.ogg"}}, // REDSTONE_TRIDENT_SOUNDS
        {MobSound::TridentRiptide3, "item/trident", {"riptide3.ogg"}}, // REDSTONE_TRIDENT_SOUNDS
    };
    for (const Source& source : sources) {
        SampleSet& sampleSet = mobSamples[static_cast<std::size_t>(source.id)];
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        for (const std::string& file : source.files) {
            const std::filesystem::path path = audioDirectory / source.directory / file;
            std::error_code error;
            if (!std::filesystem::exists(path, error))
                continue; // optional files
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
        if (sampleSet.variants.empty()) {
            std::cerr << "Warning: no sounds found in '"
                      << (audioDirectory / source.directory).string() << "'\n";
        }
    }
}

void SoundManager::startMobVoice(MobSound sound, float left, float right) {
    if (audioDevice == 0 || volume <= 0.0f)
        return;
    SampleSet& sampleSet = mobSamples[static_cast<std::size_t>(sound)];
    if (sampleSet.variants.empty())
        return;

    const int selected = chooseSoundVariant(random, static_cast<int>(sampleSet.variants.size()),
                                            sampleSet.previousVariant);
    if (selected < 0)
        return;
    sampleSet.previousVariant = selected;
    const float base = volume * mobBaseGain(sound);

    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = {&sampleSet.variants[static_cast<std::size_t>(selected)], 0, base * left,
              base * right};
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundManager::playGlobalSound(MobSound sound, float gain) {
    startMobVoice(sound, gain, gain);
}

void SoundManager::playMobSound(MobSound sound, Vec3 source, Vec3 listener,
                                float listenerYawDegrees, float gain) {
    const Vec3 delta = source - listener;
    const float distance = std::sqrt(dot(delta, delta));
    if (distance >= MobSoundRange)
        return;

    const float falloff = 1.0f - distance / MobSoundRange;
    const float level = gain * falloff * falloff;

    float pan = 0.0f; // -1 = fully left, +1 = fully right
    if (distance > 0.5f) {
        const float yaw = listenerYawDegrees * 0.01745329251994329577f;
        const Vec3 right{-std::sin(yaw), 0.0f, std::cos(yaw)}; // same basis as Player
        pan = std::clamp(dot(delta, right) / distance, -1.0f, 1.0f);
    }
    startMobVoice(sound, level * (1.0f - 0.7f * std::max(0.0f, pan)),
                  level * (1.0f - 0.7f * std::max(0.0f, -pan)));
}

// ----- dripstone sounds (DRIPSTONE_INTERACTION) -----------------------------------------
//
// Optional files in assets/audio/environment/dripstone: drip*.ogg (a drop forms at a stalactite)
// and land*.ogg (a stalactite hits the ground). A missing folder or file is silent, not an error.
void SoundManager::loadDripstoneSounds(const std::filesystem::path& audioDirectory) {
    const std::filesystem::path directory = audioDirectory / "environment" / "dripstone";
    const auto load = [&](SampleSet& sampleSet, const char* prefix) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        std::vector<std::filesystem::path> files;
        std::error_code error;
        for (std::filesystem::directory_iterator it(directory, error), end; !error && it != end;
             it.increment(error)) {
            const std::string name = it->path().filename().string();
            if (it->path().extension() == ".ogg" && name.rfind(prefix, 0) == 0) {
                files.push_back(it->path());
            }
        }
        std::sort(files.begin(), files.end());
        for (const std::filesystem::path& path : files) {
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
    };
    load(dripSamples, "drip");
    load(stalactiteLandSamples, "land");
}

void SoundManager::playPositionalSet(SampleSet& sampleSet, float baseGain, Vec3 source,
                                     Vec3 listener, float listenerYawDegrees, float gain) {
    if (audioDevice == 0 || volume <= 0.0f || sampleSet.variants.empty())
        return;
    const Vec3 delta = source - listener;
    const float distance = std::sqrt(dot(delta, delta));
    if (distance >= MobSoundRange)
        return;

    const float falloff = 1.0f - distance / MobSoundRange;
    const float level = gain * falloff * falloff;
    float pan = 0.0f; // -1 = fully left, +1 = fully right
    if (distance > 0.5f) {
        const float yaw = listenerYawDegrees * 0.01745329251994329577f;
        const Vec3 right{-std::sin(yaw), 0.0f, std::cos(yaw)}; // same basis as Player
        pan = std::clamp(dot(delta, right) / distance, -1.0f, 1.0f);
    }
    const int selected = chooseSoundVariant(random, static_cast<int>(sampleSet.variants.size()),
                                            sampleSet.previousVariant);
    if (selected < 0)
        return;
    sampleSet.previousVariant = selected;
    const float base = volume * baseGain;

    SDL_LockAudioDevice(audioDevice);
    auto voice = std::find_if(voices.begin(), voices.end(),
                              [](const Voice& current) { return current.sample == nullptr; });
    if (voice == voices.end()) {
        voice = std::min_element(
            voices.begin(), voices.end(),
            [](const Voice& first, const Voice& second) { return first.frame > second.frame; });
    }
    *voice = {&sampleSet.variants[static_cast<std::size_t>(selected)], 0,
              base * level * (1.0f - 0.7f * std::max(0.0f, pan)),
              base * level * (1.0f - 0.7f * std::max(0.0f, -pan))};
    SDL_UnlockAudioDevice(audioDevice);
}

void SoundManager::playDripstoneDrip(Vec3 source, Vec3 listener, float listenerYawDegrees,
                                     float gain) {
    playPositionalSet(dripSamples, 0.7f, source, listener, listenerYawDegrees, gain);
}

// PALE_SOUNDS
void SoundManager::playPaleHangingMoss(Vec3 source, Vec3 listener, float listenerYawDegrees,
                                       float gain) {
    playPositionalSet(paleHangingMossSamples, 0.5f, source, listener, listenerYawDegrees, gain);
}

void SoundManager::playStalactiteLand(Vec3 source, Vec3 listener, float listenerYawDegrees,
                                      float gain) {
    playPositionalSet(stalactiteLandSamples, 1.0f, source, listener, listenerYawDegrees, gain);
}

// WEATHER_SOUND: assets/audio/ambient/weather/rain1-4.ogg and thunder1-3.ogg
void SoundManager::loadWeatherSounds(const std::filesystem::path& audioDirectory) {
    const std::filesystem::path directory = audioDirectory / "ambient" / "weather";
    const auto load = [&](SampleSet& sampleSet, const char* prefix) {
        sampleSet.variants.clear();
        sampleSet.previousVariant = -1;
        std::vector<std::filesystem::path> files;
        std::error_code error;
        for (std::filesystem::directory_iterator it(directory, error), end; !error && it != end;
             it.increment(error)) {
            const std::string name = it->path().filename().string();
            if (it->path().extension() == ".ogg" && name.rfind(prefix, 0) == 0)
                files.push_back(it->path());
        }
        std::sort(files.begin(), files.end());
        for (const std::filesystem::path& path : files) {
            Sample sample;
            if (loadOgg(path, sample))
                sampleSet.variants.push_back(std::move(sample));
            else
                std::cerr << "Warning: could not load sound '" << path.string() << "'\n";
        }
    };
    load(rainSamples, "rain");
    load(thunderSamples, "thunder");
}

void SoundManager::playRain(float gain) {
    playSampleSet(rainSamples, gain);
}

void SoundManager::playThunder(float gain) {
    playSampleSet(thunderSamples, gain);
}

bool SoundManager::rainNeedsNext() {
    if (audioDevice == 0 || volume <= 0.0f || rainSamples.variants.empty())
        return false;
    bool needsNext = true;
    SDL_LockAudioDevice(audioDevice);
    for (const Voice& voice : voices) {
        if (voice.sample == nullptr)
            continue;
        for (const Sample& rain : rainSamples.variants) {
            if (voice.sample != &rain)
                continue;
            const std::size_t frames = rain.stereoPcm.size() / 2;
            if (voice.frame * 10 < frames * 9) // still before the last 10% of the clip
                needsNext = false;
        }
    }
    SDL_UnlockAudioDevice(audioDevice);
    return needsNext;
}
