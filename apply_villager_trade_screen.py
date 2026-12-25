#!/usr/bin/env python3
"""apply_villager_trade_screen.py

Run from the project root AFTER the four previous villager scripts
(model_fix, profession, farmer, trading):

    python3 apply_villager_trade_screen.py            # apply
    python3 apply_villager_trade_screen.py --revert   # restore the .screenbak files

Right-click a villager that has a job (a farmer: put a composter near it) and the trading
screen opens, like vanilla's MerchantScreen:
  * offers on the left (7 rows, scroll bar and mouse wheel), price slots and result slot on
    the right, villager level and xp bar, "sold out" mark, tooltips;
  * click an offer: the price moves from your inventory into the payment slots; take the
    result with a click (shift-click: trade again and again);
  * closing the screen gives the payment items back; the villager stands still and looks at
    you while the screen is open, and the screen closes if it dies or you walk 8 blocks away.

New files:  src/MerchantView.hpp, src/entities/mobs/passive/villager/VillagerTradeMenu.hpp,
            VillagerTradeGoal.hpp
Patched:    VillagerTrades.hpp, Villager.hpp/.cpp, src/InventoryUI.hpp/.cpp, src/main.cpp
Icons:      assets/textures/items/emerald.png and beetroot.png are created as simple
            PLACEHOLDERS if missing - replace them with the vanilla item textures.
Layout:     assets/textures/gui/villager.png (276 x 166 panel; gui/container/villager.png also
            works) and the sprites in assets/textures/gui/villager/. Missing sprites fall back
            to flat shapes, a missing panel to a drawn one.
"""
import re
import shutil
import struct
import sys
import zlib
from pathlib import Path

DIR = Path("src/entities/mobs/passive/villager")
F_TRADES = DIR / "VillagerTrades.hpp"
F_VILLAGER_HPP = DIR / "Villager.hpp"
F_VILLAGER_CPP = DIR / "Villager.cpp"
F_UI_HPP = Path("src/InventoryUI.hpp")
F_UI_CPP = Path("src/InventoryUI.cpp")
F_MAIN = Path("src/main.cpp")
NEW_FILES = {
    Path("src/MerchantView.hpp"): "MERCHANT_VIEW",
    DIR / "VillagerTradeMenu.hpp": "TRADE_MENU",
    DIR / "VillagerTradeGoal.hpp": "TRADE_GOAL",
}
BAK = ".screenbak"
MARK = "VILLAGER-TRADES-UI"

