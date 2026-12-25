#!/usr/bin/env python3
"""apply_end_city_v4.py - stairs and slabs (half blocks) for the End, used by the End City.

New blocks: PurpurSlab, EndStoneBrickSlab (the lower half of a cell) and PurpurStairs*,
EndStoneBrickStairs* (E/W/S/N = the side they rise towards: +x, -x, +z, -z).
- EndChunk.hpp: the blocks, their boxes (partialBoxes) and helpers
- EndPlayer: collision against those boxes, and automatic step-up (at most 0.6 blocks)
  so slabs and stairs can be walked up without jumping. A whole block still needs a jump.
- EndGame.cpp: meshes for the new blocks, the player's collision queries, break times
- End City: the entrance ramp is a flight of stairs, every upper room has a ledge of
  slabs round its floor, the underside of the hanging rooms ends in slabs
- also: end rods a little thicker; cities only on islands that are 80% solid under the trunk
- new test: tests/EndStairsTests.cpp (end_stairs_tests)

Needs apply_end_city.py, v2 and v3 first.
Run from the project root:  python3 apply_end_city_v4.py
Backups: <file>.before_end_city_v4
"""

import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "end").is_dir() else HERE.parent
END = ROOT / "end"
TESTS = ROOT / "tests"
SUFFIX = ".before_end_city_v4"


def replace_once(text, old, new, label):
    count = text.count(old)
    if count != 1:
        raise SystemExit(f"[{label}] expected exactly 1 match, found {count}. Nothing was written.")
    return text.replace(old, new)


STAIRS_TESTS = r'''#include "EndChunk.hpp"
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
    player.setCellBoxQuery([&world](int x, int y, int z, end_dim::CellBox* boxes) {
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

}

int main() {
    // The blocks themselves.
    check(end_dim::isSlab(Block::PurpurSlab) && end_dim::isSlab(Block::EndStoneBrickSlab)
              && !end_dim::isSlab(Block::PurpurBlock),
          "slabs are recognised");
    check(end_dim::isStairs(Block::PurpurStairsN) && end_dim::isStairs(Block::EndStoneBrickStairsE)
              && !end_dim::isStairs(Block::PurpurSlab),
          "stairs are recognised");
    check(end_dim::isPartialBlock(Block::PurpurStairsS) && !end_dim::isPartialBlock(Block::EndStone),
          "stairs and slabs are partial blocks");
    check(end_dim::isSolidBlock(Block::PurpurSlab) && end_dim::isTargetable(Block::PurpurStairsW),
          "they can be aimed at and mined");
    check(!end_dim::hidesFaces(Block::PurpurSlab) && !end_dim::hidesFaces(Block::EndStoneBrickStairsS),
          "they do not hide the faces next to them");
    for (int facing = 0; facing < 4; ++facing) {
        check(end_dim::stairsFacing(end_dim::stairsOf(false, facing)) == facing
                  && end_dim::stairsFacing(end_dim::stairsOf(true, facing)) == facing
                  && !end_dim::isBrickStairs(end_dim::stairsOf(false, facing))
                  && end_dim::isBrickStairs(end_dim::stairsOf(true, facing)),
              "the facing and the material survive a round trip");
    }
    check(end_dim::stairFacingOf(1, 0) == 0 && end_dim::stairFacingOf(-1, 0) == 1
              && end_dim::stairFacingOf(0, 1) == 2 && end_dim::stairFacingOf(0, -1) == 3,
          "direction to facing");
    check(end_dim::textureForBlock(Block::PurpurStairsE) == end_dim::TextureTile::PurpurBlock
              && end_dim::textureForBlock(Block::PurpurSlab) == end_dim::TextureTile::PurpurBlock
              && end_dim::textureForBlock(Block::EndStoneBrickStairsN) == end_dim::TextureTile::EndStoneBricks
              && end_dim::textureForBlock(Block::EndStoneBrickSlab) == end_dim::TextureTile::EndStoneBricks,
          "stairs and slabs use the texture of their material");

    end_dim::CellBox boxes[2];
    check(end_dim::partialBoxes(Block::EndStone, boxes) == 0, "a whole block has no partial boxes");
    check(end_dim::partialBoxes(Block::PurpurSlab, boxes) == 1 && boxes[0].y1 == 0.5f && boxes[0].y0 == 0.0f,
          "a slab is the lower half of the cell");
    check(end_dim::partialBoxes(Block::PurpurStairsE, boxes) == 2 && boxes[1].x0 == 0.5f && boxes[1].x1 == 1.0f
              && boxes[1].y0 == 0.5f && boxes[1].y1 == 1.0f,
          "stairs rising towards +x have their step on the +x side");
    check(end_dim::partialBoxes(Block::EndStoneBrickStairsN, boxes) == 2 && boxes[1].z0 == 0.0f && boxes[1].z1 == 0.5f,
          "stairs rising towards -z have their step on the -z side");

    // Walking up a flight of four stairs without jumping.
    {
        TestWorld world;
        for (int k = 0; k < 4; ++k) {
            if (k > 0) world.strip(5 + k, 1, k, Block::EndStone);
            world.strip(5 + k, 1 + k, 1 + k, Block::PurpurStairsE);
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
        world.strip(5, 1, 1, Block::PurpurStairsW);   // rises towards -x: the player arrives at the tall side
        const Walk result = walk(world, 3.0f);
        check(result.x < 5.0f && std::abs(result.y - 1.0f) < 0.1f, "stairs met from the high side stop the player");
    }
    // The empty half of a slab is walkable: a slab on top of a block, walked under at head height.
    {
        TestWorld world;
        world.strip(5, 3, 3, Block::PurpurSlab);   // a slab at y 3..3.5: head is at 2.8 when standing
        const Walk result = walk(world, 2.5f);
        check(result.x > 9.0f, "a slab above head height is no obstacle");
    }

    if (failures == 0) std::cout << "End stairs tests passed\n";
    return failures == 0 ? 0 : 1;
}
'''

