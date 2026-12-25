#!/usr/bin/env python3
# ITEM_IN_HAND: the item you hold is drawn in the right hand of the third-person avatar.
#   - SkinModel   : can report the final model matrix of every part (world space)
#   - PlayerAvatar: exposes the right arm's matrix after draw()
#   - DroppedItems: new drawHeld(): draws one stack with the dropped-item meshes, positioned like
#                   Minecraft's ItemInHandLayer + the item's thirdperson_righthand transform
#   - main.cpp    : calls it right after playerAvatar.draw()
# Not included: the shield (own model), the bow's pulling pictures and the enchant glint.
# Run from the project root (after apply_death_visual.py):
#   python3 apply_item_in_hand.py
# Backups: <file>.bak_item_in_hand
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}


def read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def backup(path):
    target = path + ".bak_item_in_hand"
    if not os.path.exists(target):
        shutil.copy2(path, target)


def pick(name, must_contain):
    hits = []
    for folder, dirs, files in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        if name in files:
            path = os.path.join(folder, name)
            if must_contain in read(path):
                hits.append(path)
    if len(hits) != 1:
        print("ERROR: expected exactly one %s containing %r, found %s" % (name, must_contain, hits))
        print("       (run the earlier patches first, the last one is apply_death_visual.py)")
        sys.exit(1)
    return hits[0]


def patch(path, edits, done_marker):
    text = read(path)
    if done_marker in text:
        print("already patched:", path)
        return
    for label, old, new in edits:
        if text.count(old) != 1:
            print("ERROR: anchor '%s' not found exactly once in %s. Nothing changed there." % (label, path))
            sys.exit(1)
        text = text.replace(old, new)
    backup(path)
    write(path, text)
    print("patched", path)


