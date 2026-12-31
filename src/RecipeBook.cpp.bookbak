
#include "RecipeBook.hpp"

#include <algorithm>
#include <cctype>

RecipeTab recipeTabOf(CraftRecipeId id) {
    if (id >= CraftRecipeId::Count)
        return RecipeTab::Building; // SHAPED_BLOCKS
    if (id >= CraftRecipeId::ConcretePowderWhite && id <= CraftRecipeId::ConcretePowderBlack) {
        return RecipeTab::Building;
    }
    switch (id) {
    case CraftRecipeId::CraftingTable:
    case CraftRecipeId::Chest:
    case CraftRecipeId::Furnace:
    case CraftRecipeId::Stonecutter:
    case CraftRecipeId::CartographyTable:
    case CraftRecipeId::SmithingTable: // CARTOGRAPHY_TABLE
    case CraftRecipeId::Bookshelf:
    case CraftRecipeId::Lantern:
    case CraftRecipeId::HayBlock: // HAY_BALE
    case CraftRecipeId::WheatFromHayBlock:
    case CraftRecipeId::BrewingStand:
    case CraftRecipeId::Bed:
    case CraftRecipeId::SnowBlock: // SNOWBALL_THROW
    case CraftRecipeId::BrickBlock:
    case CraftRecipeId::FlowerPot:
    case CraftRecipeId::RedstoneComparator:   // REDSTONE_COMPARATOR
    case CraftRecipeId::PrismarineFromShards: // PRISMARINE
    case CraftRecipeId::PrismarineBricksFromShards:
    case CraftRecipeId::DarkPrismarineFromShards:
    case CraftRecipeId::SeaLanternFromMaterials:
    case CraftRecipeId::OakDoor:
    case CraftRecipeId::OakTrapdoor:
    case CraftRecipeId::SpruceDoor:
    case CraftRecipeId::SpruceTrapdoor:
    case CraftRecipeId::BirchDoor:
    case CraftRecipeId::BirchTrapdoor:
    case CraftRecipeId::JungleDoor:
    case CraftRecipeId::JungleTrapdoor:
    case CraftRecipeId::AcaciaDoor:
    case CraftRecipeId::AcaciaTrapdoor:
    case CraftRecipeId::DarkOakDoor:
    case CraftRecipeId::DarkOakTrapdoor:
    case CraftRecipeId::MangroveDoor:
    case CraftRecipeId::MangroveTrapdoor:
    case CraftRecipeId::CherryDoor:
    case CraftRecipeId::CherryTrapdoor:
    case CraftRecipeId::PaleOakDoor:
    case CraftRecipeId::PaleOakTrapdoor:
    case CraftRecipeId::BambooDoor:
    case CraftRecipeId::BambooTrapdoor:
    case CraftRecipeId::CrimsonDoor:
    case CraftRecipeId::CrimsonTrapdoor:
    case CraftRecipeId::WarpedDoor:
    case CraftRecipeId::WarpedTrapdoor:
    case CraftRecipeId::PoplarDoor:
    case CraftRecipeId::PoplarTrapdoor:
    case CraftRecipeId::OakFence:          // WOOD_FENCES
    case CraftRecipeId::SpruceFence:       // WOOD_FENCES
    case CraftRecipeId::BirchFence:        // WOOD_FENCES
    case CraftRecipeId::JungleFence:       // WOOD_FENCES
    case CraftRecipeId::AcaciaFence:       // WOOD_FENCES
    case CraftRecipeId::DarkOakFence:      // WOOD_FENCES
    case CraftRecipeId::MangroveFence:     // WOOD_FENCES
    case CraftRecipeId::CherryFence:       // WOOD_FENCES
    case CraftRecipeId::PaleOakFence:      // WOOD_FENCES
    case CraftRecipeId::BambooFence:       // WOOD_FENCES
    case CraftRecipeId::CrimsonFence:      // WOOD_FENCES
    case CraftRecipeId::WarpedFence:       // WOOD_FENCES
    case CraftRecipeId::PoplarFence:       // WOOD_FENCES
    case CraftRecipeId::OakFenceGate:      // WOOD_FENCES
    case CraftRecipeId::SpruceFenceGate:   // WOOD_FENCES
    case CraftRecipeId::BirchFenceGate:    // WOOD_FENCES
    case CraftRecipeId::JungleFenceGate:   // WOOD_FENCES
    case CraftRecipeId::AcaciaFenceGate:   // WOOD_FENCES
    case CraftRecipeId::DarkOakFenceGate:  // WOOD_FENCES
    case CraftRecipeId::MangroveFenceGate: // WOOD_FENCES
    case CraftRecipeId::CherryFenceGate:   // WOOD_FENCES
    case CraftRecipeId::PaleOakFenceGate:  // WOOD_FENCES
    case CraftRecipeId::BambooFenceGate:   // WOOD_FENCES
    case CraftRecipeId::CrimsonFenceGate:  // WOOD_FENCES
    case CraftRecipeId::WarpedFenceGate:   // WOOD_FENCES
    case CraftRecipeId::PoplarFenceGate:   // WOOD_FENCES
    case CraftRecipeId::OakSign:           // WOOD_SIGNS
    case CraftRecipeId::SpruceSign:        // WOOD_SIGNS
    case CraftRecipeId::BirchSign:         // WOOD_SIGNS
    case CraftRecipeId::JungleSign:        // WOOD_SIGNS
    case CraftRecipeId::AcaciaSign:        // WOOD_SIGNS
    case CraftRecipeId::DarkOakSign:       // WOOD_SIGNS
    case CraftRecipeId::MangroveSign:      // WOOD_SIGNS
    case CraftRecipeId::CherrySign:        // WOOD_SIGNS
    case CraftRecipeId::PaleOakSign:       // WOOD_SIGNS
    case CraftRecipeId::BambooSign:        // WOOD_SIGNS
    case CraftRecipeId::CrimsonSign:       // WOOD_SIGNS
    case CraftRecipeId::WarpedSign:        // WOOD_SIGNS
    case CraftRecipeId::PoplarSign:        // WOOD_SIGNS
    case CraftRecipeId::IronDoor:
    case CraftRecipeId::IronTrapdoor:
    case CraftRecipeId::CopperDoor:
    case CraftRecipeId::CopperTrapdoor:
    case CraftRecipeId::CopperBlock:
    case CraftRecipeId::CutCopper:
    case CraftRecipeId::ChiseledCopper:
    case CraftRecipeId::RedSandstone:
    case CraftRecipeId::Torch:
    case CraftRecipeId::DiamondBlock:
    case CraftRecipeId::DiamondFromBlock:
    case CraftRecipeId::CoalBlock:
    case CraftRecipeId::CoalFromBlock:
    case CraftRecipeId::SlimeBlock: // SLIME_BLOCK
    case CraftRecipeId::SlimeBallsFromBlock:
    case CraftRecipeId::IronBlock:
    case CraftRecipeId::IronFromBlock:
    case CraftRecipeId::RawIronBlock:
    case CraftRecipeId::RawIronFromBlock:
    case CraftRecipeId::LapisBlock:
    case CraftRecipeId::LapisFromBlock:
    case CraftRecipeId::RedstoneBlock:
    case CraftRecipeId::RedstoneFromBlock:
    case CraftRecipeId::IronBars:
    case CraftRecipeId::IronChain:
    case CraftRecipeId::WhiteBedDye:
    case CraftRecipeId::OrangeBedDye:
    case CraftRecipeId::MagentaBedDye:
    case CraftRecipeId::LightBlueBedDye:
    case CraftRecipeId::YellowBedDye:
    case CraftRecipeId::LimeBedDye:
    case CraftRecipeId::PinkBedDye:
    case CraftRecipeId::GrayBedDye:
    case CraftRecipeId::LightGrayBedDye:
    case CraftRecipeId::CyanBedDye:
    case CraftRecipeId::PurpleBedDye:
    case CraftRecipeId::BlueBedDye:
    case CraftRecipeId::BrownBedDye:
    case CraftRecipeId::GreenBedDye:
    case CraftRecipeId::RedBedDye:
    case CraftRecipeId::BlackBedDye:
    case CraftRecipeId::DyeWhiteWool:
    case CraftRecipeId::DyeOrangeWool:
    case CraftRecipeId::DyeMagentaWool:
    case CraftRecipeId::DyeLightBlueWool:
    case CraftRecipeId::DyeYellowWool:
    case CraftRecipeId::DyeLimeWool:
    case CraftRecipeId::DyePinkWool:
    case CraftRecipeId::DyeGrayWool:
    case CraftRecipeId::DyeLightGrayWool:
    case CraftRecipeId::DyeCyanWool:
    case CraftRecipeId::DyePurpleWool:
    case CraftRecipeId::DyeBlueWool:
    case CraftRecipeId::DyeBrownWool:
    case CraftRecipeId::DyeGreenWool:
    case CraftRecipeId::DyeRedWool:
    case CraftRecipeId::DyeBlackWool:
        return RecipeTab::Building;

    case CraftRecipeId::WoodenPickaxe:
    case CraftRecipeId::WoodenAxe:
    case CraftRecipeId::StonePickaxe:
    case CraftRecipeId::StoneAxe:
    case CraftRecipeId::IronPickaxe:
    case CraftRecipeId::IronAxe:
    case CraftRecipeId::IronSword:
    case CraftRecipeId::DiamondPickaxe:
    case CraftRecipeId::DiamondAxe:
    case CraftRecipeId::DiamondSword:
    case CraftRecipeId::GoldPickaxe:
    case CraftRecipeId::GoldAxe:
    case CraftRecipeId::GoldShovel:
    case CraftRecipeId::GoldHoe:
    case CraftRecipeId::GoldSword:
    case CraftRecipeId::CopperPickaxe:
    case CraftRecipeId::CopperAxe:
    case CraftRecipeId::CopperShovel:
    case CraftRecipeId::CopperHoe:
    case CraftRecipeId::CopperSword:
        return RecipeTab::Tools;

    case CraftRecipeId::IronHelmet:
    case CraftRecipeId::IronChestplate:
    case CraftRecipeId::IronLeggings:
    case CraftRecipeId::IronBoots:
    case CraftRecipeId::DiamondHelmet:
    case CraftRecipeId::DiamondChestplate:
    case CraftRecipeId::DiamondLeggings:
    case CraftRecipeId::DiamondBoots:
    case CraftRecipeId::Shield:
    case CraftRecipeId::FlintAndSteel:
    case CraftRecipeId::Shears:
    case CraftRecipeId::Bucket:
    case CraftRecipeId::Brush:
    case CraftRecipeId::WoodenShovel:
    case CraftRecipeId::WoodenHoe:
    case CraftRecipeId::WoodenSword:
    case CraftRecipeId::StoneShovel:
    case CraftRecipeId::StoneHoe:
    case CraftRecipeId::StoneSword:
    case CraftRecipeId::IronShovel:
    case CraftRecipeId::IronHoe:
    case CraftRecipeId::DiamondShovel:
    case CraftRecipeId::DiamondHoe:
    case CraftRecipeId::LeatherHelmet:
    case CraftRecipeId::LeatherChestplate:
    case CraftRecipeId::LeatherLeggings:
    case CraftRecipeId::LeatherBoots:
    case CraftRecipeId::CopperHelmet:
    case CraftRecipeId::CopperChestplate:
    case CraftRecipeId::CopperLeggings:
    case CraftRecipeId::CopperBoots:
    case CraftRecipeId::GoldHelmet:
    case CraftRecipeId::GoldChestplate:
    case CraftRecipeId::GoldLeggings:
    case CraftRecipeId::GoldBoots:
    case CraftRecipeId::HorseArmorLeather:
    case CraftRecipeId::HorseArmorCopper:
    case CraftRecipeId::HorseArmorIron:
    case CraftRecipeId::HorseArmorGold:
    case CraftRecipeId::HorseArmorDiamond:
        return RecipeTab::Tools;

    case CraftRecipeId::WoodenPlanks:
    case CraftRecipeId::Sticks:
    case CraftRecipeId::EmptyGlassBottle:
    case CraftRecipeId::JunglePlanks:
    case CraftRecipeId::AcaciaPlanks:
    case CraftRecipeId::BirchPlanks:
    case CraftRecipeId::DarkOakPlanks:
    case CraftRecipeId::SprucePlanks:
    case CraftRecipeId::MangrovePlanks:
    case CraftRecipeId::CherryPlanks:
    case CraftRecipeId::PaleOakPlanks:
    case CraftRecipeId::BambooPlanks:
    case CraftRecipeId::CrimsonPlanks:
    case CraftRecipeId::WarpedPlanks:
    case CraftRecipeId::PoplarPlanks:
    case CraftRecipeId::DriedKelpBlock:
    case CraftRecipeId::RedDyeFromPoppy:
    case CraftRecipeId::RedDyeFromRedTulip:
    case CraftRecipeId::RedDyeFromRoseBush:
    case CraftRecipeId::YellowDyeFromDandelion:
    case CraftRecipeId::YellowDyeFromSunflower:
    case CraftRecipeId::OrangeDyeFromOrangeTulip:
    case CraftRecipeId::OrangeDyeFromMix:
    case CraftRecipeId::PinkDyeFromPinkTulip:
    case CraftRecipeId::PinkDyeFromPeony:
    case CraftRecipeId::PinkDyeFromMix:
    case CraftRecipeId::MagentaDyeFromAllium:
    case CraftRecipeId::MagentaDyeFromLilac:
    case CraftRecipeId::MagentaDyeFromMix:
    case CraftRecipeId::BlueDyeFromCornflower:
    case CraftRecipeId::LightGrayDyeFromAzureBluet:
    case CraftRecipeId::LightGrayDyeFromOxeyeDaisy:
    case CraftRecipeId::LightGrayDyeFromWhiteTulip:
    case CraftRecipeId::LightGrayDyeFromMix:
    case CraftRecipeId::WhiteDyeFromLilyOfTheValley:
    case CraftRecipeId::LightBlueDyeFromMix:
    case CraftRecipeId::LimeDyeFromMix:
    case CraftRecipeId::GrayDyeFromMix:
    case CraftRecipeId::CyanDyeFromMix:
    case CraftRecipeId::PurpleDyeFromMix:
    case CraftRecipeId::BlackDyeFromInkSac:
    case CraftRecipeId::Bread:
    case CraftRecipeId::BrownDyeFromCocoa: // COCOA_RECIPES
    case CraftRecipeId::Cookie:
    case CraftRecipeId::DyeTerracottaOrange:
    case CraftRecipeId::DyeTerracottaYellow:
    case CraftRecipeId::DyeTerracottaWhite:
    case CraftRecipeId::DyeTerracottaRed:
    case CraftRecipeId::DyeTerracottaBrown:
    case CraftRecipeId::DyeTerracottaLightGray:
    case CraftRecipeId::DyeTerracottaMagenta:
    case CraftRecipeId::DyeTerracottaLightBlue:
    case CraftRecipeId::DyeTerracottaLime:
    case CraftRecipeId::DyeTerracottaPink:
    case CraftRecipeId::DyeTerracottaGray:
    case CraftRecipeId::DyeTerracottaCyan:
    case CraftRecipeId::DyeTerracottaPurple:
    case CraftRecipeId::DyeTerracottaBlue:
    case CraftRecipeId::DyeTerracottaGreen:
    case CraftRecipeId::DyeTerracottaBlack:
    case CraftRecipeId::CopperNuggetsFromIngot:
    case CraftRecipeId::CopperIngotFromNuggets:
    case CraftRecipeId::IronNuggetsFromIngot:
    case CraftRecipeId::IronIngotFromNuggets:
    case CraftRecipeId::Book:
    case CraftRecipeId::Paper:
    case CraftRecipeId::Arrow:
    case CraftRecipeId::GoldenApple:
    case CraftRecipeId::Count:
        return RecipeTab::Materials;

    case CraftRecipeId::Bow:
        return RecipeTab::Tools;
    default:
        return RecipeTab::Materials;
    }

    return RecipeTab::Materials;
}

