#pragma once

#include "Inventory.hpp"

#include <array>

// BOAT: one row per wood. Bamboo is a raft with its own shape and is not here.
struct BoatType {
    const char* file; // texture file stem
    const char* boatName;
    const char* chestBoatName;
    CraftItem boat;
    CraftItem chestBoat;
    CraftItem planks;
};

inline constexpr std::array<BoatType, 10> BoatTypes{{
    {"oak", "Oak Boat", "Oak Boat with Chest", CraftItem::OakBoat, CraftItem::OakChestBoat, CraftItem::WoodenPlanks},
    {"spruce", "Spruce Boat", "Spruce Boat with Chest", CraftItem::SpruceBoat, CraftItem::SpruceChestBoat, CraftItem::SprucePlanks},
    {"birch", "Birch Boat", "Birch Boat with Chest", CraftItem::BirchBoat, CraftItem::BirchChestBoat, CraftItem::BirchPlanks},
    {"jungle", "Jungle Boat", "Jungle Boat with Chest", CraftItem::JungleBoat, CraftItem::JungleChestBoat, CraftItem::JunglePlanks},
    {"acacia", "Acacia Boat", "Acacia Boat with Chest", CraftItem::AcaciaBoat, CraftItem::AcaciaChestBoat, CraftItem::AcaciaPlanks},
    {"dark_oak", "Dark Oak Boat", "Dark Oak Boat with Chest", CraftItem::DarkOakBoat, CraftItem::DarkOakChestBoat, CraftItem::DarkOakPlanks},
    {"mangrove", "Mangrove Boat", "Mangrove Boat with Chest", CraftItem::MangroveBoat, CraftItem::MangroveChestBoat, CraftItem::MangrovePlanks},
    {"cherry", "Cherry Boat", "Cherry Boat with Chest", CraftItem::CherryBoat, CraftItem::CherryChestBoat, CraftItem::CherryPlanks},
    {"pale_oak", "Pale Oak Boat", "Pale Oak Boat with Chest", CraftItem::PaleOakBoat, CraftItem::PaleOakChestBoat, CraftItem::PaleOakPlanks},
    {"poplar", "Poplar Boat", "Poplar Boat with Chest", CraftItem::PoplarBoat, CraftItem::PoplarChestBoat, CraftItem::PoplarPlanks},
}};

// Index into BoatTypes, or -1 when the item is not a boat.
inline int boatTypeOf(CraftItem item) {
    if (item == CraftItem::None)
        return -1;
    for (int i = 0; i < static_cast<int>(BoatTypes.size()); ++i) {
        const BoatType& type = BoatTypes[static_cast<std::size_t>(i)];
        if (item == type.boat || item == type.chestBoat)
            return i;
    }
    return -1;
}
inline bool isBoatItem(CraftItem item) {
    return boatTypeOf(item) >= 0;
}
inline bool isChestBoatItem(CraftItem item) {
    const int type = boatTypeOf(item);
    return type >= 0 && item == BoatTypes[static_cast<std::size_t>(type)].chestBoat;
}
// UI atlas tile: the last 20 slots (1342..1361), a boat / chest boat pair per wood.
inline int boatUiTile(CraftItem item) {
    return 1361 - 2 * boatTypeOf(item) - (isChestBoatItem(item) ? 1 : 0);
}
