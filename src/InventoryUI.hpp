#pragma once

#include "BannerPatterns.hpp" // LOOM

#include "Chest.hpp"
#include "Crafting.hpp"
#include "EnchantBook.hpp" // ENCHANT_UI_V2
#include "EnchantingTable.hpp"
#include "Furnace.hpp"
#include "Inventory.hpp"
#include "MerchantView.hpp" // VILLAGER_TRADES
#include "RecipeBook.hpp"
#include "StatusEffects.hpp"
#include "SurvivalStats.hpp"
#include "UiAssets.hpp"

#include <GL/glew.h>

#include <string>
#include <tuple>
#include <utility>
#include <vector>
class DroppedItems;

class InventoryUI {
  public:
    bool initialize();
    // Black fade (0..1) plus an optional centred message; drawn last.
    void drawSleepOverlay(int width, int height, float fade, const char* message);
    // ADVANCEMENTS: a small panel in the top right corner.
    void drawToast(int width, int height, const char* title, const char* text);
    // Optional vanilla textures (font, backgrounds, icons); may be null.
    void setAssets(const UiAssets* newAssets) {
        assets = newAssets;
    }
    void clear();
    void draw(int width, int height, const Inventory& inventory, const ItemStack& carried,
              double cursorX, double cursorY, bool inventoryOpen, bool craftingOpen,
              int craftingGridSize, const std::array<ItemStack, 9>& craftingGrid,
              const RecipeBookState& recipeBook, const std::vector<CraftRecipeId>& recipes,
              GLuint atlas, GLuint uiAtlas, GLuint modelProgram, const DroppedItems& models,
              const SurvivalStats& survival, int armorPoints, const StatusEffects& effects);
    // The inventory panel re-centres when the recipe book opens, so every
    // hit-test needs to know whether the book is open.
    bool panelContains(int width, int height, double cursorX, double cursorY,
                       bool recipeBookOpen = false) const;
    int slotAt(int width, int height, double cursorX, double cursorY, bool inventoryOpen,
               bool recipeBookOpen = false) const;
    int craftingSlotAt(int width, int height, double cursorX, double cursorY, bool inventoryOpen,
                       bool craftingOpen, int craftingGridSize, bool recipeBookOpen = false) const;
    bool craftingOutputAt(int width, int height, double cursorX, double cursorY,
                          int craftingGridSize, bool recipeBookOpen = false) const;
    // 0..3 = helmet, chestplate, leggings, boots (survival inventory only), or -1.
    int armorSlotAt(int width, int height, double cursorX, double cursorY, bool inventoryOpen,
                    bool recipeBookOpen = false) const;
    // Furnace screen: 0 = input, 1 = fuel, 2 = output, -1 = none.
    int furnaceSlotAt(int width, int height, double cursorX, double cursorY) const;
    // NAUTILUS_SCREEN: while on, the furnace slots are the saddle (0) and armor (1) slots.
    void setNautilusMode(bool value) {
        nautilusMode = value;
    }
    // HOPPER_UI: while on, the chest screen is a hopper: chestSlotAt returns 0..4 only.
    void setHopperMode(bool value) {
        hopperMode = value;
    }
    // REDSTONE_DISPENSER_UI: the hopper screen as a 3x3 dispenser / dropper screen
    void setDispenserMode(bool on, bool dropper = false,
                          bool crafter = false) { // CRAFTER: the third kind
        dispenserMode = on;
        dropperMode = dropper;
        crafterMode = crafter;
    }
    bool dispenserScreen() const {
        return dispenserMode;
    }
    bool crafterScreen() const {
        return crafterMode;
    }
    int hopperSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawHopper(int width, int height, const Inventory& inventory, const ItemStack& carried,
                    double cursorX, double cursorY, const ChestState& hopper, GLuint atlas,
                    GLuint uiAtlas, bool crafterPowered = false);
    void drawNautilus(int width, int height, const Inventory& inventory, const ItemStack& carried,
                      double cursorX, double cursorY, const FurnaceState& slots, GLuint atlas,
                      GLuint uiAtlas);
    void drawFurnace(int width, int height, const Inventory& inventory, const ItemStack& carried,
                     double cursorX, double cursorY, const FurnaceState& furnace,
                     Block furnaceBlock, GLuint atlas, GLuint uiAtlas);
    // Chest screen: 0..26 = chest slot, -1 = none.
    int chestSlotAt(int width, int height, double cursorX, double cursorY) const;
    // 0..2 = bottle slots, 3 = plank fuel.
    int brewingStandSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawBrewingStand(int width, int height, const Inventory& inventory,
                          const ItemStack& carried, double cursorX, double cursorY,
                          const ChestState& state, float brewProgress, GLuint atlas,
                          GLuint uiAtlas);
    // 0 = input, 1 = output, 2..3 = the two Stone recipes.
    int stonecutterSlotAt(int width, int height, double cursorX, double cursorY,
                          bool hasStoneInput) const;
    // STONECUTTER_SCROLL: the recipe grid shows 12 recipes; the rest is reached by scrolling.
    void scrollStonecutter(int rows); // wheel: +1 = one row down, -1 = one row up
    bool stonecutterScrollerAt(int width, int height, double cursorX, double cursorY) const;
    void dragStonecutterScroll(int width, int height, double cursorY);
    void resetStonecutterScroll() {
        stonecutterScrollRow = 0;
    }
    void drawStonecutter(int width, int height, const Inventory& inventory,
                         const ItemStack& carried, double cursorX, double cursorY,
                         const ChestState& state, int selectedRecipe, GLuint atlas, GLuint uiAtlas);
    // ENCHANTING: the item/lapis slots and the three current offer buttons.
    void drawEnchantingTable(int width, int height, const Inventory& inventory,
                             const ItemStack& carried, double cursorX, double cursorY,
                             const ChestState& state, const std::array<EnchantmentOffer, 3>& offers,
                             GLuint atlas, GLuint uiAtlas, int experienceLevel,
                             std::uint32_t enchantmentSeed);
    int enchantingTableSlotAt(int width, int height, double cursorX, double cursorY) const;
    // VILLAGER_TRADES: the trading screen (a 276 x 166 panel; the player inventory sits
    // 100 px further right than on the other screens).
    void drawMerchant(int width, int height, const Inventory& inventory, const ItemStack& carried,
                      double cursorX, double cursorY, const MerchantView& view, GLuint atlas,
                      GLuint uiAtlas);
    // 0..35 = inventory slot (27 main slots, then the hotbar), -1 = none.
    int merchantInventorySlotAt(int width, int height, double cursorX, double cursorY) const;
    // 0, 1 = payment slots, 2 = result slot, -1 = none.
    int merchantTradeSlotAt(int width, int height, double cursorX, double cursorY) const;
    // Index of the offer under the cursor (row + scroll), or -1.
    int merchantOfferAt(int width, int height, double cursorX, double cursorY, int offerCount,
                        int scroll) const;
    bool merchantScrollerAt(int width, int height, double cursorX, double cursorY,
                            int offerCount) const;
    int merchantScrollFromCursor(int width, int height, double cursorY, int offerCount) const;
    bool merchantPanelContains(int width, int height, double cursorX, double cursorY) const;
    // LOOM: 0 = banner, 1 = dye, 2 = result, 3.. = pattern buttons, -1 = none.
    int loomSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawLoom(int width, int height, const Inventory& inventory, const ItemStack& carried,
                  double cursorX, double cursorY, const ChestState& state, int pattern,
                  int scrollRow, GLuint atlas, GLuint uiAtlas);
    // ANVIL: 0 = item, 1 = sacrifice / material, 2 = result, -1 = none.
    int anvilSlotAt(int width, int height, double cursorX, double cursorY) const;
    // SMITHING: the anvil screen with the smithing table's slots (0 = gear, 1 = ingot, 2 = result).
    void setSmithingMode(bool value) {
        smithingMode = value;
    }
    void drawAnvil(int width, int height, const Inventory& inventory, const ItemStack& carried,
                   double cursorX, double cursorY, const ChestState& state, int experienceLevel,
                   GLuint atlas, GLuint uiAtlas);
    // REDSTONE_GRINDSTONE: 0 / 1 = inputs, 2 = result, -1 = none.
    int grindstoneSlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawGrindstone(int width, int height, const Inventory& inventory, const ItemStack& carried,
                        double cursorX, double cursorY, const ChestState& state, GLuint atlas,
                        GLuint uiAtlas);
    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.
    int cartographySlotAt(int width, int height, double cursorX, double cursorY) const;
    void drawCartography(int width, int height, const Inventory& inventory,
                         const ItemStack& carried, double cursorX, double cursorY,
                         const ChestState& state, GLuint atlas, GLuint uiAtlas);
    void drawChest(int width, int height, const Inventory& inventory, const ItemStack& carried,
                   double cursorX, double cursorY, const ChestState& chest, GLuint atlas,
                   GLuint uiAtlas, const char* containerName = "Chest");
    bool toggleRecipeBookButtonAt(int width, int height, double cursorX, double cursorY,
                                  int craftingGridSize, bool& recipeBookOpen) const;
    // Index into the visible recipe list (page * 20 + slot), or -1.
    int recipeAt(int width, int height, double cursorX, double cursorY, bool recipeBookOpen,
                 std::size_t recipeCount, int page) const;
    int recipeTabAt(int width, int height, double cursorX, double cursorY,
                    bool recipeBookOpen) const;
    bool recipeFilterButtonAt(int width, int height, double cursorX, double cursorY,
                              bool recipeBookOpen) const;
    bool recipeSearchBoxAt(int width, int height, double cursorX, double cursorY,
                           bool recipeBookOpen) const;
    // -1 = previous page, +1 = next page, 0 = neither.
    int recipePageButtonAt(int width, int height, double cursorX, double cursorY,
                           bool recipeBookOpen, int pageCount, int page) const;

