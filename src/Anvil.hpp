#pragma once

#include "Enchantments.hpp"

#include <cstdint>

// Pure anvil rules, independent of ItemStack. A small adapter converts to and from it.
struct AnvilItem {
    int typeId{0};            // unique per item kind (iron sword, bow, ...)
    bool enchantedBook{false};
    int durability{0};        // REMAINING uses
    int maxDurability{0};     // 0 = item has no durability
    int efficiency{0};
    int unbreaking{0};
    bool mending{false};
    EnchantmentLevels extra{};
    std::uint32_t supported{0}; // bit i set = enchantment i (see below) can go on this item
};

// Bits of AnvilItem::supported: 0..EnchantmentCount-1 are EnchantmentId values.
inline constexpr int AnvilEfficiency = static_cast<int>(EnchantmentCount);
inline constexpr int AnvilUnbreaking = AnvilEfficiency + 1;
inline constexpr int AnvilMending = AnvilEfficiency + 2;

inline constexpr int AnvilTooExpensive = 40;

struct AnvilResult {
    bool valid{false};
    bool tooExpensive{false};  // survival only: show the cost, block taking the result
    int levelCost{0};
    int materialsUsed{0};
    AnvilItem item{};
};

// Repair with raw material (iron ingot for iron tools, diamond for diamond, ...).
// The caller checks that the material matches the item.
AnvilResult anvilRepairWithMaterial(const AnvilItem& left, int materialCount);

// Two items of the same type, or an item/book plus an enchanted book.
AnvilResult anvilCombine(const AnvilItem& left, const AnvilItem& right);
