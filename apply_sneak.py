#!/usr/bin/env python3
# SNEAK: hold Left Ctrl to sneak (Shift is sprint in this game).
#   - the player moves at 30% speed (Minecraft sneak speed)
#   - the third-person avatar crouches like HumanoidModel (isCrouching): body leans 0.5 rad,
#     head/body/arms drop, legs move back, arms tilt a little
# Not included yet: no edge protection and no lowered first-person camera.
# Run from the project root (after apply_player_anim.py and apply_hurt_fix.py):
#   python3 apply_sneak.py
# Backups: <file>.bak_sneak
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
    target = path + ".bak_sneak"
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
            print("       (run apply_player_anim.py and apply_hurt_fix.py first)")
            sys.exit(1)
        text = text.replace(old, new)
    backup(path)
    write(path, text)
    print("patched", path)


HPP_EDITS = [
    ("hpp method",
     "    void flashHurt();\n",
     "    void flashHurt();\n"
     "    // SNEAK: crouch pose (call every frame).\n"
     "    void setSneaking(bool value) {\n        sneaking = value;\n    }\n"),
    ("hpp member",
     "    float hurtTime{0.0f};\n",
     "    float hurtTime{0.0f};\n    bool sneaking{false};\n    float sneakBlend{0.0f};\n"),
]

CPP_EDITS = [
    ("cpp clear",
     "    hurtTime = 0.0f;\n}\n",
     "    hurtTime = 0.0f;\n    sneakBlend = 0.0f;\n}\n"),
    ("cpp crouch",
     "    partOffsets[2] = rightOffset;\n    partOffsets[3] = leftOffset;\n",
     "    partOffsets[2] = rightOffset;\n    partOffsets[3] = leftOffset;\n"
     "\n"
     "    // ---- SNEAK: crouch (HumanoidModel isCrouching) ----\n"
     "    // Minecraft: body.xRot = 0.5, arms +0.4 rad, legs z +4, head y +4.2, body/arms y +3.2\n"
     "    // (pixels, y down). The engine has y up and the front at +Z, so y and z flip.\n"
     "    sneakBlend += ((sneaking && !swimming && !sitting ? 1.0f : 0.0f) - sneakBlend) *\n"
     "                  std::min(1.0f, dt * 15.0f);\n"
     "    if (sneakBlend > 0.001f) {\n"
     "        const float k = sneakBlend;\n"
     "        const float lean = 0.5f * k; // radians\n"
     "        angles[1] += lean * RadToDeg;\n"
     "        angles[2] += 0.4f * k * RadToDeg;\n"
     "        angles[3] += 0.4f * k * RadToDeg;\n"
     "        // Our body turns around the hips, Minecraft's around the shoulders (12 px higher):\n"
     "        // move the body so the shoulders stay where they are, then drop it by 3.2 px.\n"
     "        partOffsets[1] = Vec3{0.0f, 12.0f * (1.0f - std::cos(lean)) - 3.2f * k,\n"
     "                              -12.0f * std::sin(lean)};\n"
     "        partOffsets[0].y -= 4.2f * k;\n"
     "        partOffsets[2].y -= 3.2f * k;\n"
     "        partOffsets[3].y -= 3.2f * k;\n"
     "        partOffsets[4].z -= 4.0f * k;\n"
     "        partOffsets[5].z -= 4.0f * k;\n"
     "    }\n"),
]

SPEED_OLD = (
    "            player.setSpeedMultiplier(\n"
    "                statusEffects.speedMultiplier() *\n"
    "                (player.inWater() ? statusEffects.swimSpeedMultiplier() : 1.0f)); // DOLPHINS_GRACE\n"
)
SPEED_NEW = (
    "            player.setSpeedMultiplier(\n"
    "                statusEffects.speedMultiplier() *\n"
    "                (player.inWater() ? statusEffects.swimSpeedMultiplier() : 1.0f) * // DOLPHINS_GRACE\n"
    "                (playerSneaking ? 0.3f : 1.0f));                                  // SNEAK\n"
)
UPDATED_OLD = "        bool playerUpdated = false;\n"
UPDATED_NEW = (
    "        // SNEAK: hold Left Ctrl (Shift is sprint). 30% speed, the avatar crouches.\n"
    "        const bool playerSneaking =\n"
    "            glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS && !inventoryOpen &&\n"
    "            !craftingOpen && !chestOpen && !furnaceOpen && !brewingStandOpen &&\n"
    "            !signEditorOpen && !player.isFlying() && !player.isSeated() &&\n"
    "            !player.inWater() && player.isGrounded();\n"
) + UPDATED_OLD
AVATAR_OLD = "                playerAvatar.update(deltaTime, camera.yaw, camera.pitch, avatarSpeed, avatarSwims,\n"
AVATAR_NEW = "                playerAvatar.setSneaking(playerSneaking); // SNEAK\n" + AVATAR_OLD


def main():
    main_cpp = pick("main.cpp", "playerAvatar.flashHurt")
    avatar_hpp = pick("PlayerAvatar.hpp", "flashHurt")
    avatar_cpp = pick("PlayerAvatar.cpp", "flashHurt")
    patch(main_cpp,
          [("speed", SPEED_OLD, SPEED_NEW), ("sneak flag", UPDATED_OLD, UPDATED_NEW),
           ("avatar", AVATAR_OLD, AVATAR_NEW)],
          "playerSneaking")
    patch(avatar_hpp, HPP_EDITS, "setSneaking")
    patch(avatar_cpp, CPP_EDITS, "sneakBlend")
    print("\nDone. Rebuild, then hold Left Ctrl in the world (try F5 to see the crouch).")


if __name__ == "__main__":
    main()
