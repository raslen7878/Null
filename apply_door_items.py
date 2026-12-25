#!/usr/bin/env python3
"""DOOR_ITEMS: the trapdoor looks like a trapdoor in the inventory and on the ground.

Run from the project root:  python3 apply_door_items.py
  - src/InventoryUI.cpp : the trapdoor icon is a thin isometric slab (was a flat square)
  - src/DroppedItems.cpp: a dropped trapdoor is a thin slab (was a full cube)
Backups: <file>.before_door_items
"""
import shutil
import sys

INV = "src/InventoryUI.cpp"
DROP = "src/DroppedItems.cpp"


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


def write(path, text):
    shutil.copyfile(path, path + ".before_door_items")
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


# ---------------------------------------------------------------- InventoryUI.cpp
inv = read(INV)
if "DOOR_ITEMS" in inv:
    sys.exit("InventoryUI.cpp: already applied")
fn = inv.find("void InventoryUI::addBlockIcon(")
a = inv.find("    if (isOakTrapdoorBlock(block)) {", fn)
b = inv.find("    if (isPointedDripstone(block)) {", a)
if fn < 0 or a < 0 or b < 0:
    sys.exit("InventoryUI.cpp: trapdoor icon code not found - nothing changed")

NEW_ICON = '''    if (isOakTrapdoorBlock(block)) {   // DOOR_ITEMS: a thin slab, 3/16 of a block high
        constexpr float slab = 0.1875f;
        const AtlasUvRect r = TextureAtlasLayout::blockTileUv(
            static_cast<int>(Chunk::textureForBlock(block, 0)));
        IsoGeometry g = IsoGeometry::make(x, y, size);
        // Keep the slab in the middle of the slot: the cube is 'h' high, the slab only 'h * slab'.
        const float shift = g.h * (1.0f - slab) * 0.5f;
        g.t.y += shift;
        g.r.y += shift;
        g.b.y += shift;
        g.l.y += shift;
        g.h *= slab;
        const Uv topUv{r.u0, r.vTop, r.u1, r.vBottom};
        const Uv sideUv{r.u0, r.vTop, r.u1, r.vTop + (r.vBottom - r.vTop) * slab};
        appendTop(blockVertices, g, topUv, iconAlpha, 1.0f, 1.0f, 1.0f, true);
        appendLeft(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, sideUv, iconAlpha,
                   1.0f, 1.0f, 1.0f, true);
        appendRight(blockVertices, g, 0.0f, 1.0f, 0.0f, 1.0f, sideUv, iconAlpha,
                    1.0f, 1.0f, 1.0f, true);
        return;
    }
'''
write(INV, inv[:a] + NEW_ICON + inv[b:])
print("InventoryUI.cpp: done")

# ---------------------------------------------------------------- DroppedItems.cpp
drop = read(DROP)
OLD = '''        const Block block = static_cast<Block>(blockId);
        for (int face = 0; face < 6; ++face) {
            const TextureTile tile = Chunk::textureForBlock(block, face);
            const int tileIndex = static_cast<int>(tile);
            const AtlasUvRect uvRect = TextureAtlasLayout::blockTileUv(tileIndex);
            for (int index : triangleOrder) {
                vertices.insert(vertices.end(), {
                    corners[face][index][0], corners[face][index][1], corners[face][index][2],
                    uv[index][0] == 0.0f ? uvRect.u0 : uvRect.u1,
                    uv[index][1] == 0.0f ? uvRect.vBottom : uvRect.vTop
                });
            }
        }
'''
NEW = '''        const Block block = static_cast<Block>(blockId);
        // DOOR_ITEMS: a dropped trapdoor is a thin slab, not a cube.
        const float slabHeight = isOakTrapdoorBlock(block) ? 0.1875f : 1.0f;
        for (int face = 0; face < 6; ++face) {
            const TextureTile tile = Chunk::textureForBlock(block, face);
            const int tileIndex = static_cast<int>(tile);
            const AtlasUvRect uvRect = TextureAtlasLayout::blockTileUv(tileIndex);
            const bool sideFace = face != 2 && face != 3;
            for (int index : triangleOrder) {
                float v = uv[index][1] == 0.0f ? uvRect.vBottom : uvRect.vTop;
                if (sideFace && slabHeight < 1.0f && uv[index][1] != 0.0f) {
                    v = uvRect.vBottom + (uvRect.vTop - uvRect.vBottom) * slabHeight;
                }
                vertices.insert(vertices.end(), {
                    corners[face][index][0], corners[face][index][1] * slabHeight,
                    corners[face][index][2],
                    uv[index][0] == 0.0f ? uvRect.u0 : uvRect.u1,
                    v
                });
            }
        }
'''
if "DOOR_ITEMS" in drop:
    sys.exit("DroppedItems.cpp: already applied")
if drop.count(OLD) != 1:
    sys.exit("DroppedItems.cpp: block model code not found exactly once - nothing changed")
write(DROP, drop.replace(OLD, NEW))
print("DroppedItems.cpp: done")
