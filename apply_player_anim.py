#!/usr/bin/env python3
# PLAYER_ANIM: Minecraft-style third-person player animation.
#   - walk / run limb swing (WalkAnimationState + HumanoidModel.setupAnim)
#   - idle arm bob (AnimationUtils.bobModelPart)
#   - attack / mining swing with body twist (HumanoidModel.setupAttackAnimation)
# Run from the project root:  python3 apply_player_anim.py
# Backups are written next to each file as <name>.bak_player_anim
import os
import shutil
import sys

SKIP_DIRS = {".git", "build", "assets", "decompiled", "node_modules", "__pycache__"}

NEW_HPP = r'''#pragma once

// THIRD_PERSON: the player's body (Steve skin) with Minecraft-style animation:
// walk/run limb swing, idle arm bob, attack/mining swing, crawl stroke and sitting.
// PLAYER_ANIM: formulas follow HumanoidModel.setupAnim / AnimationUtils.bobModelPart.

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
                float horizontalSpeed, bool swimming, bool sitting = false);
    // Call every frame BEFORE update(): held = attack/mine button held (the arm keeps
    // swinging), started = a single click happened this frame (right click / use).
    void setSwing(bool held, bool started);
    void draw(GLuint program, Vec3 feetPosition) const;

  private:
    std::unique_ptr<SkinModel> model;
    bool yawKnown{false};
    float bodyYaw{0.0f};
    float ageTicks{0.0f}; // time in Minecraft ticks (20 per second), drives the idle bob
    float walkSpeed{0.0f}; // smoothed 0..1 (WalkAnimationState.speed)
    float walkPos{0.0f};   // WalkAnimationState.position
    float swimPhase{0.0f};
    float swimBlend{0.0f};
    float sitBlend{0.0f}; // SIT
    float bodyPitch{0.0f};
    float swingTime{-1.0f}; // seconds into the current swing, -1 = not swinging
    bool swingHeld{false};
    bool swingQueued{false};
    std::array<float, 6> angles{}; // head, body, right arm, left arm, right leg, left leg
    std::array<float, 6> yawAngles{};
    std::array<float, 6> rollAngles{};
    std::array<Vec3, 6> partOffsets{}; // skin pixels
};
'''