  private:
    GLuint program{0};
    GLuint vao{0};
    GLuint vbo{0};
    std::vector<float> vertices;
    std::vector<float> blockVertices; // cubes textured from the block atlas
    std::vector<float> chestVertices;
    GLuint blockAtlas{0};
    GLuint uiTextureAtlas{0};
    float iconAlpha{1.0f};
    std::vector<float> textVertices;
    std::vector<std::tuple<GLuint, GLuint, std::vector<float>>> glintBatches;
    std::array<std::vector<float>, 3> hudIconVertices;
    std::array<std::vector<float>, 3> hudOutlineVertices;
    std::vector<float> hudFallbackVertices;
    const UiAssets* assets{nullptr};
    int stonecutterScrollRow{0};   // first visible row of the recipe grid (STONECUTTER_SCROLL)
    int stonecutterRecipeTotal{0}; // recipes of the current input, set while drawing
    bool hopperMode{false};        // HOPPER_UI
    bool dispenserMode{false};     // REDSTONE_DISPENSER_UI
    bool dropperMode{false};
    bool crafterMode{false};  // CRAFTER
    bool nautilusMode{false}; // NAUTILUS_SCREEN
    // VILLAGER_TRADES: sprites of the trading screen, and standalone icons of the items that
    // are not in the UI atlas (0 = emerald, 1 = beetroot)
    GLuint merchantTextures[9]{};
    int merchantSizes[9][2]{};
    bool merchantTried{false};
    void loadMerchantTextures();
    GLuint extraItemTextures[2]{};
    bool extraItemTried[2]{};
    GLuint extraItemTexture(CraftItem item);
    // ENCHANT_UI_V2: animated book of the enchanting screen
    EnchantBook enchantBook;
    GLuint enchantBookTarget{0};
    int enchantBookTargetSize[2]{0, 0};
    bool drawEnchantBook(int width, int height, float left, float top, float scale);
    GLuint anvilTextures[4]{}; // ANVIL: panel, error arrow, disabled name field, smithing panel
    int anvilSizes[4][2]{};
    bool smithingMode{false};
    bool anvilTried{false};
    GLuint grindstoneTexture{0}; // REDSTONE_GRINDSTONE
    int grindstoneSize[2]{0, 0};
    bool grindstoneTried{false};
    // LOOM: panel, button, selected, hovered, scroller, empty banner / dye / pattern slot
    GLuint loomTextures[9]{}; // the last one is the moving scroller
    int loomSizes[9][2]{};
    bool loomTried{false};
    GLuint nautilusPanel{0};
    bool nautilusPanelTried{false};
    GLuint hopperPanel{0}; // HOPPER_POLISH: gui/hopper.png (loaded on first use)
    bool hopperPanelTried{false};
    int hopperPanelSize[2]{0, 0};
    // CARTOGRAPHY: panel, map frame, scaled / duplicated map, locked, error (loaded on first use)
    static constexpr int CartographyTextureCount = 6;
    GLuint cartographyTextures[CartographyTextureCount]{};
    int cartographySizes[CartographyTextureCount][2]{};
    bool cartographyTried{false};