BLOCK_HELPERS = r'''// Slabs (the lower half of a cell) and stairs (a slab with a half-height step on one side).
// There are four stairs blocks per material, named by the side they rise towards:
// E = +x, W = -x, S = +z, N = -z.
inline bool isSlab(Block block) {
    return block == Block::PurpurSlab || block == Block::EndStoneBrickSlab;
}
inline bool isStairs(Block block) {
    return block >= Block::PurpurStairsE && block <= Block::EndStoneBrickStairsN;
}
inline bool isPartialBlock(Block block) { return isSlab(block) || isStairs(block); }
inline bool isBrickStairs(Block block) { return isStairs(block) && block >= Block::EndStoneBrickStairsE; }
// 0 = rises towards +x, 1 = -x, 2 = +z, 3 = -z.
inline int stairsFacing(Block block) {
    return (static_cast<int>(block) - static_cast<int>(Block::PurpurStairsE)) % 4;
}
inline Block stairsOf(bool brick, int facing) {
    return static_cast<Block>(static_cast<int>(brick ? Block::EndStoneBrickStairsE : Block::PurpurStairsE)
                              + (facing & 3));
}
// The facing of stairs that rise towards the direction (dx, dz).
inline int stairFacingOf(int dx, int dz) {
    if (dx > 0) return 0;
    if (dx < 0) return 1;
    return dz > 0 ? 2 : 3;
}

// A box inside a cell, in cell units (0..1).
struct CellBox {
    float x0;
    float y0;
    float z0;
    float x1;
    float y1;
    float z1;
};
// The collision boxes of a slab or of stairs (two: the lower half, and the step on top of it).
// Returns how many were written (0 for any other block).
inline int partialBoxes(Block block, CellBox* out) {
    if (isSlab(block)) {
        out[0] = {0.0f, 0.0f, 0.0f, 1.0f, 0.5f, 1.0f};
        return 1;
    }
    if (!isStairs(block)) return 0;
    out[0] = {0.0f, 0.0f, 0.0f, 1.0f, 0.5f, 1.0f};
    switch (stairsFacing(block)) {
    case 0: out[1] = {0.5f, 0.5f, 0.0f, 1.0f, 1.0f, 1.0f}; break;
    case 1: out[1] = {0.0f, 0.5f, 0.0f, 0.5f, 1.0f, 1.0f}; break;
    case 2: out[1] = {0.0f, 0.5f, 0.5f, 1.0f, 1.0f, 1.0f}; break;
    default: out[1] = {0.0f, 0.5f, 0.0f, 1.0f, 1.0f, 0.5f}; break;
    }
    return 2;
}

'''

