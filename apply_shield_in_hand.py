#!/usr/bin/env python3
# SHIELD_IN_HAND: the third-person avatar holds and raises the shield.
#   - PlayerAvatar : blocking pose of the right arm (HumanoidModel.poseBlockingArm)
#   - HandRenderer : drawWorldShield(), the same shield mesh and texture as the first-person hand,
#                    scaled to Minecraft's 12 x 22 px plate and hung in front of the hand
#   - main.cpp     : tells the avatar when the shield is raised and draws the shield
# The plate stays upright when the arm is raised. Not included: shield patterns/banners.
# Run from the project root (after apply_item_in_hand.py):
#   python3 apply_shield_in_hand.py
# Backups: <file>.bak_shield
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
    target = path + ".bak_shield"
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
        print("       (run the earlier patches first, the last one is apply_item_in_hand.py)")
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


AVATAR_HPP_EDITS = [
    ("method",
     "    void setBowDrawn(bool value) {\n        bowDrawn = value;\n    }\n",
     "    void setBowDrawn(bool value) {\n        bowDrawn = value;\n    }\n"
     "    // SHIELD: the shield is raised (call every frame).\n"
     "    void setBlocking(bool value) {\n        blocking = value;\n    }\n"
     "    // Degrees that keep the shield plate upright when the arm is raised (0 at rest).\n"
     "    float shieldTilt() const {\n        return -angles[2] * blockBlend;\n    }\n"),
    ("members",
     "    float bowBlend{0.0f};\n",
     "    float bowBlend{0.0f};\n    bool blocking{false}; // SHIELD\n    float blockBlend{0.0f};\n"),
]

AVATAR_CPP_EDITS = [
    ("clear",
     "    bowBlend = 0.0f;\n",
     "    bowBlend = 0.0f;\n    blockBlend = 0.0f;\n"),
    ("update",
     "        rollAngles[3] *= 1.0f - bowBlend;\n    }\n",
     "        rollAngles[3] *= 1.0f - bowBlend;\n    }\n"
     "\n"
     "    // ---- SHIELD (HumanoidModel.poseBlockingArm, right arm) ----\n"
     "    // Minecraft: xRot = xRot * 0.5 - 54 degrees + clamp(head pitch, -80, 25),\n"
     "    // yRot = -30 degrees + clamp(head yaw, +-30). Engine yaw = -(Minecraft yRot).\n"
     "    blockBlend += ((blocking && !swimming ? 1.0f : 0.0f) - blockBlend) * std::min(1.0f, dt * 14.0f);\n"
     "    if (blockBlend > 0.001f) {\n"
     "        const float blockPitch = angles[2] * 0.5f - 54.0f + std::clamp(-pitch, -80.0f, 25.0f);\n"
     "        const float blockYaw = 30.0f + std::clamp(yawAngles[0], -30.0f, 30.0f);\n"
     "        angles[2] += (blockPitch - angles[2]) * blockBlend;\n"
     "        yawAngles[2] += (blockYaw - yawAngles[2]) * blockBlend;\n"
     "        rollAngles[2] *= 1.0f - blockBlend;\n"
     "        partOffsets[2] = partOffsets[2] * (1.0f - blockBlend);\n"
     "    }\n"),
]

