#!/usr/bin/env python3
"""apply_turtle_egg.py  (TURTLE, part 4: eggs and breeding)

Run AFTER apply_turtle.py, from the project root:
    python3 apply_turtle_egg.py

What it adds
  * Block::TurtleEgg1 .. TurtleEgg4VeryCracked: 12 new block ids at the END of the Block enum
    (count 1-4 x crack stage 0-2), so no saved id moves. Small 3D model (1-4 eggs), no collision
    (you walk through it), does not stop light, breaking it drops nothing (like vanilla).
  * Textures: assets/textures/blocks/turtle_egg.png, turtle_egg_slightly_cracked.png,
    turtle_egg_very_cracked.png are loaded by TextureAtlas.cpp at start-up. The 3 new tiles go
    at the END of the TextureTile enum (generate_atlas.py is NOT needed).
  * Breeding: two adult turtles fed seagrass fall in love; one becomes pregnant, walks back to
    its home beach (where it was born / spawned) and digs 1-4 eggs into sand.
  * Eggs: every second each egg near the player may crack one stage; after the last stage it
    hatches into baby turtles. Walking on an egg (not a turtle) may break it.
  * New sounds: TurtleLayEgg, TurtleEggCrack, TurtleEggBreak, TurtleEggHatch.
  * New files: src/entities/mobs/passive/turtle/TurtleEggs.{hpp,cpp}.

Every changed file first gets a copy named <file>.before_turtle_egg. Nothing is written unless
ALL the anchors are found. Running it twice is safe.
"""
import os
import shutil
import sys

ROOT = os.getcwd()

TURTLE_DIR = "src/entities/mobs/passive/turtle/"

TURTLE_EGGS_HPP = r'''#pragma once

#include "entities/core/Entity.hpp"

#include <functional>
#include <memory>
#include <vector>

class World;

// TURTLE_EGGS: the eggs are plain blocks (Block::TurtleEgg*), so this module looks at the blocks
// around the player once a second. It cracks and hatches them, and breaks them under walkers.
namespace TurtleEggs {

struct State {
    float scanTimer{0.0f};
    float trampleTimer{0.0f};
};

struct Hooks {
    std::function<void(MobSound, Vec3)> playSound;   // sound at a world position
    std::function<void(Vec3)> spawnBaby;             // a baby turtle at a world position
};

// Call once per frame. `playerFeet` is the position of the player's feet.
void update(State& state, World& world, const std::vector<std::unique_ptr<Entity>>& entities,
            Vec3 playerFeet, float deltaTime, const Hooks& hooks);

}
'''

