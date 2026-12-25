#!/usr/bin/env python3
"""WOOD_FENCES: fences and fence gates for every wood type (13 woods).

Run from the project root (the folder that contains src/), or pass the root as argument:
    python3 apply_wood_fences.py [root]

Needs the earlier door patches (src/DoorShape.hpp from apply_door_outline.py, and the door
raycast / collision patches). Nothing is written unless every anchor is found.

* Fence: ONE block id per wood. The arms are worked out from the neighbours when the chunk is
  drawn, so they are always right (also after an explosion or any block change).
  It joins other fences (nether woods only join nether woods), fence gates lying along it, and
  solid blocks.
* Fence gate: 8 block ids per wood (4 directions x closed / open). The item is the north / closed
  gate; placing it makes it face the way the player looks.
* Shapes (src/FenceShape.hpp, src/BlockShapes.hpp) are used by the mesh, the selection frame,
  the ray and the player collision. A fence is 1.5 blocks high for collision, an open gate has none.
* Textures: every wood uses its own planks tile. Oak, Jungle and Acacia planks had no block tile,
  so three tiles are appended (oak_planks.png, jungle_planks.png, acacia_planks.png).
* Recipes: 4 planks + 2 sticks -> 3 fences, 2 planks + 4 sticks -> 1 gate.
* New block ids are appended after BlueOrchid, so saved worlds keep working.
* Backups: <file>.before_wood_fences
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "WOOD_FENCES"
args = [a for a in sys.argv[1:] if not a.startswith("--")]
root = Path(args[0]) if args else Path(".")
src = root / "src"

# (PascalCase, display name, CraftItem of its planks, planks ingredient exact?)
# The order is the wood type number 0..12 used by the doors. Do not reorder.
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
FACINGS = ["North", "East", "South", "West"]
# name of the pattern ingredient constant of each wood's planks (see Crafting.cpp)
PLANKS_PATTERN = {
    "Oak": "OakPlanks", "Spruce": "SprucePlanksItem", "Birch": "BirchPlanksItem",
    "Jungle": "JunglePlanksItem", "Acacia": "AcaciaPlanksItem", "DarkOak": "DarkOakPlanksItem",
    "Mangrove": "MangrovePlanksItem", "Cherry": "CherryPlanksItem", "PaleOak": "PaleOakPlanksItem",
    "Bamboo": "BambooPlanksItem", "Crimson": "CrimsonPlanksItem", "Warped": "WarpedPlanksItem",
    "Poplar": "PoplarPlanksItem",
}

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


if not (src / "DoorShape.hpp").exists():
    sys.exit("src/DoorShape.hpp is missing - run apply_door_outline.py first (and the door "
             "raycast / collision patches)")
for new in ("FenceShape.hpp", "BlockShapes.hpp"):
    if (src / new).exists():
        sys.exit(f"src/{new} already exists - {MARK} looks applied")

FENCE_NAMES = [f"{p}Fence" for p, _, _, _ in WOODS]
GATE_NAMES = [f"{p}FenceGate{f}{s}" for p, _, _, _ in WOODS for s in ("Closed", "Open") for f in FACINGS]
FIRST_FENCE, LAST_FENCE = FENCE_NAMES[0], FENCE_NAMES[-1]
FIRST_GATE, LAST_GATE = GATE_NAMES[0], GATE_NAMES[-1]

# ============================================================ new file: FenceShape.hpp
new_files["FenceShape.hpp"] = r'''#pragma once
// WOOD_FENCES: the boxes of fences and fence gates, in block units (0..1 inside the cell; a box
// may be taller than 1: the collision of a fence reaches 1.5). The mesh (Chunk.cpp), the
// selection frame, the ray and the player collision all use these, so they agree.
#include "DoorShape.hpp"

constexpr float FenceUnit = 1.0f / 16.0f;
constexpr int MaxShapeBoxes = 12;

// joins: bit mask 1 north (-z), 2 east (+x), 4 south (+z), 8 west (-x).
// Drawn: a 4/16 post and two 2/16 rails towards every neighbour it joins.
inline int fenceVisualBoxes(int joins, BlockBox* out) {
    const float u = FenceUnit;
    int count = 0;
    out[count++] = {6 * u, 0.0f, 6 * u, 10 * u, 1.0f, 10 * u};
    const float railLow[2] = {6 * u, 12 * u};
    const float railHigh[2] = {9 * u, 15 * u};
    for (int rail = 0; rail < 2; ++rail) {
        const float y0 = railLow[rail];
        const float y1 = railHigh[rail];
        if (joins & 1) out[count++] = {7 * u, y0, 0.0f, 9 * u, y1, 6 * u};
        if (joins & 2) out[count++] = {10 * u, y0, 7 * u, 1.0f, y1, 9 * u};
        if (joins & 4) out[count++] = {7 * u, y0, 10 * u, 9 * u, y1, 1.0f};
        if (joins & 8) out[count++] = {0.0f, y0, 7 * u, 6 * u, y1, 9 * u};
    }
    return count;
}

// Selection frame: the post and one box per arm.
inline int fenceSelectBoxes(int joins, BlockBox* out) {
    const float u = FenceUnit;
    int count = 0;
    out[count++] = {6 * u, 0.0f, 6 * u, 10 * u, 1.0f, 10 * u};
    if (joins & 1) out[count++] = {7 * u, 6 * u, 0.0f, 9 * u, 15 * u, 6 * u};
    if (joins & 2) out[count++] = {10 * u, 6 * u, 7 * u, 1.0f, 15 * u, 9 * u};
    if (joins & 4) out[count++] = {7 * u, 6 * u, 10 * u, 9 * u, 15 * u, 1.0f};
    if (joins & 8) out[count++] = {0.0f, 6 * u, 7 * u, 6 * u, 15 * u, 9 * u};
    return count;
}

// Collision: 1.5 blocks high, so nobody jumps over a fence.
inline int fenceCollisionBoxes(int joins, BlockBox* out) {
    const float u = FenceUnit;
    constexpr float top = 1.5f;
    int count = 0;
    out[count++] = {6 * u, 0.0f, 6 * u, 10 * u, top, 10 * u};
    if (joins & 1) out[count++] = {7 * u, 0.0f, 0.0f, 9 * u, top, 6 * u};
    if (joins & 2) out[count++] = {10 * u, 0.0f, 7 * u, 1.0f, top, 9 * u};
    if (joins & 4) out[count++] = {7 * u, 0.0f, 10 * u, 9 * u, top, 1.0f};
    if (joins & 8) out[count++] = {0.0f, 0.0f, 7 * u, 6 * u, top, 9 * u};
    return count;
}

// A gate is described along its own rails: lx runs along the rails, lz across them and the gate
// swings towards -lz. facing 0 (north) and 2 (south) have the rails along x, 1 and 3 along z.
inline BlockBox gateBox(int facing, float lx0, float y0, float lz0, float lx1, float y1,
                        float lz1) {
    float x0 = 0.0f, x1 = 0.0f, z0 = 0.0f, z1 = 0.0f;
    switch (facing & 3) {
        case 0: x0 = lx0;        x1 = lx1;        z0 = lz0;        z1 = lz1;        break;
        case 2: x0 = 1.0f - lx1; x1 = 1.0f - lx0; z0 = 1.0f - lz1; z1 = 1.0f - lz0; break;
        case 1: x0 = 1.0f - lz1; x1 = 1.0f - lz0; z0 = lx0;        z1 = lx1;        break;
        default: x0 = lz0;       x1 = lz1;        z0 = 1.0f - lx1; z1 = 1.0f - lx0; break;
    }
    return {x0, y0, z0, x1, y1, z1};
}

// Drawn: two posts and, closed, two rails and a middle piece; open, the rails fold out of the
// posts towards the way the gate was placed.
inline int gateVisualBoxes(int facing, bool open, BlockBox* out) {
    const float u = FenceUnit;
    int count = 0;
    out[count++] = gateBox(facing, 0.0f, 5 * u, 7 * u, 2 * u, 1.0f, 9 * u);
    out[count++] = gateBox(facing, 14 * u, 5 * u, 7 * u, 1.0f, 1.0f, 9 * u);
    if (!open) {
        out[count++] = gateBox(facing, 2 * u, 6 * u, 7 * u, 14 * u, 9 * u, 9 * u);
        out[count++] = gateBox(facing, 2 * u, 12 * u, 7 * u, 14 * u, 15 * u, 9 * u);
        out[count++] = gateBox(facing, 6 * u, 9 * u, 7 * u, 10 * u, 12 * u, 9 * u);
    } else {
        for (int side = 0; side < 2; ++side) {
            const float x0 = side == 0 ? 0.0f : 14 * u;
            const float x1 = side == 0 ? 2 * u : 1.0f;
            out[count++] = gateBox(facing, x0, 6 * u, 1 * u, x1, 9 * u, 7 * u);
            out[count++] = gateBox(facing, x0, 12 * u, 1 * u, x1, 15 * u, 7 * u);
            out[count++] = gateBox(facing, x0, 9 * u, 1 * u, x1, 12 * u, 3 * u);
        }
    }
    return count;
}

inline int gateSelectBoxes(int facing, bool open, BlockBox* out) {
    const float u = FenceUnit;
    if (!open) {
        out[0] = gateBox(facing, 0.0f, 5 * u, 6 * u, 1.0f, 1.0f, 10 * u);
        return 1;
    }
    out[0] = gateBox(facing, 0.0f, 5 * u, 1 * u, 2 * u, 1.0f, 9 * u);
    out[1] = gateBox(facing, 14 * u, 5 * u, 1 * u, 1.0f, 1.0f, 9 * u);
    return 2;
}

// An open gate has no collision; a closed one is 1.5 blocks high like a fence.
inline int gateCollisionBoxes(int facing, bool open, BlockBox* out) {
    if (open) return 0;
    out[0] = gateBox(facing, 0.0f, 0.0f, 6 * FenceUnit, 1.0f, 1.5f, 10 * FenceUnit);
    return 1;
}
'''

# ============================================================ new file: BlockShapes.hpp
new_files["BlockShapes.hpp"] = r'''#pragma once
// WOOD_FENCES: every block that does not fill its whole cell, asked in one place.
// Doors and trapdoors: one box (DoorShape.hpp). Fences and fence gates: FenceShape.hpp.
#include "FenceShape.hpp"
#include "World.hpp"

enum class ShapeUse { Select, Collide };

// Blocks whose shape is a set of boxes (they are never a whole-cell obstacle).
inline bool isShapedBlock(Block block) {
    return isOakDoorBlock(block) || isOakTrapdoorBlock(block)
        || isFenceBlock(block) || isFenceGateBlock(block);
}

// The arms of the fence at x, y, z (bit mask: 1 north, 2 east, 4 south, 8 west).
inline int fenceJoinsAt(const World& world, int woodType, int x, int y, int z) {
    const auto joins = [&](int dx, int dz, int direction) {
        Block other = Block::Air;
        return world.tryGetBlockAtWorld(x + dx, y, z + dz, other)
            && fenceJoins(woodType, other, direction);
    };
    return (joins(0, -1, 0) ? 1 : 0) | (joins(1, 0, 1) ? 2 : 0)
         | (joins(0, 1, 2) ? 4 : 0) | (joins(-1, 0, 3) ? 8 : 0);
}

// Fills `out` (room for MaxShapeBoxes) with the boxes of `block` in the cell x, y, z, in block
// units inside the cell; returns how many. 0 for a block that is not shaped, or has no collision.
inline int blockShapeBoxes(const World& world, Block block, int x, int y, int z, ShapeUse use,
                           BlockBox* out) {
    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) {
        return partialBlockBox(block, out[0]) ? 1 : 0;
    }
    if (isFenceBlock(block)) {
        const int joins = fenceJoinsAt(world, fenceWoodType(block), x, y, z);
        return use == ShapeUse::Select ? fenceSelectBoxes(joins, out)
                                       : fenceCollisionBoxes(joins, out);
    }
    if (isFenceGateBlock(block)) {
        const int facing = fenceGateFacing(block);
        const bool open = isFenceGateOpen(block);
        return use == ShapeUse::Select ? gateSelectBoxes(facing, open, out)
                                       : gateCollisionBoxes(facing, open, out);
    }
    return 0;
}
'''

# ============================================================ Chunk.hpp
BLOCK_ITEMS = ("    // WOOD_FENCES: one fence per wood (the arms are worked out from the neighbours), then 8\n"
               "    // states per fence gate: 4 directions x closed / open. Appended after BlueOrchid so\n"
               "    // that saved block ids stay stable.\n"
               + join_lines(FENCE_NAMES) + ",\n" + join_lines(GATE_NAMES))
append_enumerators("Chunk.hpp", r"enum class Block : std::uint16_t \{", BLOCK_ITEMS, "Block enum")
rep_regex("Chunk.hpp",
          r"(inline constexpr std::size_t BlockCount =\n\s+static_cast<std::size_t>\(Block::)\w+(\) \+ 1;)",
          r"\g<1>" + LAST_GATE + r"\g<2>", "BlockCount")
append_enumerators("Chunk.hpp", r"enum class TextureTile : int \{",
                   "    // WOOD_FENCES: block tiles for the planks of the woods that had none (fences and gates)\n"
                   "    OakPlanks, JunglePlanks, AcaciaPlanks", "TextureTile enum")

HELPERS = r'''// WOOD_FENCES: fences and fence gates. Wood type numbers are the same as for the doors
// (0 oak .. 12 poplar); the metal door types that come after them have no fences.
inline constexpr int FenceWoodCount = 13;
// One fence block per wood. A fence gate has 8 states: (open ? 4 : 0) + facing, where facing is
// 0 north, 1 east, 2 south, 3 west (the way the player looked when placing it).
inline bool isFenceBlock(Block block) {
    return block >= Block::OakFence && block <= Block::PoplarFence;
}
inline int fenceWoodType(Block block) {
    return isFenceBlock(block) ? static_cast<int>(block) - static_cast<int>(Block::OakFence) : 0;
}
inline Block makeFenceBlock(int woodType) {
    const int type = woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakFence) + type);
}
inline bool isFenceGateBlock(Block block) {
    return block >= Block::OakFenceGateNorthClosed && block <= Block::PoplarFenceGateWestOpen;
}
inline int fenceGateIndex(Block block) {
    return static_cast<int>(block) - static_cast<int>(Block::OakFenceGateNorthClosed);
}
inline int fenceGateWoodType(Block block) {
    return isFenceGateBlock(block) ? fenceGateIndex(block) / 8 : 0;
}
inline int fenceGateFacing(Block block) {
    return isFenceGateBlock(block) ? fenceGateIndex(block) % 4 : 0;
}
inline bool isFenceGateOpen(Block block) {
    return isFenceGateBlock(block) && (fenceGateIndex(block) % 8) >= 4;
}
inline Block makeFenceGateBlock(int woodType, int facing, bool open) {
    const int type = woodType < 0 ? 0 : (woodType >= FenceWoodCount ? FenceWoodCount - 1 : woodType);
    return static_cast<Block>(static_cast<int>(Block::OakFenceGateNorthClosed)
                              + type * 8 + (open ? 4 : 0) + ((facing % 4) + 4) % 4);
}
// The gate that is kept in the inventory and dropped: north, closed.
inline bool isFenceGateItemBlock(Block block) {
    return isFenceGateBlock(block) && (fenceGateIndex(block) % 8) == 0;
}
// Crimson and Warped are nether woods: their fences only join each other.
inline bool isNetherWood(int woodType) { return woodType == 10 || woodType == 11; }

inline TextureTile woodPlanksTile(int woodType) {
    switch (woodType) {
        case 0: return TextureTile::OakPlanks;
        case 2: return TextureTile::BirchPlanks;
        case 3: return TextureTile::JunglePlanks;
        case 4: return TextureTile::AcaciaPlanks;
        case 5: return TextureTile::DarkOakPlanks;
        default: break;
    }
    // Spruce (1), Mangrove (6) ... Poplar (12): their planks tiles follow each other.
    constexpr int order[FenceWoodCount] = {-1, 0, -1, -1, -1, -1, 1, 2, 3, 4, 5, 6, 7};
    const int index = (woodType >= 0 && woodType < FenceWoodCount) ? order[woodType] : -1;
    if (index < 0) return TextureTile::OakPlanks;
    return static_cast<TextureTile>(static_cast<int>(TextureTile::SprucePlanks) + index);
}
'''
rep("Chunk.hpp", "inline bool isTrapdoorItemBlock(Block block) {\n",
    HELPERS + "\ninline bool isTrapdoorItemBlock(Block block) {\n", "fence helpers")

FENCE_JOINS = r'''// WOOD_FENCES: does a fence of `woodType` join `other`, the block on its side in `direction`
// (0 north -z, 1 east +x, 2 south +z, 3 west -x)? It joins fences, gates lying along the arm and
// solid blocks. Not leaves, glass, bars, plants, beds, doors or trapdoors.
inline bool fenceJoins(int woodType, Block other, int direction) {
    if (isFenceBlock(other)) return isNetherWood(fenceWoodType(other)) == isNetherWood(woodType);
    if (isFenceGateBlock(other)) return (fenceGateFacing(other) % 2) != (direction % 2);
    if (other == Block::Air || isPlantBlock(other) || isLeavesBlock(other) || isAnyWater(other)
        || isThinGroundCover(other) || isBedBlock(other) || other == Block::Glass
        || other == Block::IronBars || other == Block::IronChain || other == Block::FlowerPot
        || isOakDoorBlock(other) || isOakTrapdoorBlock(other)) {
        return false;
    }
    return true;
}

'''
rep("Chunk.hpp", "inline float skyLightAfterBlock(Block block, float incomingLight) {\n",
    FENCE_JOINS + "inline float skyLightAfterBlock(Block block, float incomingLight) {\n", "fenceJoins")
rep("Chunk.hpp", "    if (isLeavesBlock(block)) {\n        return incomingLight * 0.68f;\n",
    "    // WOOD_FENCES: a fence or a gate is thin; the light goes past it.\n"
    "    if (isFenceBlock(block) || isFenceGateBlock(block)) return incomingLight;\n"
    "    if (isLeavesBlock(block)) {\n        return incomingLight * 0.68f;\n", "sky light")
rep("Chunk.hpp",
    "            && !(isOakTrapdoorBlock(block) && isOakTrapdoorOpen(block));   // WATER_GEN\n",
    "            && !(isOakTrapdoorBlock(block) && isOakTrapdoorOpen(block))\n"
    "            && !isFenceBlock(block) && !isFenceGateBlock(block);   // WATER_GEN / WOOD_FENCES\n",
    "occludesAmbientLight")
rep("Chunk.hpp",
    "                    || isBedBlock(other));\n            }\n            return result;\n",
    "                    || isBedBlock(other)\n"
    "                    || isFenceBlock(other) || isFenceGateBlock(other));   // WOOD_FENCES\n"
    "            }\n            return result;\n",
    "hidesFaces")
rep("Chunk.hpp",
    "                            || isOakDoorBlock(neighbor) || isOakTrapdoorBlock(neighbor)\n",
    "                            || isOakDoorBlock(neighbor) || isOakTrapdoorBlock(neighbor)\n"
    "                            || isFenceBlock(neighbor) || isFenceGateBlock(neighbor)   // WOOD_FENCES\n",
    "neighbour face culling")
rep("Chunk.hpp",
    "                                || other == Block::SnowLayer || isOakDoorBlock(other)\n"
    "                                || isOakTrapdoorBlock(other);",
    "                                || other == Block::SnowLayer || isOakDoorBlock(other)\n"
    "                                || isOakTrapdoorBlock(other)\n"
    "                                || isFenceBlock(other) || isFenceGateBlock(other);   // WOOD_FENCES",
    "bed see-through")

MESH_HOOK = r'''                    if (isFenceBlock(block)) {   // WOOD_FENCES
                        const int woodType = fenceWoodType(block);
                        const int joins =
                            (fenceJoins(woodType, blockAt(worldX, y, worldZ - 1), 0) ? 1 : 0)
                            | (fenceJoins(woodType, blockAt(worldX + 1, y, worldZ), 1) ? 2 : 0)
                            | (fenceJoins(woodType, blockAt(worldX, y, worldZ + 1), 2) ? 4 : 0)
                            | (fenceJoins(woodType, blockAt(worldX - 1, y, worldZ), 3) ? 8 : 0);
                        addFence(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                 blockFaceLight(BlockFace::Top, columnSkyLight[y]), joins);
                        continue;
                    }
                    if (isFenceGateBlock(block)) {   // WOOD_FENCES
                        addFenceGate(vertices, worldX, y, worldZ, cachedTexture(block, 0),
                                     blockFaceLight(BlockFace::Top, columnSkyLight[y]),
                                     fenceGateFacing(block), isFenceGateOpen(block));
                        continue;
                    }
'''
rep("Chunk.hpp", "                    if (isOakDoorBlock(block)) {\n                        addOakDoor(vertices, worldX, y, worldZ,",
    MESH_HOOK + "                    if (isOakDoorBlock(block)) {\n                        addOakDoor(vertices, worldX, y, worldZ,", "mesh hook")
rep("Chunk.hpp",
    "    static void addOakTrapdoor(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                               TextureTile tile, float light, int facing, bool open);\n",
    "    static void addOakTrapdoor(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                               TextureTile tile, float light, int facing, bool open);\n"
    "    // WOOD_FENCES: joins = bit mask 1 north, 2 east, 4 south, 8 west.\n"
    "    static void addFence(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                         TextureTile tile, float light, int joins);\n"
    "    static void addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,\n"
    "                             TextureTile tile, float light, int facing, bool open);\n",
    "class declarations")

# ============================================================ Chunk.cpp
rep("Chunk.cpp", '#include "Chunk.hpp"\n', '#include "Chunk.hpp"\n#include "FenceShape.hpp"   // WOOD_FENCES\n', "include")
rep("Chunk.cpp", "    if (isOakDoorBlock(block)) {   // WOOD_DOORS\n",
    "    // WOOD_FENCES: a fence or a gate shows the planks of its wood.\n"
    "    if (isFenceBlock(block)) return woodPlanksTile(fenceWoodType(block));\n"
    "    if (isFenceGateBlock(block)) return woodPlanksTile(fenceGateWoodType(block));\n"
    "    if (isOakDoorBlock(block)) {   // WOOD_DOORS\n", "textureForBlock")
FENCE_MESH = r'''// WOOD_FENCES: a fence is a post plus two rails towards every neighbour it joins; a gate is two
// posts with the rails between them (closed) or folded out (open). The boxes come from
// FenceShape.hpp, the texture of each face follows where it sits in the block.
void Chunk::addFence(std::vector<float>& vertices, int worldX, int y, int worldZ,
                     TextureTile tile, float light, int joins) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = fenceVisualBoxes(joins, boxes);
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        addTextureBox(vertices, worldX, y, worldZ, b.minX, b.minY, b.minZ, b.maxX, b.maxY,
                      b.maxZ, tile, light);
    }
}

void Chunk::addFenceGate(std::vector<float>& vertices, int worldX, int y, int worldZ,
                         TextureTile tile, float light, int facing, bool open) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = gateVisualBoxes(facing, open, boxes);
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        addTextureBox(vertices, worldX, y, worldZ, b.minX, b.minY, b.minZ, b.maxX, b.maxY,
                      b.maxZ, tile, light);
    }
}

'''
rep("Chunk.cpp", "// BARS_CHAIN_FIX: a 2/16 post in the middle (full height) plus a 2/16 arm to every",
    FENCE_MESH + "// BARS_CHAIN_FIX: a 2/16 post in the middle (full height) plus a 2/16 arm to every", "mesh functions")

# ============================================================ BlockInteraction.cpp / .hpp
PLACE_GATE = r'''// WOOD_FENCES: places the fence gate of the selected slot. It faces the way the player looks
// (the rails run across that direction). A plant in the cell is built over.
bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit, Vec3 lookDirection,
                    const std::function<bool(int, int, int)>& blockedByPlayer) {
    const std::size_t slot = Inventory::MainSlotCount + inventory.selectedHotbar();
    const ItemStack stack = inventory.slot(slot);
    if (stack.isCraftItem() || stack.count <= 0 || !isFenceGateItemBlock(stack.type)) {
        return false;
    }
    const BlockPosition at = isPlantBlock(hit.blockType) ? hit.block : hit.placement;
    Block destination = Block::Air;
    if (!world.tryGetBlockAtWorld(at.x, at.y, at.z, destination)
        || (destination != Block::Air && !isPlantBlock(destination))
        || (blockedByPlayer && blockedByPlayer(at.x, at.y, at.z))) {
        return false;
    }
    if (isPlantBlock(destination)) clearPlantCell(world, at.x, at.y, at.z);
    const Block gate = makeFenceGateBlock(fenceGateWoodType(stack.type),
                                          doorFacingFromLook(lookDirection), false);
    if (!world.setBlockAtWorld(at.x, at.y, at.z, gate)) return false;
    if (!inventory.remove(slot, 1)) {
        world.setBlockAtWorld(at.x, at.y, at.z, destination);
        return false;
    }
    return true;
}

'''
rep("BlockInteraction.cpp", "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {\n",
    PLACE_GATE + "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit) {\n", "placeFenceGate")
rep("BlockInteraction.cpp",
    "                                  !isOakTrapdoorOpen(block)));\n    }\n    return false;\n}\n",
    "                                  !isOakTrapdoorOpen(block)));\n    }\n"
    "    if (isFenceGateBlock(block)) {   // WOOD_FENCES\n"
    "        return world.setBlockAtWorld(\n"
    "            hit.block.x, hit.block.y, hit.block.z,\n"
    "            makeFenceGateBlock(fenceGateWoodType(block), fenceGateFacing(block),\n"
    "                               !isFenceGateOpen(block)));\n"
    "    }\n    return false;\n}\n", "toggle gate")
BREAK_FENCE = r'''    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)
        && (isFenceBlock(actual) || isFenceGateBlock(actual))) {   // WOOD_FENCES
        // A gate always drops the north / closed gate, like the trapdoors.
        const Block dropped = isFenceGateBlock(actual)
            ? makeFenceGateBlock(fenceGateWoodType(actual), 0, false) : actual;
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
    "        && isBedBlock(actual)) {\n",
    BREAK_FENCE + "    if (world.tryGetBlockAtWorld(hit.block.x, hit.block.y, hit.block.z, actual)\n"
    "        && isBedBlock(actual)) {\n", "break fence")
rep("BlockInteraction.hpp", "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit);\n",
    "bool toggleInteractiveBlock(World& world, const BlockRayHit& hit);\n"
    "// WOOD_FENCES: places the fence gate in the selected slot, facing the way the player looks.\n"
    "bool placeFenceGate(World& world, Inventory& inventory, const BlockRayHit& hit,\n"
    "                    Vec3 lookDirection,\n"
    "                    const std::function<bool(int, int, int)>& blockedByPlayer);\n", "header")

# ============================================================ main.cpp
rep("main.cpp", '#include "DoorShape.hpp"   // DOOR_OUTLINE\n',
    '#include "DoorShape.hpp"   // DOOR_OUTLINE\n#include "BlockShapes.hpp"   // WOOD_FENCES\n', "include")
rep("main.cpp",
    "            } else if (isOakTrapdoorBlock(target.blockType)) {\n"
    "                const bool wasOpen = isOakTrapdoorOpen(target.blockType);\n"
    "                if (toggleInteractiveBlock(world, target)) {\n"
    "                    soundManager.playTrapdoor(!wasOpen);\n"
    "                }\n",
    "            } else if (isOakTrapdoorBlock(target.blockType)) {\n"
    "                const bool wasOpen = isOakTrapdoorOpen(target.blockType);\n"
    "                if (toggleInteractiveBlock(world, target)) {\n"
    "                    soundManager.playTrapdoor(!wasOpen);\n"
    "                }\n"
    "            } else if (isFenceGateBlock(target.blockType)) {   // WOOD_FENCES\n"
    "                const bool wasOpen = isFenceGateOpen(target.blockType);\n"
    "                if (toggleInteractiveBlock(world, target)) {\n"
    "                    soundManager.playDoor(!wasOpen);\n"
    "                }\n", "use gate")
rep("main.cpp",
    "                } else {\n                    if (inventory.selectedStack().isCraftItem()\n"
    "                        && (inventory.selectedStack().craftItem == CraftItem::Bed",
    "                } else if (!inventory.selectedStack().isCraftItem()\n"
    "                           && isFenceGateItemBlock(inventory.selectedStack().type)) {   // WOOD_FENCES\n"
    "                    if (placeFenceGate(world, inventory, target, camera.forward(),\n"
    "                                       [&](int blockX, int blockY, int blockZ) {\n"
    "                                           return player.intersectsBlock(blockX, blockY, blockZ);\n"
    "                                       })) {\n"
    "                        soundManager.playPlace(Block::Wood);\n"
    "                    }\n"
    "                } else {\n                    if (inventory.selectedStack().isCraftItem()\n"
    "                        && (inventory.selectedStack().craftItem == CraftItem::Bed", "place gate")
OUTLINE_LOOP = (
    "                    for (int index = 0; index < shapeCount; ++index) {\n"
    "                        const BlockBox& box = shapeBoxes[index];\n"
    "                        outline.drawBox(target.block, projection, view,\n"
    "                                        {box.minX, box.minY, box.minZ},\n"
    "                                        {box.maxX, box.maxY, box.maxZ});\n"
    "                    }\n")
rep_first("main.cpp", [
    # form 1: the iron bars have their own frame code (BARS_OUTLINE)
    ("                if (target.blockType == Block::IronBars) {   // BARS_OUTLINE\n",
     "                BlockBox shapeBoxes[MaxShapeBoxes];   // WOOD_FENCES\n"
     "                const int shapeCount =\n"
     "                    (isFenceBlock(target.blockType) || isFenceGateBlock(target.blockType))\n"
     "                        ? blockShapeBoxes(world, target.blockType, target.block.x, target.block.y,\n"
     "                                          target.block.z, ShapeUse::Select, shapeBoxes)\n"
     "                        : 0;\n"
     "                if (shapeCount > 0) {\n" + OUTLINE_LOOP +
     "                } else if (target.blockType == Block::IronBars) {   // BARS_OUTLINE\n"),
    # form 2: only the door frame code
    ("                BlockBox partialBox{};   // DOOR_OUTLINE\n"
     "                if (partialBlockBox(target.blockType, partialBox)) {\n"
     "                    outline.drawBox(target.block, projection, view,\n"
     "                                    {partialBox.minX, partialBox.minY, partialBox.minZ},\n"
     "                                    {partialBox.maxX, partialBox.maxY, partialBox.maxZ});\n"
     "                } else {\n",
     "                BlockBox shapeBoxes[MaxShapeBoxes];   // DOOR_OUTLINE / WOOD_FENCES\n"
     "                const int shapeCount = blockShapeBoxes(world, target.blockType, target.block.x,\n"
     "                                                       target.block.y, target.block.z,\n"
     "                                                       ShapeUse::Select, shapeBoxes);\n"
     "                if (shapeCount > 0) {\n" + OUTLINE_LOOP +
     "                } else {\n"),
], "outline")

# ============================================================ Inventory.cpp
rep("Inventory.cpp",
    "        || isTrapdoorItemBlock(type)   // WOOD_DOORS: the north / closed trapdoor of every wood\n",
    "        || isTrapdoorItemBlock(type)   // WOOD_DOORS: the north / closed trapdoor of every wood\n"
    "        || isFenceBlock(type) || isFenceGateItemBlock(type)   // WOOD_FENCES\n", "isValidBlock")
fence_names = ", ".join(f'"{d} Fence"' for _, d, _, _ in WOODS)
gate_names = ", ".join(f'"{d} Fence Gate"' for _, d, _, _ in WOODS)
rep("Inventory.cpp", "const char* blockDisplayName(Block block) {\n",
    "namespace {\n"
    "// WOOD_FENCES\n"
    f"constexpr const char* WoodFenceNames[FenceWoodCount] = {{{fence_names}}};\n"
    f"constexpr const char* WoodFenceGateNames[FenceWoodCount] = {{{gate_names}}};\n"
    "}\n\n"
    "const char* blockDisplayName(Block block) {\n"
    "    if (isFenceBlock(block)) return WoodFenceNames[fenceWoodType(block)];   // WOOD_FENCES\n"
    "    if (isFenceGateBlock(block)) return WoodFenceGateNames[fenceGateWoodType(block)];\n",
    "blockDisplayName")

# ============================================================ SoundManager.cpp / Tools.cpp
rep("SoundManager.cpp",
    "bool soundCategoryForBlock(Block block, SoundCategory& category) {\n",
    "bool soundCategoryForBlock(Block block, SoundCategory& category) {\n"
    "    if (isFenceBlock(block) || isFenceGateBlock(block)) {   // WOOD_FENCES\n"
    "        category = SoundCategory::Wood;\n"
    "        return true;\n"
    "    }\n", "sounds")
rep("Tools.cpp",
    "        || isOakDoorBlock(block) || isOakTrapdoorBlock(block)) {\n        return BlockCategory::Wood;\n",
    "        || isOakDoorBlock(block) || isOakTrapdoorBlock(block)\n"
    "        || isFenceBlock(block) || isFenceGateBlock(block)) {   // WOOD_FENCES\n"
    "        return BlockCategory::Wood;\n", "tool category")
rep("Tools.cpp",
    "    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) return 3.0f;\n",
    "    if (isOakDoorBlock(block) || isOakTrapdoorBlock(block)) return 3.0f;\n"
    "    if (isFenceBlock(block) || isFenceGateBlock(block)) return 2.0f;   // WOOD_FENCES\n", "hardness")

# ============================================================ Crafting.hpp / Crafting.cpp / RecipeBook.cpp
RECIPE_IDS = [f"{p}Fence" for p, _, _, _ in WOODS] + [f"{p}FenceGate" for p, _, _, _ in WOODS]
rep("Crafting.hpp", "\nCount\n};",
    "\n    // WOOD_FENCES\n" + join_lines(RECIPE_IDS, 4) + ",\nCount\n};", "recipe ids")


def planks_ingredient(item, exact, quantity):
    return "{Block::Air, CraftItem::%s, %d%s}" % (item, quantity, ", true" if exact else "")


recipes = []
for p, d, item, exact in WOODS:
    recipes.append(
        f'    {{CraftRecipeId::{p}Fence, "{d} Fence",\n'
        f'     {planks_ingredient(item, exact, 4)}, {{Block::Air, CraftItem::Stick, 2}},\n'
        f'     CraftItem::None, ToolType::None, 3, ArmorType::None, {{}}, Block::{p}Fence}}')
for p, d, item, exact in WOODS:
    recipes.append(
        f'    {{CraftRecipeId::{p}FenceGate, "{d} Fence Gate",\n'
        f'     {planks_ingredient(item, exact, 2)}, {{Block::Air, CraftItem::Stick, 4}},\n'
        f'     CraftItem::None, ToolType::None, 1, ArmorType::None, {{}}, Block::{p}FenceGateNorthClosed}}')
append_table("Crafting.cpp",
             r"constexpr std::array<CraftRecipe, static_cast<std::size_t>\(CraftRecipeId::Count\)> Recipes\{\{",
             ",\n".join(recipes), "recipe table")

patterns = []
for p, d, item, exact in WOODS:
    w = PLANKS_PATTERN[p]
    patterns.append(f"    {{3, 2, false, true, {{{w}, Stick, {w}, {w}, Stick, {w}}}}}")
for p, d, item, exact in WOODS:
    w = PLANKS_PATTERN[p]
    patterns.append(f"    {{3, 2, false, true, {{Stick, {w}, Stick, Stick, {w}, Stick}}}}")
append_table("Crafting.cpp",
             r"constexpr std::array<CraftPattern, static_cast<std::size_t>\(CraftRecipeId::Count\)> Patterns\{\{",
             ",\n".join(patterns), "pattern table")
rep("RecipeBook.cpp", "    case CraftRecipeId::PoplarTrapdoor:\n",
    "    case CraftRecipeId::PoplarTrapdoor:\n"
    + "".join(f"    case CraftRecipeId::{n}:   // WOOD_FENCES\n" for n in RECIPE_IDS), "recipe tab")

# ============================================================ TextureAtlas.cpp / layout
rep("TextureAtlas.cpp", "namespace {\n\nbool copyAtlasTile(",
    "static_assert(static_cast<int>(TextureTile::AcaciaPlanks)\n"
    "                  < TextureAtlasLayout::BlockColumns * TextureAtlasLayout::BlockRows,\n"
    "              \"Fence planks block textures exceed the block atlas\");   // WOOD_FENCES\n\n"
    "namespace {\n\nbool copyAtlasTile(", "atlas assert")
rep("TextureAtlas.cpp", "    return true;\n}\n\nbool patchUiAtlas(",
    '''    // WOOD_FENCES: block tiles for the planks of Oak, Jungle and Acacia (fences and gates).
    // A missing file only leaves its tile empty.
    constexpr const char* fencePlanks[] = {"oak_planks.png", "jungle_planks.png",
                                           "acacia_planks.png"};
    for (std::size_t index = 0; index < std::size(fencePlanks); ++index) {
        LoadedImage tile;
        const std::filesystem::path path = directory / fencePlanks[index];
        if (!loadPngRgba(path.string(), tile)
            || tile.width != TextureAtlasLayout::BlockTileSize
            || tile.height != TextureAtlasLayout::BlockTileSize
            || !copyAtlasTile(atlas, tile,
                              static_cast<int>(TextureTile::OakPlanks) + static_cast<int>(index),
                              TextureAtlasLayout::BlockTileSize,
                              TextureAtlasLayout::BlockPadding,
                              TextureAtlasLayout::BlockColumns)) {
            std::cerr << "Could not add planks block texture '" << path << "'\\n";
        }
    }
    return true;
}

bool patchUiAtlas(''', "atlas patch")

# the atlas needs a row for every tile (plus one spare, like apply_wood_doors.py)
layout = get("TextureAtlasLayout.hpp")
m = re.search(r"constexpr int BlockRows = (\d+);", layout)
cols = re.search(r"constexpr int BlockColumns = (\d+);", layout)
if not m or not cols:
    fail("TextureAtlasLayout.hpp", "rows", "BlockRows / BlockColumns not found")
else:
    tile_count = count_enumerators(get("Chunk.hpp"), r"enum class TextureTile : int \{")
    needed = -(-tile_count // int(cols.group(1))) + 1
    if int(m.group(1)) < needed:
        put("TextureAtlasLayout.hpp", layout.replace(m.group(0), f"constexpr int BlockRows = {needed};   // WOOD_FENCES"))
    else:
        put("TextureAtlasLayout.hpp", layout.replace(
            m.group(0), m.group(0) + "   // WOOD_FENCES: enough rows for the new tiles"))

# ============================================================ Player.cpp (collision)
rep("Player.cpp", '#include "DoorShape.hpp"   // DOOR_COLLISION\n',
    '#include "DoorShape.hpp"   // DOOR_COLLISION\n#include "BlockShapes.hpp"   // WOOD_FENCES\n', "include")
NEW_PLAYER_HELPERS = r'''// DOOR_COLLISION / WOOD_FENCES: doors, trapdoors, fences and fence gates fill only their boxes
// (see BlockShapes.hpp), not the whole cell. A box can be taller than its cell (a fence is 1.5
// high), so the cell under the player's box is looked at too.
int boardBoxesAt(const World& world, int x, int y, int z, SolidBox* boxes) {
    Block block = Block::Air;
    if (!world.tryGetBlockAtWorld(x, y, z, block) || !isShapedBlock(block)) return 0;
    BlockBox local[MaxShapeBoxes];
    const int count = blockShapeBoxes(world, block, x, y, z, ShapeUse::Collide, local);
    for (int index = 0; index < count; ++index) {
        boxes[index] = {static_cast<float>(x) + local[index].minX,
                        static_cast<float>(x) + local[index].maxX,
                        static_cast<float>(y) + local[index].minY,
                        static_cast<float>(y) + local[index].maxY,
                        static_cast<float>(z) + local[index].minZ,
                        static_cast<float>(z) + local[index].maxZ};
    }
    return count;
}

// A whole-cell obstacle. Shaped blocks are left out: their boxes are tested one by one.
bool isFullSolid(const World& world, int x, int y, int z) {
    if (!world.isSolidAtBlock(x, y, z)) return false;
    Block block = Block::Air;
    return !(world.tryGetBlockAtWorld(x, y, z, block) && isShapedBlock(block));
}

bool boxOverlapsPlayer(const SolidBox& box, Vec3 feet, float halfWidth, float height) {
    return feet.x + halfWidth - CollisionEpsilon > box.minX
        && feet.x - halfWidth + CollisionEpsilon < box.maxX
        && feet.y + height - CollisionEpsilon > box.minY
        && feet.y + CollisionEpsilon < box.maxY
        && feet.z + halfWidth - CollisionEpsilon > box.minZ
        && feet.z - halfWidth + CollisionEpsilon < box.maxZ;
}

bool touchesDoorBoard(const World& world, Vec3 feet, float halfWidth, float height) {
    const int minX = static_cast<int>(std::floor(feet.x - halfWidth + CollisionEpsilon));
    const int maxX = static_cast<int>(std::floor(feet.x + halfWidth - CollisionEpsilon));
    const int minY = static_cast<int>(std::floor(feet.y + CollisionEpsilon));
    const int maxY = static_cast<int>(std::floor(feet.y + height - CollisionEpsilon));
    const int minZ = static_cast<int>(std::floor(feet.z - halfWidth + CollisionEpsilon));
    const int maxZ = static_cast<int>(std::floor(feet.z + halfWidth - CollisionEpsilon));
    for (int x = minX; x <= maxX; ++x) {
        for (int z = minZ; z <= maxZ; ++z) {
            for (int y = minY - 1; y <= maxY; ++y) {
                SolidBox boxes[MaxShapeBoxes];
                const int count = boardBoxesAt(world, x, y, z, boxes);
                for (int index = 0; index < count; ++index) {
                    if (boxOverlapsPlayer(boxes[index], feet, halfWidth, height)) return true;
                }
            }
        }
    }
    return false;
}

'''
rep_between("Player.cpp",
            "// DOOR_COLLISION: a door or a trapdoor fills only its board (see DoorShape.hpp), not the whole\n",
            "// Where the player comes to rest after a vertical move into something solid:",
            NEW_PLAYER_HELPERS, "player helpers")
NEW_REST = r'''    // DOOR_COLLISION / WOOD_FENCES: rest on the top (falling) or under the bottom (rising) of a
    // box. Every box that the player's box covers counts, also the ones of the cell below.
    if (withPointed) {
        const int boardMinY = static_cast<int>(std::floor(candidate.y + CollisionEpsilon)) - 1;
        const int boardMaxY = static_cast<int>(std::floor(candidate.y + height - CollisionEpsilon));
        for (int x = minX; x <= maxX; ++x) {
            for (int z = minZ; z <= maxZ; ++z) {
                for (int y = boardMinY; y <= boardMaxY; ++y) {
                    SolidBox boxes[MaxShapeBoxes];
                    const int count = boardBoxesAt(world, x, y, z, boxes);
                    for (int index = 0; index < count; ++index) {
                        if (!boxOverlapsPlayer(boxes[index], candidate, halfWidth, height)) continue;
                        const float edge = falling ? boxes[index].maxY : boxes[index].minY - height;
                        best = found ? (falling ? std::max(best, edge) : std::min(best, edge)) : edge;
                        found = true;
                    }
                }
            }
        }
    }
'''
rep_between("Player.cpp",
            "    // DOOR_COLLISION: rest on the top (falling) or under the bottom (rising) of a door board.\n",
            "    return best;\n}\n", NEW_REST, "player rest")

# ============================================================ BlockRaycast.cpp (selection)
rep("BlockRaycast.cpp", '#include "DoorShape.hpp"   // DOOR_RAYCAST\n',
    '#include "DoorShape.hpp"   // DOOR_RAYCAST\n#include "BlockShapes.hpp"   // WOOD_FENCES\n', "include")
rep("BlockRaycast.cpp", "    BlockBox partialBox{};   // DOOR_RAYCAST\n",
    "    BlockBox shapeBoxes[MaxShapeBoxes];   // DOOR_RAYCAST / WOOD_FENCES\n    int shapeCount = 0;\n",
    "raycast variables")
NEW_RAY = r'''        } else if ((shapeCount = blockShapeBoxes(world, block, voxelX, voxelY, voxelZ,
                                                 ShapeUse::Select, shapeBoxes)) > 0) {
            // DOOR_RAYCAST / WOOD_FENCES: a door, trapdoor, fence or gate fills only part of its
            // cell: the ray goes on if it misses every box, and the nearest box is the hit.
            float bestDistance = infinity;
            BlockFace bestFace = enteredFace;
            for (int index = 0; index < shapeCount; ++index) {
                float boxDistance = 0.0f;
                BlockFace boxFace = enteredFace;
                if (hitsBox(origin, direction, voxelX, voxelY, voxelZ, shapeBoxes[index],
                            maxDistance, boxDistance, boxFace)
                    && boxDistance < bestDistance) {
                    bestDistance = boxDistance;
                    bestFace = boxFace;
                }
            }
            if (bestDistance < infinity) {
                hit = {{voxelX, voxelY, voxelZ},
                       neighbourOutside(voxelX, voxelY, voxelZ, bestFace),
                       bestFace, block, bestDistance};
                return true;
            }
'''
rep_between("BlockRaycast.cpp", "        } else if (partialBlockBox(block, partialBox)) {   // DOOR_RAYCAST\n",
            "        } else if (block != Block::Air && !isAnyWater(block)) {   // WATER_GEN\n",
            NEW_RAY, "raycast branch")

# ============================================================ done: check, then write
if failures:
    print("NOTHING WAS CHANGED. These places were not found as expected:\n")
    for line in failures:
        print("  " + line)
    print("\nSend me the lines around them and I will adjust the script.")
    sys.exit(1)

for name, text in files.items():
    path = src / name
    shutil.copyfile(path, str(path) + ".before_wood_fences")
    path.write_text(text, encoding="utf-8")
for name, text in new_files.items():
    (src / name).write_text(text, encoding="utf-8")
print("Done. Patched: " + ", ".join(sorted(files)))
print("New files: " + ", ".join(sorted(new_files)))
print("Backups: <file>.before_wood_fences")
print("Fences: 13 ids (one per wood). Fence gates: 104 ids. New tiles: OakPlanks, JunglePlanks, AcaciaPlanks.")