NEW_FILE_TEXT = {
    "MERCHANT_VIEW": r"""// VILLAGER-TRADES-UI
#pragma once

#include "Inventory.hpp"

#include <array>
#include <string>
#include <vector>

// What the trading screen shows (filled every frame by villager_trades::TradeMenu::view()).
struct MerchantOfferView {
    ItemStack costA;
    ItemStack costB;      // empty when the offer has a single price item
    ItemStack result;
    bool outOfStock{false};
};

struct MerchantView {
    std::string title;       // "Farmer"
    std::string levelName;   // "Novice"; empty = no level in the title
    int level{1};
    int xp{0};
    int xpMin{0};            // xp at the start of the current level
    int xpMax{0};            // xp needed for the next level; 0 = max level (no bar)
    int futureXp{0};         // xp the selected trade will give
    int selected{0};
    int scroll{0};
    std::vector<MerchantOfferView> offers;
    std::array<ItemStack, 3> slots{};   // payment A, payment B, result
};
""",
    "TRADE_MENU": r"""// VILLAGER-TRADES-UI
#pragma once

#include "Inventory.hpp"
#include "MerchantView.hpp"
#include "entities/mobs/passive/villager/VillagerTrades.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cstddef>
#include <functional>
#include <string>

namespace villager_trades {

inline ItemStack makeStack(CraftItem item, int count) {
    ItemStack stack;
    stack.craftItem = item;
    stack.count = count;
    return stack;
}

// The logic of the trading screen (vanilla MerchantMenu + MerchantContainer +
// MerchantResultSlot): two payment slots, a result slot, the selected offer, the scroll.
class TradeMenu {
public:
    static constexpr int VisibleRows = 7;

    std::array<ItemStack, 3> slots{};   // 0, 1 = payment, 2 = result
    int selected{0};
    int scroll{0};

    bool isOpen() const { return trader != nullptr; }
    int offerCount() const { return trader != nullptr ? static_cast<int>(trader->offers.size()) : 0; }

    void open(TraderState& state, int reputation = 0) {
        trader = &state;
        reputationValue = reputation;
        slots = {};
        selected = 0;
        scroll = 0;
        activeIndex = -1;
        futureXp = 0;
        updateSellItem();
    }

    // Payment items go back to the player; what does not fit is dropped.
    void close(Inventory& inventory, const std::function<void(const ItemStack&)>& drop) {
        for (int index = 0; index < 2; ++index) {
            ItemStack stack = slots[static_cast<std::size_t>(index)];
            slots[static_cast<std::size_t>(index)] = {};
            if (!insertStack(inventory, stack) && !stack.empty() && drop) drop(stack);
        }
        slots[2] = {};
        trader = nullptr;
        activeIndex = -1;
        futureXp = 0;
    }

    void scrollBy(int rows) {
        scroll = std::clamp(scroll + rows, 0, std::max(0, offerCount() - VisibleRows));
    }

    // Picks an offer and moves its price from the inventory into the payment slots.
    void selectOffer(int index, Inventory& inventory) {
        if (trader == nullptr || index < 0 || index >= offerCount()) return;
        selected = index;
        updateSellItem();
        // 1) payment items already there go back to the inventory
        for (int slot = 0; slot < 2; ++slot) {
            ItemStack& stack = slots[static_cast<std::size_t>(slot)];
            if (stack.empty()) continue;
            ItemStack moving = stack;
            insertStack(inventory, moving);
            stack = moving;
        }
        // 2) only when both are free: fill them for this offer
        if (slots[0].empty() && slots[1].empty()) {
            const TradeOffer& offer = trader->offers[static_cast<std::size_t>(index)];
            fillPayment(0, offer.wants.item, inventory);
            if (offer.additionalWants.item != CraftItem::None) {
                fillPayment(1, offer.additionalWants.item, inventory);
            }
        }
        updateSellItem();
    }

    // Click on payment slot 0 or 1.
    void clickPayment(int slot, ItemStack& carried, bool leftClick, bool shift,
                      Inventory& inventory) {
        if (slot < 0 || slot > 1) return;
        ItemStack& target = slots[static_cast<std::size_t>(slot)];
        if (shift && carried.empty()) {
            ItemStack moving = target;
            insertStack(inventory, moving);
            target = moving;
        } else if (leftClick) {
            placeCarried(target, carried);
        } else {
            splitCarried(target, carried);
        }
        updateSellItem();
    }

    // Click on the result slot. Shift trades again and again while the result fits.
    void clickResult(ItemStack& carried, bool shift, Inventory& inventory) {
        if (trader == nullptr) return;
        if (shift) {
            for (int guard = 0; guard < 512 && canTake(); ++guard) {
                ItemStack result = slots[2];
                Inventory trial = inventory;   // all or nothing
                if (!insertStack(trial, result)) break;
                inventory = trial;
                completeTrade();
            }
            return;
        }
        if (!canTake()) return;
        const ItemStack result = slots[2];
        if (carried.empty()) {
            carried = result;
        } else if (stacksMerge(carried, result)
                   && carried.count + result.count <= stackLimit(result)) {
            carried.count += result.count;
        } else {
            return;
        }
        completeTrade();
    }

    // Finds the offer for the payment slots and puts its result in slot 2
    // (vanilla MerchantContainer.updateSellItem).
    void updateSellItem() {
        activeIndex = -1;
        futureXp = 0;
        slots[2] = {};
        if (trader == nullptr) return;
        ItemStack buyA;
        ItemStack buyB;
        if (slots[0].empty()) {
            buyA = slots[1];
        } else {
            buyA = slots[0];
            buyB = slots[1];
        }
        if (buyA.empty()) return;
        int index = recipeFor(buyA, buyB);
        if (index < 0 || soldOut(index)) {
            activeIndex = index;
            index = recipeFor(buyB, buyA);
        }
        if (index >= 0 && !soldOut(index)) {
            const TradeOffer& offer = trader->offers[static_cast<std::size_t>(index)];
            activeIndex = index;
            slots[2] = makeStack(offer.gives.item, offer.gives.count);
            futureXp = offer.xp;
        }
    }

    MerchantView view() const {
        MerchantView out;
        out.slots = slots;
        if (trader == nullptr) return out;
        std::string name = VillagerModel::professionName(trader->job());
        if (!name.empty()) name[0] = static_cast<char>(std::toupper(static_cast<unsigned char>(name[0])));
        out.title = name;
        out.level = trader->level;
        out.levelName = levelName(trader->level);
        out.xp = trader->xp;
        out.xpMin = TraderState::xpAtLevelStart(trader->level);
        out.xpMax = TraderState::xpToLevelUp(trader->level);
        out.futureXp = futureXp;
        out.selected = std::clamp(selected, 0, std::max(0, offerCount() - 1));
        out.scroll = std::clamp(scroll, 0, std::max(0, offerCount() - VisibleRows));
        for (const TradeOffer& offer : trader->offers) {
            MerchantOfferView entry;
            entry.costA = makeStack(offer.wants.item, priceOf(offer));
            if (offer.additionalWants.item != CraftItem::None) {
                entry.costB = makeStack(offer.additionalWants.item, offer.additionalWants.count);
            }
            entry.result = makeStack(offer.gives.item, offer.gives.count);
            entry.outOfStock = offer.soldOut();
            out.offers.push_back(entry);
        }
        return out;
    }

    static const char* levelName(int level) {
        static const char* const names[] = {"Novice", "Apprentice", "Journeyman", "Expert", "Master"};
        return (level >= 1 && level <= 5) ? names[level - 1] : "";
    }

private:
    TraderState* trader{nullptr};
    int reputationValue{0};
    int activeIndex{-1};
    int futureXp{0};

    static bool isItem(const ItemStack& stack, CraftItem item) {
        return stack.isCraftItem() && stack.craftItem == item;
    }
    static int stackLimit(const ItemStack& stack) {
        return stack.isCraftItem() ? craftItemStackLimit(stack.craftItem)
                                   : Inventory::MaximumStackSize;
    }
    int priceOf(const TradeOffer& offer) const {
        return TraderState::priceFor(offer.wants.count, offer.reputationDiscount, reputationValue);
    }
    bool soldOut(int index) const {
        return trader->offers[static_cast<std::size_t>(index)].soldOut();
    }

    // vanilla MerchantOffer.satisfiedBy
    bool satisfiedBy(const TradeOffer& offer, const ItemStack& a, const ItemStack& b) const {
        if (!isItem(a, offer.wants.item) || a.count < priceOf(offer)) return false;
        if (offer.additionalWants.item != CraftItem::None) {
            return isItem(b, offer.additionalWants.item) && b.count >= offer.additionalWants.count;
        }
        return b.empty();
    }

    // vanilla MerchantOffers.getRecipeFor (a hint of 0 scans every offer)
    int recipeFor(const ItemStack& a, const ItemStack& b) const {
        const int size = offerCount();
        if (selected > 0 && selected < size) {
            return satisfiedBy(trader->offers[static_cast<std::size_t>(selected)], a, b)
                ? selected : -1;
        }
        for (int index = 0; index < size; ++index) {
            if (satisfiedBy(trader->offers[static_cast<std::size_t>(index)], a, b)) return index;
        }
        return -1;
    }

    bool paymentFor(const TradeOffer& offer, int& first, int& second) const {
        if (satisfiedBy(offer, slots[0], slots[1])) {
            first = 0;
            second = 1;
            return true;
        }
        if (satisfiedBy(offer, slots[1], slots[0])) {
            first = 1;
            second = 0;
            return true;
        }
        return false;
    }

    bool canTake() const {
        if (trader == nullptr || activeIndex < 0 || slots[2].empty()) return false;
        const TradeOffer& offer = trader->offers[static_cast<std::size_t>(activeIndex)];
        int first = 0;
        int second = 0;
        return !offer.soldOut() && paymentFor(offer, first, second);
    }

    // vanilla MerchantResultSlot.onTake: the payment is used up, the villager gets its xp.
    void completeTrade() {
        const TradeOffer offer = trader->offers[static_cast<std::size_t>(activeIndex)];
        int first = 0;
        int second = 1;
        if (paymentFor(offer, first, second)) {
            ItemStack& a = slots[static_cast<std::size_t>(first)];
            a.count -= priceOf(offer);
            if (a.count <= 0) a = {};
            if (offer.additionalWants.item != CraftItem::None) {
                ItemStack& b = slots[static_cast<std::size_t>(second)];
                b.count -= offer.additionalWants.count;
                if (b.count <= 0) b = {};
            }
        }
        trader->recordTrade(static_cast<std::size_t>(activeIndex));
        updateSellItem();
    }

    // vanilla MerchantMenu.moveFromInventoryToPaymentSlot: moves up to a full stack.
    void fillPayment(int slot, CraftItem item, Inventory& inventory) {
        ItemStack& payment = slots[static_cast<std::size_t>(slot)];
        const int limit = craftItemStackLimit(item);
        for (std::size_t index = 0; index < Inventory::SlotCount; ++index) {
            const ItemStack& held = inventory.slot(index);
            if (!isItem(held, item)) continue;
            if (!payment.empty() && !isItem(payment, item)) continue;
            const int have = payment.empty() ? 0 : payment.count;
            const int moving = std::min(limit - have, held.count);
            if (moving <= 0) continue;
            if (payment.empty()) payment = makeStack(item, 0);
            payment.count += moving;
            inventory.remove(index, moving);
            if (payment.count >= limit) break;
        }
    }
};

}  // namespace villager_trades
""",
    "TRADE_GOAL": r"""// VILLAGER-TRADES-UI
#pragma once

#include "entities/ai/goal/Goal.hpp"
#include "entities/core/Mob.hpp"
#include "entities/mobs/passive/villager/Villager.hpp"

// While a player has the trading screen open the villager stands still and looks at them.
class TradeWithPlayerGoal : public Goal {
public:
    explicit TradeWithPlayerGoal(Villager& owner) : villager(owner) {
        setFlags(Flag::Move | Flag::Look);
    }

    bool canUse() override { return villager.isTrading(); }
    bool canContinueToUse() override { return villager.isTrading(); }
    bool requiresUpdateEveryTick() const override { return true; }
    void start() override { villager.navigation.stop(); }
    void tick() override {
        const Vec3 player = villager.playerFeet();
        villager.lookControl.setLookAt(player.x, player.y + 1.62f, player.z);
    }

private:
    Villager& villager;
};
""",
}
UI_CPP_APPEND = r"""
// ============================================================================================
// VILLAGER_TRADES: the trading screen (vanilla MerchantScreen; panel gui/villager.png and the
// sprites in gui/villager/). Panel 276 x 166: offers on the left, payment slots and result
// slot on the right, the player inventory 100 px to the right of the usual place.
// ============================================================================================
namespace merchant_ui {
enum Texture { Panel, OutOfStock, Arrow, ArrowOutOfStock, Scroller, ScrollerDisabled,
               XpBackground, XpCurrent, XpResult, Count };
constexpr int VisibleRows = 7;
constexpr float PanelWidth = 276.0f;
constexpr float PanelHeight = 166.0f;
}

static Layout merchantLayout(int width, int height) {
    Layout layout;
    const float scale = std::clamp(
        std::floor(std::min((static_cast<float>(width) - 8.0f) / 280.0f,
                            static_cast<float>(height) / 190.0f)), 1.0f, 6.0f);
    layout.s = scale;
    const float panelWidth = merchant_ui::PanelWidth * scale;
    const float panelHeight = merchant_ui::PanelHeight * scale;
    layout.panel = {(static_cast<float>(width) - panelWidth) * 0.5f,
                    (static_cast<float>(height) - panelHeight) * 0.5f, panelWidth, panelHeight};
    return layout;
}

// Frame of an inventory slot: 0..26 = main inventory, 27..35 = hotbar.
static Rect merchantInventoryRect(const Layout& layout, int slot) {
    const int mainSlots = static_cast<int>(Inventory::MainSlotCount);
    if (slot < mainSlots) {
        return guiRect(layout, 107.0f + 18.0f * static_cast<float>(slot % 9),
                       83.0f + 18.0f * static_cast<float>(slot / 9), 18.0f, 18.0f);
    }
    return guiRect(layout, 107.0f + 18.0f * static_cast<float>(slot - mainSlots), 141.0f,
                   18.0f, 18.0f);
}

// 0, 1 = payment slots, 2 = result slot.
static Rect merchantTradeRect(const Layout& layout, int index) {
    static const float x[3] = {135.0f, 161.0f, 219.0f};
    return guiRect(layout, x[index], 36.0f, 18.0f, 18.0f);
}

static Rect merchantRowRect(const Layout& layout, int row) {
    return guiRect(layout, 5.0f, 18.0f + 20.0f * static_cast<float>(row), 88.0f, 20.0f);
}

int InventoryUI::merchantInventorySlotAt(int width, int height, double cursorX,
                                         double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = merchantLayout(width, height);
    for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
        if (merchantInventoryRect(layout, slot).contains(static_cast<float>(cursorX),
                                                         static_cast<float>(cursorY))) {
            return slot;
        }
    }
    return -1;
}

int InventoryUI::merchantTradeSlotAt(int width, int height, double cursorX,
                                     double cursorY) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = merchantLayout(width, height);
    for (int index = 0; index < 3; ++index) {
        if (merchantTradeRect(layout, index).contains(static_cast<float>(cursorX),
                                                      static_cast<float>(cursorY))) {
            return index;
        }
    }
    return -1;
}

int InventoryUI::merchantOfferAt(int width, int height, double cursorX, double cursorY,
                                 int offerCount, int scroll) const {
    if (width <= 0 || height <= 0) return -1;
    const Layout layout = merchantLayout(width, height);
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        if (scroll + row >= offerCount) break;
        if (merchantRowRect(layout, row).contains(static_cast<float>(cursorX),
                                                  static_cast<float>(cursorY))) {
            return scroll + row;
        }
    }
    return -1;
}

bool InventoryUI::merchantScrollerAt(int width, int height, double cursorX, double cursorY,
                                     int offerCount) const {
    if (width <= 0 || height <= 0 || offerCount <= merchant_ui::VisibleRows) return false;
    const Layout layout = merchantLayout(width, height);
    return guiRect(layout, 94.0f, 18.0f, 6.0f, 140.0f)
        .contains(static_cast<float>(cursorX), static_cast<float>(cursorY));
}

int InventoryUI::merchantScrollFromCursor(int width, int height, double cursorY,
                                          int offerCount) const {
    const int maxScroll = std::max(0, offerCount - merchant_ui::VisibleRows);
    if (width <= 0 || height <= 0 || maxScroll == 0) return 0;
    const Layout layout = merchantLayout(width, height);
    const float top = layout.panel.y + 18.0f * layout.s;
    float scrolling = (static_cast<float>(cursorY) - top - 13.5f * layout.s)
        / (112.0f * layout.s);   // bar height 139 - scroller height 27
    scrolling = scrolling * static_cast<float>(maxScroll) + 0.5f;
    return std::clamp(static_cast<int>(scrolling), 0, maxScroll);
}

bool InventoryUI::merchantPanelContains(int width, int height, double cursorX,
                                        double cursorY) const {
    if (width <= 0 || height <= 0) return false;
    return merchantLayout(width, height).panel.contains(static_cast<float>(cursorX),
                                                        static_cast<float>(cursorY));
}

void InventoryUI::loadMerchantTextures() {
    if (merchantTried) return;
    merchantTried = true;
    static const char* const files[merchant_ui::Count] = {
        "assets/textures/gui/villager.png",
        "assets/textures/gui/villager/out_of_stock.png",
        "assets/textures/gui/villager/trade_arrow.png",
        "assets/textures/gui/villager/trade_arrow_out_of_stock.png",
        "assets/textures/gui/villager/scroller.png",
        "assets/textures/gui/villager/scroller_disabled.png",
        "assets/textures/gui/villager/experience_bar_background.png",
        "assets/textures/gui/villager/experience_bar_current.png",
        "assets/textures/gui/villager/experience_bar_result.png"
    };
    for (int index = 0; index < merchant_ui::Count; ++index) {
        LoadedImage image;
        bool loaded = loadPngRgba(files[index], image);
        if (!loaded && index == merchant_ui::Panel) {
            loaded = loadPngRgba("assets/textures/gui/container/villager.png", image);
        }
        if (!loaded) continue;
        while (glGetError() != GL_NO_ERROR) {}
        merchantTextures[index] = createTexture(image);
        if (merchantTextures[index] == 0) {
            while (glGetError() != GL_NO_ERROR) {}
            merchantTextures[index] = createTexture(image);
        }
        merchantSizes[index][0] = image.width;
        merchantSizes[index][1] = image.height;
    }
}

// Emerald and beetroot are not in the UI atlas: their icons are standalone textures.
GLuint InventoryUI::extraItemTexture(CraftItem item) {
    const int slot = item == CraftItem::Emerald ? 0 : 1;
    if (extraItemTextures[slot] == 0 && !extraItemTried[slot]) {
        extraItemTried[slot] = true;
        LoadedImage image;
        if (loadPngRgba(slot == 0 ? "assets/textures/items/emerald.png"
                                  : "assets/textures/items/beetroot.png", image)) {
            while (glGetError() != GL_NO_ERROR) {}
            extraItemTextures[slot] = createTexture(image);
        }
    }
    return extraItemTextures[slot];
}

void InventoryUI::drawMerchant(int width, int height, const Inventory& inventory,
                               const ItemStack& carried, double cursorX, double cursorY,
                               const MerchantView& view, GLuint atlas, GLuint uiAtlas) {
    if (width <= 0 || height <= 0 || program == 0) return;
    blockAtlas = atlas;
    uiTextureAtlas = uiAtlas;
    iconAlpha = 1.0f;
    vertices.clear();
    blockVertices.clear();
    stonecutterRecipeTotal = 0;
    loadMerchantTextures();

    const Layout layout = merchantLayout(width, height);
    const float s = layout.s;
    const float slotBox = 18.0f * s;
    const float cursorPixelX = static_cast<float>(cursorX);
    const float cursorPixelY = static_cast<float>(cursorY);
    const int offerCount = static_cast<int>(view.offers.size());
    const int scroll = std::clamp(view.scroll, 0, std::max(0, offerCount - merchant_ui::VisibleRows));
    const int selected = std::clamp(view.selected, 0, std::max(0, offerCount - 1));
    const int hoverInventory = merchantInventorySlotAt(width, height, cursorX, cursorY);
    const int hoverTrade = merchantTradeSlotAt(width, height, cursorX, cursorY);
    const int hoverOffer = merchantOfferAt(width, height, cursorX, cursorY, offerCount, scroll);
    const bool hasPanel = merchantTextures[merchant_ui::Panel] != 0;

    addQuad(0.0f, 0.0f, static_cast<float>(width), static_cast<float>(height),
            0.06f, 0.06f, 0.06f, 0.72f, false);
    if (hasPanel) {
        drawVertices(width, height, uiAtlas);
        addQuad(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height,
                1.0f, 1.0f, 1.0f, 1.0f, true, 0.0f, 0.0f,
                merchant_ui::PanelWidth
                    / static_cast<float>(std::max(1, merchantSizes[merchant_ui::Panel][0])),
                merchant_ui::PanelHeight
                    / static_cast<float>(std::max(1, merchantSizes[merchant_ui::Panel][1])));
        drawVertices(width, height, merchantTextures[merchant_ui::Panel]);
    } else {
        addPanel(layout.panel.x, layout.panel.y, layout.panel.width, layout.panel.height, s);
        const Rect list = guiRect(layout, 4.0f, 17.0f, 91.0f, 142.0f);
        addQuad(list.x, list.y, list.width, list.height, 0.36f, 0.36f, 0.36f, 1.0f, false);
        for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
            const Rect r = merchantInventoryRect(layout, slot);
            addInsetSlot(r.x, r.y, slotBox);
        }
        for (int index = 0; index < 3; ++index) {
            const Rect r = merchantTradeRect(layout, index);
            addInsetSlot(r.x, r.y, slotBox);
        }
    }

    // the offer rows (a bevelled button each; the selected one has a white frame)
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const Rect r = merchantRowRect(layout, row);
        const bool isSelected = index == selected;
        const float frame = isSelected ? 1.0f : 0.1f;
        const float fill = isSelected ? 0.70f : 0.52f;
        addQuad(r.x, r.y, r.width, r.height, frame, frame, frame, 1.0f, false);
        addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s,
                fill, fill, fill, 1.0f, false);
        addQuad(r.x + s, r.y + s, r.width - 2.0f * s, s,
                fill + 0.15f, fill + 0.15f, fill + 0.15f, 1.0f, false);
        addQuad(r.x + s, r.y + r.height - 2.0f * s, r.width - 2.0f * s, s,
                fill - 0.17f, fill - 0.17f, fill - 0.17f, 1.0f, false);
        if (index == hoverOffer) {
            addQuad(r.x + s, r.y + s, r.width - 2.0f * s, r.height - 2.0f * s,
                    1.0f, 1.0f, 1.0f, 0.18f, false);
        }
    }
    drawVertices(width, height, uiAtlas);

    const auto drawSprite = [&](int texture, float guiX, float guiY, float guiWidth,
                                float guiHeight, float u0 = 0.0f, float u1 = 1.0f) {
        if (merchantTextures[texture] == 0) return false;
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s, guiWidth * s,
                guiHeight * s, 1.0f, 1.0f, 1.0f, 1.0f, true, u0, 0.0f, u1, 1.0f);
        drawVertices(width, height, merchantTextures[texture]);
        return true;
    };
    const auto drawFlat = [&](float guiX, float guiY, float guiWidth, float guiHeight,
                              float red, float green, float blue) {
        vertices.clear();
        addQuad(layout.panel.x + guiX * s, layout.panel.y + guiY * s, guiWidth * s,
                guiHeight * s, red, green, blue, 1.0f, false);
        drawVertices(width, height, uiAtlas);
    };

    // the arrow of each visible row
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const bool stock = !view.offers[static_cast<std::size_t>(index)].outOfStock;
        const float arrowY = 22.0f + 20.0f * static_cast<float>(row);
        if (!drawSprite(stock ? merchant_ui::Arrow : merchant_ui::ArrowOutOfStock,
                        60.0f, arrowY, 10.0f, 9.0f)) {
            drawFlat(60.0f, arrowY + 3.0f, 10.0f, 3.0f,
                     stock ? 0.25f : 0.7f, stock ? 0.25f : 0.1f, stock ? 0.25f : 0.1f);
        }
    }

    // the scroll bar of the offer list
    if (offerCount > merchant_ui::VisibleRows) {
        const int steps = offerCount + 1 - merchant_ui::VisibleRows;
        const int leftOver = 139 - (27 + (steps - 1) * 139 / steps);
        const int stepHeight = 1 + leftOver / steps + 139 / steps;
        int scrollerY = std::min(113, scroll * stepHeight);
        if (scroll == steps - 1) scrollerY = 113;
        if (!drawSprite(merchant_ui::Scroller, 94.0f, 18.0f + static_cast<float>(scrollerY),
                        6.0f, 27.0f)) {
            drawFlat(94.0f, 18.0f + static_cast<float>(scrollerY), 6.0f, 27.0f, 0.45f, 0.45f, 0.45f);
        }
    } else if (!drawSprite(merchant_ui::ScrollerDisabled, 94.0f, 18.0f, 6.0f, 27.0f)) {
        drawFlat(94.0f, 18.0f, 6.0f, 27.0f, 0.7f, 0.7f, 0.7f);
    }

    // the experience bar of the villager (nothing at the top level)
    if (view.xpMax > 0 && view.level < 5) {
        if (!drawSprite(merchant_ui::XpBackground, 136.0f, 16.0f, 102.0f, 5.0f)) {
            drawFlat(136.0f, 16.0f, 102.0f, 5.0f, 0.1f, 0.1f, 0.1f);
        }
        const int range = view.xpMax - view.xpMin;
        if (view.xp >= view.xpMin && range > 0) {
            const float multiplier = 102.0f / static_cast<float>(range);
            const int filled = std::min(
                static_cast<int>(std::floor(multiplier * static_cast<float>(view.xp - view.xpMin))),
                102);
            if (filled > 0
                && !drawSprite(merchant_ui::XpCurrent, 136.0f, 16.0f, static_cast<float>(filled),
                               5.0f, 0.0f, static_cast<float>(filled) / 102.0f)) {
                drawFlat(136.0f, 16.0f, static_cast<float>(filled), 5.0f, 0.35f, 0.85f, 0.35f);
            }
            const int future = std::min(
                static_cast<int>(std::floor(static_cast<float>(view.futureXp) * multiplier)),
                102 - filled);
            if (view.futureXp > 0 && future > 0
                && !drawSprite(merchant_ui::XpResult, 136.0f + static_cast<float>(filled), 16.0f,
                               static_cast<float>(future), 5.0f,
                               static_cast<float>(filled) / 102.0f,
                               static_cast<float>(filled + future) / 102.0f)) {
                drawFlat(136.0f + static_cast<float>(filled), 16.0f, static_cast<float>(future),
                         5.0f, 0.9f, 0.9f, 0.35f);
            }
        }
    }

    // "sold out" mark next to the result slot when the selected offer is out of stock
    if (offerCount > 0 && view.offers[static_cast<std::size_t>(selected)].outOfStock) {
        if (!drawSprite(merchant_ui::OutOfStock, 182.0f, 35.0f, 28.0f, 21.0f)) {
            drawFlat(190.0f, 44.0f, 12.0f, 3.0f, 0.8f, 0.1f, 0.1f);
        }
    }

    vertices.clear();
    const float titleR = 0.25f;
    std::string title = view.title;
    if (!view.levelName.empty() && view.level >= 1 && view.level <= 5) {
        title += " - " + view.levelName;
    }
    addText(layout.panel.x + 187.0f * s - textWidth(title, s) * 0.5f, layout.panel.y + 6.0f * s,
            title.c_str(), s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 53.0f * s - textWidth("Trades", s) * 0.5f, layout.panel.y + 6.0f * s,
            "Trades", s, titleR, titleR, titleR, false);
    addText(layout.panel.x + 107.0f * s, layout.panel.y + 73.0f * s, "Inventory", s,
            titleR, titleR, titleR, false);
    if (hoverInventory >= 0) {
        const Rect r = merchantInventoryRect(layout, hoverInventory);
        addSlotHover(r.x, r.y, slotBox);
    }
    if (hoverTrade == 0 || hoverTrade == 1 || (hoverTrade == 2 && !view.slots[2].empty())) {
        const Rect r = merchantTradeRect(layout, hoverTrade);
        addSlotHover(r.x, r.y, slotBox);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawItem = [&](const Rect& r, const ItemStack& stack) {
        if (stack.empty()) return;
        const float pad = 1.0f * s;
        const float size = r.width - 2.0f * pad;
        if (stack.isTool()) addToolIcon(r.x + pad, r.y + pad, size, stack);
        else if (stack.isArmor()) addArmorIcon(r.x + pad, r.y + pad, size,
                                               stack.armor, stack.durability, stackHasEnchantments(stack));
        else if (stack.isCraftItem()) addCraftItemIcon(r.x + pad, r.y + pad, size,
                                                       stack.craftItem, stack.durability);
        else addBlockIcon(r.x + pad, r.y + pad, size, stack.type);
    };
    // item frames of a row: price A, price B, result
    const auto rowFrame = [&](int row, int part) {
        static const float x[3] = {9.0f, 39.0f, 72.0f};
        return guiRect(layout, x[part], 18.0f + 20.0f * static_cast<float>(row), 18.0f, 18.0f);
    };
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const MerchantOfferView& offer = view.offers[static_cast<std::size_t>(index)];
        drawItem(rowFrame(row, 0), offer.costA);
        drawItem(rowFrame(row, 1), offer.costB);
        drawItem(rowFrame(row, 2), offer.result);
    }
    for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
        drawItem(merchantInventoryRect(layout, slot), inventory.slot(static_cast<std::size_t>(slot)));
    }
    for (int index = 0; index < 3; ++index) {
        drawItem(merchantTradeRect(layout, index), view.slots[static_cast<std::size_t>(index)]);
    }
    drawVertices(width, height, uiAtlas);

    vertices.clear();
    const auto drawCount = [&](const Rect& r, const ItemStack& stack) {
        if (!stack.empty() && shouldDisplayStackCount(stack.count)) {
            addStackCount(r.x, r.y, s, stack.count);
        }
    };
    for (int row = 0; row < merchant_ui::VisibleRows; ++row) {
        const int index = scroll + row;
        if (index >= offerCount) break;
        const MerchantOfferView& offer = view.offers[static_cast<std::size_t>(index)];
        drawCount(rowFrame(row, 0), offer.costA);
        drawCount(rowFrame(row, 1), offer.costB);
        drawCount(rowFrame(row, 2), offer.result);
    }
    for (int slot = 0; slot < static_cast<int>(Inventory::SlotCount); ++slot) {
        drawCount(merchantInventoryRect(layout, slot), inventory.slot(static_cast<std::size_t>(slot)));
    }
    for (int index = 0; index < 3; ++index) {
        drawCount(merchantTradeRect(layout, index), view.slots[static_cast<std::size_t>(index)]);
    }
    drawVertices(width, height, uiAtlas);

    // Tooltip (only while the cursor is empty): over a row the part under the cursor.
    vertices.clear();
    ItemStack hovered{};
    if (hoverInventory >= 0) {
        hovered = inventory.slot(static_cast<std::size_t>(hoverInventory));
    } else if (hoverTrade >= 0) {
        hovered = view.slots[static_cast<std::size_t>(hoverTrade)];
    } else if (hoverOffer >= 0) {
        const MerchantOfferView& offer = view.offers[static_cast<std::size_t>(hoverOffer)];
        const Rect row = merchantRowRect(layout, hoverOffer - scroll);
        if (cursorPixelX < row.x + 20.0f * s) hovered = offer.costA;
        else if (cursorPixelX < row.x + 50.0f * s && cursorPixelX > row.x + 30.0f * s) hovered = offer.costB;
        else if (cursorPixelX > row.x + 65.0f * s) hovered = offer.result;
    }
    if (carried.empty() && !hovered.empty()) {
        const std::string first = tooltipItemName(hovered);
        const float lineAdvance = 10.0f * s;
        const float boxWidth = textWidth(first, s) + 8.0f * s;
        const float boxHeight = lineAdvance + 4.0f * s;
        const float boxX = std::clamp(cursorPixelX + 6.0f * s, 2.0f,
            std::max(2.0f, static_cast<float>(width) - boxWidth - 2.0f));
        const float boxY = std::clamp(cursorPixelY - 6.0f * s - boxHeight, 2.0f,
            std::max(2.0f, static_cast<float>(height) - boxHeight - 2.0f));
        addQuad(boxX - s, boxY - s, boxWidth + 2.0f * s, boxHeight + 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addQuad(boxX, boxY, boxWidth, boxHeight, 0.16f, 0.0f, 0.39f, 0.94f, false);
        addQuad(boxX + s, boxY + s, boxWidth - 2.0f * s, boxHeight - 2.0f * s,
                0.063f, 0.0f, 0.063f, 0.94f, false);
        addText(boxX + 4.0f * s, boxY + 3.0f * s, first.c_str(), s);
    }
    drawVertices(width, height, uiAtlas);

    // Carried stack follows the cursor.
    if (!carried.empty()) {
        const Rect hand{cursorPixelX - slotBox * 0.5f, cursorPixelY - slotBox * 0.5f,
                        slotBox, slotBox};
        vertices.clear();
        drawItem(hand, carried);
        drawVertices(width, height, uiAtlas);
        vertices.clear();
        drawCount(hand, carried);
        drawVertices(width, height, uiAtlas);
    }
}
"""
UI_HPP_PUBLIC = r"""    // VILLAGER_TRADES: the trading screen (a 276 x 166 panel; the player inventory sits
    // 100 px further right than on the other screens).
    void drawMerchant(int width, int height, const Inventory& inventory,
                      const ItemStack& carried, double cursorX, double cursorY,
                      const MerchantView& view, GLuint atlas, GLuint uiAtlas);
    // 0..35 = inventory slot (27 main slots, then the hotbar), -1 = none.
    int merchantInventorySlotAt(int width, int height, double cursorX, double cursorY) const;
    // 0, 1 = payment slots, 2 = result slot, -1 = none.
    int merchantTradeSlotAt(int width, int height, double cursorX, double cursorY) const;
    // Index of the offer under the cursor (row + scroll), or -1.
    int merchantOfferAt(int width, int height, double cursorX, double cursorY,
                        int offerCount, int scroll) const;
    bool merchantScrollerAt(int width, int height, double cursorX, double cursorY,
                            int offerCount) const;
    int merchantScrollFromCursor(int width, int height, double cursorY, int offerCount) const;
    bool merchantPanelContains(int width, int height, double cursorX, double cursorY) const;
"""
UI_HPP_PRIVATE = r"""    // VILLAGER_TRADES: sprites of the trading screen, and standalone icons of the items that
    // are not in the UI atlas (0 = emerald, 1 = beetroot)
    GLuint merchantTextures[9]{};
    int merchantSizes[9][2]{};
    bool merchantTried{false};
    void loadMerchantTextures();
    GLuint extraItemTextures[2]{};
    bool extraItemTried[2]{};
    GLuint extraItemTexture(CraftItem item);
"""

