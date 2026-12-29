#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

// Enchantments currently implemented by this game. Existing Efficiency,
// Unbreaking, and Mending values remain in ItemStack's legacy fields so saved
// worlds keep their current layout until the inventory format is migrated.
enum class EnchantmentId : std::uint8_t {
    Fortune = 0,
    SilkTouch,
    Sharpness,
    Protection,
    Power,
    FireAspect,
    Knockback,
    FeatherFalling, // REDSTONE_ENCHANT_IDS
    Flame,          // REDSTONE_ENCHANT_IDS
    Infinity,       // REDSTONE_ENCHANT_IDS
    Punch,          // REDSTONE_ENCHANT_IDS
    Loyalty,        // REDSTONE_TRIDENT_ENCHANTS
    Impaling,       // REDSTONE_TRIDENT_ENCHANTS
    Riptide,        // REDSTONE_TRIDENT_RIPTIDE
    Respiration,
    Thorns,
    Looting,
    Count
};

inline constexpr std::size_t EnchantmentCount = static_cast<std::size_t>(EnchantmentId::Count);
// REDSTONE_TRIDENT_RIPTIDE: save files always hold this many enchantment bytes per item, so adding
// an enchantment never changes a file layout again (unused bytes are 0).
inline constexpr std::size_t SavedEnchantmentSlots = 32; // LOOTING: saves made with 16 are not supported
static_assert(EnchantmentCount <= SavedEnchantmentSlots, "raise SavedEnchantmentSlots");
using EnchantmentLevels = std::array<std::uint8_t, EnchantmentCount>;

inline constexpr std::size_t enchantmentIndex(EnchantmentId id) {
    return static_cast<std::size_t>(id);
}

inline constexpr EnchantmentLevels EnchantmentMaximumLevels{
    {3, 1, 5, 4, 5, 2, 2, 4, 1, 1, 2, 3, 5, 3, 3, 3, 3}}; /* REDSTONE_TRIDENT_ENCHANTS */

inline bool validEnchantmentLevels(const EnchantmentLevels& levels) {
    for (std::size_t index = 0; index < levels.size(); ++index) {
        if (levels[index] > EnchantmentMaximumLevels[index])
            return false;
    }
    return true;
}
