#!/usr/bin/env python3
"""DOOR_OUTLINE: the black selection frame follows the real shape of a door / trapdoor.

Before, the frame was always a full block, so a thin door looked like it floated inside a cube.
Run from the project root:  python3 apply_door_outline.py

  - new file  src/DoorShape.hpp   where the board of a door / trapdoor sits in its block
  - src/BlockOutline.hpp / .cpp   new BlockOutline::drawBox(...) for any box inside a block
  - src/main.cpp                  uses drawBox for doors and trapdoors

Backups: <file>.before_door_outline (the new header has none)
"""
import os
import shutil
import sys

DOOR_SHAPE = r'''#pragma once
// DOOR_OUTLINE: where the board of an oak door / trapdoor sits inside its block (0..1 on each
// axis). The numbers are the same as in Chunk::addOakDoor / Chunk::addOakTrapdoor (Chunk.cpp).
#include "Chunk.hpp"

struct BlockBox {
    float minX, minY, minZ;
    float maxX, maxY, maxZ;
};

constexpr float DoorBoardThickness = 3.0f / 16.0f;

// facing: 0 = placed looking north (-z), 1 = east (+x), 2 = south (+z), 3 = west (-x).
// Closed: on the near edge. Open: swung 90 degrees round the left hinge.
inline BlockBox oakDoorBox(int facing, bool open) {
    const float T = DoorBoardThickness;
    BlockBox box{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
    if (!open) {
        switch (facing & 3) {
            case 0: box.minZ = 1.0f - T; break;
            case 1: box.maxX = T;        break;
            case 2: box.maxZ = T;        break;
            default: box.minX = 1.0f - T; break;
        }
    } else {
        switch (facing & 3) {
            case 0: box.maxX = T;        break;
            case 1: box.maxZ = T;        break;
            case 2: box.minX = 1.0f - T; break;
            default: box.minZ = 1.0f - T; break;
        }
    }
    return box;
}

// Closed: a flat board on the bottom of the block. Open: stands on the far edge.
inline BlockBox oakTrapdoorBox(int facing, bool open) {
    const float T = DoorBoardThickness;
    BlockBox box{0.0f, 0.0f, 0.0f, 1.0f, 1.0f, 1.0f};
    if (!open) {
        box.maxY = T;
        return box;
    }
    switch (facing & 3) {
        case 0: box.maxZ = T;        break;
        case 1: box.minX = 1.0f - T; break;
        case 2: box.minZ = 1.0f - T; break;
        default: box.maxX = T;       break;
    }
    return box;
}

// True (and `box` filled in) for blocks that do not fill their whole cell.
inline bool partialBlockBox(Block block, BlockBox& box) {
    if (isOakDoorBlock(block)) {
        box = oakDoorBox(oakDoorFacing(block), isOakDoorOpen(block));
        return true;
    }
    if (isOakTrapdoorBlock(block)) {
        box = oakTrapdoorBox(oakTrapdoorFacing(block), isOakTrapdoorOpen(block));
        return true;
    }
    return false;
}
'''

DRAW_BOX_DECL = '''    // DOOR_OUTLINE: the frame of a box inside the block (`minimum` / `maximum` are 0..1 in the
    // block), e.g. the thin board of a door.
    void drawBox(const BlockPosition& block, const Mat4& projection, const Mat4& view,
                 Vec3 minimum, Vec3 maximum) const;
'''

