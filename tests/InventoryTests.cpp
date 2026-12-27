#include "BlockInteraction.hpp"
#include "BlockBreakParticles.hpp"
#include "Crafting.hpp"
#include "DroppedItems.hpp"
#include "Furnace.hpp"
#include "HandRenderer.hpp"
#include "Inventory.hpp"
#include "InventorySave.hpp"
#include "InventoryUI.hpp"
#include "ImageAnalysis.hpp"
#include "RecipeBook.hpp"
#include "TextureAtlasLayout.hpp"
#include "World.hpp"

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <iostream>
#include <cstdint>
#include <string>
#include <thread>
#include <vector>

namespace {

class TemporaryDirectory {
public:
    TemporaryDirectory() {
        path = std::filesystem::temp_directory_path()
            / ("mini_voxel_inventory_" + std::to_string(
                std::chrono::steady_clock::now().time_since_epoch().count()));
        std::filesystem::create_directories(path);
    }
    ~TemporaryDirectory() {
        std::error_code ignored;
        std::filesystem::remove_all(path, ignored);
    }
    std::filesystem::path path;
};

bool expect(bool condition, const char* message) {
    if (!condition) std::cerr << "FAILED: " << message << '\n';
    return condition;
}

bool waitForChunk(World& world, int worldX, int worldZ) {
    for (int i = 0; i < 4000; ++i) {
        world.update(worldX, worldZ);
        if (world.isChunkLoadedAt(worldX, worldZ)) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(1));
    }
    return false;
}

void appendLegacy32(std::ofstream& output, std::uint32_t value) {
    for (unsigned shift = 0; shift < 32; shift += 8) {
        output.put(static_cast<char>((value >> shift) & 0xffU));
    }
}

bool writeLegacyInventory(const std::filesystem::path& directory) {
    std::filesystem::create_directories(directory);
    std::ofstream output(directory / "player_inventory.dat", std::ios::binary);
    const char magic[] = {'M', 'V', 'I', 'N', 'V', '0', '0', '1'};
    output.write(magic, sizeof(magic));
    appendLegacy32(output, 1);
    appendLegacy32(output, 4);
    for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
        output.put(static_cast<char>(slot == 2 ? Block::Stone : Block::Air));
        appendLegacy32(output, slot == 2 ? 23U : 0U);
    }
    output.put(static_cast<char>(Block::Air));
    appendLegacy32(output, 0);
    output.close();
    return static_cast<bool>(output);
}

bool writeToolInventoryV2(const std::filesystem::path& directory) {
    std::filesystem::create_directories(directory);
    std::ofstream output(directory / "player_inventory.dat", std::ios::binary);
    const char magic[] = {'M', 'V', 'I', 'N', 'V', '0', '0', '1'};
    output.write(magic, sizeof(magic));
    appendLegacy32(output, 2);
    appendLegacy32(output, 3);
    for (std::size_t slot = 0; slot < Inventory::SlotCount; ++slot) {
        const Block block = slot == 1 ? Block::Dirt : Block::Air;
        output.put(static_cast<char>(block));
        appendLegacy32(output, slot == 0 ? 1U : (slot == 1 ? 12U : 0U));
        output.put(static_cast<char>(slot == 0
            ? ToolType::WoodenPickaxe : ToolType::None));
        appendLegacy32(output, slot == 0 ? 31U : 0U);
    }
    output.put(static_cast<char>(Block::Air));
    appendLegacy32(output, 0);
    output.put(static_cast<char>(ToolType::None));
    appendLegacy32(output, 0);
    output.close();
    return static_cast<bool>(output);
}

std::vector<unsigned char> readBytes(const std::filesystem::path& path) {
    std::ifstream input(path, std::ios::binary);
    return {std::istreambuf_iterator<char>(input), std::istreambuf_iterator<char>()};
}

}

