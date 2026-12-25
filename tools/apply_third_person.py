#!/usr/bin/env python3
"""THIRD_PERSON: F5 camera, player avatar with walk/swim animation, swimming hand.

Usage: python3 tools/apply_third_person.py   (project root; apply_swimming.py first)
Idempotent; makes *.before_third_person backups first.
Needs src/entities/render/SkinModel.* (already in the project).
"""
import shutil
import sys
from pathlib import Path

MARK = "THIRD_PERSON"

AVATAR_HPP = '''#pragma once

// THIRD_PERSON: the player's body (Steve skin) with walk and swim animation.

#include <GL/glew.h>

#include "Math.hpp"

#include <array>
#include <memory>
#include <string>

class SkinModel;

class PlayerAvatar {
public:
    PlayerAvatar();
    ~PlayerAvatar();
    PlayerAvatar(const PlayerAvatar&) = delete;
    PlayerAvatar& operator=(const PlayerAvatar&) = delete;

    // Call only while the OpenGL context is current (also clear()).
    bool initialize(const std::string& skinPath);
    void clear();
    bool isValid() const;

    // Call every frame. swimming = lying in the water, crawl stroke.
    void update(float deltaTime, float cameraYawDegrees, float cameraPitchDegrees,
                float horizontalSpeed, bool swimming);
    void draw(GLuint program, Vec3 feetPosition) const;

private:
    std::unique_ptr<SkinModel> model;
    bool yawKnown{false};
    float bodyYaw{0.0f};
    float walkPhase{0.0f};
    float walkAmount{0.0f};
    float swimPhase{0.0f};
    float swimBlend{0.0f};
    float bodyPitch{0.0f};
    std::array<float, 6> angles{};     // head, body, right arm, left arm, right leg, left leg
    std::array<float, 6> yawAngles{};
};
'''

AVATAR_CPP = '''#include "PlayerAvatar.hpp"

#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <utility>
#include <vector>

namespace {

constexpr float Pi = 3.14159265358979f;

float wrap180(float degrees) {
    while (degrees > 180.0f) degrees -= 360.0f;
    while (degrees < -180.0f) degrees += 360.0f;
    return degrees;
}

Vec3 point(float x, float y, float z) { return Vec3{x, y, z}; }

ModelPart makePart(Vec3 boxMin, Vec3 boxMax, Vec3 pivot, int u, int v) {
    ModelPart part{};
    part.boxMin = boxMin;
    part.boxMax = boxMax;
    part.inflate = 0.0f;
    part.pivot = pivot;
    part.u = u;
    part.v = v;
    return part;
}

// Height of a PNG, read from its header (64 = modern skin, 32 = old skin).
int pngHeight(const std::string& path) {
    std::ifstream file(path, std::ios::binary);
    unsigned char header[24]{};
    file.read(reinterpret_cast<char*>(header), sizeof(header));
    if (!file) return 64;
    return (header[20] << 24) | (header[21] << 16) | (header[22] << 8) | header[23];
}

}

PlayerAvatar::PlayerAvatar() = default;
PlayerAvatar::~PlayerAvatar() = default;

bool PlayerAvatar::initialize(const std::string& skinPath) {
    clear();
    const bool modernSkin = pngHeight(skinPath) >= 64;
    // Boxes are in skin pixels (16 per block), relative to each part's pivot.
    // The model faces +Z; the player's right side is -X.
    std::vector<ModelPart> parts;
    parts.push_back(makePart(point(-4, 0, -4), point(4, 8, 4), point(0, 24, 0), 0, 0));
    parts.push_back(makePart(point(-4, 0, -2), point(4, 12, 2), point(0, 12, 0), 16, 16));
    parts.push_back(makePart(point(-3, -10, -2), point(1, 2, 2), point(-5, 22, 0), 40, 16));
    parts.push_back(makePart(point(-1, -10, -2), point(3, 2, 2), point(5, 22, 0),
                             modernSkin ? 32 : 40, modernSkin ? 48 : 16));
    parts.push_back(makePart(point(-2, -12, -2), point(2, 0, 2), point(-2, 12, 0), 0, 16));
    parts.push_back(makePart(point(-2, -12, -2), point(2, 0, 2), point(2, 12, 0),
                             modernSkin ? 16 : 0, modernSkin ? 48 : 16));
    model = std::make_unique<SkinModel>(skinPath, std::move(parts), 1.0f / 16.0f);
    if (!model->isValid()) model.reset();
    return model != nullptr;
}

void PlayerAvatar::clear() {
    model.reset();
    yawKnown = false;
}

bool PlayerAvatar::isValid() const { return model != nullptr; }

void PlayerAvatar::update(float deltaTime, float cameraYawDegrees, float cameraPitchDegrees,
                          float horizontalSpeed, bool swimming) {
    if (!model) return;
    const float dt = std::clamp(deltaTime, 0.0f, 0.1f);
    if (!yawKnown) {
        bodyYaw = cameraYawDegrees;
        yawKnown = true;
    }
    swimBlend += ((swimming ? 1.0f : 0.0f) - swimBlend) * std::min(1.0f, dt * 8.0f);

    // The body follows the view when moving; the head may turn 50 degrees first.
    float difference = wrap180(cameraYawDegrees - bodyYaw);
    if (horizontalSpeed > 0.3f || swimBlend > 0.5f) {
        bodyYaw += difference * std::min(1.0f, dt * 12.0f);
    } else if (std::abs(difference) > 50.0f) {
        bodyYaw = cameraYawDegrees - (difference > 0.0f ? 50.0f : -50.0f);
    }
    difference = wrap180(cameraYawDegrees - bodyYaw);

    walkAmount += (std::min(1.0f, horizontalSpeed / 4.5f) - walkAmount)
        * std::min(1.0f, dt * 10.0f);
    walkPhase += horizontalSpeed * dt * 2.2f;
    swimPhase += dt * (3.0f + horizontalSpeed * 2.5f);

    const float pitch = std::clamp(cameraPitchDegrees, -85.0f, 85.0f);
    // Lying body follows the view pitch: level view = horizontal body.
    bodyPitch = swimBlend * (90.0f - std::clamp(pitch, -60.0f, 60.0f));

    const float walkSwing = std::sin(walkPhase) * 45.0f * walkAmount;
    const float strokeRight = 90.0f + 90.0f * std::cos(swimPhase);
    const float strokeLeft = 90.0f + 90.0f * std::cos(swimPhase + Pi);
    const float flutter = 25.0f * std::sin(swimPhase * 2.0f);
    const float s = swimBlend;
    angles[0] = -pitch - bodyPitch;                       // head
    angles[1] = 0.0f;                                     // body
    angles[2] = walkSwing * (1.0f - s) + strokeRight * s;     // right arm
    angles[3] = -walkSwing * (1.0f - s) + strokeLeft * s;     // left arm
    angles[4] = -walkSwing * (1.0f - s) + flutter * s;        // right leg
    angles[5] = walkSwing * (1.0f - s) - flutter * s;         // left leg
    yawAngles.fill(0.0f);
    yawAngles[0] = std::clamp(-difference, -55.0f, 55.0f) * (1.0f - swimBlend);
}

void PlayerAvatar::draw(GLuint program, Vec3 feetPosition) const {
    if (!model) return;
    // The model faces +Z; the camera looks along (cos yaw, sin yaw).
    model->draw(program, feetPosition, 90.0f - bodyYaw, angles.data(), angles.size(),
                0.0f, 0.0f, yawAngles.data(), nullptr, bodyPitch,
                Vec3{0.0f, 0.75f, 0.0f}, Vec3{0.0f, 0.30f * swimBlend, 0.0f});
}
'''