NEW_CPP = r'''#include "PlayerAvatar.hpp"

#include "entities/render/SkinModel.hpp"

#include <algorithm>
#include <cmath>
#include <fstream>
#include <utility>
#include <vector>

namespace {

constexpr float Pi = 3.14159265358979f;
constexpr float RadToDeg = 180.0f / Pi;
constexpr float SwingSeconds = 0.3f; // 6 ticks, like Minecraft

float wrap180(float degrees) {
    while (degrees > 180.0f)
        degrees -= 360.0f;
    while (degrees < -180.0f)
        degrees += 360.0f;
    return degrees;
}

Vec3 point(float x, float y, float z) {
    return Vec3{x, y, z};
}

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
    if (!file)
        return 64;
    return (header[20] << 24) | (header[21] << 16) | (header[22] << 8) | header[23];
}

} // namespace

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
    if (!model->isValid())
        model.reset();
    return model != nullptr;
}

void PlayerAvatar::clear() {
    model.reset();
    yawKnown = false;
    walkSpeed = 0.0f;
    walkPos = 0.0f;
    swingTime = -1.0f;
    swingHeld = false;
    swingQueued = false;
}

bool PlayerAvatar::isValid() const {
    return model != nullptr;
}

void PlayerAvatar::setSwing(bool held, bool started) {
    swingHeld = held;
    if (started)
        swingQueued = true;
}

void PlayerAvatar::update(float deltaTime, float cameraYawDegrees, float cameraPitchDegrees,
                          float horizontalSpeed, bool swimming, bool sitting) {
    if (!model)
        return;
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

    // WalkAnimationState: speed = min(blocks per tick * 4, 1), smoothed by 0.4 per tick;
    // position grows by speed every tick.
    const float targetSpeed = std::min(1.0f, horizontalSpeed * 0.2f);
    walkSpeed += (targetSpeed - walkSpeed) * (1.0f - std::pow(0.6f, dt * 20.0f));
    walkPos += walkSpeed * dt * 20.0f;
    ageTicks += dt * 20.0f;
    swimPhase += dt * (3.0f + horizontalSpeed * 2.5f);

    // Attack / mining swing: 0.3 s, restarts while the button stays held.
    if (swingTime >= 0.0f) {
        swingTime += dt;
        if (swingTime >= SwingSeconds)
            swingTime = -1.0f;
    }
    if (swingTime < 0.0f && (swingQueued || swingHeld))
        swingTime = 0.0f;
    swingQueued = false;

    const float pitch = std::clamp(cameraPitchDegrees, -85.0f, 85.0f);
    // Lying body follows the view pitch: level view = horizontal body.
    bodyPitch = swimBlend * (90.0f - std::clamp(pitch, -60.0f, 60.0f));

    const float s = swimBlend;
    const float walkWeight = 1.0f - s;

    // ---- walk (HumanoidModel.setupAnim), Minecraft radians -> engine degrees ----
    // Engine and Minecraft share the pitch sign: negative = limb forward.
    const float phase = walkPos * 0.6662f;
    float rightArmX = -std::cos(phase) * walkSpeed * RadToDeg;
    float leftArmX = std::cos(phase) * walkSpeed * RadToDeg;
    float rightLegX = std::cos(phase) * 1.4f * walkSpeed * RadToDeg;
    float leftLegX = -std::cos(phase) * 1.4f * walkSpeed * RadToDeg;

    // ---- idle bob (AnimationUtils.bobModelPart): roll is outward for both arms ----
    const float bobRoll = (std::cos(ageTicks * 0.09f) * 0.05f + 0.05f) * RadToDeg;
    const float bobPitch = std::sin(ageTicks * 0.067f) * 0.05f * RadToDeg;
    rightArmX += bobPitch;
    leftArmX -= bobPitch;
    float rightArmRoll = -bobRoll; // engine roll = -(Minecraft zRot)
    float leftArmRoll = bobRoll;

    // ---- attack swing (HumanoidModel.setupAttackAnimation, WHACK, right hand) ----
    float bodyYawMc = 0.0f; // Minecraft body.yRot in radians
    float rightArmYawMc = 0.0f;
    float leftArmYawMc = 0.0f;
    Vec3 rightOffset{0.0f, 0.0f, 0.0f};
    Vec3 leftOffset{0.0f, 0.0f, 0.0f};
    if (swingTime >= 0.0f) {
        const float act = 1.0f - s; // no swing while crawling in water
        const float t = std::clamp(swingTime / SwingSeconds, 0.0f, 1.0f);
        bodyYawMc = std::sin(std::sqrt(t) * Pi * 2.0f) * 0.2f * act;
        const float twist = 5.0f * (1.0f - std::cos(bodyYawMc));
        const float shoulder = 5.0f * std::sin(bodyYawMc);
        rightOffset = Vec3{twist, 0.0f, -shoulder};
        leftOffset = Vec3{-twist, 0.0f, shoulder};
        rightArmYawMc = bodyYawMc;
        leftArmYawMc = bodyYawMc;
        leftArmX += bodyYawMc * RadToDeg;
        const float eased = 1.0f - std::pow(1.0f - t, 4.0f); // Ease.outQuart
        const float aa = std::sin(eased * Pi);
        const float headXRad = -pitch / RadToDeg; // Minecraft head.xRot: positive = down
        const float bb = std::sin(t * Pi) * -(headXRad - 0.7f) * 0.75f;
        rightArmX -= (aa * 1.2f + bb) * RadToDeg * act;
        rightArmYawMc += bodyYawMc * 2.0f;
        rightArmRoll += std::sin(t * Pi) * 0.4f * RadToDeg * act;
    }

    const float strokeRight = 90.0f + 90.0f * std::cos(swimPhase);
    const float strokeLeft = 90.0f + 90.0f * std::cos(swimPhase + Pi);
    const float flutter = 25.0f * std::sin(swimPhase * 2.0f);
    angles[0] = -pitch - bodyPitch;                           // head
    angles[1] = 0.0f;                                         // body
    angles[2] = rightArmX * walkWeight + strokeRight * s;     // right arm
    angles[3] = leftArmX * walkWeight + strokeLeft * s;       // left arm
    angles[4] = rightLegX * walkWeight + flutter * s;         // right leg
    angles[5] = leftLegX * walkWeight - flutter * s;          // left leg

    // Engine yaw = -(Minecraft yRot); the head still turns toward the camera.
    yawAngles.fill(0.0f);
    yawAngles[0] = std::clamp(-difference, -55.0f, 55.0f) * (1.0f - swimBlend);
    yawAngles[1] = -bodyYawMc * RadToDeg;
    yawAngles[2] = -rightArmYawMc * RadToDeg;
    yawAngles[3] = -leftArmYawMc * RadToDeg;

    rollAngles.fill(0.0f);
    rollAngles[2] = rightArmRoll * walkWeight;
    rollAngles[3] = leftArmRoll * walkWeight;

    partOffsets.fill(Vec3{0.0f, 0.0f, 0.0f});
    partOffsets[2] = rightOffset;
    partOffsets[3] = leftOffset;

    // SIT: legs straight out in front (-88 degrees), arms resting a little forward.
    sitBlend += ((sitting && !swimming ? 1.0f : 0.0f) - sitBlend) * std::min(1.0f, dt * 8.0f);
    const float sit = sitBlend;
    angles[2] += (-20.0f - angles[2]) * sit;
    angles[3] += (-20.0f - angles[3]) * sit;
    angles[4] += (-88.0f - angles[4]) * sit;
    angles[5] += (-88.0f - angles[5]) * sit;
}

void PlayerAvatar::draw(GLuint program, Vec3 feetPosition) const {
    if (!model)
        return;
    // The model faces +Z; the camera looks along (cos yaw, sin yaw).
    model->draw(program, feetPosition, 90.0f - bodyYaw, angles.data(), angles.size(), 0.0f, 0.0f,
                yawAngles.data(), rollAngles.data(), bodyPitch, Vec3{0.0f, 0.75f, 0.0f},
                Vec3{0.0f, 0.30f * swimBlend - 0.62f * sitBlend, 0.0f}, Vec3{1.0f, 1.0f, 1.0f},
                Vec3{1.0f, 0.1f, 0.1f}, partOffsets.data());
}
'''

