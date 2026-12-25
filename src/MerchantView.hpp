// VILLAGER-TRADES-UI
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