TURTLE_EGGS_CPP = r'''#include "entities/mobs/passive/turtle/TurtleEggs.hpp"

#include "World.hpp"

#include <algorithm>
#include <cmath>
#include <random>

namespace TurtleEggs {

namespace {

constexpr int ScanRadius = 16;            // blocks around the player (loaded chunks only)
constexpr int ScanUp = 8;
constexpr int ScanDown = 8;
constexpr float ScanInterval = 1.0f;      // seconds
constexpr float TrampleInterval = 0.5f;   // seconds
constexpr float TrampleChance = 0.34f;    // per check while something stands on an egg
constexpr float CrackChancePerScan = 1.0f / 90.0f;   // about 90 s per stage: ~4.5 minutes to hatch

std::mt19937& generator() {
    static std::mt19937 engine{std::random_device{}()};
    return engine;
}

float chance() {
    return std::uniform_real_distribution<float>(0.0f, 1.0f)(generator());
}

Vec3 centre(int x, int y, int z) {
    return Vec3{static_cast<float>(x) + 0.5f, static_cast<float>(y) + 0.2f,
                static_cast<float>(z) + 0.5f};
}

void play(const Hooks& hooks, MobSound sound, Vec3 where) {
    if (hooks.playSound) hooks.playSound(sound, where);
}

bool eggAt(const World& world, int x, int y, int z, Block& egg) {
    return y >= 0 && y < Chunk::Height && world.tryGetBlockAtWorld(x, y, z, egg)
        && isTurtleEgg(egg);
}

// One egg of the block is destroyed (the last one removes the block).
void breakOneEgg(World& world, int x, int y, int z, Block egg, const Hooks& hooks) {
    const int count = turtleEggCount(egg);
    if (count > 1) {
        world.setBlockAtWorld(x, y, z, turtleEggBlock(count - 1, turtleEggCrack(egg)));
        play(hooks, MobSound::TurtleEggCrack, centre(x, y, z));
    } else {
        world.setBlockAtWorld(x, y, z, Block::Air);
        play(hooks, MobSound::TurtleEggBreak, centre(x, y, z));
    }
}

}

void update(State& state, World& world, const std::vector<std::unique_ptr<Entity>>& entities,
            Vec3 playerFeet, float deltaTime, const Hooks& hooks) {
    state.trampleTimer -= deltaTime;
    state.scanTimer -= deltaTime;

    if (state.trampleTimer <= 0.0f) {
        state.trampleTimer = TrampleInterval;
        for (const auto& entity : entities) {
            if (entity->dying || entity->dead || !entity->grounded
                || entity->mobType() == MobType::Turtle) {
                continue;
            }
            const int x = static_cast<int>(std::floor(entity->position.x));
            const int z = static_cast<int>(std::floor(entity->position.z));
            const int y = static_cast<int>(std::floor(entity->position.y + 0.05f));
            Block egg = Block::Air;
            if (eggAt(world, x, y, z, egg) && chance() < TrampleChance) {
                breakOneEgg(world, x, y, z, egg, hooks);
            }
        }
        const int px = static_cast<int>(std::floor(playerFeet.x));
        const int pz = static_cast<int>(std::floor(playerFeet.z));
        const int py = static_cast<int>(std::floor(playerFeet.y + 0.05f));
        Block egg = Block::Air;
        if (eggAt(world, px, py, pz, egg) && chance() < TrampleChance) {
            breakOneEgg(world, px, py, pz, egg, hooks);
        }
    }

    if (state.scanTimer > 0.0f) return;
    state.scanTimer = ScanInterval;

    std::vector<Vec3> babies;
    const int centerX = static_cast<int>(std::floor(playerFeet.x));
    const int centerZ = static_cast<int>(std::floor(playerFeet.z));
    const int centerY = static_cast<int>(std::floor(playerFeet.y));
    const int topY = std::min(centerY + ScanUp, Chunk::Height - 1);
    const int bottomY = std::max(centerY - ScanDown, 0);
    for (int dz = -ScanRadius; dz <= ScanRadius; ++dz) {
        for (int dx = -ScanRadius; dx <= ScanRadius; ++dx) {
            const int x = centerX + dx;
            const int z = centerZ + dz;
            if (!world.isChunkLoadedAt(x, z)) continue;
            for (int y = topY; y >= bottomY; --y) {
                Block egg = Block::Air;
                if (!eggAt(world, x, y, z, egg)) continue;
                if (chance() >= CrackChancePerScan) continue;
                const int crack = turtleEggCrack(egg);
                if (crack < 2) {
                    world.setBlockAtWorld(x, y, z, turtleEggBlock(turtleEggCount(egg), crack + 1));
                    play(hooks, MobSound::TurtleEggCrack, centre(x, y, z));
                    continue;
                }
                // Hatch: the whole block turns into baby turtles.
                const int count = turtleEggCount(egg);
                world.setBlockAtWorld(x, y, z, Block::Air);
                play(hooks, MobSound::TurtleEggHatch, centre(x, y, z));
                for (int index = 0; index < count; ++index) {
                    const float offsetX = (chance() - 0.5f) * 0.5f;
                    const float offsetZ = (chance() - 0.5f) * 0.5f;
                    babies.push_back(Vec3{static_cast<float>(x) + 0.5f + offsetX,
                                          static_cast<float>(y) + 0.05f,
                                          static_cast<float>(z) + 0.5f + offsetZ});
                }
            }
        }
    }
    if (hooks.spawnBaby) {
        for (const Vec3& baby : babies) hooks.spawnBaby(baby);
    }
}

}
'''

ADD_TURTLE_EGG_DEF = r'''// TURTLE_EGGS: 1-4 small eggs lying on the ground. Every egg is a 5x5 base (5/16 tall) with a
// narrower cap (up to 7/16). addTextureBox maps a tile by position, so each box shows the part
// of the egg texture that lies at the same place in the block.
void Chunk::addTurtleEgg(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, int count, float light) {
    constexpr float p = 1.0f / 16.0f;
    struct Spot { float x; float z; };
    constexpr Spot single[1] = {{5.0f, 5.0f}};
    constexpr Spot many[4] = {{2.0f, 3.0f}, {9.0f, 8.0f}, {8.0f, 1.0f}, {2.0f, 9.0f}};
    const Spot* spots = count <= 1 ? single : many;
    const int eggs = count <= 1 ? 1 : std::min(count, 4);
    for (int index = 0; index < eggs; ++index) {
        const float x = spots[index].x;
        const float z = spots[index].z;
        addTextureBox(vertices, worldX, y, worldZ, x * p, 0.0f, z * p,
                      (x + 5.0f) * p, 5 * p, (z + 5.0f) * p, tile, light);
        addTextureBox(vertices, worldX, y, worldZ, (x + 1.0f) * p, 5 * p, (z + 1.0f) * p,
                      (x + 4.0f) * p, 7 * p, (z + 4.0f) * p, tile, light);
    }
}

'''

