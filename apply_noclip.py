#!/usr/bin/env python3
"""NOCLIP: press G to fly through walls (a testing aid for caves).

While flying:
  W/A/S/D  move horizontally (in the direction you face)
  Space    up        Left Shift  down        Left Ctrl  fast (x4)
  * no collision at all: you pass through rock, water and everything else
  * no fall damage, no hunger from moving, never counted as swimming
  * mining and block placing work as usual
Press G again to walk normally. If you are inside solid blocks at that moment the
switch is refused (you would be stuck): fly to open space first.

Only Player.hpp and Player.cpp change; main.cpp is untouched (G was unused there).
Backups: Player.hpp.before_noclip, Player.cpp.before_noclip
Usage:   python3 apply_noclip.py       (project root; idempotent)
"""
import shutil
import sys
from pathlib import Path

MARK = "NOCLIP"


def find(name):
    direct = Path("src") / name
    if direct.exists():
        return direct
    hits = [p for p in Path(".").rglob(name) if "build" not in p.parts]
    return hits[0] if len(hits) == 1 else None


PLAYER_HPP = find("Player.hpp")
PLAYER_CPP = find("Player.cpp")


def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise SystemExit("ERROR: anchor for %s not found exactly once (found %d). "
                         "Nothing was changed." % (label, text.count(old)))
    return text.replace(old, new)


FLY_FUNCTION = r'''
// NOCLIP: flying through walls (toggled with G in Player::update).
void Player::updateFlight(GLFWwindow* window, Camera& camera, float dt) {
    const float yawRadians = camera.yaw * 0.01745329251994329577f;
    const Vec3 forward{std::cos(yawRadians), 0.0f, std::sin(yawRadians)};
    const Vec3 right{-std::sin(yawRadians), 0.0f, std::cos(yawRadians)};

    float inputForward = 0.0f;
    float inputRight = 0.0f;
    float inputUp = 0.0f;
    if (glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS) inputForward += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_S) == GLFW_PRESS) inputForward -= 1.0f;
    if (glfwGetKey(window, GLFW_KEY_D) == GLFW_PRESS) inputRight += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_A) == GLFW_PRESS) inputRight -= 1.0f;
    if (glfwGetKey(window, GLFW_KEY_SPACE) == GLFW_PRESS) inputUp += 1.0f;
    if (glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS) inputUp -= 1.0f;

    Vec3 horizontalWish = forward * inputForward + right * inputRight;
    const float wishLength = std::sqrt(horizontalWish.x * horizontalWish.x
                                       + horizontalWish.z * horizontalWish.z);
    if (wishLength > 1.0f) horizontalWish = horizontalWish * (1.0f / wishLength);
    const bool fast = glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS;
    const float speed = FlySpeed * (fast ? FlyFastMultiplier : 1.0f);

    feetPosition.x += horizontalWish.x * speed * dt;
    feetPosition.z += horizontalWish.z * speed * dt;
    feetPosition.y = std::clamp(feetPosition.y + inputUp * speed * dt, 1.0f,
                                static_cast<float>(Chunk::Height) - 3.0f);

    // Nothing the rest of the game derives from movement should react to flying:
    // no fall damage, no hunger from distance, no swimming, footsteps or drowning.
    movementVelocity = {0.0f, 0.0f, 0.0f};
    impulseVelocity = {0.0f, 0.0f, 0.0f};
    fallDistance = 0.0f;
    landingDistance = 0.0f;
    grounded = true;   // so mining runs at normal speed
    inWaterFlag = false;
    headUnderwaterFlag = false;
    syncCamera(camera);
}
'''


def main():
    for label, path in (("Player.hpp", PLAYER_HPP), ("Player.cpp", PLAYER_CPP)):
        if path is None:
            print("ERROR: %s not found - run from the project root" % label)
            return 1
    hpp = PLAYER_HPP.read_text()
    cpp = PLAYER_CPP.read_text()
    if MARK in hpp and MARK in cpp:
        print("Already applied, nothing to do.")
        return 0

    hpp = replace_once(
        hpp, "    bool isGrounded() const { return grounded; }\n",
        "    bool isGrounded() const { return grounded; }\n"
        "    bool isFlying() const { return flying; }   // NOCLIP\n", "isGrounded accessor")
    hpp = replace_once(
        hpp, "    bool headUnderwaterFlag{false};\n",
        "    bool headUnderwaterFlag{false};\n"
        "    bool flying{false};          // NOCLIP\n"
        "    bool flyKeyWasDown{false};\n", "state members")
    hpp = replace_once(
        hpp, "    bool waterAt(const World& world, float y) const;\n",
        "    bool waterAt(const World& world, float y) const;\n"
        "    void updateFlight(GLFWwindow* window, Camera& camera, float dt);   // NOCLIP\n",
        "waterAt declaration")

    cpp = replace_once(
        cpp, "constexpr float WaterExitSpeed = 8.0f;     // hop out onto the shore\n",
        "constexpr float WaterExitSpeed = 8.0f;     // hop out onto the shore\n"
        "// NOCLIP\n"
        "constexpr float FlySpeed = 12.0f;\n"
        "constexpr float FlyFastMultiplier = 4.0f;\n", "constants")
    cpp = replace_once(
        cpp, "    jumpedThisFrameFlag = false;\n",
        "    jumpedThisFrameFlag = false;\n"
        "    // NOCLIP: G toggles flying through walls.\n"
        "    const bool flyKeyDown = glfwGetKey(window, GLFW_KEY_G) == GLFW_PRESS;\n"
        "    if (flyKeyDown && !flyKeyWasDown) {\n"
        "        if (!flying) {\n"
        "            flying = true;\n"
        "        } else if (!collidesAt(world, feetPosition, false)) {\n"
        "            // Only land in open space; inside rock the switch is refused.\n"
        "            flying = false;\n"
        "            grounded = false;\n"
        "            movementVelocity = {0.0f, 0.0f, 0.0f};\n"
        "            fallDistance = 0.0f;\n"
        "        }\n"
        "    }\n"
        "    flyKeyWasDown = flyKeyDown;\n"
        "    if (flying) {\n"
        "        updateFlight(window, camera, dt);\n"
        "        return;\n"
        "    }\n", "update start")
    cpp = replace_once(
        cpp, "bool Player::waterAt(const World& world, float y) const {\n",
        FLY_FUNCTION.lstrip("\n") + "\nbool Player::waterAt(const World& world, float y) const {\n",
        "waterAt definition")

    pairs = ((PLAYER_HPP, hpp), (PLAYER_CPP, cpp))
    backups = []
    for path, _ in pairs:
        backup = Path(str(path) + ".before_noclip")
        if not backup.exists():
            shutil.copy2(path, backup)
            print("Backup:", backup)
        backups.append(backup)
    for path, text in pairs:
        path.write_text(text)
    if not (MARK in PLAYER_HPP.read_text() and MARK in PLAYER_CPP.read_text()
            and "updateFlight(window, camera, dt);" in PLAYER_CPP.read_text()):
        for (path, _), backup in zip(pairs, backups):
            shutil.copy2(backup, path)
        print("ERROR: verification failed, backups restored")
        return 1
    print("Noclip applied. Rebuild, then press G in game.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
