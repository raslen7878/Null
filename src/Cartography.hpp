#pragma once

#include "Inventory.hpp"
#include "MapSystem.hpp"

// CARTOGRAPHY: what the cartography table does with the map slot and the material slot.
//   map + paper      -> the same map one zoom level out (blank, it fills while you hold it)
//   map + empty map  -> a copy of the map (the first map stays in the table)
//   map + glass      -> a locked copy of the map (the map is used up)
enum class CartographyAction { None, Zoom, Copy, Lock };

inline bool cartographyIsMap(const ItemStack& stack) {
    return stack.isCraftItem() && stack.craftItem == CraftItem::FilledMap && stack.durability > 0 &&
           stack.count == 1;
}

inline bool cartographyIsMaterial(const ItemStack& stack) {
    if (stack.empty())
        return false;
    if (stack.isCraftItem()) {
        return stack.craftItem == CraftItem::Paper || stack.craftItem == CraftItem::EmptyMap;
    }
    return !stack.isTool() && !stack.isArmor() && stack.type == Block::Glass;
}

inline CartographyAction cartographyAction(const ItemStack& map, const ItemStack& material) {
    if (!cartographyIsMap(map) || !cartographyIsMaterial(material))
        return CartographyAction::None;
    int scale = 0;
    bool locked = false;
    if (!MapSystem::mapInfo(map.durability, scale, locked))
        return CartographyAction::None;
    if (material.isCraftItem() && material.craftItem == CraftItem::Paper) {
        return !locked && scale < 4 ? CartographyAction::Zoom : CartographyAction::None;
    }
    if (material.isCraftItem())
        return CartographyAction::Copy;
    return locked ? CartographyAction::None : CartographyAction::Lock;
}

// Makes the result stack (a new map id is created). False when the map files can not be written.
inline bool cartographyMake(CartographyAction action, const ItemStack& map, ItemStack& result) {
    int id = 0;
    if (action == CartographyAction::Zoom)
        id = MapSystem::zoomOutMap(map.durability);
    else if (action == CartographyAction::Copy)
        id = MapSystem::cloneMap(map.durability, false);
    else if (action == CartographyAction::Lock)
        id = MapSystem::cloneMap(map.durability, true);
    if (id <= 0)
        return false;
    result = ItemStack{Block::Air, 1, ToolType::None, id, CraftItem::FilledMap};
    return true;
}