ENUM_AND_HELPERS = '''    OpenEyeblossom,
    // TURTLE_EGGS: appended so saved block IDs stay stable. count 1-4 x crack stage 0-2.
    TurtleEgg1, TurtleEgg1Cracked, TurtleEgg1VeryCracked,
    TurtleEgg2, TurtleEgg2Cracked, TurtleEgg2VeryCracked,
    TurtleEgg3, TurtleEgg3Cracked, TurtleEgg3VeryCracked,
    TurtleEgg4, TurtleEgg4Cracked, TurtleEgg4VeryCracked
};
#include "ShapedBlocks.hpp"'''

TILES_AND_HELPERS = '''    OpenEyeblossom,
    TurtleEgg,   // TURTLE_EGGS: the 3 crack stages, in this order
    TurtleEggSlightlyCracked,
    TurtleEggVeryCracked
};

// TURTLE_EGGS: 12 block ids = (number of eggs 1-4) x (crack stage 0-2).
inline bool isTurtleEgg(Block block) {
    return block >= Block::TurtleEgg1 && block <= Block::TurtleEgg4VeryCracked;
}
inline int turtleEggCount(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::TurtleEgg1)) / 3 + 1;
}
inline int turtleEggCrack(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::TurtleEgg1)) % 3;
}
inline Block turtleEggBlock(int count, int crack) {
    const int clampedCount = std::clamp(count, 1, 4);
    const int clampedCrack = std::clamp(crack, 0, 2);
    return static_cast<Block>(static_cast<int>(Block::TurtleEgg1)
                              + (clampedCount - 1) * 3 + clampedCrack);
}

inline bool isTerracottaBlock(Block block) {'''

ATLAS_EGG_BLOCK = '''    // TURTLE_EGGS: a missing texture only leaves that tile blank.
    {
        constexpr const char* eggFiles[] = {
            "turtle_egg.png", "turtle_egg_slightly_cracked.png", "turtle_egg_very_cracked.png"
        };
        for (std::size_t index = 0; index < std::size(eggFiles); ++index) {
            LoadedImage eggTile;
            const std::filesystem::path eggPath = directory / eggFiles[index];
            if (!loadPngRgba(eggPath.string(), eggTile)
                || eggTile.width != TextureAtlasLayout::BlockTileSize
                || eggTile.height != TextureAtlasLayout::BlockTileSize
                || !copyAtlasTile(atlas, eggTile,
                                  static_cast<int>(TextureTile::TurtleEgg)
                                      + static_cast<int>(index),
                                  TextureAtlasLayout::BlockTileSize,
                                  TextureAtlasLayout::BlockPadding,
                                  TextureAtlasLayout::BlockColumns)) {
                std::cerr << "Could not add turtle egg texture '" << eggPath << "'\\n";
            }
        }
    }
'''

STORAGE_LOOP = ('    for (std::size_t index = 0; index < std::size(storageBlockNames); ++index) {\n')

