#include "AnvilMenu.hpp"

#include "Anvil.hpp"
#include "EnchantingTable.hpp"
#include "Tools.hpp"

namespace {

int maximumDurability(const ItemStack& stack) {
    if (stack.isTool()) {
        const ToolDefinition* definition = toolDefinition(stack.tool);
        return definition != nullptr ? definition->maximumDurability : 0;
    }
    if (stack.isArmor())
        return armorMaximumDurability(stack.armor);
    if (stack.craftItem == CraftItem::Bow)
        return 384;
    if (stack.craftItem == CraftItem::FlintAndSteel)
        return 64;
    return 0;
}

bool isBook(const ItemStack& stack) {
    return stack.craftItem == CraftItem::EnchantedBook;
}

AnvilItem toAnvilItem(const ItemStack& stack) {
    AnvilItem item;
    item.typeId = static_cast<int>(stack.tool) + 1000 * static_cast<int>(stack.armor) +
                  1000000 * static_cast<int>(stack.craftItem);
    item.enchantedBook = isBook(stack);
    item.maxDurability = maximumDurability(stack);
    // Old armour and bow stacks store 0 for "full".
    item.durability = stack.durability > 0 ? stack.durability : item.maxDurability;
    item.efficiency = stack.efficiencyLevel;
    item.unbreaking = stack.unbreakingLevel;
    item.mending = stack.mending;
    item.extra = stack.extraEnchantments;
    for (int bit = 0; bit <= AnvilMending; ++bit) {
        if (canReceiveEnchantment(stack, bit))
            item.supported |= 1u << bit;
    }
    return item;
}

// Is `material` the item that repairs `stack`?
bool repairs(const ItemStack& stack, const ItemStack& material) {
    const auto is = [&](CraftItem item) { return material.craftItem == item; };
    const auto block = [&](Block type) {
        return !material.isCraftItem() && !material.isTool() && !material.isArmor() &&
               material.type == type;
    };
    if (stack.isTool()) {
        const std::string name = toolDisplayName(stack.tool);
        const auto starts = [&](const char* prefix) { return name.rfind(prefix, 0) == 0; };
        if (starts("Wood"))
            return is(CraftItem::WoodenPlanks) || is(CraftItem::JunglePlanks) ||
                   is(CraftItem::AcaciaPlanks);
        if (starts("Stone"))
            return block(Block::Cobblestone);
        if (starts("Iron"))
            return is(CraftItem::IronIngot);
        if (starts("Gold"))
            return is(CraftItem::GoldIngot);
        if (starts("Diamond"))
            return is(CraftItem::Diamond);
        if (starts("Copper"))
            return is(CraftItem::CopperIngot);
        return false;
    }
    switch (stack.armor) {
    case ArmorType::LeatherHelmet:
    case ArmorType::LeatherChestplate:
    case ArmorType::LeatherLeggings:
    case ArmorType::LeatherBoots:
        return is(CraftItem::Leather);
    case ArmorType::IronHelmet:
    case ArmorType::IronChestplate:
    case ArmorType::IronLeggings:
    case ArmorType::IronBoots:
    case ArmorType::ChainmailHelmet:
    case ArmorType::ChainmailChestplate:
    case ArmorType::ChainmailLeggings:
    case ArmorType::ChainmailBoots:
        return is(CraftItem::IronIngot);
    case ArmorType::GoldHelmet:
    case ArmorType::GoldChestplate:
    case ArmorType::GoldLeggings:
    case ArmorType::GoldBoots:
        return is(CraftItem::GoldIngot);
    case ArmorType::DiamondHelmet:
    case ArmorType::DiamondChestplate:
    case ArmorType::DiamondLeggings:
    case ArmorType::DiamondBoots:
        return is(CraftItem::Diamond);
    case ArmorType::CopperHelmet:
    case ArmorType::CopperChestplate:
    case ArmorType::CopperLeggings:
    case ArmorType::CopperBoots:
        return is(CraftItem::CopperIngot);
    default:
        return false;
    }
}

} // namespace

AnvilOffer makeAnvilOffer(const ItemStack& left, const ItemStack& right) {
    AnvilOffer offer;
    if (left.empty() || right.empty() || left.count != 1)
        return offer;
    AnvilResult result;
    if ((left.isTool() || left.isArmor()) && repairs(left, right)) {
        result = anvilRepairWithMaterial(toAnvilItem(left), right.count);
        offer.rightUsed = result.materialsUsed;
    } else {
        const bool gear =
            left.isTool() || left.isArmor() || isBook(left) || left.craftItem == CraftItem::Bow;
        const bool usable =
            right.isTool() || right.isArmor() || isBook(right) || right.craftItem == CraftItem::Bow;
        if (!gear || !usable)
            return offer;
        result = anvilCombine(toAnvilItem(left), toAnvilItem(right));
        offer.rightUsed = 1;
    }
    offer.valid = result.valid;
    offer.tooExpensive = result.tooExpensive;
    offer.levelCost = result.levelCost;
    if (!offer.valid)
        return offer;
    offer.result = left;
    if (result.item.maxDurability > 0)
        offer.result.durability = result.item.durability;
    offer.result.efficiencyLevel = static_cast<std::uint8_t>(result.item.efficiency);
    offer.result.unbreakingLevel = static_cast<std::uint8_t>(result.item.unbreaking);
    offer.result.mending = result.item.mending;
    offer.result.extraEnchantments = result.item.extra;
    return offer;
}
