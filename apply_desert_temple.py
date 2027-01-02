#!/usr/bin/env python3
# Adds the desert temple: 4 chests and the TNT trap. Shift+F1 finds the nearest one.
# Run from the project folder. Writes nothing unless every edit fits.
import os, sys

HEADER = r'''#pragma once
// DESERT_TEMPLE: 15 x 24 x 15 cells. Layer 12 is the temple floor (ground level), the hidden
// chamber is below it: 4 chests around a stone pressure plate, 9 TNT two blocks under the plate.
#include "StructureData.hpp"
#include "redstone/Redstone.hpp"

namespace structures {

inline const Kind* desertTempleKind() {
    enum : unsigned char { Skip, Empty, Sand, Cut, Carved, Orange, Blue, Boom, Box, Plate };
    constexpr int X = 15, Y = 24, Z = 15, Count = 10;
    static Block palette[4 * Count];
    static unsigned char cells[X * Y * Z]; // all Skip
    static const Variant variant{X, Y, Z, palette, Count, cells, 13, 7, 3, 7};
    static const Kind kind{"desert_temple", &variant, 1};
    static const bool built = [] {
        for (int turn = 0; turn < 4; ++turn) {
            Block* p = palette + turn * Count;
            p[Skip] = IgnoreBlock;
            p[Empty] = Block::Air;
            p[Sand] = Block::Sandstone;
            p[Cut] = Block::CutSandstone;
            p[Carved] = Block::ChiseledSandstone;
            p[Orange] = Block::OrangeTerracotta;
            p[Blue] = Block::BlueTerracotta;
            p[Boom] = Block::Tnt;
            p[Box] = Block::Chest;
            p[Plate] = redstone::pressurePlateBlock(redstone::PressurePlateVariant::Stone, 0);
        }
        const auto set = [](int x, int y, int z, unsigned char what) {
            cells[(y * Z + z) * X + x] = what;
        };
        const auto box = [&](int x0, int y0, int z0, int x1, int y1, int z1, unsigned char what) {
            for (int y = y0; y <= y1; ++y)
                for (int z = z0; z <= z1; ++z)
                    for (int x = x0; x <= x1; ++x)
                        set(x, y, z, what);
        };
        // the hidden chamber
        box(3, 0, 3, 11, 11, 11, Sand);
        box(6, 1, 6, 8, 1, 8, Boom);
        box(6, 3, 6, 8, 11, 8, Empty);
        box(5, 7, 5, 9, 7, 9, Cut);
        box(6, 7, 6, 8, 7, 8, Empty);
        const int niches[4][2] = {{7, 5}, {7, 9}, {5, 7}, {9, 7}};
        for (const auto& n : niches) {
            set(n[0], 3, n[1], Box);
            set(n[0], 4, n[1], Empty);
            set(n[0], 5, n[1], Carved);
        }
        set(7, 3, 7, Plate);
        // the floor with its terracotta pattern (the blue block hides the shaft)
        box(0, 12, 0, 14, 12, 14, Sand);
        for (int d : {-2, -1, 1, 2}) {
            set(7 + d, 12, 7, Orange);
            set(7, 12, 7 + d, Orange);
        }
        for (int dx : {-1, 1})
            for (int dz : {-1, 1})
                set(7 + dx, 12, 7 + dz, Orange);
        set(7, 12, 7, Blue);
        // the hall
        box(1, 13, 1, 13, 17, 13, Sand);
        box(2, 13, 2, 12, 17, 12, Empty);
        box(6, 13, 1, 8, 15, 1, Empty); // the door
        for (int x : {4, 10})
            for (int z : {4, 10})
                box(x, 13, z, x, 17, z, Cut);
        // the stepped roof
        box(1, 18, 1, 13, 18, 13, Sand);
        box(3, 19, 3, 11, 19, 11, Cut);
        box(5, 20, 5, 9, 20, 9, Sand);
        box(6, 21, 6, 8, 21, 8, Cut);
        // the two front towers
        for (int x0 : {0, 11}) {
            box(x0, 13, 0, x0 + 3, 21, 3, Sand);
            box(x0, 22, 0, x0 + 3, 22, 3, Cut);
            box(x0 + 1, 23, 1, x0 + 2, 23, 2, Carved);
            for (int y = 15; y <= 20; ++y) {
                set(x0 + 1, y, 0, y == 18 ? Blue : Orange);
                set(x0 + 2, y, 0, y == 18 ? Blue : Orange);
            }
        }
        set(5, 17, 1, Orange);
        set(7, 17, 1, Blue);
        set(9, 17, 1, Orange);
        return true;
    }();
    (void)built;
    return &kind;
}

} // namespace structures
'''

