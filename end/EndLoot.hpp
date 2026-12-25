#pragma once

#include <array>
#include <cstdint>
#include <vector>

namespace end_dim {

enum class LootItem : std::uint8_t {
    Diamond,
    IronIngot,
    Apple,
    CookedBeef,
    Coal,
    Stick,
    Flint,
    Count
};

struct LootStack {
    LootItem item;
    int count;
};

inline constexpr std::array<const char*, static_cast<std::size_t>(LootItem::Count)>
    LootItemNames{{"Diamond", "Iron Ingot", "Apple", "Cooked Beef",
                   "Coal", "Stick", "Flint"}};

inline std::uint32_t mixLootSeed(std::uint32_t value) {
    value ^= value >> 16U;
    value *= 0x7feb352dU;
    value ^= value >> 15U;
    value *= 0x846ca68bU;
    value ^= value >> 16U;
    return value;
}

inline std::vector<LootStack> generateChestLoot(int x, int y, int z, std::uint64_t seed) {
    std::uint32_t value = static_cast<std::uint32_t>(seed)
        ^ static_cast<std::uint32_t>(seed >> 32U)
        ^ static_cast<std::uint32_t>(x) * 0x9e3779b9U
        ^ static_cast<std::uint32_t>(y) * 0x85ebca6bU
        ^ static_cast<std::uint32_t>(z) * 0xc2b2ae35U;
    value = mixLootSeed(value);
    const int stackCount = 2 + static_cast<int>(value % 3U);
    std::array<bool, static_cast<std::size_t>(LootItem::Count)> used{};
    std::vector<LootStack> loot;
    loot.reserve(static_cast<std::size_t>(stackCount));

    for (int i = 0; i < stackCount; ++i) {
        value = mixLootSeed(value + static_cast<std::uint32_t>(i) * 0x27d4eb2fU);
        std::size_t itemIndex = value % used.size();
        while (used[itemIndex]) itemIndex = (itemIndex + 1U) % used.size();
        used[itemIndex] = true;

        value = mixLootSeed(value ^ 0x165667b1U);
        int count = 1 + static_cast<int>(value % 4U);
        if (itemIndex == static_cast<std::size_t>(LootItem::Diamond)) count = 1 + static_cast<int>(value % 3U);
        if (itemIndex == static_cast<std::size_t>(LootItem::IronIngot)
            || itemIndex == static_cast<std::size_t>(LootItem::Coal)
            || itemIndex == static_cast<std::size_t>(LootItem::Stick)) {
            count += 2;
        }
        loot.push_back({static_cast<LootItem>(itemIndex), count});
    }

    return loot;
}

}
