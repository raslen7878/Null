#!/usr/bin/env python3
# SNEAK_SPRINT: Minecraft controls and sneaking rules.
#   - Shift          = sneak (hold): 30% speed, cannot walk off edges, eyes 0.35 lower, avatar crouches
#   - W, W (double tap) or Ctrl + W = sprint (stops when W is released, on a wall, in fluid, sneaking)
# Replaces the Left Ctrl sneak from apply_sneak.py.
# Run from the project root (after apply_player_anim.py, apply_hurt_fix.py, apply_sneak.py):
#   python3 apply_sneak_sprint.py
# Backups: <file>.bak_sneak_sprint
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
    target = path + ".bak_sneak_sprint"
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
        if name in ("main.cpp", "PlayerAvatar.hpp"):
            print("       (run apply_player_anim.py, apply_hurt_fix.py and apply_sneak.py first)")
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


# ----------------------------------------------------------------------------- Player.hpp
HPP_EDITS = [
    ("hpp public",
     "    // SWIMMING\n    bool inWater() const {",
     "    // SNEAK_SPRINT: Shift = sneak (30% speed, no falling off edges, lower eyes);\n"
     "    // double-tap W or Ctrl + W = sprint.\n"
     "    bool isSneaking() const {\n        return sneakingFlag;\n    }\n"
     "    bool isSprinting() const {\n        return sprintingFlag;\n    }\n"
     "    // Called by main every frame before update(): update() sets it again when it runs.\n"
     "    void releaseSneak() {\n        sneakingFlag = false;\n    }\n"
     "    // SWIMMING\n    bool inWater() const {"),
    ("hpp private",
     "    bool flyKeyWasDown{false};\n",
     "    bool flyKeyWasDown{false};\n"
     "    bool sneakingFlag{false};  // SNEAK_SPRINT\n"
     "    bool sprintingFlag{false};\n"
     "    bool wasForwardDown{false};\n"
     "    float sprintTapTimer{0.0f};\n"
     "    bool hitWallLastFrame{false};\n"
     "    mutable float sneakDropCurrent{0.0f}; // how far the eyes dropped while sneaking\n"),
]

# ----------------------------------------------------------------------------- Player.cpp
CONSTANTS_OLD = "constexpr float SprintMultiplier = 1.5f;\n"
CONSTANTS_NEW = (
    "constexpr float SprintMultiplier = 1.5f;\n"
    "// SNEAK_SPRINT\n"
    "constexpr float SprintDoubleTapSeconds = 0.35f; // second W press within this time = sprint\n"
    "constexpr float SneakSpeedFactor = 0.3f;\n"
    "constexpr float SneakEyeDrop = 0.35f;  // eyes 1.62 -> 1.27 like Minecraft\n"
    "constexpr float SneakStepDown = 0.6f;  // ground must be within this far below when sneaking\n"
)

FLY_OLD = "    if (flying) {\n        updateFlight(window, camera, dt);\n        return;\n    }\n"
FLY_NEW = (
    "    if (flying) {\n        sneakingFlag = false; // SNEAK_SPRINT\n        sprintingFlag = false;\n"
    "        updateFlight(window, camera, dt);\n        return;\n    }\n"
)

SPRINT_OLD = (
    "    const bool sprinting = !inFluid && glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;\n"
    "    const float speed =\n"
    "        WalkSpeed * (sprinting ? SprintMultiplier : 1.0f) *\n"
)
SPRINT_NEW = (
    "    // SNEAK_SPRINT (Minecraft): Shift = sneak, double-tap W or Ctrl + W = sprint.\n"
    "    const bool forwardDown = glfwGetKey(window, GLFW_KEY_W) == GLFW_PRESS;\n"
    "    sneakingFlag =\n"
    "        glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS && !inFluid && !isSeated();\n"
    "    sprintTapTimer = std::max(0.0f, sprintTapTimer - dt);\n"
    "    bool sprintRequested =\n"
    "        forwardDown && glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS;\n"
    "    if (forwardDown && !wasForwardDown) {\n"
    "        if (sprintTapTimer > 0.0f) {\n"
    "            sprintRequested = true;\n"
    "            sprintTapTimer = 0.0f;\n"
    "        } else {\n"
    "            sprintTapTimer = SprintDoubleTapSeconds;\n"
    "        }\n"
    "    }\n"
    "    wasForwardDown = forwardDown;\n"
    "    if (sneakingFlag || inFluid || inputForward <= 0.0f || hitWallLastFrame || isSeated())\n"
    "        sprintingFlag = false;\n"
    "    else if (sprintRequested)\n"
    "        sprintingFlag = true;\n"
    "    const float speed =\n"
    "        WalkSpeed * (sprintingFlag ? SprintMultiplier : 1.0f) *\n"
    "        (sneakingFlag ? SneakSpeedFactor : 1.0f) *\n"
)

