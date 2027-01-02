#pragma once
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
