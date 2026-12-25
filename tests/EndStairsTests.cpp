#include "EndChunk.hpp"
#include "EndPlayer.hpp"
#include "EndTextureAtlas.hpp"

#include <algorithm>
#include <cmath>
#include <iostream>
#include <map>
#include <tuple>

namespace {

int failures = 0;

void check(bool condition, const char* message) {
    if (!condition) {
        std::cerr << "FAILED: " << message << '\n';
        ++failures;
    }
}

using end_dim::Block;
using end_dim::CellBox;

// A tiny world: a floor of end stone at y = 0 (its top is at 1.0) and whatever is set on top.
struct TestWorld {
    std::map<std::tuple<int, int, int>, Block> blocks;

    Block at(int x, int y, int z) const {
        if (y == 0) return Block::EndStone;
        const auto found = blocks.find(std::make_tuple(x, y, z));
        return found == blocks.end() ? Block::Air : found->second;
    }
    // A 3-wide strip (z -1..1) of one block type from y0 to y1.
    void strip(int x, int y0, int y1, Block block) {
        for (int z = -1; z <= 1; ++z) {
            for (int y = y0; y <= y1; ++y) blocks[std::make_tuple(x, y, z)] = block;
        }
    }
};

struct Walk {
    float x;
    float y;
    float maxY;
};

// Walks along +x from x = 2.5 for `seconds`.
Walk walk(const TestWorld& world, float seconds) {
    end_dim::Player player(end_dim::Vec3{2.5f, 1.0f, 0.5f});
    player.setCellBoxQuery([&world](int x, int y, int z, CellBox* boxes) {
        return end_dim::partialBoxes(world.at(x, y, z), boxes);
    });
    const auto solid = [&world](int x, int y, int z) {
        const Block block = world.at(x, y, z);
        return end_dim::isSolidBlock(block) && !end_dim::isPartialBlock(block);
    };
    end_dim::PlayerInput input;
    input.forward = 1.0f;
    float maxY = 0.0f;
    const int frames = static_cast<int>(seconds * 60.0f);
    for (int i = 0; i < frames; ++i) {
        player.update(input, 1.0f / 60.0f, 0.0f, solid, false);
        maxY = std::max(maxY, player.position().y);
    }
    return {player.position().x, player.position().y, maxY};
}

float volume(const CellBox& b) { return (b.x1 - b.x0) * (b.y1 - b.y0) * (b.z1 - b.z0); }

}

