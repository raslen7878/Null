#pragma once

#include "EndChunk.hpp"
#include "EndPlayer.hpp"

namespace end_dim {

class EntityWorldView {
public:
    virtual ~EntityWorldView() = default;

    virtual bool isChunkLoadedAt(int worldX, int worldZ) const = 0;
    virtual bool isSolidAtBlock(int worldX, int y, int worldZ) const = 0;
    virtual Block blockAt(int worldX, int y, int worldZ) const = 0;
};

}
