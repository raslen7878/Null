#pragma once

#include "Inventory.hpp"

// ANVIL: what the anvil screen offers for the two input slots.
struct AnvilOffer {
    bool valid{false};
    bool tooExpensive{false};
    int levelCost{0};
    int rightUsed{0}; // how many items of the right slot are consumed
    ItemStack result{};
};

AnvilOffer makeAnvilOffer(const ItemStack& left, const ItemStack& right);