int main() {
    // The blocks themselves.
    check(end_dim::isSlab(Block::PurpurSlab) && end_dim::isSlab(Block::EndStoneBrickSlab)
              && end_dim::isSlab(Block::PurpurSlabTop) && !end_dim::isSlab(Block::PurpurBlock),
          "slabs are recognised");
    check(end_dim::isStairs(end_dim::stairsOf(false, 3)) && end_dim::isStairs(end_dim::stairsOf(true, 0, true, 4))
              && !end_dim::isStairs(Block::PurpurSlab) && !end_dim::isStairs(Block::EndRodWest),
          "stairs are recognised");
    check(end_dim::isPartialBlock(end_dim::stairsOf(false, 2)) && end_dim::isPartialBlock(Block::EndRodNorth)
              && !end_dim::isPartialBlock(Block::EndStone),
          "stairs, slabs and rods are partial blocks");
    check(end_dim::isSolidBlock(Block::PurpurSlabTop) && end_dim::isTargetable(end_dim::stairsOf(false, 1)),
          "they can be aimed at and mined");
    check(!end_dim::hidesFaces(Block::PurpurSlab) && !end_dim::hidesFaces(end_dim::stairsOf(true, 2, true, 1)),
          "they do not hide the faces next to them");
    // Every combination survives a round trip, and none is another block.
    bool roundTrip = true;
    for (int brick = 0; brick < 2; ++brick) {
        for (int shape = 0; shape < 5; ++shape) {
            for (int top = 0; top < 2; ++top) {
                for (int facing = 0; facing < 4; ++facing) {
                    const Block b = end_dim::stairsOf(brick == 1, facing, top == 1, shape);
                    roundTrip = roundTrip && end_dim::isStairs(b) && end_dim::stairsFacing(b) == facing
                        && end_dim::stairsTop(b) == (top == 1) && end_dim::stairsShape(b) == shape
                        && end_dim::isBrickStairs(b) == (brick == 1);
                }
            }
        }
    }
    check(roundTrip, "material, shape, half and facing survive a round trip");
    check(end_dim::stairFacingOf(1, 0) == 0 && end_dim::stairFacingOf(-1, 0) == 1
              && end_dim::stairFacingOf(0, 1) == 2 && end_dim::stairFacingOf(0, -1) == 3,
          "direction to facing");
    for (int facing = 0; facing < 6; ++facing) {
        check(end_dim::isRod(end_dim::rodOf(facing)) && end_dim::rodFacing(end_dim::rodOf(facing)) == facing,
              "end rod facings survive a round trip");
    }
    check(end_dim::textureForBlock(end_dim::stairsOf(false, 0)) == end_dim::TextureTile::PurpurBlock
              && end_dim::textureForBlock(Block::PurpurSlabTop) == end_dim::TextureTile::PurpurBlock
              && end_dim::textureForBlock(end_dim::stairsOf(true, 3, true, 2)) == end_dim::TextureTile::EndStoneBricks
              && end_dim::textureForBlock(Block::EndRodSouth) == end_dim::TextureTile::EndRod
              && end_dim::textureForBlock(Block::PurpurPillarZ) == end_dim::TextureTile::PurpurPillar,
          "textures of the new blocks");
    check(end_dim::textureForBlockFace(Block::PurpurPillarZ, 4) == end_dim::TextureTile::PurpurPillarTop
              && end_dim::textureForBlockFace(Block::PurpurPillarZ, 2) == end_dim::TextureTile::PurpurPillar
              && end_dim::textureForBlockFace(Block::PurpurPillarX, 0) == end_dim::TextureTile::PurpurPillarTop
              && end_dim::textureForBlockFace(Block::PurpurPillar, 3) == end_dim::TextureTile::PurpurPillarTop,
          "a pillar shows its end on the faces along its axis");

    // The boxes.
    CellBox boxes[4];
    check(end_dim::partialBoxes(Block::EndStone, boxes) == 0, "a whole block has no partial boxes");
    check(end_dim::partialBoxes(Block::PurpurSlab, boxes) == 1 && boxes[0].y1 == 0.5f && boxes[0].y0 == 0.0f,
          "a slab is the lower half of the cell");
    check(end_dim::partialBoxes(Block::PurpurSlabTop, boxes) == 1 && boxes[0].y0 == 0.5f && boxes[0].y1 == 1.0f,
          "a top slab is the upper half");
    check(end_dim::partialBoxes(end_dim::stairsOf(false, 0), boxes) == 2 && boxes[1].x0 == 0.5f && boxes[1].x1 == 1.0f
              && boxes[1].y0 == 0.5f && boxes[1].y1 == 1.0f,
          "stairs rising towards +x have their step on the +x side");
    check(end_dim::partialBoxes(end_dim::stairsOf(true, 3), boxes) == 2 && boxes[1].z0 == 0.0f && boxes[1].z1 == 0.5f,
          "stairs rising towards -z have their step on the -z side");
    check(end_dim::partialBoxes(end_dim::stairsOf(false, 0, true), boxes) == 2 && boxes[0].y0 == 0.5f
              && boxes[1].y0 == 0.0f && boxes[1].y1 == 0.5f,
          "upside-down stairs have the slab on top and the step below");
    // Corners: an outer corner has a quarter step, an inner corner a half step and a quarter.
    for (int facing = 0; facing < 4; ++facing) {
        for (int shape = 1; shape < 5; ++shape) {
            const int count = end_dim::partialBoxes(end_dim::stairsOf(false, facing, false, shape), boxes);
            float stepVolume = 0.0f;
            for (int i = 1; i < count; ++i) stepVolume += volume(boxes[i]);
            const bool outer = shape >= 3;
            check(count == (outer ? 2 : 3), "corner stairs have one or two step boxes");
            check(std::abs(stepVolume - (outer ? 0.125f : 0.375f)) < 0.0001f, "a quarter or three quarters of a half block");
        }
    }
    // Facing east, "right" is south (+z): the outer right corner is the south-east quarter of the step.
    end_dim::partialBoxes(end_dim::stairsOf(false, 0, false, 4), boxes);
    check(boxes[1].x0 == 0.5f && boxes[1].z0 == 0.5f && boxes[1].x1 == 1.0f && boxes[1].z1 == 1.0f,
          "outer_right facing east is the +x +z quarter");
    end_dim::partialBoxes(end_dim::stairsOf(false, 0, false, 3), boxes);
    check(boxes[1].x0 == 0.5f && boxes[1].z0 == 0.0f && boxes[1].z1 == 0.5f, "outer_left facing east is the +x -z quarter");
    end_dim::partialBoxes(end_dim::stairsOf(false, 0, false, 2), boxes);
    check(boxes[2].x0 == 0.0f && boxes[2].x1 == 0.5f && boxes[2].z0 == 0.5f, "inner_right facing east adds the -x +z quarter");
    // Rods: a stick and a base plate on the side away from where they point.
    check(end_dim::partialBoxes(Block::EndRod, boxes) == 2 && boxes[1].y1 < 0.1f && boxes[0].y1 == 1.0f,
          "a rod pointing up stands on a plate");
    check(end_dim::partialBoxes(Block::EndRodNorth, boxes) == 2 && boxes[1].z0 > 0.9f && boxes[0].z0 == 0.0f,
          "a rod pointing north has its plate on the south side of the cell");

    // Walking up a flight of four stairs without jumping.
    {
        TestWorld world;
        for (int k = 0; k < 4; ++k) {
            if (k > 0) world.strip(5 + k, 1, k, Block::EndStone);
            world.strip(5 + k, 1 + k, 1 + k, end_dim::stairsOf(false, 0));
        }
        for (int x = 9; x <= 24; ++x) world.strip(x, 1, 4, Block::EndStone);
        const Walk result = walk(world, 3.0f);
        check(result.x > 12.0f, "the player gets up the stairs and on");
        check(std::abs(result.y - 5.0f) < 0.1f, "and stands on top, four blocks higher");
    }
    // A slab: stepped onto and off again.
    {
        TestWorld world;
        world.strip(5, 1, 1, Block::PurpurSlab);
        const Walk result = walk(world, 2.5f);
        check(result.x > 9.0f, "the player walks over a slab");
        check(result.maxY > 1.45f && result.maxY < 1.7f, "standing on it half a block up");
        check(std::abs(result.y - 1.0f) < 0.1f, "and comes down again behind it");
    }
    // A whole block is still a wall: no climbing for free.
    {
        TestWorld world;
        world.strip(5, 1, 1, Block::EndStone);
        const Walk result = walk(world, 3.0f);
        check(result.x < 5.0f, "a whole block stops the player");
        check(std::abs(result.y - 1.0f) < 0.1f, "who stays on the ground");
    }
    // Stairs met from their high side are a wall (a block high), so they need a jump.
    {
        TestWorld world;
        world.strip(5, 1, 1, end_dim::stairsOf(false, 1));   // rises towards -x: the player arrives at the tall side
        const Walk result = walk(world, 3.0f);
        check(result.x < 5.0f && std::abs(result.y - 1.0f) < 0.1f, "stairs met from the high side stop the player");
    }
    // Upside-down stairs and top slabs are walked under: the empty half below is free.
    {
        TestWorld world;
        world.strip(5, 1, 1, Block::PurpurSlabTop);   // y 1.5 .. 2.0: the player is 1.8 tall, so this is in the way
        const Walk blocked = walk(world, 3.0f);
        check(blocked.x < 5.0f, "a top slab at head height stops the player");
        TestWorld high;
        high.strip(5, 3, 3, Block::PurpurSlab);   // a slab at y 3..3.5: head is at 2.8 when standing
        const Walk free = walk(high, 2.5f);
        check(free.x > 9.0f, "a slab above head height is no obstacle");
    }

    if (failures == 0) std::cout << "End stairs tests passed\n";
    return failures == 0 ? 0 : 1;
}