MAIN_OLD = '''                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed, avatarSwims,
                                    player.isSeated());
'''

MAIN_NEW = '''                // PLAYER_ANIM: attack / mine swing (same inputs as the first-person hand).
                const bool avatarHandBusy = inventoryOpen || craftingOpen || chestOpen ||
                                            furnaceOpen || brewingStandOpen ||
                                            worldMouseBlockedUntilRelease;
                playerAvatar.setSwing(leftMouseDown && !avatarHandBusy,
                                      rightClicked && !avatarHandBusy && !shieldReady &&
                                          eatTimer < 0.0f && drinkTimer < 0.0f);
                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed, avatarSwims,
                                    player.isSeated());
'''


def find_files(root):
    found = {"PlayerAvatar.cpp": [], "PlayerAvatar.hpp": [], "main.cpp": []}
    for folder, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            if name in found:
                found[name].append(os.path.join(folder, name))
    return found


def read(path):
    with open(path, "r", encoding="utf-8") as handle:
        return handle.read()


def write(path, text):
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def backup(path):
    target = path + ".bak_player_anim"
    if not os.path.exists(target):
        shutil.copy2(path, target)


def main():
    found = find_files(".")
    avatar_cpp = [p for p in found["PlayerAvatar.cpp"] if "PlayerAvatar::update" in read(p)]
    avatar_hpp = found["PlayerAvatar.hpp"]
    main_cpp = [p for p in found["main.cpp"] if "playerAvatar.update(" in read(p)]
    if len(avatar_cpp) != 1 or len(avatar_hpp) != 1 or len(main_cpp) != 1:
        print("ERROR: could not find exactly one PlayerAvatar.cpp, PlayerAvatar.hpp and main.cpp")
        print("  PlayerAvatar.cpp:", avatar_cpp)
        print("  PlayerAvatar.hpp:", avatar_hpp)
        print("  main.cpp:", main_cpp)
        sys.exit(1)
    avatar_cpp, avatar_hpp, main_cpp = avatar_cpp[0], avatar_hpp[0], main_cpp[0]

    main_text = read(main_cpp)
    if "playerAvatar.setSwing(" in main_text:
        print("main.cpp already patched, skipping it")
    else:
        if main_text.count(MAIN_OLD) != 1:
            print("ERROR: the playerAvatar.update(...) call in main.cpp looks different from")
            print("       what this script expects. Nothing was changed.")
            sys.exit(1)
        backup(main_cpp)
        write(main_cpp, main_text.replace(MAIN_OLD, MAIN_NEW))
        print("patched", main_cpp)

    backup(avatar_hpp)
    write(avatar_hpp, NEW_HPP)
    print("wrote", avatar_hpp)
    backup(avatar_cpp)
    write(avatar_cpp, NEW_CPP)
    print("wrote", avatar_cpp)
    print("Done. Rebuild the game and walk, sprint and hit/mine in third person.")


if __name__ == "__main__":
    main()