# main.cpp fragments (old anchor -> new text)
INCLUDE_OLD = '#include "entities/mobs/passive/villager/Villager.hpp"\n'
INCLUDE_NEW = INCLUDE_OLD + '#include "entities/mobs/passive/villager/VillagerTradeMenu.hpp"   // VILLAGER_TRADES\n'

GLOBALS_OLD = "bool cartographyScreen = false;   // CARTOGRAPHY: the stonecutter screen slot is the table's\n"
GLOBALS_NEW = GLOBALS_OLD + r"""bool merchantOpen = false;   // VILLAGER_TRADES: the trading screen
villager_trades::TradeMenu tradeMenu;
Villager* merchantVillager = nullptr;   // the villager being traded with
int merchantWheelRows = 0;   // wheel notches waiting to scroll the offer list
"""

SCROLL_OLD = "    if (stonecutterOpen) {   // STONECUTTER_SCROLL\n        stonecutterWheelRows += yOffset > 0.0 ? -1 : 1;\n        return;\n    }\n"
SCROLL_NEW = r"""    if (merchantOpen) {   // VILLAGER_TRADES
        merchantWheelRows += yOffset > 0.0 ? -1 : 1;
        return;
    }
""" + SCROLL_OLD

CLOSE_OLD = "        inventoryOpen = false;\n        craftingOpen = false;\n        if (nautilusScreen != nullptr) {\n"
CLOSE_NEW = r"""        if (merchantOpen) {   // VILLAGER_TRADES: the payment items go back to the player
            tradeMenu.close(inventory, [&](const ItemStack& stack) { dropStack(stack); });
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == merchantVillager) {
                    merchantVillager->setTrading(false);   // let it walk again
                    break;
                }
            }
            merchantOpen = false;
            merchantVillager = nullptr;
            merchantWheelRows = 0;
        }
""" + CLOSE_OLD

