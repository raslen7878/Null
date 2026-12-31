#pragma once
// SWAMP_HUT: the Minecraft swamp hut, without a chest. 7 x 7 x 9 cells, the floor is layer 3.
#include "StructureData.hpp"

namespace structures {

inline const Kind* swampHutKind() {
    enum : unsigned char { Skip, Empty, Log, Plank, Fence, Table, Pot, Pan,
                           RimW, RimE, RimN, RimS };
    constexpr int X = 7, Y = 7, Z = 9, Count = 12;
    static Block palette[4 * Count];
    static unsigned char cells[X * Y * Z]; // all Skip
    static const Variant variant{X, Y, Z, palette, Count, cells, 2, 3, 3, 4};
    static const Kind kind{"swamp_hut", &variant, 1};
    static const bool built = [] {
        for (int turn = 0; turn < 4; ++turn) {
            Block* p = palette + turn * Count;
            p[Skip] = IgnoreBlock;
            p[Empty] = Block::Air;
            p[Log] = Block::Wood; // oak log
            p[Plank] = Block::SprucePlanks;
            p[Fence] = Block::SpruceFence;
            p[Table] = Block::CraftingTable;
            p[Pot] = Block::FlowerPot;
            p[Pan] = Block::Cauldron;
            // spruce stairs (family 1); the high side looks into the roof
            p[RimW] = shapedStairsBlock(1, 1 + turn, 0);
            p[RimE] = shapedStairsBlock(1, 3 + turn, 0);
            p[RimN] = shapedStairsBlock(1, 2 + turn, 0);
            p[RimS] = shapedStairsBlock(1, 0 + turn, 0);
        }
        const auto set = [](int x, int y, int z, unsigned char what) {
            cells[(y * Z + z) * X + x] = what;
        };
        for (int y = 3; y <= 5; ++y) // air: porch and room
            for (int z = 1; z <= 7; ++z)
                for (int x = 1; x <= 5; ++x)
                    set(x, y, z, y == 3 ? Plank : Empty);
        for (int y = 4; y <= 5; ++y) {
            for (int z = 2; z <= 7; ++z) {
                set(1, y, z, Plank);
                set(5, y, z, Plank);
            }
            for (int x = 1; x <= 5; ++x) {
                set(x, y, 2, Plank);
                set(x, y, 7, Plank);
            }
            set(3, y, 2, Empty); // the door
        }
        for (int x : {1, 5})
            for (int z : {2, 7})
                for (int y = 0; y <= 5; ++y)
                    set(x, y, z, Log); // the four stilts and corner posts
        for (int x : {1, 5})
            for (int z : {4, 5})
                set(x, 5, z, Empty); // side windows
        set(2, 5, 2, Fence);
        set(1, 4, 1, Fence); // porch posts
        set(5, 4, 1, Fence);
        set(2, 4, 6, Table);
        set(4, 4, 6, Pan);
        set(4, 4, 3, Pot);
        for (int z = 2; z <= 7; ++z) // flat roof with a rim of stairs
            for (int x = 1; x <= 5; ++x)
                set(x, 6, z, Plank);
        for (int z = 1; z <= 8; ++z) {
            set(0, 6, z, RimW);
            set(6, 6, z, RimE);
        }
        for (int x = 1; x <= 5; ++x) {
            set(x, 6, 1, RimN);
            set(x, 6, 8, RimS);
        }
        return true;
    }();
    (void)built;
    return &kind;
}

} // namespace structures
