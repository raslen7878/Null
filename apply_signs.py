#!/usr/bin/env python3
"""WOOD_SIGNS (stage 1): signs for every wood type (13 woods): standing, wall, crafting, drops.

Run from the project root (the folder that contains src/), after apply_wood_fences.py:
    python3 apply_signs.py [root]

* Standing sign: 16 block ids per wood (a turn of 22.5 degrees each); the front looks at the player
  who placed it. Wall sign: 4 ids per wood. The item is the standing sign with turn 0.
* Placing: on top of a block it stands, on the side of a block it hangs on the wall. It needs a
  solid block under it / behind it; when that block is broken the sign drops as an item.
* No collision (you walk through it); the selection frame follows the board.
* Drawn with the planks texture of its wood (a post and a board, turned by the rotation).
* Recipe: 6 planks + 1 stick -> 3 signs.
* The text (4 lines) comes in the next stage; for now the board is blank.
* New block ids are appended at the end, so saved worlds keep working.
* Nothing is written unless every anchor is found. Backups: <file>.before_signs
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "WOOD_SIGNS"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
root = Path(args[0]) if args else Path(".")
src = root / "src"

SNAKE = ["oak", "spruce", "birch", "jungle", "acacia", "dark_oak", "mangrove", "cherry",
         "pale_oak", "bamboo", "crimson", "warped", "poplar"]
PASCAL = ["Oak", "Spruce", "Birch", "Jungle", "Acacia", "DarkOak", "Mangrove", "Cherry",
          "PaleOak", "Bamboo", "Crimson", "Warped", "Poplar"]
ICON_FILES = [f"{s}_fence" for s in SNAKE] + [f"{s}_fence_gate" for s in SNAKE]
UI_TILES = [f"{p}Fence" for p in PASCAL] + [f"{p}FenceGate" for p in PASCAL]

# ------------------------------------------------------------------ plumbing
files = {}
new_files = {}
failures = []


def get(name):
    if name in files:
        return files[name]
    path = src / name
    if not path.exists():
        sys.exit(f"missing {path}")
    text = path.read_text(encoding="utf-8")
    if MARK in text:
        sys.exit(f"{name}: already patched ({MARK})")
    files[name] = text
    return text


def put(name, text):
    files[name] = text


def fail(name, label, detail):
    failures.append(f"[{name}] {label}: {detail}")


def rep(name, old, new, label=None):
    text = get(name)
    n = text.count(old)
    if n != 1:
        fail(name, label or repr(old[:60]), f"anchor found {n} times (expected 1)")
        return
    put(name, text.replace(old, new))


def rep_first(name, options, label):
    """Tries several (old, new) anchors in order; the first one that is found once is used."""
    text = get(name)
    for old, new in options:
        if text.count(old) == 1:
            put(name, text.replace(old, new))
            return
    fail(name, label, "none of the %d known forms of this code was found exactly once" % len(options))


def rep_regex(name, pattern, replacement, label):
    text = get(name)
    found = re.findall(pattern, text)
    if len(found) != 1:
        fail(name, label, f"pattern found {len(found)} times (expected 1)")
        return
    put(name, re.sub(pattern, replacement, text))


def rep_regex_n(name, pattern, replacement, expected, label):
    text = get(name)
    found = re.findall(pattern, text)
    if len(found) != expected:
        fail(name, label, f"pattern found {len(found)} times (expected {expected})")
        return
    put(name, re.sub(pattern, replacement, text))


def rep_between(name, start, end, new, label):
    """Replaces the text from `start` up to (not including) `end`."""
    text = get(name)
    a = text.find(start)
    b = text.find(end, a + 1) if a >= 0 else -1
    if text.count(start) != 1 or b < 0:
        fail(name, label, f"start found {text.count(start)} times / end {'found' if b >= 0 else 'missing'}")
        return
    put(name, text[:a] + new + text[b:])


def enum_span(text, header):
    m = re.search(header, text)
    if not m:
        return None
    end = text.find("\n};", m.end())
    return (m.end(), end) if end >= 0 else None


def append_enumerators(name, header, items, label):
    text = get(name)
    span = enum_span(text, header)
    if span is None:
        fail(name, label, "enum not found")
        return
    body = text[:span[1]].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n" + items + text[span[1]:])


def count_enumerators(text, header):
    span = enum_span(text, header)
    if span is None:
        return 0
    body = re.sub(r"//[^\n]*", "", text[span[0]:span[1]])
    return len([x for x in body.split(",") if x.strip()])


def append_table(name, header, entries, label):
    text = get(name)
    m = re.search(header, text)
    end = text.find("\n}};", m.end()) if m else -1
    if end < 0:
        fail(name, label, "table not found")
        return
    body = text[:end].rstrip()
    comma = "" if body.endswith(",") else ","
    put(name, body + comma + "\n    // WOOD_FENCES\n" + entries + text[end:])


def join_lines(items, per=4, indent="    "):
    return ",\n".join(indent + ", ".join(items[i:i + per]) for i in range(0, len(items), per))




WOODS = [
    ("Oak", "Oak", "WoodenPlanks", True),
    ("Spruce", "Spruce", "SprucePlanks", False),
    ("Birch", "Birch", "BirchPlanks", False),
    ("Jungle", "Jungle", "JunglePlanks", False),
    ("Acacia", "Acacia", "AcaciaPlanks", False),
    ("DarkOak", "Dark Oak", "DarkOakPlanks", False),
    ("Mangrove", "Mangrove", "MangrovePlanks", False),
    ("Cherry", "Cherry", "CherryPlanks", False),
    ("PaleOak", "Pale Oak", "PaleOakPlanks", False),
    ("Bamboo", "Bamboo", "BambooPlanks", False),
    ("Crimson", "Crimson", "CrimsonPlanks", False),
    ("Warped", "Warped", "WarpedPlanks", False),
    ("Poplar", "Poplar", "PoplarPlanks", False),
]
PLANKS_PATTERN = {
    "Oak": "OakPlanks", "Spruce": "SprucePlanksItem", "Birch": "BirchPlanksItem",
    "Jungle": "JunglePlanksItem", "Acacia": "AcaciaPlanksItem", "DarkOak": "DarkOakPlanksItem",
    "Mangrove": "MangrovePlanksItem", "Cherry": "CherryPlanksItem", "PaleOak": "PaleOakPlanksItem",
    "Bamboo": "BambooPlanksItem", "Crimson": "CrimsonPlanksItem", "Warped": "WarpedPlanksItem",
    "Poplar": "PoplarPlanksItem",
}
STANDING = [f"{p}Sign{n}" for p, _, _, _ in WOODS for n in range(16)]
WALL = [f"{p}WallSign{d}" for p, _, _, _ in WOODS for d in ("South", "East", "North", "West")]
LAST_BLOCK = WALL[-1]

for needed in ("FenceShape.hpp", "BlockShapes.hpp"):
    if not (src / needed).exists():
        sys.exit(f"src/{needed} is missing - run apply_wood_fences.py first")
if (src / "SignShape.hpp").exists():
    sys.exit("src/SignShape.hpp already exists - WOOD_SIGNS looks applied")

# ============================================================ new file: SignShape.hpp
new_files["SignShape.hpp"] = r'''#pragma once
// WOOD_SIGNS: the boxes of the signs, in block units 0..1 inside the cell.
// A sign is described looking towards +z (south). `steps` turns it by 22.5 degrees each (0..15):
// 0 looks +z (south), 4 looks +x (east), 8 looks -z (north), 12 looks -x (west).
#include "DoorShape.hpp"

#include <cmath>

inline constexpr int SignRotations = 16;

inline void signSinCos(int steps, float& sine, float& cosine) {
    const float angle = static_cast<float>(steps & 15) * (3.14159265358979f / 8.0f);
    sine = std::sin(angle);
    cosine = std::cos(angle);
    // the quarter turns must be exact, or the faces of the sign leave a hairline gap
    if (std::fabs(sine) < 1e-6f) sine = 0.0f;
    if (std::fabs(cosine) < 1e-6f) cosine = 0.0f;
    if (std::fabs(std::fabs(sine) - 1.0f) < 1e-6f) sine = sine < 0.0f ? -1.0f : 1.0f;
    if (std::fabs(std::fabs(cosine) - 1.0f) < 1e-6f) cosine = cosine < 0.0f ? -1.0f : 1.0f;
}

// Turns the point (x, z) of the cell round the middle of the cell.
inline void signRotatePoint(int steps, float x, float z, float& outX, float& outZ) {
    float s = 0.0f;
    float c = 1.0f;
    signSinCos(steps, s, c);
    const float dx = x - 0.5f;
    const float dz = z - 0.5f;
    outX = 0.5f + dx * c + dz * s;
    outZ = 0.5f - dx * s + dz * c;
}

// What is drawn, for a sign looking +z. Standing: a 2/16 post and a board 16 wide, 8 high and
// 2/16 deep on top of it. Wall: only the board, against the wall behind (z = 0).
inline int signLocalBoxes(bool standing, BlockBox* out) {
    const float u = 1.0f / 16.0f;
    if (standing) {
        out[0] = {7 * u, 0.0f, 7 * u, 9 * u, 9 * u, 9 * u};
        out[1] = {0.0f, 8 * u, 7 * u, 1.0f, 16 * u, 9 * u};
        return 2;
    }
    out[0] = {0.0f, 4 * u, 0.0f, 1.0f, 12 * u, 2 * u};
    return 1;
}

// The board is the last box of signLocalBoxes: its front face is the plane z = maxZ.
inline BlockBox signBoardLocalBox(bool standing) {
    BlockBox boxes[2];
    const int count = signLocalBoxes(standing, boxes);
    return boxes[count - 1];
}

// The selection frame: the boxes turned, each one as the box that surrounds it.
inline int signSelectBoxes(bool standing, int steps, BlockBox* out) {
    BlockBox local[2];
    const int count = signLocalBoxes(standing, local);
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = local[index];
        const float cornersX[4] = {b.minX, b.maxX, b.minX, b.maxX};
        const float cornersZ[4] = {b.minZ, b.minZ, b.maxZ, b.maxZ};
        float lowX = 2.0f, highX = -1.0f, lowZ = 2.0f, highZ = -1.0f;
        for (int corner = 0; corner < 4; ++corner) {
            float x = 0.0f;
            float z = 0.0f;
            signRotatePoint(steps, cornersX[corner], cornersZ[corner], x, z);
            lowX = std::fmin(lowX, x);
            highX = std::fmax(highX, x);
            lowZ = std::fmin(lowZ, z);
            highZ = std::fmax(highZ, z);
        }
        out[index] = {lowX, b.minY, lowZ, highX, b.maxY, highZ};
    }
    return count;
}

// The way a sign placed by a player who looks along (lookX, lookZ) turns: its front faces the
// player. Returns 0..15.
inline int signRotationFromLook(float lookX, float lookZ) {
    if (lookX == 0.0f && lookZ == 0.0f) return 0;
    const float angle = std::atan2(-lookX, -lookZ);   // 0 when the player looks towards -z
    int steps = static_cast<int>(std::lround(angle / (3.14159265358979f / 8.0f)));
    steps %= SignRotations;
    return steps < 0 ? steps + SignRotations : steps;
}
'''

# ============================================================ Chunk.hpp
append_enumerators(
    "Chunk.hpp", r"enum class Block : std::uint16_t \{",
    "    // WOOD_SIGNS: standing signs (16 turns of 22.5 degrees per wood), then wall signs (4 per wood)\n"
    + join_lines(STANDING) + ",\n" + join_lines(WALL), "Block enum")
rep_regex("Chunk.hpp",
          r"(inline constexpr std::size_t BlockCount =\n\s+static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)",
          r"\g<1>" + LAST_BLOCK + r"\g<2>", "BlockCount")

SIGN_HELPERS = r'''// WOOD_SIGNS: signs. Wood type numbers are the same as for the doors (0 oak .. 12 poplar).
// Standing signs: 16 per wood, one for every 22.5 degrees. The rotation is the way the front of
// the sign looks: 0 south (+z), 4 east (+x), 8 north (-z), 12 west (-x). Wall signs: 4 per wood,
// facing 0 south, 1 east, 2 north, 3 west (the way the front looks; the wall is behind it).
inline bool isStandingSignBlock(Block block) {
    return block >= Block::OakSign0 && block <= Block::PoplarSign15;
}
inline bool isWallSignBlock(Block block) {
    return block >= Block::OakWallSignSouth && block <= Block::PoplarWallSignWest;
}
inline bool isSignBlock(Block block) { return isStandingSignBlock(block) || isWallSignBlock(block); }
inline int signWoodType(Block block) {
    if (isStandingSignBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::OakSign0)) / 16;
    }
    if (isWallSignBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::OakWallSignSouth)) / 4;
    }
    return 0;
}
// 0..15: the way the front looks, in steps of 22.5 degrees (a wall sign: 0, 4, 8 or 12).
inline int signRotation(Block block) {
    if (isStandingSignBlock(block)) {
        return (static_cast<int>(block) - static_cast<int>(Block::OakSign0)) % 16;
    }
    if (isWallSignBlock(block)) {
        return ((static_cast<int>(block) - static_cast<int>(Block::OakWallSignSouth)) % 4) * 4;
    }
    return 0;
}
inline Block makeStandingSign(int woodType, int rotation) {
    const int type = woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakSign0) + type * 16 + ((rotation % 16) + 16) % 16);
}
inline Block makeWallSign(int woodType, int facing) {
    const int type = woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakWallSignSouth) + type * 4 + ((facing % 4) + 4) % 4);
}
// The sign that is kept in the inventory and dropped: standing, turn 0.
inline bool isSignItemBlock(Block block) { return isStandingSignBlock(block) && signRotation(block) == 0; }

'''
rep("Chunk.hpp", "inline bool isTrapdoorItemBlock(Block block) {\n",
    SIGN_HELPERS + "inline bool isTrapdoorItemBlock(Block block) {\n", "sign helpers")
rep("Chunk.hpp", "    if (isFenceBlock(block) || isFenceGateBlock(block)) return incomingLight;\n",
    "    if (isFenceBlock(block) || isFenceGateBlock(block) || isSignBlock(block)) {   // WOOD_SIGNS\n"
    "        return incomingLight;\n    }\n", "sky light")
rep("Chunk.hpp", "            && !isFenceBlock(block) && !isFenceGateBlock(block);   // WATER_GEN / WOOD_FENCES\n",
    "            && !isFenceBlock(block) && !isFenceGateBlock(block)\n"
    "            && !isSignBlock(block);   // WATER_GEN / WOOD_FENCES / WOOD_SIGNS\n", "occludesAmbientLight")
# hidesFaces and the bed see-through test both end with the pair "isFenceBlock(other) || isFenceGateBlock(other)"
# (the spacing and what follows may differ: other systems add their own terms next to it)
rep_regex_n("Chunk.hpp", r"isFenceBlock\(other\)\s*\|\|\s*isFenceGateBlock\(other\)",
            "isFenceBlock(other) || isFenceGateBlock(other) || isSignBlock(other)   /* WOOD_SIGNS */",
            2, "hidesFaces + bed see-through")
rep("Chunk.hpp", "                            || isFenceBlock(neighbor) || isFenceGateBlock(neighbor)   // WOOD_FENCES\n",
    "                            || isFenceBlock(neighbor) || isFenceGateBlock(neighbor)   // WOOD_FENCES\n"
    "                            || isSignBlock(neighbor)   // WOOD_SIGNS\n", "neighbour culling")
rep("Chunk.hpp", "                    if (isFenceBlock(block)) {   // WOOD_FENCES\n",
    "                    if (isSignBlock(block)) {   // WOOD_SIGNS\n"
    "                        addSign(vertices, worldX, y, worldZ, cachedTexture(block, 0),\n"
    "                                blockFaceLight(BlockFace::Top, columnSkyLight[y]),\n"
    "                                isStandingSignBlock(block), signRotation(block));\n"
    "                        continue;\n"
    "                    }\n"
    "                    if (isFenceBlock(block)) {   // WOOD_FENCES\n", "mesh hook")
rep("Chunk.hpp",
    "    static void addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                             TextureTile tile, float light, int facing, bool open);\n",
    "    static void addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                             TextureTile tile, float light, int facing, bool open);\n"
    "    // WOOD_SIGNS: rotation = 0..15 (22.5 degrees each)\n"
    "    static void addSign(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                        TextureTile tile, float light, bool standing, int rotation);\n",
    "class declaration")

# ============================================================ Chunk.cpp
rep("Chunk.cpp", '#include "FenceShape.hpp"   // WOOD_FENCES\n',
    '#include "FenceShape.hpp"   // WOOD_FENCES\n#include "SignShape.hpp"   // WOOD_SIGNS\n', "include")
rep("Chunk.cpp", "    if (isFenceBlock(block)) return woodPlanksTile(fenceWoodType(block));\n",
    "    if (isSignBlock(block)) return woodPlanksTile(signWoodType(block));   // WOOD_SIGNS\n"
    "    if (isFenceBlock(block)) return woodPlanksTile(fenceWoodType(block));\n", "textureForBlock")
SIGN_MESH = r'''// WOOD_SIGNS: a box (see SignShape.hpp) turned round the middle of the cell by `steps` x 22.5
// degrees. The texture of each face follows where it sits in the box, like addTextureBox.
static void addRotatedTextureBox(std::vector<float>& vertices, int worldX, int y, int worldZ,
                                 const BlockBox& box, int steps, TextureTile tile, float light) {
    constexpr float offsets[6][4][3] = {
        {{0,0,0},{0,1,0},{0,1,1},{0,0,1}},
        {{1,0,1},{1,1,1},{1,1,0},{1,0,0}},
        {{0,1,1},{0,1,0},{1,1,0},{1,1,1}},
        {{0,0,0},{0,0,1},{1,0,1},{1,0,0}},
        {{1,0,0},{1,1,0},{0,1,0},{0,0,0}},
        {{0,0,1},{0,1,1},{1,1,1},{1,0,1}}
    };
    constexpr int order[6] = {0, 1, 2, 2, 3, 0};
    const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(static_cast<int>(tile));
    const float lo[3] = {box.minX, box.minY, box.minZ};
    const float hi[3] = {box.maxX, box.maxY, box.maxZ};
    for (int face = 0; face < 6; ++face) {
        for (int corner : order) {
            float p[3];
            for (int axis = 0; axis < 3; ++axis) {
                p[axis] = offsets[face][corner][axis] > 0.5f ? hi[axis] : lo[axis];
            }
            float tu = 0.0f;
            float tv = 0.0f;
            switch (face) {
                case 0: tu = p[2];         tv = p[1];         break;
                case 1: tu = 1.0f - p[2];  tv = p[1];         break;
                case 2: tu = p[0];         tv = 1.0f - p[2];  break;
                case 3: tu = p[0];         tv = p[2];         break;
                case 4: tu = 1.0f - p[0];  tv = p[1];         break;
                default: tu = p[0];        tv = p[1];         break;
            }
            float turnedX = 0.0f;
            float turnedZ = 0.0f;
            signRotatePoint(steps, p[0], p[2], turnedX, turnedZ);
            vertices.insert(vertices.end(), {
                static_cast<float>(worldX) + turnedX,
                static_cast<float>(y) + p[1],
                static_cast<float>(worldZ) + turnedZ,
                uv.u0 + (uv.u1 - uv.u0) * tu,
                uv.vBottom + (uv.vTop - uv.vBottom) * tv,
                light,
                WhiteTint[corner][0], WhiteTint[corner][1],
                WhiteTint[corner][2], WhiteTint[corner][3]
            });
        }
    }
}

// A standing sign is a post with a board on top; a wall sign is just the board. rotation = the
// way the front looks (0..15, 22.5 degrees each).
void Chunk::addSign(std::vector<float>& vertices, int worldX, int y, int worldZ,
                    TextureTile tile, float light, bool standing, int rotation) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = signLocalBoxes(standing, boxes);
    for (int index = 0; index < count; ++index) {
        addRotatedTextureBox(vertices, worldX, y, worldZ, boxes[index], rotation, tile, light);
    }
}

'''
rep("Chunk.cpp", "// BARS_CHAIN_FIX: a 2/16 post in the middle (full height) plus a 2/16 arm to every",
    SIGN_MESH + "// BARS_CHAIN_FIX: a 2/16 post in the middle (full height) plus a 2/16 arm to every", "mesh function")

# ============================================================ BlockShapes.hpp
rep("BlockShapes.hpp", '#include "FenceShape.hpp"\n',
    '#include "FenceShape.hpp"\n#include "SignShape.hpp"   // WOOD_SIGNS\n', "include")
rep("BlockShapes.hpp", "inline bool isShapedBlock(Block block) {\n",
    "inline bool isShapedBlock(Block block) {\n    if (isSignBlock(block)) return true;   // WOOD_SIGNS\n",
    "isShapedBlock")
rep_regex_n("BlockShapes.hpp",
            r"(inline int blockShapeBoxes\(const World& world, Block block, int x, int y, int z, ShapeUse use,\s*BlockBox\* out\) \{\n)",
            r"\1    if (isSignBlock(block)) {   // WOOD_SIGNS: no collision, only the selection frame\n"
            r"        return use == ShapeUse::Select\n"
            r"            ? signSelectBoxes(isStandingSignBlock(block), signRotation(block), out) : 0;\n"
            r"    }\n", 1, "blockShapeBoxes")

# ============================================================ BlockInteraction.cpp / .hpp
rep("BlockInteraction.cpp", '#include "Tools.hpp"\n',
    '#include "Tools.hpp"\n#include "SignShape.hpp"   // WOOD_SIGNS\n', "include")
PLACE_SIGN = r'''// WOOD_SIGNS: places the sign of the selected slot. On top of a block it stands, its front turned
// towards the player (22.5 degree steps); on the side of a block it hangs flat on the wall. It
// needs a solid block under it / behind it. A plant in the cell is built over.
bool placeSign(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack stack = inventory.slot(slot);
    if (stack.isCraftItem() || stack.count <= 0 || !isSignItemBlock(stack.type)) return false;
    const int woodType = signWoodType(stack.type);
    const auto sturdy = [&world](int x, int y, int z) {
        Block block = Block::Air;
        return world.tryGetBlockAtWorld(x, y, z, block) && world.isSolidAtBlock(x, y, z)
            && !isOakDoorBlock(block) && !isOakTrapdoorBlock(block) && !isFenceBlock(block)
            && !isFenceGateBlock(block) && !isSignBlock(block);
    };
    const int standingRotation = signRotationFromLook(lookDirection.x, lookDirection.z);
    BlockPosition at = hit.placement;
    Block sign = Block::Air;
    if (isPlantBlock(hit.blockType)) {
        // Aiming at a plant: the sign takes its cell and stands on what is below it.
        at = hit.block;
        if (!sturdy(at.x, at.y - 1, at.z)) return false;
        sign = makeStandingSign(woodType, standingRotation);
    } else if (hit.face == BlockFace::Top) {
        if (!sturdy(hit.block.x, hit.block.y, hit.block.z)) return false;
        sign = makeStandingSign(woodType, standingRotation);
    } else if (hit.face == BlockFace::Bottom) {
        return false;
    } else {
        if (!sturdy(hit.block.x, hit.block.y, hit.block.z)) return false;
        // The front looks away from the wall, the way the face that was clicked looks.
        int facing = 0;                                  // Front: +z, south
        if (hit.face == BlockFace::Right) facing = 1;    // +x, east
        else if (hit.face == BlockFace::Back) facing = 2;   // -z, north
        else if (hit.face == BlockFace::Left) facing = 3;   // -x, west
        sign = makeWallSign(woodType, facing);
    }
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination)
        || (destination != Block::Air && !isPlantBlock(destination))) {
        return false;
    }
    if (isPlantBlock(destination)) clearPlantCell(world, at.x, at.y, at.z);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, sign)) return false;
    if (!inventory.remove(slot, 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, destination);
        return false;
    }
    return true;
}

'''
rep("BlockInteraction.cpp", "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {\n",
    PLACE_SIGN + "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {\n", "placeSign")
DROP_SIGNS = r'''// WOOD_SIGNS: a standing sign needs a block under it, a wall sign a block behind it. Called when
// the block at x, y, z has just been removed: the signs that were on it drop as items.
void dropUnsupportedSigns(World& world, DroppedItems& droppedItems, int x, int y, int z) {
    const auto pop = [&world, &droppedItems](int signX, int signY, int signZ, Block sign) {
        if (!world.setBlockAtWorld(signX, signY, signZ, Block::Air)) return;
        droppedItems.spawn(makeStandingSign(signWoodType(sign), 0),
                           Vec3{static_cast<float>(signX) + 0.5f, static_cast<float>(signY) + 0.5f,
                                static_cast<float>(signZ) + 0.5f});
    };
    Block above = Block::Air;
    if (world.tryGetBlockAtWorld(x, y + 1, z, above) && isStandingSignBlock(above)) {
        pop(x, y + 1, z, above);
    }
    // wall signs next to the block: the one on the +z side looks +z (facing 0), and so on
    constexpr int sideX[4] = {0, 1, 0, -1};
    constexpr int sideZ[4] = {1, 0, -1, 0};
    for (int facing = 0; facing < 4; ++facing) {
        Block side = Block::Air;
        if (world.tryGetBlockAtWorld(x + sideX[facing], y, z + sideZ[facing], side)
            && isWallSignBlock(side) && signRotation(side) == facing * 4) {
            pop(x + sideX[facing], y, z + sideZ[facing], side);
        }
    }
}

'''
rep("BlockInteraction.cpp", "bool breakTargetedBlock(World& world, DroppedItems& droppedItems,\n",
    DROP_SIGNS + "bool breakTargetedBlock(World& world, DroppedItems& droppedItems,\n", "dropUnsupportedSigns")
BREAK_SIGN = r'''    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)
        && isSignBlock(actual)) {   // WOOD_SIGNS: the item is always the standing sign, turn 0
        const Block dropped = makeStandingSign(signWoodType(actual), 0);
        const Vec3 position{static_cast<float>(hit.block.x) + 0.5f,
                            static_cast<float>(hit.block.y) + 0.5f,
                            static_cast<float>(hit.block.z) + 0.5f};
        if (!droppedItems.spawn(dropped, position)) return false;
        if (!world.setBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, Block::Air)) {
            droppedItems.removeLast();
            return false;
        }
        particles.spawnBurst(Block::Wood, position);
        const ItemStack& usedItem = inventory.slot(toolSlot);
        if (usedItem.isTool() && blockHardness(actual) > 0.0f) {
            inventory.damageTool(toolSlot, usedItem.tool);
        }
        return true;
    }
'''
rep("BlockInteraction.cpp",
    "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
    "        && (isFenceBlock(actual) || isFenceGateBlock(actual))) {   // WOOD_FENCES\n",
    BREAK_SIGN + "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
    "        && (isFenceBlock(actual) || isFenceGateBlock(actual))) {   // WOOD_FENCES\n", "break sign")
rep("BlockInteraction.cpp",
    "    clearSnowLayer(world, hit.block.x, hit.block.y + 1, hit.block.z);\n",
    "    clearSnowLayer(world, hit.block.x, hit.block.y + 1, hit.block.z);\n"
    "    dropUnsupportedSigns(world, droppedItems, hit.block.x, hit.block.y, hit.block.z);   // WOOD_SIGNS\n",
    "support removal")
rep("BlockInteraction.hpp",
    "bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
    "                    Vec3 lookDirection,\n"
    "                    const std::function<bool(int, int, int)>& blockedByPlayer);\n",
    "bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
    "                    Vec3 lookDirection,\n"
    "                    const std::function<bool(int, int, int)>& blockedByPlayer);\n"
    "// WOOD_SIGNS: places the sign in the selected slot (standing on a block, or on a wall).\n"
    "bool placeSign(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection);\n",
    "header")

# ============================================================ main.cpp
rep("main.cpp",
    "                } else if (!inventory.selectedStack().isCraftItem()\n"
    "                           && isFenceGateItemBlock(inventory.selectedStack().type)) {   // WOOD_FENCES\n",
    "                } else if (!inventory.selectedStack().isCraftItem()\n"
    "                           && isSignItemBlock(inventory.selectedStack().type)) {   // WOOD_SIGNS\n"
    "                    if (placeSign(world, inventory, target, camera.forward())) {\n"
    "                        soundManager.playPlace(Block::Wood);\n"
    "                    }\n"
    "                } else if (!inventory.selectedStack().isCraftItem()\n"
    "                           && isFenceGateItemBlock(inventory.selectedStack().type)) {   // WOOD_FENCES\n",
    "place sign")
rep_regex_n("main.cpp",
            r"isFenceBlock\(target\.blockType\)\s*\|\|\s*isFenceGateBlock\(target\.blockType\)",
            "isFenceBlock(target.blockType) || isFenceGateBlock(target.blockType)\n"
            "                     || isSignBlock(target.blockType) /* WOOD_SIGNS */",
            1, "outline")

# ============================================================ names, sounds, tools
rep("Inventory.cpp", "        || isFenceBlock(type) || isFenceGateItemBlock(type)   // WOOD_FENCES\n",
    "        || isFenceBlock(type) || isFenceGateItemBlock(type)   // WOOD_FENCES\n"
    "        || isSignItemBlock(type)   // WOOD_SIGNS\n", "isValidBlock")
sign_names = ", ".join(f'"{d} Sign"' for _, d, _, _ in WOODS)
rep("Inventory.cpp", "const char* blockDisplayName(Block block) {\n",
    "namespace {\n"
    "// WOOD_SIGNS\n"
    f"constexpr const char* WoodSignNames[FenceWoodCount] = {{{sign_names}}};\n"
    "}\n\n"
    "const char* blockDisplayName(Block block) {\n"
    "    if (isSignBlock(block)) return WoodSignNames[signWoodType(block)];   // WOOD_SIGNS\n",
    "blockDisplayName")
rep("SoundManager.cpp", "    if (isFenceBlock(block) || isFenceGateBlock(block)) {   // WOOD_FENCES\n",
    "    if (isFenceBlock(block) || isFenceGateBlock(block) || isSignBlock(block)) {   // WOOD_FENCES / WOOD_SIGNS\n",
    "sounds")
rep("Tools.cpp", "        || isFenceBlock(block) || isFenceGateBlock(block)) {   // WOOD_FENCES\n        return BlockCategory::Wood;\n",
    "        || isFenceBlock(block) || isFenceGateBlock(block)\n"
    "        || isSignBlock(block)) {   // WOOD_FENCES / WOOD_SIGNS\n        return BlockCategory::Wood;\n",
    "tool category")
rep("Tools.cpp", "    if (isFenceBlock(block) || isFenceGateBlock(block)) return 2.0f;   // WOOD_FENCES\n",
    "    if (isFenceBlock(block) || isFenceGateBlock(block)) return 2.0f;   // WOOD_FENCES\n"
    "    if (isSignBlock(block)) return 1.0f;   // WOOD_SIGNS\n", "hardness")

# ============================================================ crafting: 6 planks + 1 stick -> 3 signs
RECIPE_IDS = [f"{p}Sign" for p, _, _, _ in WOODS]
rep("Crafting.hpp", "\nCount\n};",
    "\n    // WOOD_SIGNS\n" + join_lines(RECIPE_IDS, 4) + ",\nCount\n};", "recipe ids")
recipes = []
for p, d, item, exact in WOODS:
    planks = "{Block::Air, CraftItem::%s, 6%s}" % (item, ", true" if exact else "")
    recipes.append(
        f'    {{CraftRecipeId::{p}Sign, "{d} Sign",\n'
        f'     {planks}, {{Block::Air, CraftItem::Stick, 1}},\n'
        f'     CraftItem::None, ToolType::None, 3, ArmorType::None, {{}}, Block::{p}Sign0}}')
append_table("Crafting.cpp",
             r"constexpr std::array<CraftRecipe, static_cast<std::size_t>\(CraftRecipeId::Count\)> Recipes\{\{",
             ",\n".join(recipes), "recipe table")
patterns = []
for p, d, item, exact in WOODS:
    w = PLANKS_PATTERN[p]
    patterns.append(f"    {{3, 3, false, true,\n     {{{w}, {w}, {w},\n      {w}, {w}, {w},\n      {{}}, Stick, {{}}}}}}")
append_table("Crafting.cpp",
             r"constexpr std::array<CraftPattern, static_cast<std::size_t>\(CraftRecipeId::Count\)> Patterns\{\{",
             ",\n".join(patterns), "pattern table")
rep("RecipeBook.cpp", "    case CraftRecipeId::PoplarFenceGate:   // WOOD_FENCES\n",
    "    case CraftRecipeId::PoplarFenceGate:   // WOOD_FENCES\n"
    + "".join(f"    case CraftRecipeId::{n}:   // WOOD_SIGNS\n" for n in RECIPE_IDS), "recipe tab")

# ============================================================ check, then write
if failures:
    print("NOTHING WAS CHANGED. These places were not found as expected:\n")
    for line in failures:
        print("  " + line)
    print("\nSend me the lines around them and I will adjust the script.")
    sys.exit(1)
for name, text in files.items():
    path = src / name
    shutil.copyfile(path, str(path) + ".before_signs")
    path.write_text(text, encoding="utf-8")
for name, text in new_files.items():
    (src / name).write_text(text, encoding="utf-8")
print("Done. Patched: " + ", ".join(sorted(files)))
print("New file: " + ", ".join(sorted(new_files)))
print("Backups: <file>.before_signs")
print("Signs: 208 standing + 52 wall block ids. Recipe: 6 planks + 1 stick -> 3 signs.")