OPEN_OLD = ("        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen\n"
            "            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr\n"
            "            && meleeTarget->mobType() == MobType::Cow) {\n"
            "            const std::size_t milkSlot = Inventory::MainSlotCount + inventory.selectedHotbar();\n")
OPEN_NEW = r"""        // VILLAGER_TRADES: right-click a villager that has a job to open the trading screen.
        if (mobInFront && rightClicked && !inventoryOpen && !craftingOpen && !signEditorOpen
            && !worldMouseBlockedUntilRelease && meleeTarget != nullptr
            && meleeTarget->mobType() == MobType::Villager) {
            Villager* tradeVillager = static_cast<Villager*>(meleeTarget);
            if (tradeVillager->trader().canTrade() && !tradeVillager->dying
                && !tradeVillager->dead) {
                merchantVillager = tradeVillager;
                merchantVillager->setTrading(true);   // it stops and looks at the player
                tradeMenu.open(tradeVillager->trader());
                merchantOpen = true;
                merchantWheelRows = 0;
                craftingOpen = true;
                craftingGridSize = 3;
                recipeBook.close();
                glfwSetInputMode(window, GLFW_CURSOR, GLFW_CURSOR_NORMAL);
                firstMouse = true;
            }
            shearedSheep = true;   // the click is used up: nothing is placed
        }
""" + OPEN_OLD