DRAW_HELD = r'''// ITEM_IN_HAND: one stack held in the right hand of the third-person avatar, drawn with the same
// meshes as dropped items. armModel is the model matrix of the right arm (the pivot is the
// shoulder, the arm hangs along -y, units are blocks). Like Minecraft's ItemInHandLayer the item
// sits 10 px down the arm (and 1 px in, 2 px forward), turned so that the icon's top points
// forward; then the item's thirdperson_righthand display transform is applied.
void DroppedItems::drawHeld(GLuint program, const Mat4& projection, const Mat4& view,
                            GLuint blockAtlas, GLuint uiAtlas, const ItemStack& stack,
                            const Mat4& armModel) const {
    DroppedItem item;
    item.type = stack.type;
    item.count = stack.count;
    item.craftItem = stack.craftItem;
    item.tool = stack.tool;
    item.armor = stack.armor;
    if (item.count <= 0 || (item.type == Block::Air && item.craftItem == CraftItem::None &&
                            item.tool == ToolType::None && item.armor == ArmorType::None)) {
        return;
    }
    enum class Display { Cube, Generated, Handheld, Bow };
    Display display = Display::Cube;
    GLuint vao = 0;
    GLsizei vertexCount = 0;
    GLuint texture = 0;
    if (const VoxelModel* voxel = voxelModelFor(item)) {
        // A slab of small cubes cut from the icon (tools, armor, items, signs).
        vao = voxel->vao;
        vertexCount = voxel->count;
        texture = voxel->texture != 0 ? voxel->texture : uiAtlas;
        display = Display::Generated;
    } else if (item.tool != ToolType::None) {
        const std::size_t index = static_cast<std::size_t>(item.tool);
        vao = index < toolVaos.size() ? toolVaos[index] : 0;
        vertexCount = toolVertexCount;
        texture = uiAtlas;
        display = Display::Generated;
    } else if (item.armor != ArmorType::None) {
        const std::size_t index = static_cast<std::size_t>(item.armor);
        vao = index < armorVaos.size() ? armorVaos[index] : 0;
        vertexCount = armorVertexCount;
        texture = uiAtlas;
        display = Display::Generated;
    } else if (item.craftItem != CraftItem::None) {
        const std::size_t index = static_cast<std::size_t>(item.craftItem);
        vao = index < craftVaos.size() ? craftVaos[index] : 0;
        vertexCount = craftVertexCount;
        texture = uiAtlas;
        display = Display::Generated;
    } else {
        const std::size_t index = static_cast<std::size_t>(item.type);
        vao = index < vaos.size() ? vaos[index] : 0;
        vertexCount = index < blockVertexCounts.size() ? blockVertexCounts[index] : 0;
        texture = blockAtlas;
        display = item.type == Block::Torch ? Display::Generated : Display::Cube;
    }
    if (item.tool != ToolType::None && item.tool != ToolType::Shears)
        display = Display::Handheld;
    if (item.craftItem == CraftItem::Bow)
        display = Display::Bow;
    if (item.craftItem == CraftItem::Shield)
        return; // the shield has its own model; not drawn yet
    if (vao == 0 || vertexCount <= 0)
        return;

    // thirdperson_righthand display transforms: translation in 1/16 blocks, rotation in degrees.
    Vec3 translation{0.0f, 3.0f, 1.0f}; // item/generated
    Vec3 rotation{0.0f, 0.0f, 0.0f};
    float displayScale = 0.55f;
    switch (display) {
    case Display::Cube: // block/block
        translation = Vec3{0.0f, 2.5f, 0.0f};
        rotation = Vec3{75.0f, 45.0f, 0.0f};
        displayScale = 0.375f;
        break;
    case Display::Handheld: // item/handheld (tools, swords)
        translation = Vec3{0.0f, 4.0f, 0.5f};
        rotation = Vec3{0.0f, -90.0f, 55.0f};
        displayScale = 0.85f;
        break;
    case Display::Bow: // item/bow
        translation = Vec3{-1.0f, -2.0f, 2.5f};
        rotation = Vec3{-80.0f, 260.0f, -40.0f};
        displayScale = 0.9f;
        break;
    case Display::Generated:
        break;
    }
    Mat4 scaling = Mat4::identity();
    scaling.value[0] = displayScale;
    scaling.value[5] = displayScale;
    scaling.value[10] = displayScale;
    // Minecraft applies translation, then the rotation X * Y * Z, then the scale.
    const Mat4 displayTransform =
        translationMatrix(translation * (1.0f / 16.0f)) * rotationXMatrix(rotation.x) *
        Mat4::translationYaw(Vec3{0.0f, 0.0f, 0.0f}, rotation.y) * rotationZMatrix(rotation.z) *
        scaling;
    // ItemInHandLayer (rotate X -90, rotate Y 180, translate 1/16, 2/16, -10/16 in model space)
    // written in this engine's axes: item x -> -x, item y (icon top) -> +z (forward), item z
    // (icon front) -> +y (up); the hand is 1 px in, 10 px down the arm, 2 px forward.
    Mat4 itemToArm{};
    itemToArm.value = {-1.0f,         0.0f,          0.0f,         0.0f,
                       0.0f,          0.0f,          1.0f,         0.0f,
                       0.0f,          1.0f,          0.0f,         0.0f,
                       -1.0f / 16.0f, -10.0f / 16.0f, 2.0f / 16.0f, 1.0f};
    const Mat4 model = armModel * itemToArm * displayTransform;

    glUseProgram(program);
    const GLint foliageLocation = glGetUniformLocation(program, "foliageUvBounds");
    const GLint jungleLocation = glGetUniformLocation(program, "jungleFoliageUvBounds");
    const GLint acaciaLocation = glGetUniformLocation(program, "acaciaFoliageUvBounds");
    GLfloat savedFoliage[4]{};
    GLfloat savedJungle[4]{};
    GLfloat savedAcacia[4]{};
    glGetUniformfv(program, foliageLocation, savedFoliage);
    glGetUniformfv(program, jungleLocation, savedJungle);
    glGetUniformfv(program, acaciaLocation, savedAcacia);
    glUniform4f(foliageLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(jungleLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniform4f(acaciaLocation, -1.0f, -1.0f, -1.0f, -1.0f);
    glUniformMatrix4fv(glGetUniformLocation(program, "projection"), 1, GL_FALSE,
                       projection.value.data());
    glUniformMatrix4fv(glGetUniformLocation(program, "view"), 1, GL_FALSE, view.value.data());
    glUniform1i(glGetUniformLocation(program, "textureAtlas"), 0);
    glVertexAttrib1f(4, 1.0f);
    glVertexAttrib4f(5, 1.0f, 1.0f, 1.0f, 0.0f);
    glActiveTexture(GL_TEXTURE0);
    glBindTexture(GL_TEXTURE_2D, texture);
    glBindVertexArray(vao);
    glUniformMatrix4fv(glGetUniformLocation(program, "model"), 1, GL_FALSE, model.value.data());
    glDrawArrays(GL_TRIANGLES, 0, vertexCount);
    glBindVertexArray(0);
    glUniform4fv(foliageLocation, 1, savedFoliage);
    glUniform4fv(jungleLocation, 1, savedJungle);
    glUniform4fv(acaciaLocation, 1, savedAcacia);
}

'''

SKIN_HPP_EDITS = [
    ("skin hpp",
     "              const Vec3* partOffset = nullptr) const;\n",
     "              const Vec3* partOffset = nullptr,\n"
     "              // ITEM_IN_HAND: receives the final model matrix of every part (world space).\n"
     "              std::vector<Mat4>* partModelsOut = nullptr) const;\n"),
]