VIEW_OLD = """            const Mat4 view = bobMatrix * Mat4::lookAt(
                camera.position, camera.position + camera.forward(), {0.0f, 1.0f, 0.0f});
"""
VIEW_NEW = """            // THIRD_PERSON: F5 puts the camera behind the player (stops at walls).
            Vec3 viewEye = camera.position;
            if (thirdPerson) {
                const Vec3 back = camera.forward() * -1.0f;
                float backDistance = 4.0f;
                BlockRayHit cameraHit{};
                if (raycastBlocks(world, camera.position, back, backDistance, cameraHit)) {
                    backDistance = std::max(0.3f, cameraHit.distance - 0.3f);
                }
                viewEye = camera.position + back * backDistance;
            }
            const Mat4 view = (thirdPerson ? Mat4::identity() : bobMatrix) * Mat4::lookAt(
                viewEye, viewEye + camera.forward(), {0.0f, 1.0f, 0.0f});
"""

AVATAR_DRAW = """            entityManager.draw(program);
            {
                // THIRD_PERSON
                const Vec3 avatarVelocity = player.velocity();
                const float avatarSpeed = std::sqrt(avatarVelocity.x * avatarVelocity.x
                                                    + avatarVelocity.z * avatarVelocity.z);
                const bool avatarSwims = player.headUnderwater()
                    || (player.inWater() && !player.isGrounded());
                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed,
                                    avatarSwims);
                if (thirdPerson) playerAvatar.draw(program, player.position());
            }
"""