FRAME_OLD = "        Entity* meleeTarget = nullptr;\n        float meleeDistance = 0.0f;\n"
FRAME_NEW = r"""        // VILLAGER_TRADES: close the trading screen when the villager is gone or too far away,
        // and handle the mouse wheel and the scroll bar of the offer list.
        static bool merchantScrolling = false;
        if (merchantOpen) {
            bool villagerHere = false;
            for (const auto& entity : entityManager.entities()) {
                if (entity.get() == merchantVillager && !entity->dying && !entity->dead) {
                    villagerHere = true;
                    break;
                }
            }
            if (villagerHere) {
                const Vec3 playerNow = player.position();
                const float awayX = merchantVillager->position.x - playerNow.x;
                const float awayY = merchantVillager->position.y - playerNow.y;
                const float awayZ = merchantVillager->position.z - playerNow.z;
                if (awayX * awayX + awayY * awayY + awayZ * awayZ > 64.0f) villagerHere = false;
            }
            if (!villagerHere) {
                if (merchantVillager != nullptr) {
                    bool stillListed = false;
                    for (const auto& entity : entityManager.entities()) {
                        if (entity.get() == merchantVillager) stillListed = true;
                    }
                    if (!stillListed) merchantVillager = nullptr;   // already gone
                }
                merchantScrolling = false;
                closeScreens();
            } else {
                double tradeCursorX = 0.0;
                double tradeCursorY = 0.0;
                glfwGetCursorPos(window, &tradeCursorX, &tradeCursorY);
                int tradeFramebufferWidth = 0;
                int tradeFramebufferHeight = 0;
                glfwGetFramebufferSize(window, &tradeFramebufferWidth, &tradeFramebufferHeight);
                int tradeWindowWidth = 0;
                int tradeWindowHeight = 0;
                glfwGetWindowSize(window, &tradeWindowWidth, &tradeWindowHeight);
                if (tradeWindowWidth > 0 && tradeWindowHeight > 0) {
                    tradeCursorX *= static_cast<double>(tradeFramebufferWidth) / tradeWindowWidth;
                    tradeCursorY *= static_cast<double>(tradeFramebufferHeight) / tradeWindowHeight;
                }
                if (merchantWheelRows != 0) {
                    tradeMenu.scrollBy(merchantWheelRows);
                    merchantWheelRows = 0;
                }
                if (leftClicked && inventoryUI.merchantScrollerAt(
                        tradeFramebufferWidth, tradeFramebufferHeight, tradeCursorX,
                        tradeCursorY, tradeMenu.offerCount())) {
                    merchantScrolling = true;
                }
                if (!leftMouseDown) merchantScrolling = false;
                if (merchantScrolling) {
                    tradeMenu.scroll = inventoryUI.merchantScrollFromCursor(
                        tradeFramebufferWidth, tradeFramebufferHeight, tradeCursorY,
                        tradeMenu.offerCount());
                }
            }
        } else {
            merchantScrolling = false;
            merchantWheelRows = 0;
        }

""" + FRAME_OLD