    void addQuad(float x, float y, float width, float height, float red, float green, float blue,
                 float alpha, bool textured, float u0 = 0.0f, float v0 = 0.0f, float u1 = 0.0f,
                 float v1 = 0.0f);
    void addCount(float x, float y, int count, float scale);
    void addText(float x, float y, const char* text, float scale, float red = 1.0f,
                 float green = 1.0f, float blue = 1.0f, bool shadow = true);
    void addSlot(float x, float y, float size, bool selected);
    void addSlotHover(float x, float y, float size);
    void addInsetSlot(float x, float y, float size);
    void addPanel(float x, float y, float width, float height, float unit);
    void addToolIcon(float x, float y, float size, const ItemStack& item);
    void addArmorIcon(float x, float y, float size, ArmorType armor, int durability = 0,
                      bool enchanted = false);
    void addCraftItemIcon(float x, float y, float size, CraftItem item, int durability = 0);
    // LOOM: a flat banner (cloth, pole, painted layers) in a square of the given size.
    void addBannerFlat(float x, float y, float size, int color,
                       const std::vector<BannerLayer>& layers, float clothHeight = 0.0f);
    void addBlockIcon(float x, float y, float size, Block block);
    void drawSurvivalHud(int width, int height, const SurvivalStats& survival, int armorPoints,
                         GLuint uiAtlas);
    void drawStatusEffects(int width, int height, bool inventoryOpen,
                           const StatusEffects& statusEffects, GLuint uiAtlas,
                           float panelRight = 0.0f, float panelTop = 0.0f, float panelScale = 1.0f);
    void drawVertices(int width, int height, GLuint atlas);
    void flush(const std::vector<float>& data, GLuint texture, int width, int height,
               GLuint glintTexture = 0);
    void addGlintQuad(float x, float y, float size, GLuint baseTexture, GLuint glintTexture,
                      float u0, float v0, float u1, float v1);
    float textWidth(const std::string& text, float scale) const;
    // ENCHANT_TOOLTIP_V2: one line of plain text (addText / textWidth split lines and colours)
    void addTextLine(float x, float y, const char* text, float scale, float red, float green,
                     float blue, bool shadow);
    float textWidthLine(const std::string& text, float scale) const;
    void addStackCount(float boxX, float boxY, float scale, int count);
    static int slotSize(int width, int height);
    static int gameHotbarSlotSize(int width, int height);
    static float hotbarY(int height, int size, bool inventoryOpen);
    std::vector<std::pair<GLuint, std::vector<float>>> armorBatches;
};
