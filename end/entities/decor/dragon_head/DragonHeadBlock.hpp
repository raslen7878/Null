#pragma once

#include "Entity.hpp"

namespace end_dim {

// A dragon head hanging on a wall of an End City ship. Decoration: it never moves.
class DragonHeadBlock : public Entity {
public:
    // facing: the way the snout points (0 +x, 1 -x, 2 +z, 3 -z); the wall is behind it.
    DragonHeadBlock(int cellX, int cellY, int cellZ, int facing);

    void update(float, const EntityContext&) override {}

    int facing() const { return faceDirection; }
    // Where the middle of the head is: a quarter of a block towards the wall from the cell's centre.
    Vec3 anchor() const { return pos; }

private:
    int faceDirection;
};

}