CLICK_OLD = "            if (chestOpen) {\n                ChestState& chest = chests.open(chestX, chestY, chestZ);\n"
CLICK_NEW = r"""            if (merchantOpen) {   // VILLAGER_TRADES
                const int invSlot = inventoryUI.merchantInventorySlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int paymentSlot = inventoryUI.merchantTradeSlotAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY);
                const int offerIndex = inventoryUI.merchantOfferAt(
                    framebufferWidth, framebufferHeight, cursorX, cursorY,
                    tradeMenu.offerCount(), tradeMenu.scroll);
                if (invSlot >= 0) {
                    const std::size_t slotIndex = static_cast<std::size_t>(invSlot);
                    if (shiftDown) {
                        inventory.quickMove(slotIndex);
                    } else if (leftClicked) {
                        inventory.moveCarried(slotIndex, carried);
                    } else {
                        inventory.moveCarriedSplit(slotIndex, carried);
                    }
                } else if (paymentSlot == 2) {
                    tradeMenu.clickResult(carried, shiftDown, inventory);
                } else if (paymentSlot >= 0) {
                    tradeMenu.clickPayment(paymentSlot, carried, leftClicked, shiftDown, inventory);
                } else if (offerIndex >= 0) {
                    if (leftClicked) tradeMenu.selectOffer(offerIndex, inventory);
                } else if (!carried.empty() && !inventoryUI.merchantPanelContains(
                               framebufferWidth, framebufferHeight, cursorX, cursorY)) {
                    ItemStack thrown = carried;
                    if (rightClicked && thrown.count > 1) thrown.count = 1;
                    if (dropStack(thrown)) {
                        carried.count -= thrown.count;
                        if (carried.count <= 0) carried = ItemStack{};
                    }
                }
                lastSlotClickIndex = -1;
            } else if (chestOpen) {
                ChestState& chest = chests.open(chestX, chestY, chestZ);
"""

