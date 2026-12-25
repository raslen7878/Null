#pragma once

#include "Chunk.hpp"
#include "Math.hpp"

class World;

struct BlockPosition {
    int x;
    int y;
    int z;
};

struct BlockRayHit {
    BlockPosition block;
    BlockPosition placement;
    BlockFace face;
    Block blockType;
    float distance;
};

bool raycastBlocks(const World& world, Vec3 origin, Vec3 direction, float maxDistance,
                   BlockRayHit& hit);
