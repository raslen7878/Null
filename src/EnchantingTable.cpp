#include "EnchantingTable.hpp"
#include "LegacyRandom.hpp"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <vector>

namespace {

struct Definition {
    EnchantingChoice choice;
    int maximumLevel;
    int weight;
    int minBase;
    int minPerLevel;
    int maxBase;
    int maxPerLevel;
};

constexpr Definition Definitions[] = {
    {EnchantingChoice::Efficiency, 5, 10, 1, 10, 51, 10},
    {EnchantingChoice::Unbreaking, 3, 5, 5, 8, 55, 8},
    {EnchantingChoice::Fortune, 3, 2, 15, 9, 65, 9},
    // Sharpness: weight 10, cost 1 + 11 per level, up to +20.  Knockback: weight 5, cost
    // 5 + 20 per level, up to +50.  Power: weight 10, cost 1 + 10 per level, up to +15.
    {EnchantingChoice::Sharpness, 5, 10, 1, 11, 21, 11},
    {EnchantingChoice::Knockback, 2, 5, 5, 20, 55, 20},
    {EnchantingChoice::Power, 5, 10, 1, 10, 16, 10},
    // Protection: weight 10, cost 1 + 11 per level (+11).  Fire Aspect: weight 2, cost
    // 10 + 20 per level (+50).  Silk Touch: weight 1, cost 15 up to 65, one level.
    {EnchantingChoice::Protection, 4, 10, 1, 11, 12, 11},
    {EnchantingChoice::FireAspect, 2, 2, 10, 20, 60, 20},
    {EnchantingChoice::SilkTouch, 1, 1, 15, 0, 65, 0},
    // Feather Falling: weight 5, cost 5 + 6 per level (+6).  Flame: weight 2, cost 20 .. 50.
    // Infinity: weight 1, cost 20 .. 50.  Punch: weight 2, cost 12 + 20 per level (+25).
    {EnchantingChoice::FeatherFalling, 4, 5, 5, 6, 11, 6},
    {EnchantingChoice::Flame, 1, 2, 20, 0, 50, 0},
    {EnchantingChoice::Infinity, 1, 1, 20, 0, 50, 0},
    {EnchantingChoice::Punch, 2, 2, 12, 20, 37, 20},
    // REDSTONE_TRIDENT_ENCHANTS Loyalty: weight 5, cost 12 + 7 per level (to 50).  Impaling: weight 2, cost 1 + 8 per level (+20).
    {EnchantingChoice::Loyalty, 3, 5, 12, 7, 50, 0},
    {EnchantingChoice::Impaling, 5, 2, 1, 8, 21, 8},
    // REDSTONE_TRIDENT_RIPTIDE: weight 2, cost 17 + 7 per level (to 50)
    {EnchantingChoice::Riptide, 3, 2, 17, 7, 50, 0},
    {EnchantingChoice::Respiration, 3, 2, 10, 10, 40, 10},
    {EnchantingChoice::Thorns, 3, 1, 10, 20, 60, 20},
    {EnchantingChoice::Looting, 3, 2, 15, 9, 65, 9}
};

bool isBook(const ItemStack& item) {
    return item.isCraftItem() && (item.craftItem == CraftItem::Book
        || item.craftItem == CraftItem::EnchantedBook);
}

bool isMiningTool(const ItemStack& item) {
    if (!item.isTool()) return false;
    const ToolDefinition* definition = toolDefinition(item.tool);
    return definition != nullptr && definition->applicableCategory == BlockCategory::Stone;
}

bool isArmor(const ItemStack& item) { return item.isArmor(); }

bool isBow(const ItemStack& item) {
    return item.isCraftItem() && item.craftItem == CraftItem::Bow;
}

bool isTrident(const ItemStack& item) {   // REDSTONE_TRIDENT_ENCHANTS
    return item.isCraftItem() && item.craftItem == CraftItem::Trident;
}

bool isBoots(const ItemStack& item) {
    if (!item.isArmor()) return false;
    switch (item.armor) {
    case ArmorType::LeatherBoots: case ArmorType::ChainmailBoots: case ArmorType::IronBoots:
    case ArmorType::GoldBoots: case ArmorType::DiamondBoots: case ArmorType::NetheriteBoots:
    case ArmorType::CopperBoots:
        return true;
    default: return false;
    }
}

bool isSword(const ItemStack& item) {
    if (!item.isTool()) return false;
    switch (item.tool) {
    case ToolType::WoodenSword: case ToolType::StoneSword: case ToolType::GoldSword:
    case ToolType::IronSword: case ToolType::DiamondSword: case ToolType::NetheriteSword:
        return true;
    default: return false;
    }
}

// Pickaxe, axe, shovel or hoe: the tools Silk Touch works on.
bool isDiggingTool(const ItemStack& item) {
    if (!item.isTool()) return false;
    switch (item.tool) {
    case ToolType::WoodenPickaxe: case ToolType::StonePickaxe: case ToolType::GoldPickaxe:
    case ToolType::IronPickaxe: case ToolType::DiamondPickaxe: case ToolType::NetheritePickaxe:
    case ToolType::WoodenAxe: case ToolType::StoneAxe: case ToolType::GoldAxe:
    case ToolType::IronAxe: case ToolType::DiamondAxe: case ToolType::NetheriteAxe:
    case ToolType::WoodenShovel: case ToolType::StoneShovel: case ToolType::GoldShovel:
    case ToolType::IronShovel: case ToolType::DiamondShovel: case ToolType::NetheriteShovel:
    case ToolType::WoodenHoe: case ToolType::StoneHoe: case ToolType::GoldHoe:
    case ToolType::IronHoe: case ToolType::DiamondHoe: case ToolType::NetheriteHoe:
        return true;
    default: return false;
    }
}

bool isAxe(const ItemStack& item) {
    if (!item.isTool()) return false;
    switch (item.tool) {
    case ToolType::WoodenAxe: case ToolType::StoneAxe: case ToolType::GoldAxe:
    case ToolType::IronAxe: case ToolType::DiamondAxe: case ToolType::NetheriteAxe:
        return true;
    default: return false;
    }
}

int enchantability(const ItemStack& item) {
    if (isBook(item) || isBow(item) || isTrident(item)) return 1; /* REDSTONE_TRIDENT_ENCHANTS */
    if (item.isArmor()) {
        switch (item.armor) {
        case ArmorType::LeatherHelmet: case ArmorType::LeatherChestplate:
        case ArmorType::LeatherLeggings: case ArmorType::LeatherBoots: return 15;
        case ArmorType::GoldHelmet: case ArmorType::GoldChestplate:
        case ArmorType::GoldLeggings: case ArmorType::GoldBoots: return 25;
        case ArmorType::IronHelmet: case ArmorType::IronChestplate:
        case ArmorType::IronLeggings: case ArmorType::IronBoots: return 9;
        case ArmorType::DiamondHelmet: case ArmorType::DiamondChestplate:
        case ArmorType::DiamondLeggings: case ArmorType::DiamondBoots: return 10;
        default: return 12;
        }
    }
    if (!item.isTool()) return 0;
    switch (item.tool) {
    case ToolType::WoodenPickaxe: case ToolType::WoodenAxe:
    case ToolType::WoodenShovel: case ToolType::WoodenHoe:
    case ToolType::WoodenSword: return 15;
    case ToolType::StonePickaxe: case ToolType::StoneAxe:
    case ToolType::StoneShovel: case ToolType::StoneHoe:
    case ToolType::StoneSword: return 5;
    case ToolType::GoldPickaxe: case ToolType::GoldAxe:
    case ToolType::GoldShovel: case ToolType::GoldHoe:
    case ToolType::GoldSword: return 22;
    case ToolType::IronPickaxe: case ToolType::IronAxe:
    case ToolType::IronShovel: case ToolType::IronHoe:
    case ToolType::IronSword: return 14;
    case ToolType::DiamondPickaxe: case ToolType::DiamondAxe:
    case ToolType::DiamondShovel: case ToolType::DiamondHoe:
    case ToolType::DiamondSword: return 10;
    case ToolType::NetheritePickaxe: case ToolType::NetheriteAxe:
    case ToolType::NetheriteShovel: case ToolType::NetheriteHoe:
    case ToolType::NetheriteSword: return 15;
    default: return 0;
    }
}

bool supports(const ItemStack& item, EnchantingChoice choice) {
    if (item.isCraftItem() && item.craftItem == CraftItem::Book) return true;
    switch (choice) {
    case EnchantingChoice::Efficiency:
    case EnchantingChoice::Fortune:
        return isMiningTool(item);
    case EnchantingChoice::Unbreaking:
        return item.isTool() || isArmor(item) || isBow(item);
    case EnchantingChoice::Sharpness:
        return isSword(item) || isAxe(item);
    case EnchantingChoice::Knockback:
    case EnchantingChoice::Looting:
        return isSword(item);
    case EnchantingChoice::Power:
        return isBow(item);
    case EnchantingChoice::Protection:
        return isArmor(item);
    case EnchantingChoice::FireAspect:
        return isSword(item);
    case EnchantingChoice::SilkTouch:
        return isDiggingTool(item);
    case EnchantingChoice::FeatherFalling:
        return isBoots(item);
    case EnchantingChoice::Flame:
    case EnchantingChoice::Infinity:
    case EnchantingChoice::Punch:
        return isBow(item);
    case EnchantingChoice::Respiration:
        return item.isArmor() && armorSlotFor(item.armor) == ArmorSlot::Helmet;
    case EnchantingChoice::Thorns:
        return item.isArmor() && armorSlotFor(item.armor) == ArmorSlot::Chestplate;
    case EnchantingChoice::Loyalty:   // REDSTONE_TRIDENT_ENCHANTS
    case EnchantingChoice::Impaling:
        case EnchantingChoice::Riptide:   // REDSTONE_TRIDENT_RIPTIDE
            return isTrident(item);
    }
    return false;
}

int currentLevel(const ItemStack& item, EnchantingChoice choice) {
    switch (choice) {
    case EnchantingChoice::Efficiency: return item.efficiencyLevel;
    case EnchantingChoice::Unbreaking: return item.unbreakingLevel;
    case EnchantingChoice::Fortune:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Fortune)];
    case EnchantingChoice::Sharpness:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Sharpness)];
    case EnchantingChoice::Knockback:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Knockback)];
    case EnchantingChoice::Power:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Power)];
    case EnchantingChoice::Protection:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Protection)];
    case EnchantingChoice::FireAspect:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::FireAspect)];
    case EnchantingChoice::SilkTouch:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::SilkTouch)];
    case EnchantingChoice::FeatherFalling:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::FeatherFalling)];
    case EnchantingChoice::Flame:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Flame)];
    case EnchantingChoice::Infinity:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Infinity)];
    case EnchantingChoice::Punch:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Punch)];
    case EnchantingChoice::Loyalty:   // REDSTONE_TRIDENT_ENCHANTS
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)];
    case EnchantingChoice::Impaling:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)];
    case EnchantingChoice::Riptide:   // REDSTONE_TRIDENT_RIPTIDE
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Riptide)];
    case EnchantingChoice::Respiration:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Respiration)];
    case EnchantingChoice::Thorns:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Thorns)];
    case EnchantingChoice::Looting:
        return item.extraEnchantments[enchantmentIndex(EnchantmentId::Looting)];
    }
    return 0;
}