const char* recipeTabName(int tab) {
    switch (static_cast<RecipeTab>(tab)) {
    case RecipeTab::All:
        return "All";
    case RecipeTab::Building:
        return "Building";
    case RecipeTab::Tools:
        return "Tools";
    case RecipeTab::Materials:
        return "Materials";
    }
    return "";
}

bool recipeIsCraftable(const Inventory& inventory, CraftRecipeId id, int gridSize) {
    return craftRecipeFitsGrid(id, gridSize) && canCraftRecipe(inventory, id);
}

bool recipeMatchesSearch(const CraftRecipe& recipe, const std::string& search) {
    if (search.empty())
        return true;

    std::string name = recipe.displayName;
    std::string needle = search;

    const auto lower = [](std::string& text) {
        std::transform(text.begin(), text.end(), text.begin(),
                       [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    };

    lower(name);
    lower(needle);

    return name.find(needle) != std::string::npos;
}

std::vector<CraftRecipeId> filteredRecipes(const RecipeBookState& book, const Inventory& inventory,
                                           int gridSize) {

    std::vector<CraftRecipeId> craftable;
    std::vector<CraftRecipeId> unavailable;

    for (std::size_t index = 0; index < craftRecipeCount(); ++index) {
        const CraftRecipeId id = static_cast<CraftRecipeId>(index);

        if (book.tab != static_cast<int>(RecipeTab::All) &&
            static_cast<int>(recipeTabOf(id)) != book.tab) {
            continue;
        }

        if (!recipeMatchesSearch(craftRecipeDefinition(id), book.search)) {
            continue;
        }

        if (recipeIsCraftable(inventory, id, gridSize)) {
            craftable.push_back(id);
        } else if (!book.craftableOnly) {
            unavailable.push_back(id);
        }
    }

    craftable.insert(craftable.end(), unavailable.begin(), unavailable.end());
    return craftable;
}

int recipePageCount(std::size_t recipeCount) {
    const int count = static_cast<int>(recipeCount);
    return std::max(1, (count + RecipesPerPage - 1) / RecipesPerPage);
}

void clampRecipePage(RecipeBookState& book, std::size_t recipeCount) {
    book.page = std::clamp(book.page, 0, recipePageCount(recipeCount) - 1);
}

bool appendSearchCharacter(RecipeBookState& book, unsigned int codepoint) {
    const bool allowed =
        codepoint == ' ' || (codepoint < 128 && std::isalnum(static_cast<int>(codepoint)) != 0);

    if (!allowed || book.search.size() >= RecipeSearchMaximumLength) {
        return false;
    }

    book.search.push_back(static_cast<char>(codepoint));
    book.page = 0;
    return true;
}

bool eraseSearchCharacter(RecipeBookState& book) {
    if (book.search.empty())
        return false;

    book.search.pop_back();
    book.page = 0;
    return true;
}
