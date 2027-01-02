#!/usr/bin/env python3
# Replaces the shape of the desert temple (run after apply_desert_temple.py).
import os, sys
if not os.path.exists('src/DesertTemple.hpp'):
    sys.exit('STOP: src/DesertTemple.hpp is not here. Run apply_desert_temple.py first, from the project folder.')
HEADER = r'''#pragma once
// DESERT_TEMPLE: 21 x 26 x 21 cells, a stepped pyramid with two towers. Layer 12 is the temple floor (ground level), the hidden
// chamber is below it: 4 chests around a stone pressure plate, 9 TNT two blocks under the plate.
#include "StructureData.hpp"
#include "redstone/Redstone.hpp"

namespace structures {

inline const Kind* desertTempleKind() {
    enum : unsigned char { Skip, Empty, Sand, Cut, Carved, Orange, Blue, Boom, Box, Plate,
                           StepN, StepE, StepS, StepW };
    constexpr int X = 21, Y = 26, Z = 21, Count = 14;
    static Block palette[4 * Count];
    static unsigned char cells[X * Y * Z]; // all Skip
    static const Variant variant{X, Y, Z, palette, Count, cells, 13, 10, 3, 10};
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
            // sandstone stairs (family 4), the high side looks into the tower top
            p[StepN] = shapedStairsBlock(4, 2 + turn, 0);
            p[StepE] = shapedStairsBlock(4, 3 + turn, 0);
            p[StepS] = shapedStairsBlock(4, 0 + turn, 0);
            p[StepW] = shapedStairsBlock(4, 1 + turn, 0);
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
        box(6, 0, 6, 14, 11, 14, Sand);
        box(9, 1, 9, 11, 1, 11, Boom);
        box(9, 3, 9, 11, 11, 11, Empty);
        box(8, 7, 8, 12, 7, 12, Cut);
        box(9, 7, 9, 11, 7, 11, Empty);
        const int niches[4][2] = {{10, 8}, {10, 12}, {8, 10}, {12, 10}};
        for (const auto& n : niches) {
            set(n[0], 3, n[1], Box);
            set(n[0], 4, n[1], Empty);
            set(n[0], 5, n[1], Carved);
        }
        set(10, 3, 10, Plate);
        // the floor with its terracotta pattern (the blue block hides the shaft)
        box(0, 12, 0, 20, 12, 20, Sand);
        for (int d : {-3, -2, 2, 3}) {
            set(10 + d, 12, 10, Orange);
            set(10, 12, 10 + d, Orange);
        }
        for (int dx : {-2, -1, 1, 2})
            for (int dz : {-2, -1, 1, 2})
                if ((dx == dz) || (dx == -dz))
                    set(10 + dx, 12, 10 + dz, Orange);
        set(10, 12, 10, Blue);
        // everything above the floor is cleared, then the hollow stepped pyramid goes in
        box(0, 13, 0, 20, 25, 20, Empty);
        for (int i = 0; i <= 9; ++i) {
            box(i, 13 + i, i, 20 - i, 13 + i, 20 - i, i % 3 == 2 ? Cut : Sand);
            if (i <= 7)
                box(i + 2, 13 + i, i + 2, 18 - i, 13 + i, 18 - i, Empty);
        }
        set(10, 22, 10, Carved);
        for (int x : {6, 14})
            for (int z : {6, 14}) {
                box(x, 13, z, x, 17, z, Cut);
                set(x, 15, z, Carved);
            }
        // the front wall between the towers, and the door
        box(5, 13, 0, 15, 17, 1, Sand);
        box(5, 18, 0, 15, 18, 1, Cut);
        box(9, 13, 0, 11, 15, 4, Empty);
        box(8, 16, 0, 12, 16, 0, Carved);
        set(8, 17, 0, Orange);
        set(10, 17, 0, Blue);
        set(12, 17, 0, Orange);
        // the two towers with their sign, on the front and on the outer side
        for (int x0 : {0, 16}) {
            box(x0, 13, 0, x0 + 4, 22, 4, Sand);
            box(x0, 19, 0, x0 + 4, 19, 4, Cut);
            box(x0, 23, 0, x0 + 4, 23, 4, Cut);
            for (int k = 1; k <= 3; ++k) {
                set(x0 + k, 23, 0, StepN);
                set(x0 + k, 23, 4, StepS);
                set(x0, 23, k, StepW);
                set(x0 + 4, 23, k, StepE);
            }
            box(x0 + 1, 24, 1, x0 + 3, 24, 3, Cut);
            set(x0 + 2, 25, 2, Carved);
            // rows from the top (layer 22) down, three blocks wide
            const char* sign[9] = {".O.", "O.O", "O.O", ".O.", "OOO", ".O.", ".B.", ".O.", "OOO"};
            const int side = x0 == 0 ? 0 : 20;
            for (int row = 0; row < 9; ++row)
                for (int k = 0; k < 3; ++k) {
                    const char c = sign[row][k];
                    const unsigned char what = c == 'O' ? Orange : c == 'B' ? Blue : Carved;
                    set(x0 + 1 + k, 22 - row, 0, what);
                    set(side, 22 - row, 1 + k, what);
                }
        }
        return true;
    }();
    (void)built;
    return &kind;
}

} // namespace structures
'''
open('src/DesertTemple.hpp', 'w').write(HEADER)
print('Done: new temple shape. Build again and use a new world.')