// EnchantmentHelper.getEnchantmentCost. The two nextInt calls are sequenced on purpose:
// C++ does not define the evaluation order inside one expression.
int enchantmentCost(LegacyRandom& random, int slot, int bookshelves, int enchantValue) {
    if (enchantValue <= 0) return 0;
    bookshelves = std::min(bookshelves, 15);
    const int roll = random.nextInt(8) + 1;
    const int shelfRoll = random.nextInt(bookshelves + 1);
    const int selected = roll + (bookshelves >> 1) + shelfRoll;
    if (slot == 0) return std::max(selected / 3, 1);
    if (slot == 1) return selected * 2 / 3 + 1;
    return std::max(selected, bookshelves * 2);
}

const Definition& definitionOf(EnchantingChoice choice) {
    for (const Definition& definition : Definitions) {
        if (definition.choice == choice) return definition;
    }
    return Definitions[0];
}

// Two enchantments can share an item only if they differ. Add pairs such as
// Fortune / Silk Touch here when more enchantments become selectable.
// Infinity cannot be put on a bow that has Mending (and the reverse is never offered).
bool blockedByMending(const ItemStack& item, EnchantingChoice choice) {
    return choice == EnchantingChoice::Infinity && item.mending;
}

bool compatible(EnchantingChoice first, EnchantingChoice second) {
    if (first == second) return false;
    const bool fortuneAndSilk =
        (first == EnchantingChoice::Fortune && second == EnchantingChoice::SilkTouch)
        || (first == EnchantingChoice::SilkTouch && second == EnchantingChoice::Fortune);
    const bool loyaltyAndRiptide =   // REDSTONE_TRIDENT_RIPTIDE
        (first == EnchantingChoice::Loyalty && second == EnchantingChoice::Riptide) ||
        (first == EnchantingChoice::Riptide && second == EnchantingChoice::Loyalty);
    return !fortuneAndSilk && !loyaltyAndRiptide;
}

