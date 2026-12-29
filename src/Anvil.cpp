#include "Anvil.hpp"

#include <algorithm>
#include <array>

namespace {

constexpr int Total = AnvilMending + 1;
using Levels = std::array<int, Total>;

// Vanilla item multipliers, in EnchantmentId order, then Efficiency, Unbreaking, Mending.
constexpr std::array<int, Total> Multiplier{{4, 8, 1, 1, 1, 4, 2, 2, 4, 8, 4, 2, 4, 4, 4, 8, 4, 1, 2, 4}} /* REDSTONE_TRIDENT_RIPTIDE: Riptide 4 */ /* REDSTONE_TRIDENT_ENCHANTS: Loyalty 2, Impaling 4 */;

Levels levelsOf(const AnvilItem& item) {
    Levels levels{};
    for (std::size_t i = 0; i < EnchantmentCount; ++i) levels[i] = item.extra[i];
    levels[AnvilEfficiency] = item.efficiency;
    levels[AnvilUnbreaking] = item.unbreaking;
    levels[AnvilMending] = item.mending ? 1 : 0;
    return levels;
}

int maximumLevel(int id) {
    if (id == AnvilEfficiency) return 5;
    if (id == AnvilUnbreaking) return 3;
    if (id == AnvilMending) return 1;
    return EnchantmentMaximumLevels[static_cast<std::size_t>(id)];
}

bool conflicts(int a, int b) {
    const auto pair = [a, b](int x, int y) { return (a == x && b == y) || (a == y && b == x); };
    return pair(static_cast<int>(EnchantmentId::Fortune), static_cast<int>(EnchantmentId::SilkTouch))
        || pair(static_cast<int>(EnchantmentId::Infinity), AnvilMending)
        || pair(static_cast<int>(EnchantmentId::Loyalty), static_cast<int>(EnchantmentId::Riptide)); /* REDSTONE_TRIDENT_RIPTIDE */
}

void finish(AnvilResult& result) {
    result.valid = result.levelCost > 0;
    result.tooExpensive = result.levelCost >= AnvilTooExpensive;
}

}  // namespace

AnvilResult anvilRepairWithMaterial(const AnvilItem& left, int materialCount) {
    AnvilResult result;
    result.item = left;
    if (left.maxDurability <= 0) return result;
    const int perUnit = std::max(1, left.maxDurability / 4);
    while (result.materialsUsed < materialCount && result.item.durability < left.maxDurability) {
        result.item.durability = std::min(left.maxDurability, result.item.durability + perUnit);
        ++result.materialsUsed;
    }
    result.levelCost = result.materialsUsed;
    finish(result);
    return result;
}

AnvilResult anvilCombine(const AnvilItem& left, const AnvilItem& right) {
    AnvilResult result;
    result.item = left;
    if (!right.enchantedBook && right.typeId != left.typeId) return result;

    // Merging two damaged items adds their durability plus a 12% bonus.
    if (!right.enchantedBook && left.maxDurability > 0 && left.durability < left.maxDurability) {
        result.item.durability = std::min(left.maxDurability,
            left.durability + right.durability + left.maxDurability * 12 / 100);
        result.levelCost += 2;
    }

    Levels levels = levelsOf(left);
    const Levels added = levelsOf(right);
    for (int id = 0; id < Total; ++id) {
        if (added[id] <= 0) continue;
        if (!left.enchantedBook && !(left.supported & (1u << id))) continue;
        bool clash = false;
        for (int other = 0; other < Total; ++other) {
            if (levels[other] > 0 && conflicts(id, other)) clash = true;
        }
        if (clash) { ++result.levelCost; continue; }
        const int level = std::min(maximumLevel(id),
            levels[id] == added[id] ? levels[id] + 1 : std::max(levels[id], added[id]));
        if (level <= levels[id]) continue;
        levels[id] = level;
        const int multiplier = right.enchantedBook ? std::max(1, Multiplier[id] / 2) : Multiplier[id];
        result.levelCost += level * multiplier;
    }

    for (std::size_t i = 0; i < EnchantmentCount; ++i)
        result.item.extra[i] = static_cast<std::uint8_t>(levels[i]);
    result.item.efficiency = levels[AnvilEfficiency];
    result.item.unbreaking = levels[AnvilUnbreaking];
    result.item.mending = levels[AnvilMending] > 0;

    // Nothing changed (only clashes, for example) means there is no result.
    const bool changed = levels != levelsOf(left) || result.item.durability != left.durability;
    finish(result);
    result.valid = result.valid && changed;
    return result;
}