BREEDING_HELPERS = r'''
// TURTLE_EGGS: a pregnant turtle walks to its home beach and digs 1-4 eggs into sand.
bool eggSpotAt(World& world, int x, int y, int z) {
    Block here = Block::Air;
    Block below = Block::Air;
    return world.tryGetBlockAtWorld(x, y, z, here) && here == Block::Air
        && world.tryGetBlockAtWorld(x, y - 1, z, below)
        && (below == Block::Sand || below == Block::RedSand);
}

bool findEggSpot(World& world, Vec3 around, int radius, Vec3& out) {
    static std::mt19937 engine{std::random_device{}()};
    const int centerX = static_cast<int>(std::floor(around.x));
    const int centerZ = static_cast<int>(std::floor(around.z));
    const int top = static_cast<int>(std::floor(around.y)) + 3;
    std::vector<Vec3> spots;
    for (int dz = -radius; dz <= radius; ++dz) {
        for (int dx = -radius; dx <= radius; ++dx) {
            if (!world.isChunkLoadedAt(centerX + dx, centerZ + dz)) continue;
            for (int y = top; y >= top - 7; --y) {
                if (eggSpotAt(world, centerX + dx, y, centerZ + dz)) {
                    spots.push_back(Vec3{static_cast<float>(centerX + dx) + 0.5f,
                                         static_cast<float>(y),
                                         static_cast<float>(centerZ + dz) + 0.5f});
                    break;
                }
            }
        }
    }
    if (spots.empty()) return false;
    out = spots[std::uniform_int_distribution<std::size_t>(0, spots.size() - 1)(engine)];
    return true;
}

void updatePregnantTurtle(Entity& entity, World& world) {
    if (!entity.hasSpawnTarget && entity.pregnantSearch <= 0.0f) {
        entity.pregnantSearch = 3.0f;
        const Vec3 home = static_cast<Turtle&>(entity).homePosition();
        entity.hasSpawnTarget = findEggSpot(world, home, 6, entity.spawnTarget)
            || findEggSpot(world, entity.position, 14, entity.spawnTarget);
    }
    if (!entity.hasSpawnTarget) return;
    const float dx = entity.spawnTarget.x - entity.position.x;
    const float dz = entity.spawnTarget.z - entity.position.z;
    if (dx * dx + dz * dz > 0.8f * 0.8f) {
        entity.hasMate = true;   // Turtle::update walks towards matePosition
        entity.matePosition = entity.spawnTarget;
        return;
    }
    static std::mt19937 engine{std::random_device{}()};
    const int x = static_cast<int>(std::floor(entity.spawnTarget.x));
    const int y = static_cast<int>(std::floor(entity.spawnTarget.y + 0.01f));
    const int z = static_cast<int>(std::floor(entity.spawnTarget.z));
    if (eggSpotAt(world, x, y, z)) {
        const int count = std::uniform_int_distribution<int>(1, 4)(engine);
        world.setBlockAtWorld(x, y, z, turtleEggBlock(count, 0));
        entity.pendingSounds.push_back(MobSound::TurtleLayEgg);
        entity.heartBurst = 5;
        entity.pregnantTimer = 0.0f;
        entity.hasSpawnTarget = false;
    } else {
        entity.hasSpawnTarget = false;   // somebody built there: look for another spot
        entity.pregnantSearch = 0.0f;
    }
}
'''

import re

LAST_ENUMERATOR = r"(\n    [A-Za-z0-9_]+)([ \t]*//[^\n]*)?(\n\};\n)"


def _append_to_enum(text, header_pattern, addition):
    """Appends `addition` after the last enumerator of the enum whose header matches."""
    start = re.search(header_pattern, text)
    if not start:
        return None
    end = text.index("\n};\n", start.end())   # the newline before the closing brace
    lines = text[start.end():end].split("\n")
    while lines and not lines[-1].strip():
        lines.pop()
    if not lines:
        return None
    last = lines[-1]
    comment = ""
    if "//" in last:
        last, comment = last.split("//", 1)
        comment = "   //" + comment
    last = last.rstrip()
    if not last.strip():
        return None
    if not last.endswith(","):
        last += ","
    lines[-1] = last + comment
    return text[:start.end()] + "\n".join(lines) + "\n" + addition + text[end:]


BLOCK_ADDITION = (
    "    // TURTLE_EGGS: appended so saved block IDs stay stable. count 1-4 x crack stage 0-2.\n"
    "    TurtleEgg1, TurtleEgg1Cracked, TurtleEgg1VeryCracked,\n"
    "    TurtleEgg2, TurtleEgg2Cracked, TurtleEgg2VeryCracked,\n"
    "    TurtleEgg3, TurtleEgg3Cracked, TurtleEgg3VeryCracked,\n"
    "    TurtleEgg4, TurtleEgg4Cracked, TurtleEgg4VeryCracked")

TILE_ADDITION = (
    "    TurtleEgg,   // TURTLE_EGGS: the 3 crack stages, in this order\n"
    "    TurtleEggSlightlyCracked,\n"
    "    TurtleEggVeryCracked")

HELPERS = TILES_AND_HELPERS.split("};\n\n", 1)[1]   # the helper functions, ends with isTerracotta


def patch_chunk_hpp(text):
    """Returns the patched text, or (None, reason)."""
    if "TurtleEgg1," in text:
        return text, None
    out = _append_to_enum(text, r"enum class Block\s*:\s*std::uint16_t\s*\{", BLOCK_ADDITION)
    if out is None:
        return None, "could not find the end of 'enum class Block'"
    text = out
    count_pattern = re.compile(r"static_cast<std::size_t>\(Block::\w+\)\s*\+\s*1;")
    if len(count_pattern.findall(text)) != 1:
        return None, "could not find the BlockCount line"
    text = count_pattern.sub(
        "static_cast<std::size_t>(Block::TurtleEgg4VeryCracked) + 1;   // TURTLE_EGGS", text, 1)
    out = _append_to_enum(text, r"enum class TextureTile\s*:\s*int\s*\{", TILE_ADDITION)
    if out is None:
        return None, "could not find the end of 'enum class TextureTile'"
    text = out
    anchor = "\ninline bool isTerracottaBlock(Block block) {"
    if text.count(anchor) != 1:
        return None, "could not find isTerracottaBlock"
    text = text.replace(anchor, "\n" + HELPERS, 1)
    return text, None