int main() {
    bool passed = true;
    TemporaryDirectory temporary;

    passed &= expect(static_cast<unsigned char>(Block::Air) == 0
                     && static_cast<unsigned char>(Block::Grass) == 1
                     && static_cast<unsigned char>(Block::Dirt) == 2
                     && static_cast<unsigned char>(Block::Stone) == 3
                     && static_cast<unsigned char>(Block::Sand) == 4
                     && static_cast<unsigned char>(Block::Wood) == 5
                     && static_cast<unsigned char>(Block::Leaves) == 6
                     && static_cast<unsigned char>(Block::Deepslate) == 7
                     && static_cast<unsigned char>(Block::CraftingTable) == 8,
                     "adding dropped items preserves the saved block ID assignments");
    Inventory inventory;
    passed &= expect(Inventory::isValidBlock(Block::Deepslate)
                     && Inventory::isValidBlock(Block::CraftingTable)
                     && Inventory::isValidBlock(Block::Composter)
                     && Inventory::isValidBlock(Block::ComposterReady)
                     && Inventory::isValidBlock(Block::Barrel)
                     && Inventory::isValidBlock(Block::BarrelOpen)
                     && composterLevel(Block::ComposterLevel3) == 3
                     && composterBlockForLevel(7) == Block::ComposterReady
                     && Inventory::isValidBlock(Block::Cactus)
                     && !Inventory::isValidBlock(Block::Air)
                     && !Inventory::isValidBlock(static_cast<Block>(99)),
                     "supported blocks are valid items while air and unknown IDs are not");
    passed &= expect(std::string(blockDisplayName(Block::Grass)) == "Grass Block"
                     && std::string(blockDisplayName(Block::Wood)) == "Wood"
                     && std::string(blockDisplayName(Block::Deepslate)) == "Deepslate"
                     && std::string(blockDisplayName(Block::CraftingTable)) == "Crafting Table"
                     && std::string(blockDisplayName(Block::ComposterReady)) == "Composter"
                     && std::string(blockDisplayName(Block::BarrelOpen)) == "Barrel"
                     && std::string(blockDisplayName(Block::Air)).empty()
                     && std::string(blockDisplayName(static_cast<Block>(99))) == "Unknown Item",
                     "block display names cover supported and invalid IDs safely");
    Inventory barrelInventory;
    passed &= expect(barrelInventory.add(Block::BarrelOpen, 1) == 0
                     && barrelInventory.count(Block::Barrel) == 1,
                     "open barrels return as placeable closed barrels");
    passed &= expect(std::string(craftItemDisplayName(CraftItem::WoodenPlanks))
                         == "Wooden Planks"
                     && std::string(craftItemDisplayName(CraftItem::Chest)) == "Chest"
                     && std::string(craftItemDisplayName(CraftItem::RottenFlesh))
                         == "Rotten Flesh"
                     && std::string(craftItemDisplayName(CraftItem::Apple)) == "Apple"
                     && std::string(craftItemDisplayName(CraftItem::Wheat)) == "Wheat"
                     && std::string(craftItemDisplayName(CraftItem::BoneMeal)) == "Bone Meal"
                     && std::string(craftItemDisplayName(CraftItem::Carrot)) == "Carrot"
                     && std::string(craftItemDisplayName(CraftItem::Potato)) == "Potato"
                     && std::string(craftItemDisplayName(CraftItem::Shield)) == "Shield"
                     && isValidCraftItem(CraftItem::FlintAndSteel)
                     && !isValidCraftItem(CraftItem::Count)
                     && std::string(craftItemDisplayName(static_cast<CraftItem>(99)))
                         == "Unknown Item",
                     "crafted item names safely cover supported and invalid IDs");
    passed &= expect(foodNutrition(CraftItem::Wheat) == 2
                     && foodNutrition(CraftItem::Carrot) == 3
                     && foodNutrition(CraftItem::Potato) == 1,
                     "harvested wheat, carrots, and potatoes are edible");
    const ToolDefinition* woodenPickaxe = toolDefinition(ToolType::WoodenPickaxe);
    const ToolDefinition* woodenAxe = toolDefinition(ToolType::WoodenAxe);

    Inventory planksRecipeInventory;
    planksRecipeInventory.add(Block::Wood, 1);
    passed &= expect(craftRecipe(planksRecipeInventory, CraftRecipeId::WoodenPlanks)
                     && planksRecipeInventory.count(Block::Wood) == 0
                     && planksRecipeInventory.count(CraftItem::WoodenPlanks) == 4,
                     "one wood log crafts exactly four wooden planks");
    passed &= expect(!craftRecipe(planksRecipeInventory, CraftRecipeId::WoodenPlanks)
                     && planksRecipeInventory.count(CraftItem::WoodenPlanks) == 4,
                     "repeated crafting without ingredients does not duplicate output");

    Inventory terracottaRecipeInventory;
    terracottaRecipeInventory.add(Block::Terracotta, 8);
    terracottaRecipeInventory.add(CraftItem::OrangeDye, 1);
    passed &= expect(craftRecipe(terracottaRecipeInventory, CraftRecipeId::DyeTerracottaOrange)
                     && terracottaRecipeInventory.count(Block::Terracotta) == 0
                     && terracottaRecipeInventory.count(Block::OrangeTerracotta) == 8
                     && terracottaRecipeInventory.count(CraftItem::OrangeDye) == 0,
                     "eight terracotta and orange dye craft eight orange terracotta");

    std::array<ItemStack, 9> terracottaDyeGrid{};
    terracottaDyeGrid[0] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[1] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[2] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[3] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[4] = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::OrangeDye};
    terracottaDyeGrid[5] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[6] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[7] = ItemStack{Block::Terracotta, 1};
    terracottaDyeGrid[8] = ItemStack{Block::Terracotta, 1};
    const ItemStack orangeTerracottaOutput = craftingGridResult(terracottaDyeGrid, 3);
    passed &= expect(orangeTerracottaOutput.type == Block::OrangeTerracotta
                     && orangeTerracottaOutput.count == 8,
                     "terracotta dye crafting grid returns eight colored blocks");

    struct TerracottaDyeTestCase {
        CraftRecipeId recipe;
        CraftItem dye;
        Block output;
    };
    constexpr std::array<TerracottaDyeTestCase, 10> additionalTerracottaRecipes{{
        {CraftRecipeId::DyeTerracottaMagenta, CraftItem::MagentaDye, Block::MagentaTerracotta},
        {CraftRecipeId::DyeTerracottaLightBlue, CraftItem::LightBlueDye, Block::LightBlueTerracotta},
        {CraftRecipeId::DyeTerracottaLime, CraftItem::LimeDye, Block::LimeTerracotta},
        {CraftRecipeId::DyeTerracottaPink, CraftItem::PinkDye, Block::PinkTerracotta},
        {CraftRecipeId::DyeTerracottaGray, CraftItem::GrayDye, Block::GrayTerracotta},
        {CraftRecipeId::DyeTerracottaCyan, CraftItem::CyanDye, Block::CyanTerracotta},
        {CraftRecipeId::DyeTerracottaPurple, CraftItem::PurpleDye, Block::PurpleTerracotta},
        {CraftRecipeId::DyeTerracottaBlue, CraftItem::BlueDye, Block::BlueTerracotta},
        {CraftRecipeId::DyeTerracottaGreen, CraftItem::GreenDye, Block::GreenTerracotta},
        {CraftRecipeId::DyeTerracottaBlack, CraftItem::BlackDye, Block::BlackTerracotta}
    }};
    bool allAdditionalTerracottaRecipesWork = true;
    for (const TerracottaDyeTestCase& testCase : additionalTerracottaRecipes) {
        Inventory inventory;
        inventory.add(Block::Terracotta, 8);
        inventory.add(testCase.dye, 1);
        allAdditionalTerracottaRecipesWork =
            craftRecipe(inventory, testCase.recipe)
            && inventory.count(testCase.output) == 8
            && inventory.count(Block::Terracotta) == 0
            && inventory.count(testCase.dye) == 0
            && allAdditionalTerracottaRecipesWork;
    }
    passed &= expect(allAdditionalTerracottaRecipesWork,
                     "the ten additional terracotta dye recipes craft all color variants");

    Inventory newRecipeInventory;
    newRecipeInventory.add(CraftItem::WoodenPlanks, 6);
    newRecipeInventory.add(CraftItem::IronIngot, 1);
    passed &= expect(craftRecipe(newRecipeInventory, CraftRecipeId::Shield)
                     && newRecipeInventory.count(CraftItem::Shield) == 1
                     && newRecipeInventory.count(CraftItem::WoodenPlanks) == 0
                     && newRecipeInventory.count(CraftItem::IronIngot) == 0,
                     "six planks and an iron ingot craft one shield");

    newRecipeInventory.add(CraftItem::Wool, 3);
    newRecipeInventory.add(CraftItem::WoodenPlanks, 3);
    passed &= expect(craftRecipe(newRecipeInventory, CraftRecipeId::Bed)
                     && newRecipeInventory.count(CraftItem::Bed) == 1
                     && newRecipeInventory.count(CraftItem::Wool) == 0
                     && newRecipeInventory.count(CraftItem::WoodenPlanks) == 0,
                     "three wool and three planks craft one bed");

    newRecipeInventory.add(CraftItem::Flint, 1);
    newRecipeInventory.add(CraftItem::IronIngot, 1);
    passed &= expect(craftRecipe(newRecipeInventory, CraftRecipeId::FlintAndSteel)
                     && newRecipeInventory.count(CraftItem::FlintAndSteel) == 1
                     && newRecipeInventory.count(CraftItem::Flint) == 0
                     && newRecipeInventory.count(CraftItem::IronIngot) == 0,
                     "flint and an iron ingot craft flint and steel");

    Inventory recipeGridInventory;
    recipeGridInventory.add(CraftItem::WoodenPlanks, 6);
    recipeGridInventory.add(CraftItem::IronIngot, 1);
    const ItemStack shieldStack{Block::Air, 1, ToolType::None, 0, CraftItem::Shield};
    const HandRenderer::Call shieldCall = HandRenderer::buildCall(
        shieldStack, 0.0f, 1.0f, false, 64.0f, 64.0f, false, true);
    bool shieldUvValid = shieldCall.kind == HandRenderer::Kind::Shield
        && shieldCall.vertices.size() == 210;
    for (std::size_t vertex = 0; shieldUvValid
         && vertex + 9 < shieldCall.vertices.size(); vertex += 10) {
        const float u = shieldCall.vertices[vertex + 3];
        const float v = shieldCall.vertices[vertex + 4];
        shieldUvValid = u >= 0.0f && u <= 22.0f / 64.0f
            && v >= 0.0f && v <= 23.0f / 64.0f;
    }
    passed &= expect(shieldUvValid
                     && HandRenderer::buildCall(
                         shieldStack, 0.0f, 1.0f, false, 64.0f, 64.0f)
                            .kind == HandRenderer::Kind::Sprite,
                     "held shield displays only its front face with a flat-icon fallback");
    const ItemStack woolStack{Block::Air, 1, ToolType::None, 0, CraftItem::Wool};
    const HandRenderer::Call woolCall = HandRenderer::buildCall(
        woolStack, 0.0f, 1.0f, false, 64.0f, 64.0f);
    passed &= expect(woolCall.kind == HandRenderer::Kind::WoolBlock
                     && woolCall.vertices.size() == 360,
                     "held wool is rendered as a textured 3D cube");
    std::array<ItemStack, 9> recipeGrid{};
    passed &= expect(prepareCraftingRecipe(recipeGridInventory, recipeGrid,
                                           CraftRecipeId::Shield, 3)
                     && craftingGridResult(recipeGrid, 3).craftItem == CraftItem::Shield
                     && craftFromGrid(recipeGridInventory, recipeGrid, 3)
                     && recipeGridInventory.count(CraftItem::Shield) == 1,
                     "shield recipe-book layout crafts through the 3x3 grid");
    recipeGridInventory.add(CraftItem::Wool, 3);
    recipeGridInventory.add(CraftItem::WoodenPlanks, 3);
    recipeGrid = {};
    passed &= expect(prepareCraftingRecipe(recipeGridInventory, recipeGrid,
                                           CraftRecipeId::Bed, 3)
                     && craftingGridResult(recipeGrid, 3).craftItem == CraftItem::Bed
                     && craftFromGrid(recipeGridInventory, recipeGrid, 3)
                     && recipeGridInventory.count(CraftItem::Bed) == 1,
                     "bed recipe-book layout crafts through the 3x3 grid");
    recipeGridInventory.add(CraftItem::Flint, 1);
    recipeGridInventory.add(CraftItem::IronIngot, 1);
    recipeGrid = {};
    passed &= expect(prepareCraftingRecipe(recipeGridInventory, recipeGrid,
                                           CraftRecipeId::FlintAndSteel, 2)
                     && craftingGridResult(recipeGrid, 2).craftItem == CraftItem::FlintAndSteel
                     && craftFromGrid(recipeGridInventory, recipeGrid, 2)
                     && recipeGridInventory.count(CraftItem::FlintAndSteel) == 1,
                     "flint and steel recipe-book layout crafts through the 2x2 grid");

    std::array<ItemStack, 9> plankGrid{};
    plankGrid[0] = {Block::Wood, 1};
    Inventory gridRecipeInventory;
    passed &= expect(craftingGridResult(plankGrid, 2).craftItem
                         == CraftItem::WoodenPlanks
                     && craftFromGrid(gridRecipeInventory, plankGrid, 2)
                     && gridRecipeInventory.count(CraftItem::WoodenPlanks) == 4
                     && plankGrid[0].empty(),
                     "2x2 wood recipe outputs four planks and consumes one log");
    std::array<ItemStack, 9> sticksGrid{};
    sticksGrid[0] = {Block::Air, 1, ToolType::None, 0, CraftItem::WoodenPlanks};
    sticksGrid[2] = sticksGrid[0];
    passed &= expect(craftingGridResult(sticksGrid, 2).craftItem == CraftItem::Stick
                     && craftingGridResult(sticksGrid, 2).count == 4,
                     "vertical plank recipe produces four sticks in the 2x2 grid");
    std::array<ItemStack, 9> tableGrid{};
    for (int index = 0; index < 4; ++index) {
        tableGrid[static_cast<std::size_t>(index)] = sticksGrid[0];
    }
    passed &= expect(craftingGridResult(tableGrid, 2).craftItem
                         == CraftItem::CraftingTable,
                     "a 2x2 plank square produces a crafting table");
    std::array<ItemStack, 9> chestGrid{};
    for (int index = 0; index < 9; ++index) {
        if (index != 4) chestGrid[static_cast<std::size_t>(index)] = sticksGrid[0];
    }
    passed &= expect(craftingGridResult(chestGrid, 3).craftItem == CraftItem::Chest,
                     "eight planks around the center produce a chest in 3x3");
    std::array<ItemStack, 9> pickaxeGrid{};
    for (int index : {0, 1, 2}) pickaxeGrid[static_cast<std::size_t>(index)] = sticksGrid[0];
    for (int index : {4, 7}) {
        pickaxeGrid[static_cast<std::size_t>(index)] =
            {Block::Air, 1, ToolType::None, 0, CraftItem::Stick};
    }
    passed &= expect(craftingGridResult(pickaxeGrid, 3).tool == ToolType::WoodenPickaxe,
                     "wooden pickaxe recipe is available in the 3x3 grid");
    std::array<ItemStack, 9> axeGrid{};
    for (int index : {0, 1, 3}) axeGrid[static_cast<std::size_t>(index)] = sticksGrid[0];
    for (int index : {4, 7}) {
        axeGrid[static_cast<std::size_t>(index)] =
            {Block::Air, 1, ToolType::None, 0, CraftItem::Stick};
    }
    passed &= expect(craftingGridResult(axeGrid, 3).tool == ToolType::WoodenAxe,
                     "wooden axe recipe is available in the 3x3 grid");
    Inventory preparedInventory;
    preparedInventory.add(Block::Wood, 1);
    std::array<ItemStack, 9> preparedGrid{};
    passed &= expect(prepareCraftingRecipe(preparedInventory, preparedGrid,
                                           CraftRecipeId::WoodenPlanks, 2)
                     && preparedInventory.count(Block::Wood) == 0
                     && preparedGrid[0].type == Block::Wood
                     && preparedInventory.count(Block::Wood)
                         + preparedGrid[0].count == 1
                     && craftingGridMatchesRecipe(preparedGrid, 2,
                                                  CraftRecipeId::WoodenPlanks)
                     && craftingGridResult(preparedGrid, 2).count == 4
                     && craftFromGrid(preparedInventory, preparedGrid, 2)
                     && preparedInventory.count(CraftItem::WoodenPlanks) == 4,
                     "recipe selection moves but does not consume ingredients before crafting");
    bool allRecipeGuidesWork = true;
    for (std::size_t index = 0; index < craftRecipeCount(); ++index) {
        const auto id = static_cast<CraftRecipeId>(index);
        const CraftRecipe& recipe = craftRecipeDefinition(id);
        const int gridSize = craftRecipeFitsGrid(id, 2) ? 2 : 3;
        Inventory recipeInventory;
        const auto addIngredient = [&recipeInventory](const RecipeIngredient& ingredient) {
            if (ingredient.quantity <= 0) return;
            if (ingredient.craftItem != CraftItem::None) {
                recipeInventory.add(ingredient.craftItem, ingredient.quantity);
            } else {
                recipeInventory.add(ingredient.block, ingredient.quantity);
            }
        };
        addIngredient(recipe.first);
        addIngredient(recipe.second);
        std::array<ItemStack, 9> recipeGrid{};
        const bool prepared = prepareCraftingRecipe(recipeInventory, recipeGrid, id, gridSize);
        const bool matched = prepared
            && craftingGridMatchesRecipe(recipeGrid, gridSize, id);
        const bool hasResult = matched && !craftingGridResult(recipeGrid, gridSize).empty();
        const bool crafted = hasResult
            && craftFromGrid(recipeInventory, recipeGrid, gridSize);
        bool guideWorks = crafted;
        if (recipe.outputTool != ToolType::None) {
            guideWorks = guideWorks
                && recipeInventory.slot(0).tool == recipe.outputTool
                && recipeInventory.slot(0).count == 1;
        } else if (recipe.outputArmor != ArmorType::None) {
            guideWorks = guideWorks
                && recipeInventory.slot(0).armor == recipe.outputArmor;
        } else if (recipe.outputBlock != Block::Air) {
            guideWorks = guideWorks
                && recipeInventory.count(recipe.outputBlock) == recipe.outputQuantity;
        } else {
            guideWorks = guideWorks
                && recipeInventory.count(recipe.outputItem) == recipe.outputQuantity;
        }
        if (!guideWorks) std::cerr << "Recipe guide failed: " << recipe.displayName << '\n';
        allRecipeGuidesWork &= guideWorks;
    }
    passed &= expect(allRecipeGuidesWork,
                     "all recipes populate, match, and craft their real grid patterns");
    Inventory unavailableRecipeInventory;
    unavailableRecipeInventory.add(CraftItem::WoodenPlanks, 3);
    std::array<ItemStack, 9> unavailableRecipeGrid{};
    unavailableRecipeGrid[0] = {Block::Dirt, 2};
    const auto unchangedUnavailableGrid = unavailableRecipeGrid;
    const bool preparedUnavailableRecipe = prepareCraftingRecipe(
        unavailableRecipeInventory, unavailableRecipeGrid,
        CraftRecipeId::CraftingTable, 2);
    passed &= expect(!preparedUnavailableRecipe,
                     "recipe preparation fails when ingredients are insufficient");
    passed &= expect(unavailableRecipeInventory.count(CraftItem::WoodenPlanks) == 3
                     && unavailableRecipeGrid[0].type == Block::Dirt
                     && unavailableRecipeGrid[0].count == 2
                     && std::equal(unavailableRecipeGrid.begin(), unavailableRecipeGrid.end(),
                                   unchangedUnavailableGrid.begin(),
                                   [](const ItemStack& left, const ItemStack& right) {
                                       return left.type == right.type
                                           && left.count == right.count
                                           && left.tool == right.tool
                                           && left.durability == right.durability
                                           && left.craftItem == right.craftItem;
                                   }),
                     "a failed recipe selection preserves inventory and existing grid");
    Inventory fullCraftInventory;
    fullCraftInventory.add(Block::Dirt,
                           static_cast<int>(Inventory::SlotCount)
                               * Inventory::MaximumStackSize);
    std::array<ItemStack, 9> blockedOutputGrid{};
    blockedOutputGrid[0] = {Block::Wood, 1};
    passed &= expect(!craftFromGrid(fullCraftInventory, blockedOutputGrid, 2)
                     && blockedOutputGrid[0].count == 1
                     && fullCraftInventory.count(Block::Wood) == 0,
                     "a full inventory rejects crafting without consuming grid inputs");

    Inventory sticksRecipeInventory;
    sticksRecipeInventory.add(CraftItem::WoodenPlanks, 2);
    passed &= expect(craftRecipe(sticksRecipeInventory, CraftRecipeId::Sticks)
                     && sticksRecipeInventory.count(CraftItem::WoodenPlanks) == 0
                     && sticksRecipeInventory.count(CraftItem::Stick) == 4,
                     "two planks craft exactly four sticks");

    Inventory tableRecipeInventory;
    tableRecipeInventory.add(CraftItem::WoodenPlanks, 5);
    passed &= expect(craftRecipe(tableRecipeInventory, CraftRecipeId::CraftingTable)
                     && tableRecipeInventory.count(CraftItem::WoodenPlanks) == 1
                     && tableRecipeInventory.count(CraftItem::CraftingTable) == 1,
                     "four planks craft one crafting table and consume only four");

    Inventory chestRecipeInventory;
    chestRecipeInventory.add(CraftItem::WoodenPlanks, 8);
    passed &= expect(craftRecipe(chestRecipeInventory, CraftRecipeId::Chest)
                     && chestRecipeInventory.count(CraftItem::WoodenPlanks) == 0
                     && chestRecipeInventory.count(CraftItem::Chest) == 1,
                     "eight planks craft exactly one chest");

    Inventory pickaxeRecipeInventory;
    pickaxeRecipeInventory.add(CraftItem::WoodenPlanks, 3);
    pickaxeRecipeInventory.add(CraftItem::Stick, 2);
    passed &= expect(craftRecipe(pickaxeRecipeInventory, CraftRecipeId::WoodenPickaxe)
                     && pickaxeRecipeInventory.count(CraftItem::WoodenPlanks) == 0
                     && pickaxeRecipeInventory.count(CraftItem::Stick) == 0
                     && pickaxeRecipeInventory.slot(0).tool == ToolType::WoodenPickaxe
                     && pickaxeRecipeInventory.slot(0).durability
                         == woodenPickaxe->maximumDurability,
                     "three planks and two sticks craft one full-durability pickaxe");
    Inventory axeRecipeInventory;
    axeRecipeInventory.add(CraftItem::WoodenPlanks, 3);
    axeRecipeInventory.add(CraftItem::Stick, 2);
    passed &= expect(craftRecipe(axeRecipeInventory, CraftRecipeId::WoodenAxe)
                     && axeRecipeInventory.slot(0).tool == ToolType::WoodenAxe
                     && axeRecipeInventory.slot(0).durability
                         == woodenAxe->maximumDurability,
                     "three planks and two sticks craft one full-durability axe");

    Inventory missingRecipeInventory;
    missingRecipeInventory.add(CraftItem::WoodenPlanks, 2);
    passed &= expect(!craftRecipe(missingRecipeInventory, CraftRecipeId::WoodenAxe)
                     && missingRecipeInventory.count(CraftItem::WoodenPlanks) == 2
                     && missingRecipeInventory.count(CraftItem::Stick) == 0,
                     "missing ingredients cause an unchanged failed craft");
    Inventory fullRecipeInventory;
    for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
        fullRecipeInventory.setSlot(i, {Block::Stone, Inventory::MaximumStackSize});
    }
    fullRecipeInventory.setSlot(0, {Block::Air, 64, ToolType::None, 0,
                                    CraftItem::WoodenPlanks});
    fullRecipeInventory.setSlot(1, {Block::Air, 64, ToolType::None, 0,
                                    CraftItem::Stick});
    passed &= expect(!canCraftRecipe(fullRecipeInventory, CraftRecipeId::WoodenPickaxe)
                     && !craftRecipe(fullRecipeInventory, CraftRecipeId::WoodenPickaxe)
                     && fullRecipeInventory.count(CraftItem::WoodenPlanks) == 64
                     && fullRecipeInventory.count(CraftItem::Stick) == 64,
                     "crafting fails atomically when a non-stackable tool output has no room");
    Inventory fullStackOutput;
    for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
        fullStackOutput.setSlot(i, {Block::Stone, Inventory::MaximumStackSize});
    }
    fullStackOutput.setSlot(0, {Block::Wood, 64});
    fullStackOutput.setSlot(1, {Block::Air, 64, ToolType::None, 0,
                                CraftItem::WoodenPlanks});
    passed &= expect(!craftRecipe(fullStackOutput, CraftRecipeId::WoodenPlanks)
                     && fullStackOutput.count(Block::Wood) == 64
                     && fullStackOutput.count(CraftItem::WoodenPlanks) == 64,
                     "full matching output stacks fail without consuming ingredients");
    Inventory compatibleOutput;
    compatibleOutput.add(CraftItem::WoodenPlanks, 62);
    compatibleOutput.add(Block::Wood, 1);
    passed &= expect(craftRecipe(compatibleOutput, CraftRecipeId::WoodenPlanks)
                     && compatibleOutput.count(CraftItem::WoodenPlanks) == 66
                     && compatibleOutput.slot(0).craftItem == CraftItem::WoodenPlanks
                     && compatibleOutput.slot(0).count == 64
                     && compatibleOutput.slot(1).count == 2,
                     "craft output fills a compatible stack before using another slot");
    Inventory craftedStacking;
    passed &= expect(craftedStacking.add(CraftItem::WoodenPlanks, 65) == 0
                     && craftedStacking.slot(0).craftItem == CraftItem::WoodenPlanks
                     && craftedStacking.slot(0).count == 64
                     && craftedStacking.slot(1).craftItem == CraftItem::WoodenPlanks
                     && craftedStacking.slot(1).count == 1
                     && craftedStacking.transfer(1, 2)
                     && craftedStacking.slot(2).craftItem == CraftItem::WoodenPlanks
                     && craftedStacking.slot(2).count == 1,
                     "crafted items stack and transfer without becoming block IDs");
    passed &= expect(woodenPickaxe != nullptr && woodenAxe != nullptr
                     && woodenPickaxe->maximumDurability == 59
                     && woodenAxe->maximumDurability == 59
                     && woodenPickaxe->miningSpeedMultiplier > 1.0f
                     && woodenAxe->miningSpeedMultiplier > 1.0f,
                     "wooden tools have centralized durability and speed definitions");
    passed &= expect(toolCanMine(ToolType::WoodenPickaxe, Block::Stone)
                     && toolCanMine(ToolType::WoodenPickaxe, Block::Deepslate)
                     && !toolCanMine(ToolType::WoodenAxe, Block::Stone)
                     && toolCanMine(ToolType::WoodenAxe, Block::Wood)
                     && !toolCanMine(ToolType::WoodenPickaxe, Block::Wood),
                     "tools apply only to their declared block categories");
    passed &= expect(blockMiningDuration(Block::Stone, ToolType::WoodenPickaxe)
                         < blockMiningDuration(Block::Stone, ToolType::None)
                     && blockMiningDuration(Block::Wood, ToolType::WoodenAxe)
                         < blockMiningDuration(Block::Wood, ToolType::None)
                     && blockMiningDuration(Block::Wood, ToolType::WoodenPickaxe)
                         == blockMiningDuration(Block::Wood, ToolType::None),
                     "mining speed improves applicable blocks only");
    MiningProgress miningProgress;
    passed &= expect(!miningProgress.advance(0.05f, 2, 4, 6, Block::Stone, 27,
                                               ToolType::WoodenPickaxe)
                     && miningProgress.progress() > 0.0f
                     && !miningProgress.advance(0.05f, 2, 4, 6, Block::Stone, 27,
                                                ToolType::WoodenPickaxe),
                     "mining progress completes according to one tool speed multiplier");
    bool miningComplete = false;
    const int remainingMiningSteps = static_cast<int>(std::ceil(
        blockMiningDuration(Block::Stone, ToolType::WoodenPickaxe) / 0.05f));
    for (int i = 0; i < remainingMiningSteps; ++i) {
        miningComplete = miningProgress.advance(0.05f, 2, 4, 6, Block::Stone, 27,
                                                 ToolType::WoodenPickaxe);
        if (miningComplete) break;
    }
    passed &= expect(miningComplete,
                     "applicable tool mining completes after its configured duration");
    passed &= expect(!miningProgress.advance(0.05f, 2, 4, 6, Block::Stone, 27,
                                               ToolType::None)
                     && miningProgress.progress() > 0.0f,
                     "changing the selected tool resets mining progress");
    passed &= expect(shouldDisplayStackCount(2)
                     && shouldDisplayStackCount(64)
                     && !shouldDisplayStackCount(1)
                     && !shouldDisplayStackCount(0),
                     "stack count visibility follows the greater-than-one rule");
    InventoryUI ui;
    // At 960x540 the GUI scale is 2, so the 176x166 panel sits at (304, 104).
    passed &= expect(ui.slotAt(960, 540, 320.0, 518.0, false) == 27
                     && ui.slotAt(960, 540, 336.0, 288.0, true) == 0
                     && ui.slotAt(960, 540, 336.0, 324.0, true) == 9
                     && ui.slotAt(960, 540, 624.0, 360.0, true) == 26
                     && ui.slotAt(960, 540, 336.0, 404.0, true) == 27
                     && ui.slotAt(960, 540, 10.0, 10.0, true) == -1,
                     "UI pointer coordinates map to the correct hotbar and inventory slots");
    passed &= expect(ui.slotAt(320, 180, 88.0, 99.0, true) == 0,
                     "small inventory slot hit testing uses the visible panel");
    passed &= expect(ui.slotAt(320, 180, 88.0, 157.0, true) == 27,
                     "small inventory hotbar slot hit testing uses the visible panel");
    passed &= expect(ui.slotAt(320, 180, 80.0, 169.0, false) == 27,
                     "inventory and hotbar slot layout scales with a smaller framebuffer");
    passed &= expect(ui.craftingSlotAt(960, 540, 516.0, 156.0, true, false, 2) == 0
                     && ui.craftingSlotAt(960, 540, 452.0, 226.0, false, true, 3) == 8
                     && ui.craftingOutputAt(960, 540, 628.0, 176.0, 2)
                     && ui.craftingOutputAt(960, 540, 568.0, 190.0, 3),
                     "2x2 inventory and 3x3 table grids map input and output slots");
    passed &= expect(ui.craftingSlotAt(320, 180, 178.0, 33.0, true, false, 2) == 0
                     && ui.craftingOutputAt(320, 180, 234.0, 43.0, 2),
                     "crafting grid remains clickable in a small framebuffer");
    bool recipeBookOpen = false;
    passed &= expect(ui.toggleRecipeBookButtonAt(
                         960, 540, 532.0, 244.0, 2, recipeBookOpen)
                         && recipeBookOpen
                         && !ui.toggleRecipeBookButtonAt(
                             960, 540, 532.0, 244.0, 2, recipeBookOpen)
                         && ui.toggleRecipeBookButtonAt(
                             960, 540, 681.0, 244.0, 2, recipeBookOpen)
                         && !recipeBookOpen
                         && !ui.toggleRecipeBookButtonAt(
                             960, 540, 250.0, 114.0, 2, recipeBookOpen),
                     "the recipe book button follows the panel when the book shifts it");
    // With the book open the pair is centred: book at x=155, panel at x=453 (scale 2).
    passed &= expect(ui.slotAt(960, 540, 485.0, 288.0, true, true) == 0
                     && ui.slotAt(960, 540, 336.0, 288.0, true, true) == -1
                     && ui.craftingSlotAt(960, 540, 665.0, 156.0, true, false, 2, true) == 0
                     && ui.panelContains(960, 540, 200.0, 300.0, true)
                     && !ui.panelContains(960, 540, 100.0, 300.0, true)
                     && ui.panelContains(960, 540, 320.0, 300.0, false),
                     "the inventory panel shifts right while the recipe book is open");
    passed &= expect(ui.recipeTabAt(960, 540, 200.0, 132.0, true) == 0
                     && ui.recipeTabAt(960, 540, 268.0, 132.0, true) == 1
                     && ui.recipeTabAt(960, 540, 404.0, 132.0, true) == 3
                     && ui.recipeTabAt(960, 540, 200.0, 132.0, false) == -1
                     && ui.recipeSearchBoxAt(960, 540, 265.0, 174.0, true)
                     && ui.recipeFilterButtonAt(960, 540, 401.0, 174.0, true)
                     && !ui.recipeFilterButtonAt(960, 540, 401.0, 174.0, false),
                     "recipe book tabs, search box and filter button hit-test");
    passed &= expect(ui.recipeAt(960, 540, 202.0, 221.0, true, 6, 0) == 0
                     && ui.recipeAt(960, 540, 252.0, 221.0, true, 6, 0) == 1
                     && ui.recipeAt(960, 540, 202.0, 221.0, true, 6, 1) == -1
                     && ui.recipeAt(960, 540, 202.0, 221.0, false, 6, 0) == -1
                     && ui.recipePageButtonAt(960, 540, 239.0, 417.0, true, 2, 1) == -1
                     && ui.recipePageButtonAt(960, 540, 353.0, 417.0, true, 2, 0) == 1
                     && ui.recipePageButtonAt(960, 540, 353.0, 417.0, true, 1, 0) == 0
                     && ui.recipePageButtonAt(960, 540, 227.0, 417.0, true, 2, 0) == 0,
                     "recipe slots map to list indices and page arrows respect the page range");
    passed &= expect(Chunk::textureForBlock(Block::Stone,
                                            static_cast<int>(BlockFace::Top))
                         == TextureTile::Stone
                     && Chunk::textureForBlock(Block::Grass,
                                               static_cast<int>(BlockFace::Top))
                         == TextureTile::GrassTop
                     && Chunk::textureForBlock(Block::Grass,
                                               static_cast<int>(BlockFace::Bottom))
                         == TextureTile::Dirt
                     && Chunk::textureForBlock(Block::Grass,
                                               static_cast<int>(BlockFace::Left))
                         == TextureTile::GrassSide
                     && Chunk::textureForBlock(Block::Wood,
                                               static_cast<int>(BlockFace::Top))
                         == TextureTile::WoodTop
                     && Chunk::textureForBlock(Block::Wood,
                                               static_cast<int>(BlockFace::Front))
                         == TextureTile::WoodSide
                     && Chunk::textureForBlock(Block::CraftingTable,
                                               static_cast<int>(BlockFace::Top))
                         == TextureTile::CraftingTableTop
                     && Chunk::textureForBlock(Block::CraftingTable,
                                               static_cast<int>(BlockFace::Front))
                         == TextureTile::CraftingTableFront
                     && Chunk::textureForBlock(Block::CraftingTable,
                                               static_cast<int>(BlockFace::Back))
                         == TextureTile::CraftingTableSide
                     && Chunk::textureForBlock(Block::CraftingTable,
                                               static_cast<int>(BlockFace::Left))
                         == TextureTile::CraftingTableSide
                     && Chunk::textureForBlock(Block::CraftingTable,
                                               static_cast<int>(BlockFace::Bottom))
                         == TextureTile::CraftingTableSide
                     && Chunk::textureForBlock(Block::Deepslate,
                                               static_cast<int>(BlockFace::Top))
                         == TextureTile::Deepslate
                     && Chunk::textureForBlock(Block::DirtPath,
                                               static_cast<int>(BlockFace::Top))
                         == TextureTile::DirtPath
                     && Chunk::textureForBlock(Block::DirtPath,
                                               static_cast<int>(BlockFace::Left))
                         == TextureTile::Dirt
                     && Chunk::textureForBlock(Block::Cactus,
                                               static_cast<int>(BlockFace::Top))
                         == TextureTile::CactusTop
                     && Chunk::textureForBlock(Block::Cactus,
                                               static_cast<int>(BlockFace::Bottom))
                         == TextureTile::CactusBottom
                     && Chunk::textureForBlock(Block::Cactus,
                                               static_cast<int>(BlockFace::Front))
                         == TextureTile::CactusSide
                     && static_cast<int>(TextureTile::GrassTop) == 0
                     && static_cast<int>(TextureTile::GrassSide) == 1
                     && static_cast<int>(TextureTile::Dirt) == 2
                     && static_cast<int>(TextureTile::Stone) == 3
                     && static_cast<int>(TextureTile::Sand) == 4
                     && static_cast<int>(TextureTile::WoodSide) == 5
                     && static_cast<int>(TextureTile::WoodTop) == 6
                     && static_cast<int>(TextureTile::Leaves) == 7
                     && static_cast<int>(TextureTile::Deepslate) == 8
                     && static_cast<int>(TextureTile::CraftingTableTop) == 9
                     && static_cast<int>(TextureTile::CraftingTableSide) == 10
                     && static_cast<int>(TextureTile::CraftingTableFront) == 11
                     && TextureAtlasLayout::BlockWidth == 120
                     && TextureAtlasLayout::BlockHeight == 460
                     && TextureAtlasLayout::UiWidth == 132
                     && TextureAtlasLayout::UiHeight == 264
                     && static_cast<int>(TextureTile::DirtPath) == 35
                     && static_cast<int>(TextureTile::CactusSide) == 36
                     && static_cast<int>(TextureTile::CactusTop) == 37
                     && static_cast<int>(TextureTile::CactusBottom) == 38,
                     "block faces retain their atlas tile order and independent atlas dimensions");

    passed &= expect(static_cast<unsigned char>(Block::JungleLog) == 9
                     && static_cast<unsigned char>(Block::JungleLeaves) == 10
                     && static_cast<unsigned char>(Block::AcaciaLog) == 11
                     && static_cast<unsigned char>(Block::AcaciaLeaves) == 12
                     && Inventory::isValidBlock(Block::JungleLog)
                     && Inventory::isValidBlock(Block::AcaciaLeaves)
                     && Inventory::isValidBlock(Block::Cactus)
                     && std::string(blockDisplayName(Block::JungleLog)) == "Jungle Log"
                     && std::string(blockDisplayName(Block::AcaciaLeaves)) == "Acacia Leaves"
                     && std::string(blockDisplayName(Block::Cactus)) == "Cactus"
                     && std::string(craftItemDisplayName(CraftItem::AcaciaPlanks)) == "Acacia Planks",
                     "jungle and acacia wood are valid, named items");
    passed &= expect(Chunk::textureForBlock(Block::JungleLog, static_cast<int>(BlockFace::Top))
                         == TextureTile::JungleLogTop
                     && Chunk::textureForBlock(Block::JungleLog, static_cast<int>(BlockFace::Left))
                         == TextureTile::JungleLogSide
                     && Chunk::textureForBlock(Block::AcaciaLog, static_cast<int>(BlockFace::Bottom))
                         == TextureTile::AcaciaLogTop
                     && Chunk::textureForBlock(Block::AcaciaLog, static_cast<int>(BlockFace::Front))
                         == TextureTile::AcaciaLogSide
                     && Chunk::textureForBlock(Block::JungleLeaves, static_cast<int>(BlockFace::Top))
                         == TextureTile::JungleLeaves
                     && Chunk::textureForBlock(Block::AcaciaLeaves, static_cast<int>(BlockFace::Left))
                         == TextureTile::AcaciaLeaves
                     && static_cast<int>(TextureTile::AcaciaLeaves) == 17,
                     "the new wood faces map to their own atlas tiles");
    {
        const ItemStack jungleLogStack{Block::JungleLog, 1};
        passed &= expect(blockCategory(Block::JungleLog) == BlockCategory::Wood
                         && blockCategory(Block::AcaciaLog) == BlockCategory::Wood
                         && toolCanMine(ToolType::WoodenAxe, Block::AcaciaLog)
                         && !toolCanMine(ToolType::WoodenPickaxe, Block::JungleLog)
                         && blockMiningDuration(Block::JungleLog, ToolType::None)
                             == blockMiningDuration(Block::Wood, ToolType::None)
                         && jungleLogStack.type == Block::JungleLog,
                         "jungle and acacia logs behave like oak wood for tools");

        Inventory woodInventory;
        woodInventory.add(Block::JungleLog, 1);
        woodInventory.add(Block::AcaciaLog, 2);
        passed &= expect(canCraftRecipe(woodInventory, CraftRecipeId::JunglePlanks)
                         && craftRecipe(woodInventory, CraftRecipeId::JunglePlanks)
                         && woodInventory.count(CraftItem::JunglePlanks) == 4
                         && woodInventory.count(Block::JungleLog) == 0
                         && !canCraftRecipe(woodInventory, CraftRecipeId::JunglePlanks)
                         && craftRecipe(woodInventory, CraftRecipeId::AcaciaPlanks)
                         && woodInventory.count(CraftItem::AcaciaPlanks) == 4
                         && woodInventory.count(CraftItem::WoodenPlanks) == 0,
                         "each log kind crafts into its own planks");

        std::array<ItemStack, 9> mixedSticks{};
        mixedSticks[0] = {Block::Air, 1, ToolType::None, 0, CraftItem::JunglePlanks};
        mixedSticks[2] = {Block::Air, 1, ToolType::None, 0, CraftItem::AcaciaPlanks};
        std::array<ItemStack, 9> mixedTable{};
        mixedTable[0] = {Block::Air, 1, ToolType::None, 0, CraftItem::JunglePlanks};
        mixedTable[1] = {Block::Air, 1, ToolType::None, 0, CraftItem::AcaciaPlanks};
        mixedTable[2] = {Block::Air, 1, ToolType::None, 0, CraftItem::WoodenPlanks};
        mixedTable[3] = {Block::Air, 1, ToolType::None, 0, CraftItem::JunglePlanks};
        passed &= expect(craftingGridResult(mixedSticks, 2).craftItem == CraftItem::Stick
                         && craftingGridResult(mixedSticks, 2).count == 4
                         && craftingGridResult(mixedTable, 2).craftItem == CraftItem::CraftingTable,
                         "any mix of planks kinds works in the sticks and crafting table recipes");

        Inventory jungleOnly;
        jungleOnly.add(CraftItem::JunglePlanks, 3);
        jungleOnly.add(CraftItem::WoodenPlanks, 1);
        std::array<ItemStack, 9> tableGrid{};
        passed &= expect(canCraftRecipe(jungleOnly, CraftRecipeId::CraftingTable)
                         && prepareCraftingRecipe(jungleOnly, tableGrid, CraftRecipeId::CraftingTable, 2)
                         && jungleOnly.count(CraftItem::JunglePlanks) == 0
                         && jungleOnly.count(CraftItem::WoodenPlanks) == 0
                         && craftingGridResult(tableGrid, 2).craftItem == CraftItem::CraftingTable
                         && craftFromGrid(jungleOnly, tableGrid, 2)
                         && jungleOnly.count(CraftItem::CraftingTable) == 1,
                         "planks of several kinds can be spent together on one recipe");

        Inventory woodSave;
        woodSave.add(Block::Cactus, 2);
        woodSave.add(Block::AcaciaLeaves, 5);
        woodSave.add(Block::JungleLog, 7);
        woodSave.add(CraftItem::AcaciaPlanks, 9);
        woodSave.add(CraftItem::JunglePlanks, 3);
        std::string woodError;
        Inventory woodLoaded;
        ItemStack woodCarried{};
        passed &= expect(saveInventory(temporary.path / "wood-save", woodSave, ItemStack{}, woodError)
                         && loadInventory(temporary.path / "wood-save", woodLoaded, woodCarried, woodError)
                         && woodLoaded.count(Block::AcaciaLeaves) == 5
                         && woodLoaded.count(Block::Cactus) == 2
                         && woodLoaded.count(Block::JungleLog) == 7
                         && woodLoaded.count(CraftItem::AcaciaPlanks) == 9
                         && woodLoaded.count(CraftItem::JunglePlanks) == 3,
                         "the new blocks and planks survive an inventory save and reload");
    }
    Inventory deepslateInventory;
    passed &= expect(deepslateInventory.add(Block::Deepslate, 65) == 0
                     && deepslateInventory.slot(0).type == Block::Deepslate
                     && deepslateInventory.slot(0).count == 64
                     && deepslateInventory.slot(1).type == Block::Deepslate
                     && deepslateInventory.slot(1).count == 1,
                     "deepslate collects and stacks like other blocks");

    passed &= expect(inventory.add(Block::Dirt, 20) == 0
                     && inventory.slot(0).count == 20,
                     "adding items fills an empty slot");
    passed &= expect(inventory.add(Block::Dirt, 50) == 0
                     && inventory.slot(0).count == 64
                     && inventory.slot(1).count == 6,
                     "compatible stacks merge before using an empty slot");
    Inventory tools;
    passed &= expect(tools.addTool(ToolType::WoodenPickaxe)
                     && tools.addTool(ToolType::WoodenPickaxe)
                     && tools.slot(0).isTool() && tools.slot(0).count == 1
                     && tools.slot(1).isTool() && tools.slot(1).count == 1
                     && tools.slot(0).durability == woodenPickaxe->maximumDurability,
                     "tools are stored individually and never stack");
    passed &= expect(!tools.setSlot(2, {Block::Air, 2, ToolType::WoodenAxe, 20})
                     && !tools.setSlot(2, {Block::Air, 1, ToolType::WoodenAxe, 0})
                     && !tools.addTool(ToolType::None),
                     "invalid and zero-durability tool stacks are rejected");
    ItemStack carriedTool{};
    passed &= expect(tools.moveCarried(0, carriedTool)
                     && carriedTool.isTool()
                     && tools.slot(0).empty()
                     && tools.moveCarried(2, carriedTool)
                     && carriedTool.empty()
                     && tools.slot(2).isTool(),
                     "tools move whole between inventory and carried cursor");
    const int initialToolDurability = tools.slot(2).durability;
    passed &= expect(tools.damageTool(2, ToolType::WoodenPickaxe)
                     && tools.slot(2).durability == initialToolDurability - 1
                     && !tools.damageTool(2, ToolType::WoodenAxe),
                     "a successful applicable use consumes exactly one matching durability");
    for (int i = 0; i < initialToolDurability - 2; ++i) {
        passed &= expect(tools.damageTool(2, ToolType::WoodenPickaxe),
                         "tool durability decrements without early removal");
    }
    passed &= expect(tools.slot(2).durability == 1
                     && tools.damageTool(2, ToolType::WoodenPickaxe)
                     && tools.slot(2).empty(),
                     "a tool is removed immediately when its durability reaches zero");
    Inventory toolBlockStacking;
    toolBlockStacking.addTool(ToolType::WoodenAxe);
    passed &= expect(toolBlockStacking.add(Block::Dirt, 65) == 0
                     && toolBlockStacking.slot(1).type == Block::Dirt
                     && toolBlockStacking.slot(1).count == 64
                     && toolBlockStacking.slot(2).type == Block::Dirt
                     && toolBlockStacking.slot(2).count == 1,
                     "ordinary block stacks retain their existing behavior with tools");

    ItemStack carried{};
    passed &= expect(inventory.moveCarried(0, carried)
                     && carried.type == Block::Dirt && carried.count == 64,
                     "left-click picking up a stack carries it");
    passed &= expect(inventory.moveCarried(2, carried)
                     && inventory.slot(2).count == 64 && carried.empty(),
                     "left-click placing a carried stack fills an empty slot");
    inventory.setSlot(3, {Block::Dirt, 60});
    carried = {Block::Dirt, 10};
    passed &= expect(inventory.moveCarried(3, carried)
                     && inventory.slot(3).count == 64
                     && carried.count == 6,
                     "partial merges preserve the carried remainder");
    inventory.setSlot(4, {Block::Stone, 7});
    passed &= expect(inventory.moveCarried(4, carried)
                     && inventory.slot(4).type == Block::Dirt
                     && inventory.slot(4).count == 6
                     && carried.type == Block::Stone && carried.count == 7,
                     "incompatible occupied slots swap safely");
    Inventory oneItemInventory;
    oneItemInventory.setSlot(0, {Block::Dirt, 5});
    ItemStack oneItemCarried{};
    passed &= expect(oneItemInventory.moveCarriedOne(0, oneItemCarried)
                     && oneItemCarried.type == Block::Dirt
                     && oneItemCarried.count == 5
                     && oneItemInventory.moveCarriedOne(1, oneItemCarried)
                     && oneItemInventory.slot(1).type == Block::Dirt
                     && oneItemInventory.slot(1).count == 1
                     && oneItemCarried.count == 4,
                     "clicking an empty inventory slot places only one carried item");
    oneItemInventory.setSlot(2, {Block::Dirt, 8});
    passed &= expect(oneItemInventory.moveCarriedOne(2, oneItemCarried)
                     && oneItemInventory.slot(2).count == 9
                     && oneItemCarried.count == 3,
                     "clicking a compatible stack adds only one carried item");
    oneItemInventory.setSlot(3, {Block::Dirt, Inventory::MaximumStackSize});
    passed &= expect(!oneItemInventory.moveCarriedOne(3, oneItemCarried)
                     && oneItemInventory.slot(3).count == Inventory::MaximumStackSize
                     && oneItemCarried.count == 3,
                     "full stack rejects a single-item placement without changing either stack");
    oneItemInventory.setSlot(4, {Block::Stone, 2});
    passed &= expect(!oneItemInventory.moveCarriedOne(4, oneItemCarried)
                     && oneItemInventory.slot(4).type == Block::Stone
                     && oneItemCarried.type == Block::Dirt
                     && oneItemCarried.count == 3,
                     "incompatible stack remains unchanged when carrying multiple items");
    ItemStack plankStack{Block::Air, 4, ToolType::None, 0, CraftItem::WoodenPlanks};
    ItemStack craftingSlot{Block::Air, 2, ToolType::None, 0, CraftItem::WoodenPlanks};
    passed &= expect(moveOneCarried(craftingSlot, plankStack)
                     && craftingSlot.count == 3 && plankStack.count == 3,
                     "clicking a compatible crafting-grid stack adds one ingredient");
    ItemStack emptyCraftingSlot{};
    passed &= expect(moveOneCarried(emptyCraftingSlot, plankStack)
                     && emptyCraftingSlot.craftItem == CraftItem::WoodenPlanks
                     && emptyCraftingSlot.count == 1 && plankStack.count == 2,
                     "clicking an empty crafting-grid slot places one ingredient");
    Inventory durableToolInventory;
    std::array<ItemStack, 9> durableToolGrid{};
    durableToolGrid[0] = {Block::Air, 1, ToolType::WoodenPickaxe, 17};
    passed &= expect(returnCraftingGrid(durableToolInventory, durableToolGrid)
                     && durableToolInventory.slot(0).isTool()
                     && durableToolInventory.slot(0).durability == 17
                     && durableToolGrid[0].empty(),
                     "returning a tool from the crafting grid preserves its durability");
    passed &= expect(inventory.transfer(4, 27)
                     && inventory.slot(27).type == Block::Dirt
                     && inventory.slot(27).count == 6,
                     "items move between main inventory and hotbar");
    passed &= expect(inventory.selectHotbar(8)
                     && inventory.selectedHotbar() == 8
                     && !inventory.selectHotbar(9),
                     "hotbar selection accepts only valid indices");

    Inventory full;
    for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
        passed &= expect(full.setSlot(i, {Block::Stone, Inventory::MaximumStackSize}),
                         "valid stacks fill every inventory slot");
    }
    passed &= expect(full.add(Block::Dirt, 1) == 1,
                     "full inventory reports unaccepted items without loss");
    passed &= expect(!full.remove(0, 65) && !full.remove(0, 0)
                     && full.remove(0, 64) && full.slot(0).empty(),
                     "removal rejects invalid counts and never goes negative");
    passed &= expect(full.add(Block::Air, 1) == 1
                     && full.add(static_cast<Block>(99), 1) == 1
                     && full.add(Block::Dirt, -1) == -1,
                     "invalid types and counts are rejected without mutation");
    passed &= expect(!full.setSlot(0, {Block::Air, 1})
                     && !full.setSlot(0, {Block::Grass, 0})
                     && !full.setSlot(0, {Block::Grass, 65}),
                     "slot assignment rejects invalid item/count combinations");

    inventory.selectHotbar(2);
    inventory.setSlot(29, {Block::Deepslate, 13});
    inventory.setSlot(28, {Block::Air, 4, ToolType::None, 0,
                           CraftItem::WoodenPlanks});
    carried = {Block::Wood, 4};
    std::string error;
    passed &= expect(saveInventory(temporary.path, inventory, carried, error),
                     "inventory state saves to the temporary world directory");
    Inventory loaded;
    ItemStack loadedCarried{};
    passed &= expect(loadInventory(temporary.path, loaded, loadedCarried, error)
                     && loaded.selectedHotbar() == 2
                     && loaded.slot(29).type == Block::Deepslate
                     && loaded.slot(29).count == 13
                     && loaded.slot(28).craftItem == CraftItem::WoodenPlanks
                     && loaded.slot(28).count == 4
                     && loadedCarried.type == Block::Wood
                     && loadedCarried.count == 4,
                     "inventory slots, hotbar selection, and carried stack reload");
    Inventory toolSaveInventory;
    passed &= expect(toolSaveInventory.addTool(ToolType::WoodenAxe)
                     && toolSaveInventory.damageTool(0, ToolType::WoodenAxe)
                     && saveInventory(temporary.path / "tool-save", toolSaveInventory,
                                      {Block::Air, 1, ToolType::WoodenPickaxe, 17}, error),
                     "tool identity and durability save with the current inventory format");
    const auto toolSavePath = temporary.path / "tool-save" / "player_inventory.dat";
    const std::vector<unsigned char> validToolSave = readBytes(toolSavePath);
    passed &= expect(!saveInventory(temporary.path / "tool-save", toolSaveInventory,
                                   {Block::Air, 1}, error)
                     && readBytes(toolSavePath) == validToolSave,
                     "invalid replacement inventory data never overwrites a valid save");
    Inventory loadedTools;
    ItemStack loadedCarriedTool{};
    passed &= expect(loadInventory(temporary.path / "tool-save", loadedTools,
                                   loadedCarriedTool, error)
                     && loadedTools.slot(0).tool == ToolType::WoodenAxe
                     && loadedTools.slot(0).durability
                         == woodenAxe->maximumDurability - 1
                     && loadedCarriedTool.tool == ToolType::WoodenPickaxe
                     && loadedCarriedTool.durability == 17,
                     "tool slots and carried tools reload with remaining durability");
    Inventory craftedSave;
    craftedSave.add(CraftItem::Chest, 2);
    craftedSave.add(CraftItem::Stick, 5);
    passed &= expect(saveInventory(temporary.path / "crafted-save", craftedSave,
                                   {Block::Air, 3, ToolType::None, 0,
                                    CraftItem::WoodenPlanks}, error),
                     "crafted items are accepted by the version 3 save format");
    Inventory loadedCrafted;
    ItemStack loadedCraftedCarried{};
    passed &= expect(loadInventory(temporary.path / "crafted-save", loadedCrafted,
                                   loadedCraftedCarried, error)
                     && loadedCrafted.count(CraftItem::Chest) == 2
                     && loadedCrafted.count(CraftItem::Stick) == 5
                     && loadedCraftedCarried.craftItem == CraftItem::WoodenPlanks
                     && loadedCraftedCarried.count == 3,
                     "crafted stack types and quantities persist through save and load");
    Inventory foodSave;
    foodSave.add(CraftItem::RawBeef, 2);
    foodSave.add(CraftItem::CookedMutton, 3);
    foodSave.add(CraftItem::RottenFlesh, 4);
    passed &= expect(saveInventory(temporary.path / "food-save", foodSave, ItemStack{}, error),
                     "food items save without changing the inventory format");
    Inventory loadedFood;
    ItemStack loadedFoodCarried{};
    passed &= expect(loadInventory(temporary.path / "food-save", loadedFood,
                                   loadedFoodCarried, error)
                     && loadedFood.count(CraftItem::RawBeef) == 2
                     && loadedFood.count(CraftItem::CookedMutton) == 3
                     && loadedFood.count(CraftItem::RottenFlesh) == 4,
                     "raw and cooked food item identities persist");
    ItemStack cookedMeat{};
    passed &= expect(furnaceSmeltResult(
                         {Block::Air, 1, ToolType::None, 0, CraftItem::RawBeef},
                         cookedMeat)
                     && cookedMeat.craftItem == CraftItem::CookedBeef
                     && furnaceSmeltResult(
                         {Block::Air, 1, ToolType::None, 0, CraftItem::RawMutton},
                         cookedMeat)
                     && cookedMeat.craftItem == CraftItem::CookedMutton,
                     "furnace cooks raw beef and mutton into their matching outputs");
    struct GlazedTerracottaTestCase {
        Block input;
        Block output;
    };
    constexpr std::array<GlazedTerracottaTestCase, 16> glazedTerracottaRecipes{{
        {Block::WhiteTerracotta, Block::WhiteGlazedTerracotta},
        {Block::OrangeTerracotta, Block::OrangeGlazedTerracotta},
        {Block::MagentaTerracotta, Block::MagentaGlazedTerracotta},
        {Block::LightBlueTerracotta, Block::LightBlueGlazedTerracotta},
        {Block::YellowTerracotta, Block::YellowGlazedTerracotta},
        {Block::LimeTerracotta, Block::LimeGlazedTerracotta},
        {Block::PinkTerracotta, Block::PinkGlazedTerracotta},
        {Block::GrayTerracotta, Block::GrayGlazedTerracotta},
        {Block::LightGrayTerracotta, Block::LightGrayGlazedTerracotta},
        {Block::CyanTerracotta, Block::CyanGlazedTerracotta},
        {Block::PurpleTerracotta, Block::PurpleGlazedTerracotta},
        {Block::BlueTerracotta, Block::BlueGlazedTerracotta},
        {Block::BrownTerracotta, Block::BrownGlazedTerracotta},
        {Block::GreenTerracotta, Block::GreenGlazedTerracotta},
        {Block::RedTerracotta, Block::RedGlazedTerracotta},
        {Block::BlackTerracotta, Block::BlackGlazedTerracotta}
    }};
    bool allGlazedTerracottaRecipesWork = true;
    for (const GlazedTerracottaTestCase& testCase : glazedTerracottaRecipes) {
        ItemStack result{};
        allGlazedTerracottaRecipesWork =
            furnaceSmeltResult({testCase.input, 1}, result)
            && result.type == testCase.output && result.count == 1
            && Inventory::isValidBlock(testCase.output)
            && allGlazedTerracottaRecipesWork;
    }
    ItemStack unsmeltableTerracotta{};
    passed &= expect(allGlazedTerracottaRecipesWork
                     && !furnaceSmeltResult({Block::Terracotta, 1}, unsmeltableTerracotta),
                     "furnace smelts all 16 colored terracotta into matching glazed variants");
    std::vector<unsigned char> invalidCraftSave = readBytes(
        temporary.path / "crafted-save" / "player_inventory.dat");
    invalidCraftSave[26] = 99;
    const auto invalidCraftDirectory = temporary.path / "invalid-craft-save";
    std::filesystem::create_directories(invalidCraftDirectory);
    {
        std::ofstream output(invalidCraftDirectory / "player_inventory.dat",
                             std::ios::binary);
        output.write(reinterpret_cast<const char*>(invalidCraftSave.data()),
                     static_cast<std::streamsize>(invalidCraftSave.size()));
    }
    Inventory unchangedAfterInvalidLoad;
    unchangedAfterInvalidLoad.setSlot(0, {Block::Stone, 7});
    ItemStack unchangedCarried{Block::Dirt, 2};
    passed &= expect(!loadInventory(invalidCraftDirectory, unchangedAfterInvalidLoad,
                                    unchangedCarried, error)
                     && unchangedAfterInvalidLoad.slot(0).type == Block::Stone
                     && unchangedAfterInvalidLoad.slot(0).count == 7
                     && unchangedCarried.type == Block::Dirt
                     && unchangedCarried.count == 2,
                     "unknown crafted item IDs reject the save without mutating live inventory");
    const auto legacyDirectory = temporary.path / "legacy-inventory";
    passed &= expect(writeLegacyInventory(legacyDirectory)
                     && loadInventory(legacyDirectory, loadedTools,
                                      loadedCarriedTool, error)
                     && loadedTools.selectedHotbar() == 4
                     && loadedTools.slot(2).type == Block::Stone
                     && loadedTools.slot(2).count == 23
                     && loadedTools.slot(0).tool == ToolType::WoodenPickaxe
                     && loadedTools.slot(1).tool == ToolType::WoodenAxe
                     && loadedCarriedTool.empty(),
                     "old version 1 inventories retain blocks and receive starter tools");
    const auto toolVersionDirectory = temporary.path / "tool-version-inventory";
    passed &= expect(writeToolInventoryV2(toolVersionDirectory)
                     && loadInventory(toolVersionDirectory, loadedTools,
                                      loadedCarriedTool, error)
                     && loadedTools.selectedHotbar() == 3
                     && loadedTools.slot(0).tool == ToolType::WoodenPickaxe
                     && loadedTools.slot(0).durability == 31
                     && loadedTools.slot(1).type == Block::Dirt
                     && loadedTools.slot(1).count == 12
                     && loadedCarriedTool.empty(),
                     "version 2 tool saves remain readable after adding crafted items");
    passed &= expect(loadInventory(temporary.path / "missing", loaded,
                                   loadedCarried, error),
                     "missing inventory save uses a valid empty inventory");

    std::filesystem::create_directories(temporary.path / "bad");
    {
        std::ofstream corrupt(temporary.path / "bad" / "player_inventory.dat",
                              std::ios::binary);
        corrupt << "invalid";
    }
    error.clear();
    passed &= expect(!loadInventory(temporary.path / "bad", loaded, loadedCarried, error),
                     "malformed inventory save is rejected");

    const auto gameplayPath = temporary.path / "gameplay-world";
    World world(gameplayPath, 4567);
    constexpr int blockX = 0;
    constexpr int blockZ = 0;
    passed &= expect(waitForChunk(world, blockX, blockZ),
                     "synthetic world chunk loads for block interaction tests");
    const int surface = world.terrainHeightAt(blockX, blockZ);
    Block original = Block::Air;
    passed &= expect(world.tryGetBlockAtWorld(blockX, surface, blockZ, original)
                     && Inventory::isValidBlock(original),
                     "test target is a valid generated surface block");
    passed &= expect(world.setBlockAtWorld(blockX, surface, blockZ, Block::Deepslate),
                     "deepslate can be placed into the synthetic world for break testing");
    BlockRayHit hit{{blockX, surface, blockZ}, {blockX, surface + 1, blockZ},
                    BlockFace::Top, original, 1.0f};
    Inventory gameplayInventory;
    DroppedItems drops;
    BlockBreakParticles particles;
    passed &= expect(breakTargetedBlock(world, drops, particles, gameplayInventory,
                                        Inventory::MainSlotCount, hit)
                     && gameplayInventory.slot(0).empty()
                     && drops.items().size() == 1
                     && drops.items()[0].type == Block::Deepslate
                     && drops.items()[0].count == 1
                     && particles.particleCount() == BlockBreakParticles::ParticlesPerBurst,
                     "successful break creates one drop and one particle burst");
    Block removed = Block::Stone;
    passed &= expect(world.tryGetBlockAtWorld(blockX, surface, blockZ, removed)
                     && removed == Block::Air,
                     "successful break updates the world block data");
    passed &= expect(!breakTargetedBlock(world, drops, particles, gameplayInventory,
                                         Inventory::MainSlotCount, hit)
                     && drops.items().size() == 1
                     && particles.particleCount() == BlockBreakParticles::ParticlesPerBurst,
                     "breaking air cannot create a drop or particle burst");

    const int farmX = blockX + 5;
    const int farmZ = blockZ + 3;
    passed &= expect(world.setBlockAtWorld(farmX, surface, farmZ, Block::Dirt)
                     && world.setBlockAtWorld(farmX, surface + 1, farmZ, Block::Air)
                     && world.setBlockAtWorld(farmX + 1, surface, farmZ, Block::Water),
                     "farming test soil and nearby water can be placed");
    Inventory farmInventory;
    const std::size_t farmSlot = Inventory::MainSlotCount;
    const ToolDefinition* ironHoe = toolDefinition(ToolType::IronHoe);
    passed &= expect(ironHoe != nullptr
                     && farmInventory.setSlot(farmSlot,
                         {Block::Air, 1, ToolType::IronHoe,
                          ironHoe != nullptr ? ironHoe->maximumDurability : 0}),
                     "an iron hoe can be selected for farming");
    const BlockRayHit soilHit{{farmX, surface, farmZ},
                              {farmX, surface + 1, farmZ},
                              BlockFace::Top, Block::Dirt, 1.0f};
    passed &= expect(useFarmingItem(world, farmInventory, soilHit, farmSlot)
                     && world.tryGetBlockAtWorld(farmX, surface, farmZ, removed)
                     && removed == Block::MoistFarmland
                     && farmInventory.slot(farmSlot).durability
                         == ironHoe->maximumDurability - 1,
                     "a hoe tills soil into hydrated farmland and loses durability");
    passed &= expect(world.setBlockAtWorld(farmX + 1, surface, farmZ, Block::Air),
                     "nearby water can be removed from a farm plot");
    for (int tick = 0; tick < 11; ++tick) {
        updateFarming(world, farmX, surface + 1, farmZ, 0.1f);
    }
    passed &= expect(world.tryGetBlockAtWorld(farmX, surface, farmZ, removed)
                     && removed == Block::Farmland,
                     "farmland dries after its nearby water is removed");
    passed &= expect(world.setBlockAtWorld(farmX + 1, surface, farmZ, Block::Water),
                     "nearby water can be restored to a farm plot");
    for (int tick = 0; tick < 11; ++tick) {
        updateFarming(world, farmX, surface + 1, farmZ, 0.1f);
    }
    passed &= expect(world.tryGetBlockAtWorld(farmX, surface, farmZ, removed)
                     && removed == Block::MoistFarmland,
                     "farmland hydrates again when water returns");
    passed &= expect(farmInventory.setSlot(
                         farmSlot, {Block::Air, 2, ToolType::None, 0,
                                    CraftItem::WheatSeeds}),
                     "wheat seeds can be selected for planting");
    const BlockRayHit farmlandHit{{farmX, surface, farmZ},
                                  {farmX, surface + 1, farmZ},
                                  BlockFace::Top, Block::MoistFarmland, 1.0f};
    passed &= expect(useFarmingItem(world, farmInventory, farmlandHit, farmSlot)
                     && world.tryGetBlockAtWorld(farmX, surface + 1, farmZ, removed)
                     && removed == Block::WheatStage0
                     && farmInventory.slot(farmSlot).count == 1,
                     "wheat seeds plant on farmland and are consumed");
    passed &= expect(world.setBlockAtWorld(farmX, surface + 1, farmZ,
                                           Block::WheatStage7),
                     "a wheat crop can reach its mature growth stage");
    const BlockRayHit matureWheat{{farmX, surface + 1, farmZ},
                                  {farmX, surface + 2, farmZ},
                                  BlockFace::Top, Block::WheatStage7, 1.0f};
    DroppedItems cropDrops;
    BlockBreakParticles cropParticles;
    passed &= expect(breakTargetedBlock(world, cropDrops, cropParticles,
                                        farmInventory, farmSlot, matureWheat)
                     && world.tryGetBlockAtWorld(farmX, surface + 1, farmZ, removed)
                     && removed == Block::Air
                     && cropDrops.items().size() == 2
                     && cropDrops.items()[0].craftItem == CraftItem::Wheat
                     && cropDrops.items()[1].craftItem == CraftItem::WheatSeeds,
                     "mature wheat harvest drops wheat and seeds");
    passed &= expect(farmInventory.setSlot(
                         farmSlot, {Block::Air, 1, ToolType::None, 0,
                                    CraftItem::Carrot})
                     && useFarmingItem(world, farmInventory, farmlandHit, farmSlot)
                     && world.tryGetBlockAtWorld(farmX, surface + 1, farmZ, removed)
                     && removed == Block::CarrotStage0,
                     "carrots can be planted directly from the harvested crop");
    const BlockRayHit youngCarrot{{farmX, surface + 1, farmZ},
                                  {farmX, surface + 2, farmZ},
                                  BlockFace::Top, Block::CarrotStage0, 1.0f};
    passed &= expect(breakTargetedBlock(world, cropDrops, cropParticles,
                                        farmInventory, farmSlot, youngCarrot)
                     && cropDrops.items().back().craftItem == CraftItem::Carrot,
                     "breaking an immature carrot crop returns a carrot");
    passed &= expect(farmInventory.setSlot(
                         farmSlot, {Block::Air, 1, ToolType::None, 0,
                                    CraftItem::Potato})
                     && useFarmingItem(world, farmInventory, farmlandHit, farmSlot)
                     && world.tryGetBlockAtWorld(farmX, surface + 1, farmZ, removed)
                     && removed == Block::PotatoStage0,
                     "potatoes can be planted directly from the harvested crop");

    constexpr int GrassSeedTrials = 128;
    DroppedItems grassDrops;
    BlockBreakParticles grassParticles;
    Inventory grassInventory;
    const int grassY = surface + 1;
    int shortGrassSeeds = 0;
    const BlockRayHit shortGrassHit{{blockX, grassY, blockZ},
                                    {blockX, grassY + 1, blockZ},
                                    BlockFace::Front, Block::ShortGrass, 1.0f};
    for (int attempt = 0; attempt < GrassSeedTrials; ++attempt) {
        if (!world.setBlockAtWorld(blockX, grassY, blockZ, Block::ShortGrass)
            || !breakTargetedBlock(world, grassDrops, grassParticles, grassInventory,
                                   Inventory::MainSlotCount, shortGrassHit)) {
            passed &= expect(false, "short grass can be broken for seed-drop testing");
            break;
        }
        if (!grassDrops.items().empty()) {
            shortGrassSeeds += grassDrops.items().back().craftItem == CraftItem::WheatSeeds;
            grassDrops.removeLast();
        }
    }

    int tallGrassSeeds = 0;
    const BlockRayHit tallGrassBottomHit{{blockX, grassY, blockZ},
                                        {blockX, grassY + 1, blockZ},
                                        BlockFace::Front, Block::TallGrass, 1.0f};
    const BlockRayHit tallGrassTopHit{{blockX, grassY + 1, blockZ},
                                      {blockX, grassY + 2, blockZ},
                                      BlockFace::Front, Block::TallGrassTop, 1.0f};
    for (int attempt = 0; attempt < GrassSeedTrials; ++attempt) {
        if (!world.setBlockAtWorld(blockX, grassY, blockZ, Block::TallGrass)
            || !world.setBlockAtWorld(blockX, grassY + 1, blockZ, Block::TallGrassTop)
            || !breakTargetedBlock(world, grassDrops, grassParticles, grassInventory,
                                   Inventory::MainSlotCount, tallGrassBottomHit)) {
            passed &= expect(false, "lower tall grass can be broken for seed-drop testing");
            break;
        }
        if (!grassDrops.items().empty()) {
            tallGrassSeeds += grassDrops.items().back().craftItem == CraftItem::WheatSeeds;
            grassDrops.removeLast();
        }
        if (!world.setBlockAtWorld(blockX, grassY, blockZ, Block::TallGrass)
            || !world.setBlockAtWorld(blockX, grassY + 1, blockZ, Block::TallGrassTop)
            || !breakTargetedBlock(world, grassDrops, grassParticles, grassInventory,
                                   Inventory::MainSlotCount, tallGrassTopHit)) {
            passed &= expect(false, "upper tall grass can be broken for seed-drop testing");
            break;
        }
        if (!grassDrops.items().empty()) {
            tallGrassSeeds += grassDrops.items().back().craftItem == CraftItem::WheatSeeds;
            grassDrops.removeLast();
        }
    }
    passed &= expect(shortGrassSeeds > 0 && tallGrassSeeds > 0,
                     "short and tall grass each have a chance to drop wheat seeds");
    Inventory wearInventory;
    wearInventory.setSlot(Inventory::MainSlotCount,
                          {Block::Air, 1, ToolType::WoodenPickaxe,
                           woodenPickaxe->maximumDurability});
    passed &= expect(world.setBlockAtWorld(blockX, surface, blockZ, Block::Stone),
                     "stone target is prepared for tool durability test");
    BlockRayHit stoneHit{{blockX, surface, blockZ}, {blockX, surface + 1, blockZ},
                         BlockFace::Top, Block::Stone, 1.0f};
    DroppedItems wearDrops;
    BlockBreakParticles wearParticles;
    passed &= expect(breakTargetedBlock(world, wearDrops, wearParticles, wearInventory,
                                        Inventory::MainSlotCount, stoneHit)
                     && wearInventory.slot(Inventory::MainSlotCount).durability
                         == woodenPickaxe->maximumDurability - 1,
                     "one successful pickaxe break consumes exactly one durability");
    passed &= expect(!breakTargetedBlock(world, wearDrops, wearParticles, wearInventory,
                                         Inventory::MainSlotCount, stoneHit)
                     && wearInventory.slot(Inventory::MainSlotCount).durability
                         == woodenPickaxe->maximumDurability - 1,
                     "failed air break does not consume tool durability");
    Inventory axeAgainstStone;
    axeAgainstStone.setSlot(Inventory::MainSlotCount,
                            {Block::Air, 1, ToolType::WoodenAxe,
                             woodenAxe->maximumDurability});
    passed &= expect(world.setBlockAtWorld(blockX, surface, blockZ, Block::Stone)
                     && breakTargetedBlock(world, wearDrops, wearParticles,
                                           axeAgainstStone, Inventory::MainSlotCount,
                                           stoneHit)
                     && axeAgainstStone.slot(Inventory::MainSlotCount).durability
                         == woodenAxe->maximumDurability,
                     "a successful break with an inapplicable tool consumes no durability");
    Inventory nearlyBrokenPickaxe;
    nearlyBrokenPickaxe.setSlot(Inventory::MainSlotCount,
                                {Block::Air, 1, ToolType::WoodenPickaxe, 1});
    passed &= expect(world.setBlockAtWorld(blockX, surface, blockZ, Block::Stone)
                     && breakTargetedBlock(world, wearDrops, wearParticles,
                                           nearlyBrokenPickaxe, Inventory::MainSlotCount,
                                           stoneHit)
                     && nearlyBrokenPickaxe.slot(Inventory::MainSlotCount).empty(),
                     "a successful final tool use removes the tool from its slot");

    BlockBreakParticles lifecycleParticles;
    passed &= expect(lifecycleParticles.spawnBurst(Block::Stone, {3.0f, 12.0f, -4.0f})
                     && lifecycleParticles.particleCount()
                         == BlockBreakParticles::ParticlesPerBurst,
                     "particle burst spawns within the configured bounded capacity");
    const BlockBreakParticle firstParticle = lifecycleParticles.particleView().front();
    passed &= expect(firstParticle.type == Block::Stone
                     && firstParticle.position.x >= 3.0f
                     && firstParticle.position.x <= 4.0f
                     && firstParticle.position.y >= 12.0f
                     && firstParticle.position.y <= 13.0f,
                     "particle fragments use the broken block type and world position");
    passed &= expect(firstParticle.size == firstParticle.startSize
                     && firstParticle.startSize < firstParticle.targetSize
                     && firstParticle.startSize > 0.055f * 1.09f
                     && firstParticle.targetSize < 0.13f * 1.26f,
                     "particle sizes start slightly enlarged with a bounded growth target");
    const auto sizeBounds = std::minmax_element(
        lifecycleParticles.particleView().begin(), lifecycleParticles.particleView().end(),
        [](const BlockBreakParticle& left, const BlockBreakParticle& right) {
            return left.targetSize < right.targetSize;
        });
    passed &= expect(sizeBounds.first->targetSize < sizeBounds.second->targetSize,
                     "fragment sizes retain subtle deterministic variation");
    const float initialVerticalVelocity = firstParticle.velocity.y;
    lifecycleParticles.update(0.05f, [](Vec3, float) { return false; });
    passed &= expect(lifecycleParticles.particleView().front().velocity.y
                         < initialVerticalVelocity
                     && lifecycleParticles.particleView().front().rotationX
                         != firstParticle.rotationX
                     && lifecycleParticles.particleView().front().size > firstParticle.size
                     && lifecycleParticles.particleView().front().size
                         < firstParticle.targetSize,
                     "gravity, rotation, and smooth early size growth are applied");
    lifecycleParticles.update(0.05f, [](Vec3, float) { return false; });
    lifecycleParticles.update(0.05f, [](Vec3, float) { return false; });
    const float grownSize = lifecycleParticles.particleView().front().size;
    passed &= expect(grownSize == lifecycleParticles.particleView().front().targetSize,
                     "fragments reach their stable size after the short growth interval");
    lifecycleParticles.update(0.05f, [](Vec3, float) { return false; });
    passed &= expect(lifecycleParticles.particleView().front().size == grownSize,
                     "particle size remains stable after its initial growth");
    for (int i = 0; i < 30; ++i) {
        lifecycleParticles.spawnBurst(Block::Dirt, {0.0f, 20.0f, 0.0f});
    }
    passed &= expect(lifecycleParticles.particleCount()
                         == BlockBreakParticles::MaximumParticles,
                     "particle system never exceeds its fixed maximum");
    lifecycleParticles.update(0.05f, [](Vec3, float) { return false; });
    passed &= expect(lifecycleParticles.particleCount()
                         == BlockBreakParticles::MaximumParticles,
                     "new particles remain alive during their short lifetime");
    for (int i = 0; i < 20; ++i) lifecycleParticles.update(0.05f, [](Vec3, float) { return false; });
    passed &= expect(lifecycleParticles.particleCount() == 0,
                     "expired particles are removed after their lifetime");
    passed &= expect(!lifecycleParticles.spawnBurst(Block::Air, {0.0f, 0.0f, 0.0f})
                     && lifecycleParticles.particleCount() == 0,
                     "air and invalid blocks do not spawn particles");

    const Vec3 pickupPosition{0.5f, static_cast<float>(surface) + 1.7f, 0.5f};
    DroppedItems pickup;
    Inventory pickupInventory;
    passed &= expect(pickup.spawnStack(Block::Dirt, 1, pickupPosition, {}, true),
                     "a deterministic item can be spawned for pickup tests");
    pickup.update(world, pickupInventory,
                  {0.5f, static_cast<float>(surface) + 1.0f, 0.5f}, 0.0f);
    passed &= expect(pickup.items().empty()
                     && pickupInventory.slot(0).type == Block::Dirt
                     && pickupInventory.slot(0).count == 1,
                     "an item is collected into an empty inventory");

    DroppedItems partialPickup;
    Inventory almostFull;
    for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
        almostFull.setSlot(i, {Block::Stone, Inventory::MaximumStackSize});
    }
    almostFull.setSlot(0, {Block::Dirt, 63});
    partialPickup.spawnStack(Block::Dirt, 3, pickupPosition, {}, true);
    partialPickup.update(world, almostFull,
                         {0.5f, static_cast<float>(surface) + 1.0f, 0.5f}, 0.0f);
    passed &= expect(partialPickup.items().size() == 1
                     && partialPickup.items()[0].count == 2
                     && almostFull.slot(0).count == 64,
                     "partial pickup inserts only available capacity and leaves the remainder");
    DroppedItems mergedPickup;
    Inventory mergeInventory;
    mergeInventory.setSlot(0, {Block::Dirt, 63});
    mergedPickup.spawnStack(Block::Dirt, 1, pickupPosition, {}, true);
    mergedPickup.update(world, mergeInventory,
                        {0.5f, static_cast<float>(surface) + 1.0f, 0.5f}, 0.0f);
    passed &= expect(mergedPickup.items().empty() && mergeInventory.slot(0).count == 64,
                     "picked-up items merge into a matching inventory stack");

    BlockRayHit placementHit{{blockX, surface, blockZ},
                            {blockX, surface, blockZ}, BlockFace::Top,
                            original, 1.0f};
    gameplayInventory.selectHotbar(0);
    passed &= expect(!placeSelectedBlock(world, gameplayInventory, placementHit, false)
                     && gameplayInventory.slot(27).count == 0,
                     "empty selected slot cannot place a block");
    gameplayInventory.setSlot(27, {Block::Deepslate, 3});
    passed &= expect(!placeSelectedBlock(world, gameplayInventory, placementHit, true)
                     && gameplayInventory.slot(27).count == 3,
                     "collision failure consumes no item");
    passed &= expect(placeSelectedBlock(world, gameplayInventory, placementHit, false)
                     && gameplayInventory.slot(27).count == 2,
                     "successful placement consumes exactly one item");
    Block placed = Block::Air;
    passed &= expect(world.tryGetBlockAtWorld(blockX, surface, blockZ, placed)
                     && placed == Block::Deepslate,
                     "successful deepslate placement mutates the world");
    passed &= expect(!placeSelectedBlock(world, gameplayInventory, placementHit, false)
                     && gameplayInventory.slot(27).count == 2,
                     "occupied placement target consumes no item");
    gameplayInventory.setSlot(27,
                              {Block::Air, 1, ToolType::None, 0,
                               CraftItem::CraftingTable});
    passed &= expect(world.setBlockAtWorld(blockX, surface, blockZ, Block::Air)
                     && placeSelectedBlock(world, gameplayInventory, placementHit, false)
                     && gameplayInventory.slot(27).empty()
                     && world.tryGetBlockAtWorld(blockX, surface, blockZ, placed)
                     && placed == Block::CraftingTable,
                     "crafted crafting table places as block ID eight");

    Inventory fullGameplayInventory;
    for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
        fullGameplayInventory.setSlot(i, {Block::Stone, Inventory::MaximumStackSize});
    }
    Block placedAgain = Block::Air;
    passed &= expect(world.setBlockAtWorld(blockX, surface, blockZ, original)
                     && world.tryGetBlockAtWorld(blockX, surface, blockZ, placedAgain),
                     "test restores target block before full-inventory break");
    hit.blockType = original;
    DroppedItems fullInventoryDrops;
    BlockBreakParticles fullInventoryParticles;
    passed &= expect(breakTargetedBlock(world, fullInventoryDrops,
                                        fullInventoryParticles, fullGameplayInventory,
                                        Inventory::MainSlotCount, hit)
                     && world.tryGetBlockAtWorld(blockX, surface, blockZ, placedAgain)
                     && placedAgain == Block::Air
                     && fullInventoryDrops.items().size() == 1,
                     "a full inventory does not prevent breaking or delete the dropped item");
    DroppedItems fullInventoryPickup;
    fullInventoryPickup.spawnStack(Block::Dirt, 1, pickupPosition, {}, true);
    fullInventoryPickup.update(world, fullGameplayInventory,
                               {0.5f, static_cast<float>(surface) + 1.0f, 0.5f}, 0.0f);
    passed &= expect(fullInventoryPickup.items().size() == 1
                     && fullInventoryPickup.items()[0].count == 1,
                     "a completely full inventory leaves the dropped item untouched");

    const DroppedItem persisted{Block::Deepslate, 7, pickupPosition,
                                {0.1f, -0.2f, 0.3f}, 4.5f, true};
    std::string dropError;
    const auto dropSaveDirectory = temporary.path / "dropped-save";
    passed &= expect(saveDroppedItems(dropSaveDirectory, {persisted}, dropError),
                     "dropped item state saves in the temporary world");
    std::vector<DroppedItem> reloadedDrops;
    passed &= expect(loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError)
                     && reloadedDrops.size() == 1
                     && reloadedDrops[0].type == persisted.type
                     && reloadedDrops[0].count == persisted.count
                     && reloadedDrops[0].position.y == persisted.position.y
                     && reloadedDrops[0].velocity.z == persisted.velocity.z
                     && reloadedDrops[0].grounded,
                     "dropped items persist and reload their type, count, physics, and state");
    DroppedItem persistedMeat;
    persistedMeat.craftItem = CraftItem::RottenFlesh;
    persistedMeat.count = 2;
    persistedMeat.position = pickupPosition;
    persistedMeat.velocity = {0.0f, 1.0f, 0.0f};
    passed &= expect(saveDroppedItems(dropSaveDirectory, {persistedMeat}, dropError)
                     && loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError)
                     && reloadedDrops.size() == 1
                     && reloadedDrops[0].craftItem == CraftItem::RottenFlesh
                     && reloadedDrops[0].count == 2,
                     "dropped meat items preserve their food type and stack count");
    DroppedItem persistedFlint;
    persistedFlint.craftItem = CraftItem::Flint;
    persistedFlint.count = 2;
    persistedFlint.position = pickupPosition;
    passed &= expect(saveDroppedItems(dropSaveDirectory, {persistedFlint}, dropError)
                     && loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError)
                     && reloadedDrops.size() == 1
                     && reloadedDrops[0].craftItem == CraftItem::Flint
                     && reloadedDrops[0].count == 2,
                     "new item drops preserve their type and stack count");
    passed &= expect(saveDroppedItems(dropSaveDirectory, {persisted}, dropError),
                     "block item state is restored before malformed-save checks");
    Inventory meatPickupInventory;
    DroppedItem droppedMutton;
    droppedMutton.craftItem = CraftItem::RawMutton;
    droppedMutton.count = 2;
    passed &= expect(collectDroppedItem(meatPickupInventory, droppedMutton) == 2
                     && meatPickupInventory.count(CraftItem::RawMutton) == 2
                     && droppedMutton.count == 0,
                     "dropped meat can be collected into the food inventory");
    DroppedItem droppedRottenFlesh;
    droppedRottenFlesh.craftItem = CraftItem::RottenFlesh;
    droppedRottenFlesh.count = 2;
    passed &= expect(collectDroppedItem(meatPickupInventory, droppedRottenFlesh) == 2
                     && meatPickupInventory.count(CraftItem::RottenFlesh) == 2
                     && droppedRottenFlesh.count == 0,
                     "rotten flesh drops can be collected into the food inventory");
    DroppedItems meatDrops;
    passed &= expect(meatDrops.spawnCraftStack(CraftItem::RottenFlesh, 2, pickupPosition)
                     && meatDrops.items().size() == 1
                     && meatDrops.items()[0].craftItem == CraftItem::RottenFlesh
                     && meatDrops.items()[0].count == 2,
                     "meat drops spawn as collectible craft-item stacks");
    passed &= expect(!saveDroppedItems(dropSaveDirectory,
                                       {{static_cast<Block>(255), 1, {}, {}, 0.0f, false}},
                                       dropError),
                     "invalid item IDs are rejected during save");
    passed &= expect(loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError)
                     && reloadedDrops.size() == 1
                     && reloadedDrops[0].type == Block::Deepslate,
                     "a failed save leaves the previous valid dropped-item file intact");

    const auto dropFile = dropSaveDirectory / "dropped_items.dat";
    {
        std::fstream file(dropFile, std::ios::binary | std::ios::in | std::ios::out);
        file.seekp(16);
        file.put(static_cast<char>(255));
    }
    passed &= expect(!loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError),
                     "invalid dropped-item IDs are rejected during load");
    passed &= expect(saveDroppedItems(dropSaveDirectory, {persisted}, dropError),
                     "valid dropped-item save can be restored after malformed-file test");
    {
        std::fstream file(dropFile, std::ios::binary | std::ios::in | std::ios::out);
        file.seekp(18);
        const char zeroCount[4]{};
        file.write(zeroCount, sizeof(zeroCount));
    }
    passed &= expect(!loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError),
                     "invalid dropped-item counts are rejected during load");
    passed &= expect(saveDroppedItems(dropSaveDirectory, {persisted}, dropError),
                     "valid save is restored after invalid-count test");
    {
        std::ofstream truncated(dropFile, std::ios::binary | std::ios::trunc);
        truncated << "MV";
    }
    passed &= expect(!loadDroppedItems(dropSaveDirectory, reloadedDrops, dropError),
                     "truncated dropped-item files are safely rejected");

    {
        Inventory clicks;
        ItemStack hand{};
        clicks.setSlot(0, {Block::Dirt, 7});
        passed &= expect(clicks.moveCarriedSplit(0, hand) && hand.count == 4
                         && clicks.slot(0).count == 3,
                         "right-click on a stack picks up the larger half");
        passed &= expect(clicks.moveCarriedSplit(1, hand) && clicks.slot(1).count == 1
                         && hand.count == 3,
                         "right-click on an empty slot places exactly one item");
        passed &= expect(clicks.moveCarriedSplit(1, hand) && clicks.slot(1).count == 2
                         && hand.count == 2,
                         "right-click on a compatible stack adds exactly one item");
        passed &= expect(clicks.moveCarried(1, hand) && clicks.slot(1).count == 4
                         && hand.empty(),
                         "left-click places the whole carried stack");

        Inventory quick;
        quick.setSlot(27, {Block::Dirt, 60});
        quick.setSlot(0, {Block::Dirt, 10});
        passed &= expect(quick.quickMove(0) && quick.slot(27).count == 64
                         && quick.slot(28).count == 6 && quick.slot(0).empty(),
                         "shift-click merges into existing stacks before empty slots");
        passed &= expect(quick.quickMove(28) && quick.slot(0).count == 6
                         && quick.slot(28).empty(),
                         "shift-click moves hotbar items back to the main inventory");
        Inventory quickFull;
        for (std::size_t i = Inventory::MainSlotCount; i < Inventory::SlotCount; ++i) {
            quickFull.setSlot(i, {Block::Stone, Inventory::MaximumStackSize});
        }
        quickFull.setSlot(0, {Block::Dirt, 5});
        passed &= expect(!quickFull.quickMove(0) && quickFull.slot(0).count == 5,
                         "shift-click leaves items in place when the target area is full");

        Inventory gather;
        gather.setSlot(0, {Block::Dirt, 10});
        gather.setSlot(5, {Block::Dirt, 64});
        gather.setSlot(9, {Block::Dirt, 20});
        gather.setSlot(10, {Block::Stone, 3});
        ItemStack gathered{Block::Dirt, 5};
        passed &= expect(gather.collectToCarried(gathered) && gathered.count == 64
                         && gather.slot(0).empty() && gather.slot(9).empty()
                         && gather.slot(5).count == 35 && gather.slot(10).count == 3,
                         "double-click gathers partial stacks first and ignores other items");

        Inventory hotkeys;
        hotkeys.setSlot(3, {Block::Sand, 2});
        passed &= expect(hotkeys.swapWithHotbar(3, 0) && hotkeys.slot(27).count == 2
                         && hotkeys.slot(3).empty() && !hotkeys.swapWithHotbar(27, 0),
                         "number keys swap a slot with the chosen hotbar slot");
        ItemStack thrown{};
        passed &= expect(hotkeys.takeFromSlot(27, false, thrown) && thrown.count == 1
                         && hotkeys.slot(27).count == 1
                         && hotkeys.takeFromSlot(27, false, thrown)
                         && hotkeys.slot(27).empty()
                         && !hotkeys.takeFromSlot(27, true, thrown),
                         "drop key removes one item at a time and never goes negative");

        Inventory crowded;
        for (std::size_t i = 0; i < Inventory::SlotCount; ++i) {
            crowded.setSlot(i, {Block::Stone, Inventory::MaximumStackSize});
        }
        crowded.setSlot(4, {Block::Dirt, 60});
        ItemStack surplus{Block::Dirt, 10};
        passed &= expect(!insertStack(crowded, surplus) && surplus.count == 6
                         && crowded.slot(4).count == 64,
                         "inserting into a nearly full inventory keeps the remainder");

        ItemStack gridPlanks{Block::Air, 4, ToolType::None, 0, CraftItem::WoodenPlanks};
        ItemStack gridCell{};
        passed &= expect(splitCarried(gridCell, gridPlanks) && gridCell.count == 1
                         && gridPlanks.count == 3
                         && gridCell.craftItem == CraftItem::WoodenPlanks,
                         "right-click works on crafting-grid cells too");
    }

    {
        const auto plank = [] {
            return ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::WoodenPlanks};
        };
        const auto stick = [] {
            return ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::Stick};
        };
        std::array<ItemStack, 9> shapedGrid{};
        shapedGrid[1] = plank();
        shapedGrid[3] = plank();
        passed &= expect(craftingGridResult(shapedGrid, 2).craftItem == CraftItem::Stick,
                         "sticks craft from a vertical pair in either column");
        std::array<ItemStack, 9> diagonalGrid{};
        diagonalGrid[0] = plank();
        diagonalGrid[3] = plank();
        passed &= expect(craftingGridResult(diagonalGrid, 2).empty(),
                         "a diagonal pair of planks is not a stick recipe");
        std::array<ItemStack, 9> mirroredAxe{};
        mirroredAxe[1] = plank();
        mirroredAxe[2] = plank();
        mirroredAxe[4] = stick();
        mirroredAxe[5] = plank();
        mirroredAxe[7] = stick();
        passed &= expect(craftingGridResult(mirroredAxe, 3).tool == ToolType::WoodenAxe,
                         "a mirrored axe layout still crafts an axe");
        std::array<ItemStack, 9> extraItemGrid{};
        for (int index : {0, 1, 2}) extraItemGrid[static_cast<std::size_t>(index)] = plank();
        extraItemGrid[4] = stick();
        extraItemGrid[7] = stick();
        extraItemGrid[8] = plank();
        passed &= expect(craftingGridResult(extraItemGrid, 3).empty(),
                         "an extra ingredient in the grid breaks the recipe match");
        passed &= expect(craftRecipeFitsGrid(CraftRecipeId::Sticks, 2)
                         && !craftRecipeFitsGrid(CraftRecipeId::Chest, 2)
                         && !craftRecipeFitsGrid(CraftRecipeId::WoodenAxe, 2),
                         "recipe sizes decide which grids can craft them");
        CraftPattern shapeless;
        shapeless.shapeless = true;
        shapeless.width = 2;
        shapeless.height = 1;
        shapeless.cells[0] = {Block::Air, CraftItem::WoodenPlanks, 1};
        shapeless.cells[1] = {Block::Air, CraftItem::Stick, 1};
        std::array<ItemStack, 9> shapelessGrid{};
        shapelessGrid[3] = stick();
        shapelessGrid[0] = plank();
        passed &= expect(craftingPatternMatches(shapelessGrid, 2, shapeless),
                         "shapeless patterns match ingredients in any position");
        shapelessGrid[1] = plank();
        passed &= expect(!craftingPatternMatches(shapelessGrid, 2, shapeless),
                         "shapeless patterns reject leftover ingredients");
    }

    {
        std::array<ItemStack, 9> tableGrid{};
        tableGrid[0] = ItemStack{Block::Air, 2, ToolType::None, 0, CraftItem::WoodenPlanks};
        ItemStack hand{};
        passed &= expect(!craftToCarried(tableGrid, 2, hand) && hand.empty(),
                         "an unmatched crafting grid gives nothing to the cursor");
        std::array<ItemStack, 9> stickGrid{};
        stickGrid[0] = ItemStack{Block::Air, 2, ToolType::None, 0, CraftItem::WoodenPlanks};
        stickGrid[2] = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::WoodenPlanks};
        passed &= expect(craftToCarried(stickGrid, 2, hand)
                         && hand.craftItem == CraftItem::Stick && hand.count == 4
                         && stickGrid[0].count == 1 && stickGrid[2].empty(),
                         "clicking the crafting output moves the result to the cursor");
        stickGrid[2] = ItemStack{Block::Air, 1, ToolType::None, 0, CraftItem::WoodenPlanks};
        hand.count = 62;
        passed &= expect(!craftToCarried(stickGrid, 2, hand) && hand.count == 62,
                         "crafting refuses to overflow the carried stack");
    }

    {
        Inventory bookInventory;
        bookInventory.add(CraftItem::WoodenPlanks, 4);
        RecipeBookState book;
        std::vector<CraftRecipeId> all = filteredRecipes(book, bookInventory, 2);
        passed &= expect(all.size() == craftRecipeCount()
                         && all.front() == CraftRecipeId::Sticks,
                         "craftable recipes are listed before unavailable ones");
        passed &= expect(recipeIsCraftable(bookInventory, CraftRecipeId::CraftingTable, 2)
                         && !recipeIsCraftable(bookInventory, CraftRecipeId::Chest, 3)
                         && !recipeIsCraftable(bookInventory, CraftRecipeId::WoodenAxe, 2),
                         "a recipe is craftable only with the ingredients and a fitting grid");
        book.craftableOnly = true;
        const std::vector<CraftRecipeId> craftableOnly =
            filteredRecipes(book, bookInventory, 2);
        passed &= expect(craftableOnly.size() == 2
                         && craftableOnly[0] == CraftRecipeId::Sticks
                         && craftableOnly[1] == CraftRecipeId::CraftingTable,
                         "the craftable filter hides recipes you cannot make");
        book.craftableOnly = false;
        book.tab = static_cast<int>(RecipeTab::Tools);
        const std::vector<CraftRecipeId> toolRecipes = filteredRecipes(book, bookInventory, 3);
        passed &= expect(!toolRecipes.empty()
                         && std::all_of(toolRecipes.begin(), toolRecipes.end(),
                                        [](CraftRecipeId id) {
                                            return recipeTabOf(id) == RecipeTab::Tools;
                                        }),
                         "the tools tab lists only tool recipes");
        book.tab = static_cast<int>(RecipeTab::All);
        passed &= expect(appendSearchCharacter(book, 'B') && appendSearchCharacter(book, 'e')
                         && appendSearchCharacter(book, 'D')
                         && book.search == "BeD"
                         && filteredRecipes(book, bookInventory, 3).size() == 1
                         && eraseSearchCharacter(book) && eraseSearchCharacter(book)
                         && eraseSearchCharacter(book)
                         && !eraseSearchCharacter(book)
                         && !appendSearchCharacter(book, 7)
                         && !appendSearchCharacter(book, '-')
                         && !appendSearchCharacter(book, 200),
                         "search is case-insensitive and only accepts letters, digits and spaces");
        book.page = 5;
        clampRecipePage(book, 6);
        passed &= expect(book.page == 0 && recipePageCount(0) == 1
                         && recipePageCount(20) == 1 && recipePageCount(21) == 2,
                         "recipe pages are clamped and counted per 20 recipes");
    }

    {
        constexpr int FontSize = 128;
        std::vector<unsigned char> font(static_cast<std::size_t>(FontSize) * FontSize * 4, 0);
        const auto ink = [&](int x, int y) {
            font[(static_cast<std::size_t>(y) * FontSize + static_cast<std::size_t>(x)) * 4 + 3] = 255;
        };
        for (int y = 0; y < 7; ++y) {
            for (int x = 0; x < 5; ++x) ink(8 + x, 32 + y);  // 'A': 5 columns wide
            ink(72 + 2, 48 + y);                               // 'i': one column
        }
        std::array<float, 256> advance{};
        passed &= expect(computeGlyphAdvances(font.data(), FontSize, FontSize, advance)
                         && advance[65] == 6.0f && advance[105] == 4.0f
                         && advance[32] == 4.0f && advance[66] == 0.0f
                         && !computeGlyphAdvances(font.data(), FontSize, FontSize / 2, advance),
                         "font advances come from each glyph's rightmost opaque column");

        std::vector<unsigned char> panel(16 * 16 * 4, 0);
        for (int y = 1; y < 4; ++y) {
            for (int x = 1; x < 5; ++x) panel[(static_cast<std::size_t>(y) * 16 + static_cast<std::size_t>(x)) * 4 + 3] = 255;
        }
        PixelOrigin origin;
        passed &= expect(findOpaqueOrigin(panel.data(), 16, 16, origin)
                         && origin.x == 1 && origin.y == 1
                         && opaqueFraction(panel.data(), 16, 16, 1, 1, 4, 3) == 1.0f
                         && opaqueFraction(panel.data(), 16, 16, 0, 0, 4, 3) < 1.0f
                         && opaqueFraction(panel.data(), 16, 16, 14, 14, 4, 4) == 0.0f,
                         "GUI panels are located by their first opaque pixel");
    }

    world.clear();
    return passed ? 0 : 1;
}
