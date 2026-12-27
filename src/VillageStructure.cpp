#include "VillageStructure.hpp"

#include <algorithm>
#include <vector>

namespace village {
namespace {

constexpr int Size = 47;   // width and depth
constexpr int Height = 8;  // layer 0 replaces the ground surface
constexpr int Mid = Size / 2;

enum Cell : unsigned char {
    Skip, Air, Path, Cobble, Planks, Log, Glass, Table, Farm, Water,
    Crop3, Crop5, Crop7, Fence, Lantern, Composter, HouseChest,
    DoorBottomN, DoorBottomE, DoorBottomS, DoorBottomW,
    DoorTopN, DoorTopE, DoorTopS, DoorTopW, CellCount
};

Block blockOf(int cell, int turn) {
    // Doors turn with the village: facing N -> E -> S -> W.
    if (cell >= DoorBottomN) {
        static const Block bottom[4] = {Block::OakDoorBottomNorthClosed, Block::OakDoorBottomEastClosed,
                                        Block::OakDoorBottomSouthClosed, Block::OakDoorBottomWestClosed};
        static const Block top[4] = {Block::OakDoorTopNorthClosed, Block::OakDoorTopEastClosed,
                                     Block::OakDoorTopSouthClosed, Block::OakDoorTopWestClosed};
        const bool isTop = cell >= DoorTopN;
        const int facing = (cell - (isTop ? DoorTopN : DoorBottomN) + turn) & 3;
        return isTop ? top[facing] : bottom[facing];
    }
    static const Block blocks[DoorBottomN] = {
        structures::IgnoreBlock, Block::Air, Block::DirtPath, Block::Cobblestone, Block::OakPlanks,
        Block::Wood, Block::Glass, Block::CraftingTable, Block::Farmland, Block::Water,
        Block::WheatStage3, Block::WheatStage5, Block::WheatStage7, Block::OakFence,
        Block::Lantern, Block::Composter, Block::Chest};
    return blocks[cell];
}

struct Canvas {
    std::vector<unsigned char> cells = std::vector<unsigned char>(Size * Size * Height, Skip);
    void set(int x, int y, int z, Cell c) { cells[(y * Size + z) * Size + x] = c; }
    // Ground layer plus cleared air above it (cuts into small hills).
    void ground(int x, int z, Cell c) {
        set(x, 0, z, c);
        for (int y = 1; y < Height; ++y) set(x, y, z, Air);
    }
};

// A house with its corner at (x0, z0), w x d blocks. side: the wall with the door (0 N, 1 E, 2 S, 3 W).
void house(Canvas& c, int x0, int z0, int w, int d, int side) {
    const int x1 = x0 + w - 1, z1 = z0 + d - 1;
    for (int z = z0 - 1; z <= z1 + 1; ++z)
        for (int x = x0 - 1; x <= x1 + 1; ++x)
            c.ground(x, z, Path);
    for (int z = z0; z <= z1; ++z) {
        for (int x = x0; x <= x1; ++x) {
            const bool edgeX = x == x0 || x == x1;
            const bool edgeZ = z == z0 || z == z1;
            c.set(x, 0, z, Cobble);
            if (edgeX || edgeZ)
                for (int y = 1; y <= 3; ++y) c.set(x, y, z, edgeX && edgeZ ? Log : Planks);
        }
    }
    // windows in the middle of each wall
    c.set(x0 + w / 2, 2, z0, Glass);
    c.set(x0 + w / 2, 2, z1, Glass);
    c.set(x0, 2, z0 + d / 2, Glass);
    c.set(x1, 2, z0 + d / 2, Glass);
    // stepped roof
    for (int step = 0; step < 3; ++step)
        for (int z = z0 + step; z <= z1 - step; ++z)
            for (int x = x0 + step; x <= x1 - step; ++x)
                c.set(x, 4 + step, z, Planks);
    // A door placed "looking north" sits on the south edge of its cell, so it faces the opposite way.
    const int doorX = side == 1 ? x1 : side == 3 ? x0 : x0 + w / 2;
    const int doorZ = side == 0 ? z0 : side == 2 ? z1 : z0 + d / 2;
    const int facing = (side + 2) & 3;
    c.set(doorX, 1, doorZ, static_cast<Cell>(DoorBottomN + facing));
    c.set(doorX, 2, doorZ, static_cast<Cell>(DoorTopN + facing));
    c.set(x0 + 1, 1, z0 + 1, Table);
    c.set(x1 - 1, 1, z1 - 1, Lantern);
    c.set(x1 - 1, 1, z0 + 1, HouseChest); // LOOT
}

void farm(Canvas& c, int x0, int z0) {
    for (int z = 0; z < 9; ++z) {
        for (int x = 0; x < 7; ++x) {
            const bool border = x == 0 || x == 6 || z == 0 || z == 8;
            c.ground(x0 + x, z0 + z, border ? Log : x == 3 ? Water : Farm);
            if (!border && x != 3)
                c.set(x0 + x, 1, z0 + z, z < 3 ? Crop3 : z < 6 ? Crop5 : Crop7);
        }
    }
    c.set(x0, 1, z0, Composter);
}

void lamp(Canvas& c, int x, int z) {
    c.ground(x, z, Cobble);
    c.set(x, 1, z, Fence);
    c.set(x, 2, z, Fence);
    c.set(x, 3, z, Lantern);
}

Canvas build(int layout) {
    Canvas c;
    // two crossing streets and a square
    for (int i = 0; i < Size; ++i)
        for (int k = -1; k <= 1; ++k) {
            c.ground(i, Mid + k, Path);
            c.ground(Mid + k, i, Path);
        }
    for (int z = Mid - 5; z <= Mid + 5; ++z)
        for (int x = Mid - 5; x <= Mid + 5; ++x)
            c.ground(x, z, Path);
    // well with a roof
    for (int z = -2; z <= 2; ++z)
        for (int x = -2; x <= 2; ++x) {
            const bool rim = std::max(x < 0 ? -x : x, z < 0 ? -z : z) == 2;
            c.set(Mid + x, 0, Mid + z, rim ? Cobble : Water);
            if (rim) c.set(Mid + x, 1, Mid + z, Cobble);
            c.set(Mid + x, 4, Mid + z, Planks);
        }
    for (int x : {-2, 2})
        for (int z : {-2, 2})
            for (int y = 2; y <= 3; ++y) c.set(Mid + x, y, Mid + z, Fence);

    // houses along the streets, each door towards its street
    house(c, 6, 14, 7, 6, 2);
    house(c, 34, 14, 7, 6, 2);
    house(c, 6, 27, 7, 7, 0);
    house(c, 27, 5, 6, 7, 3);
    house(c, 14, 35, 6, 7, 1);
    if (layout == 0) {
        house(c, 34, 27, 9, 7, 0);
        farm(c, 13, 3);
        farm(c, 29, 35);
    } else {
        house(c, 27, 35, 6, 7, 3);
        farm(c, 13, 3);
        farm(c, 35, 26);
    }
    lamp(c, Mid - 6, Mid - 6);
    lamp(c, Mid + 6, Mid - 6);
    lamp(c, Mid - 6, Mid + 6);
    lamp(c, Mid + 6, Mid + 6);
    return c;
}

struct Data {
    Canvas canvas[2] = {build(0), build(1)};
    std::vector<Block> palette;
    structures::Variant variants[2];
    structures::Kind kind{"village", variants, 2};
    Data() {
        for (int turn = 0; turn < 4; ++turn)
            for (int cell = 0; cell < CellCount; ++cell)
                palette.push_back(blockOf(cell, turn));
        for (int i = 0; i < 2; ++i)
            variants[i] = {Size, Height, Size, palette.data(), CellCount,
                           canvas[i].cells.data(), 1, Mid, 1, Mid};
    }
};

} // namespace

const structures::Kind* kind() {
    static const Data data; // built once; safe across chunk worker threads
    return &data.kind;
}

} // namespace village
