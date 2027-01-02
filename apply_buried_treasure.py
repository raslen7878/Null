#!/usr/bin/env python3
# Buried treasure: a chest under beach sand, and a treasure map (red X) in shipwreck map chests.
# Shift+End finds the nearest treasure. Run from the project folder.
# Writes nothing unless every edit fits.
import os, sys

HEADER = r'''#pragma once
// BURIED_TREASURE: one chest under two blocks of sand.
#include "StructureData.hpp"

namespace structures {

inline const Kind* buriedTreasureKind() {
    static const Block palette[4 * 3] = {IgnoreBlock, Block::Chest, Block::Sand,
                                         IgnoreBlock, Block::Chest, Block::Sand,
                                         IgnoreBlock, Block::Chest, Block::Sand,
                                         IgnoreBlock, Block::Chest, Block::Sand};
    static const unsigned char cells[3] = {1, 2, 2};
    static const Variant variant{1, 3, 1, palette, 3, cells, 3, 0, 0, 0};
    static const Kind kind{"buried_treasure", &variant, 1};
    return &kind;
}

} // namespace structures
'''

LOOT = '''{"pools": [
 {"rolls": 6, "entries": [
  {"type": "minecraft:item", "name": "minecraft:iron_ingot", "weight": 20, "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 4}}]},
  {"type": "minecraft:item", "name": "minecraft:gold_ingot", "weight": 10, "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 4}}]},
  {"type": "minecraft:item", "name": "minecraft:emerald", "weight": 5, "functions": [{"function": "minecraft:set_count", "count": {"min": 4, "max": 8}}]},
  {"type": "minecraft:item", "name": "minecraft:diamond", "weight": 5, "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 2}}]},
  {"type": "minecraft:item", "name": "minecraft:cooked_cod", "weight": 10, "functions": [{"function": "minecraft:set_count", "count": {"min": 2, "max": 4}}]},
  {"type": "minecraft:item", "name": "minecraft:tnt", "weight": 5}]}
]}
'''

new = {}

def load(p):
    if p not in new:
        s = open(p, 'rb').read().decode()
        new[p] = [s.replace('\r\n', '\n'), '\r\n' in s]
    return new[p][0]

def edit(p, old, repl):
    s = load(p)
    if s.count(old) != 1:
        sys.exit(f'STOP, nothing changed: {p}: expected once, found {s.count(old)}: {old!r}')
    new[p][0] = s.replace(old, repl)

W, M = 'src/World.cpp', 'src/main.cpp'
L, H, C = 'src/LootTables.cpp', 'src/MapSystem.hpp', 'src/MapSystem.cpp'
if 'BURIED_TREASURE' in load(W):
    sys.exit('Already applied.')

# the structure
edit(W, '#include "SwampHut.hpp" // SWAMP_HUT\n',
     '#include "SwampHut.hpp" // SWAMP_HUT\n#include "BuriedTreasure.hpp" // BURIED_TREASURE\n')
edit(W, 'if (std::strcmp(name, "swamp_hut") == 0) // SWAMP_HUT\n',
     'if (std::strcmp(name, "buried_treasure") == 0) // BURIED_TREASURE\n'
     '        return structures::buriedTreasureKind();\n'
     '    if (std::strcmp(name, "swamp_hut") == 0) // SWAMP_HUT\n')
edit(W, '    {"swamp_hut", 7101,',
     '    {"buried_treasure", 7301, 192, 16, 0.9f, 48, 4, 8,\n'
     '     WorldSave::MoreStructuresGeneratorVersion, StructureGround::Beach}, // BURIED_TREASURE\n'
     '    {"swamp_hut", 7101,')
edit(W, '    if (std::strcmp(kind, "desert_well") == 0)\n',
     '    if (std::strcmp(kind, "buried_treasure") == 0) // BURIED_TREASURE\n'
     '        return biome == BiomeType::Beach;\n'
     '    if (std::strcmp(kind, "desert_well") == 0)\n')
edit(W, '                if (name == "igloo")\n',
     '                if (name == "buried_treasure") // BURIED_TREASURE\n'
     '                    return name;\n'
     '                if (name == "igloo")\n')