LOOT = '''{"pools": [
 {"rolls": {"min": 2, "max": 4}, "entries": [
  {"type": "minecraft:item", "name": "minecraft:diamond", "weight": 5},
  {"type": "minecraft:item", "name": "minecraft:iron_ingot", "weight": 15, "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 5}}]},
  {"type": "minecraft:item", "name": "minecraft:gold_ingot", "weight": 15, "functions": [{"function": "minecraft:set_count", "count": {"min": 2, "max": 7}}]},
  {"type": "minecraft:item", "name": "minecraft:emerald", "weight": 15, "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 3}}]},
  {"type": "minecraft:item", "name": "minecraft:golden_apple", "weight": 10},
  {"type": "minecraft:item", "name": "minecraft:enchanted_book", "weight": 10, "functions": [{"function": "minecraft:enchant_randomly"}]}]},
 {"rolls": 4, "entries": [
  {"type": "minecraft:item", "name": "minecraft:bone", "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 8}}]},
  {"type": "minecraft:item", "name": "minecraft:rotten_flesh", "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 8}}]},
  {"type": "minecraft:item", "name": "minecraft:gunpowder", "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 8}}]},
  {"type": "minecraft:item", "name": "minecraft:string", "functions": [{"function": "minecraft:set_count", "count": {"min": 1, "max": 8}}]}]}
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
if 'DESERT_TEMPLE' in load(W):
    sys.exit('Already applied.')

edit(W, '#include "SwampHut.hpp" // SWAMP_HUT\n',
     '#include "SwampHut.hpp" // SWAMP_HUT\n#include "DesertTemple.hpp" // DESERT_TEMPLE\n')
edit(W, 'if (std::strcmp(name, "swamp_hut") == 0) // SWAMP_HUT\n',
     'if (std::strcmp(name, "desert_temple") == 0) // DESERT_TEMPLE\n'
     '        return structures::desertTempleKind();\n'
     '    if (std::strcmp(name, "swamp_hut") == 0) // SWAMP_HUT\n')
edit(W, '    {"swamp_hut", 7101,',
     '    {"desert_temple", 7201, 384, 32, 0.8f, 96, 6, 24,\n'
     '     WorldSave::MoreStructuresGeneratorVersion}, // DESERT_TEMPLE\n    {"swamp_hut", 7101,')
edit(W, '    if (std::strcmp(kind, "desert_well") == 0)\n',
     '    if (std::strcmp(kind, "desert_temple") == 0) // DESERT_TEMPLE\n'
     '        return biome == BiomeType::Desert;\n'
     '    if (std::strcmp(kind, "desert_well") == 0)\n')
edit(W, '                if (name == "igloo")\n',
     '                if (name == "desert_temple") // DESERT_TEMPLE\n'
     '                    return "desert_pyramid";\n'
     '                if (name == "igloo")\n')

edit(M, '                {GLFW_KEY_F8, &swampHutKeyWasDown,',
     '                {GLFW_KEY_F1, &templeKeyWasDown, &templeVisited, "desert_temple",\n'
     '                 "desert temple", 16}, // DESERT_TEMPLE: Shift+F1\n'
     '                {GLFW_KEY_F8, &swampHutKeyWasDown,')
edit(M, '    bool swampHutKeyWasDown = false; // SWAMP_HUT\n',
     '    bool templeKeyWasDown = false; // DESERT_TEMPLE\n'
     '    std::vector<std::pair<int, int>> templeVisited;\n'
     '    bool swampHutKeyWasDown = false; // SWAMP_HUT\n')
# a pressed pressure plate sets off TNT next to it, and TNT two blocks below it
edit(M, '''        if (!hasSignal(source))
            return;
        for (const auto& offset : offsets)''', '''        // DESERT_TEMPLE: stepping on a plate
        if (redstone::isRedstonePressurePlate(source) &&
            redstone::pressurePlateStrength(source) > 0) {
            for (const auto& offset : offsets)
                armTnt(x + offset[0], y + offset[1], z + offset[2]);
            armTnt(x, y - 2, z);
            return;
        }
        if (!hasSignal(source))
            return;
        for (const auto& offset : offsets)''')

for p, (s, crlf) in new.items():
    open(p, 'wb').write((s.replace('\n', '\r\n') if crlf else s).encode())
open('src/DesertTemple.hpp', 'w').write(HEADER)
table = 'assets/data/minecraft/loot_table/chests/desert_pyramid.json'
if not os.path.exists(table):  # keep your own file if you have one
    os.makedirs(os.path.dirname(table), exist_ok=True)
    open(table, 'w').write(LOOT)
    print('Wrote a simple loot table:', table)
print('Done: desert temple added.')
