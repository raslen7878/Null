#pragma once

#include "Inventory.hpp"

#include <array>
#include <cstdint>

enum class EnchantingChoice : std::uint8_t {
    Efficiency,
    Unbreaking,
    Fortune,
    Sharpness,
    Knockback,
    Power, // melee / bow code (main.cpp)
    Protection,
    FireAspect,
    SilkTouch, // SurvivalStats / Entity burning / BlockInteraction
    FeatherFalling,
    Flame,
    Infinity,
    Punch,
    Loyalty,
    Impaling,
    Respiration,
    Thorns,
    Looting,
    Riptide /* REDSTONE_TRIDENT_RIPTIDE */ /* REDSTONE_TRIDENT_ENCHANTS */ // fall damage / arrows
                                                                           // (Arrow, main.cpp)
};

// One enchantment that an offer will add. Raise MaxOfferEnchantments when more
// EnchantingChoice values are added (an offer holds each enchantment at most once).
struct EnchantmentEntry {
    EnchantingChoice choice{EnchantingChoice::Efficiency};
    int level{0};
};
inline constexpr int MaxOfferEnchantments = 32;

struct EnchantmentOffer {
    int levelCost{0};
    // The clue shown on the button (vanilla shows one random enchantment of the offer).
    EnchantingChoice choice{EnchantingChoice::Efficiency};
    int enchantmentLevel{0};
    bool valid{false};
    // Everything that applyEnchantmentOffer() will add (the clue is one of these).
    std::array<EnchantmentEntry, MaxOfferEnchantments> entries{};
    int entryCount{0};
};

// Produces the three visible costs and their enchantments for one input, in the same
// order as vanilla's EnchantmentMenu.slotsChanged:
//   1. the three costs come from one random seeded with `seed`;
//   2. each slot's enchantment list comes from a random seeded with `seed + slot`;
//   3. extra enchantments are added with a chance that drops after every pick;
//   4. the clue is one random entry of that list.
// The random generator is java.util.Random / Minecraft's LegacyRandomSource.
std::array<EnchantmentOffer, 3> makeEnchantmentOffers(std::uint32_t seed, int bookshelfCount,
                                                      const ItemStack& item);

// Applies every enchantment of one offer to an item, or converts a regular book to an
// enchanted book. Returns false when nothing could be applied.
bool applyEnchantmentOffer(ItemStack& item, const EnchantmentOffer& offer);

// ANVIL: bit is an EnchantmentId value, then Efficiency, Unbreaking, Mending.
bool canReceiveEnchantment(const ItemStack& item, int bit);
