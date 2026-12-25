#!/usr/bin/env python3
"""Chest lid animation: the lid swings up while a chest is open and closes again.

While the animation runs the chest block is swapped (visually only, nothing is saved) for a
moving chest model. The chest's front is +Z, like the block's own front face.
Run from the project root:  python3 apply_chest_animation.py          (apply)
                            python3 apply_chest_animation.py --undo   (restore)
"""
import importlib.util
import re
import shutil
import sys
from pathlib import Path

ATLAS = Path("assets/textures/generate_atlas.py")
SOURCE = Path("assets/textures/entity/chest/normal.png")
COPY = Path("assets/textures/entity/chest/normal_anim.png")

HEADER = r'''#pragma once
// CHEST_ANIMATION: a chest whose lid opens and closes. Header only.
#include "World.hpp"
#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <memory>
#include <vector>

class ChestAnimation {
  public:
    static constexpr float OpenSeconds = 0.35f;
    static constexpr float SettleSeconds = 0.2f;   // keep drawing until the block mesh is back

    // Call once per frame. `open` + (x, y, z): the chest that is on screen right now.
    void update(World& world, float deltaTime, bool open, int x, int y, int z) {
        Block block = Block::Air;
        const bool valid = open && world.tryGetBlockAtWorld(x, y, z, block) && block == Block::Chest;
        if (valid && active && (x != cellX || y != cellY || z != cellZ)) {
            finish(world);   // another chest: put the old one back at once
        }
        if (valid && !active) {
            active = true;
            hidden = false;
            angle = 0.0f;
            settle = 0.0f;
            cellX = x;
            cellY = y;
            cellZ = z;
        }
        if (!active) return;
        const bool sameChest = valid && x == cellX && y == cellY && z == cellZ;
        const float step = deltaTime / OpenSeconds;
        angle = sameChest ? std::min(1.0f, angle + step) : std::max(0.0f, angle - step);
        if (angle > 0.0f && !hidden) {
            hidden = world.setTransientBlockAtWorld(cellX, cellY, cellZ, Block::Air);
        }
        if (angle <= 0.0f && !sameChest) {
            if (hidden) {
                world.setTransientBlockAtWorld(cellX, cellY, cellZ, Block::Chest);
                hidden = false;
            }
            settle += deltaTime;
            if (settle >= SettleSeconds) active = false;
        }
    }

    void draw(GLuint program) {
        if (!active) return;
        if (!model) {
            std::vector<ModelPart> parts;
            parts.push_back(ModelPart{{0, 0, 0}, {-7, 0, -7}, {7, 10, 7}, 0, 19});         // body
            parts.push_back(ModelPart{{0, 10, -7}, {-7, 0, 0}, {7, 5, 14}, 0, 0});         // lid, hinged at the back
            parts.push_back(ModelPart{{0, 10, -7}, {-1, -2, 14}, {1, 2, 15}, 0, 0});       // latch
            parts[2].parent = 1;
            model = std::make_unique<SkinModel>("assets/textures/entity/chest/normal_anim.png",
                                                parts, 1.0f / 16.0f);
            if (!model->isValid()) model.reset();
        }
        if (!model) return;
        const float eased = 1.0f - (1.0f - angle) * (1.0f - angle) * (1.0f - angle);
        const float angles[3] = {0.0f, -90.0f * eased, 0.0f};   // negative lifts the front
        model->draw(program, {static_cast<float>(cellX) + 0.5f, static_cast<float>(cellY),
                              static_cast<float>(cellZ) + 0.5f},
                    0.0f, angles, 3);
    }

  private:
    void finish(World& world) {
        if (hidden) world.setTransientBlockAtWorld(cellX, cellY, cellZ, Block::Chest);
        hidden = false;
        active = false;
        angle = 0.0f;
    }

    std::unique_ptr<SkinModel> model;
    bool active{false};
    bool hidden{false};
    float angle{0.0f};
    float settle{0.0f};
    int cellX{0};
    int cellY{0};
    int cellZ{0};
};
'''

if "--undo" in sys.argv:
    mains = list(Path("src").rglob("main.cpp.before_chest_animation"))
    for backup in mains:
        target = backup.with_name("main.cpp")
        shutil.move(backup, target)
        target.touch()
        print("restored", target)
    for extra in list(Path("src").rglob("ChestAnimation.hpp")) + [COPY]:
        extra.unlink(missing_ok=True)
    sys.exit()

mains = list(Path("src").rglob("main.cpp"))
if len(mains) != 1:
    sys.exit("Run from the project root (src/.../main.cpp not found).")
main = mains[0]
text = main.read_text(encoding="utf-8")
if "CHEST_ANIMATION" in text:
    sys.exit("Already applied.")
if not SOURCE.is_file():
    sys.exit(f"{SOURCE} not found.")

include = re.search(r'#include "[^"]*Chest\.hpp"\n', text)
decl = "    ChestManager chests;\n"
draw = "            entityManager.draw(program);\n"
if not include or text.count(decl) != 1 or text.count(draw) != 1:
    sys.exit("main.cpp anchors not found. Nothing was changed.")
text = text.replace(include.group(0), include.group(0) + '#include "ChestAnimation.hpp"   // CHEST_ANIMATION\n')
text = text.replace(decl, decl + "    ChestAnimation chestAnimation;   // CHEST_ANIMATION\n")
text = text.replace(draw, draw +
    "            // CHEST_ANIMATION\n"
    "            chestAnimation.update(world, deltaTime,\n"
    "                                  chestOpen && !hopperScreenOpen && !trappedChestScreen &&\n"
    "                                      !barrelBlockOpened,\n"
    "                                  chestX, chestY, chestZ);\n"
    "            chestAnimation.draw(program);\n")

# a copy of the chest skin whose lid top / bottom faces are swapped (the model's convention)
spec = importlib.util.spec_from_file_location("atlas_tool", ATLAS)
atlas = importlib.util.module_from_spec(spec)
spec.loader.exec_module(atlas)
rows = [bytearray(row) for row in atlas.read_rgba_png(SOURCE)]
if len(rows) != 64 or len(rows[0]) != 64 * 4:
    sys.exit("The chest skin is not 64x64. Nothing was changed.")
for y in range(14):
    a, b = bytes(rows[y][14 * 4:28 * 4]), bytes(rows[y][28 * 4:42 * 4])
    rows[y][14 * 4:28 * 4], rows[y][28 * 4:42 * 4] = b, a
atlas.write_png(COPY, [bytes(row) for row in rows], 64)

shutil.copy2(main, str(main) + ".before_chest_animation")
main.write_text(text, encoding="utf-8")
(main.parent / "ChestAnimation.hpp").write_text(HEADER, encoding="utf-8")
print("patched", main, "and wrote ChestAnimation.hpp,", COPY)