PATCHES = [
    # light and faces: the egg is a small block like the brewing stand
    ("src/Chunk.hpp",
     "            && block != Block::BrewingStand   // BREWING_STAND\n"
     "            && !isPlantBlock(block)\n",
     "            && block != Block::BrewingStand   // BREWING_STAND\n"
     "            && !isTurtleEgg(block)   // TURTLE_EGGS\n"
     "            && !isPlantBlock(block)\n"),

    ("src/Chunk.hpp",
     "                    || other == Block::BrewingStand   // BREWING_STAND\n"
     "                    || isBedBlock(other)\n",
     "                    || other == Block::BrewingStand   // BREWING_STAND\n"
     "                    || isTurtleEgg(other)   // TURTLE_EGGS\n"
     "                    || isBedBlock(other)\n"),

    ("src/Chunk.hpp",
     "                            || neighbor == Block::BrewingStand   // BREWING_STAND\n"
     "                            || isBedBlock(neighbor)\n",
     "                            || neighbor == Block::BrewingStand   // BREWING_STAND\n"
     "                            || isTurtleEgg(neighbor)   // TURTLE_EGGS\n"
     "                            || isBedBlock(neighbor)\n"),

    ("src/Chunk.hpp",
     "    if (block == Block::Air || isPlantBlock(block) || isThinGroundCover(block)\n"
     "        || isBedBlock(block)) {\n",
     "    if (block == Block::Air || isPlantBlock(block) || isThinGroundCover(block)\n"
     "        || isBedBlock(block) || isTurtleEgg(block)) {   // TURTLE_EGGS\n"),

    ("src/Chunk.hpp",
     "                    if (block == Block::Air || isPlantBlock(block)\n"
     "                        || block == Block::SnowLayer) {\n"
     "                        continue;\n",
     "                    if (block == Block::Air || isPlantBlock(block)\n"
     "                        || block == Block::SnowLayer || isTurtleEgg(block)) {   // TURTLE_EGGS\n"
     "                        continue;\n"),

    ("src/Chunk.hpp",
     "        || other == Block::IronBars || other == Block::IronChain || other == Block::FlowerPot\n",
     "        || other == Block::IronBars || other == Block::IronChain || other == Block::FlowerPot\n"
     "        || isTurtleEgg(other)   // TURTLE_EGGS\n"),

    ("src/Chunk.hpp",
     "                    if (block == Block::BrewingStand) {   // BREWING_STAND\n"
     "                        addBrewingStand(vertices, worldX, y, worldZ,\n",
     "                    if (isTurtleEgg(block)) {   // TURTLE_EGGS\n"
     "                        addTurtleEgg(vertices, worldX, y, worldZ, cachedTexture(block, 0),\n"
     "                                     turtleEggCount(block),\n"
     "                                     blockFaceLight(BlockFace::Top,\n"
     "                                         columnSkyLight[static_cast<std::size_t>(y)]));\n"
     "                        continue;\n"
     "                    }\n\n"
     "                    if (block == Block::BrewingStand) {   // BREWING_STAND\n"
     "                        addBrewingStand(vertices, worldX, y, worldZ,\n"),

    ("src/Chunk.hpp",
     "    // BREWING_STAND: a rod on three plates.\n"
     "    static void addBrewingStand(",
     "    // TURTLE_EGGS: 1-4 small eggs.\n"
     "    static void addTurtleEgg(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
     "                             TextureTile tile, int count, float light);\n"
     "    // BREWING_STAND: a rod on three plates.\n"
     "    static void addBrewingStand("),

    # ---------------------------------------------------------------- Chunk.cpp
    ("src/Chunk.cpp",
     "Chunk::Chunk(int chunkX, int chunkZ) : x(chunkX), z(chunkZ) {",
     "static_assert(static_cast<int>(TextureTile::TurtleEggVeryCracked)   // TURTLE_EGGS\n"
     "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
     "              \"Turtle egg texture tiles exceed the block atlas\");\n\n"
     "Chunk::Chunk(int chunkX, int chunkZ) : x(chunkX), z(chunkZ) {"),

    ("src/Chunk.cpp",
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n",
     "    if (isTurtleEgg(block)) {   // TURTLE_EGGS\n"
     "        return static_cast<TextureTile>(static_cast<int>(TextureTile::TurtleEgg)\n"
     "                                        + turtleEggCrack(block));\n"
     "    }\n"
     "    if (block == Block::BrewingStand) return TextureTile::BrewingStand;   // BREWING_STAND\n"),

    ("src/Chunk.cpp",
     "// BREWING_STAND: like Minecraft, a 2/16 rod (14/16 tall) in the middle and three plates\n",
     ADD_TURTLE_EGG_DEF
     + "// BREWING_STAND: like Minecraft, a 2/16 rod (14/16 tall) in the middle and three plates\n"),

    # ---------------------------------------------------------------- World.cpp / neighbours
    ("src/World.cpp",
     "        && block != Block::BrewingStand   // BREWING_STAND\n"
     "        && !isThinGroundCover(block)\n",
     "        && block != Block::BrewingStand   // BREWING_STAND\n"
     "        && !isTurtleEgg(block)   // TURTLE_EGGS\n"
     "        && !isThinGroundCover(block)\n"),

    ("src/World.cpp",
     "        && !isPlantBlock(block) && !isThinGroundCover(block)\n"
     "        && !isAnyWater(block)\n"
     "        && !(isOakDoorBlock(block) && isOakDoorOpen(block))\n",
     "        && !isPlantBlock(block) && !isThinGroundCover(block)\n"
     "        && !isTurtleEgg(block)   // TURTLE_EGGS: you walk over the eggs\n"
     "        && !isAnyWater(block)\n"
     "        && !(isOakDoorBlock(block) && isOakDoorOpen(block))\n"),

    ("src/ShapedNeighbours.hpp",
     "        && other != Block::IronChain && other != Block::BrewingStand\n",
     "        && other != Block::IronChain && other != Block::BrewingStand\n"
     "        && !isTurtleEgg(other)   // TURTLE_EGGS\n"),

    # ---------------------------------------------------------------- breaking drops nothing
    ("src/BlockInteraction.cpp",
     "    const bool dropsBlock = !(pickaxeBlock && !canHarvest)\n"
     "        && (actual != Block::Stone || canHarvest);",
     "    const bool dropsBlock = !(pickaxeBlock && !canHarvest)\n"
     "        && (actual != Block::Stone || canHarvest)\n"
     "        && !isTurtleEgg(actual);   // TURTLE_EGGS: like vanilla, no item"),

    # ---------------------------------------------------------------- textures
    ("src/TextureAtlas.cpp",
     STORAGE_LOOP,
     ATLAS_EGG_BLOCK + STORAGE_LOOP),

    # ---------------------------------------------------------------- sounds
    ("src/MobSound.hpp",
     "    TurtleWalk,",
     "    TurtleLayEgg,   // TURTLE_EGGS (before TurtleWalk: apply_turtle_sounds.py anchors on it)\n"
     "    TurtleEggCrack,\n"
     "    TurtleEggBreak,\n"
     "    TurtleEggHatch,\n"
     "    TurtleWalk,",
     "TurtleLayEgg,"),

    ("src/SoundManager.cpp",
     "    case MobSound::TurtleWalk: return 0.5f;",
     "    case MobSound::TurtleLayEgg: return 0.8f;   // TURTLE_EGGS\n"
     "    case MobSound::TurtleEggCrack: return 0.8f;\n"
     "    case MobSound::TurtleEggBreak: return 0.9f;\n"
     "    case MobSound::TurtleEggHatch: return 0.9f;\n"
     "    case MobSound::TurtleWalk: return 0.5f;",
     "case MobSound::TurtleLayEgg:"),

    ("src/SoundManager.cpp",
     '        {MobSound::TurtleWalk, "entities/turtle", numberedNames("walk", 5)},',
     '        {MobSound::TurtleLayEgg, "entities/turtle/egg", numberedNames("drop_egg", 2)},   // TURTLE_EGGS\n'
     '        {MobSound::TurtleEggCrack, "entities/turtle/egg", numberedNames("egg_crack", 5)},\n'
     '        {MobSound::TurtleEggBreak, "entities/turtle/egg", numberedNames("egg_break", 2)},\n'
     '        {MobSound::TurtleEggHatch, "entities/turtle/baby", numberedNames("egg_hatched", 3)},\n'
     '        {MobSound::TurtleWalk, "entities/turtle", numberedNames("walk", 5)},',
     "{MobSound::TurtleLayEgg,"),

    # ---------------------------------------------------------------- Breeding
    ("src/entities/core/Breeding.cpp",
     '#include "entities/mobs/passive/wolf/Wolf.hpp"   // WOLF_TAME\n',
     '#include "entities/mobs/passive/wolf/Wolf.hpp"   // WOLF_TAME\n'
     '#include "entities/mobs/passive/turtle/Turtle.hpp"   // TURTLE_EGGS\n'),

    ("src/entities/core/Breeding.cpp",
     "#include <algorithm>\n#include <cmath>\n",
     "#include <algorithm>\n#include <cmath>\n#include <random>   // TURTLE_EGGS\n#include <vector>\n"),

    ("src/entities/core/Breeding.cpp",
     "    return found;\n}\n\n}\n\nbool isBreedable(MobType type) {",
     "    return found;\n}\n" + BREEDING_HELPERS + "\n}\n\nbool isBreedable(MobType type) {"),

    ("src/entities/core/Breeding.cpp",
     "    case MobType::PolarBear:   // BREED_POLAR\n"
     "    case MobType::Wolf:   // WOLF_TAME (only tamed ones: Wolf::breedingBlocked)\n"
     "        return true;",
     "    case MobType::PolarBear:   // BREED_POLAR\n"
     "    case MobType::Turtle:   // TURTLE_EGGS (seagrass; no baby: the mother lays eggs)\n"
     "    case MobType::Wolf:   // WOLF_TAME (only tamed ones: Wolf::breedingBlocked)\n"
     "        return true;"),

    ("src/entities/core/Breeding.cpp",
     "    const bool seagrassFood = block == Block::Seagrass && type == MobType::Nautilus;   // BREED_NAUTILUS",
     "    const bool seagrassFood = block == Block::Seagrass\n"
     "        && (type == MobType::Nautilus || type == MobType::Turtle);   // BREED_NAUTILUS / TURTLE_EGGS"),

    ("src/entities/core/Breeding.cpp",
     "            continue;\n        }\n        if (!entity->hasSpawnTarget && entity->pregnantSearch <= 0.0f) {",
     "            continue;\n        }\n"
     "        if (entity->mobType() == MobType::Turtle) {   // TURTLE_EGGS\n"
     "            updatePregnantTurtle(*entity, world);\n"
     "            continue;\n"
     "        }\n"
     "        if (!entity->hasSpawnTarget && entity->pregnantSearch <= 0.0f) {"),

    ("src/entities/core/Breeding.cpp",
     "            if (entity->mobType() == MobType::Frog) {\n"
     "                entity->pregnantTimer = PregnantSeconds;   // no baby: it will lay frogspawn",
     "            if (entity->mobType() == MobType::Frog\n"
     "                || entity->mobType() == MobType::Turtle) {   // TURTLE_EGGS\n"
     "                entity->pregnantTimer = PregnantSeconds;   // no baby: it will lay frogspawn / eggs"),

    # ---------------------------------------------------------------- Turtle
    (TURTLE_DIR + "Turtle.hpp",
     "    bool tryFeedSeagrass();\n",
     "    bool tryFeedSeagrass();\n"
     "    // TURTLE_EGGS: the beach where it was born / spawned. A mother lays her eggs there.\n"
     "    Vec3 homePosition() const { return homePos; }\n"),

    (TURTLE_DIR + "Turtle.hpp",
     "    Vec3 heading{0.0f, 0.0f, 1.0f};   // wanted direction (unit vector)\n",
     "    Vec3 homePos{0.0f, 0.0f, 0.0f};   // TURTLE_EGGS\n"
     "    Vec3 heading{0.0f, 0.0f, 1.0f};   // wanted direction (unit vector)\n"),

    (TURTLE_DIR + "Turtle.cpp",
     "    if (baby) startAsBaby(BabyGrowthSeconds, BabyScale);\n",
     "    homePos = feetPosition;   // TURTLE_EGGS\n"
     "    if (baby) startAsBaby(BabyGrowthSeconds, BabyScale);\n"),

    (TURTLE_DIR + "Turtle.cpp",
     "    const bool fleeing = panicTimer > 0.0f;\n    if (inWater) {",
     "    // TURTLE_EGGS: Breeding sets hasMate/matePosition: the partner (love) or the egg spot.\n"
     "    if (hasMate && panicTimer <= 0.0f) {\n"
     "        const float mateX = matePosition.x - position.x;\n"
     "        const float mateZ = matePosition.z - position.z;\n"
     "        const float mateDistance = std::sqrt(mateX * mateX + mateZ * mateZ);\n"
     "        if (mateDistance > 0.5f) {\n"
     "            const float mateY = inWater\n"
     "                ? std::clamp(matePosition.y - position.y, -1.0f, 1.0f) * 0.4f : 0.0f;\n"
     "            heading = Vec3{mateX, mateY, mateZ};\n"
     "            normalise(heading);\n"
     "            wantsToMove = true;\n"
     "            directionTimer = 1.0f;\n"
     "        } else {\n"
     "            wantsToMove = false;\n"
     "        }\n"
     "    }\n\n"
     "    const bool fleeing = panicTimer > 0.0f;\n    if (inWater) {"),

    # ---------------------------------------------------------------- main.cpp
    ("src/main.cpp",
     '#include "entities/mobs/passive/turtle/TurtleModel.hpp"\n',
     '#include "entities/mobs/passive/turtle/TurtleModel.hpp"\n'
     '#include "entities/mobs/passive/turtle/TurtleEggs.hpp"   // TURTLE_EGGS\n'),

    ("src/main.cpp",
     "    float turtleSpawnTimer = 12.0f;   // TURTLE\n",
     "    float turtleSpawnTimer = 12.0f;   // TURTLE\n"
     "    TurtleEggs::State turtleEggState;   // TURTLE_EGGS\n"),

    ("src/main.cpp",
     "        // TURTLE: turtles follow a player who holds seagrass.\n",
     "        // TURTLE_EGGS: eggs crack and hatch near the player; walkers may break them.\n"
     "        {\n"
     "            TurtleEggs::Hooks eggHooks;\n"
     "            eggHooks.playSound = [&](MobSound sound, Vec3 where) {\n"
     "                soundManager.playMobSound(sound, where, camera.position, camera.yaw);\n"
     "            };\n"
     "            eggHooks.spawnBaby = [&](Vec3 where) {\n"
     "                entityManager.spawn(std::make_unique<Turtle>(where, true));\n"
     "            };\n"
     "            TurtleEggs::update(turtleEggState, world, entityManager.entities(),\n"
     "                               player.position(), deltaTime, eggHooks);\n"
     "        }\n"
     "        // TURTLE: turtles follow a player who holds seagrass.\n"),
]

