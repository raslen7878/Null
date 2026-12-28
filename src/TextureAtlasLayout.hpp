#pragma once

struct AtlasUvRect {
    float u0;
    float u1;
    float vTop;
    float vBottom;
};

// WOOD_DOORS: BlockRows / UiRows are raised for the new tiles when needed.
namespace TextureAtlasLayout {

constexpr int BlockTileSize = 16;
constexpr int BlockPadding = 2;
constexpr int BlockColumns = 6;
constexpr int BlockRows = 137; // NETHER_WART: tiles through 752
                               // COPPER_BULB   // ENCHANTING: tiles through 654
//   // PRISMARINE (tiles through 620)
constexpr int BlockCellSize = BlockTileSize + BlockPadding * 2;
constexpr int BlockWidth = BlockColumns * BlockCellSize;
constexpr int BlockHeight = BlockRows * BlockCellSize;

constexpr int UiTileSize = 32;
constexpr int UiPadding = 2;
constexpr int UiColumns = 8;
constexpr int UiRows = 229; /* REDSTONE_STRENGTH_POTION: was 172 */ // NETHERITE: tiles through 1368
    /* REDSTONE_BLAZE_GHAST_ITEMS: was 227 */ // BLOCK_ICONS: tiles 342..1149   // RAILS: tile 311
                                              // // REDSTONE_COMPARATOR: UI tiles through 307
constexpr int UiCellSize = UiTileSize + UiPadding * 2;
constexpr int UiWidth = UiColumns * UiCellSize;
constexpr int UiHeight = UiRows * UiCellSize;

inline AtlasUvRect tileUv(int index, int tileSize, int padding, int columns, int rows) {
    const int cellSize = tileSize + padding * 2;
    const int column = index % columns;
    const int row = index / columns;
    const float atlasWidth = static_cast<float>(columns * cellSize);
    const float atlasHeight = static_cast<float>(rows * cellSize);
    return {(column * cellSize + padding + 0.5f) / atlasWidth,
            (column * cellSize + padding + tileSize - 0.5f) / atlasWidth,
            (row * cellSize + padding + 0.5f) / atlasHeight,
            (row * cellSize + padding + tileSize - 0.5f) / atlasHeight};
}

inline AtlasUvRect blockTileUv(int index) {
    return tileUv(index, BlockTileSize, BlockPadding, BlockColumns, BlockRows);
}

inline AtlasUvRect uiTileUv(int index) {
    return tileUv(index, UiTileSize, UiPadding, UiColumns, UiRows);
}

} // namespace TextureAtlasLayout
