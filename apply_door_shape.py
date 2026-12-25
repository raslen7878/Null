#!/usr/bin/env python3
"""DOOR_SHAPE: real door / trapdoor shapes (3/16 thick boards, not flat planes).

Run from the project root:  python3 apply_door_shape.py
Replaces Chunk::addOakDoor and Chunk::addOakTrapdoor in src/Chunk.cpp.
A backup is saved as src/Chunk.cpp.before_door_shape
"""
import re
import shutil
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "src/Chunk.cpp"

NEW_CODE = r'''// DOOR_SHAPE: a box inside one block (x0..x1, y0..y1, z0..z1, each from 0 to 1) with all six
// faces. Every vertex takes its texture coordinate from where it sits in the block, so a thin
// board shows the whole tile on its two big faces and only a thin strip on its edges.
static void addTextureBox(std::vector<float>& vertices, int worldX, int y, int worldZ,
                          float x0, float y0, float z0, float x1, float y1, float z1,
                          TextureTile tile, float light) {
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
    const float lo[3] = {x0, y0, z0};
    const float hi[3] = {x1, y1, z1};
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
            vertices.insert(vertices.end(), {
                static_cast<float>(worldX) + p[0],
                static_cast<float>(y) + p[1],
                static_cast<float>(worldZ) + p[2],
                uv.u0 + (uv.u1 - uv.u0) * tu,
                uv.vBottom + (uv.vTop - uv.vBottom) * tv,
                light,
                WhiteTint[corner][0], WhiteTint[corner][1],
                WhiteTint[corner][2], WhiteTint[corner][3]
            });
        }
    }
}

// facing: 0 = placed looking north (-z), 1 = east (+x), 2 = south (+z), 3 = west (-x).
// Closed: the board sits on the near edge (the side the player stands on).
// Open: it swings 90 degrees around the left hinge, like Minecraft.
void Chunk::addOakDoor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                       TextureTile tile, float light, int facing, bool open) {
    constexpr float T = 0.1875f;   // 3/16 of a block
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    if (!open) {
        switch (facing & 3) {
            case 0: z0 = 1.0f - T; break;
            case 1: x1 = T;        break;
            case 2: z1 = T;        break;
            default: x0 = 1.0f - T; break;
        }
    } else {
        switch (facing & 3) {
            case 0: x1 = T;        break;
            case 1: z1 = T;        break;
            case 2: x0 = 1.0f - T; break;
            default: z0 = 1.0f - T; break;
        }
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1, tile, light);
}

// Closed: a flat board on the bottom of the block. Open: it stands up on the far edge
// (the side the player was looking at when placing it).
void Chunk::addOakTrapdoor(std::vector<float>& vertices, int worldX, int y, int worldZ,
                           TextureTile tile, float light, int facing, bool open) {
    constexpr float T = 0.1875f;
    if (!open) {
        addTextureBox(vertices, worldX, y, worldZ, 0.0f, 0.0f, 0.0f, 1.0f, T, 1.0f,
                      tile, light);
        return;
    }
    float x0 = 0.0f, x1 = 1.0f, z0 = 0.0f, z1 = 1.0f;
    switch (facing & 3) {
        case 0: z1 = T;        break;
        case 1: x0 = 1.0f - T; break;
        case 2: z0 = 1.0f - T; break;
        default: x1 = T;       break;
    }
    addTextureBox(vertices, worldX, y, worldZ, x0, 0.0f, z0, x1, 1.0f, z1, tile, light);
}

'''

source = open(PATH, encoding="utf-8").read()
if "DOOR_SHAPE" in source:
    sys.exit("Already applied (DOOR_SHAPE found in %s)" % PATH)

start = source.find("void Chunk::addOakDoor(")
end = source.find("// Two crossed quads, visible from both sides")
if start < 0 or end < 0 or end < start:
    sys.exit("Could not find addOakDoor / addPlant in %s - nothing changed" % PATH)

shutil.copyfile(PATH, PATH + ".before_door_shape")
open(PATH, "w", encoding="utf-8").write(source[:start] + NEW_CODE + source[end:])
print("Done. Backup: %s.before_door_shape" % PATH)