APPEND_PARTIAL = r'''// One box inside a cell (low/high in 0..1), textured by position like a whole block.
// hidden[face]: the neighbour on that side covers the face (only used on the border of the cell).
void appendBlockBox(std::vector<Vertex>& out, float fx, float fy, float fz, const float low[3],
                    const float high[3], int tileIndex, unsigned faceMask, const bool hidden[6]) {
    const int column = tileIndex % ed::TextureAtlasColumns;
    const int row = tileIndex / ed::TextureAtlasColumns;
    for (int face = 0; face < 6; ++face) {
        if ((faceMask & (1U << static_cast<unsigned>(face))) == 0U) continue;
        const bool onBorder = (face == 0 && low[0] <= 0.0f) || (face == 1 && high[0] >= 1.0f)
            || (face == 2 && high[1] >= 1.0f) || (face == 3 && low[1] <= 0.0f)
            || (face == 4 && low[2] <= 0.0f) || (face == 5 && high[2] >= 1.0f);
        if (onBorder && hidden[face]) continue;
        // The cell axes that carry the tile's u and v on this face (same orientation as whole blocks).
        int axisU = 0;
        int axisV = 0;
        for (int axis = 0; axis < 3; ++axis) {
            if (FaceCorners[face][0][axis] != FaceCorners[face][1][axis]) axisU = axis;
            if (FaceCorners[face][0][axis] != FaceCorners[face][3][axis]) axisV = axis;
        }
        const bool uForward = FaceCorners[face][1][axisU] > FaceCorners[face][0][axisU];
        const bool vFromLow = FaceCorners[face][0][axisV] < 0.5f;
        const float light = FaceBrightness[face];
        for (int vertexIndex : VertexOrder) {
            float q[3];
            for (int axis = 0; axis < 3; ++axis) {
                q[axis] = low[axis] + FaceCorners[face][vertexIndex][axis] * (high[axis] - low[axis]);
            }
            const float across = uForward ? q[axisU] : 1.0f - q[axisU];
            const float down = vFromLow ? 1.0f - q[axisV] : q[axisV];
            const float u = (static_cast<float>(column) * CellSize + 2.0f + 15.0f * across)
                / (ed::TextureAtlasColumns * CellSize);
            const float v = (static_cast<float>(row) * CellSize + 2.0f + 15.0f * down)
                / (ed::TextureAtlasRows * CellSize);
            out.push_back({fx + q[0], fy + q[1], fz + q[2], u, v, light, light, light});
        }
    }
}

// A slab is one box. Stairs are three non-overlapping parts: the lower half without its top,
// the tread (just the top face of the part not covered by the step) and the step itself.
void appendPartial(std::vector<Vertex>& out, const ChunkMap& chunks, ed::Block block, int x, int y,
                   int z) {
    const int tileIndex = static_cast<int>(ed::textureForBlock(block));
    bool hidden[6];
    for (int face = 0; face < 6; ++face) {
        hidden[face] = ed::hidesFaces(blockAt(chunks, x + FaceDirections[face][0],
                                              y + FaceDirections[face][1], z + FaceDirections[face][2]));
    }
    const float fx = static_cast<float>(x);
    const float fy = static_cast<float>(y);
    const float fz = static_cast<float>(z);
    const float lowerLow[3] = {0.0f, 0.0f, 0.0f};
    const float lowerHigh[3] = {1.0f, 0.5f, 1.0f};
    if (ed::isSlab(block)) {
        appendBlockBox(out, fx, fy, fz, lowerLow, lowerHigh, tileIndex, 0x3FU, hidden);
        return;
    }
    appendBlockBox(out, fx, fy, fz, lowerLow, lowerHigh, tileIndex, 0x3BU, hidden);   // no top face
    float stepLow[3];
    float stepHigh[3];
    float treadLow[3];
    float treadHigh[3];
    switch (ed::stairsFacing(block)) {
    case 0:
        stepLow[0] = 0.5f; stepLow[1] = 0.5f; stepLow[2] = 0.0f; stepHigh[0] = 1.0f; stepHigh[1] = 1.0f; stepHigh[2] = 1.0f;
        treadLow[0] = 0.0f; treadLow[1] = 0.5f; treadLow[2] = 0.0f; treadHigh[0] = 0.5f; treadHigh[1] = 0.5f; treadHigh[2] = 1.0f;
        break;
    case 1:
        stepLow[0] = 0.0f; stepLow[1] = 0.5f; stepLow[2] = 0.0f; stepHigh[0] = 0.5f; stepHigh[1] = 1.0f; stepHigh[2] = 1.0f;
        treadLow[0] = 0.5f; treadLow[1] = 0.5f; treadLow[2] = 0.0f; treadHigh[0] = 1.0f; treadHigh[1] = 0.5f; treadHigh[2] = 1.0f;
        break;
    case 2:
        stepLow[0] = 0.0f; stepLow[1] = 0.5f; stepLow[2] = 0.5f; stepHigh[0] = 1.0f; stepHigh[1] = 1.0f; stepHigh[2] = 1.0f;
        treadLow[0] = 0.0f; treadLow[1] = 0.5f; treadLow[2] = 0.0f; treadHigh[0] = 1.0f; treadHigh[1] = 0.5f; treadHigh[2] = 0.5f;
        break;
    default:
        stepLow[0] = 0.0f; stepLow[1] = 0.5f; stepLow[2] = 0.0f; stepHigh[0] = 1.0f; stepHigh[1] = 1.0f; stepHigh[2] = 0.5f;
        treadLow[0] = 0.0f; treadLow[1] = 0.5f; treadLow[2] = 0.5f; treadHigh[0] = 1.0f; treadHigh[1] = 0.5f; treadHigh[2] = 1.0f;
        break;
    }
    appendBlockBox(out, fx, fy, fz, stepLow, stepHigh, tileIndex, 0x37U, hidden);     // no bottom face
    appendBlockBox(out, fx, fy, fz, treadLow, treadHigh, tileIndex, 0x04U, hidden);   // top face only
}

'''