// EnchantmentHelper.getAvailableEnchantmentResults: for each enchantment only the
// highest level whose cost range contains `power` is a candidate.
std::vector<EnchantmentEntry> available(const ItemStack& item, int power) {
    std::vector<EnchantmentEntry> candidates;
    for (const Definition& definition : Definitions) {
        if (!supports(item, definition.choice)
            || currentLevel(item, definition.choice) >= definition.maximumLevel) continue;
        bool clashes = blockedByMending(item, definition.choice);
        for (const Definition& other : Definitions) {
            if (other.choice != definition.choice && currentLevel(item, other.choice) > 0
                && !compatible(other.choice, definition.choice)) clashes = true;
        }
        if (clashes) continue;
        for (int level = definition.maximumLevel; level >= 1; --level) {
            const int minimum = definition.minBase + (level - 1) * definition.minPerLevel;
            const int maximum = definition.maxBase + (level - 1) * definition.maxPerLevel;
            if (power >= minimum && power <= maximum) {
                candidates.push_back({definition.choice, level});
                break;
            }
        }
    }
    return candidates;
}

// WeightedRandom.getRandomItem: one nextInt(totalWeight), then walk the list.
EnchantmentEntry weightedPick(const std::vector<EnchantmentEntry>& candidates,
                              LegacyRandom& random) {
    int totalWeight = 0;
    for (const EnchantmentEntry& candidate : candidates) {
        totalWeight += definitionOf(candidate.choice).weight;
    }
    if (totalWeight <= 0) return candidates.back();
    int roll = random.nextInt(totalWeight);
    for (const EnchantmentEntry& candidate : candidates) {
        roll -= definitionOf(candidate.choice).weight;
        if (roll < 0) return candidate;
    }
    return candidates.back();
}

