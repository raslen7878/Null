#pragma once
// REDSTONE_NETHER_DROPS_TABLE
// Connects the Nether (nether::Block) with the overworld items (DroppedItems / Inventory).
//
// TO SUPPORT A NEW NETHER BLOCK, ADD ONE LINE TO THE TABLE BELOW:
//   {nether::Block::X, Block::Y,   CraftItem::None, 1},   // drops (and is placed by) the overworld block Y
//   {nether::Block::X, Block::Air, CraftItem::Z,    3},   // drops 3 of the item Z (not placeable)
// The first row of a nether block decides its drop. Rows with a Block also let that held block
// be placed in the Nether (the first row with that Block wins).
// Blocks that are not in the table drop what the old switch in main.cpp says (or nothing).
#include "Chunk.hpp"
#include "DroppedItems.hpp"
#include "Inventory.hpp"
#include "NetherChunk.hpp"

#include <cstddef>

namespace netherdrops {

struct Entry {
    nether::Block netherBlock;
    Block block;       // Block::Air when it drops a CraftItem
    CraftItem craft;   // CraftItem::None when it drops a Block
    int count;
};

inline const Entry* table(std::size_t& size) {
    static const Entry entries[] = {
        {nether::Block::Netherrack, Block::Netherrack, CraftItem::None, 1},
        {nether::Block::Gravel, Block::Gravel, CraftItem::None, 1},
        {nether::Block::Blackstone, Block::Blackstone, CraftItem::None, 1},
        {nether::Block::Basalt, Block::Basalt, CraftItem::None, 1},
        {nether::Block::SoulSand, Block::SouldSand, CraftItem::None, 1},
        {nether::Block::BoneBlock, Block::BoneBlock, CraftItem::None, 1},
        {nether::Block::BoneBlockX, Block::BoneBlock, CraftItem::None, 1},
        {nether::Block::BoneBlockZ, Block::BoneBlock, CraftItem::None, 1},
        {nether::Block::NetherGoldOre, Block::Air, CraftItem::GoldNugget, 3},
        {nether::Block::NetherQuartzOre, Block::Air, CraftItem::Quartz, 1},
        {nether::Block::Glowstone, Block::Air, CraftItem::GlowstoneDust, 4},
        {nether::Block::WarpedStem, Block::Air, CraftItem::WarpedPlanks, 1},
        {nether::Block::CrimsonStem, Block::Air, CraftItem::CrimsonPlanks, 1},
        {nether::Block::Bedrock, Block::Bedrock, CraftItem::None, 1},
        {nether::Block::SoulSoil, Block::SoulSoil, CraftItem::None, 1},
        {nether::Block::NetherBricks, Block::NetherBricks, CraftItem::None, 1},
        {nether::Block::Shroomlight, Block::Shroomlight, CraftItem::None, 1},
        {nether::Block::WarpedWartBlock, Block::WarpedWartBlock, CraftItem::None, 1},
        {nether::Block::NetherWartBlock, Block::NetherWartBlock, CraftItem::None, 1},
        {nether::Block::WarpedNylium, Block::Netherrack, CraftItem::None, 1},
        {nether::Block::CrimsonNylium, Block::Netherrack, CraftItem::None, 1},
        {nether::Block::MagmaBlock, Block::MagmaBlock, CraftItem::None, 1},
        {nether::Block::CrimsonFungus, Block::CrimsonFungus, CraftItem::None, 1},
        {nether::Block::WarpedFungus, Block::WarpedFungus, CraftItem::None, 1},
        {nether::Block::CrimsonRoots, Block::CrimsonRoots, CraftItem::None, 1},
        {nether::Block::WarpedRoots, Block::WarpedRoots, CraftItem::None, 1},
        {nether::Block::NetherSprouts, Block::NetherSprouts, CraftItem::None, 1},
        {nether::Block::TwistingVines, Block::TwistingVines, CraftItem::None, 1},
        {nether::Block::TwistingVinesPlant, Block::TwistingVines, CraftItem::None, 1},
        // --- add your blocks above this line ---
    };
    size = sizeof(entries) / sizeof(entries[0]);
    return entries;
}

inline const Entry* find(int netherBlock) {
    std::size_t size = 0;
    const Entry* entries = table(size);
    for (std::size_t i = 0; i < size; ++i)
        if (static_cast<int>(entries[i].netherBlock) == netherBlock)
            return &entries[i];
    return nullptr;
}
inline bool handles(int netherBlock) {
    return find(netherBlock) != nullptr;
}

// Spawns the drop of a broken Nether block at `position`.
inline bool spawnDrop(DroppedItems& drops, int netherBlock, Vec3 position) {
    const Entry* entry = find(netherBlock);
    if (entry == nullptr)
        return false;
    if (entry->craft != CraftItem::None)
        return drops.spawnNetherCraftStack(entry->craft, entry->count, position);
    bool any = false;
    for (int i = 0; i < entry->count; ++i)
        any = drops.spawnNether(entry->block, position) || any;
    return any;
}

// The Nether block a held overworld block places, or -1.
inline int placedBlock(const ItemStack& held) {
    if (held.empty() || held.isCraftItem() || held.isTool() || held.isArmor())
        return -1;
    std::size_t size = 0;
    const Entry* entries = table(size);
    for (std::size_t i = 0; i < size; ++i)
        if (entries[i].craft == CraftItem::None && entries[i].block == held.type)
            return static_cast<int>(entries[i].netherBlock);
    return -1;
}

} // namespace netherdrops