PLAYER_QUERIES = r'''        // The player walks through the empty half of slabs and stairs: they are not whole blocks
        // for him. Their boxes are tested separately (and he steps up onto them).
        const auto playerSolidAt = [&](int x, int y, int z) {
            if (!solidAt(x, y, z)) return false;
            return !ed::isPartialBlock(blockAt(chunks, x, y, z));
        };
        player.setCellBoxQuery([&](int x, int y, int z, ed::CellBox* boxes) {
            return ed::partialBoxes(blockAt(chunks, x, y, z), boxes);
        });
'''

OVERLAPS_BOX = r'''constexpr float MaximumStepUp = 0.6f;

// Does the player's box (feet position) overlap a box inside the cell (cellX, cellY, cellZ)?
bool overlapsBox(Vec3 feet, int cellX, int cellY, int cellZ, const CellBox& box) {
    const float halfWidth = Player::Width * 0.5f;
    const float x = static_cast<float>(cellX);
    const float y = static_cast<float>(cellY);
    const float z = static_cast<float>(cellZ);
    return feet.x - halfWidth + CollisionEpsilon < x + box.x1
        && feet.x + halfWidth - CollisionEpsilon > x + box.x0
        && feet.y + CollisionEpsilon < y + box.y1
        && feet.y + Player::Height - CollisionEpsilon > y + box.y0
        && feet.z - halfWidth + CollisionEpsilon < z + box.z1
        && feet.z + halfWidth - CollisionEpsilon > z + box.z0;
}

'''

