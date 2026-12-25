#pragma once

// IRON_GOLEM_BUILD: four iron blocks in a T with a pumpkin on top turn into an iron golem.
// Call trySpawnIronGolemFromBlocks() with the cell of the block that was just placed.

#include "World.hpp"
#include "entities/core/EntityManager.hpp"
#include "entities/mobs/passive/irongolem/IronGolem.hpp"

#include <array>
#include <memory>

namespace IronGolemBuilder {

inline bool isHead(Block block) {
    return block == Block::Pumpkin || block == Block::CarvedPumpkin;
}

inline bool is(World& world, int x, int y, int z, bool (*test)(Block)) {
    Block block = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, block) && test(block);
}
inline bool isIron(Block block) {
    return block == Block::IronBlock;
}
inline bool isAir(Block block) {
    return block == Block::Air;
}

// The pumpkin is at (hx, hy, hz); the row of three runs along (dx, dz).
inline bool matches(World& world, int hx, int hy, int hz, int dx, int dz) {
    const int row = hy - 1;
    const int base = hy - 2;
    return is(world, hx, hy, hz, isHead) && is(world, hx, row, hz, isIron) &&
           is(world, hx - dx, row, hz - dz, isIron) && is(world, hx + dx, row, hz + dz, isIron) &&
           is(world, hx, base, hz, isIron) &&
           // the four corner cells must be empty
           is(world, hx - dx, hy, hz - dz, isAir) && is(world, hx + dx, hy, hz + dz, isAir) &&
           is(world, hx - dx, base, hz - dz, isAir) && is(world, hx + dx, base, hz + dz, isAir);
}

} // namespace IronGolemBuilder

inline bool trySpawnIronGolemFromBlocks(World& world, EntityManager& entityManager, int x, int y,
                                        int z) {
    Block placed = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, placed) ||
        (placed != Block::IronBlock && !IronGolemBuilder::isHead(placed)))
        return false;
    // Where can the pumpkin be, if the new block is one of the five?
    constexpr std::array<std::array<int, 3>, 7> HeadOffsets{{{0, 0, 0},  {0, 1, 0},  {-1, 1, 0},
                                                              {1, 1, 0}, {0, 1, -1}, {0, 1, 1},
                                                              {0, 2, 0}}};
    for (const auto& offset : HeadOffsets) {
        const int hx = x + offset[0];
        const int hy = y + offset[1];
        const int hz = z + offset[2];
        for (const std::array<int, 2>& axis : {std::array<int, 2>{1, 0}, std::array<int, 2>{0, 1}}) {
            if (!IronGolemBuilder::matches(world, hx, hy, hz, axis[0], axis[1]))
                continue;
            world.setBlockAtWorld(hx, hy, hz, Block::Air);
            world.setBlockAtWorld(hx, hy - 1, hz, Block::Air);
            world.setBlockAtWorld(hx - axis[0], hy - 1, hz - axis[1], Block::Air);
            world.setBlockAtWorld(hx + axis[0], hy - 1, hz + axis[1], Block::Air);
            world.setBlockAtWorld(hx, hy - 2, hz, Block::Air);
            entityManager.spawn(std::make_unique<IronGolem>(
                Vec3{static_cast<float>(hx) + 0.5f, static_cast<float>(hy - 2),
                     static_cast<float>(hz) + 0.5f}));
            return true;
        }
    }
    return false;
}