// EnchantmentHelper.selectEnchantment.
std::vector<EnchantmentEntry> selectEnchantments(
    const ItemStack& item, int cost, LegacyRandom& random) {
    std::vector<EnchantmentEntry> results;
    const int enchantValue = enchantability(item);
    if (enchantValue <= 0) return results;
    const int firstBonus = random.nextInt(enchantValue / 4 + 1);
    const int secondBonus = random.nextInt(enchantValue / 4 + 1);
    int power = cost + 1 + firstBonus + secondBonus;
    const float firstFloat = random.nextFloat();
    const float secondFloat = random.nextFloat();
    const float span = (firstFloat + secondFloat - 1.0f) * 0.15f;
    const float adjusted = static_cast<float>(power) + static_cast<float>(power) * span;
    power = std::max(1, static_cast<int>(std::floor(adjusted + 0.5f)));

    std::vector<EnchantmentEntry> candidates = available(item, power);
    if (candidates.empty()) return results;
    results.push_back(weightedPick(candidates, random));
    // Every further enchantment is rarer: the chance depends on the power, which halves.
    while (random.nextInt(50) <= power) {
        const EnchantingChoice last = results.back().choice;
        candidates.erase(std::remove_if(candidates.begin(), candidates.end(),
            [last](const EnchantmentEntry& entry) { return !compatible(last, entry.choice); }),
            candidates.end());
        if (candidates.empty()) break;
        results.push_back(weightedPick(candidates, random));
        power /= 2;
    }
    return results;
}