HAND_EDITS = [
    ("hand",
     "    bool isReady() const {\n        return program != 0 && vao != 0 && vbo != 0;\n    }\n",
     '''    bool isReady() const {
        return program != 0 && vao != 0 && vbo != 0;
    }

    // SHIELD_IN_HAND: the shield in the third-person avatar's hand (world pass, nothing is cleared).
    // armModel = model matrix of the right arm (PlayerAvatar::rightArmModel). The plate (12 x 22
    // pixels like Minecraft's) hangs in front of the hand, which is 1 px in, 10 px down the arm and
    // 2 px forward; tiltDegrees keeps it upright when the arm is raised (PlayerAvatar::shieldTilt).
    void drawWorldShield(const Mat4& projection, const Mat4& view, const Mat4& armModel,
                         float tiltDegrees, float light) {
        if (!isReady() || shieldTexture == 0)
            return;
        std::vector<float> vertices;
        appendHeldShield(vertices);
        const Mat4 model =
            armModel * translationMatrix({-1.0f / 16.0f, -10.0f / 16.0f, 2.0f / 16.0f}) *
            rotationXMatrix(tiltDegrees) * translationMatrix({0.0f, 0.0f, 3.5f / 16.0f}) *
            handScale(1.375f, 1.375f, 1.375f);
        const Mat4 mvp = projection * view * model;
        GLint previousProgram = 0;
        GLint previousVao = 0;
        GLint previousArrayBuffer = 0;
        GLint previousTexture = 0;
        GLint previousActiveTexture = 0;
        const GLboolean previousCull = glIsEnabled(GL_CULL_FACE);
        glGetIntegerv(GL_CURRENT_PROGRAM, &previousProgram);
        glGetIntegerv(GL_VERTEX_ARRAY_BINDING, &previousVao);
        glGetIntegerv(GL_ARRAY_BUFFER_BINDING, &previousArrayBuffer);
        glGetIntegerv(GL_ACTIVE_TEXTURE, &previousActiveTexture);
        glActiveTexture(GL_TEXTURE0);
        glGetIntegerv(GL_TEXTURE_BINDING_2D, &previousTexture);
        glUseProgram(program);
        glUniformMatrix4fv(glGetUniformLocation(program, "mvp"), 1, GL_FALSE, mvp.value.data());
        glUniform1f(glGetUniformLocation(program, "light"), light);
        glUniform1i(glGetUniformLocation(program, "tex"), 0);
        glUniform1i(glGetUniformLocation(program, "glintPass"), 0);
        glDisable(GL_CULL_FACE);
        glBindTexture(GL_TEXTURE_2D, shieldTexture);
        glBindVertexArray(vao);
        glBindBuffer(GL_ARRAY_BUFFER, vbo);
        glBufferData(GL_ARRAY_BUFFER, static_cast<GLsizeiptr>(vertices.size() * sizeof(float)),
                     vertices.data(), GL_STREAM_DRAW);
        glDrawArrays(GL_TRIANGLES, 0, static_cast<GLsizei>(vertices.size() / 10));
        glBindTexture(GL_TEXTURE_2D, static_cast<GLuint>(previousTexture));
        glActiveTexture(static_cast<GLenum>(previousActiveTexture));
        glBindBuffer(GL_ARRAY_BUFFER, static_cast<GLuint>(previousArrayBuffer));
        glBindVertexArray(static_cast<GLuint>(previousVao));
        glUseProgram(static_cast<GLuint>(previousProgram));
        if (previousCull == GL_TRUE)
            glEnable(GL_CULL_FACE);
    }
'''),
]

MAIN_EDITS = [
    ("blocking flag",
     "                playerAvatar.setSneaking(player.isSneaking()); // SNEAK\n",
     "                playerAvatar.setBlocking(shieldReady); // SHIELD\n"
     "                playerAvatar.setSneaking(player.isSneaking()); // SNEAK\n"),
]

SHIELD_DRAW = (
    "                        const ItemStack& heldForShield = inventory.selectedStack();\n"
    "                        if (heldForShield.isCraftItem() &&\n"
    "                            heldForShield.craftItem == CraftItem::Shield) { // SHIELD_IN_HAND\n"
    "                            handRenderer.drawWorldShield(projection, view, handArmModel,\n"
    "                                                         playerAvatar.shieldTilt(), 0.9f);\n"
    "                        }\n"
)


def add_shield_draw(path):
    # Finds the `if (playerAvatar.rightArmModel(handArmModel)) { ... }` block by counting braces and
    # adds the shield just before its closing brace, so it does not matter how the drawHeld(...)
    # call above it is written (other patches change its arguments).
    text = read(path)
    marker = "if (playerAvatar.rightArmModel(handArmModel)) {\n"
    if text.count(marker) != 1:
        print("ERROR: could not find the rightArmModel block in %s exactly once. Nothing changed." % path)
        sys.exit(1)
    open_brace = text.index(marker) + len(marker) - 2
    depth = 0
    close_brace = open_brace
    while True:
        character = text[close_brace]
        if character == "{":
            depth += 1
        elif character == "}":
            depth -= 1
            if depth == 0:
                break
        close_brace += 1
    line_start = text.rfind("\n", 0, close_brace) + 1
    write(path, text[:line_start] + SHIELD_DRAW + text[line_start:])
    print("patched", path, "(shield draw)")


def main():
    avatar_hpp = pick("PlayerAvatar.hpp", "setBowDrawn")
    avatar_cpp = pick("PlayerAvatar.cpp", "bowBlend")
    hand_hpp = pick("HandRenderer.hpp", "class HandRenderer")
    main_cpp = pick("main.cpp", "droppedItems.drawHeld(")
    patch(avatar_hpp, AVATAR_HPP_EDITS, "setBlocking")
    patch(avatar_cpp, AVATAR_CPP_EDITS, "blockBlend")
    patch(hand_hpp, HAND_EDITS, "drawWorldShield")
    if "drawWorldShield" in read(main_cpp):
        print("already patched:", main_cpp)
    else:
        backup(main_cpp)
        text = read(main_cpp)
        for label, old, new in MAIN_EDITS:
            if text.count(old) != 1:
                print("ERROR: anchor '%s' not found exactly once in %s. Nothing changed there." % (label, main_cpp))
                sys.exit(1)
            text = text.replace(old, new)
        write(main_cpp, text)
        add_shield_draw(main_cpp)
    print("\nDone. Rebuild, hold a shield in third person (F5) and raise it with the right mouse button.")


if __name__ == "__main__":
    main()