TRY_STEP_UP = r'''// Walking into a step of at most MaximumStepUp (a slab, one stair): raise the player onto it.
bool Player::tryStepUp(Vec3& candidate, const SolidBlockQuery& isSolid) const {
    for (int k = 1; k <= 12; ++k) {
        Vec3 raised = candidate;
        raised.y += 0.05f * static_cast<float>(k);
        if (!collidesAt(raised, isSolid)) {
            candidate = raised;
            return true;
        }
    }
    return false;
}

'''

LEDGE = r'''// A ring of slabs round the floor of a room, half a block lower than the floor itself,
// except where a door (and its bridge) is.
void ledge(Builder& b, const EndCityTower& t, int level, int radius, int floorY) {
    const int ring = radius + 1;
    for (int dz = -ring; dz <= ring; ++dz) {
        for (int dx = -ring; dx <= ring; ++dx) {
            if (sideOf(dx, dz) != ring) continue;
            bool atDoor = false;
            for (const EndCityDoor& door : t.doors) {
                if (door.level != level) continue;
                if (door.dx != 0 && dx == door.dx * ring && std::abs(dz) <= 2) atDoor = true;
                if (door.dz != 0 && dz == door.dz * ring && std::abs(dx) <= 2) atDoor = true;
            }
            if (!atDoor) b.put(t.x + dx, floorY, t.z + dz, Block::PurpurSlab);
        }
    }
}

'''


def patch_chunk(text):
    text = replace_once(
        text,
        "    EndRod             // End City lamps (a thin stick)\n};",
        "    EndRod,            // End City lamps (a thin stick)\n"
        "    PurpurSlab,        // half blocks\n"
        "    EndStoneBrickSlab,\n"
        "    PurpurStairsE,     // stairs, named by the side they rise towards (+x, -x, +z, -z)\n"
        "    PurpurStairsW,\n"
        "    PurpurStairsS,\n"
        "    PurpurStairsN,\n"
        "    EndStoneBrickStairsE,\n"
        "    EndStoneBrickStairsW,\n"
        "    EndStoneBrickStairsS,\n"
        "    EndStoneBrickStairsN\n};",
        "EndChunk.hpp enum")
    text = replace_once(
        text, "inline bool isLiquid(Block) { return false; }\n",
        BLOCK_HELPERS + "inline bool isLiquid(Block) { return false; }\n", "EndChunk.hpp helpers")
    return replace_once(
        text,
        "        && block != Block::MagentaGlass && block != Block::EndRod;\n}",
        "        && block != Block::MagentaGlass && block != Block::EndRod && !isPartialBlock(block);\n}",
        "EndChunk.hpp hidesFaces")


def patch_atlas_hpp(text):
    return replace_once(
        text,
        "    case Block::EndRod: return TextureTile::EndRod;\n",
        "    case Block::EndRod: return TextureTile::EndRod;\n"
        "    case Block::PurpurSlab:\n"
        "    case Block::PurpurStairsE:\n"
        "    case Block::PurpurStairsW:\n"
        "    case Block::PurpurStairsS:\n"
        "    case Block::PurpurStairsN: return TextureTile::PurpurBlock;\n"
        "    case Block::EndStoneBrickSlab:\n"
        "    case Block::EndStoneBrickStairsE:\n"
        "    case Block::EndStoneBrickStairsW:\n"
        "    case Block::EndStoneBrickStairsS:\n"
        "    case Block::EndStoneBrickStairsN: return TextureTile::EndStoneBricks;\n",
        "EndTextureAtlas switch")


