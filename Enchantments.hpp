#pragma once

#include <array>
#include <cstddef>
#include <cstdint>

// Enchantments currently implemented by this game. Existing Efficiency, Unbreaking, and
// Mending values remain in ItemStack's legacy fields.
enum class EnchantmentId : std::uint8_t {
    Fortune = 0,
    SilkTouch,
    Sharpness,
    Protection,
    Power,
    FireAspect,
    Knockback,
    // Newer enchantments. Add new ones at the END: the saved files keep 7 bytes per item
    // and store these in the high half of the same bytes (see packEnchantments).
    FeatherFalling,
    Flame,
    Infinity,
    Punch,
    Count
};

inline constexpr std::size_t EnchantmentCount =
    static_cast<std::size_t>(EnchantmentId::Count);
using EnchantmentLevels = std::array<std::uint8_t, EnchantmentCount>;

inline constexpr std::size_t enchantmentIndex(EnchantmentId id) {
    return static_cast<std::size_t>(id);
}

inline constexpr EnchantmentLevels EnchantmentMaximumLevels{{3, 1, 5, 4, 5, 2, 2, 4, 1, 1, 2}};

inline bool validEnchantmentLevels(const EnchantmentLevels& levels) {
    for (std::size_t index = 0; index < levels.size(); ++index) {
        if (levels[index] > EnchantmentMaximumLevels[index]) return false;
    }
    return true;
}

// ---- Saved layout ------------------------------------------------------------------
// Every save file (inventory, chests, dropped items) keeps SavedEnchantmentBytes = 7 bytes
// of enchantments per item, exactly as before the newer enchantments existed, so worlds
// saved earlier load unchanged. The original seven enchantments use the low half (4 bits) of
// their byte; the n-th newer enchantment uses the HIGH half of byte n. Room for 7 newer ones.
inline constexpr std::size_t SavedEnchantmentBytes = 7;
static_assert(EnchantmentCount >= SavedEnchantmentBytes, "the original 7 enchantments come first");
static_assert(EnchantmentCount - SavedEnchantmentBytes <= SavedEnchantmentBytes,
              "more than 7 newer enchantments need a new save layout");

inline std::array<std::uint8_t, SavedEnchantmentBytes> packEnchantments(
    const EnchantmentLevels& levels) {
    std::array<std::uint8_t, SavedEnchantmentBytes> bytes{};
    for (std::size_t index = 0; index < SavedEnchantmentBytes; ++index) {
        bytes[index] = static_cast<std::uint8_t>(levels[index] & 0x0FU);
    }
    for (std::size_t index = SavedEnchantmentBytes; index < EnchantmentCount; ++index) {
        bytes[index - SavedEnchantmentBytes] = static_cast<std::uint8_t>(
            bytes[index - SavedEnchantmentBytes] | ((levels[index] & 0x0FU) << 4U));
    }
    return bytes;
}

inline EnchantmentLevels unpackEnchantments(const unsigned char* bytes) {
    EnchantmentLevels levels{};
    for (std::size_t index = 0; index < SavedEnchantmentBytes; ++index) {
        levels[index] = static_cast<std::uint8_t>(bytes[index] & 0x0FU);
    }
    for (std::size_t index = SavedEnchantmentBytes; index < EnchantmentCount; ++index) {
        levels[index] = static_cast<std::uint8_t>(bytes[index - SavedEnchantmentBytes] >> 4U);
    }
    return levels;
}
