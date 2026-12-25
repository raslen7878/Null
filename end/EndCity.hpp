#pragma once

#include "EndChunk.hpp"
#include "EndCityData.hpp"

#include <cstdint>
#include <memory>
#include <vector>

namespace end_dim {

// One placed piece. Local cell (lx, ly, lz) of the piece is at origin + rotate(lx, lz), y + ly.
// rotation: 0 none, 1 clockwise 90 degrees, 2 half a turn, 3 counter-clockwise 90 degrees.
struct EndCityPiece {
    const EndCityPieceData* data{nullptr};
    int x{0};
    int y{0};
    int z{0};
    int rotation{0};
    bool overwrite{true};     // air in the piece clears what is there; false: air leaves it alone
    bool foundation{false};   // bricks under its floor down to the island (the first piece)
    int genDepth{0};
    int minX{0};
    int maxX{0};
    int minY{0};
    int maxY{0};
    int minZ{0};
    int maxZ{0};
};

// An End City: the pieces in the order they are placed (later ones overwrite earlier ones).
struct EndCityPlan {
    int x{0};   // origin of the first piece
    int y{0};
    int z{0};
    int minX{0};
    int maxX{0};
    int minZ{0};
    int maxZ{0};
    bool hasShip{false};
    std::vector<EndCityPiece> pieces;
};

struct EndCityMarkerWorld {
    int x;
    int y;
    int z;
    int kind;   // EndCityMarkerKind
    int data;
};

class EndCity {
public:
    static constexpr int CellSize = 256;       // at most one city per cell
    static constexpr int SiteWindow = 144;     // ... whose first piece starts inside this window
    static constexpr int MinDistance = 1080;   // only on the outer islands

    // False when the piece data lacks something every city needs (then there are no cities).
    static bool available();
    // The city of a grid cell (nullptr when it has none). Cached and deterministic.
    static std::shared_ptr<const EndCityPlan> planInCell(int cellX, int cellZ, std::uint64_t seed);
    // The nearest generated city by the origin of its first tower.
    static std::shared_ptr<const EndCityPlan> nearestCity(int worldX, int worldZ,
                                                          std::uint64_t seed);
    // True when (worldX, worldZ) is within `margin` blocks of a city.
    static bool isNear(int worldX, int worldZ, std::uint64_t seed, int margin);
    // Builds every part of every city that falls inside this chunk.
    static void place(Chunk& chunk, std::uint64_t seed);

    // Local cell of a piece -> world cell.
    static void toWorld(const EndCityPiece& piece, int lx, int ly, int lz, int& wx, int& wy, int& wz);
    // The block a piece has at a local cell, turned the way the piece is (IgnoreBlock: not placed).
    static Block pieceBlock(const EndCityPiece& piece, int lx, int ly, int lz);
    // Shulker spawns, chest loot spots and so on, in world cells.
    static std::vector<EndCityMarkerWorld> markers(const EndCityPlan& plan);
    // The way the chest at this block faces (0 +x, 1 -x, 2 +z, 3 -z), as in the original
    // structure; 2 for a chest that is not part of a city. Cached.
    static int chestFacing(int x, int y, int z, std::uint64_t seed);
};

}