def patch_player_hpp(text):
    text = replace_once(
        text, "#include <functional>\n",
        '#include "EndChunk.hpp"\n\n#include <functional>\n#include <utility>\n', "EndPlayer.hpp includes")
    text = replace_once(
        text,
        "    using SolidBlockQuery = std::function<bool(int, int, int)>;\n",
        "    using SolidBlockQuery = std::function<bool(int, int, int)>;\n"
        "    // For slabs and stairs: fills up to two boxes (inside the cell) and returns how many.\n"
        "    using CellBoxQuery = std::function<int(int, int, int, CellBox*)>;\n",
        "EndPlayer.hpp query type")
    text = replace_once(
        text,
        "    // Used to bring the player back after falling into the void.\n",
        "    // Optional: the partial blocks (slabs, stairs) the player collides with and steps up onto.\n"
        "    void setCellBoxQuery(CellBoxQuery query) { cellBoxes = std::move(query); }\n"
        "    // Used to bring the player back after falling into the void.\n",
        "EndPlayer.hpp setter")
    text = replace_once(
        text, "    bool isGrounded{false};\n",
        "    bool isGrounded{false};\n    CellBoxQuery cellBoxes;\n", "EndPlayer.hpp member")
    return replace_once(
        text,
        "    bool moveAxis(int axis, float distance, const SolidBlockQuery& isSolid);\n",
        "    bool moveAxis(int axis, float distance, const SolidBlockQuery& isSolid);\n"
        "    bool tryStepUp(Vec3& candidate, const SolidBlockQuery& isSolid) const;\n",
        "EndPlayer.hpp stepUp")


def patch_player_cpp(text):
    text = replace_once(
        text, "constexpr float MaximumStep = 0.1f;\n\n}\n",
        "constexpr float MaximumStep = 0.1f;\n" + OVERLAPS_BOX + "}\n", "EndPlayer.cpp constants")
    text = replace_once(
        text,
        "                if (isSolid(x, y, z)) return true;\n",
        "                if (isSolid(x, y, z)) return true;\n"
        "                if (!cellBoxes) continue;\n"
        "                CellBox boxes[2];\n"
        "                const int count = cellBoxes(x, y, z, boxes);\n"
        "                for (int i = 0; i < count; ++i) {\n"
        "                    if (overlapsBox(feet, x, y, z, boxes[i])) return true;\n"
        "                }\n",
        "EndPlayer.cpp collidesAt")
    text = replace_once(
        text,
        "bool Player::moveAxis(int axis, float distance, const SolidBlockQuery& isSolid) {\n",
        TRY_STEP_UP + "bool Player::moveAxis(int axis, float distance, const SolidBlockQuery& isSolid) {\n",
        "EndPlayer.cpp tryStepUp")
    return replace_once(
        text,
        "        if (collidesAt(candidate, isSolid)) {\n            collided = true;\n            break;\n        }\n",
        "        if (collidesAt(candidate, isSolid)) {\n"
        "            // Into a step of at most half a block: climb it, no jump needed.\n"
        "            if (axis != 1 && isGrounded && tryStepUp(candidate, isSolid)) {\n"
        "                feetPosition = candidate;\n"
        "                continue;\n"
        "            }\n"
        "            collided = true;\n"
        "            break;\n"
        "        }\n",
        "EndPlayer.cpp moveAxis")


def patch_game(text):
    text = replace_once(
        text,
        "    case ed::Block::EndRod: return 0.2f;\n",
        "    case ed::Block::EndRod: return 0.2f;\n"
        "    case ed::Block::PurpurSlab:\n"
        "    case ed::Block::EndStoneBrickSlab:\n"
        "    case ed::Block::PurpurStairsE:\n"
        "    case ed::Block::PurpurStairsW:\n"
        "    case ed::Block::PurpurStairsS:\n"
        "    case ed::Block::PurpurStairsN:\n"
        "    case ed::Block::EndStoneBrickStairsE:\n"
        "    case ed::Block::EndStoneBrickStairsW:\n"
        "    case ed::Block::EndStoneBrickStairsS:\n"
        "    case ed::Block::EndStoneBrickStairsN: return 1.5f;\n",
        "EndGame breakDuration")
    text = replace_once(
        text,
        "std::vector<Vertex> buildChunkVertices(const ChunkMap& chunks, int chunkX, int chunkZ) {\n",
        APPEND_PARTIAL
        + "std::vector<Vertex> buildChunkVertices(const ChunkMap& chunks, int chunkX, int chunkZ) {\n",
        "EndGame appendPartial")
    text = replace_once(
        text,
        "                    appendEndRod(vertices, originX + x, y, originZ + z,\n"
        "                                 static_cast<int>(ed::textureForBlock(block)));\n"
        "                    continue;\n"
        "                }\n",
        "                    appendEndRod(vertices, originX + x, y, originZ + z,\n"
        "                                 static_cast<int>(ed::textureForBlock(block)));\n"
        "                    continue;\n"
        "                }\n"
        "                if (ed::isPartialBlock(block)) {\n"
        "                    appendPartial(vertices, chunks, block, originX + x, y, originZ + z);\n"
        "                    continue;\n"
        "                }\n",
        "EndGame partial in mesher")
    text = replace_once(
        text,
        "            return ed::isSolidBlock(blockAt(chunks, x, y, z));\n        };\n",
        "            return ed::isSolidBlock(blockAt(chunks, x, y, z));\n        };\n" + PLAYER_QUERIES,
        "EndGame player queries")
    text = replace_once(
        text,
        "            player.update(input, deltaTime, application.yaw, solidAt, false);\n",
        "            player.update(input, deltaTime, application.yaw, playerSolidAt, false);\n",
        "EndGame player update")
    # Thicker end rods (4 pixels instead of 2).
    return replace_once(
        text,
        "    appendCuboid(out, fx + 0.4375f, fy + 0.0625f, fz + 0.4375f, fx + 0.5625f, fy + 1.0f, fz + 0.5625f,\n",
        "    appendCuboid(out, fx + 0.375f, fy + 0.0625f, fz + 0.375f, fx + 0.625f, fy + 1.0f, fz + 0.625f,\n",
        "EndGame thicker rods")


