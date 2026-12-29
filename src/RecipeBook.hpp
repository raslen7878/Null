#pragma once

#include "Crafting.hpp"
#include "Inventory.hpp"

#include <cstddef>
#include <string>
#include <vector>

// Tabs shown at the top of the recipe book.
enum class RecipeTab : int { All = 0, Building = 1, Tools = 2, Materials = 3, Redstone = 4 };
// RECIPE_BOOK_UI: the tabs from top to bottom, in Minecraft's order.
constexpr int RecipeBookTabOrder[] = {0, 2, 1, 3, 4};

constexpr int RecipeBookTabCount = 5;
constexpr int RecipeBookColumns = 5;
constexpr int RecipeBookRows = 4;
constexpr int RecipesPerPage = RecipeBookColumns * RecipeBookRows;
constexpr std::size_t RecipeSearchMaximumLength = 24;

struct RecipeBookState {
    bool open{false};
    int tab{0};
    int page{0};
    bool craftableOnly{false};
    bool searchFocused{false};
    std::string search;
    int selected{-1}; // recipe whose ingredients are shown as a ghost in the grid

    void close() {
        open = false;
        searchFocused = false;
        selected = -1;
        page = 0;
    }
};

RecipeTab recipeTabOf(CraftRecipeId id);
const char* recipeTabName(int tab);
// Recipe fits the open grid and the inventory holds its ingredients and has room.
bool recipeIsCraftable(const Inventory& inventory, CraftRecipeId id, int gridSize);
bool recipeMatchesSearch(const CraftRecipe& recipe, const std::string& search);
// Recipes visible with the current tab / search / filter, craftable ones first.
std::vector<CraftRecipeId> filteredRecipes(const RecipeBookState& book, const Inventory& inventory,
                                           int gridSize);
int recipePageCount(std::size_t recipeCount);
void clampRecipePage(RecipeBookState& book, std::size_t recipeCount);
// Letters, digits and spaces only (all the UI font can draw); true when accepted.
bool appendSearchCharacter(RecipeBookState& book, unsigned int codepoint);
bool eraseSearchCharacter(RecipeBookState& book);