void setEnchantmentLevel(ItemStack& item, const EnchantmentEntry& entry) {
    const auto level = static_cast<std::uint8_t>(entry.level);
    switch (entry.choice) {
    case EnchantingChoice::Efficiency: item.efficiencyLevel = level; break;
    case EnchantingChoice::Unbreaking: item.unbreakingLevel = level; break;
    case EnchantingChoice::Fortune:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Fortune)] = level;
        break;
    case EnchantingChoice::Sharpness:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Sharpness)] = level;
        break;
    case EnchantingChoice::Knockback:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Knockback)] = level;
        break;
    case EnchantingChoice::Power:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Power)] = level;
        break;
    case EnchantingChoice::Protection:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Protection)] = level;
        break;
    case EnchantingChoice::FireAspect:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::FireAspect)] = level;
        break;
    case EnchantingChoice::SilkTouch:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::SilkTouch)] = level;
        break;
    case EnchantingChoice::FeatherFalling:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::FeatherFalling)] = level;
        break;
    case EnchantingChoice::Flame:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Flame)] = level;
        break;
    case EnchantingChoice::Infinity:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Infinity)] = level;
        break;
    case EnchantingChoice::Punch:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Punch)] = level;
        break;
    case EnchantingChoice::Loyalty:   // REDSTONE_TRIDENT_ENCHANTS
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Loyalty)] = level;
        break;
    case EnchantingChoice::Impaling:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Impaling)] = level;
        break;
    case EnchantingChoice::Riptide:   // REDSTONE_TRIDENT_RIPTIDE
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Riptide)] = level;
        break;
    case EnchantingChoice::Respiration:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Respiration)] = level;
        break;
    case EnchantingChoice::Thorns:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Thorns)] = level;
        break;
    case EnchantingChoice::Looting:
        item.extraEnchantments[enchantmentIndex(EnchantmentId::Looting)] = level;
        break;
    }
}

}  // namespace

std::array<EnchantmentOffer, 3> makeEnchantmentOffers(
    std::uint32_t seed, int bookshelfCount, const ItemStack& item) {
    std::array<EnchantmentOffer, 3> offers{};
    if (item.empty() || (!item.isTool() && !item.isArmor() && !isBook(item) && !isBow(item) && !isTrident(item))) return offers; /* REDSTONE_TRIDENT_ENCHANTS */
    const int bookshelves = std::clamp(bookshelfCount, 0, 15);
    const int enchantValue = enchantability(item);
    const auto baseSeed = static_cast<std::int32_t>(seed);

    // 1. All three costs come from a single random seeded with the enchantment seed.
    LegacyRandom random;
    random.setSeed(baseSeed);
    std::array<int, 3> costs{};
    for (int slot = 0; slot < 3; ++slot) {
        costs[static_cast<std::size_t>(slot)] =
            enchantmentCost(random, slot, bookshelves, enchantValue);
        if (costs[static_cast<std::size_t>(slot)] < slot + 1) {
            costs[static_cast<std::size_t>(slot)] = 0;
        }
    }

    // 2. Each slot's enchantments use their own random, seeded with `seed + slot`.
    const bool regularBook = item.isCraftItem() && item.craftItem == CraftItem::Book;
    for (int slot = 0; slot < 3; ++slot) {
        const int cost = costs[static_cast<std::size_t>(slot)];
        if (cost <= 0) continue;
        random.setSeed(static_cast<std::int32_t>(
            static_cast<std::uint32_t>(baseSeed) + static_cast<std::uint32_t>(slot)));
        std::vector<EnchantmentEntry> list = selectEnchantments(item, cost, random);
        if (list.empty()) continue;
        // A book keeps one enchantment fewer than the roll gave it.
        if (regularBook && list.size() > 1) {
            list.erase(list.begin() + random.nextInt(static_cast<int>(list.size())));
        }
        // 3. The button only shows a clue: one random enchantment of the list.
        const EnchantmentEntry clue = list[static_cast<std::size_t>(
            random.nextInt(static_cast<int>(list.size())))];

        EnchantmentOffer& offer = offers[static_cast<std::size_t>(slot)];
        offer.levelCost = cost;
        offer.choice = clue.choice;
        offer.enchantmentLevel = clue.level;
        offer.valid = true;
        for (const EnchantmentEntry& entry : list) {
            if (offer.entryCount >= MaxOfferEnchantments) break;
            offer.entries[static_cast<std::size_t>(offer.entryCount++)] = entry;
        }
    }
    return offers;
}