# the treasure map
edit(H, '// Creates a new map centred', '''// BURIED_TREASURE: draws a red X at this block on the map (kept with the world).
void setTreasureMark(int mapId, int blockX, int blockZ);

// Creates a new map centred''')
edit(C, 'int createMap(int blockX, int blockZ) {\n', '''// BURIED_TREASURE: maps/mark_<id>.txt holds the block of the X.
void setTreasureMark(int mapId, int blockX, int blockZ) {
    std::ofstream(mapsDirectory / ("mark_" + std::to_string(mapId) + ".txt"), std::ios::trunc)
        << blockX << ' ' << blockZ << '\\n';
}

int createMap(int blockX, int blockZ) {
''')
edit(C, '''    // the player: a small arrow that points where the player looks
    const float blocksPerPixel = static_cast<float>(1 << map->scale);
    const float column = (playerX - static_cast<float>(map->centerX)) / blocksPerPixel + HalfSize;
    const float row = (playerZ - static_cast<float>(map->centerZ)) / blocksPerPixel + HalfSize;
''', '''    // the player: a small arrow that points where the player looks
    const float blocksPerPixel = static_cast<float>(1 << map->scale);
    float column = (playerX - static_cast<float>(map->centerX)) / blocksPerPixel + HalfSize;
    float row = (playerZ - static_cast<float>(map->centerZ)) / blocksPerPixel + HalfSize;
    // BURIED_TREASURE: the red X. Off the map, the arrow stays on the edge to show the way.
    static std::unordered_map<std::string, std::pair<bool, std::pair<int, int>>> marks;
    const std::string markFile =
        (mapsDirectory / ("mark_" + std::to_string(mapId) + ".txt")).string();
    auto found = marks.find(markFile);
    if (found == marks.end()) {
        std::pair<int, int> at{0, 0};
        std::ifstream in(markFile);
        const bool has = static_cast<bool>(in >> at.first >> at.second);
        found = marks.emplace(markFile, std::make_pair(has, at)).first;
    }
    if (found->second.first) {
        const float unit = static_cast<float>(scale);
        const float markX =
            x + ((static_cast<float>(found->second.second.first - map->centerX)) / blocksPerPixel +
                 HalfSize) * unit;
        const float markY =
            y + ((static_cast<float>(found->second.second.second - map->centerZ)) / blocksPerPixel +
                 HalfSize) * unit;
        for (float side : {-1.0f, 1.0f}) {
            const float a = 4.0f * unit;
            const float t = 1.5f * unit;
            drawSolidTriangle(markX - a, markY - side * a, markX - a + t, markY - side * a,
                              markX + a, markY + side * a, 0.85f, 0.05f, 0.05f);
            drawSolidTriangle(markX - a, markY - side * a, markX + a, markY + side * a,
                              markX + a - t, markY + side * a, 0.85f, 0.05f, 0.05f);
        }
        column = std::clamp(column, 3.0f, static_cast<float>(MapSize) - 4.0f);
        row = std::clamp(row, 3.0f, static_cast<float>(MapSize) - 4.0f);
    }
''')
edit(L, '        for (const std::string& name : unknown)\n', '''        // BURIED_TREASURE: a shipwreck map chest also holds a map to the nearest treasure
        int treasureX = 0;
        int treasureY = 0;
        int treasureZ = 0;
        if (table == "shipwreck_map" &&
            world.findNearestStructure("buried_treasure", x, z, 0, 2048, {}, treasureX, treasureY,
                                       treasureZ)) {
            // one zoom step: 256 x 256 blocks
            const int map = MapSystem::zoomOutMap(MapSystem::createMap(treasureX, treasureZ));
            if (map > 0) {
                MapSystem::setTreasureMark(map, treasureX, treasureZ);
                for (ItemStack& slot : chest.slots) {
                    if (!slot.empty())
                        continue;
                    slot.craftItem = CraftItem::FilledMap;
                    slot.count = 1;
                    slot.durability = map;
                    break;
                }
            }
        }
        for (const std::string& name : unknown)
''')
edit(L, '#include "World.hpp"\n', '#include "MapSystem.hpp" // BURIED_TREASURE\n#include "World.hpp"\n')

# test key
edit(M, '                {GLFW_KEY_F8, &swampHutKeyWasDown,',
     '                {GLFW_KEY_END, &treasureKeyWasDown, &treasureVisited, "buried_treasure",\n'
     '                 "buried treasure", 2}, // BURIED_TREASURE: Shift+End\n'
     '                {GLFW_KEY_F8, &swampHutKeyWasDown,')
edit(M, '    bool swampHutKeyWasDown = false; // SWAMP_HUT\n',
     '    bool treasureKeyWasDown = false; // BURIED_TREASURE\n'
     '    std::vector<std::pair<int, int>> treasureVisited;\n'
     '    bool swampHutKeyWasDown = false; // SWAMP_HUT\n')

for p, (s, crlf) in new.items():
    open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode())
open('src/BuriedTreasure.hpp', 'w').write(HEADER)
table = 'assets/data/minecraft/loot_table/chests/buried_treasure.json'
if not os.path.exists(table):
    os.makedirs(os.path.dirname(table), exist_ok=True)
    open(table, 'w').write(LOOT)
    print('Wrote a simple loot table:', table)
print('Done: buried treasure added.')