MOVE_OLD = (
    "    const float moveX = (horizontalWish.x * speed + impulseVelocity.x) * dt;\n"
    "    const float moveZ = (horizontalWish.z * speed + impulseVelocity.z) * dt;\n"
)
MOVE_NEW = (
    "    float moveX = (horizontalWish.x * speed + impulseVelocity.x) * dt;\n"
    "    float moveZ = (horizontalWish.z * speed + impulseVelocity.z) * dt;\n"
    "    if (sneakingFlag && grounded) {\n"
    "        // SNEAK_EDGE (Minecraft): a sneaking player on the ground cannot walk off an edge.\n"
    "        // A move is shortened until the body still has ground within SneakStepDown below.\n"
    "        const auto hasGround = [&](float dx, float dz) {\n"
    "            return collidesAt(\n"
    "                world, {feetPosition.x + dx, feetPosition.y - SneakStepDown, feetPosition.z + dz},\n"
    "                false);\n"
    "        };\n"
    "        if (hasGround(0.0f, 0.0f)) { // not when already hanging in the air (stuck guard)\n"
    "            constexpr float backOff = 0.01f;\n"
    "            const auto shorten = [&](float value) {\n"
    "                return std::fabs(value) <= backOff ? 0.0f : value - std::copysign(backOff, value);\n"
    "            };\n"
    "            while (moveX != 0.0f && !hasGround(moveX, 0.0f))\n"
    "                moveX = shorten(moveX);\n"
    "            while (moveZ != 0.0f && !hasGround(0.0f, moveZ))\n"
    "                moveZ = shorten(moveZ);\n"
    "            while (moveX != 0.0f && moveZ != 0.0f && !hasGround(moveX, moveZ)) {\n"
    "                moveX = shorten(moveX);\n"
    "                moveZ = shorten(moveZ);\n"
    "            }\n"
    "        }\n"
    "    }\n"
)

WALL_OLD = "    const bool blockedZ = moveAxis(world, 2, moveZ);\n"
WALL_NEW = WALL_OLD + "    hitWallLastFrame = blockedX || blockedZ; // SNEAK_SPRINT: a wall stops the sprint\n"

CAMERA_OLD = (
    "    camera.position = {feetPosition.x, feetPosition.y + EyeHeight - sitDropCurrent, feetPosition.z};\n"
)
CAMERA_NEW = (
    "    // SNEAK: the eyes are lower while sneaking (1.62 -> 1.27 like Minecraft).\n"
    "    sneakDropCurrent += ((sneakingFlag ? SneakEyeDrop : 0.0f) - sneakDropCurrent) * 0.3f;\n"
    "    camera.position = {feetPosition.x,\n"
    "                       feetPosition.y + EyeHeight - sitDropCurrent - sneakDropCurrent,\n"
    "                       feetPosition.z};\n"
)

CPP_EDITS = [
    ("constants", CONSTANTS_OLD, CONSTANTS_NEW),
    ("flying", FLY_OLD, FLY_NEW),
    ("sprint", SPRINT_OLD, SPRINT_NEW),
    ("move", MOVE_OLD, MOVE_NEW),
    ("wall", WALL_OLD, WALL_NEW),
    ("camera", CAMERA_OLD, CAMERA_NEW),
]

# ----------------------------------------------------------------------------- main.cpp
CTRL_SNEAK_BLOCK = (
    "        // SNEAK: hold Left Ctrl (Shift is sprint). 30% speed, the avatar crouches.\n"
    "        const bool playerSneaking =\n"
    "            glfwGetKey(window, GLFW_KEY_LEFT_CONTROL) == GLFW_PRESS && !inventoryOpen &&\n"
    "            !craftingOpen && !chestOpen && !furnaceOpen && !brewingStandOpen &&\n"
    "            !signEditorOpen && !player.isFlying() && !player.isSeated() &&\n"
    "            !player.inWater() && player.isGrounded();\n"
    "        bool playerUpdated = false;\n"
)
RELEASE_NEW = (
    "        player.releaseSneak(); // SNEAK_SPRINT: Player::update sets it again when it runs\n"
    "        bool playerUpdated = false;\n"
)
SPEED_NEW_OLD = (
    "            player.setSpeedMultiplier(\n"
    "                statusEffects.speedMultiplier() *\n"
    "                (player.inWater() ? statusEffects.swimSpeedMultiplier() : 1.0f) * // DOLPHINS_GRACE\n"
    "                (playerSneaking ? 0.3f : 1.0f));                                  // SNEAK\n"
)
SPEED_RESTORED = (
    "            player.setSpeedMultiplier(\n"
    "                statusEffects.speedMultiplier() *\n"
    "                (player.inWater() ? statusEffects.swimSpeedMultiplier() : 1.0f)); // DOLPHINS_GRACE\n"
)
AVATAR_OLD = "                playerAvatar.setSneaking(playerSneaking); // SNEAK\n"
AVATAR_NEW = "                playerAvatar.setSneaking(player.isSneaking()); // SNEAK\n"
FOV_OLD = (
    "            const bool sprintingNow = walkingOnGround && walkSpeedNow > 6.0f &&\n"
    "                                      glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS;\n"
)
FOV_NEW = "            const bool sprintingNow = walkingOnGround && player.isSprinting();\n"
CRIT_OLD = (
    "            const bool criticalSprinting =\n"
    "                glfwGetKey(window, GLFW_KEY_LEFT_SHIFT) == GLFW_PRESS && criticalSpeed > 6.0f;\n"
)
CRIT_NEW = "            const bool criticalSprinting = player.isSprinting() && criticalSpeed > 6.0f;\n"

MAIN_EDITS = [
    ("ctrl sneak block", CTRL_SNEAK_BLOCK, RELEASE_NEW),
    ("speed", SPEED_NEW_OLD, SPEED_RESTORED),
    ("avatar", AVATAR_OLD, AVATAR_NEW),
    ("sprint fov", FOV_OLD, FOV_NEW),
    ("critical hit", CRIT_OLD, CRIT_NEW),
]


def main():
    player_cpp = pick("Player.cpp", "void Player::update")
    player_hpp = pick("Player.hpp", "class Player {")
    main_cpp = pick("main.cpp", "playerAvatar.setSneaking(")
    pick("PlayerAvatar.hpp", "setSneaking")

    patch(player_hpp, HPP_EDITS, "sneakingFlag")
    patch(player_cpp, CPP_EDITS, "sneakingFlag")
    patch(main_cpp, MAIN_EDITS, "releaseSneak")
    print("\nDone. Rebuild. Shift = sneak, double-tap W (or Ctrl + W) = sprint.")


if __name__ == "__main__":
    main()