bool applyEnchantmentOffer(ItemStack& item, const EnchantmentOffer& offer) {
    if (!offer.valid || item.empty()) return false;
    // Decide what applies before touching the item: converting a book changes what
    // supports() answers for it.
    std::array<EnchantmentEntry, MaxOfferEnchantments> pending{};
    int pendingCount = 0;
    const auto consider = [&](const EnchantmentEntry& entry) {
        if (entry.level <= 0 || pendingCount >= MaxOfferEnchantments) return;
        if (!supports(item, entry.choice)
            || entry.level <= currentLevel(item, entry.choice)) return;
        if (blockedByMending(item, entry.choice)) return;
        for (const Definition& other : Definitions) {   // Fortune and Silk Touch exclude each other
            if (other.choice != entry.choice && currentLevel(item, other.choice) > 0
                && !compatible(other.choice, entry.choice)) return;
        }
        pending[static_cast<std::size_t>(pendingCount++)] = entry;
    };
    if (offer.entryCount > 0) {
        const int count = std::min(offer.entryCount, MaxOfferEnchantments);
        for (int index = 0; index < count; ++index) {
            consider(offer.entries[static_cast<std::size_t>(index)]);
        }
    } else {
        consider(EnchantmentEntry{offer.choice, offer.enchantmentLevel});
    }
    if (pendingCount == 0) return false;
    if (isTrident(item) && item.count != 1) return false;   // REDSTONE_TRIDENT_ENCHANTS: one trident per stack

    const bool regularBook = item.isCraftItem() && item.craftItem == CraftItem::Book;
    if (regularBook) {
        if (item.count != 1) return false;
        item.craftItem = CraftItem::EnchantedBook;
    }
    for (int index = 0; index < pendingCount; ++index) {
        setEnchantmentLevel(item, pending[static_cast<std::size_t>(index)]);
    }
    return true;
}

bool canReceiveEnchantment(const ItemStack& item, int bit) {
    // A plain book takes nothing on the anvil (supports() accepts it for the table).
    if (item.craftItem == CraftItem::Book) return false;
    constexpr EnchantingChoice order[] = {
        EnchantingChoice::Fortune, EnchantingChoice::SilkTouch, EnchantingChoice::Sharpness,
        EnchantingChoice::Protection, EnchantingChoice::Power, EnchantingChoice::FireAspect,
        EnchantingChoice::Knockback, EnchantingChoice::FeatherFalling, EnchantingChoice::Flame,
        EnchantingChoice::Infinity, EnchantingChoice::Punch, EnchantingChoice::Loyalty, EnchantingChoice::Impaling, EnchantingChoice::Riptide, /* REDSTONE_TRIDENT_ENCHANTS */ EnchantingChoice::Respiration, EnchantingChoice::Thorns,
        EnchantingChoice::Looting, EnchantingChoice::Efficiency,
        EnchantingChoice::Unbreaking};
    constexpr int count = static_cast<int>(sizeof(order) / sizeof(order[0]));
    if (bit >= 0 && bit < count) return supports(item, order[bit]);
    // Mending: anything with durability.
    return bit == count && (item.isTool() || item.isArmor() || item.craftItem == CraftItem::Bow);
}