SKIN_CPP_EDITS = [
    ("skin signature",
     "                     Vec3 tintColor, const Vec3* partOffset) const {\n",
     "                     Vec3 tintColor, const Vec3* partOffset,\n"
     "                     std::vector<Mat4>* partModelsOut) const {\n"),
    ("skin clear",
     "    std::vector<Mat4> locals(parts.size(), Mat4::identity());\n",
     "    if (partModelsOut != nullptr) { // ITEM_IN_HAND\n"
     "        partModelsOut->clear();\n"
     "        partModelsOut->reserve(parts.size());\n"
     "    }\n"
     "    std::vector<Mat4> locals(parts.size(), Mat4::identity());\n"),
    ("skin store",
     "        const Mat4 model = multiply(base, local);\n"
     "        glUniformMatrix4fv(modelLocation, 1, GL_FALSE, model.value.data());\n",
     "        const Mat4 model = multiply(base, local);\n"
     "        if (partModelsOut != nullptr)\n"
     "            partModelsOut->push_back(model);\n"
     "        glUniformMatrix4fv(modelLocation, 1, GL_FALSE, model.value.data());\n"),
]

AVATAR_HPP_EDITS = [
    ("avatar include",
     "#include <string>\n",
     "#include <string>\n#include <vector>\n"),
    ("avatar method",
     "    void setDead(bool value) {\n        dead = value;\n    }\n",
     "    void setDead(bool value) {\n        dead = value;\n    }\n"
     "    // ITEM_IN_HAND: model matrix of the right arm from the last draw() (false before it).\n"
     "    bool rightArmModel(Mat4& out) const {\n"
     "        if (partModels.size() < 3)\n            return false;\n"
     "        out = partModels[2];\n        return true;\n    }\n"),
    ("avatar member",
     "    bool dead{false}; // DEATH\n    float deathTime{0.0f};\n",
     "    bool dead{false}; // DEATH\n    float deathTime{0.0f};\n"
     "    mutable std::vector<Mat4> partModels; // ITEM_IN_HAND: filled by draw()\n"),
]

AVATAR_CPP_EDITS = [
    ("avatar draw",
     "Vec3{1.0f, 0.1f, 0.1f}, partOffsets.data());",
     "Vec3{1.0f, 0.1f, 0.1f}, partOffsets.data(), &partModels);"),
]

DROPPED_HPP_EDITS = [
    ("dropped hpp",
     "    const std::vector<DroppedItem>& items() const {\n        return dropped;\n    }\n",
     "    // ITEM_IN_HAND: draws one stack in the third-person avatar's right hand. armModel = the\n"
     "    // right arm's model matrix (PlayerAvatar::rightArmModel).\n"
     "    void drawHeld(GLuint program, const Mat4& projection, const Mat4& view, GLuint blockAtlas,\n"
     "                  GLuint uiAtlas, const ItemStack& stack, const Mat4& armModel) const;\n"
     "    const std::vector<DroppedItem>& items() const {\n        return dropped;\n    }\n"),
]

DROPPED_CPP_EDITS = [
    ("dropped cpp",
     "void DroppedItems::drawInventoryModel(",
     DRAW_HELD + "void DroppedItems::drawInventoryModel("),
]

MAIN_EDITS = [
    ("main",
     "                    playerAvatar.draw(program, player.position());\n",
     "                    playerAvatar.draw(program, player.position());\n"
     "                    // ITEM_IN_HAND: the held item in the right hand\n"
     "                    Mat4 handArmModel;\n"
     "                    if (playerAvatar.rightArmModel(handArmModel)) {\n"
     "                        droppedItems.drawHeld(program, projection, view, textureAtlas, uiAtlas,\n"
     "                                              inventory.selectedStack(), handArmModel);\n"
     "                    }\n"),
]


def main():
    skin_hpp = pick("SkinModel.hpp", "class SkinModel")
    skin_cpp = pick("SkinModel.cpp", "SkinModel::draw")
    avatar_hpp = pick("PlayerAvatar.hpp", "setDead")
    avatar_cpp = pick("PlayerAvatar.cpp", "deathTime")
    dropped_hpp = pick("DroppedItems.hpp", "class DroppedItems")
    dropped_cpp = pick("DroppedItems.cpp", "DroppedItems::drawInventoryModel")
    main_cpp = pick("main.cpp", "playerAvatar.draw(")
    patch(skin_hpp, SKIN_HPP_EDITS, "partModelsOut")
    patch(skin_cpp, SKIN_CPP_EDITS, "partModelsOut")
    patch(avatar_hpp, AVATAR_HPP_EDITS, "rightArmModel")
    patch(avatar_cpp, AVATAR_CPP_EDITS, "&partModels")
    patch(dropped_hpp, DROPPED_HPP_EDITS, "drawHeld")
    patch(dropped_cpp, DROPPED_CPP_EDITS, "DroppedItems::drawHeld")
    patch(main_cpp, MAIN_EDITS, "drawHeld")
    print("\nDone. Rebuild, switch to third person and hold a sword, a block or an apple.")


if __name__ == "__main__":
    main()
