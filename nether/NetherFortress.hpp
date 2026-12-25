#pragma once

#include "NetherChunk.hpp"

#include <cstdint>

namespace nether {

struct FortressSite {
    int centerX;   // the middle platform of the fortress
    int centerZ;
    int floorY;    // y of its floor blocks; you stand at floorY + 1
};

// Builds the parts of every Nether Fortress that fall inside this chunk, on top of
// the terrain. A fortress is a network of bridges and corridors between square
// platforms and towers, all made of Nether Bricks. Everything is decided from the
// world coordinates and the seed alone, so pieces that cross a chunk border match.
void generateFortresses(Chunk& chunk, std::uint64_t seed);

// The fortress closest to the world's start (about 70 blocks from the origin).
FortressSite startFortress(std::uint64_t seed);

}