DRAG_OLD = "            DragSlot target;\n            if (!(inventoryOpen || craftingOpen || chestOpen || furnaceOpen\n                  || brewingStandOpen || stonecutterOpen)) return target;\n"
DRAG_NEW = "            DragSlot target;\n            if (merchantOpen) return target;   // VILLAGER_TRADES: no stack dragging there\n" + DRAG_OLD.split("DragSlot target;\n",1)[1]

DRAW_OLD = "            } else if (stonecutterOpen) {\n                const ChestState* station = chests.find(\n"
DRAW_NEW = r"""            } else if (merchantOpen) {   // VILLAGER_TRADES
                inventoryUI.drawMerchant(width, height, inventory, carried, cursorX, cursorY,
                                         tradeMenu.view(), textureAtlas, uiAtlas);
""" + DRAW_OLD



FAILURES = []


def _flex_regex(old):
    """The anchor as a regex that ignores whitespace differences (clang-format, tabs...)."""
    tokens = re.findall(r"\w+|[^\w\s]", old)
    parts = []
    for index, token in enumerate(tokens):
        if index:
            both_words = re.match(r"\w", tokens[index - 1]) and re.match(r"\w", token)
            parts.append(r"\s+" if both_words else r"\s*")
        parts.append(re.escape(token))
    return re.compile("".join(parts))


def rep(text, old, new, what):
    """Replace/insert at an anchor. Exact text first, then ignoring whitespace. A miss is
    recorded (all misses are reported together) and the text is returned unchanged."""
    if text.count(old) == 1:
        start = text.index(old)
        end = start + len(old)
    else:
        matches = list(_flex_regex(old).finditer(text))
        if len(matches) != 1:
            first = next((line.strip() for line in old.splitlines() if line.strip()), old)
            FAILURES.append((what, first, len(matches)))
            return text
        start, end = matches[0].start(), matches[0].end()
        probe = start
        while probe > 0 and text[probe - 1] in " \t":
            probe -= 1
        if probe == 0 or text[probe - 1] == "\n":
            start = probe                  # take the indentation of the first line too
        if old.endswith("\n"):
            tail = re.match(r"[ \t]*\n", text[end:])
            if tail:
                end += tail.end()          # and the line break of the last one
    if new.startswith(old):                # insertion after the anchor
        return text[:end] + new[len(old):] + text[end:]
    if new.endswith(old):                  # insertion before the anchor
        at = start
        if at == 0 or text[at - 1] == "\n":
            while at > 0:                  # a comment right above the anchor stays with it
                line_start = text.rfind("\n", 0, at - 1) + 1
                if not text[line_start:at].lstrip().startswith("//"):
                    break
                at = line_start
        return text[:at] + new[:-len(old)] + text[at:]
    return text[:start] + new + text[end:]   # replacement


def patch_trades(t):
    t = rep(t, "        return (forLevel >= 1 && forLevel < MaxLevel) ? thresholds[forLevel] : 0;\n    }\n",
            """        return (forLevel >= 1 && forLevel < MaxLevel) ? thresholds[forLevel] : 0;
    }

    // XP at the start of `forLevel` (VillagerData.getMinXpPerLevel): 0, 10, 70, 150.
    static int xpAtLevelStart(int forLevel) {
        static const int thresholds[] = {0, 10, 70, 150, 250};
        return (forLevel >= 1 && forLevel < MaxLevel) ? thresholds[forLevel - 1] : 0;
    }
""", "trades xpAtLevelStart")
    return rep(t, "    void restock() {\n",
               """    // Bookkeeping of one finished trade whose items the trading screen already moved.
    TradeResult recordTrade(std::size_t index, std::mt19937& rng = globalRng()) {
        TradeResult result;
        result.level = level;
        if (index >= offers.size()) return result;
        ++offers[index].uses;
        xp += offers[index].xp;
        while (level < MaxLevel && xp >= xpToLevelUp(level)) {
            ++level;
            addOffersForLevel(level, rng);
            result.leveledUp = true;
        }
        result.level = level;
        result.status = TradeResult::Status::Ok;
        return result;
    }

    void restock() {
""", "trades recordTrade")


def patch_villager_hpp(t):
    t = rep(t, "    const villager_trades::TraderState& trader() const { return traderState; }\n",
            "    const villager_trades::TraderState& trader() const { return traderState; }\n"
            "    // true while a player has the trading screen open: it stands still and looks at them\n"
            "    bool isTrading() const { return tradingFlag; }\n"
            "    void setTrading(bool value) { tradingFlag = value; }\n", "Villager.hpp accessors")
    return rep(t, "    villager_trades::TraderState traderState;\n",
               "    villager_trades::TraderState traderState;\n    bool tradingFlag{false};\n",
               "Villager.hpp member")


def patch_villager_cpp(t):
    t = rep(t, '#include "entities/mobs/passive/villager/VillagerGoals.hpp"\n',
            '#include "entities/mobs/passive/villager/VillagerGoals.hpp"\n'
            '#include "entities/mobs/passive/villager/VillagerTradeGoal.hpp"\n', "Villager.cpp include")
    return rep(t, "    goalSelector.add<PanicGoal>(1, *this, PanicSpeed);\n",
               "    goalSelector.add<PanicGoal>(1, *this, PanicSpeed);\n"
               "    goalSelector.add<TradeWithPlayerGoal>(1, *this);   // stand still while trading\n",
               "Villager.cpp goals")


