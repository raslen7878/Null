#!/usr/bin/env python3
"""WOOD_FENCE_MODELS: fences and fence gates look like Minecraft's in the inventory, the hand and on the ground.

Run from the project root, after apply_wood_fences.py and apply_fence_items.py:
    python3 apply_fence_models.py [root]

The flat icons of apply_fence_items.py looked wrong (a big blob in the hand, a tilted drawing in
the slots). Now the three places draw the real shape, like Minecraft does:
  * inventory: an isometric fence post with a rail on each side / a closed gate, with the planks
    texture of the wood (same boxes as in the world, src/FenceShape.hpp)
  * hand and on the ground: the same boxes in 3D
The sprites and the sounds of apply_fence_items.py stay (the gate sounds are still used).
Nothing is written unless every anchor is found. Backups: <file>.before_fence_models
"""
import re
import shutil
import sys
from pathlib import Path

MARK = "WOOD_FENCE_MODELS"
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




# ============================================================ FenceIcons.hpp: the boxes of the items
rep("FenceIcons.hpp", '#include "TextureAtlas.hpp"\n',
    '#include "TextureAtlas.hpp"\n#include "FenceShape.hpp"   // WOOD_FENCE_MODELS\n', "include")
put("FenceIcons.hpp", get("FenceIcons.hpp") + r'''
// WOOD_FENCE_MODELS: the 3D shape of the fence / gate item (inventory, hand, ground), in block
// units 0..1: a post with a rail on the east and the west side, or the closed gate.
inline int fenceItemBoxes(Block block, BlockBox* out) {
    if (isFenceBlock(block)) return fenceVisualBoxes(2 | 8, out);
    if (isFenceGateItemBlock(block)) return gateVisualBoxes(0, false, out);
    return 0;
}

// Texture coordinates (0..1 inside the tile) of a point p (block units) on face `face`, the same
// mapping as Chunk::addTextureBox, so the item looks like the block in the world.
inline void fenceBoxFaceUv(int face, const float p[3], float& tu, float& tv) {
    switch (face) {
        case 0: tu = p[2];        tv = p[1];        break;
        case 1: tu = 1.0f - p[2]; tv = p[1];        break;
        case 2: tu = p[0];        tv = 1.0f - p[2]; break;
        case 3: tu = p[0];        tv = p[2];        break;
        case 4: tu = 1.0f - p[0]; tv = p[1];        break;
        default: tu = p[0];       tv = p[1];        break;
    }
}
''')

# ============================================================ inventory: isometric boxes
rep("InventoryUI.cpp", '#include "FenceIcons.hpp"   // WOOD_FENCE_ITEMS\n',
    '#include "FenceIcons.hpp"   // WOOD_FENCE_ITEMS\n#include <algorithm>\n', "include")
ISO_ICON = r'''
// WOOD_FENCE_MODELS: a box inside the unit cube drawn by `cube` (x, y, z in 0..1).
IsoGeometry isoBox(const IsoGeometry& cube, float x0, float y0, float z0, float x1, float y1,
                   float z1) {
    const auto point = [&cube](float x, float y, float z) {
        return Pt{cube.t.x + x * (cube.r.x - cube.t.x) + z * (cube.l.x - cube.t.x),
                  cube.t.y + x * (cube.r.y - cube.t.y) + z * (cube.l.y - cube.t.y)
                      + (1.0f - y) * cube.h};
    };
    return {point(x0, y1, z0), point(x1, y1, z0), point(x1, y1, z1), point(x0, y1, z1),
            (y1 - y0) * cube.h};
}

// The isometric icon of a fence or a fence gate: the same boxes as in the world, drawn back to
// front, with the planks texture of the wood.
void appendFenceIcon(std::vector<float>& out, const IsoGeometry& cube, Block block, float alpha) {
    BlockBox boxes[MaxShapeBoxes];
    const int count = fenceItemBoxes(block, boxes);
    std::sort(boxes, boxes + count, [](const BlockBox& a, const BlockBox& b) {
        const float da = a.minX + a.maxX + a.minZ + a.maxZ;
        const float db = b.minX + b.maxX + b.minZ + b.maxZ;
        return da != db ? da < db : a.minY < b.minY;
    });
    const AtlasUvRect tile = TextureAtlasLayout::blockTileUv(
        static_cast<int>(Chunk::textureForBlock(block, 0)));
    const auto acrossU = [&tile](float t) { return tile.u0 + (tile.u1 - tile.u0) * t; };
    const auto fromTopV = [&tile](float t) { return tile.vTop + (tile.vBottom - tile.vTop) * t; };
    const auto heightV = [&tile](float y) {
        return tile.vBottom + (tile.vTop - tile.vBottom) * y;
    };
    for (int index = 0; index < count; ++index) {
        const BlockBox& b = boxes[index];
        const IsoGeometry g = isoBox(cube, b.minX, b.minY, b.minZ, b.maxX, b.maxY, b.maxZ);
        appendTop(out, g, Uv{acrossU(b.minX), fromTopV(b.minZ), acrossU(b.maxX), fromTopV(b.maxZ)},
                  alpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(out, g, 0.0f, 1.0f, 0.0f, 1.0f,
                   Uv{acrossU(b.minX), heightV(b.maxY), acrossU(b.maxX), heightV(b.minY)},
                   alpha, 1.0f, 1.0f, 1.0f, true);
        appendRight(out, g, 0.0f, 1.0f, 0.0f, 1.0f,
                    Uv{acrossU(1.0f - b.maxZ), heightV(b.maxY), acrossU(1.0f - b.minZ),
                       heightV(b.minY)},
                    alpha, 1.0f, 1.0f, 1.0f, true);
    }
}
'''
rep("InventoryUI.cpp",
    "    appendPoly(out, p, uv, red * RightShade, green * RightShade, blue * RightShade,\n"
    "               alpha, textured);\n}\n",
    "    appendPoly(out, p, uv, red * RightShade, green * RightShade, blue * RightShade,\n"
    "               alpha, textured);\n}\n" + ISO_ICON, "iso functions")
