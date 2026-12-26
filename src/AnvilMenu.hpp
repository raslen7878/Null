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

// REDSTONE_GRINDSTONE: what the grindstone offers: the enchanted item without its enchantments + XP.
struct GrindstoneOffer {
    bool valid{false};
    int experience{0};
    ItemStack result{};
};

inline GrindstoneOffer makeGrindstoneOffer(const ItemStack& a, const ItemStack& b) {
    GrindstoneOffer offer;
    if (!a.empty() && !b.empty())
        return offer; // one item at a time
    const ItemStack& item = a.empty() ? b : a;
    if (item.empty() || item.count != 1)
        return offer;
    int levels = item.unbreakingLevel + item.efficiencyLevel + (item.mending ? 1 : 0);
    for (std::size_t i = 0; i < item.extraEnchantments.size(); ++i)
        levels += item.extraEnchantments[i];
    if (levels <= 0)
        return offer;
    offer.valid = true;
    offer.experience = levels * 2 + 1;
    offer.result = item;
    offer.result.unbreakingLevel = 0;
    offer.result.efficiencyLevel = 0;
    offer.result.mending = false;
    offer.result.extraEnchantments = {};
    return offer;
}