NEW_FILES = {
    TURTLE_DIR + "TurtleEggs.hpp": TURTLE_EGGS_HPP,
    TURTLE_DIR + "TurtleEggs.cpp": TURTLE_EGGS_CPP,
}

ASSETS = (
    "assets/textures/blocks/turtle_egg.png",
    "assets/textures/blocks/turtle_egg_slightly_cracked.png",
    "assets/textures/blocks/turtle_egg_very_cracked.png",
    "assets/audio/entities/turtle/egg/drop_egg1.ogg",
    "assets/audio/entities/turtle/egg/egg_crack1.ogg",
    "assets/audio/entities/turtle/egg/egg_break1.ogg",
    "assets/audio/entities/turtle/baby/egg_hatched1.ogg",
)


def read(path):
    with open(path, "r", encoding="utf-8", newline="") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        handle.write(text)


def main():
    if not os.path.isdir(os.path.join(ROOT, "src")):
        print("Run this script from the project root (the folder that contains src/).")
        return 1
    if not os.path.exists(os.path.join(ROOT, TURTLE_DIR + "Turtle.cpp")):
        print("Run apply_turtle.py first (Turtle.cpp not found).")
        return 1
    for asset in ASSETS:
        if not os.path.exists(os.path.join(ROOT, asset)):
            print("warning: missing asset " + asset)

    texts = {}
    errors = []
    chunk_path = "src/Chunk.hpp"
    if os.path.exists(os.path.join(ROOT, chunk_path)):
        patched, reason = patch_chunk_hpp(read(os.path.join(ROOT, chunk_path)))
        if patched is None:
            errors.append("src/Chunk.hpp: " + reason)
        else:
            texts[chunk_path] = patched
    else:
        errors.append("missing file: " + chunk_path)
    for patch in PATCHES:
        path, old, new = patch[0], patch[1], patch[2]
        marker = patch[3] if len(patch) > 3 else None
        full = os.path.join(ROOT, path)
        if path not in texts:
            if not os.path.exists(full):
                errors.append("missing file: " + path)
                continue
            texts[path] = read(full)
        text = texts[path]
        if new in text or (marker is not None and marker in text):
            continue   # already applied
        count = text.count(old)
        if count != 1:
            errors.append("%s: anchor found %d times (expected 1): %r" % (path, count, old[:70]))
            continue
        texts[path] = text.replace(old, new, 1)
    if errors:
        print("Nothing was changed. Problems:")
        for error in errors:
            print("  - " + error)
        return 1

    changed = []
    for path, text in texts.items():
        full = os.path.join(ROOT, path)
        if read(full) == text:
            continue
        backup = full + ".before_turtle_egg"
        if not os.path.exists(backup):
            shutil.copy2(full, backup)
        write(full, text)
        changed.append(path)
    for path, text in NEW_FILES.items():
        full = os.path.join(ROOT, path)
        if os.path.exists(full) and read(full) == text:
            continue
        os.makedirs(os.path.dirname(full), exist_ok=True)
        write(full, text)
        changed.append(path + " (new)")

    print("Turtle eggs applied. Files written:" if changed else "Already applied.")
    for path in changed:
        print("  " + path)
    if changed:
        print("Rebuild: if CMake does not glob sources, re-run cmake so TurtleEggs.cpp is compiled.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