rep("InventoryUI.cpp",
    "    if (const int fenceTile = fenceItemUiTile(block); fenceTile >= 0) {   // WOOD_FENCE_ITEMS\n"
    "        // Fences and gates are flat icons, like the doors.\n"
    "        const AtlasUvRect r = TextureAtlasLayout::uiTileUv(fenceTile);\n"
    "        addQuad(x, y, size, size, 1.0f, 1.0f, 1.0f, iconAlpha, true,\n"
    "                r.u0, r.vTop, r.u1, r.vBottom);\n"
    "        return;\n"
    "    }\n",
    "    if (fenceItemIndex(block) >= 0) {   // WOOD_FENCE_MODELS: a 3D fence / gate, like Minecraft\n"
    "        // The shape is slimmer than a cube, so it is drawn a bit bigger to fill the slot.\n"
    "        appendFenceIcon(blockVertices,\n"
    "                        IsoGeometry::make(x - size * 0.175f, y - size * 0.175f, size * 1.35f),\n"
    "                        block, iconAlpha);\n"
    "        return;\n"
    "    }\n", "addBlockIcon")

# ============================================================ hand: 3D boxes
rep("HandRenderer.hpp",
    "        if (fenceItemIndex(stack.type) >= 0) return Block::Air;   // WOOD_FENCE_ITEMS: flat icon\n",
    "", "blockForItem")
rep("HandRenderer.hpp",
    "        if (!stack.isTool() && !stack.isArmor() && !stack.isCraftItem()) {   // WOOD_FENCE_ITEMS\n"
    "            return fenceItemUiTile(stack.type);\n"
    "        }\n", "", "uiTileForItem")
rep("HandRenderer.hpp",
    "            call.kind = Kind::Block;\n            appendHeldBlock(call.vertices, block);\n",
    "            call.kind = Kind::Block;\n"
    "            if (fenceItemIndex(block) >= 0) appendHeldFence(call.vertices, block);   // WOOD_FENCE_MODELS\n"
    "            else appendHeldBlock(call.vertices, block);\n", "call")
HELD = r'''    // WOOD_FENCE_MODELS: a held fence is a post with a rail on each side, a held gate is the
    // closed gate (boxes from FenceShape.hpp), with the planks texture of the wood.
    static void appendHeldFence(std::vector<float>& out, Block block) {
        constexpr int order[6] = {0, 1, 2, 2, 3, 0};
        constexpr float faceShade[6] = {0.6f, 0.6f, 1.0f, 0.5f, 0.8f, 0.8f};
        const float tint[4] = {1.0f, 1.0f, 1.0f, 0.0f};
        BlockBox boxes[MaxShapeBoxes];
        const int count = fenceItemBoxes(block, boxes);
        const AtlasUvRect uv = TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(block, 0)));
        for (int boxIndex = 0; boxIndex < count; ++boxIndex) {
            const BlockBox& b = boxes[boxIndex];
            const float lo[3] = {b.minX, b.minY, b.minZ};
            const float hi[3] = {b.maxX, b.maxY, b.maxZ};
            for (int face = 0; face < 6; ++face) {
                for (int index : order) {
                    float p[3];
                    for (int axis = 0; axis < 3; ++axis) {
                        p[axis] = Chunk::FaceCornerOffsets[face][index][axis] > 0.5f
                            ? hi[axis] : lo[axis];
                    }
                    float tu = 0.0f;
                    float tv = 0.0f;
                    fenceBoxFaceUv(face, p, tu, tv);
                    const float position[3] = {p[0] - 0.5f, p[1] - 0.5f, p[2] - 0.5f};
                    pushVertex(out, position, uv.u0 + (uv.u1 - uv.u0) * tu,
                               uv.vBottom + (uv.vTop - uv.vBottom) * tv, tint, faceShade[face]);
                }
            }
        }
    }

'''
rep("HandRenderer.hpp", "    static void appendHeldBlock(std::vector<float>& out, Block block) {\n",
    HELD + "    static void appendHeldBlock(std::vector<float>& out, Block block) {\n", "held function")