def patch_cmake(text):
    return replace_once(
        text,
        "add_test(NAME end_city_tests COMMAND end_city_tests)\n",
        "add_test(NAME end_city_tests COMMAND end_city_tests)\n\n"
        'add_executable(end_stairs_tests "${CMAKE_CURRENT_SOURCE_DIR}/../tests/EndStairsTests.cpp")\n'
        "target_link_libraries(end_stairs_tests PRIVATE end_world)\n"
        "target_compile_options(end_stairs_tests PRIVATE -Wall -Wextra -Wpedantic)\n"
        "add_test(NAME end_stairs_tests COMMAND end_stairs_tests)\n",
        "CMake stairs tests")


def patch_city(text):
    text = replace_once(
        text,
        "    const int r = *std::max_element(t.radius.begin(), t.radius.end()) + pad;\n",
        "    const int r = *std::max_element(t.radius.begin(), t.radius.end()) + pad + 1;   // +1: the ledges\n",
        "EndCity towerBox")
    text = replace_once(
        text,
        "if (!centreSolid || solid < 40 || highest - lowest > 8) continue;",
        "if (!centreSolid || solid < 65 || highest - lowest > 8) continue;",
        "EndCity site")
    text = replace_once(
        text,
        "// The underside of a room that sits on something narrower: two stepped layers.\n",
        "// The underside of a room that sits on something narrower: stepped layers, the last in slabs.\n",
        "EndCity taper comment")
    text = replace_once(
        text, "    for (int step = 1; step <= 2; ++step) {\n",
        "    for (int step = 1; step <= 3; ++step) {\n", "EndCity taper steps")
    text = replace_once(
        text,
        "                b.put(t.x + dx, floorY - step, t.z + dz, Block::PurpurBlock);\n",
        "                b.put(t.x + dx, floorY - step, t.z + dz,\n"
        "                      step == 3 ? Block::PurpurSlab : Block::PurpurBlock);\n",
        "EndCity taper slabs")
    text = replace_once(
        text, "void buildTower(Builder& b, const EndCityTower& t) {\n",
        LEDGE + "void buildTower(Builder& b, const EndCityTower& t) {\n", "EndCity ledge function")
    text = replace_once(
        text,
        "        if (i == 0 && !t.trunk) taper(b, t, floorY, radius, 0);\n",
        "        if (i == 0 && !t.trunk) taper(b, t, floorY, radius, 0);\n"
        "        if (radius >= BranchRadius && (i >= 1 || !t.trunk)) ledge(b, t, i, radius, floorY);\n",
        "EndCity ledge call")
    return replace_once(
        text,
        "                    for (int y = ground + 1; y <= t.y0 - k; ++y) b.put(wx, y, wz, Block::EndStoneBricks);\n",
        "                    // Stairs rising towards the door, on bricks down to the ground.\n"
        "                    const int stairY = t.y0 - (k - 1);\n"
        "                    if (ground >= stairY) continue;\n"
        "                    for (int y = ground + 1; y < stairY; ++y) b.put(wx, y, wz, Block::EndStoneBricks);\n"
        "                    b.put(wx, stairY, wz, stairsOf(true, stairFacingOf(-door.dx, -door.dz)));\n",
        "EndCity ramp")


