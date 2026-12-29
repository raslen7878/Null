
#include "RecipeBook.hpp"

#include <algorithm>
#include <cctype>

namespace {

bool isRedstoneRecipe(const CraftRecipe& recipe) { // RECIPE_BOOK_UI
    const Block b = recipe.outputBlock;
    if (b != Block::Air) {
        return redstone::isRedstoneLever(b) || redstone::isRedstoneLamp(b) ||
               redstone::isRepeater(b) || redstone::isRedstoneTorch(b) ||
               redstone::isRedstoneButton(b) || redstone::isRedstonePressurePlate(b) ||
               redstone::isPiston(b) || redstone::isHopper(b) || redstone::isNoteBlock(b) ||
               redstone::isDaylightSensor(b) || redstone::isObserver(b) ||
               redstone::isCrafter(b) || redstone::isDispenser(b) || redstone::isTargetBlock(b) ||
               redstone::isComparator(b) || redstone::isTrappedChest(b) ||
               redstone::isTripwireHook(b) || redstone::isCopperBulb(b) || isRailBlock(b) ||
               b == Block::Tnt || b == Block::RedstoneBlock;
    }
    const CraftItem item = recipe.outputItem;
    return item == CraftItem::RedstoneDust || item == CraftItem::Comparator ||
           item == CraftItem::Hopper || item == CraftItem::Minecart ||
           item == CraftItem::ChestMinecart;
}

} // namespace

RecipeTab recipeTabOf(CraftRecipeId id) {
    const CraftRecipe& recipe = craftRecipeDefinition(id);
    if (recipe.outputTool != ToolType::None || recipe.outputArmor != ArmorType::None)
        return RecipeTab::Tools;
    if (isRedstoneRecipe(recipe))
        return RecipeTab::Redstone;
    if (recipe.outputBlock != Block::Air)
        return RecipeTab::Building;
    switch (recipe.outputItem) {
    case CraftItem::Bow:
    case CraftItem::Arrow:
    case CraftItem::Shield:
    case CraftItem::FlintAndSteel:
    case CraftItem::Bucket:
    case CraftItem::Clock:
    case CraftItem::Compass:
    case CraftItem::EmptyMap:
    case CraftItem::Saddle:
        return RecipeTab::Tools;
    case CraftItem::WoodenPlanks:
    case CraftItem::JunglePlanks:
    case CraftItem::AcaciaPlanks:
    case CraftItem::BirchPlanks:
    case CraftItem::DarkOakPlanks:
    case CraftItem::CraftingTable:
    case CraftItem::Chest:
    case CraftItem::Furnace:
    case CraftItem::Bed:
    case CraftItem::OakDoor:
        return RecipeTab::Building;
    default:
        return RecipeTab::Materials;
    }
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
    case RecipeTab::Redstone:
        return "Redstone";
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
