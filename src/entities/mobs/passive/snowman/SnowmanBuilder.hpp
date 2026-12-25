#pragma once

// SNOWMAN_BUILD: two snow blocks with a pumpkin on top (a column, placed in any order) turn into a
// snowman. Call trySpawnSnowmanFromBlocks() with the cell of the block that was just placed.

#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/mobs/passive/snowman/Snowman.hpp"

#include <memory>

inline bool isSnowmanHeadBlock(Block block) {
    return block == Block::Pumpkin || block == Block::CarvedPumpkin;
}

inline bool trySpawnSnowmanFromBlocks(World& world, EntityManager& entityManager, int x, int y,
                                      int z) {
    Block placed = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, placed) ||
        (placed != Block::Snow && !isSnowmanHeadBlock(placed)))
        return false;
    // The new block is the head or one of the two snow blocks below it.
    for (int headY = y; headY <= y + 2; ++headY) {
        Block head = Block::Air;
        Block body = Block::Air;
        Block base = Block::Air;
        if (!world.tryGetBlockAtWorld(x, headY, z, head) || !isSnowmanHeadBlock(head) ||
            !world.tryGetBlockAtWorld(x, headY - 1, z, body) || body != Block::Snow ||
            !world.tryGetBlockAtWorld(x, headY - 2, z, base) || base != Block::Snow)
            continue;
        world.setBlockAtWorld(x, headY, z, Block::Air);
        world.setBlockAtWorld(x, headY - 1, z, Block::Air);
        world.setBlockAtWorld(x, headY - 2, z, Block::Air);
        entityManager.spawn(std::make_unique<Snowman>(
            Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(headY - 2),
                 static_cast<float>(z) + 0.5f}));
        return true;
    }
    return false;
}
