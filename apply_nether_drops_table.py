#!/usr/bin/env python3
"""REDSTONE_NETHER_DROPS_TABLE: one table connects Nether blocks with the overworld items
(DroppedItems / Inventory): what a Nether block drops when broken and which held item places it.
New file src/NetherDrops.hpp + 3 small edits in src/main.cpp. To support a new block you only add ONE
line to the table in src/NetherDrops.hpp. Run from the project root. --dry-run supported."""
import sys, shutil
from pathlib import Path
MARK = "REDSTONE_NETHER_DROPS_TABLE"
mp = Path("src/main.cpp"); hp = Path("src/NetherDrops.hpp")
if not mp.exists():
    print(f"{MARK}: nothing changed. src/main.cpp not found (run from the project root)."); sys.exit(1)
t = mp.read_text(encoding="utf-8")
if MARK in t:
    print(f"{MARK}: already applied."); sys.exit(0)
obsidian = "REDSTONE_NETHER_OBSIDIAN" in t
anchors = {
 "inc": '#include "NetherGame.hpp"\n',
 "drop": "                const auto spawnSharedDrop = [&](int netherBlock, Vec3 position) {\n",
 "place": "                    int result = -1;\n                    if (held.type == Block::Netherrack)\n",
}
for k, a in anchors.items():
    if t.count(a) != 1:
        print(f"{MARK}: nothing changed. anchor '{k}' found {t.count(a)} times in src/main.cpp (expected 1)."); sys.exit(1)
t = t.replace(anchors["inc"], anchors["inc"] + f'#include "NetherDrops.hpp" // {MARK}\n', 1)
t = t.replace(anchors["drop"], anchors["drop"] +
    f"                    if (netherdrops::handles(netherBlock)) // {MARK}\n"
    "                        return netherdrops::spawnDrop(droppedItems, netherBlock, position);\n", 1)
t = t.replace(anchors["place"], f"                    int result = netherdrops::placedBlock(held); // {MARK}\n"
    "                    if (held.type == Block::Netherrack)\n", 1)

rows = [
 ("Netherrack",      "Block::Netherrack",   None, 1),
 ("Gravel",          "Block::Gravel",       None, 1),
 ("Blackstone",      "Block::Blackstone",   None, 1),
 ("Basalt",          "Block::Basalt",       None, 1),
 ("SoulSand",        "Block::SouldSand",    None, 1),
 ("BoneBlock",       "Block::BoneBlock",    None, 1),
 ("BoneBlockX",      "Block::BoneBlock",    None, 1),
 ("BoneBlockZ",      "Block::BoneBlock",    None, 1),
 ("NetherGoldOre",   None, "CraftItem::GoldNugget",    3),
 ("NetherQuartzOre", None, "CraftItem::Quartz",        1),
 ("Glowstone",       None, "CraftItem::GlowstoneDust", 4),
 ("WarpedStem",      None, "CraftItem::WarpedPlanks",  1),
 ("CrimsonStem",     None, "CraftItem::CrimsonPlanks", 1),
]
if obsidian:
    rows.append(("Obsidian", "Block::Obsidian", None, 1))
lines = []
for nb, blk, craft, n in rows:
    lines.append(f"    {{nether::Block::{nb}, {blk or 'Block::Air'}, {craft or 'CraftItem::None'}, {n}}},")
HEADER = f'''#pragma once
// {MARK}
// Connects the Nether (nether::Block) with the overworld items (DroppedItems / Inventory).
//
// TO SUPPORT A NEW NETHER BLOCK, ADD ONE LINE TO THE TABLE BELOW:
//   {{nether::Block::X, Block::Y,   CraftItem::None, 1}},   // drops (and is placed by) the overworld block Y
//   {{nether::Block::X, Block::Air, CraftItem::Z,    3}},   // drops 3 of the item Z (not placeable)
// The first row of a nether block decides its drop. Rows with a Block also let that held block
// be placed in the Nether (the first row with that Block wins).
// Blocks that are not in the table drop what the old switch in main.cpp says (or nothing).
#include "DroppedItems.hpp"
#include "Inventory.hpp"
#include "NetherChunk.hpp"

#include <cstddef>

namespace netherdrops {{

struct Entry {{
    nether::Block netherBlock;
    Block block;       // Block::Air when it drops a CraftItem
    CraftItem craft;   // CraftItem::None when it drops a Block
    int count;
}};

inline const Entry* table(std::size_t& size) {{
    static const Entry entries[] = {{
{chr(10).join(lines)}
        // --- add your blocks above this line ---
    }};
    size = sizeof(entries) / sizeof(entries[0]);
    return entries;
}}

inline const Entry* find(int netherBlock) {{
    std::size_t size = 0;
    const Entry* entries = table(size);
    for (std::size_t i = 0; i < size; ++i)
        if (static_cast<int>(entries[i].netherBlock) == netherBlock)
            return &entries[i];
    return nullptr;
}}

inline bool handles(int netherBlock) {{
    return find(netherBlock) != nullptr;
}}

// Spawns the drop of a broken Nether block at `position`.
inline bool spawnDrop(DroppedItems& drops, int netherBlock, Vec3 position) {{
    const Entry* entry = find(netherBlock);
    if (entry == nullptr)
        return false;
    if (entry->craft != CraftItem::None)
        return drops.spawnNetherCraftStack(entry->craft, entry->count, position);
    bool any = false;
    for (int i = 0; i < entry->count; ++i)
        any = drops.spawnNether(entry->block, position) || any;
    return any;
}}

// The Nether block a held overworld block places, or -1.
inline int placedBlock(const ItemStack& held) {{
    if (held.empty() || held.isCraftItem() || held.isTool() || held.isArmor())
        return -1;
    std::size_t size = 0;
    const Entry* entries = table(size);
    for (std::size_t i = 0; i < size; ++i)
        if (entries[i].craft == CraftItem::None && entries[i].block == held.type)
            return static_cast<int>(entries[i].netherBlock);
    return -1;
}}

}} // namespace netherdrops
'''
if "--dry-run" in sys.argv:
    print(f"{MARK}: dry run OK."); sys.exit(0)
shutil.copy2(mp, str(mp) + ".before_nether_drops_table")
mp.write_text(t, encoding="utf-8")
hp.write_text(HEADER, encoding="utf-8")
print(f"{MARK}: done. src/NetherDrops.hpp created (header only: no cmake rerun needed). Rebuild.")