def patch_ui_hpp(t):
    t = rep(t, '#include "EnchantBook.hpp"   // ENCHANT_UI_V2\n',
            '#include "EnchantBook.hpp"   // ENCHANT_UI_V2\n#include "MerchantView.hpp"   // VILLAGER_TRADES\n',
            "InventoryUI.hpp include")
    t = rep(t, "    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.\n    int cartographySlotAt(",
            UI_HPP_PUBLIC + "    // CARTOGRAPHY: 0 = map, 1 = paper / empty map / glass, 2 = result, -1 = none.\n    int cartographySlotAt(",
            "InventoryUI.hpp public")
    return rep(t, "    bool nautilusMode{false};          // NAUTILUS_SCREEN\n",
               "    bool nautilusMode{false};          // NAUTILUS_SCREEN\n" + UI_HPP_PRIVATE,
               "InventoryUI.hpp private")


def patch_ui_cpp(t):
    t = rep(t, "    cartographyTried = false;\n    if (nautilusPanel != 0) {\n",
            """    cartographyTried = false;
    for (GLuint& texture : merchantTextures) {   // VILLAGER_TRADES
        if (texture != 0) glDeleteTextures(1, &texture);
        texture = 0;
    }
    merchantTried = false;
    for (int index = 0; index < 2; ++index) {
        if (extraItemTextures[index] != 0) glDeleteTextures(1, &extraItemTextures[index]);
        extraItemTextures[index] = 0;
        extraItemTried[index] = false;
    }
    if (nautilusPanel != 0) {
""", "InventoryUI.cpp clear")
    # anchored on the signature of addCraftItemIcon (the lines below it change often)
    signature = ("void InventoryUI::addCraftItemIcon(float x, float y, float size, CraftItem item,\n"
                 "                                    int durability) {\n")
    t = rep(t, signature, signature + """    if (item == CraftItem::Emerald || item == CraftItem::Beetroot) {   // VILLAGER_TRADES
        const GLuint texture = extraItemTexture(item);
        if (texture != 0) {
            std::vector<float> quad;
            appendQuad(quad, x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,
                       0.0f, 0.0f, 1.0f, 1.0f);
            armorBatches.emplace_back(texture, std::move(quad));
            return;
        }
    }
""", "InventoryUI.cpp icons")
    return t.rstrip("\n") + "\n" + UI_CPP_APPEND


def patch_main(t):
    for name in ("INCLUDE", "GLOBALS", "SCROLL", "CLOSE", "OPEN", "FRAME", "CLICK", "DRAG", "DRAW"):
        t = rep(t, globals()[name + "_OLD"], globals()[name + "_NEW"], "main.cpp " + name.lower())
    return t


EDITS = ((F_TRADES, patch_trades), (F_VILLAGER_HPP, patch_villager_hpp),
         (F_VILLAGER_CPP, patch_villager_cpp), (F_UI_HPP, patch_ui_hpp),
         (F_UI_CPP, patch_ui_cpp), (F_MAIN, patch_main))


# ---- placeholder item icons (16 x 16), only when the file is missing -----------------------------
ICONS = {
    "emerald.png": ([
        ".......DD.......", "......DllD......", ".....DllggD.....", "....DllggggD....",
        "...DllggggggD...", "..DllggggggggD..", ".DlgggggggggddD.", ".DgggggggggdddD.",
        "..DgggggggddddD.", "...DgggggdddddD.", "....DgggddddD...", ".....DgdddD.....",
        "......DddD......", ".......DD......."],
        {"D": (6, 90, 40), "l": (170, 255, 200), "g": (23, 221, 98), "d": (12, 150, 64)}),
    "beetroot.png": ([
        "......G..G......", ".....GgG.gG.....", "......GgGg......", ".......GG.......",
        "....DDDDDDD.....", "...DrrrrrrrD....", "..DrRRrrrrrrD...", "..DrRrrrrrrrD...",
        "..DrrrrrrrrrD...", "..DrrrrrrrrdD...", "...DrrrrrrddD...", "....DDrrddD.....",
        ".....DDddD......", ".......DD......."],
        {"D": (70, 10, 40), "r": (150, 25, 70), "R": (205, 80, 120), "d": (100, 15, 50),
         "G": (30, 110, 30), "g": (60, 170, 60)}),
}


def write_png(path, rows, palette):
    height = 16
    raw = bytearray()
    for y in range(height):
        row = rows[y - 1] if 1 <= y <= len(rows) else ""
        raw.append(0)
        for x in range(16):
            ch = row[x] if x < len(row) else "."
            r, g, b = palette.get(ch, (0, 0, 0))
            raw += bytes((r, g, b, 255 if ch in palette else 0))

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 16, height, 8, 6, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw))) + chunk(b"IEND", b""))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png)


def read(path):
    raw = path.read_bytes().decode("utf-8")
    return raw.replace("\r\n", "\n"), "\r\n" in raw


def write(path, text, crlf):
    path.write_bytes((text.replace("\n", "\r\n") if crlf else text).encode("utf-8"))


def revert():
    for f, _ in EDITS:
        bak = f.with_suffix(f.suffix + BAK)
        if bak.exists():
            shutil.copy2(bak, f)
            print(f"restored {f}")
        else:
            print(f"no backup for {f}")
    for f in NEW_FILES:
        if f.exists() and MARK in f.read_text(encoding="utf-8"):
            f.unlink()
            print(f"removed {f}")


def main():
    if "--revert" in sys.argv:
        return revert()
    for f, _ in EDITS:
        if not f.exists():
            raise SystemExit(f"{f} not found - run from the project root")
    if "recordTrade" in F_TRADES.read_text(encoding="utf-8"):
        return print("already patched")
    if "Emerald" not in Path("src/Inventory.hpp").read_text(encoding="utf-8"):
        raise SystemExit("Run apply_villager_trading.py first.")
    for f in NEW_FILES:
        if f.exists() and MARK not in f.read_text(encoding="utf-8"):
            raise SystemExit(f"{f} already exists and is not ours - not overwriting")

    patched = {}
    for f, fn in EDITS:                       # everything in memory first
        text, crlf = read(f)
        before = len(FAILURES)
        patched[f] = (fn(text), crlf)
        for entry in FAILURES[before:]:
            FAILURES[FAILURES.index(entry)] = (f,) + entry
    if FAILURES:
        lines = ["Nothing was changed. These places were not found (the file differs from the "
                 "version this script was written for):"]
        for f, what, first, found in FAILURES:
            lines.append(f"  - {f}  [{what}]  looking for: {first!r}  (found {found} times)")
        lines.append("Send me those files and I will adapt the script.")
        raise SystemExit("\n".join(lines))
    for f, (text, crlf) in patched.items():   # write only if every patch succeeded
        bak = f.with_suffix(f.suffix + BAK)
        if not bak.exists():
            shutil.copy2(f, bak)
        write(f, text, crlf)
        print(f"patched {f}")
    for f, key in NEW_FILES.items():
        write(f, NEW_FILE_TEXT[key], False)
        print(f"created {f}")
    for name, (rows, palette) in ICONS.items():
        target = Path("assets/textures/items") / name
        if not target.exists():
            write_png(target, rows, palette)
            print(f"created placeholder {target}  <- replace with the vanilla texture")
    print("""
Test: F2 spawns a villager. Put a composter next to it (it becomes a farmer), then
right-click it. Give yourself wheat to sell, or emeralds will come from selling crops.""")


if __name__ == "__main__":
    main()