DRAW_BOX_IMPL = '''
// DOOR_OUTLINE
void BlockOutline::drawBox(const BlockPosition& block, const Mat4& projection,
                           const Mat4& view, Vec3 minimum, Vec3 maximum) const {
    if (!isValid()) return;

    // The unit frame spans -edge .. 1 + edge (see the constructor). Stretch it so the frame
    // sits `edge` outside the box on every side, whatever the size of the box.
    constexpr float edge = 0.003f;
    const float scaleX = (maximum.x - minimum.x + 2.0f * edge) / (1.0f + 2.0f * edge);
    const float scaleY = (maximum.y - minimum.y + 2.0f * edge) / (1.0f + 2.0f * edge);
    const float scaleZ = (maximum.z - minimum.z + 2.0f * edge) / (1.0f + 2.0f * edge);
    Mat4 model{};
    model.value = {scaleX, 0.0f, 0.0f, 0.0f,
                   0.0f, scaleY, 0.0f, 0.0f,
                   0.0f, 0.0f, scaleZ, 0.0f,
                   static_cast<float>(block.x) + minimum.x - edge + edge * scaleX,
                   static_cast<float>(block.y) + minimum.y - edge + edge * scaleY,
                   static_cast<float>(block.z) + minimum.z - edge + edge * scaleZ,
                   1.0f};
    glUseProgram(program);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE,
                       view.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE,
                       model.value.data());
    glUniform3f(glGetUniformLocation(program, "outlineColor"), 0.0f, 0.0f, 0.0f);

    const GLboolean blendWasEnabled = glIsEnabled(GL_BLEND);
    glEnable(GL_BLEND);
    glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA);
    glBindVertexArray(vao);
    glLineWidth(2.0f);
    glDrawArrays(GL_LINES, 0, 24);
    glLineWidth(1.0f);
    if (blendWasEnabled == GL_FALSE) glDisable(GL_BLEND);
    glBindVertexArray(0);
}
'''

MAIN_OLD = '''            if (!inventoryOpen && hasTarget) {
                outline.draw(target.block, projection, view,
                             target.blockType == Block::SnowLayer ? 2.0f / 16.0f
                             : isBedBlock(target.blockType) ? 9.0f / 16.0f : 1.0f);
            }
'''
MAIN_NEW = '''            if (!inventoryOpen && hasTarget) {
                BlockBox partialBox{};   // DOOR_OUTLINE
                if (partialBlockBox(target.blockType, partialBox)) {
                    outline.drawBox(target.block, projection, view,
                                    {partialBox.minX, partialBox.minY, partialBox.minZ},
                                    {partialBox.maxX, partialBox.maxY, partialBox.maxZ});
                } else {
                    outline.draw(target.block, projection, view,
                                 target.blockType == Block::SnowLayer ? 2.0f / 16.0f
                                 : isBedBlock(target.blockType) ? 9.0f / 16.0f : 1.0f);
                }
            }
'''


def read(path):
    with open(path, encoding="utf-8") as f:
        return f.read()


HPP, CPP, MAIN, SHAPE = ("src/BlockOutline.hpp", "src/BlockOutline.cpp",
                         "src/main.cpp", "src/DoorShape.hpp")
hpp, cpp, main = read(HPP), read(CPP), read(MAIN)
if "DOOR_OUTLINE" in hpp or "DOOR_OUTLINE" in cpp or "DOOR_OUTLINE" in main:
    sys.exit("Already applied")

# check everything BEFORE writing anything
anchor = "              float height = 1.0f) const;\n"
if hpp.count(anchor) != 1:
    sys.exit("BlockOutline.hpp: draw() declaration not found - nothing changed")
if main.count(MAIN_OLD) != 1:
    sys.exit("main.cpp: outline.draw call not found exactly once - nothing changed")
include_line = '#include "BlockOutline.hpp"\n'
if main.count(include_line) != 1:
    sys.exit("main.cpp: BlockOutline include not found - nothing changed")

for path in (HPP, CPP, MAIN):
    shutil.copyfile(path, path + ".before_door_outline")
with open(HPP, "w", encoding="utf-8") as f:
    f.write(hpp.replace(anchor, anchor + "\n" + DRAW_BOX_DECL))
with open(CPP, "w", encoding="utf-8") as f:
    f.write(cpp.rstrip("\n") + "\n" + DRAW_BOX_IMPL)
with open(MAIN, "w", encoding="utf-8") as f:
    f.write(main.replace(include_line, include_line + '#include "DoorShape.hpp"   // DOOR_OUTLINE\n')
                .replace(MAIN_OLD, MAIN_NEW))
with open(SHAPE, "w", encoding="utf-8") as f:
    f.write(DOOR_SHAPE)
print("Done. New file: src/DoorShape.hpp. Backups: *.before_door_outline")
