#include "NetherChunk.hpp"

#include <algorithm>

namespace nether {

Chunk::Chunk(int chunkX, int chunkZ)
    : x(chunkX), z(chunkZ),
      blocks(static_cast<std::size_t>(Size) * Height * Size, Block::Air) {}

bool Chunk::inBounds(int localX, int y, int localZ) {
    return localX >= 0 && localX < Size && y >= 0 && y < Height
        && localZ >= 0 && localZ < Size;
}

std::size_t Chunk::index(int localX, int y, int localZ) {
    return (static_cast<std::size_t>(y) * Size + localZ) * Size + localX;
}

Block Chunk::get(int localX, int y, int localZ) const {
    if (!inBounds(localX, y, localZ)) return Block::Air;
    return blocks[index(localX, y, localZ)];
}

bool Chunk::set(int localX, int y, int localZ, Block block) {
    if (!inBounds(localX, y, localZ)) return false;
    blocks[index(localX, y, localZ)] = block;
    return true;
}

}