HAND_OLD = """                handFrame.bob = bobMatrix;
                handRenderer.draw(inventory.selectedStack(), textureAtlas, uiAtlas, handFrame);
"""
HAND_NEW = """                // THIRD_PERSON: the hand paddles while swimming.
                const bool handSwims = player.inWater() && !player.isGrounded();
                swimHandBlend += ((handSwims ? 1.0f : 0.0f) - swimHandBlend)
                    * std::min(1.0f, deltaTime * 6.0f);
                if (handSwims) swimHandPhase += deltaTime * (3.0f + walkSpeedNow * 1.5f);
                const Mat4 swimHandMatrix =
                    translationMatrix({0.0f,
                                       -0.10f * swimHandBlend
                                           + std::sin(swimHandPhase) * 0.05f * swimHandBlend,
                                       0.0f})
                    * rotationXMatrix(std::sin(swimHandPhase) * 12.0f * swimHandBlend);
                handFrame.bob = bobMatrix * swimHandMatrix;
                if (!thirdPerson) {
                    handRenderer.draw(inventory.selectedStack(), textureAtlas, uiAtlas, handFrame);
                }
"""

EDITS = {
    "CMakeLists.txt": [
        ("    src/PlayerModel.cpp\n",
         "    src/PlayerModel.cpp\n    src/PlayerAvatar.cpp   # THIRD_PERSON\n"),
    ],
    "src/main.cpp": [
        ('#include "Player.hpp"\n', '#include "Player.hpp"\n#include "PlayerAvatar.hpp"   // THIRD_PERSON\n'),
        ("    HandRenderer handRenderer;\n",
         "    HandRenderer handRenderer;\n    PlayerAvatar playerAvatar;   // THIRD_PERSON\n"),
        ('                                                           : "assets/textures/entity/player/steve.png");\n    }\n',
         '                                                           : "assets/textures/entity/player/steve.png");\n    }\n'
         "    {\n"
         "        const char* avatarSkin = std::getenv(\"MINI_VOXEL_PLAYER_SKIN\");\n"
         "        if (!playerAvatar.initialize(avatarSkin != nullptr ? avatarSkin\n"
         "                                     : \"assets/textures/entity/player/steve.png\")) {\n"
         "            std::cerr << \"Warning: player body unavailable; F5 view disabled\\n\";\n"
         "        }\n"
         "    }\n"),
        ("    bool spawnZombieKeyWasDown = false;\n",
         "    bool spawnZombieKeyWasDown = false;\n    bool thirdPerson = false;   // THIRD_PERSON (F5)\n"
         "    bool cameraKeyWasDown = false;\n"),
        ("    float bobAmount = 0.0f;\n",
         "    float bobAmount = 0.0f;\n    float swimHandBlend = 0.0f;   // THIRD_PERSON\n"
         "    float swimHandPhase = 0.0f;\n"),
        ("        const bool inventoryKeyDown = glfwGetKey(window, GLFW_KEY_E) == GLFW_PRESS;\n",
         "        // THIRD_PERSON: F5 switches between first and third person.\n"
         "        const bool cameraKeyDown = glfwGetKey(window, GLFW_KEY_F5) == GLFW_PRESS;\n"
         "        if (cameraKeyDown && !cameraKeyWasDown && !inventoryOpen && !craftingOpen) {\n"
         "            thirdPerson = !thirdPerson;\n"
         "        }\n"
         "        cameraKeyWasDown = cameraKeyDown;\n"
         "        const bool inventoryKeyDown = glfwGetKey(window, GLFW_KEY_E) == GLFW_PRESS;\n"),
        (VIEW_OLD, VIEW_NEW),
        ("            entityManager.draw(program);\n", AVATAR_DRAW),
        (HAND_OLD, HAND_NEW),
        ("    handRenderer.clear();\n", "    handRenderer.clear();\n    playerAvatar.clear();\n"),
    ],
}


def main():
    texts = {}
    for name in EDITS:
        path = Path(name)
        if not path.exists():
            print("ERROR: missing", name, "(run from the project root)")
            return 1
        texts[name] = path.read_text()
    if MARK in texts["src/main.cpp"]:
        print("Already applied, nothing to do.")
        return 0
    if "SWIMMING" not in Path("src/Player.cpp").read_text():
        print("ERROR: run tools/apply_swimming.py first")
        return 1
    for name, edits in EDITS.items():
        for old, _ in edits:
            if texts[name].count(old) != 1:
                print("ERROR: anchor not found exactly once in", name, ":", old.strip()[:70])
                return 1
    for name in EDITS:
        backup = Path(name + ".before_third_person")
        if not backup.exists():
            shutil.copy2(name, backup)
            print("Backup:", backup)
    Path("src/PlayerAvatar.hpp").write_text(AVATAR_HPP)
    Path("src/PlayerAvatar.cpp").write_text(AVATAR_CPP)
    for name, edits in EDITS.items():
        text = texts[name]
        for old, new in edits:
            text = text.replace(old, new, 1)
        Path(name).write_text(text)
    for name in EDITS:
        if MARK not in Path(name).read_text():
            for other in EDITS:
                shutil.copy2(other + ".before_third_person", other)
            print("ERROR: verification failed, backups restored")
            return 1
    print("Third person camera, player body and swim animation applied.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
