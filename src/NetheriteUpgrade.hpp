#pragma once
// NETHERITE: right click on a smithing table with a diamond tool or armor piece in hand and a
// netherite ingot in the inventory. Enchantments and the damage already taken are kept.
#include "Inventory.hpp"
#include "Tools.hpp"

// Turns a diamond tool or armour piece into netherite, keeping enchantments and damage.
inline bool toNetherite(ItemStack& stack) {
    if (stack.isTool()) {
        const ToolType from = stack.tool;
        ToolType to = ToolType::None;
        switch (from) {
        case ToolType::DiamondPickaxe: to = ToolType::NetheritePickaxe; break;
        case ToolType::DiamondAxe: to = ToolType::NetheriteAxe; break;
        case ToolType::DiamondShovel: to = ToolType::NetheriteShovel; break;
        case ToolType::DiamondHoe: to = ToolType::NetheriteHoe; break;
        case ToolType::DiamondSword: to = ToolType::NetheriteSword; break;
        default: return false;
        }
        const ToolDefinition* oldTool = toolDefinition(from);
        const ToolDefinition* newTool = toolDefinition(to);
        if (oldTool == nullptr || newTool == nullptr)
            return false;
        stack.durability += newTool->maximumDurability - oldTool->maximumDurability;
        stack.tool = to;
    } else if (stack.isArmor()) {
        const ArmorType from = stack.armor;
        ArmorType to = ArmorType::None;
        switch (from) {
        case ArmorType::DiamondHelmet: to = ArmorType::NetheriteHelmet; break;
        case ArmorType::DiamondChestplate: to = ArmorType::NetheriteChestplate; break;
        case ArmorType::DiamondLeggings: to = ArmorType::NetheriteLeggings; break;
        case ArmorType::DiamondBoots: to = ArmorType::NetheriteBoots; break;
        default: return false;
        }
        stack.durability += armorMaximumDurability(to) - armorMaximumDurability(from);
        stack.armor = to;
    } else {
        return false;
    }
    return true;
}

inline bool upgradeHeldToNetherite(Inventory& inventory) {
    if (inventory.count(CraftItem::NetheriteIngot) < 1)
        return false;
    ItemStack stack = inventory.selectedStack();
    if (!toNetherite(stack))
        return false;
    if (!inventory.setSlot(Inventory::MainSlotCount + inventory.selectedHotbar(), stack))
        return false;
    inventory.remove(CraftItem::NetheriteIngot, 1);
    return true;
}