def patch_city_tests(text):
    return replace_once(
        text,
        '            check(at(t.x + r0, t.y0 + 4, t.z + r0 - 2) == Block::MagentaGlass, "stained glass windows");\n',
        '            check(at(t.x + r0, t.y0 + 4, t.z + r0 - 2) == Block::MagentaGlass, "stained glass windows");\n'
        "            for (std::size_t level = 1; level < t.radius.size(); ++level) {\n"
        "                const int r = t.radius[level];\n"
        "                if (r < 3) continue;\n"
        '                check(at(t.x + r + 1, t.y0 + 8 * static_cast<int>(level), t.z + r) == Block::PurpurSlab,\n'
        '                      "a ledge of slabs round every upper room");\n'
        "            }\n"
        "            if (t.trunk) {\n"
        "                for (const auto& door : t.doors) {\n"
        "                    if (door.level != 0) continue;\n"
        "                    const Block ramp = at(t.x + door.dx * (r0 + 1), t.y0, t.z + door.dz * (r0 + 1));\n"
        "                    check(ramp == end_dim::stairsOf(true, end_dim::stairFacingOf(-door.dx, -door.dz))\n"
        "                              || ramp == Block::EndStone,\n"
        '                          "stairs lead up to the entrance");\n'
        "                }\n"
        "            }\n",
        "tests ledge and ramp")


def main():
    needed = (END / "EndCity.hpp", END / "EndChunk.hpp", END / "EndPlayer.hpp", END / "EndPlayer.cpp")
    for path in needed:
        if not path.is_file():
            raise SystemExit(f"Missing {path.relative_to(ROOT)}")
    if "MagentaGlass" not in (END / "EndChunk.hpp").read_text(encoding="utf-8"):
        raise SystemExit("Run apply_end_city.py, apply_end_city_v2.py and apply_end_city_v3.py first.")
    if "PurpurSlab" in (END / "EndChunk.hpp").read_text(encoding="utf-8"):
        print("End City v4 is already applied. Nothing to do.")
        return

    patches = [
        (END / "EndChunk.hpp", patch_chunk),
        (END / "EndTextureAtlas.hpp", patch_atlas_hpp),
        (END / "EndPlayer.hpp", patch_player_hpp),
        (END / "EndPlayer.cpp", patch_player_cpp),
        (END / "EndGame.cpp", patch_game),
        (END / "CMakeLists.txt", patch_cmake),
        (END / "EndCity.cpp", patch_city),
        (TESTS / "EndCityTests.cpp", patch_city_tests),
    ]
    # Compute everything first: if any patch fails, nothing is written.
    results = [(path, function(path.read_text(encoding="utf-8"))) for path, function in patches]
    for path, _ in results:
        backup = path.with_name(path.name + SUFFIX)
        if not backup.exists():
            shutil.copy2(path, backup)
    for path, content in results:
        path.write_text(content, encoding="utf-8")
        print(f"patched {path.relative_to(ROOT)}")
    (TESTS / "EndStairsTests.cpp").write_text(STAIRS_TESTS, encoding="utf-8")
    print("wrote   tests/EndStairsTests.cpp")

    print("\nDone. Build and test:")
    print("  cmake -S . -B build_asan && cmake --build build_asan --target end_stairs_tests end_city_tests end_world_tests mini_end")
    print("  ctest --test-dir build_asan -R end_")
    print("Then: END_GATEWAYS=1 ./build_asan/end/mini_end, press F, fly ~1100+ blocks out.")


if __name__ == "__main__":
    sys.exit(main())