# ============================================================ ground: 3D boxes, drop the sprite models
rep("DroppedItems.hpp",
    "    std::array<VoxelModel, FenceItemCount> fenceVoxels{};   // WOOD_FENCE_ITEMS\n", "", "member")
rep("DroppedItems.cpp",
    "    for (VoxelModel& model : fenceVoxels) release(model);   // WOOD_FENCE_ITEMS\n", "", "release")
rep("DroppedItems.cpp",
    "    // WOOD_FENCE_ITEMS: a dropped fence or gate is its flat icon from items/, as a slab of cubes.\n"
    "    // Poplar has no icon of its own yet: it takes the oak one.\n"
    "    for (int index = 0; index < FenceItemCount; ++index) {\n"
    "        const std::string name = fenceItemFileName(index);\n"
    "        std::vector<std::string> names{name};\n"
    '        if (name.rfind("poplar_", 0) == 0) {\n'
    '            names.push_back(index < FenceWoodCount ? "oak_fence" : "oak_fence_gate");\n'
    "        }\n"
    "        fromFiles(fenceVoxels[static_cast<std::size_t>(index)], names);\n"
    "    }\n", "", "build")
rep("DroppedItems.cpp",
    "    } else if (const int fenceIndex = fenceItemIndex(item.type); fenceIndex >= 0) {   // WOOD_FENCE_ITEMS\n"
    "        model = &fenceVoxels[static_cast<std::size_t>(fenceIndex)];\n    }\n",
    "    }\n", "voxelModelFor")
GROUND = r'''        if (fenceItemIndex(block) >= 0) {   // WOOD_FENCE_MODELS
            // A dropped fence or gate: the same boxes as in the hand, planks texture of its wood.
            vertices.clear();   // the cube built above is not wanted
            BlockBox boxes[MaxShapeBoxes];
            const int boxCount = fenceItemBoxes(block, boxes);
            const AtlasUvRect fenceUv = TextureAtlasLayout::blockTileUv(
                static_cast<int>(Chunk::textureForBlock(block, 0)));
            for (int boxIndex = 0; boxIndex < boxCount; ++boxIndex) {
                const BlockBox& b = boxes[boxIndex];
                const float lo[3] = {b.minX, b.minY, b.minZ};
                const float hi[3] = {b.maxX, b.maxY, b.maxZ};
                for (int face = 0; face < 6; ++face) {
                    for (int index : triangleOrder) {
                        float p[3];
                        for (int axis = 0; axis < 3; ++axis) {
                            p[axis] = Chunk::FaceCornerOffsets[face][index][axis] > 0.5f
                                ? hi[axis] : lo[axis];
                        }
                        float tu = 0.0f;
                        float tv = 0.0f;
                        fenceBoxFaceUv(face, p, tu, tv);
                        vertices.insert(vertices.end(), {
                            p[0] - 0.5f, p[1] - 0.5f, p[2] - 0.5f,
                            fenceUv.u0 + (fenceUv.u1 - fenceUv.u0) * tu,
                            fenceUv.vBottom + (fenceUv.vTop - fenceUv.vBottom) * tv
                        });
                    }
                }
            }
        }
'''
rep("DroppedItems.cpp", "        if (block == Block::IronChain) {   // BARS_CHAIN_FIX\n",
    GROUND + "        if (block == Block::IronChain) {   // BARS_CHAIN_FIX\n", "ground boxes")

# ============================================================ check, then write
if failures:
    print("NOTHING WAS CHANGED. These places were not found as expected:\n")
    for line in failures:
        print("  " + line)
    print("\nSend me the lines around them and I will adjust the script.")
    sys.exit(1)
for name, text in files.items():
    path = src / name
    shutil.copyfile(path, str(path) + ".before_fence_models")
    path.write_text(text, encoding="utf-8")
print("Done. Patched: " + ", ".join(sorted(files)))
print("Backups: <file>.before_fence_models")
